#!/usr/bin/env python3
"""
Jobgether.com Automation Engine (Remote & Global Tech Jobs)
===========================================================
Automates:
  1. Persistent Headed/Headless Google Chrome browser context for Jobgether.
  2. One-time interactive authentication session saving to browser_profile/jobgether.
  3. Daily candidate profile/CV refresh with freshly dated Master Resume PDF.
  4. Remote job search & evaluation matching Java 21, Spring Boot 3, Microservices, React 19, FastAPI, AWS.
  5. 1-Click apply & application submission.
  6. Dropzone HR Email Bridge: Extracts recruiter & HR emails from external postings into Dropzone
     for instant automated cold outreach via agent.py.
  7. Strict daily anti-bot safety caps & persistent ledger tracking in logs/jobgether_applied_jobs.json.
"""

import os
import re
import sys
import json
import time
import random
import logging
import argparse
from datetime import datetime
from urllib.parse import quote_plus
from playwright.sync_api import sync_playwright

import platform_utils
import agent as email_agent
import naukri_agent
from power_utils import MacKeepAwake

BASE_DIR = platform_utils.get_base_dir(__file__)
_DEFAULT_LOGS_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(_DEFAULT_LOGS_DIR, exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [Jobgether] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            os.path.join(_DEFAULT_LOGS_DIR, "automation.log"),
            mode="a",
            encoding="utf-8"
        )
    ]
)


def human_delay(min_sec=1.5, max_sec=3.5):
    """Introduce randomized delay mimicking human interaction."""
    time.sleep(random.uniform(min_sec, max_sec))


def notify_macos(title, message, is_urgent=False):
    """Deliver desktop notifications on macOS."""
    naukri_agent.notify_macos(title, message, is_urgent=is_urgent)


def get_jobgether_ledger_path(logs_dir):
    return os.path.join(logs_dir, "jobgether_applied_jobs.json")


def load_jobgether_ledger(logs_dir):
    """Load persistent ledger of applied jobs and refresh status."""
    path = get_jobgether_ledger_path(logs_dir)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logging.warning(f"Could not parse jobgether ledger, initializing fresh: {e}")
    return {
        "applied_jobs": {},
        "last_profile_refresh_at": None,
        "profile_refresh_count": 0,
        "login_verified": False
    }


def save_jobgether_ledger(logs_dir, ledger):
    """Persist ledger to disk safely."""
    path = get_jobgether_ledger_path(logs_dir)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(ledger, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, path)


def count_applies_today(ledger):
    """Count how many Jobgether jobs were successfully applied to today (YYYY-MM-DD)."""
    today_prefix = datetime.now().strftime("%Y-%m-%d")
    applied = ledger.get("applied_jobs", {})
    count = 0
    for _, info in applied.items():
        if not isinstance(info, dict):
            continue
        status = info.get("status", "")
        ts = str(info.get("applied_at", ""))
        if status == "APPLIED" and ts.startswith(today_prefix):
            count += 1
    return count


