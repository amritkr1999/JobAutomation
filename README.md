<div align="center">

# ⚡ JobAutomation Engine
### Autonomous Multi-Platform Job Application, ATS Resume Tailoring & Recruiter Outreach Platform

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-lightgrey.svg)]()
[![Playwright](https://img.shields.io/badge/playwright-chromium-green.svg)](https://playwright.dev/)
[![Local LLM](https://img.shields.io/badge/LLM-Ollama%20%7C%20Llama%203.1-orange.svg)](https://ollama.com/)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/License-PolyForm%20Noncommercial-red.svg)](LICENSE)
[![Maintenance](https://img.shields.io/badge/Maintained%3F-yes-brightgreen.svg)]()

<p align="center">
  <b>Tired of sending hundreds of job applications manually?</b><br>
  JobAutomation is an enterprise-grade autonomous agent framework that searches jobs, dynamically tailors ATS-compliant resumes with local LLMs, solves recruiter screening forms, and tracks applications across 10+ major hiring platforms.
</p>

[Quick Start](#-quick-start) •
[Features](#-key-features) •
[Architecture](#-system-architecture) •
[Configuration](#-configuration) •
[Web Dashboard](#-web-dashboard) •
[License](#-license--anti-theft-notice)

---

</div>

## 📌 System Architecture

![Architecture](assets/architecture_diagram.png)

The engine coordinates multiple independent platform workers via a unified orchestrator and event bus:

```
                                 [ Unified Orchestrator: run_all.py ]
                                                │
       ┌───────────────────────┬────────────────┼───────────────────────┐
       ▼                       ▼                ▼                       ▼
 [ LinkedIn Agent ]    [ Naukri Agent ]   [ Instahyre Agent ]    [ Greenhouse / Workday ]
  • Easy Apply solver   • Headline toggle  • Opportunity feed     • Custom portal parser
  • Recruiter posts     • QA question bank • One-click apply      • Form auto-fill
  • Network outreach    • HR email mining  • Timestamp heartbeat  • Dry-run review mode
       │                       │                │                       │
       └───────────────────────┴────────────────┴───────────────────────┘
                                                │
                                                ▼
                                   [ Local ATS Resume Engine ]
                                    • Ollama LLM / Llama 3.1
                                    • ReportLab 1-page PDF compiler
                                    • Dynamic keyword injection
                                                │
                                                ▼
                          ┌───────────────────────────────────────────┐
                          │   Direct Outreach Dispatchers             │
                          │   • Cold Email (Gmail SMTP + SSL)         │
                          │   • WhatsApp Web (Playwright + wa.me)     │
                          └───────────────────────────────────────────┘
```

---

## 🚀 Key Features

### 🌐 13 Automated Hiring Platforms & Handlers
- **LinkedIn**: Pan-India & Remote multi-query search with virtual list scrolling, 1-click Easy Apply solver, and intelligent ATS bridge routing for external Workday/Greenhouse/Forms links.
- **LinkedIn Connection Outreach**: Targeted outreach to Hiring Managers and Technical Recruiters at priority hiring companies and staffing agencies, with automated post-acceptance welcome messaging and an existing 1st-degree connection fallback (`fallback_to_existing_connections`) that skips prior chats (`skip_if_prior_chat_exists`).
- **Naukri**: Heartbeat profile refresh toggles, automated 1-click apply, multi-page pagination, and smart answering of recruiter screening questions.
- **Indeed, Foundit & Shine**: High-volume job search filtering by experience, salary, and location with negative keyword exclusions.
- **Wellfound & Jobgether**: Startup ecosystems and remote global job hunting automation.
- **Downstream ATS Engines (Greenhouse, Workday, Forms)**: On-demand automated form fillers that process external career portal links routed from job boards without rigid quota penalties.

### 🔍 Continuous Telemetry & Bottleneck Diagnostics Engine
- **Live Platform Health Tracking**: Audits all 13 pipelines in real-time, categorizing health status (`OPTIMAL`, `BOTTLENECKED`, `STARVED`, `MISMATCHED`, `READY / ON-DEMAND`).
- **Real-World Conversion vs Theoretical Quota**: Exposes true conversion rates (e.g. 70%–84% efficiency across viable channels) vs artificial aggregate maximum safety caps.
- **7-Day Rolling Growth Audit**: Compares week-over-week application volume (+128% growth tracking) and provides a daily breakdown matrix.
- **Autonomous Roadblock Diagnostics**: Identifies exact runtime obstacles (e.g. stepper form halts, feed exhaustion, query limits) and outputs step-by-step overcoming strategies.

### 🎯 Dynamic ATS Resume & Multi-Role Career Targeting Engine
- Generates **custom, ATS-optimized 1-page executive resumes** tailored specifically to each target Job Description on the fly.
- **5 Specialized Career Tracks Supported Out-of-the-Box**:
  1. **Full Stack / Backend Software Engineer**: Java 21, Spring Boot 3, Microservices, Python FastAPI, React 19, PostgreSQL, AWS.
  2. **Forward Deployed Engineer (FDE / Solutions Engineer)**: Enterprise integrations, rapid prototyping (POC/MVP), client architecture, data pipelines, AWS deployments.
  3. **Technical Project Manager (TPM / Scrum Master)**: Agile/Scrum sprint delivery, Jira/Linear governance, critical path dependency tracking, cross-functional engineering alignment.
  4. **Data Analyst**: Relational data modeling, SQL query optimization (40-65% speedups), Power BI, automated ETL pipelines.
  5. **Data Scientist / Applied ML**: Applied ML pipelines, NLP/embeddings, OCR document extraction, and model evaluation.
- **Dynamic 1-Page Layout Budgeting**: ReportLab vector PDF compiler with auto-compaction algorithms that adaptively compress margins and typography, guaranteeing the resume never spills onto an awkward second page.
- **Adaptive Subtitles, Role-Filtered Skills & Keyword Ranking**: Automatically formats role-aligned headlines (e.g. `Forward Deployed Engineer | Python • Java • PostgreSQL • AWS • API Integrations`), filters out unrelated track skill categories unless requested by the role/JD, and bubbles up JD-demanded keywords to the top of experience bullets.
- **Curated Standalone Resume Templates**: Includes production-grade Markdown templates for quick review or direct portal uploads:
  - [`Amrit_Kumar_Forward_Deployed_Engineer_Resume.md`](file:///Users/amrit/Documents/JobAutomation/Amrit_Kumar_Forward_Deployed_Engineer_Resume.md)
  - [`Amrit_Kumar_Technical_Project_Manager_Resume.md`](file:///Users/amrit/Documents/JobAutomation/Amrit_Kumar_Technical_Project_Manager_Resume.md)
  - [`Amrit_Kumar_Data_Analyst_Resume.md`](file:///Users/amrit/Documents/JobAutomation/Amrit_Kumar_Data_Analyst_Resume.md)
  - [`Amrit_Kumar_Data_Scientist_Resume.md`](file:///Users/amrit/Documents/JobAutomation/Amrit_Kumar_Data_Scientist_Resume.md)
- Utilizes local LLMs (**Ollama / Llama 3.1**) or cloud APIs to analyze job descriptions, extract recruiter focus areas, and highlight matching competencies.
- Produces clean vector PDFs via **ReportLab** with clickable hyperlinks, strict typography margins, and zero ATS parsing errors.

### 📬 Smart Cold Emailing & Lead Dropzone
- Monitors incoming JDs via local directory (`dropzone/`) or cloud sync.
- Automatically extracts HR emails from flyer images using **Tesseract OCR** and LLM entity extraction.
- Dispatches tailored resumes and personalized cover emails through Gmail SMTP with domain throttling and daily safety quotas.

### 📱 Direct WhatsApp Recruiter Outreach & One-Tap Click-to-Chat
- **Automated Phone Extraction**: Extracts hiring manager and agency WhatsApp numbers from LinkedIn posts, Naukri cards, dropzone screenshots, and text dumps.
- **Dual Execution Engine**: Runs **automated Playwright WhatsApp Web dispatch** (default) with tailored resume PDF attachment, or **assisted 1-Tap Click-to-Chat links** (`wa.me`) delivered as interactive buttons to your Telegram bot (`--assisted` or `/whatsapp`).
- **Anti-Ban Throttling**: Strict daily safety pacing (default: 10 messages/day, 90–180s randomized jitter delays, 10:00 AM–6:30 PM IST Mon–Sat business hours gate, dynamic spintax variation) and invalid number checks to keep your personal WhatsApp account secure.

### 🛡️ Humanized Browsing, Cross-Platform OS Support & Account Safety
- **Native macOS, Windows & Linux Support** via [`platform_utils.py`](platform_utils.py): Cross-platform advisory file locking (`fcntl` on Unix / `msvcrt` on Windows), UTF-8 logging & console stdio, OS-aware Chrome/Tesseract/ffmpeg/yt-dlp discovery, portable relative/base path resolution, and native keep-awake (`caffeinate` on macOS, `SetThreadExecutionState` on Windows).
- Uses persistent, dedicated browser profiles for each platform (`browser_profile/`).
- Humanized cursor movements, randomized interaction intervals (4–8s), and exponential backoff to avoid detection.
- Configurable daily quota gates to stay strictly within platform limits (e.g. 12/day LinkedIn connection safety limit to avoid 7-day platform invitation restrictions).

---

## 🏁 Quick Start

### 1. Prerequisites
- **Python 3.9+** (macOS, Windows 10/11, or Linux)
- **Google Chrome** installed (or Playwright's bundled Chromium fallback)
- **Tesseract OCR** on `PATH` (for flyer/screenshot OCR) and optional **ffmpeg** + **yt-dlp** (for Reel knowledge ingestion)
- **Ollama** running locally (Optional, for offline LLM resume tailoring):
  ```bash
  # macOS / Linux:
  curl -fsSL https://ollama.com/install.sh | sh
  # Windows: install from https://ollama.com/download/windows
  ollama run llama3.1:8b
  ```

### 2. Option A — 1-Prompt Setup with an AI Coding Assistant (Antigravity, Claude, Cursor, etc.)
If you're using an AI assistant on Windows, macOS, or Linux, open a workspace folder and paste this prompt:

> Clone https://github.com/amritkr1999/JobAutomation.git, check/install Python 3.9+, Git, Google Chrome, Tesseract OCR, and Ollama (llama3.1:8b) if missing, create a venv, run python setup_wizard.py, help me fill in my personal details in config.json and data/master_resume.json, run python run_all.py --status and python run_all.py --login-all so I can sign in to my job portals, and launch python dashboard.py --open.

### 3. Option B — Manual Clone & Install
```bash
git clone https://github.com/amritkr1999/JobAutomation.git
cd JobAutomation

# Create virtual environment
python3 -m venv venv          # On Windows: python -m venv venv
source venv/bin/activate      # On Windows: venv\Scripts\activate

# Run Automated Setup Wizard
python setup_wizard.py
```

The setup wizard (`python setup_wizard.py`, or `python setup_wizard.py --reconfigure` anytime) works for **any degree or profession** (BBA, B.Com, MBA, Operations, Finance & Accounting, Business/Data Analytics, Sales & Client Success, HR, Service Industry, or Software Engineering). It lets you choose an industry starter preset or enter your own role, degree, core skills, and target search titles interactively—generating tailored `config.json`, `data/master_resume.json`, `data/qa_memory.json`, and `templates/*.txt` files automatically. Empty optional fields (such as GitHub for non-tech roles) are cleanly omitted from PDFs, emails, and forms.

> **New User / Windows Setup Note:** Pick your preset or custom defaults during `python setup_wizard.py` (or pass `--preset finance_accounting` / `operations_service` / `business_analyst` / `sales_client_success` / `hr_talent` / `software_engineering`), customize your experience bullets in `data/master_resume.json`, and run `python run_all.py --login-all` once to sign in to each portal. `platform_utils.py` automatically detects Chrome, Tesseract OCR, and `ffmpeg` on Windows (`msvcrt` locking + UTF-8 logging).

### 4. Adaptive Hardware Scaling & Minimum System Requirements
The engine automatically inspects host specs at startup via [`hardware_profiler.py`](hardware_profiler.py) (`--status` and `setup_wizard.py`) and scales AI inference, CPU threads, RAM keep-alive, and per-wave batch sizes dynamically so every feature (AI emails, AI JD-tailored resumes, AI cover letters, and screening Q&A) runs smoothly without freezing modest laptops:

- **Minimum Thresholds:** **4 GB RAM** (8 GB+ recommended for local LLMs), **2+ CPU threads**, and **5 GB free disk** (10 GB+ if pulling local models).
- **Automatic Hardware Tiers (`ollama.auto_scale: true`):**
  | Tier | Detected Hardware | Active Local Model | CPU Thread Cap | Context / Keep-Alive | Per-Wave Cap |
  | :--- | :--- | :--- | :--- | :--- | :--- |
  | **HIGH** | Apple Silicon / GPU >= 6 GB VRAM / >= 24 GB RAM | `llama3.1:8b` | Auto | `4096` / `10m` | Full config |
  | **BALANCED** | 12–16 GB RAM CPU-only (e.g., Intel i5-8365U) | `llama3.2:3b` | `~50%` cores (`num_thread`) | `2048` / `2m` | `25` / run |
  | **LIGHT** | 8–12 GB RAM CPU-only | `llama3.2:1b` | `~50%` cores (`num_thread`) | `1536` / `60s` | `15` / run |
  | **MINIMAL** | < 8 GB RAM or tight disk | Cloud LLM (`ai_cloud`) / `1b` | `1–2` threads | `1024` / `30s` | `10` / run |
- **Optional Zero-Load Cloud AI Fallback (`ai_cloud`):** On very low-spec laptops, set `"ai_cloud": {"provider": "groq", "api_key": "...", "prefer_cloud": true}` (or `"gemini"`) in `config.json` for instant AI email and resume tailoring with **0% local CPU/RAM usage**.
- **Sequential Single-Browser Execution:** `run_all.py` runs portals one at a time (closing each headless Chrome context before opening the next) and stops the dashboard cleanly (`0 MB RAM`).

---

## ⚙️ Configuration

All runtime behavior is governed by `config.json`. To customize:

### Personal Profile (`profile`)
```json
{
  "profile": {
    "full_name": "Your Name",
    "email": "your_email@gmail.com",
    "phone": "+1-555-0199",
    "location": "Bengaluru, India",
    "notice_period": "15 days",
    "total_experience": "3.5 Years",
    "linkedin": "https://linkedin.com/in/yourprofile",
    "github": "https://github.com/yourusername"
  }
}
```

### Email Credentials (`email`)
To enable automated recruiter cold outreach:
```json
{
  "email": {
    "smtp_server": "smtp.gmail.com",
    "smtp_port": 587,
    "sender_name": "Your Name",
    "sender_email": "your_email@gmail.com",
    "sender_app_password": "xxxx xxxx xxxx xxxx"
  }
}
```
*(Generate an App Password in your Google Account under Security → 2-Step Verification → App Passwords).*

### Platform Credentials & Browser Profiles
The first time you run an agent with `--headed`, log into your respective account manually. The session cookies will be saved in `browser_profile/<platform>` and reused automatically for all subsequent headless runs.

---

## 🖥️ Usage

### Run Unified Application Engine
```bash
# Check quota status and progress
python3 run_all.py --status

# Live bottleneck diagnostics & overcoming guide across all 13 platforms
python3 run_all.py --health

# 7-day weekly comparison audit & day-by-day volume matrix
python3 run_all.py --weekly-status

# Dry-run without submitting final applications
python3 run_all.py --dry-run

# Run active 5-wave daily automation pipeline
python3 run_all.py
```

### LinkedIn Outreach & Target Management
```bash
# List active target hiring companies & recruitment agencies
python3 linkedin_agent.py --list-targets

# Add target hiring companies to connection outreach queue
python3 linkedin_agent.py --add-company "Salesforce" "Target" "Nvidia"

# Add recruitment agencies to target outreach queue
python3 linkedin_agent.py --add-agency "Michael Page" "TEKsystems"

# Scan accepted connections & send post-acceptance welcome direct messages
python3 linkedin_agent.py --mode check_accepted
```

### Run Individual Agents & Outreach Engines
```bash
python3 linkedin_agent.py   # Run LinkedIn Easy Apply & Outreach
python3 naukri_agent.py     # Run Naukri Heartbeat & Apply
python3 instahyre_agent.py  # Run Instahyre Pipeline
python3 indeed_agent.py     # Run Indeed India Pipeline
python3 foundit_agent.py    # Run Foundit Pipeline
python3 shine_agent.py      # Run Shine.com Pipeline
python3 wellfound_agent.py  # Run Wellfound Startup Pipeline
python3 agent.py            # Run Dropzone Cold Email Dispatcher
python3 run_all.py --whatsapp          # Dispatch queued WhatsApp recruiter leads
python3 whatsapp_agent.py --login      # One-time WhatsApp Web QR authentication
python3 whatsapp_agent.py --dispatch   # Automated WhatsApp outreach + PDF resume
python3 whatsapp_agent.py --dispatch --assisted  # Push 1-tap wa.me links to Telegram
```

### Launch Mission Control Web Dashboard
Monitor live telemetry, application history, bottlenecks, recruiter replies, and review pending questions:
```bash
# macOS background service
./manage_dashboard.sh start
./manage_dashboard.sh status

# Windows / Cross-platform direct launch (opens browser automatically)
python dashboard.py --open
```
Open **`http://localhost:8765`** in your browser (or double-click **`Job Automation Dashboard.app`** on macOS) to view the real-time operational dashboard and the **`🔍 Live Bottlenecks & Weekly Health`** tab. On Windows, schedule recurring runs of `python run_all.py` via **Windows Task Scheduler** instead of macOS `launchd`.

---

## 🔒 Security & Privacy Notice

- **Your credentials stay local**: This software never uploads your passwords, resumes, or cookies to external servers. All operations run directly on your own machine.
- **Never commit `config.json` or `browser_profile/`**: Ensure `.gitignore` remains intact when pushing forks or modifications.

---

## ⚖️ License & Anti-Theft Notice

Copyright © 2026 **Amrit Kumar**. All rights reserved.

Licensed under the **PolyForm Noncommercial License 1.0.0**:
- **Permitted**: You are free to view, clone, modify, and run this project for your own **personal, non-commercial job hunting**.
- **Prohibited**: You may **NOT** sell, rent, commercialize, or re-distribute this software under your own name or brand.
- **Attribution**: Any public fork or derivative must retain prominent author attribution to **Amrit Kumar**. Unauthorized rebranding or scraping will result in immediate DMCA takedown actions.

---

<div align="center">
  <b>Built with ❤️ by Amrit Kumar</b><br>
  <i>Empowering job seekers with autonomous intelligence.</i>
</div>
