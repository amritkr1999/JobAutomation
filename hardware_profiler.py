#!/usr/bin/env python3
"""
Adaptive Hardware Profiler & Dynamic AI Router (hardware_profiler.py)
---------------------------------------------------------------------
Detects host CPU, RAM, GPU/Apple Silicon acceleration, and free storage at runtime,
validates minimum requirements, and dynamically scales LLM model selection, CPU thread
budgets, context sizes, keep-alive unloading, timeouts, and per-run batch caps so every
AI feature runs smoothly without hanging or overloading modest Windows/macOS/Linux laptops.
"""

import os
import sys
import json
import time
import shutil
import ctypes
import logging
import platform
import subprocess
from typing import Dict, Any, Optional, List, Tuple

import requests
import platform_utils

MIN_RAM_GB = 4.0
RECOMMENDED_RAM_GB = 8.0
MIN_CPU_CORES = 2
MIN_FREE_DISK_GB = 5.0
RECOMMENDED_FREE_DISK_GB = 10.0

_SPECS_CACHE: Optional[Dict[str, Any]] = None
_TAGS_CACHE: Dict[str, Tuple[float, List[str]]] = {}
_TAGS_TTL_SEC = 120.0


def _detect_ram_gb() -> Tuple[float, float]:
    """Return (total_ram_gb, available_ram_gb) across Windows, macOS, and Linux."""
    try:
        if sys.platform.startswith("win"):
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                gb = 1024 ** 3
                return round(stat.ullTotalPhys / gb, 2), round(stat.ullAvailPhys / gb, 2)

        if sys.platform == "darwin":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=2).strip()
            total_gb = round(int(out) / (1024 ** 3), 2)
            avail_gb = round(total_gb * 0.5, 2)
            try:
                vm = subprocess.check_output(["vm_stat"], text=True, timeout=2)
                page_size = 16384 if platform.machine().lower() in ("arm64", "aarch64") else 4096
                free_pages = 0
                inactive_pages = 0
                for line in vm.splitlines():
                    if "Pages free:" in line:
                        free_pages = int("".join(c for c in line.split(":", 1)[1] if c.isdigit()) or 0)
                    elif "Pages inactive:" in line:
                        inactive_pages = int("".join(c for c in line.split(":", 1)[1] if c.isdigit()) or 0)
                if free_pages or inactive_pages:
                    avail_gb = round(((free_pages + inactive_pages) * page_size) / (1024 ** 3), 2)
            except Exception:
                pass
            return total_gb, avail_gb

        if os.path.exists("/proc/meminfo"):
            total_kb = 0
            avail_kb = 0
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        total_kb = int(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        avail_kb = int(line.split()[1])
            if total_kb:
                total_gb = round(total_kb / (1024 ** 2), 2)
                avail_gb = round((avail_kb or (total_kb // 2)) / (1024 ** 2), 2)
                return total_gb, avail_gb
    except Exception:
        pass
    return 8.0, 4.0


def _detect_gpu(total_ram_gb: float) -> Tuple[bool, str, float]:
    """Detect GPU acceleration (Apple Silicon unified memory or NVIDIA CUDA VRAM)."""
    arch = platform.machine().lower()
    if sys.platform == "darwin" and arch in ("arm64", "aarch64"):
        return True, "Apple Silicon Unified", total_ram_gb

    nvidia_smi = platform_utils.find_binary("nvidia-smi")
    if nvidia_smi:
        try:
            res = subprocess.run(
                [nvidia_smi, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=3,
            )
            if res.returncode == 0 and res.stdout.strip():
                first_line = res.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in first_line.split(",")]
                gpu_name = parts[0] if parts else "NVIDIA GPU"
                vram_mb = float(parts[1]) if len(parts) > 1 else 0.0
                return True, gpu_name, round(vram_mb / 1024.0, 2)
        except Exception:
            pass

    return False, "Integrated / CPU-Only", 0.0


def detect_system_specs(force_refresh: bool = False) -> Dict[str, Any]:
    """Inspect and cache host hardware specifications."""
    global _SPECS_CACHE
    if _SPECS_CACHE is not None and not force_refresh:
        return dict(_SPECS_CACHE)

    total_ram_gb, avail_ram_gb = _detect_ram_gb()
    cpu_cores = os.cpu_count() or 4
    has_gpu, gpu_name, vram_gb = _detect_gpu(total_ram_gb)

    base_dir = platform_utils.get_base_dir(__file__)
    try:
        disk = shutil.disk_usage(base_dir)
        free_disk_gb = round(disk.free / (1024 ** 3), 2)
        total_disk_gb = round(disk.total / (1024 ** 3), 2)
    except Exception:
        free_disk_gb = 20.0
        total_disk_gb = 128.0

    specs = {
        "os": sys.platform,
        "arch": platform.machine(),
        "cpu_cores": cpu_cores,
        "total_ram_gb": total_ram_gb,
        "available_ram_gb": avail_ram_gb,
        "has_gpu": has_gpu,
        "gpu_name": gpu_name,
        "vram_gb": vram_gb,
        "free_disk_gb": free_disk_gb,
        "total_disk_gb": total_disk_gb,
    }
    _SPECS_CACHE = specs
    return dict(specs)


def evaluate_minimum_requirements(specs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Check whether the host meets minimum and recommended thresholds."""
    s = specs or detect_system_specs()
    blockers: List[str] = []
    warnings: List[str] = []

    if s["total_ram_gb"] < MIN_RAM_GB:
        blockers.append(f"RAM {s['total_ram_gb']} GB is below minimum {MIN_RAM_GB} GB.")
    elif s["total_ram_gb"] < RECOMMENDED_RAM_GB:
        warnings.append(f"RAM {s['total_ram_gb']} GB is below recommended {RECOMMENDED_RAM_GB} GB; use LIGHT mode or Cloud LLM.")

    if s["cpu_cores"] < MIN_CPU_CORES:
        blockers.append(f"CPU threads ({s['cpu_cores']}) below minimum {MIN_CPU_CORES}.")

    if s["free_disk_gb"] < MIN_FREE_DISK_GB:
        blockers.append(f"Free disk space ({s['free_disk_gb']} GB) is below minimum {MIN_FREE_DISK_GB} GB.")
    elif s["free_disk_gb"] < RECOMMENDED_FREE_DISK_GB:
        warnings.append(f"Free disk ({s['free_disk_gb']} GB) is tight for large LLM models; prefer 1B/3B models or Cloud LLM.")

    if not s["has_gpu"] and s["total_ram_gb"] <= 16.0:
        warnings.append("CPU-only laptop detected: capping LLM threads to ~50% CPU and auto-unloading idle models to prevent UI lag.")

    return {
        "meets_minimum": len(blockers) == 0,
        "blockers": blockers,
        "warnings": warnings,
    }


def classify_hardware_tier(specs: Optional[Dict[str, Any]] = None) -> str:
    """Classify host into HIGH, BALANCED, LIGHT, or MINIMAL tier."""
    s = specs or detect_system_specs()
    ram = s["total_ram_gb"]
    cores = s["cpu_cores"]
    has_gpu = s["has_gpu"]
    vram = s["vram_gb"]
    free_gb = s["free_disk_gb"]

    if ram < MIN_RAM_GB or cores < MIN_CPU_CORES or free_gb < MIN_FREE_DISK_GB:
        return "MINIMAL"

    if (has_gpu and vram >= 6.0 and ram >= 16.0) or (ram >= 24.0 and cores >= 8):
        return "HIGH"

    if (ram >= 12.0 and cores >= 4) or (has_gpu and vram >= 4.0 and ram >= 8.0):
        return "BALANCED"

    if ram >= 8.0:
        return "LIGHT"

    return "MINIMAL"


def get_adaptive_runtime_profile(config: Optional[Dict[str, Any]] = None,
                                 specs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Build the active dynamic tuning profile based on hardware tier and config.json overrides.
    Never leaves Windows/modest CPUs pinned at 100% or holding idle multi-GB models in RAM.
    """
    cfg = config if isinstance(config, dict) else platform_utils.load_runtime_config()
    s = specs or detect_system_specs()
    tier = classify_hardware_tier(s)
    ollama_cfg = cfg.get("ollama", {}) if isinstance(cfg, dict) else {}
    auto_scale = ollama_cfg.get("auto_scale", True)

    cores = max(2, s["cpu_cores"])
    half_threads = max(1, cores // 2)

    tier_defaults = {
        "HIGH": {
            "tier": "HIGH",
            "recommended_model": "llama3.1:8b",
            "fallback_models": ["llama3.1:8b", "llama3.2:3b", "qwen2.5:3b", "llama3.2:1b"],
            "num_thread": None,
            "num_ctx": 4096,
            "keep_alive": "10m",
            "timeout_multiplier": 1.0,
            "portal_batch_cap": None,
            "description": "Full local LLM capacity (GPU / Apple Silicon / High-RAM)",
        },
        "BALANCED": {
            "tier": "BALANCED",
            "recommended_model": "llama3.2:3b",
            "fallback_models": ["llama3.2:3b", "qwen2.5:3b", "llama3.2:1b", "llama3.1:8b"],
            "num_thread": max(2, half_threads),
            "num_ctx": 2048,
            "keep_alive": "2m",
            "timeout_multiplier": 1.8,
            "portal_batch_cap": 25,
            "description": "CPU-friendly 3B LLM, ~50% thread cap & 2m RAM auto-unload",
        },
        "LIGHT": {
            "tier": "LIGHT",
            "recommended_model": "llama3.2:1b",
            "fallback_models": ["llama3.2:1b", "qwen2.5:1.5b", "llama3.2:3b"],
            "num_thread": half_threads,
            "num_ctx": 1536,
            "keep_alive": "60s",
            "timeout_multiplier": 2.0,
            "portal_batch_cap": 15,
            "description": "Lightweight 1B LLM, ~50% thread cap & 60s RAM auto-unload",
        },
        "MINIMAL": {
            "tier": "MINIMAL",
            "recommended_model": "llama3.2:1b",
            "fallback_models": ["llama3.2:1b", "qwen2.5:0.5b"],
            "num_thread": max(1, min(2, half_threads)),
            "num_ctx": 1024,
            "keep_alive": "30s",
            "timeout_multiplier": 2.2,
            "portal_batch_cap": 10,
            "description": "Cloud LLM preferred or ultra-light 1B local fallback",
        },
    }

    profile = dict(tier_defaults[tier])
    profile["specs"] = s
    profile["requirements"] = evaluate_minimum_requirements(s)
    profile["auto_scale"] = bool(auto_scale)

    if not auto_scale and ollama_cfg.get("model"):
        profile["recommended_model"] = ollama_cfg["model"]
        profile["portal_batch_cap"] = None

    if ollama_cfg.get("num_thread"):
        profile["num_thread"] = int(ollama_cfg["num_thread"])
    if ollama_cfg.get("num_ctx"):
        profile["num_ctx"] = int(ollama_cfg["num_ctx"])
    if ollama_cfg.get("keep_alive"):
        profile["keep_alive"] = str(ollama_cfg["keep_alive"])

    return profile


def get_installed_ollama_models(host: str = "http://localhost:11434") -> List[str]:
    """Query Ollama /api/tags (cached briefly) to discover locally pulled models."""
    base = host.rstrip("/")
    now = time.time()
    cached = _TAGS_CACHE.get(base)
    if cached and (now - cached[0]) < _TAGS_TTL_SEC:
        return list(cached[1])

    models: List[str] = []
    try:
        res = requests.get(f"{base}/api/tags", timeout=1.5)
        if res.status_code == 200:
            for m in res.json().get("models", []):
                name = m.get("name")
                if name:
                    models.append(name)
    except Exception:
        pass

    _TAGS_CACHE[base] = (now, models)
    return list(models)


def resolve_ollama_model(config: Optional[Dict[str, Any]] = None,
                         runtime_profile: Optional[Dict[str, Any]] = None) -> str:
    """
    Pick the optimal Ollama model for this laptop while ensuring it is actually pulled locally.
    - When auto_scale is enabled, prefers the hardware tier's model if installed.
    - Falls back cleanly to whatever compatible model is installed, or configured model.
    """
    cfg = config if isinstance(config, dict) else platform_utils.load_runtime_config()
    ollama_cfg = cfg.get("ollama", {}) if isinstance(cfg, dict) else {}
    host = ollama_cfg.get("host", "http://localhost:11434")
    configured = ollama_cfg.get("model", "llama3.1:8b")
    prof = runtime_profile or get_adaptive_runtime_profile(cfg)

    if not prof.get("auto_scale", True):
        return configured

    installed = get_installed_ollama_models(host)
    if not installed:
        return prof["recommended_model"] if configured == "llama3.1:8b" and prof["tier"] != "HIGH" else configured

    installed_low = {m.lower(): m for m in installed}

    def _match(candidate: str) -> Optional[str]:
        low = candidate.lower()
        if low in installed_low:
            return installed_low[low]
        base_tag = low.split(":")[0]
        for m_low, m_orig in installed_low.items():
            if m_low == base_tag or m_low.startswith(base_tag + ":"):
                return m_orig
        return None

    for cand in prof.get("fallback_models", []):
        found = _match(cand)
        if found:
            return found

    found_cfg = _match(configured)
    if found_cfg:
        return found_cfg

    return installed[0]


def _query_cloud_llm(prompt: str, system_prompt: Optional[str], config: Dict[str, Any],
                     temperature: float, max_tokens: int, json_mode: bool, timeout: float) -> Optional[str]:
    """
    Optional OpenAI-compatible or Gemini Cloud LLM fallback (Groq, OpenRouter, OpenAI, Gemini)
    for ultra-low-spec laptops or when local Ollama is offline. Zero local CPU/RAM load.
    """
    cloud_cfg = config.get("ai_cloud", {}) if isinstance(config, dict) else {}
    provider = (cloud_cfg.get("provider") or "").strip().lower()
    api_key = (cloud_cfg.get("api_key") or os.environ.get("GROQ_API_KEY") or os.environ.get("GEMINI_API_KEY") or "").strip()

    if not api_key:
        return None

    if not provider:
        if os.environ.get("GROQ_API_KEY"):
            provider = "groq"
        elif os.environ.get("GEMINI_API_KEY"):
            provider = "gemini"

    if provider == "gemini":
        model = cloud_cfg.get("model") or "gemini-2.0-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        payload: Dict[str, Any] = {
            "contents": [{"parts": [{"text": full_prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
        }
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"
        try:
            res = requests.post(url, json=payload, timeout=max(12.0, timeout))
            if res.status_code == 200:
                cands = res.json().get("candidates", [])
                if cands:
                    parts = cands[0].get("content", {}).get("parts", [])
                    if parts:
                        return (parts[0].get("text") or "").strip()
        except Exception as e:
            logging.debug(f"[AI Router] Gemini cloud fallback failed: {e}")
        return None

    # OpenAI-compatible (Groq default, OpenAI, OpenRouter, custom base_url)
    base_url = cloud_cfg.get("base_url")
    if not base_url:
        base_url = "https://api.groq.com/openai/v1" if provider in ("groq", "") else "https://api.openai.com/v1"
    model = cloud_cfg.get("model") or ("llama-3.1-8b-instant" if "groq.com" in base_url else "gpt-4o-mini")

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    try:
        res = requests.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=max(12.0, timeout),
        )
        if res.status_code == 200:
            choices = res.json().get("choices", [])
            if choices:
                return (choices[0].get("message", {}).get("content") or "").strip()
    except Exception as e:
        logging.debug(f"[AI Router] Cloud LLM fallback failed: {e}")
    return None


def generate_ai_text(
    prompt: str,
    config: Optional[Dict[str, Any]] = None,
    system_prompt: Optional[str] = None,
    temperature: float = 0.2,
    max_tokens: Optional[int] = None,
    json_mode: bool = False,
    timeout: float = 30.0,
) -> str:
    """
    Unified, hardware-aware LLM router used across all pipelines.
    Automatically applies CPU thread caps, context limits, keep-alive unloading,
    and optional Cloud LLM hybrid routing based on host specifications.
    """
    cfg = config if isinstance(config, dict) else platform_utils.load_runtime_config()
    cloud_cfg = cfg.get("ai_cloud", {}) if isinstance(cfg, dict) else {}
    prefer_cloud = bool(cloud_cfg.get("prefer_cloud", False))

    if prefer_cloud:
        cloud_out = _query_cloud_llm(prompt, system_prompt, cfg, temperature, max_tokens or 600, json_mode, timeout)
        if cloud_out:
            return cloud_out

    ollama_cfg = cfg.get("ollama", {}) if isinstance(cfg, dict) else {}
    host = ollama_cfg.get("host", "http://localhost:11434").rstrip("/")
    prof = get_adaptive_runtime_profile(cfg)
    model = resolve_ollama_model(cfg, prof)

    options: Dict[str, Any] = {"temperature": temperature}
    if prof.get("num_thread"):
        options["num_thread"] = prof["num_thread"]
    if prof.get("num_ctx"):
        options["num_ctx"] = prof["num_ctx"]
    if max_tokens is not None:
        options["num_predict"] = max_tokens

    payload: Dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": options,
        "keep_alive": prof.get("keep_alive", "5m"),
    }
    if system_prompt:
        payload["system"] = system_prompt
    if json_mode:
        payload["format"] = "json"

    effective_timeout = max(float(timeout), float(timeout) * float(prof.get("timeout_multiplier", 1.0)))
    try:
        res = requests.post(f"{host}/api/generate", json=payload, timeout=effective_timeout)
        res.raise_for_status()
        out = (res.json().get("response") or "").strip()
        if out:
            return out
    except Exception as e:
        logging.debug(f"[AI Router] Ollama request failed ({model}, tier={prof['tier']}): {e}")

    if not prefer_cloud:
        cloud_out = _query_cloud_llm(prompt, system_prompt, cfg, temperature, max_tokens or 600, json_mode, timeout)
        if cloud_out:
            return cloud_out

    return ""


def get_effective_run_limit(requested_limit: Optional[int], config: Optional[Dict[str, Any]] = None) -> Optional[int]:
    """Scale per-run portal apply caps smoothly on lower-tier laptops when auto_scale is active."""
    prof = get_adaptive_runtime_profile(config)
    cap = prof.get("portal_batch_cap")
    if cap is None:
        return requested_limit
    if requested_limit is None:
        return cap
    return min(int(requested_limit), int(cap))
