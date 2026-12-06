#!/usr/bin/env python3
"""
setup_wizard.py — Automated Setup & Domain-Agnostic Onboarding Wizard
Initializes configuration, verifies system dependencies, checks host hardware,
and lets new users from any degree or profession (BBA, B.Com, Finance, Operations,
Analytics, Sales, HR, Service Industry, or Engineering) select presets or create
their own defaults for config.json, data/master_resume.json, and data/qa_memory.json.
"""

import os
import sys
import shutil
import json
import argparse
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional, List

import domain_presets
import platform_utils

BASE_DIR = Path(__file__).resolve().parent


def print_header(title: str):
    print("\n" + "=" * 64)
    print(f"  {title}")
    print("=" * 64)


def _safe_input(prompt_text: str, default: str = "", non_interactive: bool = False) -> str:
    """Prompt user cleanly, returning default when empty or non-interactive."""
    if non_interactive:
        return default
    try:
        val = input(prompt_text).strip()
        return val if val else default
    except (EOFError, KeyboardInterrupt):
        return default


def check_python_version():
    print("[1/5] Checking Python environment...")
    major, minor = sys.version_info.major, sys.version_info.minor
    if major < 3 or (major == 3 and minor < 9):
        print(f"❌ Error: Python 3.9 or higher is required. Found: Python {major}.{minor}")
        sys.exit(1)
    print(f"✅ Python {major}.{minor}.{sys.version_info.micro} detected.")


def check_dependencies(non_interactive: bool = False):
    print("\n[2/5] Checking required Python dependencies...")
    requirements_file = BASE_DIR / "requirements.txt"
    if not requirements_file.exists():
        print("⚠️ requirements.txt not found. Skipping dependency check.")
        return

    missing = []
    packages = [
        ("playwright", "playwright"),
        ("requests", "requests"),
        ("reportlab", "reportlab"),
        ("pypdf", "pypdf"),
        ("fitz", "PyMuPDF"),
        ("PIL", "Pillow"),
        ("pytesseract", "pytesseract"),
    ]
    for mod_name, pkg_name in packages:
        try:
            __import__(mod_name)
        except ImportError:
            missing.append(pkg_name)

    if missing:
        print(f"⚠️ Missing packages: {', '.join(missing)}")
        install = _safe_input("Would you like to install them now? (y/n): ", default="n", non_interactive=non_interactive).lower()
        if install == "y":
            print("Installing dependencies...")
            subprocess.run([sys.executable, "-m", "pip", "install", "-r", str(requirements_file)], check=True)
            print("✅ Dependencies installed.")
            print("Installing Playwright Chromium browser binary...")
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
            print("✅ Playwright browser installed.")
        else:
            print("Please run: pip install -r requirements.txt && playwright install chromium")
    else:
        print("✅ All core Python dependencies are installed.")


def initialize_directories():
    print("\n[3/5] Initializing local runtime directories...")
    directories = [
        BASE_DIR / "logs",
        BASE_DIR / "output",
        BASE_DIR / "dropzone",
        BASE_DIR / "browser_profile",
        BASE_DIR / "data",
        BASE_DIR / "templates",
    ]
    for d in directories:
        d.mkdir(parents=True, exist_ok=True)
    print("✅ Runtime folders verified.")


def _select_preset_interactive(preset_key: Optional[str], non_interactive: bool) -> Dict[str, Any]:
    """Let user pick a profession/degree starter preset or custom track."""
    if preset_key:
        chosen = domain_presets.get_preset_by_key(preset_key)
        print(f"   📌 Selected preset: {chosen['label']}")
        return chosen

    if non_interactive:
        return domain_presets.get_preset_by_key("custom")

    print("\n   Choose your career track / degree preset (press Enter for Custom):")
    for idx, p in enumerate(domain_presets.DOMAIN_PRESETS, 1):
        print(f"     {idx}. {p['label']}")

    raw_choice = _safe_input(
        f"   Select preset [1-{len(domain_presets.DOMAIN_PRESETS)}] (default {len(domain_presets.DOMAIN_PRESETS)} Custom): ",
        default=str(len(domain_presets.DOMAIN_PRESETS)),
        non_interactive=non_interactive,
    )
    try:
        idx = int(raw_choice)
        if 1 <= idx <= len(domain_presets.DOMAIN_PRESETS):
            chosen = dict(domain_presets.DOMAIN_PRESETS[idx - 1])
            print(f"   ✅ Selected: {chosen['label']}")
            return chosen
    except ValueError:
        pass
    return domain_presets.get_preset_by_key("custom")


