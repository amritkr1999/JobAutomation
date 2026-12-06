#!/usr/bin/env python3
"""
domain_presets.py — Industry, Degree & Role Starter Presets for Onboarding
Used by setup_wizard.py so new users from any educational or career background
(BBA, B.Com, Finance, Operations, Analytics, Sales, HR, Service Industry, or Engineering)
can pick a preset or enter custom defaults that customize config.json, master_resume.json,
and qa_memory.json for their exact profession.
"""

from typing import Dict, Any, List


DOMAIN_PRESETS: List[Dict[str, Any]] = [
    {
        "key": "finance_accounting",
        "label": "Finance, Accounting & Audit (B.Com / M.Com / CA Inter / MBA Finance)",
        "industry": "Finance & Accounting",
        "default_degree": "B.Com (Bachelor of Commerce)",
        "default_role": "Financial Analyst",
        "core_skills": [
            "Financial Modeling", "Advanced Excel", "Tally Prime", "SAP FICO",
            "GST & TDS Compliance", "Accounts Reconciliation", "MIS Reporting", "Auditing"
        ],
        "target_roles": [
            "Financial Analyst", "Accounts Executive", "Finance Executive", "MIS & Reporting Analyst"
        ],
        "excluded_titles": [
            "software engineer", "java developer", "react developer", "devops",
            "full stack", "frontend", "backend engineer", "director", "vp ", "chief financial officer"
        ],
        "skill_categories": {
            "Financial Analysis & Accounting": [
                "Financial Modeling", "Accounts Payable & Receivable", "General Ledger Reconciliation",
                "Budgeting & Variance Analysis", "Financial Statement Analysis", "Cost Accounting"
            ],
            "Taxation & Compliance": [
                "GST Return Filing", "TDS Compliance", "Statutory Audit Support", "Internal Controls"
            ],
            "Tools & ERP Systems": [
                "Advanced Excel (Pivot Tables, XLOOKUP, Macros)", "Tally Prime", "SAP FICO", "QuickBooks", "Power BI"
            ],
        },
        "sample_bullets": [
            "Managed monthly general ledger reconciliations, accounts payable/receivable schedules, and month-end close reporting with 99.8% accuracy.",
            "Prepared financial variance reports and MIS dashboards in Advanced Excel and Tally Prime, cutting reporting turnaround time by 35%.",
            "Coordinated statutory audits, GST/TDS filings, and vendor invoice verification across cross-functional finance operations."
        ],
        "project_sample": {
            "id": "fin_automation",
            "name": "Automated Month-End Reconciliation & MIS Workbook",
            "subtitle": "Financial Reporting & Controls Initiative",
            "role": "Financial Analyst",
            "tags": ["excel", "financial modeling", "reconciliation", "mis", "tally", "gst"],
            "bullets": [
                "Built automated Excel reconciliation templates comparing ledger entries against bank statements and vendor invoices.",
                "Standardized weekly cash-flow and working-capital MIS reporting for senior finance leadership."
            ],
        },
        "certification_examples": [
            "Tally Prime & GST Certification",
            "Financial Modeling & Valuation (FMVA / Excel)"
        ],
        "headline_template": "{role} | {exp} | {skills} | {degree} | Notice: {notice}",
    },
    {
        "key": "operations_service",
        "label": "Business Operations & Service Delivery (BBA / MBA Operations / Service Industry)",
        "industry": "Business Operations & Service Delivery",
        "default_degree": "BBA (Bachelor of Business Administration)",
        "default_role": "Operations Executive",
        "core_skills": [
            "Operations Management", "SLA Governance", "Vendor Coordination",
            "SOP Documentation", "Process Improvement", "Client Escalation Handling",
            "Advanced Excel", "CRM Operations"
        ],
        "target_roles": [
            "Operations Executive", "Service Delivery Coordinator", "Process Associate", "Operations Analyst"
        ],
        "excluded_titles": [
            "software engineer", "java developer", "react developer", "devops",
            "full stack", "frontend", "backend engineer", "director", "vp "
        ],
        "skill_categories": {
            "Operations & Service Delivery": [
                "End-to-End Service Delivery", "SLA & TAT Management", "SOP Design & Compliance",
                "Vendor & Partner Coordination", "Client Escalation Resolution", "Quality Assurance Audits"
            ],
            "Process & Analytics Tools": [
                "Advanced Excel & Dashboards", "CRM Platforms (Freshdesk, Zendesk, Zoho)",
                "Root Cause Analysis", "Lean Process Improvement", "MIS Reporting"
            ],
        },
        "sample_bullets": [
            "Coordinated daily service-delivery operations across regional vendor partners, sustaining 97%+ on-time SLA adherence.",
            "Streamlined onboarding SOPs and escalation tracking in CRM tools, reducing average ticket resolution time by 30%.",
            "Compiled weekly operational KPI scorecards and capacity forecasts for management review using Advanced Excel."
        ],
        "project_sample": {
            "id": "ops_sla_initiative",
            "name": "Service SLA Optimization & Escalation Tracker",
            "subtitle": "Cross-Functional Process Improvement",
            "role": "Operations Executive",
            "tags": ["operations", "sla", "sop", "vendor", "crm", "excel", "service delivery"],
            "bullets": [
                "Mapped recurring service bottlenecks across client onboarding and established standardized SLA checklists.",
                "Reduced repeat customer escalations by 28% through proactive vendor follow-up workflows."
            ],
        },
        "certification_examples": [
            "Lean Six Sigma Green Belt / Process Excellence",
            "Customer Service & Operations Management Certification"
        ],
        "headline_template": "{role} | {exp} | {skills} | {degree} | Notice: {notice}",
    },
    {
        "key": "business_analyst",
        "label": "Business / Data Analyst & MIS (BBA / B.Com / B.Sc / Any Analytical Role)",
        "industry": "Business Intelligence & Analytics",
        "default_degree": "BBA / B.Com",
        "default_role": "Business Analyst",
        "core_skills": [
            "Advanced Excel", "SQL", "Power BI", "Business Requirements",
            "MIS Reporting", "KPI Tracking", "Stakeholder Management", "Data Visualization"
        ],
        "target_roles": [
            "Business Analyst", "MIS Executive", "Data Analyst", "Operations & Reporting Analyst"
        ],
        "excluded_titles": [
            "staff engineer", "principal architect", "java developer", "devops", "director", "vp "
        ],
        "skill_categories": {
            "Business Analysis & Reporting": [
                "Requirements Gathering (BRD / FRD)", "KPI & Dashboard Design", "Automated MIS Reporting",
                "Variance & Trend Analysis", "Stakeholder Alignment", "UAT Coordination"
            ],
            "Data & BI Tools": [
                "Advanced Excel (Pivot, Power Query, XLOOKUP)", "SQL (PostgreSQL / MySQL)",
                "Power BI", "Tableau", "Google Sheets & Looker Studio"
            ],
        },
        "sample_bullets": [
            "Translated business stakeholder requirements into KPI definitions, BRDs, and automated weekly Power BI / Excel dashboards.",
            "Queried and consolidated operational datasets using SQL and Excel Power Query, reducing manual reporting effort by 50%.",
            "Analyzed revenue, churn, and service-turnaround trends to surface actionable recommendations for leadership."
        ],
        "project_sample": {
            "id": "bi_kpi_suite",
            "name": "Executive Revenue & Operations KPI Dashboard",
            "subtitle": "Business Intelligence & MIS Automation",
            "role": "Business Analyst",
            "tags": ["business analyst", "excel", "power bi", "sql", "mis", "kpi", "reporting"],
            "bullets": [
                "Designed an interactive multi-region sales and service dashboard tracking revenue targets and SLA adherence.",
                "Automated daily data refreshes from CSV/SQL extracts, eliminating 6 hours/week of manual spreadsheet prep."
            ],
        },
        "certification_examples": [
            "Microsoft Power BI Data Analyst",
            "Business Analytics & Advanced Excel Certification"
        ],
        "headline_template": "{role} | {exp} | {skills} | {degree} | Notice: {notice}",
    },
    {
        "key": "sales_client_success",
        "label": "Sales, Business Development & Client Success (BBA / B.Com / Customer Service)",
        "industry": "Sales, BD & Client Success",
        "default_degree": "BBA (Bachelor of Business Administration)",
        "default_role": "Client Relationship Manager",
        "core_skills": [
            "Client Relationship Management", "B2B Sales", "Account Management",
            "Lead Qualification", "Negotiation", "CRM (Salesforce / HubSpot / Zoho)",
            "Customer Retention", "Proposal Presentations"
        ],
        "target_roles": [
            "Client Relationship Manager", "Business Development Executive", "Customer Success Executive", "Account Executive"
        ],
        "excluded_titles": [
            "software engineer", "java developer", "react developer", "devops",
            "full stack", "frontend", "director", "vp sales"
        ],
        "skill_categories": {
            "Sales & Account Growth": [
                "B2B & Enterprise Consultative Sales", "Client Onboarding & Retention",
                "Pipeline Forecasting", "Contract Renewal & Upselling", "Key Account Management"
            ],
            "Tools & Outreach": [
                "CRM Management (Salesforce, HubSpot, Zoho)", "LinkedIn Outreach",
                "Proposal & Pitch Deck Creation", "Excel Reporting"
            ],
        },
        "sample_bullets": [
            "Managed a portfolio of 40+ active client accounts, achieving 94% renewal rates and exceeding quarterly revenue targets.",
            "Owned end-to-end B2B sales cycles from outbound prospecting and discovery calls through contract closure in CRM.",
            "Partnered with service delivery teams to onboard new clients smoothly and resolve high-priority account requests."
        ],
        "project_sample": {
            "id": "client_retention_playbook",
            "name": "Account Onboarding & Renewal Playbook",
            "subtitle": "Customer Success & Retention Initiative",
            "role": "Client Relationship Manager",
            "tags": ["sales", "crm", "client management", "retention", "b2b", "onboarding"],
            "bullets": [
                "Created structured 30-60-90 day onboarding check-ins that reduced early-stage account churn by 22%.",
                "Standardized CRM pipeline hygiene and follow-up cadences across a 6-person sales & account team."
            ],
        },
        "certification_examples": [
            "HubSpot Inbound Sales / CRM Certification",
            "Customer Success Management Fundamentals"
        ],
        "headline_template": "{role} | {exp} | {skills} | {degree} | Notice: {notice}",
    },
    {
        "key": "hr_talent",
        "label": "Human Resources & Talent Acquisition (BBA / MBA HR)",
        "industry": "Human Resources",
        "default_degree": "BBA / MBA (HR)",
        "default_role": "HR Executive",
        "core_skills": [
            "Talent Acquisition", "Employee Onboarding", "HR Operations",
            "Payroll Coordination", "HRIS Management", "Interview Scheduling",
            "Employee Engagement", "Policy Compliance"
        ],
        "target_roles": [
            "HR Executive", "Talent Acquisition Specialist", "HR Operations Associate", "Recruiter"
        ],
        "excluded_titles": [
            "software engineer", "java developer", "devops", "full stack", "director", "vp "
        ],
        "skill_categories": {
            "Talent Acquisition & Recruiting": [
                "End-to-End Sourcing (Naukri, LinkedIn)", "Candidate Screening & Coordination",
                "Offer Rollout & Negotiation", "Hiring Manager Alignment"
            ],
            "HR Operations & Compliance": [
                "Employee Onboarding & Background Verification", "HRIS & Attendance Management",
                "Payroll Inputs & Statutory Compliance", "Employee Engagement & Policies"
            ],
        },
        "sample_bullets": [
            "Managed end-to-end recruitment lifecycle across corporate and operations roles, reducing average time-to-hire by 25%.",
            "Coordinated seamless new-hire onboarding, documentation verification, and HRIS record accuracy for 100+ employees.",
            "Supported monthly attendance reconciliation, payroll inputs, and employee grievance resolution."
        ],
        "project_sample": {
            "id": "hr_onboarding_sop",
            "name": "Structured Digital Onboarding & Recruitment Tracker",
            "subtitle": "HR Operations Standardization",
            "role": "HR Executive",
            "tags": ["hr", "recruitment", "onboarding", "hris", "payroll", "compliance"],
            "bullets": [
                "Implemented candidate pipeline trackers and pre-joining checklists cutting offer drop-offs by 18%.",
                "Standardized induction decks and Day-1 IT/admin coordination across hiring departments."
            ],
        },
        "certification_examples": [
            "HR Analytics & People Operations Certification",
            "LinkedIn Talent Sourcing / Recruitment Essentials"
        ],
        "headline_template": "{role} | {exp} | {skills} | {degree} | Notice: {notice}",
    },
    {
        "key": "software_engineering",
        "label": "Software / Full Stack / Cloud Engineering (B.Tech / B.E. / MCA / CS)",
        "industry": "Software Engineering",
        "default_degree": "B.Tech / B.E. in Computer Science",
        "default_role": "Full Stack Developer",
        "core_skills": [
            "Java", "Python", "TypeScript", "React", "Spring Boot",
            "PostgreSQL", "REST APIs", "AWS"
        ],
        "target_roles": [
            "Full Stack Developer", "Backend Engineer", "Software Engineer"
        ],
        "excluded_titles": [
            ".net", "c#", "php", "wordpress", "manual testing", "qa automation", "director", "vp "
        ],
        "skill_categories": {
            "Backend & Frameworks": [
                "Java / Spring Boot", "Python (FastAPI / Django)", "Node.js / Express",
                "RESTful API Design", "Microservices Architecture"
            ],
            "Frontend & Databases": [
                "React", "TypeScript", "JavaScript (ES6+)", "PostgreSQL", "Redis"
            ],
            "Cloud & DevOps": [
                "AWS (EC2, S3, RDS)", "Docker", "GitHub Actions CI/CD", "Linux"
            ],
        },
        "sample_bullets": [
            "Architected and shipped scalable backend APIs and responsive web applications in production environments.",
            "Optimized database indexing and caching layers, reducing API latency by 35%+ under peak traffic.",
            "Automated CI/CD pipelines and containerized cloud deployments for reliable zero-downtime releases."
        ],
        "project_sample": {
            "id": "cloud_service_platform",
            "name": "Scalable Cloud Web Platform",
            "subtitle": "Full Stack Microservices Application",
            "role": "Software Engineer",
            "tags": ["backend", "frontend", "api", "sql", "cloud", "docker"],
            "bullets": [
                "Built an end-to-end web platform with role-based access control, automated testing, and cloud deployment.",
                "Reduced page and API response latency through query optimization and asynchronous background workers."
            ],
        },
        "certification_examples": [
            "AWS Certified Solutions Architect / Developer",
            "Docker & Cloud Fundamentals"
        ],
        "headline_template": "{role} | {exp} | {skills} | Notice: {notice}",
    },
    {
        "key": "custom",
        "label": "Custom Role, Degree & Industry (Define your own title, skills & targets)",
        "industry": "General / Corporate",
        "default_degree": "Bachelor's Degree",
        "default_role": "Working Professional",
        "core_skills": [
            "Communication", "Stakeholder Coordination", "Reporting & Documentation",
            "Process Execution", "Problem Solving", "Microsoft Office / Excel"
        ],
        "target_roles": [
            "Associate", "Executive", "Analyst"
        ],
        "excluded_titles": [
            "director", "vp ", "chief ", "intern"
        ],
        "skill_categories": {
            "Core Competencies": [
                "Communication & Presentation", "Process Execution",
                "Stakeholder Coordination", "Reporting & Documentation"
            ],
            "Tools & Productivity": [
                "Microsoft Excel & Office Suite", "Google Workspace", "CRM / ERP Tools"
            ],
        },
        "sample_bullets": [
            "Executed daily departmental workflows with consistent quality standards, SLA adherence, and cross-team coordination.",
            "Prepared regular status reports, client updates, and process documentation improving team efficiency."
        ],
        "project_sample": {
            "id": "key_initiative",
            "name": "Process & Service Improvement Initiative",
            "subtitle": "Operational Excellence Project",
            "role": "Lead Contributor",
            "tags": ["operations", "reporting", "communication", "improvement"],
            "bullets": [
                "Identified recurring workflow bottlenecks and introduced structured tracking templates for faster turnaround."
            ],
        },
        "certification_examples": [
            "Relevant Industry / Professional Certification"
        ],
        "headline_template": "{role} | {exp} | {skills} | {degree} | Notice: {notice}",
    },
]


def get_preset_by_key(key: str) -> Dict[str, Any]:
    """Return a copy of the preset matching key, defaulting to 'custom'."""
    low = (key or "").strip().lower()
    for p in DOMAIN_PRESETS:
        if p["key"] == low:
            return dict(p)
    return dict(DOMAIN_PRESETS[-1])
