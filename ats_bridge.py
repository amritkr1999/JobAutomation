#!/usr/bin/env python3
"""
ATS Bridge & Universal External URL Classifier
Intelligently detects, unshortens, and routes external application links to:
  1. Greenhouse ATS Engine (greenhouse_agent.py)
  2. Workday ATS Engine (workday_agent.py)
  3. Google Forms & Microsoft Forms Engine (forms_agent.py)
Supports:
  - Direct Greenhouse URLs (*.greenhouse.io/*, ?gh_jid=...)
  - Direct Workday URLs (*.myworkdayjobs.com/*)
  - Direct Google Forms URLs (forms.gle/*, docs.google.com/forms/*)
  - Direct Microsoft Forms URLs (forms.office.com/*, forms.microsoft.com/*)
  - Shortened URLs (lnkd.in, bit.ly, t.co, etc.) expanded via HTTP HEAD/GET
  - Dropzone ticket generation and direct dispatch
"""

import os
import re
import json
import logging
from urllib.parse import urlparse

import requests
import platform_utils

BASE_DIR = platform_utils.get_base_dir(__file__)

GREENHOUSE_REGEX = re.compile(
    r'https?://(?:[a-zA-Z0-9\-]+\.)*greenhouse\.io/[^\s\'"<>\)]+|https?://[^\s\'"<>\)]+[?&]gh_jid=\d+',
    re.IGNORECASE
)

WORKDAY_REGEX = re.compile(
    r'https?://[^\s\'"<>\)]+\.myworkdayjobs\.com/[^\s\'"<>\)]+',
    re.IGNORECASE
)

GOOGLE_FORMS_REGEX = re.compile(
    r'https?://(?:forms\.gle/[A-Za-z0-9_\-]+|(?:docs\.)?google\.com/forms/[^\s\'"<>\)]+)',
    re.IGNORECASE
)

MS_FORMS_REGEX = re.compile(
    r'https?://(?:forms\.office\.com/[^\s\'"<>\)]+|forms\.microsoft\.com/[^\s\'"<>\)]+|forms\.cloud\.microsoft/[^\s\'"<>\)]+)',
    re.IGNORECASE
)

KNOWN_SHORTENERS = {
    'lnkd.in', 'bit.ly', 't.co', 'tinyurl.com', 'rb.gy', 'goo.gl',
    'ow.ly', 'buff.ly', 'is.gd', 'cutt.ly', 'shorturl.at'
}

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/158.0.0.0 Safari/537.36"
)


def clean_url(url: str) -> str:
    """Strip trailing punctuation from extracted URL."""
    if not url:
        return ""
    return url.rstrip('.,;)]\'>"')


def detect_direct_ats_url(text: str):
    """
    Scan text for direct Greenhouse, Workday, Google Forms, or Microsoft Forms job URLs.
    Returns (ats_type, url) or (None, None).
    """
    if not text:
        return None, None

    # Normalize potential OCR spacing artifacts in URLs: e.g. "forms. gle /" -> "forms.gle/"
    norm_text = re.sub(r'forms\s*\.\s*gle\s*/\s*', 'forms.gle/', text, flags=re.IGNORECASE)
    norm_text = re.sub(r'docs\s*\.\s*google\s*\.\s*com\s*/\s*forms\s*/', 'docs.google.com/forms/', norm_text, flags=re.IGNORECASE)
    norm_text = re.sub(r'forms\s*\.\s*office\s*\.\s*com\s*/\s*', 'forms.office.com/', norm_text, flags=re.IGNORECASE)
    norm_text = re.sub(r'forms\s*\.\s*microsoft\s*\.\s*com\s*/\s*', 'forms.microsoft.com/', norm_text, flags=re.IGNORECASE)

    gh_match = GREENHOUSE_REGEX.search(norm_text)
    if gh_match:
        return "greenhouse", clean_url(gh_match.group(0))

    wd_match = WORKDAY_REGEX.search(norm_text)
    if wd_match:
        return "workday", clean_url(wd_match.group(0))

    gf_match = GOOGLE_FORMS_REGEX.search(norm_text)
    if gf_match:
        return "google_forms", clean_url(gf_match.group(0))

    ms_match = MS_FORMS_REGEX.search(norm_text)
    if ms_match:
        return "ms_forms", clean_url(ms_match.group(0))

    return None, None


