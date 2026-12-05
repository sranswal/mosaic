"""Fabricated platform-native history (applications, feedback, projects, notes) for the demo candidates.

Real resumes, fictional ATS data. Re-runnable: `python platform_overlay.py` patches data/candidates/*.json in place
and normalises a few extraction slips (name casing, dates, missing title).
"""

import json
import re
from datetime import datetime

from config import CANDIDATES_DIR

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def norm_date(d):
    if not d:
        return None
    d = str(d).strip()
    if re.fullmatch(r"\d{4}-\d{2}", d):
        return d
    if m := re.fullmatch(r"(\d{2})/(\d{4})", d):
        return f"{m.group(2)}-{m.group(1)}"
    if m := re.fullmatch(r"([A-Za-z]{3})[a-z]* (\d{4})", d):
        return f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}"
    if re.fullmatch(r"\d{4}", d):
        return f"{d}-01"
    return None


OVERLAY = {
    "cand_001_damia_kalra": {  # THIN EVIDENCE: good resume, no GitHub, no prior applications
        "name": "Damia Kalra", "aliases": ["Damia K.", "D. Kalra"], "location": "Sangrur, Punjab", "current_title": "Software Engineer (AI / GenAI)",
        "years_experience": 1.5,
        "platform": {
            "applications": [
                {"year": 2026, "role": "AI Engineer", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None},
            ],
            "projects": [],
            "recruiter_notes": ["Sourced via 2026 campus outreach; first contact with the platform"],
        },
    },
    "cand_002_prashant_devshali": {  # HERO: rich everything, 3 applications, real GitHub
        "current_title": "Software Developer Intern · M.Tech AI (NSUT)", "location": "Delhi", "years_experience": 1,
        "platform": {
            "applications": [
                {"year": 2024, "role": "SDE Intern", "stage_reached": "Interview", "outcome": "Rejected",
                 "feedback": "Strong Java fundamentals and Spring Boot. Docker knowledge surface-level. System design shallow."},
                {"year": 2025, "role": "Backend Engineer I", "stage_reached": "Technical Round 2", "outcome": "Rejected",
                 "feedback": "Good Java and Spring Boot depth; Kotlin/Android solid. Struggled with Kubernetes questions; system design still shallow."},
                {"year": 2026, "role": "Backend Engineer II", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None},
            ],
            "projects": [
                {"title": "Citizen Service Portal", "stack": ["Java", "Spring Boot", "Spring Security", "PostgreSQL"],
                 "description": "Role-based portal for municipal service requests with JWT auth and audit trail"},
                {"title": "Duplicate Question Pair Detector", "stack": ["Python", "scikit-learn"],
                 "description": "Quora duplicate-question classifier with TF-IDF and engineered similarity features"},
            ],
            "recruiter_notes": ["Responsive, flexible on start date after M.Tech completes", "Re-applied each year; clearly motivated"],
        },
    },
    "cand_003_sangeeta_pandey": {  # MISMATCH: BA / enterprise-architecture consultant applying to a backend JD
        "location": "India",
        "platform": {
            "applications": [
                {"year": 2025, "role": "Business Analyst", "stage_reached": "Final Round", "outcome": "Offer Declined",
                 "feedback": "Excellent stakeholder communication and requirement gathering. Strong enterprise architecture tooling knowledge. Declined for a consulting role."},
                {"year": 2026, "role": "Backend Engineer II", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None},
            ],
            "projects": [],
            "recruiter_notes": ["Applied to an engineering role; background is business analysis / EA — confirm intent"],
        },
    },
    "cand_004_uma_kanaujia": {  # PM track, one prior application
        "platform": {
            "applications": [
                {"year": 2025, "role": "Product Owner", "stage_reached": "Interview", "outcome": "Rejected",
                 "feedback": "Strong stakeholder communication and JIRA/Agile depth. SQL solid. Limited hands-on product roadmap ownership."},
                {"year": 2026, "role": "Associate Product Manager", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None},
            ],
            "projects": [],
            "recruiter_notes": ["Moved from engineering to delivery lead in 2025; open to APM band"],
        },
    },
    "cand_005_vaishali_verma": {  # NAME COLLISION (with cand_006)
        "location": "Kanpur", "aliases": ["Vaishali V.", "V. Verma"],
        "platform": {
            "applications": [
                {"year": 2025, "role": "Java Developer", "stage_reached": "Screening", "outcome": "Withdrawn", "feedback": None},
                {"year": 2026, "role": "Backend Engineer I", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None},
            ],
            "projects": [
                {"title": "Fraud Detection Microservice", "stack": ["Java", "Spring Boot", "Kafka"],
                 "description": "Real-time transaction scoring service consuming Kafka streams"},
            ],
            "recruiter_notes": ["Withdrew in 2025 citing counter-offer"],
        },
    },
    "cand_006_vaishali": {  # REPEAT APPLICANT: 2 prior rejections, same role family, recurring system-design theme
        "email": "mehtavaishaali@gmail.com", "aliases": [],
        "platform": {
            "applications": [
                {"year": 2023, "role": "Senior Backend Engineer", "stage_reached": "Interview", "outcome": "Rejected",
                 "feedback": "Strong Java and Spring Boot. System design round weak — struggled with scaling trade-offs."},
                {"year": 2025, "role": "Backend Engineer II", "stage_reached": "Technical Round 2", "outcome": "Rejected",
                 "feedback": "Good Kafka and RabbitMQ depth. AWS knowledge limited to S3/SQS basics; system design still weak."},
                {"year": 2026, "role": "Senior Backend Engineer", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None},
            ],
            "projects": [
                {"title": "Order Event Pipeline", "stack": ["Java", "Kafka", "Redis"],
                 "description": "Exactly-once order event processing with idempotency keys in Redis"},
            ],
            "recruiter_notes": ["Third application in four years; consistent interest in senior backend band"],
        },
    },
}


