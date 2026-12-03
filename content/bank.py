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
         "points": ["revenue vs cost", "issue tree", "break into drivers", "prioritise"],
         "answer": "Profit = revenue - cost, so I'd split the problem into a revenue side and a cost side with an issue tree. On revenue I'd break out price and volume by product, region and customer; on cost I'd separate fixed from variable. I'd then size each branch to see where the fall is concentrated and investigate that branch first."},
        {"difficulty": 2, "text": "Describe how you would structure an ambiguous problem when you are not yet sure what the real question is. Walk through your approach.",
         "points": ["clarify the question", "hypothesis", "structure", "mece", "prioritise"],
         "answer": "I'd first clarify the real question and the decision it supports, agreeing the objective and what a good answer looks like. Then I'd build a MECE structure of the possible drivers, form an early hypothesis, and prioritise which branches to test by likely impact and ease of checking - refining the structure as evidence comes in."},
        {"difficulty": 3, "text": "A retailer's sales dropped 20% in one region but nowhere else. Lay out the hypotheses you would test and the order you would test them in, and why.",
         "points": ["hypothesis", "isolate the region", "internal vs external", "prioritise by impact", "data to test"],
         "answer": "Because only one region fell, I'd confirm the data is real, then isolate whether the cause is internal (pricing, stock-outs, staffing, a store closure) or external (a new competitor, the local economy, seasonality). I'd test the highest-impact, easiest-to-check hypotheses first, comparing the region against unaffected ones, and follow the evidence rather than testing everything at once."},
        {"difficulty": 4, "text": "You have two weeks and limited data to advise whether a client should enter a new market. How do you structure the work so your recommendation is defensible?",
         "points": ["market attractiveness", "ability to win", "assumptions", "sensitivity", "risks", "recommendation"],
         "answer": "I'd frame it around two questions: is the market attractive (size, growth, profitability, competition) and can the client win (capabilities, cost position, route to market)? With limited data I'd state my assumptions explicitly, build a simple model, run sensitivities on the few numbers that swing the answer, and give a clear recommendation with its key risks and what would change my mind."},
        {"difficulty": 5, "text": "Explain how you would pressure-test your own recommendation before presenting it, including how you would look for evidence that you are wrong.",
         "points": ["disconfirming evidence", "assumptions", "sensitivity analysis", "alternative explanations", "stress test"],
         "answer": "I'd actively seek disconfirming evidence: list the assumptions the recommendation depends on and test the ones that would most change the answer. I'd run sensitivities, write out the strongest counter-argument and alternative explanations, and ask a colleague to challenge it - keeping the recommendation only if it survives that stress test."},
    ],
    "business_acumen": [
        {"difficulty": 1, "text": "In your own words, what makes a business profitable? Name the main levers a company can pull.",
         "points": ["revenue", "cost", "price", "volume", "margin"],
         "answer": "Profit is revenue minus cost, so the main levers are price, volume (which drive revenue) and the cost base (fixed and variable). A business lifts profit by raising price or volume without a proportionate cost rise, shifting mix toward higher-margin products, or lowering cost per unit - while protecting long-term value."},
        {"difficulty": 2, "text": "A company wants to grow revenue. Describe the different routes it could take and the trade-offs of each.",
         "points": ["new customers", "pricing", "retention", "new products", "trade-offs", "risk"],
         "answer": "It can sell more to existing customers (retention, cross-sell, more usage), win new customers, raise price, or launch new products or markets. Each has trade-offs: price rises risk volume, new customers cost acquisition spend, new products carry execution risk. I'd choose based on where the company has a right to win and the fastest, lowest-risk return."},
        {"difficulty": 3, "text": "Describe a decision where you (or a business you know) had to weigh short-term cost against long-term value. How should such a call be made?",
         "points": ["cost", "long-term value", "trade-off", "investment", "payback", "risk"],
         "answer": "I'd quantify both sides: the near-term cost against the expected long-term value, using payback and a simple discounted (NPV) view. The call should weigh the size and certainty of the long-term benefit, the client's risk appetite and cash position - investing when the discounted long-term value clearly beats the cost and the downside is survivable."},
        {"difficulty": 4, "text": "How would you decide whether a product line that is losing money should be fixed, sold, or shut down? What evidence would drive the call?",
         "points": ["contribution margin", "strategic fit", "fixed vs variable cost", "turnaround cost", "alternatives"],
         "answer": "I'd look past the headline loss to contribution margin - if the line covers its variable cost and contributes to fixed cost, shutting it could worsen profit. I'd weigh strategic fit, the cost and likelihood of a turnaround, and the alternatives (sell it to someone who values it more, or exit) and choose the option with the best risk-adjusted value."},
        {"difficulty": 5, "text": "Explain how a competitor's move could change a client's strategy, and how you would quantify whether to respond.",
         "points": ["competitive response", "market share", "value at risk", "scenario", "quantify", "recommendation"],
         "answer": "I'd assess how the move changes the client's volumes, price and share, and quantify the value at risk under a few scenarios. I'd compare the cost and payoff of each response (match, differentiate, or hold) against doing nothing, and recommend a response only where the value it protects exceeds its cost and risk."},
    ],
    "data_analysis": [
        {"difficulty": 1, "text": "Estimate how many cups of coffee are sold in your city on a typical day. Show your reasoning and assumptions.",
         "points": ["population", "assumption", "segment", "per-person rate", "sanity check"],
         "answer": "I'd start from the city population, estimate the share who drink coffee and cups per day, then multiply - e.g. 1,000,000 people x 40% coffee drinkers x 1.5 cups is about 600,000, plus demand from offices and visitors. I'd state each assumption and sanity-check the total against a plausible per-person rate."},
        {"difficulty": 2, "text": "You are given a chart that seems to show sales rising. What questions would you ask before trusting that conclusion?",
         "points": ["what the axis shows", "time period", "sample", "correlation vs cause", "what it omits"],
         "answer": "I'd ask what the axes actually show (absolute vs indexed, nominal vs real), the time period and whether it's cherry-picked, the sample and how 'sales' is defined, and whether the rise is real growth or just seasonality or inflation. I'd also ask what the chart leaves out and whether correlation is being read as cause before trusting it."},
        {"difficulty": 3, "text": "Describe how you would check whether a surprising number in a dataset is real or an error, before you build any conclusion on it.",
         "points": ["benchmark", "outlier", "data quality", "cross-check source", "back-of-envelope"],
         "answer": "I'd benchmark it against expectation and history, check whether it's an outlier or a data-quality issue (wrong units, duplicates, a pipeline change), and cross-check it against an independent source or a back-of-envelope estimate. Only once it survives those checks would I build a conclusion on it."},
        {"difficulty": 4, "text": "A metric improved after a change was made. How would you work out whether the change actually caused the improvement?",
         "points": ["baseline", "control group", "confounders", "other factors", "significance"],
         "answer": "Correlation isn't causation, so I'd compare against a baseline and ideally a control group that didn't get the change, check the timing, and rule out confounders like seasonality, other initiatives or a changing customer mix. Where possible I'd use an A/B test or difference-in-differences and confirm the effect is statistically and practically significant."},
        {"difficulty": 5, "text": "Explain how you would turn a messy, incomplete dataset into a conclusion a client could act on, and how you would communicate the uncertainty.",
         "points": ["clean", "assumptions", "estimate ranges", "sensitivity", "communicate uncertainty", "so what"],
         "answer": "I'd clean and document the data, make my assumptions explicit for the gaps, and give estimates as ranges rather than false precision. I'd run sensitivities to see which assumptions actually matter, then communicate the conclusion with its uncertainty and a clear 'so what', so the client can act while understanding the confidence level."},
    ],
    "communication": [
        {"difficulty": 1, "text": "You need to explain a complex finding to someone with no background in the topic. How do you make sure they understand?",
         "points": ["audience", "plain language", "key message first", "analogy", "check understanding"],
         "answer": "I'd lead with the single key message in plain language, drop the jargon, and use an analogy to something familiar. Then I'd add only the detail they need for their decision and check understanding by asking them to play it back in their own words."},
        {"difficulty": 2, "text": "Describe how you would structure a two-minute update to a busy executive about a project that is slightly behind schedule.",
         "points": ["answer first", "so what", "status", "ask", "concise"],
         "answer": "I'd answer first - status, impact and what I need - then support it briefly. For example: 'We're a week behind on X, delivery moves to [date], budget unchanged; I need your sign-off on Y to recover the time.' Concise, honest, and with a clear ask."},
        {"difficulty": 3, "text": "Tell me about a time you had to influence someone more senior who disagreed with you. How did you approach it?",
         "points": ["understand their view", "evidence", "frame to their priorities", "listen", "outcome"],
         "answer": "I'd first understand their view and the priorities behind it, then frame my case in their terms and back it with evidence rather than opinion. I'd acknowledge their valid points, address their main concern head-on, and aim for a shared decision - listening at least as much as advocating."},
        {"difficulty": 4, "text": "How would you deliver a message a client does not want to hear, without damaging the relationship or softening the truth?",
         "points": ["honest", "evidence", "empathy", "options", "next steps"],
         "answer": "I'd be honest and direct, lead with the evidence rather than blame, and show empathy for the impact on them. I'd arrive with options and a recommended next step so the conversation moves from problem to path forward - preserving the relationship without diluting the truth."},
        {"difficulty": 5, "text": "Explain how you adapt the same analysis into messages for three audiences: the board, the project team, and front-line staff.",
         "points": ["board = decision", "team = plan", "staff = impact", "level of detail", "tailor"],
         "answer": "For the board I'd lead with the decision and its implications; for the project team, the plan and their specific actions; for front-line staff, what changes for them day to day. The core facts stay the same - I adjust the level of detail, the framing and the 'so what' to each audience's needs."},
    ],
    "professional_values": [
        {"difficulty": 1, "text": "What does acting with integrity mean to you in a professional setting? Give a concrete example of what it looks like in practice.",
         "points": ["honesty", "transparency", "example", "do the right thing"],
         "answer": "Integrity means being honest and doing the right thing even when it's costly or unseen - for example flagging my own mistake to the client rather than hiding it, or refusing to present a misleading chart. It's consistency between what I say, what the evidence shows, and what I do."},
        {"difficulty": 2, "text": "You notice a small mistake in work that has already gone to the client. What do you do, and why?",
         "points": ["own it", "tell the client", "fix it", "transparency", "escalate"],
         "answer": "I'd own it quickly: verify the error, assess its impact, and tell the client promptly with the correction and how I'll stop it recurring. Transparency protects trust far more than hoping it goes unnoticed, and I'd escalate internally so the team is aligned on the fix."},
        {"difficulty": 3, "text": "Describe how you would handle being asked to present findings in a way that is technically true but misleading.",
         "points": ["refuse to mislead", "evidence", "escalate", "client interest", "integrity"],
         "answer": "I'd decline to present it that way, and explain that something technically true but misleading harms the client and our integrity. I'd offer an honest framing of the same evidence, and if pushed I'd escalate rather than compromise - keeping the client's real interest first."},
        {"difficulty": 4, "text": "A client wants a conclusion the evidence does not support. How do you handle the tension between what they want and what is true?",
         "points": ["separate want from evidence", "transparency", "options", "escalate", "client stewardship"],
         "answer": "I'd separate what the client wants from what the evidence supports, and be transparent that I can't stand behind an unsupported conclusion. I'd show what the data does and doesn't say, offer options that stay within the evidence, and escalate if needed - serving their long-term interest over the short-term ask."},
        {"difficulty": 5, "text": "Explain how you would recognise and manage a conflict of interest that could affect your objectivity on an engagement.",
         "points": ["identify conflict", "disclose", "escalate", "safeguards", "objectivity"],
         "answer": "I'd identify any interest that could bias my objectivity, disclose it early to the relevant people, and put safeguards in place such as recusal, independent review or information barriers. The principle is transparency and protecting the client's interest ahead of my own."},
    ],
    "leadership": [
        {"difficulty": 1, "text": "What does good teamwork look like to you, and what do you personally do to contribute to it?",
         "points": ["collaboration", "reliability", "communication", "support others"],
         "answer": "Good teamwork is a shared goal, clear roles, reliable follow-through and open communication. I contribute by doing what I commit to, being clear about my progress and blockers, and actively supporting teammates and crediting their work."},
        {"difficulty": 2, "text": "Describe how you would get a team moving when everyone is waiting for someone else to take the first step.",
         "points": ["take ownership", "clarify roles", "first step", "communicate", "momentum"],
         "answer": "I'd take ownership and make the first move: clarify the goal and who owns what, break off a concrete first step, and build momentum with a quick win. Often the real blocker is ambiguity, so naming roles and a clear next action is what unsticks it."},
        {"difficulty": 3, "text": "Tell me about a time you gave someone difficult feedback. How did you approach it and what happened?",
         "points": ["specific", "timely", "constructive", "listen", "follow up", "outcome"],
         "answer": "I'd give it privately and promptly, be specific about the behaviour and its impact rather than the person, and listen to their side. Then I'd agree a concrete change and follow up - framing it as help, not judgement - so the outcome is a clear, supported improvement."},
        {"difficulty": 4, "text": "How would you lead a team through a setback when morale is low and the deadline has not moved?",
         "points": ["acknowledge", "reprioritise", "support", "clear plan", "lead by example"],
         "answer": "I'd acknowledge the setback honestly, then refocus the team on what's in our control: reprioritise to the critical path, remove blockers, and protect people from overload. I'd lead by example, give visible support and small wins, and keep communication steady so morale follows the progress."},
        {"difficulty": 5, "text": "Explain how you create an environment where people feel safe to disagree with you before a decision is made.",
         "points": ["psychological safety", "invite dissent", "ask questions", "reward honesty", "decide then commit"],
         "answer": "I'd invite dissent explicitly, ask questions rather than defend, and thank people who raise concerns instead of shooting the messenger. I'd make space for quieter voices, and once we've genuinely heard the disagreement, we decide and commit together."},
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