def unshorten_url(url: str, timeout: float = 3.5) -> str:
    """
    Follow HTTP redirects to uncover destination URL behind shorteners or tracking redirects.
    """
    clean_u = clean_url(url)
    if not clean_u:
        return ""

    headers = {"User-Agent": USER_AGENT}
    try:
        # Fast HEAD request first
        res = requests.head(clean_u, allow_redirects=True, timeout=timeout, headers=headers)
        if res.url and res.url != clean_u:
            return res.url
    except Exception:
        pass

    try:
        # Fallback to GET with stream=True (does not download body)
        res = requests.get(clean_u, allow_redirects=True, stream=True, timeout=timeout, headers=headers)
        if res.url:
            return res.url
    except Exception:
        pass

    return clean_u


def find_ats_url_in_text(text: str, resolve_shorteners: bool = True):
    """
    Scan text for ATS URLs. If none found directly, checks any shortened links.
    Returns (ats_type, resolved_url) or (None, None).
    """
    if not text:
        return None, None

    # 1. Direct match check (instant)
    ats_type, direct_url = detect_direct_ats_url(text)
    if ats_type:
        return ats_type, direct_url

    if not resolve_shorteners:
        return None, None

    # 2. Find any generic URLs in text
    all_urls = re.findall(r'https?://[^\s\'"<>\)]+', text)
    if not all_urls:
        return None, None

    for raw_u in all_urls:
        u = clean_url(raw_u)
        netloc = urlparse(u).netloc.lower()

        # Prioritize known shorteners, career portals, or application forms
        is_candidate = (
            any(s in netloc for s in KNOWN_SHORTENERS)
            or any(k in u.lower() for k in ('job', 'career', 'apply', 'form', 'hiring', 'recruitment', 'openings'))
        )
        if not is_candidate:
            continue

        resolved = unshorten_url(u, timeout=3.5)
        if not resolved:
            continue

        ats_type, ats_url = detect_direct_ats_url(resolved)
        if ats_type:
            logging.info(f"[ATS Bridge] Unshortened/Redirected '{u}' -> {ats_type.upper()}: {ats_url}")
            return ats_type, ats_url

    return None, None


def _is_url_already_applied(ats_type: str, url: str, config: dict) -> bool:
    """Check if an ATS or Form URL is already recorded as APPLIED/SUBMITTED."""
    if not url:
        return False
    logs_dir = platform_utils.resolve_path((config or {}).get("paths", {}).get("logs"), "logs", BASE_DIR)
    mapping = {
        "greenhouse": ("greenhouse_applied_jobs.json", "applied_jobs"),
        "workday": ("workday_applied_jobs.json", "applied_jobs"),
        "google_forms": ("forms_applied.json", "applied_forms"),
        "ms_forms": ("forms_applied.json", "applied_forms"),
        "forms": ("forms_applied.json", "applied_forms"),
    }
    entry = mapping.get(ats_type)
    if not entry:
        return False
    path = os.path.join(logs_dir, entry[0])
    if not os.path.exists(path):
        return False
    try:
        with open(path, "r", encoding="utf-8") as f:
            records = json.load(f).get(entry[1], {})
        rec = records.get(url)
        if isinstance(rec, dict) and rec.get("status") in ("APPLIED", "SUBMITTED"):
            return True
    except Exception:
        pass
    return False


