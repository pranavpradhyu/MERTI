# MERTI — Management Consulting Assessment & Development Platform

**Live demo: https://merti.onrender.com**

MERTI is an AI-assisted platform for assessing and developing management-consulting
capability. A candidate uploads a resume, takes an **adaptive written assessment** — where
each question is generated from their previous answer — followed by a timed AI video
interview, and receives an evidence-based analysis report with strengths, gaps and
development advice. An **assessor** calibrates the result with professional judgement, a
**mentor** assigns and tracks development work, and an **administrator** manages content,
reporting, configuration and access. All four roles can message each other privately, and
the whole app works on mobile.

---

## Try it

Open **https://merti.onrender.com** and create a free **Candidate** account from the login
page to explore the platform. Accounts for the assessor, mentor and administrator roles are
available on request from the maintainer.

**For the AI interview, use Google Chrome** and click **Allow** when asked for camera and
microphone access. Live speech-to-text uses the browser's Web Speech API, which works best
in Chrome (a typed-answer fallback is always available).

### Suggested walkthrough
1. Register a Candidate account (optionally upload a resume to get an AI skill profile).
2. Try **Ask MERTI** on the dashboard — type or speak a question about the platform and the
   answer is read back aloud.
3. Start **Core Consulting Capability**. You first see an **instructions page** (format,
   timing and rules), then the **adaptive written phase** — open questions you answer in your
   own words, each one generated from your previous answer — followed by the AI interview (or
   choose **Skip interview** to be scored on the written answers alone). Your **analysis
   report** opens automatically.
4. Open the profile-picture menu → **Assessments & Analysis** to see every attempt, its
   report, evaluator oversight and the **Re-attempt** button.
5. Use **Messages** (Gmail-style) to write to other users, with AI drafting help.
6. Assessors calibrate results, mentors assign learning tasks, and administrators manage
   content, reporting, configuration and user access.

---

## Features

**Login & access**
- Full-screen login with an animated intro: a figure climbs the letters **M-E-R-T-I** and
  the **I** lifts him into a rising sun, then the sign-in card appears (*Skip intro*
  available).
- **Forgot password → mobile number + 4-digit OTP** sign-in, with an optional password reset.
  No SMS gateway is connected, so in demo mode the OTP is shown on screen
  (`OTP_DEMO_MODE=0` hides it; connect an SMS provider for production).
- Registration: first and last name, username, mobile, password + re-type with a live match
  check, role, optional picture, and — for candidates — **resume upload**.

**Resume AI analysis**
- Uploaded resumes (PDF / DOCX / TXT) are parsed and a **skill profile** is extracted.
  Skills appear as chips the candidate can **remove** (✕) or add to.
- Re-uploading a resume re-analyses it. The skills feed a **personalised, resume-based
  assessment** whose AI interview asks about the candidate's own skills.

**Adaptive assessments**
- Every assessment opens with an **instructions page** that briefs the candidate on the
  format, the timers and the rules before they begin.
- Phase 1 is an **adaptive written phase**: the candidate answers open questions in their own
  words (no multiple choice). Each next question is generated **from the previous answer** —
  strong, on-topic answers are probed more deeply, thinner ones move on to a new competency —
  and difficulty adapts to a running ability estimate.
- Phase 2 is the **AI interview:** camera and microphone on, the question is read aloud, the
  spoken answer is recorded and transcribed live, and every answer is AI-evaluated with feedback.
- **Timers:** 1-hour overall limit, 3 minutes per written question, 2 minutes per interview
  question. Per-question timers start when the question appears and auto-submit on timeout.
- The interview can be bypassed per attempt (**Skip interview & view my report**) or switched
  off for everyone from the admin configuration page.

**Ask MERTI (voice assistant)**
- Powered by a **live LLM** — **Groq** (free tier, `GROQ_API_KEY`) or Anthropic (`ANTHROPIC_API_KEY`) — so it
  answers any question conversationally and remembers the last few turns; without a key it
  falls back to a built-in offline engine with a fixed set of topics.