# not skills: editors, IDEs, ticketing tools, generic CS course names
SKILL_STOPLIST = {"vs code", "vscode", "intellij idea", "intellij", "android studio", "eclipse", "postman", "cursor",
                  "jira", "confluence", "git", "github", "operating system", "operating systems", "networking",
                  "object-oriented programming", "oop", "vs code / intellij"}
CANON = {"springboot": "Spring Boot", "spring boot": "Spring Boot", "javascript": "JavaScript", "html/css": "HTML/CSS",
         "postgres": "PostgreSQL", "k8s": "Kubernetes", "node": "Node.js", "nodejs": "Node.js", "reactjs": "React"}


def trim(text: str, limit: int = 240) -> str:
    """Cut at the last sentence boundary before `limit`."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    return cut[: cut.rfind(". ") + 1] if ". " in cut else cut.rstrip() + "…"


def clean_skills(c: dict) -> None:
    seen, skills = set(), []
    for s in c["resume"]["claimed_skills"]:
        key = s.strip().lower()
        if key in SKILL_STOPLIST:
            continue
        canon = CANON.get(key, s.strip())
        if canon.lower() in seen:
            continue
        seen.add(canon.lower())
        skills.append(canon)
    c["resume"]["claimed_skills"] = skills[:12]
    keep = {s.lower() for s in c["resume"]["claimed_skills"]}
    claims, seen = [], set()
    for cl in c["claims"]:
        canon = CANON.get(cl["skill"].strip().lower(), cl["skill"].strip())
        if canon.lower() in keep and canon.lower() not in seen:
            seen.add(canon.lower())
            cl["skill"] = canon
            cl["id"] = f"c{len(claims)+1}"
            claims.append(cl)
    c["claims"] = claims


# Campus cohort (BML Munjal University, class of 2027). Everyone applied to the 2026 intern drive; a few have prior history.
CAMPUS_DEFAULT = {
    "applications": [{"year": 2026, "role": "SDE Intern", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None}],
    "projects": [],
    "recruiter_notes": ["BML Munjal University campus drive 2026 (batch of 2027)"],
}
CAMPUS = {
    "cand_008_abhinav_singh": {"applications": [
        {"year": 2025, "role": "Full-Stack Intern", "stage_reached": "Technical Round 1", "outcome": "Rejected",
         "feedback": "Strong React and TypeScript. FastAPI depth good. Struggled with database indexing questions."},
        {"year": 2026, "role": "SDE Intern", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None}],
        "projects": [{"title": "Network Monitoring Dashboard", "stack": ["React", "TypeScript", "FastAPI", "WebSockets"], "description": "Real-time network health dashboard with alerting"}],
        "recruiter_notes": ["Re-applied after 2025 rejection; portfolio noticeably stronger"]},
    "cand_012_aaradhya_gupta": {"applications": [
        {"year": 2026, "role": "SDE Intern", "stage_reached": "Interview", "outcome": "In Progress",
         "feedback": "Co-founder experience shows. Good product sense and FastAPI/PostgreSQL basics. Flutter strong."}],
        "projects": [{"title": "VidyaMaitri Assessment Engine", "stack": ["Python", "FastAPI", "PostgreSQL"], "description": "Adaptive skill-assessment backend for an ed-tech platform"}],
        "recruiter_notes": ["Running a startup alongside studies; check availability"]},
    "cand_014_aadit_bassi": {"applications": [
        {"year": 2025, "role": "ML Intern", "stage_reached": "Interview", "outcome": "Rejected",
         "feedback": "Solid CNN and transfer-learning understanding. Weak on deployment; no experience serving models."},
        {"year": 2026, "role": "AI/ML Intern", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None}],
        "projects": [{"title": "Plant Disease Classifier", "stack": ["Python", "PyTorch", "OpenCV"], "description": "Transfer-learning CNN with a small Flask demo"}],
        "recruiter_notes": []},
    "cand_019_adamya_agarwal": {"applications": [
        {"year": 2026, "role": "AI/ML Intern", "stage_reached": "Technical Round 1", "outcome": "In Progress",
         "feedback": "Good end-to-end ML pipeline thinking. Generative AI and agent tooling hands-on. Cloud knowledge surface-level."}],
        "projects": [{"title": "Agentic Data Pipeline", "stack": ["Python", "LangChain", "AWS"], "description": "LLM agents that clean, label and summarise incoming datasets"}],
        "recruiter_notes": []},
    "cand_020_abhinav_tripathi": {"applications": [
        {"year": 2026, "role": "AI Engineer Intern", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None}],
        "projects": [{"title": "RAG Support Assistant", "stack": ["Python", "LangChain", "FastAPI", "OpenAI API"], "description": "Retrieval-augmented helpdesk bot with Pydantic-validated tool calls"}],
        "recruiter_notes": []},
    "cand_016_aaryan_masson": {"applications": [
        {"year": 2026, "role": "IT Support Intern", "stage_reached": "Interview", "outcome": "In Progress",
         "feedback": "Clear on Linux administration and access-control fundamentals. Scripting practical. Limited networking depth."}],
        "projects": [], "recruiter_notes": ["Applied to IT operations track, not SDE"]},
    "cand_009_aditya_yadav": {"applications": [
        {"year": 2026, "role": "Security Intern", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None}],
        "projects": [{"title": "Port Scanner & Recon Toolkit", "stack": ["Python", "Nmap", "Bash"], "description": "Automated recon scripts wrapping Nmap with report generation"}],
        "recruiter_notes": ["Cyber-security specialisation; NAME COLLISION with cand_010 — verify by email"]},
    "cand_010_aditya_yadav": {"applications": [
        {"year": 2026, "role": "AI/ML Intern", "stage_reached": "Screening", "outcome": "In Progress", "feedback": None}],
        "projects": [], "recruiter_notes": ["AI/ML specialisation; NAME COLLISION with cand_009 — verify by email"]},
}


def main():
    for p in sorted(CANDIDATES_DIR.glob("cand_0*.json")):
        c = json.loads(p.read_text())
        o = OVERLAY.get(c["id"], {})
        if c["id"] not in OVERLAY and int(c["id"].split("_")[1]) >= 7:  # campus cohort
            o = {"platform": CAMPUS.get(c["id"], CAMPUS_DEFAULT)}
        for k in ("name", "aliases", "email", "current_title", "location", "platform"):
            if k in o:
                c[k] = o[k]
        if "years_experience" in o:
            c["resume"]["years_experience"] = o["years_experience"]
        c["location"] = re.sub(r"\s*\(\+?\d[\d ]+\)", "", c["location"]).strip()
        clean_skills(c)
        for w in c["resume"]["work_history"]:
            w["start"], w["end"] = norm_date(w.get("start")), norm_date(w.get("end"))
            w["summary"] = trim(w.get("summary") or "")
        p.write_text(json.dumps(c, indent=2, ensure_ascii=False))
        print(f"{c['id']}: {c['name']} — {len(c['platform']['applications'])} apps, {len(c['platform']['projects'])} projects")


if __name__ == "__main__":
    main()