def queue_ats_job_to_dropzone(ats_type: str, url: str, title: str, company: str,
                              source: str = "Unknown", jd_text: str = "", config: dict = None) -> str:
    """
    Queue an external ATS job ticket into Dropzone so it gets processed automatically.
    Tries Google Drive cloud dropzone first; falls back gracefully to local dropzone.
    """
    config = config or {}
    if _is_url_already_applied(ats_type, url, config):
        logging.debug(f"[ATS Bridge] Skipping duplicate queue for already-applied URL: {url}")
        return ""

    import agent as email_agent
    primary_dir = email_agent.get_dropzone_path(config)
    local_dir = os.path.join(BASE_DIR, "dropzone")

    safe_co = re.sub(r'[^\w\-]', '_', (company or "Company"))[:30]
    safe_title = re.sub(r'[^\w\-]', '_', (title or "Role"))[:30]
    filename = f"{source}_{ats_type.upper()}_{safe_co}_{safe_title}.txt"

    content = f"""SOURCE: {source}
ATS_TYPE: {ats_type.upper()}
COMPANY: {company}
ROLE: {title}
APPLY_URL: {url}

JOB DESCRIPTION:
{jd_text}
"""
    # Try primary dropzone (e.g. Google Drive), then local fallback
    ticket_created = None
    for target_dir in [primary_dir, local_dir]:
        try:
            os.makedirs(target_dir, exist_ok=True)
            file_path = os.path.join(target_dir, filename)
            if os.path.exists(file_path):
                ticket_created = file_path
                break
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            logging.info(f"[ATS Bridge] Created {ats_type.upper()} Dropzone ticket: {filename}")
            ticket_created = file_path
            break
        except (PermissionError, OSError) as e:
            logging.debug(f"[ATS Bridge] Could not write to {target_dir} ({e}), trying fallback...")
            continue
        except Exception as e:
            logging.warning(f"[ATS Bridge] Unexpected ticket write error: {e}")
            break

    # Universally register this hiring company for LinkedIn Employee Referral Hunt
    try:
        import intent_miner
        intent_miner.queue_lead_for_hunt(
            company_name=company,
            role=title,
            target_type="REFERRAL_HUNT",
            source=f"ats_{ats_type}_referral",
            notes=f"ATS job {title} at {company} ({url}). Seeking employee referral."
        )
    except Exception as ex:
        logging.debug(f"[ATS Bridge] Referral hunt queue note: {ex}")

    return ticket_created or ""


def dispatch_ats_url(ats_type: str, url: str, config: dict, dry_run: bool = False,
                     force_headed: bool = False, review_mode: bool = False,
                     company: str = None, title: str = None):
    """
    Directly invoke the appropriate ATS engine for a single application URL.
    """
    if ats_type == "greenhouse":
        import greenhouse_agent
        return greenhouse_agent.apply_single_url(
            url, config, dry_run=dry_run, force_headed=force_headed,
            review_mode=review_mode, company=company, title=title
        )
    elif ats_type == "workday":
        import workday_agent
        return workday_agent.apply_single_url(
            url, config, dry_run=dry_run, force_headed=force_headed,
            review_mode=review_mode, company=company, title=title
        )
    elif ats_type in ("google_forms", "ms_forms", "form", "forms", "google_form", "ms_form"):
        import forms_agent
        return forms_agent.apply_single_url(
            url, config, dry_run=dry_run, force_headed=force_headed, review_mode=review_mode
        )
    else:
        logging.warning(f"[ATS Bridge] Unsupported ATS type: {ats_type}")
        return False


def _parse_ticket_metadata(content: str):
    """Extract optional COMPANY, ROLE, and ATTEMPTS fields from a Dropzone ticket."""
    company = None
    title = None
    attempts = 0
    for line in (content or "").splitlines():
        if line.startswith("COMPANY:"):
            company = line.split(":", 1)[1].strip() or None
        elif line.startswith("ROLE:"):
            title = line.split(":", 1)[1].strip() or None
        elif line.startswith("ATTEMPTS:"):
            try:
                attempts = int(line.split(":", 1)[1].strip())
            except Exception:
                attempts = 0
    return company, title, attempts


