#!/usr/bin/env python3
"""
Autonomous Screenshot Intelligence & Intent Mining Engine (intent_miner.py)

Ingests screenshots from the dropzone and extracts:
  1. Full Job DNA: Title, normalized role archetype, seniority, primary & secondary tech stack,
     work mode, location, company tier, and recruiter hiring cues.
  2. Intent Memory & Knowledge Base: Deduplicates via SHA-256 and records entries into
     logs/screenshot_knowledge_base.json.
  3. Dynamic User Intent & Persona Profile: Updates logs/user_intent_profile.json using
     exponential temporal decay to model what kind of jobs Amrit is actively searching for.
  4. Lead Hunt Queue: Queues screenshots that lack direct emails into logs/lead_hunt_queue.json
     so linkedin_agent.py can hunt for recruiters/openings automatically.
"""

import os
import sys
import re
import json
import math
import hashlib
import logging
from datetime import datetime
from collections import Counter
import requests
from PIL import Image, ImageEnhance, ImageFilter
import pytesseract
import platform_utils
import hardware_profiler

# Configure pytesseract binary path if needed
platform_utils.configure_pytesseract(pytesseract)

BASE_DIR = platform_utils.get_base_dir(__file__)
CONFIG_PATH = os.path.join(BASE_DIR, 'config.json')
LOGS_DIR = os.path.join(BASE_DIR, 'logs')

os.makedirs(LOGS_DIR, exist_ok=True)


def load_json_safe(file_path, default=None):
    """Safely load JSON data with a fallback default."""
    if default is None:
        default = {}
    if not os.path.exists(file_path):
        return default
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data if data is not None else default
    except Exception as e:
        logging.debug(f"[IntentMiner] Could not load {file_path}: {e}")
        return default


def save_json_safe(file_path, data):
    """Safely serialize JSON data with atomic-like write."""
    try:
        temp_path = file_path + ".tmp"
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, sort_keys=True)
        os.replace(temp_path, file_path)
        return True
    except Exception as e:
        logging.warning(f"[IntentMiner] Could not save {file_path}: {e}")
        return False


def compute_file_hash(file_path):
    """Compute SHA-256 hash of a file for exact deduplication."""
    hasher = hashlib.sha256()
    try:
        with open(file_path, 'rb') as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()
    except Exception as e:
        logging.debug(f"[IntentMiner] Hashing failed for {file_path}: {e}")
        return ""


def preprocess_screenshot_image(image_path):
    """
    Enhance screenshot image contrast and remove artifacts to maximize OCR accuracy.
    Returns a PIL Image object.
    """
    try:
        with Image.open(image_path) as img:
            img = img.convert('RGB')
            # Increase contrast slightly to make fine font weights legible
            enhancer = ImageEnhance.Contrast(img)
            img_enhanced = enhancer.enhance(1.4)
            # Sharpness boost
            sharpener = ImageEnhance.Sharpness(img_enhanced)
            img_sharp = sharpener.enhance(1.3)
            return img_sharp
    except Exception as e:
        logging.warning(f"[IntentMiner] Image preprocessing error for {image_path}: {e}")
        try:
            return Image.open(image_path)
        except Exception:
            return None


def extract_raw_ocr_text(file_path):
    """Run layout-preserving OCR on an image file."""
    preprocessed = preprocess_screenshot_image(file_path)
    if preprocessed is None:
        return ""
    try:
        # --psm 6 or 3 handles multi-column / card layouts well
        custom_config = r'--psm 3'
        raw_text = pytesseract.image_to_string(preprocessed, config=custom_config)
        return raw_text.strip()
    except Exception as e:
        logging.warning(f"[IntentMiner] OCR extraction failed for {file_path}: {e}")
        return ""


# -------------------------------------------------------------------------
# 1. DEEP SEMANTIC PARSING WITH OLLAMA
# -------------------------------------------------------------------------

