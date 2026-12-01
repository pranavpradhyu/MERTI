"""Domain content: competencies, assessments, development library,
skill taxonomy (resume parsing) and AI interview templates."""

COMPETENCIES = {
    "problem_solving": {"name": "Problem Solving & Structuring",
        "blurb": "Framing ambiguous problems, hypothesis-led thinking, MECE structuring."},
    "business_acumen": {"name": "Business & Commercial Acumen",
        "blurb": "Strategy, markets, value creation and commercial judgement."},
    "data_analysis": {"name": "Quantitative & Data Analysis",
        "blurb": "Estimation, interpreting data, drawing defensible conclusions."},
    "communication": {"name": "Communication & Influence",
        "blurb": "Structured, audience-aware, concise and persuasive communication."},
    "professional_values": {"name": "Professional Values & Judgement",
        "blurb": "Integrity, client stewardship, ethics and responsible judgement."},
    "leadership": {"name": "Leadership & Teaming",
        "blurb": "Collaboration, ownership, feedback and leading through others."},
}

ASSESSMENT_TYPES = {
    "core_capability": {"name": "Core Consulting Capability",
        "description": "A broad adaptive assessment spanning all six competencies, with an AI interview.",
        "competencies": list(COMPETENCIES.keys()), "icon": "◆"},
    "problem_solving": {"name": "Problem Solving & Case Structuring",
        "description": "Case-based, hypothesis-led problem solving and structuring.",
        "competencies": ["problem_solving", "business_acumen"], "icon": "◑"},
    "data_analysis": {"name": "Quantitative & Data Reasoning",
        "description": "Estimation, data interpretation and quantitative judgement.",
        "competencies": ["data_analysis", "problem_solving"], "icon": "▲"},
    "communication": {"name": "Communication & Influence",
        "description": "Structured communication, synthesis and stakeholder influence.",
        "competencies": ["communication", "leadership"], "icon": "✦"},
    "values_judgement": {"name": "Professional Values & Judgement",
        "description": "Ethics, client stewardship and responsible professional judgement.",
        "competencies": ["professional_values", "leadership"], "icon": "●"},
    "resume_based": {"name": "Personalised (Resume-Based)",
        "description": "Adaptive questions and an AI interview tailored to your uploaded resume.",
        "competencies": list(COMPETENCIES.keys()), "icon": "❖", "resume": True},
}

DEVELOPMENT_LIBRARY = {
    "problem_solving": [
        "Practise structuring problems top-down with issue trees before diving into detail.",
        "Lead with a hypothesis, then gather only the evidence that confirms or refutes it.",
        "Review classic case frameworks (profitability, market entry) and when each applies."],
    "business_acumen": [
        "Read company teardowns to connect strategy decisions to commercial outcomes.",
        "Learn to quantify value: tie every recommendation to revenue, cost or risk impact.",
        "Study a handful of industries' economics so you can orient quickly in a new sector."],
    "data_analysis": [
        "Drill market-sizing and estimation to build speed and sound assumptions.",
        "Practise reading charts critically — ask what the data does and does not prove.",
        "Sanity-check every number against a back-of-envelope benchmark before concluding."],
    "communication": [
        "Use the pyramid principle: answer first, then supporting arguments, then detail.",
        "Tailor the message to the audience's priorities and level of detail.",
        "Practise one-sentence 'so what' summaries after any analysis."],
    "professional_values": [
        "Review professional-conduct scenarios on confidentiality and conflicts of interest.",
        "When unsure, default to transparency with the client and escalate early.",
        "Separate what the client wants to hear from what the evidence supports."],
    "leadership": [
        "Seek and act on feedback deliberately; close the loop with those who gave it.",
        "Practise delegating with clear outcomes rather than prescribing every step.",
        "Build psychological safety: invite dissent before decisions are locked."],
}