def process_queued_ats_tickets(ats_type: str, config: dict, max_applies: int = None,
                               dry_run: bool = False, force_headed: bool = False,
                               review_mode: bool = False) -> int:
    """
    Drain all queued Dropzone (.txt) tickets and pending portal ledger ATS links
    for a specific ATS engine ('greenhouse' or 'workday').
    Returns count of newly submitted applications.
    """
    if ats_type in ("google_forms", "ms_forms", "form", "forms"):
        import forms_agent
        return forms_agent.process_forms_dropzone(
            config, max_applies=max_applies, dry_run=dry_run,
            force_headed=force_headed, review_mode=review_mode
        )

    import agent as email_agent
    paths = config.get("paths", {})
    dropzone_dir = email_agent.get_dropzone_path(config)
    local_dropzone = os.path.join(BASE_DIR, "dropzone")
    logs_dir = platform_utils.resolve_path(paths.get("logs"), "logs", BASE_DIR)

    scan_dirs = [dropzone_dir]
    if os.path.abspath(local_dropzone) != os.path.abspath(dropzone_dir):
        scan_dirs.append(local_dropzone)

    ticket_files = []
    for d in scan_dirs:
        if os.path.exists(d):
            for fname in sorted(os.listdir(d)):
                if fname.endswith(".txt") and not fname.startswith("."):
                    ticket_files.append(os.path.join(d, fname))

    applied_count = 0
    processed_urls = set()

    # 1. Process Dropzone .txt tickets matching this ATS type
    for tf in ticket_files:
        if max_applies is not None and applied_count >= max_applies:
            break
        try:
            with open(tf, "r", encoding="utf-8") as f:
                content = f.read()

            found_type, found_url = find_ats_url_in_text(content, resolve_shorteners=True)
            if found_type != ats_type or not found_url:
                continue

            if _is_url_already_applied(ats_type, found_url, config) or found_url in processed_urls:
                if not dry_run:
                    try:
                        os.remove(tf)
                    except Exception:
                        pass
                continue

            company, title, attempts = _parse_ticket_metadata(content)
            if attempts >= 2:
                logging.info(f"[ATS Bridge] Retiring repeatedly failing {ats_type} ticket ({attempts} attempts): {os.path.basename(tf)}")
                if not dry_run:
                    try:
                        os.remove(tf)
                    except Exception:
                        pass
                continue

            processed_urls.add(found_url)
            logging.info(f"[ATS Bridge] Executing queued {ats_type.upper()} ticket: {os.path.basename(tf)} -> {found_url}")
            ok = bool(dispatch_ats_url(
                ats_type, found_url, config, dry_run=dry_run,
                force_headed=force_headed, review_mode=review_mode,
                company=company, title=title
            ))
            if ok:
                applied_count += 1
                if not dry_run:
                    try:
                        os.remove(tf)
                        logging.info(f"[ATS Bridge] Cleaned up completed ticket: {os.path.basename(tf)}")
                    except Exception:
                        pass
            elif not dry_run:
                try:
                    if "ATTEMPTS:" in content:
                        updated = re.sub(r'^ATTEMPTS:\s*\d+', f'ATTEMPTS: {attempts + 1}', content, flags=re.MULTILINE)
                    else:
                        updated = f"ATTEMPTS: {attempts + 1}\n" + content
                    with open(tf, "w", encoding="utf-8") as f:
                        f.write(updated)
                except Exception:
                    pass
        except Exception as e:
            logging.warning(f"[ATS Bridge] Error processing {ats_type} ticket {tf}: {e}")

    # 2. Recover any QUEUED_*_ATS entries recorded in portal ledgers (e.g. Indeed)
    target_status = f"QUEUED_{ats_type.upper()}_ATS"
    for ledger_name in ("indeed_applied_jobs.json", "naukri_applied_jobs.json", "linkedin_applied_jobs.json", "shine_applied_jobs.json", "jobgether_applied_jobs.json"):
        if max_applies is not None and applied_count >= max_applies:
            break
        lpath = os.path.join(logs_dir, ledger_name)
        if not os.path.exists(lpath):
            continue
        try:
            with open(lpath, "r", encoding="utf-8") as f:
                ldata = json.load(f)
            jobs = ldata.get("applied_jobs", {})
            modified = False
            for jid, rec in jobs.items():
                if max_applies is not None and applied_count >= max_applies:
                    break
                if not isinstance(rec, dict) or rec.get("status") != target_status:
                    continue
                ats_url = rec.get("ats_url") or ""
                if not ats_url:
                    rec["status"] = f"{ats_type.upper()}_NO_URL"
                    modified = True
                    continue
                if _is_url_already_applied(ats_type, ats_url, config) or ats_url in processed_urls:
                    rec["status"] = f"APPLIED_VIA_{ats_type.upper()}"
                    modified = True
                    continue

                processed_urls.add(ats_url)
                logging.info(f"[ATS Bridge] Processing pending {ledger_name} -> {ats_type.upper()}: {rec.get('company')} — {rec.get('title')}")
                ok = bool(dispatch_ats_url(
                    ats_type, ats_url, config, dry_run=dry_run,
                    force_headed=force_headed, review_mode=review_mode,
                    company=rec.get("company"), title=rec.get("title")
                ))
                if ok:
                    applied_count += 1
                    rec["status"] = f"APPLIED_VIA_{ats_type.upper()}"
                else:
                    rec["status"] = f"{ats_type.upper()}_ATTEMPTED"
                modified = True

            if modified and not dry_run:
                tmp = lpath + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(ldata, f, indent=2)
                os.replace(tmp, lpath)
        except Exception as e:
            logging.warning(f"[ATS Bridge] Error draining queued ledger items from {ledger_name}: {e}")

    return applied_count