- A Claude-style voice assistant on the candidate dashboard: a glowing orb ringed by waves
  that react to the voice as it speaks. Ask **any** question — by typing or by voice — about
  the platform, the assessments, how the AI is built and central to the product, why the
  scoring and adaptivity are reliable, how to prepare, the roles, or data security. MERTI
  **answers aloud and prints the answer line by line** as it speaks. The **close button stops
  every ongoing operation at once** (speech, listening, the request and the animation).

**Dark / light mode**
- A **sunlight toggle** switches the whole app between light and dark themes; the choice is
  remembered across pages and visits.

**Analysis report & human oversight**
- Overall score and level, written-answer and interview scores, per-competency skill
  breakdown, strong and weak areas, development recommendations, and **evidence** for every
  written and interview answer with its AI evaluation.
- Every written answer is **analysed in full**: an overall score, a per-dimension breakdown
  (depth, structure, specificity, competency relevance, key-point coverage) with figures drawn
  from the actual answer, and the specific points it did and didn't cover.
- The **assessor** reviews that evidence and records a **calibration** verdict (validate /
  calibrate up / calibrate down / flag) with professional judgement.
- The **mentor** assigns and tracks **learning tasks** against competencies; the candidate
  updates their status from the dashboard.
- Visible to the candidate and to the assessor, mentor and administrator roles.
- Candidates get AI suggestions for the next assessments, targeting their weakest areas.

**Support**
- The interview screen always shows the Support team and Platform Administrator emails and
  an **End interview** control, for difficulties or an abrupt ending.

**Messaging (Gmail-style)**
- Inbox, sent and starred, with a contacts sidebar listing every role's email — click a
  contact to write to them. **AI assistance** can draft an email from a one-line intent or
  polish an existing draft.

**Profile & history**
- Profile-picture menu → Profile, Assessments & Analysis, Resume & Skills, Sign out.
- **Profile** shows account information. **Assessments & Analysis** lists every attempt as an
  expandable dropdown with its report and feedback from the other three roles.

**Administration**
- **Content** — add, **edit** and delete the written-question bank, including the model points
  used for scoring and follow-ups.
- **Reporting** — organisation-wide view: averages by competency, capability-level
  distribution, activity totals and recent reports.
- **Configuration** — change written/interview question counts, timers, the overall limit,
  whether the interview is enabled, the self-registration roles and the support emails, all at
  runtime.
- **Users & master access** — create assessor / mentor / admin accounts (public sign-up is
  restricted to candidates), reset any password, and **sign in as any role using the admin
  master password**, with a banner and one-click return.

**Mobile**
- Responsive layout throughout: a collapsing top-nav, single-column cards, scrollable tables
  and stacked assessment/interview screens, tuned for phone-width viewports.

---

## Tech stack

Flask 3 · Flask-SQLAlchemy · SQLite · Jinja2 · vanilla JavaScript · gunicorn ·
pdfplumber · python-docx

## Security

- Werkzeug password hashing (scrypt); session-bound **CSRF** protection on all writes,
  including the JSON AI endpoints (`X-CSRF-Token`).
- **Role-based access control** on every route, with ownership checks (candidates see only
  their own data).
- HttpOnly, SameSite cookies (Secure in production); security headers; validated uploads
  (images, resumes, recordings) with random filenames and size limits; login rate limiting.

## The "AI" engine

Resume skill extraction, adaptive question selection, written- and interview-answer
evaluation, the Ask-MERTI assistant and email drafting run as a self-contained, transparent
heuristic engine, so the app needs no external API key. A Rasch-style ability estimate updates
after every answer and sets the next question's difficulty, while the **content** of the next
written question is drawn from a theme detected in the candidate's previous answer. Answers are
scored on structure, specificity, outcomes, competency relevance and coverage of the model
points a strong answer should hit — every score is explainable. Interview recordings are stored
but scored from the transcript only. Each function is a drop-in point for a hosted LLM.

## Configuration (environment variables)

