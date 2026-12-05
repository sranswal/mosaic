# Mosaic frontend — how it works

React 19 + TypeScript + Vite. Two screens, one floating chat, no global state library — the only shared
state is the recruiter's current JD/job, kept in `localStorage` behind a tiny hook.

```
frontend/src/
├── main.tsx                 Router: "/" → Recruiter, "/c/:id" → Profile, inside Layout + ErrorBoundary
├── Layout.tsx               Header (logo, nav, theme toggle), animated Backdrop, ChatDock, <Outlet/>
├── api.ts                   Typed API client; API_BASE = VITE_API_BASE || "/api"
├── jd.ts                    useJD() shared JD text + remembered job; resetSession()
├── theme.ts                 useTheme(): light/dark, persisted, ?theme= override
├── index.css                Design tokens (light + dark) and every component style
├── screens/
│   ├── Recruiter.tsx        Dashboard: hero → pick job / paste JD → match animation → ranked cards
│   └── Profile.tsx          Resume PDF left · tabbed summary right
└── components/
    ├── Backdrop.tsx         Canvas: grid + drifting mosaic tiles (theme-aware, reduced-motion aware)
    ├── Logo.tsx             Real mark from /public (logo-mark.png → logo.png) with SVG fallback
    ├── ChatDock.tsx         Floating launcher + window; knows the candidate from the route
    ├── ChatPanel.tsx        Message list, chips, input; talks to /agent/chat
    ├── EvidenceBar.tsx      █████░░░░░ coloured by label
    ├── EvidenceCard.tsx     Claim → label → expandable source trail
    ├── GraphView.tsx        Per-candidate Neo4j subgraph (d3-force, synchronous layout)
    └── LiveMatchGraph.tsx   Animated JD ↔ entity ↔ candidate matching
public/  logo.png (poster), logo-mark.png (transparent mark), favicon.png
```

---

## 1. Data flow at a glance

```
Recruiter                                        Profile
  pick job ──► GET /jobs/{id} ─┐                   GET /candidates/{id}/context ──► Overview / Evidence tabs
  paste JD  ──► (POST /jd/extract for files)       POST …/jd-match          ──► JD match tab
                               ▼                   GET  …/graph + POST …/graph-evidence ──► Knowledge graph tab
     POST /jd/rank  +  POST /jd/graph  (parallel)  POST …/brief, …/interview-questions ──► Brief & questions tab
                               ▼                   iframe GET …/resume        ──► left pane
     LiveMatchGraph plays ──► cards slide in
     (POST /jd/similar when the JD was pasted)     ChatDock (any page) ──► POST /agent/chat {candidate_id?, jd_text?}
```

The **JD** is the one piece of state that crosses screens: `useJD()` in `jd.ts` stores the text under
`ccl.jd` and the selected job `{job_id, title}` under `ccl.job`, and notifies every subscribed component.
Profile tabs and the chat read it, so "JD match" and "How does this candidate align with the JD?" always
refer to what the recruiter picked.

## 2. Recruiter screen (`screens/Recruiter.tsx`)

State machine: `phase ∈ idle | matching | cards`.

1. **Idle** — hero (logo, "Beyond the Resume.", tagline, stats) + the JD panel with two tabs:
   - *Select a Job ID / role*: debounced `GET /jobs?q=` (id, title, department, location); click a row →
     `pickJob(id)` → `GET /jobs/{id}` → JD stored → `rankWith(jd)`.
   - *Upload or paste a JD*: textarea, file button, drop zone (`POST /jd/extract`) → **Find candidates** →
     `runPasted()` → also `POST /jd/similar` to show "similar openings already in the system" with a
     one-click switch.
2. **Matching** — `rankWith` fires `POST /jd/rank` and `POST /jd/graph` in parallel. The graph is trimmed
   client-side to the **top 6** ranked candidates (`topGraph`) and handed to `LiveMatchGraph` with an
   `onDone`. Controls: **■ Stop / ▶ Play** (freeze on the graph) and **Skip → candidates**. If the graph is
   unavailable (candidate not in Neo4j) it goes straight to cards.
3. **Cards** — header shows the selected job chip + **Change**, the extracted requirement chips,
   **▶ Replay matching**, a name/email filter, and **requirement chips that filter** the list (each shows how
   many candidates have it on their resume or in an external source; multiple selected = AND; ✕ clear). Each `CandidateCard` shows rank, title, email,
   *Applied <how long ago> · role · stage*, past-application count, verified sources, the match bar
   (`score = 0.5×resume fit + 0.5×evidence`) with "resume covers N/M · external evidence X%", and
   requirement chips (green = well evidenced, amber = some, grey = thin). Click → `/c/:id`.