def resolve_tailored_resume_for_ats(config: dict, company: str = "", job_title: str = "", jd_text: str = "") -> str:
    """
    Generate or retrieve a company-tailored 1-page ATS PDF resume matching the target job.
    Falls back gracefully to the fresh master resume if company/title is unspecified or on error.
    """
    import naukri_agent
    master_path = naukri_agent.ensure_master_resume_pdf(config)

    # If neither company, job title, nor JD text is provided, use master resume
    if not company and not job_title and not jd_text:
        return master_path

    try:
        from agent import create_tailored_pdf_resume
        paths = config.get("paths", {})
        output_dir = platform_utils.resolve_path(paths.get("output"), "output", BASE_DIR)
        os.makedirs(output_dir, exist_ok=True)

        tailored_pdf_path = os.path.join(output_dir, platform_utils.get_candidate_resume_filename(config, company=company or "OPPORTUNITY"))

        ident_ab = platform_utils.get_candidate_identity(config)
        clean_role = job_title.strip() if job_title else ident_ab["default_role"]
        role_lower = clean_role.lower()
        if any(k in role_lower for k in ["data analyst", "business intelligence", "bi analyst", "analytics"]):
            default_reqs = ["SQL", "Python", "Power BI", "PostgreSQL", "ETL", "Data Modeling"]
        elif any(k in role_lower for k in ["data scientist", "machine learning", "data science", "nlp"]):
            default_reqs = ["Python", "Machine Learning", "NLP", "SQL", "FastAPI", "Data Modeling"]
        elif any(k in role_lower for k in ["forward deployed", "fde", "solutions engineer", "deployment engineer", "solution engineer"]):
            default_reqs = ["Python", "Java", "PostgreSQL", "AWS", "API Integrations", "System Design"]
        elif any(k in role_lower for k in ["technical project manager", "project manager", "tpm", "scrum master", "delivery manager", "program manager"]):
            default_reqs = ["Agile / Scrum", "Sprint Delivery", "System Architecture", "Jira", "Risk Management", "Stakeholder Alignment"]
        elif ident_ab["is_tech"] and any(k in role_lower for k in ["full stack", "software", "backend", "frontend", "developer"]):
            default_reqs = ident_ab["skills_list"][:6]
        else:
            default_reqs = ident_ab["skills_list"][:6]

        jd_info = {
            "company_name": company,
            "job_title": clean_role,
            "key_requirements": default_reqs
        }

        create_tailored_pdf_resume(
            tailored_pdf_path,
            profile=config.get("profile", {}),
            jd_info=jd_info,
            jd_text=jd_text
        )

        if os.path.exists(tailored_pdf_path) and os.path.getsize(tailored_pdf_path) > 1000:
            logging.info(f"[ATS Bridge] 🎯 Tailored 1-page resume generated for {company} ({clean_role}) -> {os.path.basename(tailored_pdf_path)}")
            return tailored_pdf_path
    except Exception as e:
        logging.warning(f"[ATS Bridge] Failed to generate tailored resume for {company}: {e}")

    return master_path


