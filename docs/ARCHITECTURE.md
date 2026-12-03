# MERTI — Codebase Architecture

MERTI is a Flask web app. The project is split into clearly separated layers, each in
its own folder. Every file below is labelled **FRONTEND**, **BACKEND**, **DATABASE**,
**AI**, **CONTENT** or **DEPLOY**.

```
merti/
│
├── app.py                         ENTRY POINT   builds the app (python app.py / gunicorn app:app)
│
├── backend/                       ── BACKEND ── server logic
│   ├── __init__.py                  app factory: wires config, DB, routes, frontend, security headers
│   ├── config.py                    configuration + database URL (Supabase / SQLite)
│   ├── security.py                  login state, roles (RBAC), CSRF, upload checks, rate limiting
│   ├── routes/                      HTTP endpoints (Flask Blueprints)
│   │   ├── auth.py                    landing, login, register, OTP password reset, logout
│   │   ├── main.py                    dashboard, profile, resume, admin (content/users/reporting/config)
│   │   ├── assessment.py              instructions → written → interview → report (+ PDF download)
│   │   ├── reviews.py                 assessor calibration, mentor learning tasks
│   │   ├── messaging.py               in-app messages, AI email draft/polish
│   │   └── files.py                   login-protected access to uploaded files (signed links)
│   └── services/                    business logic used by the routes
│       ├── engine.py                  adaptive engine: written phase, interview phase, final report
│       ├── resume.py                  resume upload parsing + skill extraction
│       ├── report_pdf.py              analysis report → PDF (ReportLab)
│       ├── storage.py                 file storage: Supabase Storage (private bucket) or local disk
│       └── settings.py                admin-editable runtime configuration
│
├── database/                      ── DATABASE ── data layer
│   ├── models.py                    SQLAlchemy tables: User, Otp, Question, AssessmentSession,
│   │                                SessionItem, Report, Review, LearningTask, Setting, Message
│   ├── seed.py                      creates demo users + the written-question bank on first run
│   ├── check_connection.py          `python -m database.check_connection` - tests the Supabase link
│   └── local/                       local SQLite file (development only; git-ignored)
│       Production database = Supabase PostgreSQL, selected by the DATABASE_URL env var.
│       Production files     = Supabase Storage, selected by SUPABASE_URL + SUPABASE_SERVICE_KEY.
│
├── ai/                            ── AI ── everything that scores answers or calls a model
│   ├── llm.py                       LLM client: Groq (free tier) or Anthropic, standard library only
│   ├── interviewer.py               AI interviewer: first question, follow-up built on the previous
│   │                                answer, answer scoring — uses the LLM, with a built-in fallback
│   ├── scoring.py                   fallback rule-based scoring for written + interview answers (used when no API key)
│   └── email_assist.py              template-based email drafting / polishing (no model)
│
├── content/                       ── CONTENT ── static data, no logic
│   └── bank.py                      competencies, assessment types, written + interview prompt
│                                    banks, development library, skill taxonomy
│
├── frontend/                      ── FRONTEND ── what the user sees
│   ├── templates/                   Jinja2 HTML pages, grouped by feature
│   │   ├── layout/                    base.html (shell, menu, assessment bar), error.html
│   │   ├── public/                    landing, login, register, forgot, verify_otp
│   │   ├── dashboard/                 dashboard_candidate (with left sidebar), dashboard_staff
│   │   ├── assessment/                instructions, runner (single fullscreen page: written + interview), report, analysis list
│   │   ├── profile/                   profile, edit_profile, resume_skills
│   │   ├── messaging/                 messages, message, compose, mail sidebar
│   │   └── admin/                     content CRUD, edit question, reporting, users, config
│   └── static/
│       ├── css/style.css              all styling (light/dark theme, responsive, assessment mode)
│       └── js/                        reserved for shared scripts (page scripts are inline)
│
├── storage/                       user files when Supabase Storage is NOT configured (git-ignored)
│
├── tests/
│   ├── smoke_test.py              TEST      full journey: python tests/smoke_test.py
│   └── storage_test.py            TEST      Supabase Storage + access rules (uses a fake Supabase server)
│
├── docs/ARCHITECTURE.md           DOCS      this file
├── README.md                      DOCS      features, run + deploy guide
├── requirements.txt               DEPLOY    Python dependencies
├── render.yaml                    DEPLOY    Render blueprint (env vars, start command)
├── Procfile                       DEPLOY    web: gunicorn app:app
└── .gitignore
```

## How a request flows

1. `app.py` calls `backend.create_app()`, which loads `backend/config.py`, connects the
   database, registers the route blueprints and points Flask at `frontend/templates`
   and `frontend/static`.
2. A request hits a handler in `backend/routes/`.
3. The handler calls `backend/services/` for logic, `database/models.py` for data and,
   where needed, `ai/` for scoring or the LLM.
4. The handler renders a page from `frontend/templates/`, styled by `frontend/static/css`.

## Which parts use AI

| Part | How it works | File |
|---|---|---|
| AI interview (questions, follow-ups, scoring, model answers, areas to improve) | live LLM (Groq, Llama 3.3 70B) | `ai/interviewer.py` via `ai/llm.py` |
| Written phase (follow-up questions, in-depth scoring, model answers, areas to improve) | live LLM (Groq, Llama 3.3 70B) | `ai/interviewer.py` via `ai/llm.py` |
| Difficulty spread (easy / medium / difficult) + adaptivity | Rasch-style ability estimate, planned difficulty ladder | `backend/services/engine.py` |
| Fallback when no API key / a call fails | templated follow-ups + transparent rule-based scoring, with content-grounded model answers | `ai/interviewer.py`, `ai/scoring.py` |
| Resume skill extraction | keyword matching (no model) | `backend/services/resume.py` |
| Email draft / polish | templates (no model) | `ai/email_assist.py` |

## Dependency direction (keeps layers clean)

`routes → services → (ai, database, content)`; `database` and `content` import
nothing from the other layers; `ai` imports only `content` (plus Flask's `current_app` to read the API key).