Navigation niceties:
- Coming **back** from a profile restores the last results instantly: results are kept in
  `sessionStorage` (`mosaic.results`) and repainted before a background refresh.
- Opening the page fresh runs nothing until you pick a job or press Find.
- The **logo** calls `resetSession()` and navigates to `/?fresh=…`, which wipes state → clean dashboard.
- Deep links: `/?job=JOB-1041` · `/?job=JOB-1041&view=graph` · `?theme=light|dark`.

## 3. Profile screen (`screens/Profile.tsx`)

Two columns, full viewport height.

- **Left**: `<iframe src="/api/candidates/{id}/resume">` — the original PDF.
- **Right**: tabs (`?tab=` deep-linkable)
  - **Overview** — identity + "verified across N sources" chips, trajectory, primary stack, history with us
    (timeline with outcomes and feedback quotes, recurring themes), external signals, gaps.
  - **JD match** — coverage %, narrative, one row per requirement with an `EvidenceBar`; click a row to
    unfold the `EvidenceCard` (or the synthetic card for requirements not on the resume).
  - **Evidence** — every resume claim as an `EvidenceCard`: label, independent-source count, and on click
    the trail: `source · observation · weight×recency · date`, with links to GitHub etc.
  - **Knowledge graph** — `GraphView` of the Neo4j subgraph (document squares → entity circles coloured by
    type; JD-matching entities ringed in orange), then the "JD → graph match" table (entity + which source
    document) and Cognee's graph-completion narrative when available.
  - **Brief & questions** — buttons that call `/brief` (markdown with a source-trail footer) and
    `/interview-questions` (targets thin evidence and recurring negative themes).

## 4. Chat (`components/ChatDock.tsx`, `ChatPanel.tsx`)

A fixed bottom-right bubble on every page opens a 380×520 window (Esc closes). The dock derives
`candidateId` from the route (`/c/:id`), so on a profile the chips are candidate questions ("Where are the
gaps…?") and on the dashboard they're global ("Is Ananya Krishnan in our database?"). `ChatPanel` sends
`{candidate_id, jd_text, message, history}` to `/agent/chat`, renders assistant replies as Markdown
(tables wrap, no inner scroll), and lists the tools the agent used under each reply.

## 5. Graph components

- **`GraphView`** — `d3-force` simulation ticked **synchronously** (300 ticks in `useMemo`) so the layout
  is final on first paint with no animation-frame dependency; hover tooltips; theme-aware colours via CSS
  variables.
- **`LiveMatchGraph`** — JD requirement pills fixed on a vertical spine, candidates fixed on the sides,
  entities free-floating. Edges arrive pre-ordered from the backend; a timer reveals one every 110 ms
  (white flash → orange). Candidate badges count distinct requirements matched so far. After the last edge
  it holds ~0.9 s then calls `onDone`. The hand-off timer lives in its own effect (the step effect re-runs
  on `playing` changes and would cancel it otherwise).

## 6. Look & feel (`index.css`, `Backdrop.tsx`)

- **Tokens first**: every colour is a CSS variable on `:root`; dark is default (`data-theme="dark"` or no
  attribute), light under `:root[data-theme="light"]`. The theme toggle persists to `localStorage`
  (`mosaic.theme`); `?theme=` overrides for demos/screenshots.
- **Backdrop**: a fixed canvas behind the app draws a faint grid plus mosaic squares/triangles in orange,
  amber and cream that snap to the grid, drift down, fade in/out, and parallax slightly with the mouse.
  It respects `prefers-reduced-motion` and stays under all content (`z-index: 0`).
- **Cognee-style structure**: pill buttons with a slow sheen on primary, frosted-glass cards
  (`backdrop-filter`), 18 px radii, Inter display type, staggered `rise` animations on job rows, cards and
  chat bubbles, hover lifts with an orange edge.
- Evidence colours: strong/good = green, some = amber, limited = orange, none = red, each with a tinted
  background that works on both themes.

## 7. API client (`api.ts`)

All calls go through `api.*` with typed responses. `API_BASE` is `/api` in development (Vite proxies it to
the backend; target from `VITE_API_TARGET`, default `http://localhost:8000`) and `VITE_API_BASE` in the
production build (set by Render to the API service URL). `j()` throws on non-2xx so screens can show the
error inline.

## 8. Running & building

```bash
npm install
npm run dev            # http://localhost:5173, proxies /api → VITE_API_TARGET or localhost:8000
npm run build          # dist/ — set VITE_API_BASE=https://<api> for a deployed backend
npx tsc --noEmit -p tsconfig.app.json   # type-check
```

`.env` / `.env.local` (gitignored) may set `VITE_API_TARGET` (dev proxy) or `VITE_API_BASE` (build).
