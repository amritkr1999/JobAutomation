#!/usr/bin/env python3
"""
Cross-platform OS, path, file-locking, binary-discovery, and stdio utilities.
Keeps macOS behavior identical while enabling native Windows and Linux support.
"""

import os
import re
import sys
import json
import shutil
import tempfile
import subprocess
from typing import Optional, List, Dict, Any

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"


def enable_utf8_stdio():
    """Ensure stdout/stderr can emit UTF-8 (including emojis) on Windows consoles."""
    if not IS_WINDOWS:
        return
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


enable_utf8_stdio()


def get_base_dir(caller_file: Optional[str] = None) -> str:
    """Resolve the JobAutomation repository root portably across OSes."""
    candidate = os.path.dirname(os.path.abspath(caller_file or __file__))
    markers = ("config.json", "config.example.json", "run_all.py")
    if any(os.path.exists(os.path.join(candidate, m)) for m in markers):
        return candidate
    return os.path.expanduser("~/Documents/JobAutomation")


def resolve_path(path_value: Optional[str], default_rel: str, base_dir: Optional[str] = None) -> str:
    """
    Resolve a configured or fallback path across macOS, Windows, and Linux.
    - Relative paths resolve against base_dir.
    - Missing macOS /Users/.../JobAutomation/... paths on Windows map into base_dir.
    """
    base = base_dir or get_base_dir()
    if not path_value:
        return os.path.normpath(os.path.join(base, default_rel))

    expanded = os.path.expanduser(str(path_value))
    if not os.path.isabs(expanded):
        return os.path.normpath(os.path.join(base, expanded))

    if IS_WINDOWS and not os.path.exists(expanded):
        normalized = expanded.replace("\\", "/")
        if normalized.startswith("/Users/") and "/JobAutomation/" in normalized:
            rel = normalized.split("/JobAutomation/", 1)[1]
            return os.path.normpath(os.path.join(base, rel))

    return expanded


def get_lock_path(lock_filename: str) -> str:
    """Return an OS-appropriate directory path for non-blocking lock files."""
    if not IS_WINDOWS and os.path.isdir("/tmp"):
        return os.path.join("/tmp", lock_filename)
    return os.path.join(tempfile.gettempdir(), lock_filename)


def acquire_nonblocking_lock(lock_path: str):
    """
    Acquire an exclusive non-blocking advisory lock across Unix (fcntl) and Windows (msvcrt).
    Returns the open lock file handle on success, or None if already locked.
    """
    lock_dir = os.path.dirname(os.path.abspath(lock_path))
    if lock_dir:
        os.makedirs(lock_dir, exist_ok=True)

    if IS_WINDOWS:
        import msvcrt
        lock_file = open(lock_path, "a+b")
        try:
            lock_file.seek(0, os.SEEK_END)
            if lock_file.tell() == 0:
                lock_file.write(b"0")
                lock_file.flush()
            lock_file.seek(0)
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            return lock_file
        except (BlockingIOError, PermissionError, IOError, OSError):
            try:
                lock_file.close()
            except Exception:
                pass
            return None
    else:
        import fcntl
        lock_file = open(lock_path, "w", encoding="utf-8")
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lock_file
        except (BlockingIOError, IOError, OSError):
            try:
                lock_file.close()
            except Exception:
                pass
            return None


def release_lock(lock_file):
    """Safely release and close a lock handle acquired via acquire_nonblocking_lock."""
    if lock_file is None:
        return
    try:
        if IS_WINDOWS:
            import msvcrt
            lock_file.seek(0)
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock_file, fcntl.LOCK_UN)
    except Exception:
        pass
    finally:
        try:
            lock_file.close()
        except Exception:
            pass