def _apply_preset_and_details(
    cfg_data: Dict[str, Any],
    preset: Dict[str, Any],
    answers: Dict[str, Any],
) -> Dict[str, Any]:
    """Merge selected preset and user-supplied personal/role defaults into config dict."""
    full_name = answers["full_name"]
    email = answers["email"]
    phone = answers["phone"]
    location = answers["location"]
    highest_degree = answers["highest_degree"]
    role = answers["default_role"]
    company = answers["current_company"]
    total_exp = answers["total_experience"]
    rel_exp = answers["relevant_experience"]
    notice = answers["notice_period"]
    core_skills: List[str] = answers["core_skills"]
    target_roles: List[str] = answers["target_roles"]
    linkedin = answers["linkedin"]
    github = answers["github"]
    portfolio = answers["portfolio"]

    skills_preview = ", ".join(core_skills[:5])
    headline = (
        f"{role} | {total_exp} | {skills_preview} | {highest_degree} | Notice: {notice}"
        if highest_degree
        else f"{role} | {total_exp} | {skills_preview} | Notice: {notice}"
    )
    pitch = (
        f"{role} with {total_exp} of experience in {preset['industry']} "
        f"skilled in {', '.join(core_skills[:4])}. Available in {notice}."
    )

    profile = cfg_data.setdefault("profile", {})
    profile.update({
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "location": location,
        "current_location": location,
        "current_company": company,
        "default_role_title": role,
        "highest_degree": highest_degree,
        "industry": preset["industry"],
        "core_skills": core_skills,
        "target_roles": target_roles,
        "total_experience": total_exp,
        "relevant_experience": rel_exp,
        "notice_period": notice,
        "default_headline": headline,
        "default_pitch": pitch,
        "linkedin": linkedin,
        "github": github,
        "portfolio": portfolio,
    })
    profile.setdefault("approved_projects", [])

    email_cfg = cfg_data.setdefault("email", {})
    if email_cfg.get("sender_email", "").startswith("your_"):
        email_cfg["sender_email"] = email
    if email_cfg.get("sender_name", "").startswith("Your "):
        email_cfg["sender_name"] = full_name

    cfg_data.setdefault("cold_email", {})["default_role_title"] = role

    excluded = preset.get("excluded_titles") or []
    locs = [location, "Remote"] if location else ["Bengaluru", "Remote"]

    for portal in ("naukri", "indeed", "shine", "foundit", "wellfound", "jobgether"):
        p_cfg = cfg_data.setdefault(portal, {})
        s_cfg = p_cfg.setdefault("search", {})
        s_cfg["queries"] = list(target_roles)
        s_cfg["locations"] = list(locs)
        if excluded:
            s_cfg["excluded_title_keywords"] = list(excluded)

    cfg_data.setdefault("naukri", {}).setdefault("profile_refresh", {})["default_headline"] = headline
    cfg_data.setdefault("wellfound", {}).setdefault("search", {})["default_pitch_note"] = pitch
    cfg_data.setdefault("jobgether", {}).setdefault("search", {})["default_cover_note"] = pitch

    if "workday" in cfg_data and isinstance(cfg_data["workday"], dict):
        cfg_data["workday"]["queries"] = list(target_roles)
        cfg_data["workday"]["locations"] = list(locs)
        if excluded:
            cfg_data["workday"]["excluded_title_keywords"] = list(excluded)

    li_cfg = cfg_data.setdefault("linkedin", {})
    li_search = li_cfg.setdefault("search", {})
    li_search["queries"] = list(target_roles)
    li_search["locations"] = list(locs)
    li_search["harvester_queries"] = [
        f'we are hiring "{q}" (email OR "share CV")' for q in target_roles[:3]
    ]
    outreach_cfg = li_search.setdefault("outreach", {})
    outreach_cfg["target_roles"] = list(target_roles)
    role_lower = role.lower()
    outreach_cfg["existing_templates"] = {
        "agency_recruiter": (
            f"Hi {{first_name}}, hope you're doing well! Great staying connected on LinkedIn. "
            f"I'm a {role} with {total_exp} of experience in {skills_preview}, actively exploring new opportunities. "
            f"Please keep me in mind for relevant openings at {{company}} or across your client network. Best regards!"
        ),
        "hiring_manager": (
            f"Hi {{first_name}}, hope you're doing well! Great being connected with you on LinkedIn. "
            f"I'm a {role} with {total_exp} of experience ({skills_preview}) and would love to stay on your radar "
            f"for any relevant openings on your team at {{company}}. Best regards!"
        ),
        "referral_lead": (
            f"Hi {{first_name}}, hope you're doing well! Since we're connected here on LinkedIn, I wanted to reach out—"
            f"I'm exploring {role_lower} roles ({total_exp}, {skills_preview}). If there are any matching openings "
            f"at {{company}}, I'd appreciate a quick pointer. Best regards!"
        ),
        "default": (
            f"Hi {{first_name}}, hope you're doing well! Great staying connected on LinkedIn. "
            f"I'm a {role} with {total_exp} of experience in {skills_preview}, exploring new opportunities. "
            f"Would appreciate keeping in touch if any relevant roles come up at {{company}}. Best regards!"
        ),
    }
    outreach_cfg["templates"] = {
        "agency_recruiter": (
            f"Hi {{first_name}}, thanks for connecting! I'm a {role} with {total_exp} of experience in {skills_preview} "
            f"(notice: {notice}). Would love to stay on your radar for upcoming roles at {{company}} or with your clients!"
        ),
        "hiring_manager": (
            f"Hi {{first_name}}, thanks for connecting! I'm a {role} with {total_exp} of experience in {skills_preview}. "
            f"Always glad to connect with leaders at {{company}} and stay in touch for relevant team opportunities. Best regards!"
        ),
        "default": (
            f"Hi {{first_name}}, thanks for connecting! As a {role} specializing in {skills_preview}, "
            f"I'd love to stay connected for relevant opportunities. Best regards!"
        ),
    }
    return cfg_data