INTENT_EXTRACTION_PROMPT = """
You are an advanced AI career and recruiting intelligence system across all industries (Business, Finance, Operations, Analytics, Sales, HR, Service Industry, and Software Engineering).
Analyze the following raw OCR text extracted from a job post screenshot.
Your task is to extract comprehensive, high-fidelity Job DNA as a single valid JSON object.

Rules:
1. "job_title": The primary job title being advertised (e.g. "Operations Executive", "Financial Analyst", "Business Development Executive", or "Full Stack Developer").
2. "normalized_role": Normalize cleanly into the concise job category (e.g. "Operations & Service Delivery", "Finance & Accounting", "Business & MIS Analysis", "Sales & Client Success", "Human Resources", "Software / Full Stack Engineering", or the role's primary category).
3. "seniority_level": "Entry / Junior (0-2y)", "Mid-Level (3-5y)", "Senior (5-8y)", or "Lead / Manager (8y+)".
4. "primary_tech_stack": Array of the primary skills, domain tools, certifications, or frameworks mentioned (e.g. ["Financial Modeling", "Excel", "Tally"] or ["SLA Management", "CRM"] or ["Java 21", "Spring Boot"]).
5. "secondary_tech_stack": Array of auxiliary tools, software, processes, or supporting skills mentioned (e.g. ["SAP", "GST", "Reporting"] or ["AWS", "Docker"]).
6. "company_name": Name of hiring organization (or "" if unspecified).
7. "company_tier": "Product Startup", "High-Growth Scaleup", "Enterprise / MNC", "Fintech / BFSI", "Consulting / Services", "Staffing / Recruiter", or "Unknown".
8. "work_mode": "Remote", "Hybrid", "Onsite", or "Unspecified".
9. "locations": Array of cities mentioned (e.g. ["Bengaluru", "Mumbai", "Remote"]).
10. "experience_min": Minimum years of experience as a number (e.g. 2), or 0 if not stated.
11. "experience_max": Maximum years of experience as a number (e.g. 5), or 0 if not stated.
12. "recruiter_cues": Array of hiring action/urgency phrases found in the text (e.g. ["immediate joiner", "urgent requirement", "drop cv", "send resume", "DM me"]).
13. "recipient_email": Email address to apply to, or "" if none found.
14. "recruiter_name": Name of the recruiter/poster if identifiable, or "" if none.
15. "summary": A crisp 1-sentence overview of the role.
16. "whatsapp_number": Recruiter/HR phone or WhatsApp number mentioned in the post, or "" if none found.

Return ONLY a valid JSON object matching this schema.

Job Post Text:
-----------------
{text}
-----------------
JSON Output:
"""


def extract_job_dna_with_ollama(config, text):
    """Extract structured Job DNA using local Ollama or configured hybrid AI model."""
    prompt = INTENT_EXTRACTION_PROMPT.format(text=text[:4500])
    try:
        raw_out = hardware_profiler.generate_ai_text(
            prompt=prompt,
            config=config,
            temperature=0.1,
            json_mode=True,
            timeout=40.0,
        )
        if raw_out:
            m = re.search(r'\{.*\}', raw_out, re.DOTALL)
            if m:
                return json.loads(m.group(0))
            return json.loads(raw_out)
    except Exception as e:
        logging.debug(f"[IntentMiner] Ollama deep extraction unavailable or timed out: {e}")
    return fallback_heuristic_extraction(text)