def resolve_chrome_executable(configured_path: Optional[str] = None) -> Optional[str]:
    """Return an existing Chrome binary path for the current OS, or None for Playwright Chromium."""
    if configured_path and os.path.exists(configured_path):
        return configured_path

    candidates: List[Optional[str]] = []
    if IS_MACOS:
        candidates.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    elif IS_WINDOWS:
        for env_var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            root = os.environ.get(env_var)
            if root:
                candidates.append(os.path.join(root, "Google", "Chrome", "Application", "chrome.exe"))
        candidates.extend([
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            shutil.which("chrome"),
            shutil.which("chrome.exe"),
        ])
    else:
        candidates.extend([
            shutil.which("google-chrome"),
            shutil.which("chromium"),
            shutil.which("chromium-browser"),
        ])

    for path in candidates:
        if path and os.path.exists(path):
            return path
    return None


def get_browser_user_agent() -> str:
    """Return a realistic Chrome User-Agent string matching the host OS."""
    if IS_WINDOWS:
        return (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/158.0.0.0 Safari/537.36"
        )
    if IS_MACOS:
        return (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/158.0.0.0 Safari/537.36"
        )
    return (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/158.0.0.0 Safari/537.36"
    )


def find_binary(name: str, extra_candidates: Optional[List[str]] = None) -> Optional[str]:
    """Locate an executable binary across PATH and OS-specific install paths."""
    candidates: List[Optional[str]] = [shutil.which(name)]
    if IS_WINDOWS:
        candidates.append(shutil.which(f"{name}.exe"))
    if extra_candidates:
        candidates.extend(extra_candidates)

    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            if IS_WINDOWS or os.access(candidate, os.X_OK):
                return candidate
    return None


def find_tesseract_executable() -> Optional[str]:
    """Locate the Tesseract OCR binary on macOS, Windows, or Linux."""
    extra: List[str] = []
    if IS_MACOS:
        extra.extend(["/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract"])
    elif IS_WINDOWS:
        for env_var in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
            root = os.environ.get(env_var)
            if root:
                extra.append(os.path.join(root, "Tesseract-OCR", "tesseract.exe"))
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            extra.append(os.path.join(local_app, "Programs", "Tesseract-OCR", "tesseract.exe"))
        extra.extend([
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        ])
    else:
        extra.extend(["/usr/bin/tesseract", "/usr/local/bin/tesseract"])
    return find_binary("tesseract", extra)


def configure_pytesseract(pytesseract_module) -> Optional[str]:
    """Set pytesseract.pytesseract.tesseract_cmd if a platform binary is discovered."""
    cmd = find_tesseract_executable()
    if cmd:
        pytesseract_module.pytesseract.tesseract_cmd = cmd
    return cmd


def open_file_in_os(file_path: str) -> bool:
    """Open a file with the OS default viewer (Preview on macOS, default app on Windows/Linux)."""
    if not file_path or not os.path.exists(file_path):
        return False
    try:
        if IS_MACOS:
            subprocess.run(["open", file_path], check=False)
            return True
        if IS_WINDOWS:
            os.startfile(os.path.normpath(file_path))
            return True
        subprocess.run(["xdg-open", file_path], check=False)
        return True
    except Exception:
        return False


def reveal_file_in_os(file_path: str) -> bool:
    """Reveal a file in Finder (macOS), Explorer (Windows), or file manager (Linux)."""
    if not file_path or not os.path.exists(file_path):
        return False
    try:
        if IS_MACOS:
            subprocess.run(["open", "-R", file_path], check=False)
            return True
        if IS_WINDOWS:
            subprocess.run(["explorer", "/select,", os.path.normpath(file_path)], check=False)
            return True
        subprocess.run(["xdg-open", os.path.dirname(os.path.abspath(file_path))], check=False)
        return True
    except Exception:
        return False