# --- Skill taxonomy for resume parsing (keyword -> canonical skill) ---
# Grouped by the competency the skill most informs.
SKILL_TAXONOMY = {
    "problem_solving": [
        "problem solving", "root cause", "hypothesis", "issue tree", "mece",
        "structuring", "case study", "frameworks", "analytical", "critical thinking"],
    "business_acumen": [
        "strategy", "business development", "market research", "go-to-market",
        "p&l", "pricing", "commercial", "product management", "operations",
        "consulting", "mergers", "m&a", "due diligence", "business analysis"],
    "data_analysis": [
        "python", "sql", "excel", "power bi", "tableau", "r ", "statistics",
        "data analysis", "data science", "machine learning", "forecasting",
        "modeling", "modelling", "analytics", "pandas", "numpy", "visualization"],
    "communication": [
        "presentation", "stakeholder", "storytelling", "writing", "public speaking",
        "negotiation", "client management", "powerpoint", "reporting", "facilitation"],
    "professional_values": [
        "compliance", "governance", "ethics", "risk management", "audit",
        "confidentiality", "quality assurance", "regulatory"],
    "leadership": [
        "leadership", "team lead", "mentoring", "project management", "agile",
        "scrum", "stakeholder management", "people management", "delegation",
        "coaching", "cross-functional"],
}

# Flatten keyword -> competency for quick lookup, and keyword -> display label.
SKILL_LOOKUP = {}
for _comp, _kw_list in SKILL_TAXONOMY.items():
    for _kw in _kw_list:
        SKILL_LOOKUP[_kw.strip()] = _comp


def _title(s):
    special = {"sql": "SQL", "p&l": "P&L", "m&a": "M&A", "mece": "MECE",
               "power bi": "Power BI", "go-to-market": "Go-to-Market",
               "numpy": "NumPy", "r ": "R"}
    key = s.strip()
    return special.get(key, key.title())


SKILL_LABELS = {kw: _title(kw) for kw in SKILL_LOOKUP}

# --- AI interview question templates ---
# {skill} filled from resume; competency behavioural prompts otherwise.
INTERVIEW_COMPETENCY_PROMPTS = {
    "problem_solving": [
        "Walk me through a complex, ambiguous problem you solved. How did you structure it?",
        "Tell me about a time your first hypothesis was wrong. What did you do next?"],
    "business_acumen": [
        "Describe a decision where you weighed commercial trade-offs. What drove your call?",
        "Tell me about a time you identified a way to create or protect business value."],
    "data_analysis": [
        "Describe an analysis where the data challenged the prevailing assumption.",
        "Walk me through how you'd estimate the size of a market you know little about."],
    "communication": [
        "Tell me about a time you had to influence a senior stakeholder who disagreed with you.",
        "Describe how you communicated a complex finding to a non-technical audience."],
    "professional_values": [
        "Tell me about a time you faced an ethical tension or conflict of interest. What did you do?",
        "Describe a situation where you had to deliver an unwelcome message to a client or leader."],
    "leadership": [
        "Tell me about a time you led a team through a difficult moment.",
        "Describe how you gave difficult feedback and what the outcome was."],
}

RESUME_INTERVIEW_TEMPLATES = [
    "Your resume highlights {skill}. Tell me about a specific project where you applied it and the impact you had.",
    "You listed {skill}. Walk me through a challenge you faced using it and how you handled it.",
    "How have you used {skill} to drive a measurable outcome? Be specific about your role.",
    "Describe a situation where your {skill} experience made the difference. What did you do?",
]


def competency_name(key):
    return COMPETENCIES.get(key, {}).get("name", key)