def launch_jobgether_browser(playwright, config, force_headed=False):
    """Launch a persistent Google Chrome context dedicated to Jobgether automation."""
    jg_cfg = config.get('jobgether', {})
    profile_dir = platform_utils.resolve_path(
        jg_cfg.get('browser_profile_dir'),
        'browser_profile/jobgether',
        BASE_DIR
    )
    os.makedirs(profile_dir, exist_ok=True)
    naukri_agent.cleanup_stale_chrome_locks(profile_dir)

    chrome_exec = platform_utils.resolve_chrome_executable(jg_cfg.get('chrome_executable'))
    headless = False if force_headed else bool(jg_cfg.get('headless', False))
    if force_headed:
        headless = False

    launch_kwargs = {
        "user_data_dir": profile_dir,
        "headless": headless,
        "viewport": {"width": 1440, "height": 900},
        "user_agent": platform_utils.get_browser_user_agent(),
        "args": [
            "--disable-blink-features=AutomationControlled",
            "--disable-infobars",
            "--no-first-run",
            "--no-default-browser-check",
        ]
    }
    if not force_headed and (os.environ.get("JOB_AUTO_OFFSCREEN") == "1" or jg_cfg.get("offscreen", False)):
        launch_kwargs["args"].append("--window-position=-3000,-3000")

    if chrome_exec and os.path.exists(chrome_exec):
        launch_kwargs["executable_path"] = chrome_exec

    context = playwright.chromium.launch_persistent_context(**launch_kwargs)
    context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        // Suppress Google One-Tap auto-prompt overlay if present so it doesn't freeze the screen
        window.addEventListener('DOMContentLoaded', () => {
            const style = document.createElement('style');
            style.textContent = '#credential_picker_container, iframe[src*="accounts.google.com/gsi"] { display: none !important; pointer-events: none !important; }';
            document.head?.appendChild(style);
        });
    """)
    return context


def is_logged_in_to_jobgether(page):
    """Check whether the current Jobgether page represents an authenticated session."""
    url = (page.url or "").lower()

    # Clearly unauthenticated if on login or registration path
    if any(k in url for k in ("/login", "/signin", "/sign-in", "/register", "/signup", "/auth")):
        return False

    # If Sign In / Sign Up buttons are visibly shown in header, user is logged out
    for unauth_sel in ("a:has-text('Sign in')", "button:has-text('Sign in')", "a:has-text('SIGN IN')", "a[href*='/login']", "a[href*='/signin']"):
        try:
            if page.locator(unauth_sel).first.is_visible(timeout=400):
                return False
        except Exception:
            pass

    # Check cookies for persistent Jobgether session tokens
    try:
        cookies = page.context.cookies()
        if any(
            (c.get("name") in ("token", "jwt", "session", "user_session", "auth_token", "jobgether_session", "sb-access-token", "sb-refresh-token")
             or ("auth" in c.get("name", "").lower() and "jobgether" in (c.get("domain") or "")))
            and c.get("value")
            for c in cookies
        ):
            return True
    except Exception:
        pass

    # Look for strictly authenticated DOM indicators (avoid public marketing nav links like /talent/subscription)
    logged_in_selectors = [
        "text=Welcome back",
        "h1:has-text('Welcome back')",
        "h2:has-text('Welcome back')",
        "a[href*='/logout']",
        "button[aria-label*='user' i]",
        "button[aria-label*='profile' i]",
        "button[aria-label*='account' i]",
        "div[class*='avatar' i]",
        "div[class*='user-menu' i]",
        "span:has-text('Log out')",
        "span:has-text('Sign out')",
        "a:has-text('Log out')",
        "a:has-text('Sign out')",
        "[data-testid='user-profile']",
        "[data-testid='user-avatar']"
    ]
    for sel in logged_in_selectors:
        try:
            if page.locator(sel).first.is_visible(timeout=600):
                return True
        except Exception:
            pass

    return "jobgether.com" in url and any(k in url for k in ("/talent/dashboard", "/talent/matches", "/talent/applications", "/dashboard"))


def ensure_logged_in(page, interactive_wait_seconds=300):
    """
    Navigate to Jobgether and verify login.
    If not logged in, wait for the user to log in once in the opened Chrome window.
    """
    logging.info("[Jobgether] Navigating to Jobgether to verify session...")
    try:
        page.goto("https://jobgether.com/", wait_until="domcontentloaded", timeout=45000)
    except Exception as e:
        logging.warning(f"[Jobgether] Initial navigation warning: {e}")

    human_delay(2.5, 4.0)

    # Check if already authenticated on any page/tab
    for p in list(page.context.pages):
        try:
            if is_logged_in_to_jobgether(p):
                logging.info("[Jobgether] Active Jobgether session confirmed!")
                return True
        except Exception:
            pass

    if interactive_wait_seconds <= 0:
        logging.error("[Jobgether] Session expired in headless mode. Run: python3 run_all.py --login-jobgether")
        notify_macos("Jobgether Login Expired", "Session expired. Run: python3 run_all.py --login-jobgether", is_urgent=True)
        return False

    print("\n" + "=" * 65)
    print("  [ACTION REQUIRED] PLEASE LOG IN TO JOBGETHER IN CHROME")
    print("  Google Chrome has opened with the Jobgether portal.")
    print("  Please log in using your Jobgether account (Google SSO, LinkedIn, or Email).")
    print(f"  Waiting up to {interactive_wait_seconds} seconds for login to complete...")
    print("=" * 65 + "\n")
    notify_macos("Jobgether Automation", "Please log in once in the opened Chrome window.", is_urgent=True)

    # Click Sign In / Log In if visible
    try:
        signin_button = page.locator("a:has-text('Sign in'), a:has-text('Log in'), button:has-text('Sign in'), button:has-text('Log in')").first
        if signin_button.count() > 0 and signin_button.is_visible(timeout=2000):
            signin_button.click()
            human_delay(1.5, 2.5)
    except Exception:
        pass

    try:
        page.bring_to_front()
    except Exception:
        pass

    start_time = time.time()
    while time.time() - start_time < interactive_wait_seconds:
        time.sleep(2)
        try:
            for p in list(page.context.pages):
                if is_logged_in_to_jobgether(p):
                    logging.info("[Jobgether] Login detected! Saving persistent session.")
                    print("[SUCCESS] Jobgether login detected and saved to persistent Chrome profile!")
                    human_delay(2.0, 3.5)
                    return True
        except Exception:
            pass

    logging.error("[Jobgether] Timed out waiting for Jobgether login.")
    return False


def refresh_jobgether_profile(page, config, ledger, logs_dir):
    """
    Daily Candidate Profile & CV Refresh on Jobgether:
      1. Generates freshly dated Master Resume PDF.
      2. Uploads to candidate profile to reset active candidate freshness timestamp.
    """
    logging.info("[Jobgether] Starting daily profile refresh...")
    try:
        try:
            page.goto("https://jobgether.com/talent/profile", wait_until="domcontentloaded", timeout=30000)
        except Exception:
            page.goto("https://jobgether.com/profile", wait_until="domcontentloaded", timeout=30000)
        human_delay(3.0, 5.0)

        fresh_pdf = naukri_agent.ensure_master_resume_pdf(config)
        refreshed = False

        # Look for resume file inputs
        file_inputs = page.locator("input[type='file'][accept*='pdf' i], input[type='file']")
        if file_inputs.count() > 0:
            file_input = file_inputs.first
            file_input.set_input_files(fresh_pdf)
            human_delay(3.0, 5.0)
            logging.info("[Jobgether] Uploaded freshly dated Master Resume PDF!")
            refreshed = True

        # Save changes button if present
        save_btn = page.locator("button:has-text('Save'), button:has-text('Update'), button[type='submit']").first
        if save_btn.count() > 0 and save_btn.is_visible(timeout=1500):
            save_btn.click()
            human_delay(2.0, 3.0)

        ledger["last_profile_refresh_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ledger["profile_refresh_count"] = ledger.get("profile_refresh_count", 0) + 1
        save_jobgether_ledger(logs_dir, ledger)
        logging.info("[Jobgether] Profile refresh completed successfully.")
        return True
    except Exception as e:
        logging.warning(f"[Jobgether] Profile refresh encountered warning: {e}")
        return False


def extract_and_bridge_emails(job_title, company_name, description_text, config, logs_dir):
    """Search JD text for HR/recruiter emails and dispatch to Dropzone ticket."""
    email_pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    found_emails = re.findall(email_pattern, description_text)
    valid_emails = []
    
    # Filter out generic domains
    ignore_domains = ['jobgether.com', 'example.com', 'w3.org', 'schema.org', 'sentry.io', 'github.com']
    for em in found_emails:
        em_clean = em.lower().strip()
        domain = em_clean.split('@')[-1]
        if any(ign in domain for ign in ignore_domains):
            continue
        if em_clean not in valid_emails:
            valid_emails.append(em_clean)

    if not valid_emails:
        return []

    logging.info(f"[Jobgether] Extracted HR email(s) for {company_name}: {valid_emails}")
    dropzone_dir = email_agent.get_dropzone_path(config)
    os.makedirs(dropzone_dir, exist_ok=True)

    for em in valid_emails:
        ticket_filename = f"jobgether_{int(time.time())}_{company_name.replace(' ', '_')}.txt"
        ticket_path = os.path.join(dropzone_dir, ticket_filename)
        try:
            with open(ticket_path, "w", encoding="utf-8") as f:
                f.write(f"Company: {company_name}\n")
                f.write(f"Role: {job_title}\n")
                f.write(f"Email: {em}\n")
                f.write(f"Source: Jobgether Remote Job Portal\n")
                f.write(f"\n--- Job Description ---\n")
                f.write(description_text[:3000])
            logging.info(f"[Jobgether] Created Dropzone email ticket -> {ticket_filename}")
        except Exception as e:
            logging.error(f"[Jobgether] Failed to write dropzone ticket: {e}")

    return valid_emails


def apply_to_jobgether_jobs(page, config, ledger, logs_dir, max_applies=None):
    """Search for target remote jobs on Jobgether and execute auto-apply or email extraction."""
    jg_cfg = config.get("jobgether", {})
    daily_limit = jg_cfg.get("daily_apply_limit", 50)
    per_run_limit = jg_cfg.get("apply_limit_per_run", 25)
    target_applies = min(max_applies or per_run_limit, daily_limit)

    applies_today = count_applies_today(ledger)
    remaining_today = max(0, daily_limit - applies_today)
    target_applies = min(target_applies, remaining_today)

    logging.info(f"[Jobgether] Target applies for this run: {target_applies} (Today so far: {applies_today}/{daily_limit})")
    if target_applies <= 0:
        logging.info("[Jobgether] Daily application cap reached. Skipping application run.")
        return 0

    search_cfg = jg_cfg.get("search", {})
    queries = search_cfg.get("queries", [
        "Java Full Stack Developer",
        "Spring Boot Microservices",
        "Full Stack Developer React Java",
        "Java Backend Developer AWS",
        "Python FastAPI Developer"
    ])
    excluded_keywords = search_cfg.get("excluded_title_keywords", [
        ".net", "c#", "php", "wordpress", "salesforce", "sap", "manual testing",
        "qa automation", "sdet", "director", "vp of", "lead architect"
    ])
    max_min_exp = search_cfg.get("max_min_experience_allowed", 5)
    default_pitch = search_cfg.get("default_pitch_note", "")

    applied_count = 0
    applied_records = ledger.setdefault("applied_jobs", {})

    for query in queries:
        if applied_count >= target_applies:
            break

        logging.info(f"[Jobgether] Searching jobs for query: '{query}'...")
        search_url = f"https://jobgether.com/search-offers?keyword={quote_plus(query)}"

        try:
            page.goto(search_url, wait_until="domcontentloaded", timeout=45000)
            human_delay(3.0, 4.5)
        except Exception as e:
            logging.warning(f"[Jobgether] Search navigation warning for '{query}': {e}")
            continue

        # Collect unique visible offer links (Jobgether duplicates links for mobile/desktop + 'View job')
        offer_items = []
        try:
            offer_items = page.evaluate("""() => {
                const seen = new Set();
                const out = [];
                for (const a of document.querySelectorAll('a[href*="/offer/"]')) {
                    if (a.offsetParent === null) continue;
                    const href = a.getAttribute('href') || '';
                    const text = (a.innerText || '').trim();
                    if (!href || !text || text.toLowerCase() === 'view job') continue;
                    if (seen.has(href)) continue;
                    seen.add(href);
                    out.push({ href, title: text });
                }
                return out;
            }""")
        except Exception:
            offer_items = []

        logging.info(f"[Jobgether] Found {len(offer_items)} visible offer(s) for query '{query}'")

        for idx, item in enumerate(offer_items):
            if applied_count >= target_applies:
                break

            try:
                href = item.get("href", "")
                title = (item.get("title") or "Remote Role").strip()
                offer_url = ("https://jobgether.com" + href) if href.startswith("/") else href

                # Check excluded title keywords
                title_lower = title.lower()
                if any(excl.lower() in title_lower for excl in excluded_keywords):
                    continue

                if offer_url in applied_records:
                    continue

                page.goto(offer_url, wait_until="domcontentloaded", timeout=35000)
                human_delay(2.0, 3.0)

                company = "Remote Company"
                try:
                    comp_loc = page.locator("a[href*='/company/'], span[class*='company' i], div[class*='company' i]").first
                    if comp_loc.count() > 0:
                        c_txt = (comp_loc.inner_text(timeout=800) or "").strip()
                        if c_txt and len(c_txt) < 80:
                            company = c_txt
                except Exception:
                    pass

                dedup_key = f"{title.lower()}::{company.lower()}"
                if dedup_key in applied_records:
                    continue

                # Get description text
                desc_text = ""
                try:
                    desc_loc = page.locator("main, div[class*='description' i], div[class*='job-detail' i]").first
                    if desc_loc.count() > 0:
                        desc_text = desc_loc.inner_text(timeout=1500) or ""
                except Exception:
                    pass

                # Experience check in description
                exp_match = re.search(r'(\d+)\+?\s*(?:-\s*(\d+))?\s*(?:years?|yrs?)\s+(?:of\s+)?experience', desc_text, re.IGNORECASE)
                if exp_match and int(exp_match.group(1)) > max_min_exp:
                    continue

                # Check HR emails in description
                extracted_emails = []
                if search_cfg.get("extract_hr_emails_to_dropzone", True) and desc_text:
                    extracted_emails = extract_and_bridge_emails(title, company, desc_text, config, logs_dir)

                # Check external APPLY anchor (<a href="...">APPLY</a>) excluding marketing /auto-apply links
                ext_href = ""
                try:
                    ext_link = page.locator("main a:has-text('APPLY'), main a:has-text('Apply')").first
                    if ext_link.count() > 0:
                        cand_href = ext_link.get_attribute("href") or ""
                        if cand_href and "/auto-apply" not in cand_href and "jobgether.com" not in cand_href:
                            ext_href = cand_href
                except Exception:
                    pass

                if ext_href or desc_text:
                    try:
                        import ats_bridge
                        ats_type, ats_url = ats_bridge.find_ats_url_in_text(ext_href or desc_text, resolve_shorteners=True)
                        if ats_type and ats_url:
                            ats_bridge.queue_ats_job_to_dropzone(
                                ats_type=ats_type, url=ats_url, title=title, company=company,
                                source="Jobgether", jd_text=desc_text[:3000], config=config
                            )
                            applied_records[offer_url] = {
                                "title": title, "company": company,
                                "applied_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                "status": f"QUEUED_{ats_type.upper()}_ATS", "ats_url": ats_url, "source": "jobgether"
                            }
                            save_jobgether_ledger(logs_dir, ledger)
                            logging.info(f"[Jobgether -> ATS Bridge] Routed {ats_type.upper()} role '{title}' at '{company}'")
                            continue
                    except Exception:
                        pass

                # Look for native Jobgether APPLY button (not AUTO APPLY marketing/premium gate)
                apply_btn = page.locator("main button:text-is('APPLY'), main button:text-is('Apply'), main button:has-text('Quick Apply')").first
                if apply_btn.count() > 0 and apply_btn.is_visible(timeout=1500) and not ext_href:
                    apply_btn.click(timeout=3000)
                    human_delay(2.0, 3.0)

                    pitch_box = page.locator("div[role='dialog'] textarea, textarea[placeholder*='pitch' i], textarea[placeholder*='cover' i]").first
                    if pitch_box.count() > 0 and pitch_box.is_visible(timeout=1500):
                        pitch_box.fill(default_pitch)
                        human_delay(1.0, 1.5)

                    submit_btn = page.locator("div[role='dialog'] button:has-text('Submit'), div[role='dialog'] button:has-text('Send'), div[role='dialog'] button:has-text('Confirm')").first
                    if submit_btn.count() > 0 and submit_btn.is_visible(timeout=1500):
                        submit_btn.click(timeout=3000)
                        human_delay(2.0, 3.0)
                        applied_count += 1
                        applied_records[offer_url] = {
                            "title": title, "company": company,
                            "applied_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "status": "APPLIED", "query": query, "source": "jobgether"
                        }
                        applied_records[dedup_key] = applied_records[offer_url]
                        save_jobgether_ledger(logs_dir, ledger)
                        logging.info(f"✅ Applied ({applied_count}/{target_applies}): '{title}' at '{company}'")
                        notify_macos("Jobgether Auto-Apply", f"Submitted application: {title} at {company}")
                        continue

                if extracted_emails:
                    applied_records[offer_url] = {
                        "title": title, "company": company,
                        "applied_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "status": "HR_EXTRACTED", "emails": extracted_emails,
                        "query": query, "source": "jobgether"
                    }
                    save_jobgether_ledger(logs_dir, ledger)
                elif ext_href:
                    applied_records[offer_url] = {
                        "title": title, "company": company,
                        "applied_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "status": "SKIPPED_EXTERNAL_SITE", "url": ext_href,
                        "query": query, "source": "jobgether"
                    }
                    save_jobgether_ledger(logs_dir, ledger)

                human_delay(1.0, 2.0)

            except Exception as e:
                logging.warning(f"[Jobgether] Error processing listing #{idx}: {e}")
                continue

    return applied_count


def run_jobgether_pipeline(mode="apply", max_applies=None, force_headed=False):
    """Entry point for Jobgether automation pipeline."""
    config = email_agent.load_config()
    jg_cfg = config.get("jobgether", {})
    if not jg_cfg.get("enabled", True):
        logging.info("[Jobgether] Jobgether agent is disabled in config.json.")
        return

    logs_dir = platform_utils.resolve_path(config.get("paths", {}).get("logs"), "logs", BASE_DIR)
    ledger = load_jobgether_ledger(logs_dir)

    needs_initial_login = not ledger.get("login_verified", False)
    is_headed = force_headed or (mode == "login") or (needs_initial_login and sys.stdin.isatty())
    is_headless = False if is_headed else bool(jg_cfg.get("headless", False))

    try:
        with sync_playwright() as playwright:
            context = launch_jobgether_browser(playwright, config, force_headed=is_headed)
            page = context.pages[0] if context.pages else context.new_page()
            try:
                page.bring_to_front()
            except Exception:
                pass

            try:
                wait_secs = 0 if is_headless else (300 if (mode == "login" or needs_initial_login) else 30)
                logged_in = ensure_logged_in(page, interactive_wait_seconds=wait_secs)
                if not logged_in:
                    ledger["login_verified"] = False
                    save_jobgether_ledger(logs_dir, ledger)
                    logging.error("[Jobgether] Authentication required. Run with --login-jobgether to authenticate.")
                    print("[Jobgether] Authentication required. Please run: python3 run_all.py --login-jobgether")
                    return

                ledger["login_verified"] = True
                save_jobgether_ledger(logs_dir, ledger)

                if mode == "login":
                    logging.info("[Jobgether] Login verification complete! Persistent profile is ready.")
                    print("\n[SUCCESS] Jobgether session verified and persistent Chrome profile is saved!\n")
                    return

                if mode in ("refresh", "all"):
                    refresh_jobgether_profile(page, config, ledger, logs_dir)

                if mode in ("apply", "all"):
                    apply_to_jobgether_jobs(page, config, ledger, logs_dir, max_applies=max_applies)

            finally:
                try:
                    context.close()
                except Exception:
                    pass
    except KeyboardInterrupt:
        print("\n[Jobgether] Execution cancelled by user.")
        return


def main():
    parser = argparse.ArgumentParser(description="Jobgether Automation Agent")
    parser.add_argument("--mode", choices=["login", "refresh", "apply", "all"], default="apply", help="Operating mode.")
    parser.add_argument("--max-applies", type=int, default=None, help="Maximum jobs to apply in this session.")
    parser.add_argument("--headed", action="store_true", help="Run with visible browser window.")
    parser.add_argument("--headless", action="store_true", help="Force headless browser execution.")
    args = parser.parse_args()

    force_headed = False
    if args.headed or args.mode == "login":
        force_headed = True
    elif args.headless:
        force_headed = False

    with MacKeepAwake():
        run_jobgether_pipeline(mode=args.mode, max_applies=args.max_applies, force_headed=force_headed)


if __name__ == "__main__":
    main()