def _build_master_resume_from_onboarding(preset: Dict[str, Any], answers: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a tailored data/master_resume.json structure matching the user's degree and domain."""
    role = answers["default_role"]
    skills_list: List[str] = answers["core_skills"]
    skills_str = ", ".join(skills_list[:6])
    exp = answers["total_experience"]
    degree = answers["highest_degree"] or preset["default_degree"]

    skill_buckets = dict(preset.get("skill_categories") or {})
    if skills_list:
        skill_buckets["Primary Skills & Competencies"] = list(skills_list)

    bullets = [
        {"text": b, "tags": [s.lower() for s in skills_list[:5]]}
        for b in (preset.get("sample_bullets") or [])
    ]

    return {
        "personal_info": {
            "full_name": answers["full_name"],
            "default_title": role,
            "phone": answers["phone"],
            "email": answers["email"],
            "location": answers["location"],
            "current_location": answers["location"],
            "notice_period": answers["notice_period"],
            "total_experience": exp,
            "relevant_experience": answers["relevant_experience"],
            "current_company": answers["current_company"],
            "linkedin": answers["linkedin"],
            "github": answers["github"],
            "portfolio": answers["portfolio"],
        },
        "summaries": {
            "default": (
                f"Results-driven {role} ({degree}) with {exp} of experience in {preset['industry']}. "
                f"Skilled in {skills_str}, delivering measurable accuracy, operational efficiency, and stakeholder value."
            )
        },
        "core_skills": skill_buckets,
        "experience": [
            {
                "id": "current_org",
                "company": answers["current_company"],
                "title": role,
                "period": "Present",
                "location": answers["location"],
                "bullets": bullets,
            }
        ],
        "projects": [preset["project_sample"]] if preset.get("project_sample") else [],
        "education_and_certifications": {
            "degree": degree,
            "institution": "University / College",
            "period": "Graduated",
            "certifications": list(preset.get("certification_examples") or []),
        },
    }


def _seed_qa_memory(answers: Dict[str, Any], preset: Dict[str, Any], overwrite: bool = False):
    """Create or update starter data/qa_memory.json without hardcoded developer defaults."""
    qa_path = BASE_DIR / "data" / "qa_memory.json"
    if qa_path.exists() and not overwrite:
        return

    skills_str = ", ".join(answers["core_skills"][:6])
    role = answers["default_role"]
    qa_seed = {
        "current designation": role,
        "current job title": role,
        "current company": answers["current_company"],
        "total years of experience": answers["total_experience"],
        "notice period": answers["notice_period"],
        "highest qualification": answers["highest_degree"] or preset["default_degree"],
        "key skills": skills_str,
        "why do you want to join": (
            f"I am excited to contribute my {answers['total_experience']} of experience as a {role} "
            f"with strengths in {skills_str} to drive measurable impact and grow with your organization."
        ),
    }
    try:
        with open(qa_path, "w", encoding="utf-8") as f:
            json.dump(qa_seed, f, indent=2)
        print("✅ Seeded domain-matched screening Q&A in data/qa_memory.json.")
    except Exception as e:
        print(f"⚠️ Could not write data/qa_memory.json: {e}")


def initialize_configurations(
    preset_key: Optional[str] = None,
    reconfigure: bool = False,
    non_interactive: bool = False,
):
    print("\n[4/5] Configuring personal profile, degree/role track & templates...")
    config_file = BASE_DIR / "config.json"
    example_config = BASE_DIR / "config.example.json"
    master_resume = BASE_DIR / "data" / "master_resume.json"
    example_resume = BASE_DIR / "data" / "master_resume.example.json"

    template_pairs = [
        ("resume_template.txt", "resume_template.example.txt"),
        ("cover_letter_template.txt", "cover_letter_template.example.txt"),
    ]
    for target_name, example_name in template_pairs:
        target_path = BASE_DIR / "templates" / target_name
        example_path = BASE_DIR / "templates" / example_name
        if not target_path.exists() and example_path.exists():
            shutil.copy(example_path, target_path)
            print(f"✅ Created templates/{target_name} from template.")

    should_customize = (not config_file.exists()) or reconfigure or bool(preset_key)

    if config_file.exists() and not should_customize:
        print("✅ Existing config.json detected (use `python setup_wizard.py --reconfigure` to switch domain/role defaults).")
        if not master_resume.exists() and example_resume.exists():
            shutil.copy(example_resume, master_resume)
            print("✅ Created data/master_resume.json from template.")
        else:
            print("✅ Existing data/master_resume.json detected.")
        return

    # Load base config from existing config.json or config.example.json
    cfg_data: Dict[str, Any] = {}
    if config_file.exists():
        with open(config_file, "r", encoding="utf-8") as f:
            cfg_data = json.load(f)
    elif example_config.exists():
        with open(example_config, "r", encoding="utf-8") as f:
            cfg_data = json.load(f)
    else:
        print("⚠️ config.example.json not found.")
        return

    preset = _select_preset_interactive(preset_key, non_interactive=non_interactive)

    # Interactive prompt for user defaults (press Enter to keep preset/existing defaults)
    existing_prof = cfg_data.get("profile", {}) if isinstance(cfg_data, dict) else {}
    def_name = existing_prof.get("full_name") if existing_prof.get("full_name") not in (None, "", "Your Full Name") else "Your Full Name"
    def_email = existing_prof.get("email") if existing_prof.get("email") not in (None, "", "your_email@gmail.com") else "your_email@gmail.com"
    def_phone = existing_prof.get("phone") or "+91-9876543210"
    def_loc = existing_prof.get("location") or "Bengaluru, India"
    def_company = existing_prof.get("current_company") if existing_prof.get("current_company") not in (None, "", "Current Tech Corp", "Current Organization") else "Current Organization"

    if not non_interactive:
        print("\n   Enter your personal & role details (press Enter to keep suggested defaults):")

    full_name = _safe_input(f"   • Full Name [{def_name}]: ", def_name, non_interactive)
    email = _safe_input(f"   • Email [{def_email}]: ", def_email, non_interactive)
    phone = _safe_input(f"   • Phone [{def_phone}]: ", def_phone, non_interactive)
    location = _safe_input(f"   • City / Location [{def_loc}]: ", def_loc, non_interactive)
    highest_degree = _safe_input(
        f"   • Degree / Qualification [{preset['default_degree']}]: ",
        preset["default_degree"],
        non_interactive,
    )
    default_role = _safe_input(
        f"   • Current / Target Role [{preset['default_role']}]: ",
        preset["default_role"],
        non_interactive,
    )
    current_company = _safe_input(f"   • Current Organization [{def_company}]: ", def_company, non_interactive)
    total_exp = _safe_input("   • Total Experience [2+ Years]: ", "2+ Years", non_interactive)
    notice_period = _safe_input("   • Notice Period [15 days]: ", "15 days", non_interactive)

    skills_default_str = ", ".join(preset["core_skills"])
    skills_raw = _safe_input(f"   • Top Skills (comma-separated) [{skills_default_str}]: ", skills_default_str, non_interactive)
    core_skills = [s.strip() for s in skills_raw.split(",") if s.strip()] or list(preset["core_skills"])

    roles_default_str = ", ".join(preset["target_roles"])
    roles_raw = _safe_input(f"   • Target Job Search Titles [{roles_default_str}]: ", roles_default_str, non_interactive)
    target_roles = [r.strip() for r in roles_raw.split(",") if r.strip()] or list(preset["target_roles"])

    linkedin = _safe_input(
        f"   • LinkedIn URL [{existing_prof.get('linkedin', '')}]: ",
        existing_prof.get("linkedin", ""),
        non_interactive,
    )
    github_prompt = "   • GitHub URL (optional — press Enter to skip if non-tech): "
    github = _safe_input(github_prompt, existing_prof.get("github", "") if preset["key"] == "software_engineering" else "", non_interactive)
    portfolio = _safe_input("   • Portfolio / Website URL (optional): ", "", non_interactive)

    answers = {
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "location": location,
        "highest_degree": highest_degree,
        "default_role": default_role,
        "current_company": current_company,
        "total_experience": total_exp,
        "relevant_experience": total_exp,
        "notice_period": notice_period,
        "core_skills": core_skills,
        "target_roles": target_roles,
        "linkedin": linkedin,
        "github": github,
        "portfolio": portfolio,
    }

    cfg_data = _apply_preset_and_details(cfg_data, preset, answers)

    try:
        import hardware_profiler
        prof = hardware_profiler.get_adaptive_runtime_profile(cfg_data)
        cfg_data.setdefault("ollama", {})["model"] = prof["recommended_model"]
        cfg_data["ollama"]["auto_scale"] = True
        print(f"   ⚙️ Auto-tuned ollama.model -> '{prof['recommended_model']}' for {prof['tier']} hardware tier.")
    except Exception:
        pass

    with open(config_file, "w", encoding="utf-8") as cf:
        json.dump(cfg_data, cf, indent=2)
    print(f"✅ Saved tailored config.json for {default_role} ({highest_degree}).")

    should_write_resume = (not master_resume.exists())
    if master_resume.exists() and reconfigure:
        overwrite_res = _safe_input(
            "   Update data/master_resume.json structure with your selected preset too? (y/n) [n]: ",
            default="n",
            non_interactive=non_interactive,
        ).lower()
        should_write_resume = overwrite_res == "y"

    if should_write_resume:
        mr_data = _build_master_resume_from_onboarding(preset, answers)
        with open(master_resume, "w", encoding="utf-8") as rf:
            json.dump(mr_data, rf, indent=2)
        print(f"✅ Generated data/master_resume.json tailored to {default_role} ({highest_degree}).")

    _seed_qa_memory(answers, preset, overwrite=reconfigure)


def check_hardware_profile(non_interactive: bool = False):
    print("\n[5/5] Inspecting system hardware & adaptive AI tier...")
    try:
        import hardware_profiler
        prof = hardware_profiler.get_adaptive_runtime_profile()
        specs = prof["specs"]
        reqs = prof["requirements"]

        print(f"   • CPU Cores / Arch:   {specs['cpu_cores']} threads ({specs['arch']})")
        print(f"   • System RAM:         {specs['total_ram_gb']} GB total (~{specs['available_ram_gb']} GB free)")
        print(f"   • Accelerator:        {specs['gpu_name']}" + (f" ({specs['vram_gb']} GB)" if specs['has_gpu'] else ""))
        print(f"   • Free Storage:       {specs['free_disk_gb']} GB")
        print(f"   • Adaptive Tier:      {prof['tier']} — {prof['description']}")
        print(f"   • Target AI Model:    {prof['recommended_model']} (keep_alive={prof['keep_alive']}, num_ctx={prof['num_ctx']})")

        for b in reqs["blockers"]:
            print(f"   ❌ Minimum Spec Gap: {b}")
        for w in reqs["warnings"]:
            print(f"   ⚠️ Advisory: {w}")

        if not reqs["meets_minimum"]:
            print("   👉 Tip: Configure 'ai_cloud' (Groq or Gemini API key) in config.json for zero-load AI generation.")
        elif shutil.which("ollama"):
            installed = hardware_profiler.get_installed_ollama_models()
            rec = prof["recommended_model"]
            if not any(m.lower().startswith(rec.split(":")[0].lower()) for m in installed):
                ans = _safe_input(
                    f"\nOllama detected, but '{rec}' is not pulled yet. Pull '{rec}' now? (y/n) [n]: ",
                    default="n",
                    non_interactive=non_interactive,
                ).lower()
                if ans == "y":
                    subprocess.run(["ollama", "pull", rec], check=False)
        else:
            print(f"   ℹ️ Ollama CLI not found. Install Ollama and run `ollama pull {prof['recommended_model']}` (or set `ai_cloud` in config.json).")
    except Exception as e:
        print(f"⚠️ Hardware inspection notice: {e}")


def final_summary():
    print_header("Setup Complete!")
    print("""
Your JobAutomation engine is ready.

Next steps:
1. Review data/master_resume.json and replace placeholder work bullets with your real experience & achievements.
2. Add your Gmail App Password / Telegram details in config.json (if sending emails or Telegram alerts).
3. Authenticate portal browser sessions once:
   • Login all portals:      python run_all.py --login-all
4. Start the dashboard or run checks:
   • Launch Web Dashboard:   python dashboard.py --open
   • Run Unified CLI:        python run_all.py --status
   • Dry-Run Application:    python run_all.py --dry-run
   • Switch Track Anytime:   python setup_wizard.py --reconfigure
""")


def main():
    parser = argparse.ArgumentParser(description="JobAutomation Domain-Agnostic Onboarding Wizard")
    parser.add_argument(
        "--preset",
        choices=[p["key"] for p in domain_presets.DOMAIN_PRESETS],
        help="Optional starter preset key (finance_accounting, operations_service, business_analyst, sales_client_success, hr_talent, software_engineering, custom).",
    )
    parser.add_argument("--reconfigure", action="store_true", help="Re-run profile/preset onboarding on an existing config.json.")
    parser.add_argument("--non-interactive", action="store_true", help="Accept preset/default answers without prompting.")
    args = parser.parse_args()

    print_header("JobAutomation Setup & Onboarding Wizard")
    check_python_version()
    check_dependencies(non_interactive=args.non_interactive)
    initialize_directories()
    initialize_configurations(
        preset_key=args.preset,
        reconfigure=args.reconfigure,
        non_interactive=args.non_interactive,
    )
    check_hardware_profile(non_interactive=args.non_interactive)
    final_summary()


if __name__ == "__main__":
    main()