# ---------------------------------------------------------------------------
# Adaptive WRITTEN-ANSWER prompt bank (replaces the MCQ bank).
# Each prompt is open-ended; the candidate types a structured answer.
# `points` are the themes a strong answer should cover — used both for
# transparent scoring and to generate the next (follow-up) question.
# ---------------------------------------------------------------------------
WRITTEN_PROMPTS = {
    "problem_solving": [
        {"difficulty": 1, "text": "A client says their profits are falling. Before analysing anything, how would you break this problem down into parts you could investigate?",
         "points": ["revenue vs cost", "issue tree", "break into drivers", "prioritise"]},
        {"difficulty": 2, "text": "Describe how you would structure an ambiguous problem when you are not yet sure what the real question is. Walk through your approach.",
         "points": ["clarify the question", "hypothesis", "structure", "mece", "prioritise"]},
        {"difficulty": 3, "text": "A retailer's sales dropped 20% in one region but nowhere else. Lay out the hypotheses you would test and the order you would test them in, and why.",
         "points": ["hypothesis", "isolate the region", "internal vs external", "prioritise by impact", "data to test"]},
        {"difficulty": 4, "text": "You have two weeks and limited data to advise whether a client should enter a new market. How do you structure the work so your recommendation is defensible?",
         "points": ["market attractiveness", "ability to win", "assumptions", "sensitivity", "risks", "recommendation"]},
        {"difficulty": 5, "text": "Explain how you would pressure-test your own recommendation before presenting it, including how you would look for evidence that you are wrong.",
         "points": ["disconfirming evidence", "assumptions", "sensitivity analysis", "alternative explanations", "stress test"]},
    ],
    "business_acumen": [
        {"difficulty": 1, "text": "In your own words, what makes a business profitable? Name the main levers a company can pull.",
         "points": ["revenue", "cost", "price", "volume", "margin"]},
        {"difficulty": 2, "text": "A company wants to grow revenue. Describe the different routes it could take and the trade-offs of each.",
         "points": ["new customers", "pricing", "retention", "new products", "trade-offs", "risk"]},
        {"difficulty": 3, "text": "Describe a decision where you (or a business you know) had to weigh short-term cost against long-term value. How should such a call be made?",
         "points": ["cost", "long-term value", "trade-off", "investment", "payback", "risk"]},
        {"difficulty": 4, "text": "How would you decide whether a product line that is losing money should be fixed, sold, or shut down? What evidence would drive the call?",
         "points": ["contribution margin", "strategic fit", "fixed vs variable cost", "turnaround cost", "alternatives"]},
        {"difficulty": 5, "text": "Explain how a competitor's move could change a client's strategy, and how you would quantify whether to respond.",
         "points": ["competitive response", "market share", "value at risk", "scenario", "quantify", "recommendation"]},
    ],
    "data_analysis": [
        {"difficulty": 1, "text": "Estimate how many cups of coffee are sold in your city on a typical day. Show your reasoning and assumptions.",
         "points": ["population", "assumption", "segment", "per-person rate", "sanity check"]},
        {"difficulty": 2, "text": "You are given a chart that seems to show sales rising. What questions would you ask before trusting that conclusion?",
         "points": ["what the axis shows", "time period", "sample", "correlation vs cause", "what it omits"]},
        {"difficulty": 3, "text": "Describe how you would check whether a surprising number in a dataset is real or an error, before you build any conclusion on it.",
         "points": ["benchmark", "outlier", "data quality", "cross-check source", "back-of-envelope"]},
        {"difficulty": 4, "text": "A metric improved after a change was made. How would you work out whether the change actually caused the improvement?",
         "points": ["baseline", "control group", "confounders", "other factors", "significance"]},
        {"difficulty": 5, "text": "Explain how you would turn a messy, incomplete dataset into a conclusion a client could act on, and how you would communicate the uncertainty.",
         "points": ["clean", "assumptions", "estimate ranges", "sensitivity", "communicate uncertainty", "so what"]},
    ],
    "communication": [
        {"difficulty": 1, "text": "You need to explain a complex finding to someone with no background in the topic. How do you make sure they understand?",
         "points": ["audience", "plain language", "key message first", "analogy", "check understanding"]},
        {"difficulty": 2, "text": "Describe how you would structure a two-minute update to a busy executive about a project that is slightly behind schedule.",
         "points": ["answer first", "so what", "status", "ask", "concise"]},
        {"difficulty": 3, "text": "Tell me about a time you had to influence someone more senior who disagreed with you. How did you approach it?",
         "points": ["understand their view", "evidence", "frame to their priorities", "listen", "outcome"]},
        {"difficulty": 4, "text": "How would you deliver a message a client does not want to hear, without damaging the relationship or softening the truth?",
         "points": ["honest", "evidence", "empathy", "options", "next steps"]},
        {"difficulty": 5, "text": "Explain how you adapt the same analysis into messages for three audiences: the board, the project team, and front-line staff.",
         "points": ["board = decision", "team = plan", "staff = impact", "level of detail", "tailor"]},
    ],
    "professional_values": [
        {"difficulty": 1, "text": "What does acting with integrity mean to you in a professional setting? Give a concrete example of what it looks like in practice.",
         "points": ["honesty", "transparency", "example", "do the right thing"]},
        {"difficulty": 2, "text": "You notice a small mistake in work that has already gone to the client. What do you do, and why?",
         "points": ["own it", "tell the client", "fix it", "transparency", "escalate"]},
        {"difficulty": 3, "text": "Describe how you would handle being asked to present findings in a way that is technically true but misleading.",
         "points": ["refuse to mislead", "evidence", "escalate", "client interest", "integrity"]},
        {"difficulty": 4, "text": "A client wants a conclusion the evidence does not support. How do you handle the tension between what they want and what is true?",
         "points": ["separate want from evidence", "transparency", "options", "escalate", "client stewardship"]},
        {"difficulty": 5, "text": "Explain how you would recognise and manage a conflict of interest that could affect your objectivity on an engagement.",
         "points": ["identify conflict", "disclose", "escalate", "safeguards", "objectivity"]},
    ],
    "leadership": [
        {"difficulty": 1, "text": "What does good teamwork look like to you, and what do you personally do to contribute to it?",
         "points": ["collaboration", "reliability", "communication", "support others"]},
        {"difficulty": 2, "text": "Describe how you would get a team moving when everyone is waiting for someone else to take the first step.",
         "points": ["take ownership", "clarify roles", "first step", "communicate", "momentum"]},
        {"difficulty": 3, "text": "Tell me about a time you gave someone difficult feedback. How did you approach it and what happened?",
         "points": ["specific", "timely", "constructive", "listen", "follow up", "outcome"]},
        {"difficulty": 4, "text": "How would you lead a team through a setback when morale is low and the deadline has not moved?",
         "points": ["acknowledge", "reprioritise", "support", "clear plan", "lead by example"]},
        {"difficulty": 5, "text": "Explain how you create an environment where people feel safe to disagree with you before a decision is made.",
         "points": ["psychological safety", "invite dissent", "ask questions", "reward honesty", "decide then commit"]},
    ],
}