def load_runtime_config(base_dir: Optional[str] = None) -> Dict[str, Any]:
    """Load config.json from the repository root if available."""
    cfg_path = os.path.join(base_dir or get_base_dir(), "config.json")
    if os.path.exists(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            pass
    return {}


def load_master_resume_safe(caller_file: Optional[str] = None) -> Dict[str, Any]:
    """Load data/master_resume.json safely without crashing if missing or incomplete."""
    base_dir = get_base_dir(caller_file)
    mr_path = os.path.join(base_dir, "data", "master_resume.json")
    if os.path.exists(mr_path):
        try:
            with open(mr_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            pass
    return {}


def _flatten_core_skills(core_skills: Any, max_items: int = 12) -> List[str]:
    """Flatten dict/list/string core_skills structures into an ordered unique list."""
    items: List[str] = []
    if isinstance(core_skills, dict):
        for vals in core_skills.values():
            if isinstance(vals, list):
                items.extend(str(v).strip() for v in vals if str(v).strip())
            elif isinstance(vals, str) and vals.strip():
                items.extend(p.strip() for p in vals.split(",") if p.strip())
    elif isinstance(core_skills, list):
        items.extend(str(v).strip() for v in core_skills if str(v).strip())
    elif isinstance(core_skills, str) and core_skills.strip():
        items.extend(p.strip() for p in core_skills.split(",") if p.strip())

    seen = set()
    unique: List[str] = []
    for item in items:
        low = item.lower()
        if low not in seen:
            seen.add(low)
            unique.append(item)
        if len(unique) >= max_items:
            break
    return unique


_TECH_MARKERS = (
    "developer", "engineer", "architect", "devops", "sre", "programmer", "coder",
    "java", "spring", "react", "angular", "python", "fastapi", "kubernetes", "docker",
    "aws", "microservices", "typescript", "javascript", "node.js", "c++", "golang",
)


def is_tech_profile(role: str = "", skills: Optional[List[str]] = None) -> bool:
    """Detect whether the candidate profile belongs to software engineering vs non-tech/business roles."""
    haystack = f"{role or ''} {' '.join(skills or [])}".lower()
    if any(k in haystack for k in ("analyst", "finance", "account", "b.com", "bba", "operations", "sales", "hr", "human resource", "customer success", "service delivery")):
        # Allow explicitly technical roles like Software/Data Engineer to still classify as tech if dominant
        if not any(t in (role or "").lower() for t in ("software engineer", "developer", "devops", "solutions engineer", "forward deployed")):
            return False
    return any(m in haystack for m in _TECH_MARKERS)


def get_candidate_profile(config_or_profile: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Extract candidate profile dict from a config dict, profile dict, or config.json."""
    if isinstance(config_or_profile, dict):
        if "profile" in config_or_profile and isinstance(config_or_profile["profile"], dict):
            return config_or_profile["profile"]
        if any(k in config_or_profile for k in ("full_name", "email", "phone", "linkedin", "github", "default_role_title", "default_title")):
            return config_or_profile
    return load_runtime_config().get("profile", {})


def get_candidate_identity(config_or_profile: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Return normalized candidate identity, degree, role, and skill fields from
    config.json merged with data/master_resume.json, using domain-neutral fallbacks.
    """
    cfg = config_or_profile if isinstance(config_or_profile, dict) and "profile" in config_or_profile else load_runtime_config()
    prof = get_candidate_profile(config_or_profile)
    email_cfg = cfg.get("email", {}) if isinstance(cfg, dict) else {}
    cold_cfg = cfg.get("cold_email", {}) if isinstance(cfg, dict) else {}
    naukri_cfg = cfg.get("naukri", {}) if isinstance(cfg, dict) else {}
    if isinstance(config_or_profile, dict) and isinstance(config_or_profile.get("master_resume"), dict):
        mr = config_or_profile.get("master_resume")
    else:
        mr = load_master_resume_safe()
        prof_email = (prof.get("email") or email_cfg.get("sender_email") or "").strip().lower()
        mr_email = (mr.get("personal_info", {}) or {}).get("email", "").strip().lower()
        if prof_email and mr_email and prof_email != mr_email and not prof_email.startswith("your_"):
            mr = {}
    mr_p = mr.get("personal_info", {}) if isinstance(mr, dict) else {}
    mr_edu = mr.get("education_and_certifications", {}) if isinstance(mr, dict) else {}
    mr_summaries = mr.get("summaries", {}) if isinstance(mr, dict) else {}

    full_name = (prof.get("full_name") or mr_p.get("full_name") or email_cfg.get("sender_name") or "Candidate").strip()
    parts = full_name.split()
    first_name = parts[0] if parts else "Candidate"
    last_name = parts[-1] if len(parts) > 1 else ""

    default_role = (
        prof.get("default_role_title")
        or prof.get("default_title")
        or mr_p.get("default_title")
        or cold_cfg.get("default_role_title")
        or "Working Professional"
    ).strip()

    skills_raw = prof.get("core_skills") or prof.get("tech_stack") or mr.get("core_skills")
    skills_list = _flatten_core_skills(skills_raw, max_items=60)
    if not skills_list:
        skills_list = ["Communication", "Problem Solving", "Stakeholder Coordination", "Reporting"]
    core_skills_str = ", ".join(skills_list[:6])

    total_exp = str(prof.get("total_experience") or prof.get("total_exp") or mr_p.get("total_experience") or "2+ Years").strip()
    relevant_exp = str(prof.get("relevant_experience") or prof.get("relevant_exp") or mr_p.get("relevant_experience") or total_exp).strip()
    notice = str(prof.get("notice_period") or mr_p.get("notice_period") or "Immediate / 15 days").strip()
    highest_degree = str(
        prof.get("highest_degree")
        or prof.get("degree")
        or mr_edu.get("degree")
        or ""
    ).strip()
    industry = str(prof.get("industry") or prof.get("domain") or "").strip()
    if not industry:
        industry = "Software Engineering" if is_tech_profile(default_role, skills_list) else "Corporate & Services"

    default_headline = (
        prof.get("default_headline")
        or (naukri_cfg.get("profile_refresh", {}) or {}).get("default_headline")
        or f"{default_role} | {total_exp} | {', '.join(skills_list[:5])} | Notice: {notice}"
    ).strip()

    summary_pitch = str(
        prof.get("default_pitch")
        or mr_summaries.get("default")
        or f"{default_role} with {total_exp} of experience skilled in {core_skills_str}."
    ).strip()

    target_roles = prof.get("target_roles") if isinstance(prof.get("target_roles"), list) else []
    target_roles = [str(r).strip() for r in target_roles if str(r).strip()]
    if not target_roles:
        target_roles = [default_role]

    return {
        "full_name": full_name,
        "first_name": first_name,
        "last_name": last_name,
        "email": (prof.get("email") or mr_p.get("email") or email_cfg.get("sender_email") or "candidate@example.com").strip(),
        "phone": (prof.get("phone") if "phone" in prof else mr_p.get("phone", "")).strip(),
        "location": (prof.get("current_location") or prof.get("location") or mr_p.get("location") or "Bengaluru, India").strip(),
        "current_company": (prof.get("current_company") or mr_p.get("current_company") or "Current Organization").strip(),
        "total_experience": total_exp,
        "relevant_experience": relevant_exp,
        "notice_period": notice,
        "linkedin": (prof.get("linkedin") if "linkedin" in prof else mr_p.get("linkedin", "")).strip(),
        "github": (prof.get("github") if "github" in prof else mr_p.get("github", "")).strip(),
        "portfolio": (prof.get("portfolio") or prof.get("website") or mr_p.get("portfolio") or "").strip(),
        "default_role": default_role,
        "highest_degree": highest_degree,
        "industry": industry,
        "core_skills": core_skills_str,
        "tech_stack": core_skills_str,
        "skills_list": skills_list,
        "headline": default_headline,
        "summary_pitch": summary_pitch,
        "target_roles": target_roles,
        "is_tech": is_tech_profile(default_role, skills_list),
        "slug": get_candidate_slug(prof),
    }


def get_default_queries(config: Optional[Dict[str, Any]] = None, portal_key: Optional[str] = None) -> List[str]:
    """Return configured search queries for a portal, falling back dynamically to the user's target roles."""
    cfg = config if isinstance(config, dict) else load_runtime_config()
    if portal_key and isinstance(cfg.get(portal_key), dict):
        p_cfg = cfg[portal_key]
        q = (p_cfg.get("search") or {}).get("queries") or p_cfg.get("queries")
        if isinstance(q, list) and any(str(x).strip() for x in q):
            return [str(x).strip() for x in q if str(x).strip()]

    ident = get_candidate_identity(cfg)
    return list(ident["target_roles"]) or [ident["default_role"]]


def get_master_highlights(max_items: int = 3, config_or_profile: Optional[Dict[str, Any]] = None) -> List[str]:
    """Extract top accomplishment bullets from matching data/master_resume.json for email/reply grounding."""
    mr = load_master_resume_safe()
    if isinstance(config_or_profile, dict):
        prof = get_candidate_profile(config_or_profile)
        prof_email = (prof.get("email") or (config_or_profile.get("email", {}) or {}).get("sender_email") or "").strip().lower()
        mr_email = (mr.get("personal_info", {}) or {}).get("email", "").strip().lower()
        if prof_email and mr_email and prof_email != mr_email and not prof_email.startswith("your_"):
            return []
    bullets: List[str] = []
    for exp in mr.get("experience", []) if isinstance(mr.get("experience"), list) else []:
        for b in exp.get("bullets", []):
            text = b.get("text", "").strip() if isinstance(b, dict) else str(b).strip()
            if text and text not in bullets:
                bullets.append(text)
            if len(bullets) >= max_items:
                return bullets
    return bullets


def format_social_links(ident: Dict[str, Any], sep: str = " | ") -> str:
    """Build LinkedIn / GitHub / Portfolio link line omitting empty fields."""
    links: List[str] = []
    if ident.get("linkedin"):
        links.append(f"LinkedIn: {ident['linkedin']}")
    if ident.get("github"):
        links.append(f"GitHub: {ident['github']}")
    if ident.get("portfolio"):
        links.append(f"Portfolio: {ident['portfolio']}")
    return sep.join(links)


def format_contact_block(ident: Dict[str, Any], phone_override: Optional[str] = None, include_role: bool = False) -> str:
    """Build multi-line plain-text email/reply signature omitting blank social URLs."""
    lines: List[str] = [ident.get("full_name", "Candidate")]
    if include_role and ident.get("default_role"):
        lines.append(ident["default_role"])
    phone = phone_override if phone_override is not None else ident.get("phone", "")
    if phone:
        lines.append(f"Mobile: {phone}")
    if ident.get("email"):
        lines.append(f"Email: {ident['email']}")
    if ident.get("linkedin"):
        lines.append(f"LinkedIn: {ident['linkedin']}")
    if ident.get("github"):
        lines.append(f"GitHub: {ident['github']}")
    if ident.get("portfolio"):
        lines.append(f"Portfolio: {ident['portfolio']}")
    return "\n".join(lines)


def get_candidate_slug(config_or_profile: Optional[Dict[str, Any]] = None) -> str:
    """Return an uppercase filesystem-safe candidate name prefix (e.g. 'AMRIT_KUMAR' or 'ALEX_MERCER')."""
    prof = get_candidate_profile(config_or_profile)
    full_name = (prof.get("full_name") or "").strip()
    if not full_name:
        return "CANDIDATE"
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", full_name).strip("_").upper()
    return slug or "CANDIDATE"


def get_candidate_resume_filename(config_or_profile: Optional[Dict[str, Any]] = None, company: Optional[str] = None) -> str:
    """Build candidate-specific PDF resume filename using config profile name."""
    slug = get_candidate_slug(config_or_profile)
    if company:
        clean_co = re.sub(r"[^a-zA-Z0-9_-]", "_", company.strip()).strip("_")
        if clean_co:
            return f"{slug}_{clean_co}_Resume.pdf"
    return f"{slug}_Resume.pdf"


def get_candidate_cover_letter_filename(config_or_profile: Optional[Dict[str, Any]] = None) -> str:
    """Build candidate-specific cover letter PDF filename using config profile name."""
    return f"{get_candidate_slug(config_or_profile)}_COVER_LETTER.pdf"
