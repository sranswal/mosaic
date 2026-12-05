<div align="center">

<img src="./frontend/public/logo.png" alt="Mosaic logo" width="120"/>

# Mosaic

#### **Beyond the Resume**

**Mosaic is a candidate context layer for hiring platforms that brings fragmented candidate signals together into one complete, evidence-backed picture.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-mosaic--ui--nmbq.onrender.com-F97316?style=for-the-badge)](https://mosaic-ui-nmbq.onrender.com/) [![GitHub](https://img.shields.io/badge/GitHub-agsyna%2Fmosaic-181717?style=for-the-badge&logo=github)](https://github.com/agsyna/mosaic) 
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/) [![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/) [![React](https://img.shields.io/badge/React-Frontend-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/) [![Neo4j](https://img.shields.io/badge/Neo4j-Knowledge%20Graph-4581C3?style=flat-square&logo=neo4j&logoColor=white)](https://neo4j.com/) [![Cognee](https://img.shields.io/badge/Cognee-Context%20Engine-111111?style=flat-square)](https://www.cognee.ai/)

</div>

---

## What is Mosaic?

Hiring teams rarely work with just a resume.

A candidate's context is scattered across:

- Resume and claimed experience
- Projects and technical work
- Previous applications to the same company
- Interview feedback and recruiter notes
- GitHub activity
- LinkedIn / professional signals
- Coding profiles such as LeetCode
- The requirements of the role currently being evaluated

**Mosaic brings these fragments together.**

It sits above the hiring platform's raw candidate data and builds a continuously useful context layer for each candidate. The result can be explored through a conversational agent, compared against a job description, and turned into an executive-ready hiring brief.

> **A resume is one piece of the puzzle. Mosaic helps reveal the complete picture.**

---

## Why Mosaic?

A typical candidate review can look like:

```text
Resume
  ↓
ATS profile
  ↓
Previous applications
  ↓
Interview feedback
  ↓
LinkedIn
  ↓
GitHub
  ↓
LeetCode
  ↓
Projects
  ↓
Back to the JD
  ↓
Write a summary
```

The information exists.

**The context is fragmented.**

Mosaic turns that workflow into:

```text
                    ┌─────────────────┐
                    │   Candidate     │
                    │     Context     │
                    └────────┬────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
     Platform             External              Role
      Signals              Signals             Context
        │                    │                    │
        └────────────────────┼────────────────────┘
                             │
                             ▼
                          MOSAIC
                             │
                 ┌───────────┼───────────┐
                 ▼           ▼           ▼
             Candidate    JD Match    Executive
              Context                  Brief
```

---

## Core principles

### Evidence over assumptions

Mosaic does **not** produce a generic "trust score" or attempt to classify people as good or bad candidates.

Instead, the evidence chain is explicit:

```text
Claim
  ↓
Source
  ↓
Observation
  ↓
Evidence label
```

The deterministic evidence model calculates source-backed evidence strength. The LLM is responsible for explaining the evidence, **not assigning the underlying evidence numbers**.

### Context over raw fields

Instead of returning:

```text
Python: true
Go: true
AWS: true
GitHub: 42 repositories
```

Mosaic synthesizes the available signals into useful candidate context.

### History matters

A candidate's relationship with the company is part of their context.

Mosaic can surface:

- Previous applications
- Previous roles
- Application stage
- Interview history
- Existing feedback
- Time since the last application

### External signals complement the resume

Public professional signals can help corroborate claims made in a resume.

Mosaic can work with signals from:

- GitHub
- LinkedIn / professional sources
- LeetCode
- Other extensible external providers

Absence of public evidence is treated as **absence of evidence**, not proof that a claim is false.

---

# Features

## 1. Recruiter workspace

The recruiter starts with a job rather than manually opening candidates one by one.

Two entry points are supported:

### Select an existing role

Jobs are stored under:

```text
data/jobs/*.json
```

They can be searched by:

- Job ID
- Title
- Department
- Location

### Upload or paste a JD

Mosaic extracts the job description and suggests similar stored openings using requirement overlap.

Once a JD is selected, **every candidate is ranked against it**.

Candidate cards surface:

- Name
- Email
- Current / most recent title
- Last application
- Time since last application
- Previous application count
- Verified external sources
- Per-requirement evidence chips

---

## 2. Candidate context

Open a candidate at:

```text
/c/{id}
```

The profile is split into two working areas.

### Candidate context

- Original resume
- Overview
- JD match
- Evidence
- Knowledge graph
- Executive brief
- Interview questions

### Conversational agent

The agent stays aware of the current candidate and current JD.

Example questions:

```text
Has this candidate applied here before?

What has this candidate actually demonstrated?

Which resume claims have supporting evidence?

How does this candidate align with the current role?

What should we validate during the interview?
```

---

## 3. Deterministic evidence model

Evidence scoring lives in:

```text
backend/context/evidence.py
```

The raw evidence score is calculated as:

```text
raw = Σ(source_weight × recency_multiplier)
```

Matched signals are bucketed into:

| Raw score | Evidence label |
|---:|---|
| 0 | No public evidence |
| 1–2 | Limited |
| 3–5 | Some |
| 6–9 | Good |
| 10+ | Strong |

Mosaic also tracks:

```text
independent_source_count
```

The important design decision:

> **The LLM writes the explanation. It does not decide the evidence score.**

---

## 4. Job description matching

Mosaic extracts requirements from a JD and evaluates candidates requirement-by-requirement.

Instead of a single opaque score, the system can surface evidence such as:

```text
Python              Strong
Go                  Good
AWS                 Some
Distributed Systems Limited
System Design       No public evidence
```

This keeps the hiring team focused on:

**What is supported? What is missing? What should we validate?**

---

## 5. Previous application intelligence

Mosaic preserves company-specific candidate history.

Example:

```text
Candidate: Rahul Sharma

2025
Backend Engineer
Technical interview
Not selected

2026
Backend Engineer II
Current application
```

This makes the candidate's relationship with the organization part of their context instead of forcing recruiters to manually search the ATS.

---

## 6. External signal aggregation

Mosaic can ingest external professional signals and cache them locally for repeatable demos.

Supported / planned source categories include:

- GitHub
- LinkedIn / professional sources through Tavily
- LeetCode
- Extensible future providers

Seed handles can be configured in:

```text
data/resumes/handles.txt
```

Format:

```text
<filename> | <github> | <leetcode> | <linkedin_url>
```

---

## 7. Knowledge graph

Candidate information can be represented as a Neo4j graph.

The graph connects documents and extracted entities, allowing the UI to visualize relationships such as:

```text
Candidate
   │
   ├── Resume
   │     ├── Skill
   │     └── Experience
   │
   ├── Project
   │     └── Technology
   │
   ├── Application
   │     └── Role
   │
   └── External Signal
         ├── GitHub
         └── Coding Profile
```

The recruiter can toggle **Live match graph** to watch JD requirements connect to matching entities in candidate subgraphs.

---

## 8. Conversational agent

The agent can answer candidate-specific and JD-specific questions.

Example:

> **"What should I ask this candidate about?"**

Mosaic uses the current candidate context and JD to generate gap-driven interview questions.

The LLM provider chain is:

```text
Gemini
  ↓
Groq
  ↓
Ollama
```

A failed provider enters a 60-second cooldown before it is retried.

---

# Architecture

```text
                           ┌───────────────────┐
                           │   React + Vite    │
                           │    Web Client     │
                           └─────────┬─────────┘
                                     │
                                     │ REST / JSON
                                     ▼
                           ┌───────────────────┐
                           │      FastAPI      │
                           │    API Layer      │
                           └─────────┬─────────┘
                                     │
              ┌──────────────────────┼──────────────────────┐
              │                      │                      │
              ▼                      ▼                      ▼
       Candidate Data          External Signals          Job / JD
              │                      │                      │
              │              ┌───────┼────────┐             │
              │              ▼       ▼        ▼             │
              │           GitHub  LinkedIn  LeetCode        │
              │                      │                      │
              └──────────────────────┼──────────────────────┘
                                     ▼
                           ┌───────────────────┐
                           │   Context Layer   │
                           │                   │
                           │ Direct / Cognee   │
                           └─────────┬─────────┘
                                     │
                     ┌───────────────┴───────────────┐
                     ▼                               ▼
              Neo4j Knowledge Graph              LLM Agent
                     │                               │
                     └───────────────┬───────────────┘
                                     ▼
                         Candidate Context + Brief
```

---

# Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React + Vite |
| Backend | Python + FastAPI |
| Context engine | Direct context engine / Cognee |
| Knowledge graph | Neo4j Aura |
| LLM | Gemini → Groq → Ollama |
| Embeddings | `nomic-embed-text` via Ollama |
| Candidate data | JSON seed data |
| Local fallback | Ollama |
| External signals | GitHub / Tavily / LeetCode |
| Deployment | Render |

---

# Project Structure

```text
mosaic/
├── backend/
│   ├── agent/
│   │   └── llm.py
│   ├── context/
│   │   └── evidence.py
│   ├── ...
│   ├── main.py
│   ├── seed.py
│   └── requirements.txt
│
├── frontend/
│   ├── public/
│   │   └── logo.png
│   ├── src/
│   ├── .env.local
│   └── ...
│
├── data/
│   ├── resumes/
│   │   ├── *.pdf
│   │   ├── *.docx
│   │   ├── *.txt
│   │   └── handles.txt
│   ├── candidates/
│   │   └── *.json
│   ├── jobs/
│   │   └── JOB-*.json
│   └── graph_datasets.json
│
├── cache/
│   └── {source}/{handle}.json
│
├── render.yaml
├── README.md
└── ...
```

---

# Getting Started

## Prerequisites

For the full local setup, have:

- Python 3.13+
- Node.js + npm
- Ollama
- `llama3.1:8b`
- `nomic-embed-text`
- Neo4j Aura credentials if using Cognee
- API keys for the external/LLM providers you want enabled

---

## 1. Clone

```bash
git clone https://github.com/agsyna/mosaic.git
cd mosaic
```

---

## 2. Backend

Create / activate the virtual environment and install dependencies:

```bash
cd backend
source ../venv/bin/activate
pip install -r requirements.txt
```

Start Ollama:

```bash
ollama serve
```

Make sure the required local models are available:

```bash
ollama pull llama3.1:8b
ollama pull nomic-embed-text
```

Start FastAPI:

```bash
uvicorn main:app --port 8000 --reload
```

The API will be available at:

```text
http://localhost:8000
```

Health check:

```text
http://localhost:8000/health
```

---

## 3. Frontend

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

The Vite development server runs on:

```text
http://localhost:5173
```

The frontend proxies `/api` requests to the backend.

Configure the target in:

```text
frontend/.env.local
```

Example:

```env
VITE_API_TARGET=http://localhost:8000
```

---

# Environment Variables

Create the required environment configuration in the backend according to your enabled services.

Typical production / external integrations include:

```env
GEMINI_API_KEY=
GROQ_API_KEY=
GITHUB_TOKEN=
TAVILY_API_KEY=

GRAPH_DATABASE_URL=
GRAPH_DATABASE_PASSWORD=
```

For Neo4j Aura, use the connection URL provided by your Neo4j deployment.

Do **not** commit secrets.

---

# Seed Data

Mosaic separates source data from generated / cached context.

## Add resumes

Place candidate resumes in:

```text
data/resumes/
```

Supported inputs:

```text
PDF
DOCX
TXT
```

Optional external handles can be provided in:

```text
data/resumes/handles.txt
```

Format:

```text
<filename> | <github> | <leetcode> | <linkedin_url>
```

---

## Generate candidate records

```bash
cd backend
python seed.py parse
```

This parses resumes and generates candidate JSON records, including extracted claims.

Generated records live under:

```text
data/candidates/
```

The `platform` block is hand-edited and preserved.

---

## Warm external signal cache

```bash
python seed.py fetch
```

Fetched signals are stored under:

```text
cache/{source}/{handle}.json
```

This allows the demo to run repeatedly without requiring every external request again.

---

## Build Cognee / graph context

Only required when:

```env
CONTEXT_ENGINE=cognee
```

Run:

```bash
python seed.py cognify
```

This ingests the candidate documents into per-candidate datasets.

`cognify()` runs only from `seed.py`.

The API only performs context search.

---

# Context Engine Modes

Mosaic supports two context modes.

## Direct

```env
CONTEXT_ENGINE=direct
```

This is the default.

It requires the local / configured LLM stack but does not require Cognee.

## Cognee

```env
CONTEXT_ENGINE=cognee
```

Cognee uses:

- Gemini for extraction
- `nomic-embed-text` for embeddings
- Neo4j Aura for the graph-backed context

The context pipeline is:

```text
Candidate documents
       ↓
Cognee ingestion
       ↓
Entity / relationship extraction
       ↓
Neo4j graph
       ↓
Context retrieval
       ↓
Agent
```

---

# API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/candidates` | List candidates |
| `GET` | `/candidates/resolve?name=` | Candidate existence check |
| `GET` | `/candidates/{id}/context` | Full candidate context |
| `POST` | `/candidates/{id}/jd-match` | Requirement-level JD evidence |
| `POST` | `/candidates/{id}/brief` | Executive candidate brief |
| `POST` | `/candidates/{id}/interview-questions` | Gap-driven interview questions |
| `POST` | `/agent/chat` | Candidate-aware conversational agent |
| `POST` | `/jd/rank` | Rank candidates against a JD |
| `GET` | `/jobs?q=` | Search stored jobs |
| `GET` | `/jobs/{job_id}` | Get a stored job and JD |
| `POST` | `/jd/similar` | Find similar stored openings |
| `POST` | `/jd/graph` | Build JD → entity → candidate graph data |
| `POST` | `/jd/extract` | Extract JD text from PDF/DOCX/TXT |
| `GET` | `/candidates/{id}/resume` | Retrieve original resume |
| `GET` | `/candidates/{id}/graph` | Retrieve candidate Neo4j graph |
| `POST` | `/candidates/{id}/graph-evidence` | Requirement-level graph evidence |
| `GET` | `/jds` | List sample JDs |
| `POST` | `/seed/rebuild` | Reload seed data and clear caches |

---

# Demo Flow

Mosaic is designed around a recruiter-first workflow.

### 1. Select a role

Choose an existing Job ID or paste/upload a JD.

### 2. Rank candidates

Mosaic evaluates every candidate against the role requirements.

### 3. Investigate a candidate

Open:

```text
/c/{candidate_id}
```

Explore:

- Overview
- JD match
- Evidence
- Knowledge graph
- Brief & questions
- Conversational agent

### 4. Inspect evidence

Move from:

```text
Claim
  ↓
Source
  ↓
Observation
  ↓
Evidence
```

### 5. Generate the executive brief

Mosaic summarizes the candidate against the current role.

### 6. Prepare the interview

Generate questions specifically around evidence gaps and role requirements.

---

# Deep Links

A sample role can be opened directly with:

```text
/?sample=Backend%20Engineer%20II%20Java
```

Candidate profiles use:

```text
/c/{candidate_id}
```

---

# UI

Mosaic supports both light and dark themes.

Default behavior:

```text
OS preference
      ↓
User-selected theme
```

Force a theme with:

```text
?theme=light
```

or:

```text
?theme=dark
```

The interface is intentionally designed around the Mosaic metaphor:

```text
Fragmented signals
       ↓
Evidence
       ↓
Context
       ↓
Complete picture
```

---

# Production Deployment

Mosaic includes:

```text
render.yaml
```

which defines two Render services:

```text
mosaic-api
    Python web service

mosaic
    Static frontend
```

## Deploy with Render Blueprint

1. Push the repository to GitHub.
2. Open Render.
3. Select **New → Blueprint**.
4. Select the Mosaic repository.
5. Render reads `render.yaml`.
6. Provide the required secrets.
7. Deploy.

Required secrets include:

```text
GEMINI_API_KEY
GROQ_API_KEY
GITHUB_TOKEN
TAVILY_API_KEY
GRAPH_DATABASE_URL
GRAPH_DATABASE_PASSWORD
```

The static frontend receives the backend URL through:

```text
VITE_API_BASE
```

---

## Production differences

Render does not run the local Ollama stack.

Therefore:

```env
OLLAMA_ENABLED=false
```

The production LLM chain becomes:

```text
Gemini
  ↓
Groq
```

The production runtime also uses:

```env
CONTEXT_ENGINE=direct
```

Cognee is not installed in the runtime `requirements.txt`.

The Neo4j knowledge graph is still available directly through Neo4j Aura using:

```text
data/graph_datasets.json
```

That file is generated locally by:

```bash
python seed.py cognify
```

If candidates change:

```text
Update candidates
      ↓
Run cognify locally
      ↓
Commit graph_datasets.json
      ↓
Deploy
```

Cognee's graph-completion narrative remains a local-only feature in this deployment model.

---

# Render Free Tier Note

The Render free tier can sleep after inactivity.

For a live demo, wake the API before opening the UI:

```text
GET /health
```

The first request after inactivity may take approximately **30–60 seconds** while the service wakes.

---

# Repository Data Policy

The repository intentionally contains:

```text
data/
cache/
frontend/public/
```

The demo dataset and warmed signal cache are committed so the project can be reproduced without requiring every external source to be fetched again.

**Never commit:**

```text
.env
API keys
private credentials
personal candidate information
private resumes
production secrets
```

Use synthetic/demo candidates when sharing the repository publicly.

---

# Design Philosophy

Mosaic deliberately avoids reducing people to a single opaque score.

### We do not build:

- ❌ Trust scores
- ❌ "Good candidate / bad candidate" labels
- ❌ Red-flag detectors
- ❌ Personality judgments from public profiles
- ❌ LLM-generated evidence scores
- ❌ A replacement for human hiring judgment

### We do build:

- ✅ Candidate context
- ✅ Evidence trails
- ✅ Historical application context
- ✅ External professional signals
- ✅ Requirement-level JD matching
- ✅ Source-aware summaries
- ✅ Knowledge graphs
- ✅ Conversational exploration
- ✅ Evidence-driven interview questions

> **Mosaic is designed to inform hiring decisions, not make them.**

---

# Roadmap

### Current

- [x] Candidate context layer
- [x] Resume ingestion
- [x] Platform-native application history
- [x] Previous application context
- [x] External signal ingestion
- [x] Deterministic evidence model
- [x] JD requirement matching
- [x] Candidate ranking
- [x] Conversational agent
- [x] Executive briefs
- [x] Interview question generation
- [x] Neo4j knowledge graph
- [x] Cognee context pipeline
- [x] Light / dark theme
- [x] Render deployment

### Next

- [ ] More external profile providers
- [ ] Better source freshness tracking
- [ ] Recruiter collaboration
- [ ] Candidate-to-role comparison history
- [ ] Audit trail for generated summaries
- [ ] Fine-grained access controls
- [ ] Production-grade persistent storage
- [ ] Evaluation suite for context and evidence quality

---

# Contributing

Contributions are welcome.

```bash
git clone https://github.com/agsyna/mosaic.git
cd mosaic
```

Create a branch:

```bash
git checkout -b feature/your-feature
```

Make your changes, test locally, and open a pull request.

When contributing, keep the core principle intact:

> **Fragments → Evidence → Context → Complete picture.**

---

# Security & Privacy

Mosaic can process sensitive candidate information.

When adapting the project for real hiring environments:

- Use synthetic data during development.
- Keep credentials outside the repository.
- Apply least-privilege access to external APIs.
- Encrypt sensitive data at rest and in transit.
- Add authentication and authorization before production use.
- Maintain audit logs for recruiter access and generated reports.
- Respect the terms and access policies of every external data provider.
- Do not treat public profile data as inherently complete or authoritative.
- Provide appropriate controls for candidate data retention and deletion.

The public demo is intended as a technical prototype and should not be treated as a production hiring system without additional security, privacy, compliance, and governance controls.

---

# Open Source

Mosaic is intended to be developed as an open-source project.
Repository: **https://github.com/agsyna/mosaic**
Live demo: **https://mosaic-ui-nmbq.onrender.com/**

If you build on Mosaic, extend a source adapter, improve the context engine, or find a better way to connect the pieces, contributions are welcome.

---