# Follow-up templates — the NEXT question is generated from the candidate's
# PREVIOUS answer. {theme} is a phrase detected in what they just wrote.
WRITTEN_FOLLOWUPS = [
    "You mentioned {theme}. Walk me through exactly how you would do that in practice, and how you would know it worked.",
    "You raised {theme}. What could go wrong with that, and how would you handle it?",
    "You touched on {theme}. What alternative did you consider, and why would you choose one over the other?",
    "Earlier you said {theme}. How would your approach change if the main assumption behind it turned out to be wrong?",
    "You brought up {theme}. How would you measure whether it actually made a difference?",
]

# Used when the previous answer did not give a clear theme to build on:
# probe a point the candidate did NOT cover.
WRITTEN_PROBE_MISSING = (
    "Your last answer didn't touch on {theme}. How would you factor that in?")
WRITTEN_DEEPEN = (
    "Let's stay on {competency}. Building on your last answer, go one level deeper: "
    "what is the single most important factor, and why?")


# ---------------------------------------------------------------------------
# Platform knowledge base — powers the dashboard voice/text "Ask MERTI" box.
# Each entry: keywords that route a question here, and a spoken-style answer.
# ---------------------------------------------------------------------------
PLATFORM_FAQ = [
    {"id": "overview",
     "keywords": ["what is", "merti", "platform", "about", "purpose", "do", "overview"],
     "answer": ("MERTI is a management-consulting assessment and development platform. "
                "It measures six core consulting competencies — problem solving, business acumen, "
                "quantitative and data analysis, communication, professional values, and leadership — "
                "through an adaptive written assessment followed by an AI interview, and then turns "
                "your results into a personalised development plan with feedback from assessors and mentors.")},
    {"id": "assessment_structure",
     "keywords": ["structure", "structured", "how does the assessment", "format", "how many", "questions",
                  "phases", "stages", "work", "written", "interview", "how long", "time", "timer"],
     "answer": ("Each assessment has two phases. First is an adaptive written phase: you answer open "
                "questions in your own words, and every next question is chosen from your previous answer — "
                "strong, on-point answers are probed deeper while thinner ones move to a new area. "
                "Second is an AI interview with your camera and microphone, where the AI asks follow-up "
                "questions and evaluates your spoken answers. There is a one-hour overall limit and a per-question "
                "timer, so the assessment stays focused and fair for everyone.")},
    {"id": "wellstructured",
     "keywords": ["well structured", "how well", "quality", "rigorous", "designed", "coverage", "fair"],
     "answer": ("The assessment is deliberately structured around a competency framework rather than random "
                "questions. Every item maps to one of the six consulting competencies, difficulty adapts to your "
                "ability so you are neither bored nor overwhelmed, and the two phases triangulate the same skills "
                "in two different ways — written reasoning and live interview — which makes the overall picture "
                "more balanced and harder to game than a single multiple-choice test.")},
    {"id": "ai_central",
     "keywords": ["ai", "artificial intelligence", "built", "how is the ai", "model", "central", "engine",
                  "machine learning", "evaluate", "evaluation", "scored", "scoring", "marked"],
     "answer": ("AI is the core of MERTI, not an add-on. It drives three things: it adapts each question to your "
                "previous answer, it evaluates your written and spoken responses against consulting criteria — depth, "
                "structure, specificity, relevance, and coverage of the key points a strong answer should hit — and it "
                "synthesises your results into strengths, development areas, and tailored recommendations. The scoring "
                "is transparent and rule-based, so every score can be explained rather than coming from a black box.")},
    {"id": "adaptivity",
     "keywords": ["adaptive", "adaptivity", "adapt", "next question", "previous answer", "meaningful", "personalised"],
     "answer": ("Adaptivity is meaningful here because it uses both how well you answered and what you actually said. "
                "Your ability estimate updates after every answer and sets the difficulty of the next question, while the "
                "content of the next question is pulled from themes in your previous answer. That means two candidates almost "
                "never get the same assessment, and the questions keep targeting the edge of what you can do.")},
    {"id": "trust",
     "keywords": ["trust", "reliable", "reliability", "accurate", "valid", "why should", "believe", "confidence", "cheat"],
     "answer": ("You can trust the score for a few reasons. The evaluation criteria are fixed and transparent, so results are "
                "consistent between candidates. The same competencies are measured twice — in writing and in the interview — which "
                "reduces the effect of a single bad answer. And crucially, the AI result is not the final word: a qualified assessor "
                "reviews the evidence and calibrates the result with professional judgement, and a mentor adds development support, so "
                "there is always human oversight on top of the AI.")},
    {"id": "security",
     "keywords": ["secure", "how secure", "security", "safe", "data", "privacy", "protect", "encrypt", "hacked", "data safe"],
     "answer": ("Security is built in. Passwords are stored only as salted one-way hashes, every form is protected against "
                "cross-site request forgery, access is controlled by role so you only ever see what you are allowed to, and sign-in "
                "attempts are rate-limited to slow down guessing. Sessions use secure, HTTP-only cookies, and the app sets strict "
                "browser security headers including a content-security policy. Your assessment data is only visible to you and to the "
                "assessor, mentor, and administrator responsible for your development.")},
    {"id": "competencies",
     "keywords": ["competency", "competencies", "skills", "measured", "assessed", "areas", "what skills", "which skills"],
     "answer": ("MERTI measures six consulting competencies: problem solving and structuring; business and commercial acumen; "
                "quantitative and data analysis; communication and influence; professional values and judgement; and leadership and "
                "teaming. Every question maps to one of these, and your report breaks your score down competency by competency.")},
    {"id": "prepare",
     "keywords": ["prepare", "preparation", "ready", "practice", "practise", "tips", "advice", "how do i do well", "improve my score", "revise"],
     "answer": ("To do well, answer in structure: set out the situation, what you would actually do and why, then the outcome. "
                "Be specific and use examples, quantify impact where you can, and tie your answer to the competency being tested. "
                "The practice assessments on your dashboard are the best preparation, and after each one your report tells you exactly "
                "which areas to work on.")},
    {"id": "reattempt",
     "keywords": ["re-attempt", "reattempt", "retake", "retry", "again", "multiple attempts", "how many times", "second attempt"],
     "answer": ("You can re-attempt any assessment as many times as you like. Each attempt is saved separately under Assessments and "
                "Analysis, so you and your reviewers can see how you improve over time. The questions adapt to your answers, so "
                "re-attempts won't be identical.")},
    {"id": "resume",
     "keywords": ["resume", "cv", "upload", "skill profile", "personalised", "personalized"],
     "answer": ("If you upload a resume, the AI parses it and extracts a skill profile you can edit. Those skills power a "
                "personalised, resume-based assessment whose AI interview asks about your own experience. You can upload or replace "
                "your resume any time from the profile menu.")},
    {"id": "written_phase",
     "keywords": ["written", "typing", "type my answer", "essay", "open question", "no multiple choice", "why not mcq", "why written"],
     "answer": ("The first phase is written rather than multiple choice because consulting is about how you reason, not just picking "
                "an option. You answer open questions in your own words, and each next question is built from your previous answer — "
                "so it probes your actual thinking and is much harder to guess your way through than a multiple-choice test.")},
    {"id": "interview_tips",
     "keywords": ["interview", "camera", "microphone", "speak", "voice", "recording", "nervous", "what if i can't"],
     "answer": ("In the AI interview your camera and microphone turn on, the question is read aloud, and your spoken answer is "
                "transcribed live — you can edit the text or type instead. Take a second to structure your thoughts before you speak. "
                "If anything goes wrong you can skip the interview and still get a report from your written answers, and the support "
                "contacts are always on screen.")},
    {"id": "who_sees",
     "keywords": ["who sees", "who can see", "visible", "confidential", "share my results", "my report private", "others see"],
     "answer": ("Your report is visible to you and to the assessor, mentor and administrator responsible for your development — no "
                "other candidates can see it. The assessor calibrates your result with professional judgement and the mentor uses it "
                "to set your learning plan.")},
    {"id": "scoring_levels",
     "keywords": ["level", "levels", "advanced", "proficient", "developing", "foundational", "what does my score mean", "pass", "fail", "threshold", "good score"],
     "answer": ("Scores run from 0 to 100 and map to four levels: Advanced at 80 and above, Proficient from 65, Developing from 45, "
                "and Foundational below that. There is no pass or fail — the point is to show your strengths and the areas to develop, "
                "not to rank you.")},
    {"id": "roles",
     "keywords": ["assessor", "mentor", "administrator", "admin", "roles", "who reviews", "consultant", "what does the assessor do", "what does the mentor do"],
     "answer": ("Four roles use MERTI. Candidates take assessments. Assessors review the evidence and calibrate the AI result with "
                "professional judgement. Mentors support your development and assign and track learning tasks. Administrators manage "
                "the assessment content, reporting and configuration, and access.")},
    {"id": "development",
     "keywords": ["development", "learning task", "tasks", "plan", "improve", "next steps", "recommendations", "what should i do next"],
     "answer": ("After each assessment you get development recommendations targeting your weakest competencies, and your mentor can "
                "assign specific learning tasks that appear on your dashboard for you to track. The platform also suggests which "
                "assessment to try next based on where you scored lowest.")},
    {"id": "messaging",
     "keywords": ["message", "messages", "email", "contact", "mail", "communicate", "reach", "talk to"],
     "answer": ("The Messages area works like email: you can write privately to any assessor, mentor or administrator from the "
                "contacts list, and there's AI help to draft or polish your message. It's the way to reach the people supporting "
                "your development.")},
    {"id": "forgot_password",
     "keywords": ["forgot", "reset my password", "reset password", "password", "otp", "can't log in",
                  "locked out", "change password", "sign in", "login", "log in"],
     "answer": ("If you forget your password, use 'Forgot password' on the sign-in page: enter your registered mobile number and you "
                "get a four-digit one-time code to sign in and set a new password. For security the platform doesn't reveal whether a "
                "number is registered.")},
]

PLATFORM_FAQ_DEFAULT = (
    "I can tell you about the platform, how the assessments are structured, how the AI builds and scores them, "
    "why the adaptivity and scoring are reliable, and how your data is kept secure. "
    "Try asking, for example, 'how are the assessments structured?' or 'why can I trust my score?'")
