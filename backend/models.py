"""Pydantic shapes for the seed record, the context object, and API bodies."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


# ---------- seed record (data/candidates/{id}.json) ----------

class Handles(BaseModel):
    github: Optional[str] = None
    leetcode: Optional[str] = None
    linkedin_url: Optional[str] = None


class WorkEntry(BaseModel):
    company: str
    title: str
    start: Optional[str] = None
    end: Optional[str] = None
    summary: str = ""


class Resume(BaseModel):
    raw_text: str
    years_experience: Optional[float] = None
    claimed_skills: list[str] = []
    work_history: list[WorkEntry] = []
    education: list[str] = []


class Application(BaseModel):
    year: int
    role: str
    stage_reached: str
    outcome: str
    feedback: Optional[str] = None


class Project(BaseModel):
    title: str
    stack: list[str] = []
    description: str = ""


class Platform(BaseModel):
    applications: list[Application] = []
    projects: list[Project] = []
    recruiter_notes: list[str] = []


class Claim(BaseModel):
    id: str
    skill: str
    assertion: str
    source: str = "resume"


class Candidate(BaseModel):
    id: str
    name: str
    resume_file: Optional[str] = None
    aliases: list[str] = []
    email: Optional[str] = None
    current_title: str = ""
    location: str = ""
    handles: Handles = Handles()
    resume: Resume
    platform: Platform = Platform()
    claims: list[Claim] = []


# ---------- context object ----------

class EvidenceSignal(BaseModel):
    source: str            # github, platform_project, interview_feedback, leetcode, linkedin
    kind: str              # e.g. github_repo_language
    observation: str
    weight: int
    recency: float
    dated: Optional[str] = None
    url: Optional[str] = None


class EvidenceCard(BaseModel):
    claim_id: str
    skill: str
    assertion: str
    raw_score: float
    label: str
    bar: str
    independent_source_count: int
    sources: list[str]
    signals: list[EvidenceSignal]


class ContextObject(BaseModel):
    candidate_id: str
    identity: dict
    professional_context: dict
    company_history: dict
    external_signals: dict
    claims: list[EvidenceCard]
    gaps: list[str]
    engine: str


# ---------- API bodies ----------

class JDMatchBody(BaseModel):
    jd_text: str


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatBody(BaseModel):
    candidate_id: Optional[str] = None
    jd_text: Optional[str] = None
    message: str
    history: list[ChatMessage] = Field(default_factory=list)