| Variable | Default | Purpose |
|----------|---------|---------|
| `SECRET_KEY` | dev value | Session signing key — set a long random value in production |
| `COOKIE_SECURE` | `0` | Set `1` behind HTTPS |
| `DATABASE_URL` | local SQLite file | Database connection string |
| `OTP_DEMO_MODE` | `1` | Show the OTP on screen instead of sending SMS |
| `GROQ_API_KEY` | unset | Enables live AI in Ask MERTI via Groq's free tier (server-side only) |
| `ANTHROPIC_API_KEY` | unset | Alternative provider for Ask MERTI |
| `LLM_PROVIDER` | auto | Force `groq` or `anthropic` when both keys are set |
| `ASK_MODEL` | provider default | Model override (Groq default `llama-3.3-70b-versatile`) |
| `INTERVIEW_ENABLED` | `1` | Set `0` for written-only assessments |
| `SUPPORT_EMAIL` / `ADMIN_EMAIL` | `support@merti.io` / `admin@merti.io` | Contacts shown on the interview screen |

These are the base defaults. An administrator can override the assessment counts, timers,
overall limit, interview toggle, self-registration roles and support emails at runtime from
**Configuration**, without redeploying.

## Run it yourself

```bash
pip install -r requirements.txt
python app.py
```

The app starts on port 5000 (the address is printed in the terminal; set `PORT` to change
it). The database is created and seeded on first run with the adaptive written-question bank
and the four demo accounts. Browsers only allow camera and microphone over HTTPS or on the
local machine. The schema changed in this version — if you are upgrading an old local copy,
delete the `instance/*.db` file so it is recreated.

## Deployment (Render)

`render.yaml` and a `Procfile` are included.

1. Push the repo to GitHub.
2. On Render choose **New → Blueprint**, select the repo and click **Apply**. It installs
   `requirements.txt`, starts `gunicorn app:app`, generates `SECRET_KEY` and sets
   `COOKIE_SECURE=1`.
3. Every `git push` to `main` redeploys automatically.

Render's free plan has an ephemeral filesystem, so the SQLite database and uploaded files
reset on restart. For persistence, attach a disk or point `DATABASE_URL` at Postgres.

## Project structure

```
merti/
├── app.py                 # App factory, CSRF guard, headers, error handlers
├── config.py              # Configuration (env-driven)
├── models.py              # SQLAlchemy models and roles
├── security.py            # Auth state, RBAC, CSRF, uploads, rate limiting, OTP
├── content.py             # Competencies, catalogue, written prompts, follow-ups, platform Q&A
├── engine.py              # Adaptive written engine, AI interview, scoring, reports, suggestions
├── ai_assist.py           # Written/interview evaluation, Ask-MERTI matcher, email drafting
├── resume.py              # Resume text extraction and skill detection
├── settings.py            # Runtime, admin-editable configuration (overrides config.py)
├── seed.py                # Written-question bank and demo users
├── auth.py                # Login, OTP, registration (role-restricted)
├── views_main.py          # Dashboard, Ask MERTI, profile, resume, analysis, admin tools
├── views_assessment.py    # Instructions, adaptive written phase, AI interview, report
├── views_reviews.py       # Assessor calibration, mentor learning tasks
├── views_messaging.py     # Gmail-style messaging and AI assist
├── templates/             # Jinja2 templates
├── static/css/style.css   # Stylesheet
└── requirements.txt · Procfile · render.yaml
```

## Maps to the PRD

PR-01 journey · PR-02 profile and consent · PR-03 configurable competency assessments
(admin configuration) · PR-04 response and evidence formats (open written answers + video
interview) · PR-05 transparent AI evaluation · PR-06 strengths, gaps and evidence summaries ·
PR-08 communication via the interview · PR-09 assessor calibration and mentor development
tracking · PR-10 development recommendations and learning tasks · PR-11 admin content
management, reporting and configuration · PR-12 access control, master access and data
protection. PR-07 (case-style work samples) is approximated through scenario-style written
prompts and the behavioural interview.