def fallback_heuristic_extraction(text):
    """High-accuracy deterministic fallback extractor when LLM is unavailable."""
    text_lower = text.lower()

    # 1. Domain & Skill detection (User's own skills first + multi-domain patterns)
    ident = platform_utils.get_candidate_identity()
    skill_patterns = list(ident.get("skills_list") or []) + [
        "Java 21", "Spring Boot", "Microservices", "React", "Python", "FastAPI",
        "PostgreSQL", "MySQL", "SQL", "AWS", "Docker", "Kubernetes",
        "Financial Modeling", "Tally", "SAP", "GST", "TDS", "Auditing", "Reconciliation",
        "Advanced Excel", "Excel", "Power BI", "Tableau", "MIS Reporting", "KPI",
        "Operations Management", "Service Delivery", "SLA", "SOP", "Vendor Management",
        "CRM", "Salesforce", "HubSpot", "Zoho", "B2B Sales", "Account Management",
        "Recruitment", "Talent Acquisition", "HRIS", "Payroll", "Onboarding",
    ]
    detected_primary = []
    detected_secondary = []
    user_skills_low = {s.lower() for s in ident.get("skills_list", [])}
    seen_low = set()
    for t in skill_patterns:
        t_low = t.lower()
        if t_low in seen_low:
            continue
        pattern = r'\b' + re.escape(t_low) + r'\b'
        if re.search(pattern, text_lower):
            seen_low.add(t_low)
            if t_low in user_skills_low or len(detected_primary) < 4:
                detected_primary.append(t)
            else:
                detected_secondary.append(t)

    # 2. Recruiter cues
    cues = []
    for cue in ["immediate joiner", "urgent requirement", "serving notice", "0-15 days",
                "drop cv", "share resume", "send resume", "send cv", "reach out", "we are hiring", "hiring"]:
        if cue in text_lower:
            cues.append(cue)

    # 3. Work mode & locations
    work_mode = "Unspecified"
    if "remote" in text_lower or "work from home" in text_lower or "wfh" in text_lower:
        work_mode = "Remote"
    elif "hybrid" in text_lower:
        work_mode = "Hybrid"
    elif "onsite" in text_lower or "in-office" in text_lower:
        work_mode = "Onsite"

    locations = []
    for loc in ["Bengaluru", "Bangalore", "Hyderabad", "Pune", "Noida", "Gurgaon", "Gurugram", "Delhi NCR", "Mumbai", "Remote"]:
        if loc.lower() in text_lower:
            locations.append(loc)

    # 4. Email extraction
    email_match = re.search(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', text)
    recipient_email = email_match.group(0).lower() if email_match else ""

    # 4b. Phone & WhatsApp extraction
    whatsapp_number = ""
    try:
        import whatsapp_agent
        phones = whatsapp_agent.extract_phone_numbers(text)
        if phones:
            whatsapp_number = phones[0]["raw"]
    except Exception:
        pass

    # 5. Experience extraction
    exp_min = 3
    exp_max = 5
    exp_match = re.search(r'(\d+)\s*(?:-|to)\s*(\d+)\s*(?:years|yrs|yoe)', text_lower)
    if exp_match:
        try:
            exp_min = int(exp_match.group(1))
            exp_max = int(exp_match.group(2))
        except Exception:
            pass

    # 6. Normalized role (respecting candidate's active domain as default)
    if "financial" in text_lower or "accounts" in text_lower or "tally" in text_lower:
        normalized_role = "Finance & Accounting"
    elif "operations" in text_lower or "service delivery" in text_lower or "vendor" in text_lower:
        normalized_role = "Operations & Service Delivery"
    elif "business analyst" in text_lower or "mis" in text_lower or "power bi" in text_lower:
        normalized_role = "Business / MIS Analyst"
    elif "sales" in text_lower or "business development" in text_lower or "client relationship" in text_lower:
        normalized_role = "Sales & Client Success"
    elif "hr" in text_lower or "talent acquisition" in text_lower or "recruiter" in text_lower:
        normalized_role = "Human Resources & Recruiting"
    elif "full stack" in text_lower or ("java" in text_lower and "react" in text_lower):
        normalized_role = "Full Stack Developer"
    elif "python" in text_lower or "fastapi" in text_lower:
        normalized_role = "Python Backend Developer"
    elif "java" in text_lower or "spring" in text_lower:
        normalized_role = "Backend Developer"
    else:
        normalized_role = ident["default_role"]

    return {
        "job_title": normalized_role,
        "normalized_role": normalized_role,
        "seniority_level": f"Experienced ({exp_min}-{exp_max}y)",
        "primary_tech_stack": detected_primary or ident["skills_list"][:3],
        "secondary_tech_stack": detected_secondary or ident["skills_list"][3:6],
        "company_name": "",
        "company_tier": "Unknown",
        "work_mode": work_mode,
        "locations": locations or ["Remote", "Bengaluru"],
        "experience_min": exp_min,
        "experience_max": exp_max,
        "recruiter_cues": cues,
        "recipient_email": recipient_email,
        "whatsapp_number": whatsapp_number,
        "recruiter_name": "",
        "summary": "Heuristic fallback extracted job lead."
    }


# -------------------------------------------------------------------------
# 2. KNOWLEDGE BASE & INTENT PROFILING
# -------------------------------------------------------------------------

def ingest_screenshot_knowledge(file_path, config=None, logs_dir=LOGS_DIR):
    """
    Full pipeline to ingest a single screenshot file into the Knowledge Base:
      1. Preprocess & OCR text.
      2. Deduplicate using SHA-256 hash.
      3. Extract deep Job DNA via Ollama / Heuristics.
      4. Save record in logs/screenshot_knowledge_base.json.
      5. Recompute and evolve logs/user_intent_profile.json.
      6. If no email is found, register in logs/lead_hunt_queue.json.
    """
    if config is None:
        config = load_json_safe(CONFIG_PATH, {})

    filename = os.path.basename(file_path)
    file_hash = compute_file_hash(file_path)
    if not file_hash:
        logging.warning(f"[IntentMiner] Could not compute hash for {filename}. Skipping.")
        return None

    kb_path = os.path.join(logs_dir, 'screenshot_knowledge_base.json')
    kb_data = load_json_safe(kb_path, {
        "total_screenshots_processed": 0,
        "last_updated": None,
        "history": []
    })

    # Check for exact duplicate hash
    existing_hashes = {h.get('file_hash') for h in kb_data.get('history', []) if isinstance(h, dict)}
    if file_hash in existing_hashes:
        logging.info(f"[IntentMiner] ⏩ Screenshot {filename} has already been indexed (hash match). Skipping re-learning.")
        for item in kb_data.get('history', []):
            if item.get('file_hash') == file_hash:
                return item

    # Extract OCR text
    ocr_text = extract_raw_ocr_text(file_path)
    if not ocr_text or len(ocr_text) < 25:
        logging.warning(f"[IntentMiner] Insufficient OCR text extracted from {filename}.")
        return None

    # Deep semantic extraction
    job_dna = extract_job_dna_with_ollama(config, ocr_text)

    # Clean / sanitize fields
    has_email = bool(job_dna.get('recipient_email') and '@' in job_dna.get('recipient_email', ''))
    
    # Check for direct WhatsApp contact
    phone_candidates = []
    if job_dna.get('whatsapp_number'):
        phone_candidates.append(job_dna.get('whatsapp_number'))
    try:
        import whatsapp_agent
        for p in whatsapp_agent.extract_phone_numbers(ocr_text):
            if p["raw"] not in phone_candidates:
                phone_candidates.append(p["raw"])
    except Exception:
        pass

    has_whatsapp = bool(phone_candidates)
    if has_whatsapp:
        try:
            import whatsapp_agent
            for ph in phone_candidates:
                whatsapp_agent.enqueue_whatsapp_lead(
                    phone_raw=ph,
                    company_name=job_dna.get('company_name', ''),
                    role_title=job_dna.get('job_title', job_dna.get('normalized_role', 'Full Stack Developer')),
                    recruiter_name=job_dna.get('recruiter_name', ''),
                    source=f"screenshot:{filename}",
                    notes=job_dna.get('summary', ''),
                    config=config
                )
        except Exception as wa_err:
            logging.warning(f"[IntentMiner] WhatsApp enqueue error: {wa_err}")

    primary_tech = [t for t in job_dna.get('primary_tech_stack', []) if isinstance(t, str) and len(t) < 30]
    secondary_tech = [t for t in job_dna.get('secondary_tech_stack', []) if isinstance(t, str) and len(t) < 30]

    record = {
        "file_hash": file_hash,
        "filename": filename,
        "ingested_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "raw_text_length": len(ocr_text),
        "job_dna": job_dna,
        "has_direct_email": has_email,
        "has_whatsapp": has_whatsapp,
        "target_email": job_dna.get('recipient_email', ''),
        "target_phones": phone_candidates
    }

    kb_data.setdefault('history', []).append(record)
    kb_data['total_screenshots_processed'] = len(kb_data['history'])
    kb_data['last_updated'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_json_safe(kb_path, kb_data)

    logging.info(
        f"[IntentMiner] 🧠 Learned Job DNA from screenshot '{filename}': "
        f"Role='{job_dna.get('normalized_role')}', Primary={primary_tech[:4]}, "
        f"Email={'Yes (' + job_dna.get('recipient_email') + ')' if has_email else 'No'}, "
        f"WhatsApp={'Yes (' + str(phone_candidates) + ')' if has_whatsapp else 'No'}"
    )

    # If neither email nor WhatsApp is present, register in Lead Hunt Queue for LinkedIn search
    if not has_email and not has_whatsapp:
        register_in_lead_hunt_queue(job_dna, filename, logs_dir)

    # Recompute user intent profile
    profile = recompute_user_intent_profile(kb_data, logs_dir)

    return record


def queue_lead_for_hunt(company_name: str, role: str, recruiter_hint: str = "",
                        recruiter_title: str = "", target_type: str = "JOB_POSTER",
                        profile_url: str = "", primary_tech: list = None,
                        source: str = "manual", notes: str = "",
                        logs_dir: str = LOGS_DIR) -> dict:
    """
    Queue a high-intent lead for LinkedIn hunt & outreach.
    Supports:
      - 'JOB_POSTER': Scraped from job posts across portals (hunt the recruiter/HR directly)
      - 'REFERRAL_HUNT': Triggered whenever any company is hiring or by referral policy (hunt engineers for referral)
      - 'SCREENSHOT_HUNT': Extracted from dropzone screenshot with no email
    """
    queue_path = os.path.join(logs_dir, 'lead_hunt_queue.json')
    queue = load_json_safe(queue_path, {
        "total_targets": 0,
        "last_updated": None,
        "targets": []
    })

    company = (company_name or "").strip()
    role = (role or "").strip()
    recruiter = (recruiter_hint or "").strip()
    p_url = (profile_url or "").strip()

    if not company and not role and not recruiter and not p_url:
        return {}

    # Deduplicate against existing hunt targets
    for existing in queue.get('targets', []):
        same_co = existing.get('company_name', '').lower() == company.lower() if company else True
        same_role = existing.get('role', '').lower() == role.lower() if role else True
        same_rec = existing.get('recruiter_hint', '').lower() == recruiter.lower() if recruiter else True
        same_type = existing.get('target_type', 'JOB_POSTER') == target_type
        if same_co and same_role and same_rec and same_type:
            # If we now have a direct profile URL and existing doesn't, update it
            if p_url and not existing.get('profile_url'):
                existing['profile_url'] = p_url
                save_json_safe(queue_path, queue)
            return existing

    ident_q = platform_utils.get_candidate_identity()
    target = {
        "id": f"hunt_{datetime.now().strftime('%Y%m%d%H%M%S')}_{abs(hash(company + role + recruiter + p_url)) % 10000}",
        "company_name": company,
        "role": role or ident_q["default_role"],
        "recruiter_hint": recruiter,
        "recruiter_title": recruiter_title,
        "profile_url": p_url,
        "target_type": target_type,
        "primary_tech": primary_tech or ident_q["skills_list"][:4],
        "source": source,
        "notes": notes,
        "status": "PENDING_HUNT",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    queue.setdefault('targets', []).append(target)
    queue['total_targets'] = len(queue['targets'])
    queue['last_updated'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_json_safe(queue_path, queue)
    logging.info(
        f"[LeadHuntQueue] 🎯 Queued {target_type} target: '{recruiter or role}' at '{company}' "
        f"{'(Direct Profile: ' + p_url + ')' if p_url else ''} (Source: {source})"
    )
    return target


def extract_job_poster_from_page(page, container=None) -> tuple:
    """
    Universally extracts (recruiter_name, recruiter_title, linkedin_profile_url)
    from any active page or modal across LinkedIn, Instahyre, Naukri, Indeed, Wellfound, Foundit.
    """
    if not page:
        return "", "", ""

    target_scope = container or page

    # 1. LinkedIn-specific hiring team extraction
    try:
        li_hirer_locs = target_scope.locator(
            ".hirer-card__hirer-information, .job-details-jobs-unified-top-card__job-poster-profile-link, "
            "div.jobs-poster, [data-view-name*='job-poster'], a[data-tracking-control-name*='job_poster']"
        ).all()
        for loc in li_hirer_locs:
            link = loc.locator("a[href*='/in/']").first if loc.locator("a[href*='/in/']").count() > 0 else loc
            href = link.get_attribute("href") or ""
            clean_url = href.split("?")[0].rstrip("/") + "/" if "/in/" in href else ""
            txt = (loc.inner_text(timeout=300) or "").strip()
            lines = [l.strip() for l in txt.splitlines() if l.strip()]
            if lines:
                name = lines[0].split("•")[0].strip()
                title = lines[1] if len(lines) > 1 else ""
                if len(name) > 2 and "linkedin" not in name.lower():
                    return name, title, clean_url
    except Exception:
        pass

    # 2. General 'Posted by' / 'Recruiter Details' / 'Hiring team' across all platforms
    try:
        xpath_query = (
            "//*[contains(text(), 'Posted by') or contains(text(), 'Meet the hiring team') "
            "or contains(text(), 'Recruiter Details') or contains(@class, 'recruiter') "
            "or contains(@class, 'hiring-team')]"
        )
        locs = target_scope.locator(xpath_query).all()
        for loc in locs:
            txt = (loc.inner_text(timeout=300) or "").strip()
            parent_txt = ""
            try:
                parent_txt = (loc.locator("xpath=..").inner_text(timeout=300) or "").strip()
            except Exception:
                pass
            combined = parent_txt if len(parent_txt) > len(txt) else txt

            # Check if there is an embedded LinkedIn profile link
            li_link = loc.locator("a[href*='/in/'], a[href*='linkedin.com']").first
            profile_url = ""
            if li_link.count() > 0:
                h = li_link.get_attribute("href") or ""
                if "/in/" in h:
                    profile_url = h.split("?")[0].rstrip("/") + "/"

            match = re.search(r'(?:Posted by|Meet the hiring team|Recruiter Details)[:\s]+([^\n\r,]+)', combined, re.IGNORECASE)
            if match:
                r_name = match.group(1).strip()
                if len(r_name) > 2 and not any(k in r_name.lower() for k in ("instahyre", "naukri", "indeed", "linkedin", "foundit")):
                    lines = [line.strip() for line in combined.splitlines() if line.strip()]
                    r_title = ""
                    for idx_l, line in enumerate(lines):
                        if any(k in line.lower() for k in ("posted by", "hiring team", "recruiter")) and idx_l + 1 < len(lines):
                            r_title = lines[idx_l + 1]
                            break
                    return r_name, r_title, profile_url
    except Exception:
        pass

    return "", "", ""


def bridge_job_poster_and_referral(page, company: str, role: str, platform_name: str,
                                   modal_or_container=None, logs_dir: str = LOGS_DIR) -> dict:
    """
    Universal bridge across ALL job platforms:
      1. Scrapes the Job Poster / Recruiter / Hiring Team and queues a JOB_POSTER lead for LinkedIn.
      2. Queues a REFERRAL_HUNT lead targeting engineers at the hiring company on LinkedIn.
    """
    company = (company or "").strip()
    role = (role or "").strip()
    results = {"job_poster": None, "referral_hunt": None}

    if not company or company.lower() in ("company", "unknown company", "confidential", "na", "tech company", "startup"):
        return results

    ident_hunt = platform_utils.get_candidate_identity()
    default_role = ident_hunt["default_role"]
    default_skills = ident_hunt["skills_list"][:4]
    # 1. Scrape Job Poster if present on the page/modal
    rec_name, rec_title, profile_url = extract_job_poster_from_page(page, container=modal_or_container)
    if rec_name:
        results["job_poster"] = queue_lead_for_hunt(
            company_name=company,
            role=role or default_role,
            recruiter_hint=rec_name,
            recruiter_title=rec_title,
            target_type="JOB_POSTER",
            profile_url=profile_url,
            primary_tech=default_skills,
            source=f"{platform_name}_job_poster",
            notes=f"Recruiter {rec_name} ({rec_title}) posted {role or default_role} at {company} on {platform_name}",
            logs_dir=logs_dir
        )
        logging.info(
            f"[{platform_name}] 🎯 Harvested Job Poster: '{rec_name}' ({rec_title}) at '{company}' "
            f"{'(Direct Profile: ' + profile_url + ')' if profile_url else ''}. Queued for LinkedIn outreach."
        )

    # 2. Always queue an Employee Referral Hunt for any hiring company discovered
    results["referral_hunt"] = queue_lead_for_hunt(
        company_name=company,
        role=role or default_role,
        recruiter_hint="",
        target_type="REFERRAL_HUNT",
        primary_tech=default_skills,
        source=f"{platform_name}_job_referral",
        notes=f"Company actively hiring for {role or default_role} on {platform_name}. Seeking employee referral.",
        logs_dir=logs_dir
    )
    logging.info(f"[{platform_name}] 🚀 Registered '{company}' for LinkedIn Employee Referral Hunt.")

    return results


def register_in_lead_hunt_queue(job_dna, filename, logs_dir=LOGS_DIR):
    """Register screenshots that lack direct email so LinkedIn agent can hunt for the recruiter/company."""
    company = job_dna.get('company_name', '').strip()
    role = job_dna.get('job_title', '').strip() or job_dna.get('normalized_role', '')
    recruiter = job_dna.get('recruiter_name', '').strip()
    return queue_lead_for_hunt(
        company_name=company,
        role=role,
        recruiter_hint=recruiter,
        target_type="SCREENSHOT_HUNT",
        primary_tech=job_dna.get('primary_tech_stack', []),
        source=f"screenshot:{filename}",
        logs_dir=logs_dir
    )


def recompute_user_intent_profile(kb_data=None, logs_dir=LOGS_DIR):
    """
    Recompute the cumulative User Intent Profile from historical screenshots.
    Applies exponential decay so recent screenshots carry more weight.
    """
    if kb_data is None:
        kb_path = os.path.join(logs_dir, 'screenshot_knowledge_base.json')
        kb_data = load_json_safe(kb_path, {"history": []})

    history = kb_data.get("history", [])
    now = datetime.now()

    role_counter = Counter()
    tech_counter = Counter()
    cue_counter = Counter()
    work_mode_counter = Counter()
    location_counter = Counter()
    exp_mins = []
    exp_maxs = []

    # Half-life of 21 days for temporal recency decay
    LAMBDA_DECAY = math.log(2) / 21.0

    for item in history:
        if not isinstance(item, dict):
            continue
        dna = item.get("job_dna", {})
        if not isinstance(dna, dict):
            continue

        ts_str = item.get("ingested_at", "")
        weight = 1.0
        try:
            item_dt = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
            days_ago = max(0, (now - item_dt).total_seconds() / 86400.0)
            weight = math.exp(-LAMBDA_DECAY * days_ago)
        except Exception:
            weight = 1.0

        role = dna.get("normalized_role") or dna.get("job_title")
        if role:
            role_counter[role] += weight

        for tech in (dna.get("primary_tech_stack") or []):
            if tech and isinstance(tech, str):
                tech_counter[tech] += weight * 1.5

        for tech in (dna.get("secondary_tech_stack") or []):
            if tech and isinstance(tech, str):
                tech_counter[tech] += weight * 1.0

        for cue in (dna.get("recruiter_cues") or []):
            if cue and isinstance(cue, str):
                cue_counter[cue.lower()] += weight

        wm = dna.get("work_mode")
        if wm and wm != "Unspecified":
            work_mode_counter[wm] += weight

        for loc in (dna.get("locations") or []):
            if loc and isinstance(loc, str):
                location_counter[loc] += weight

        if dna.get("experience_min"):
            exp_mins.append(dna.get("experience_min"))
        if dna.get("experience_max"):
            exp_maxs.append(dna.get("experience_max"))

    # Baseline anchor weights derived dynamically from the candidate's active profile & master resume
    ident_prof = platform_utils.get_candidate_identity()
    for idx, sk in enumerate(ident_prof.get("skills_list", [])[:8]):
        tech_counter[sk] += max(1.5, 5.0 - idx * 0.5)

    total_role_weight = sum(role_counter.values()) or 1.0
    role_archetypes = [
        {"role": r, "weight": round(c / total_role_weight, 3), "raw_count": round(c, 1)}
        for r, c in role_counter.most_common(6)
    ]

    max_tech_c = max(tech_counter.values()) if tech_counter else 1.0
    normalized_skills = {
        k: round(v / max_tech_c, 3)
        for k, v in tech_counter.most_common(20)
    }

    avg_min_exp = round(sum(exp_mins) / len(exp_mins), 1) if exp_mins else 2.0
    avg_max_exp = round(sum(exp_maxs) / len(exp_maxs), 1) if exp_maxs else 5.0

    # Dynamic Personas anchored around candidate's active target_roles and skills
    t_roles = ident_prof.get("target_roles") or [ident_prof["default_role"]]
    s_list = ident_prof.get("skills_list") or ["Communication", "Operations", "Reporting"]
    personas = [
        {
            "id": f"persona_{idx + 1}",
            "name": r,
            "primary_keywords": s_list[:6],
            "weight": round(1.0 / len(t_roles[:3]), 2),
        }
        for idx, r in enumerate(t_roles[:3])
    ]

    profile_data = {
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sample_size_screenshots": len(history),
        "top_role_archetypes": role_archetypes,
        "weighted_skills": normalized_skills,
        "preferred_experience_range": {
            "min_years": max(2.5, avg_min_exp),
            "max_years": max(4.0, avg_max_exp)
        },
        "preferred_work_modes": [item[0] for item in work_mode_counter.most_common(3)] or ["Remote", "Hybrid"],
        "top_locations": [item[0] for item in location_counter.most_common(6)] or ["Bengaluru", "Remote", "Hyderabad", "Pune"],
        "recruiter_trigger_phrases": [item[0] for item in cue_counter.most_common(8)] or [
            "immediate joiner", "urgent requirement", "drop cv", "send resume", "share cv"
        ],
        "personas": personas,
        "discovered_negative_keywords": [
            ".net", "c#", "php", "wordpress", "drupal", "salesforce", "sap",
            "manual testing", "qa automation", "sdet", "data entry", "bpo", "internship only"
        ]
    }

    profile_path = os.path.join(logs_dir, 'user_intent_profile.json')
    save_json_safe(profile_path, profile_data)
    logging.info(
        f"[IntentMiner] 📊 Updated User Intent Profile: {len(role_archetypes)} roles, "
        f"{len(normalized_skills)} weighted skills from {len(history)} total screenshots."
    )
    return profile_data


# -------------------------------------------------------------------------
# 3. DIRECTORY BATCH PROCESSOR
# -------------------------------------------------------------------------

def process_pending_screenshots(dropzone_dir, config=None, logs_dir=LOGS_DIR):
    """
    Scans a directory for any screenshots (.png, .jpg, .jpeg, .webp)
    and ingests their intelligence into the Knowledge Base.
    """
    if not os.path.exists(dropzone_dir):
        return []

    valid_exts = {'.png', '.jpg', '.jpeg', '.webp', '.bmp'}
    results = []
    for fname in os.listdir(dropzone_dir):
        ext = os.path.splitext(fname)[1].lower()
        if ext in valid_exts:
            full_path = os.path.join(dropzone_dir, fname)
            res = ingest_screenshot_knowledge(full_path, config=config, logs_dir=logs_dir)
            if res:
                results.append(res)
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
    test_dropzone = os.path.join(BASE_DIR, 'dropzone')
    print("Testing Intent Miner on dropzone:", test_dropzone)
    recompute_user_intent_profile()
    print("Intent Profile initialized successfully.")
