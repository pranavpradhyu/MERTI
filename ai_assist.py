"""AI-assisted evaluation and drafting.

A self-contained heuristic engine (no external API required) that:
 - evaluates spoken/typed interview answers against consulting criteria, and
 - drafts / polishes emails.

The scoring is transparent and explainable (PR-05): it rewards structured,
specific, outcome-oriented answers that use relevant consulting language.
If an LLM API key is configured the same interface can be swapped in.
"""
import re

STRUCTURE_WORDS = ["situation", "task", "action", "result", "because", "so that",
                   "first", "then", "finally", "approach", "led", "decided",
                   "analysed", "analyzed", "identified", "recommended"]
OUTCOME_WORDS = ["result", "impact", "increased", "reduced", "saved", "grew",
                 "improved", "delivered", "achieved", "outcome", "revenue",
                 "cost", "percent", "%"]

COMPETENCY_TERMS = {
    "problem_solving": ["structure", "hypothesis", "root cause", "framework", "mece", "break down"],
    "business_acumen": ["revenue", "cost", "margin", "market", "strategy", "value", "commercial"],
    "data_analysis": ["data", "analysis", "estimate", "metric", "number", "model", "trend"],
    "communication": ["stakeholder", "audience", "message", "explain", "influence", "clear"],
    "professional_values": ["ethic", "integrity", "transparent", "confidential", "honest", "client"],
    "leadership": ["team", "led", "delegate", "feedback", "mentor", "ownership", "collaborat"],
}


def evaluate_interview_answer(prompt, transcript, competency):
    """Return (score 0-100, feedback str). Transparent heuristic scoring."""
    text = (transcript or "").strip()
    words = re.findall(r"[a-zA-Z%]+", text.lower())
    wc = len(words)

    if wc < 8:
        return 20.0, ("The answer was very brief. Aim for a structured response "
                      "with a concrete example and the outcome you drove.")

    low = text.lower()

    # 1) Depth (word count, capped) — up to 30
    depth = min(30, (wc / 120) * 30)

    # 2) Structure markers — up to 25
    struct_hits = sum(1 for w in STRUCTURE_WORDS if w in low)
    structure = min(25, struct_hits * 6)

    # 3) Specificity / outcomes (numbers, outcome words) — up to 25
    num_hits = len(re.findall(r"\d", text))
    outcome_hits = sum(1 for w in OUTCOME_WORDS if w in low)
    specificity = min(25, outcome_hits * 5 + min(10, num_hits * 2))

    # 4) Competency relevance — up to 20
    terms = COMPETENCY_TERMS.get(competency, [])
    term_hits = sum(1 for t in terms if t in low)
    relevance = min(20, term_hits * 6)

    score = round(depth + structure + specificity + relevance)
    score = max(0, min(100, score))

    # Feedback synthesis
    notes = []
    if struct_hits >= 2:
        notes.append("good use of a structured (situation → action → result) narrative")
    else:
        notes.append("structure the answer with context, your actions, then the result")
    if outcome_hits + (num_hits > 0) >= 2:
        notes.append("strong, outcome-oriented detail")
    else:
        notes.append("quantify the impact where you can")
    if term_hits >= 1:
        notes.append("relevant consulting language")
    else:
        notes.append("tie it more explicitly to the competency being assessed")

    feedback = "Strengths and growth: " + "; ".join(notes) + "."
    return float(score), feedback


# ---------------------------------------------------------------------------
# Written-answer evaluation (adaptive written phase)
# ---------------------------------------------------------------------------
# Short, generic phrases we never want to surface as a "theme" to follow up on.
_STOPWORDS = set("the a an and or but if then so that this these those with without "
                 "for from into to of in on at by as is are was were be been being "
                 "i we you they it he she my our your their would could should how "
                 "what when where which who why about there here not no yes do did done "
                 "have has had will can may might more most less than them".split())


def _points_covered(answer_low, points):
    """Which model points are evidenced in the answer (token overlap)."""
    covered, missing = [], []
    for p in points:
        toks = [t for t in re.findall(r"[a-z]+", p.lower()) if t not in _STOPWORDS]
        hit = any(t in answer_low for t in toks) if toks else False
        (covered if hit else missing).append(p)
    return covered, missing


def evaluate_written_answer(prompt, answer, competency, points=None):
    """Return a dict with score (0-100), feedback, covered/missing points and
    a detected theme for follow-up. Transparent, rule-based, explainable."""
    points = points or []
    text = (answer or "").strip()
    words = re.findall(r"[a-zA-Z%]+", text.lower())
    wc = len(words)
    low = text.lower()
    covered, missing = _points_covered(low, points)

    sentences = len([s for s in re.split(r"[.!?]+", text) if s.strip()])

    if wc < 8:
        return {"score": 15.0, "wc": wc, "sentences": sentences, "covered": [],
                "missing": points, "theme": None,
                "breakdown": [{"label": "Length", "score": wc, "max": 8,
                               "note": "Too short to assess — fewer than 8 words."}],
                "feedback": ("Your answer was very short. Aim for a few sentences: set up the "
                             "situation, say what you would do and why, and name the outcome you'd expect.")}

    has_points = bool(points)
    # Weights shift depending on whether the prompt has model points.
    if has_points:
        w_depth, w_struct, w_spec, w_rel, w_cov = 22, 18, 18, 12, 30
    else:  # follow-up prompts have no model points
        w_depth, w_struct, w_spec, w_rel, w_cov = 30, 25, 25, 20, 0

    depth = min(w_depth, (wc / 110) * w_depth)
    struct_hits = sum(1 for w in STRUCTURE_WORDS if w in low)
    structure = min(w_struct, struct_hits * (w_struct / 4))
    num_hits = len(re.findall(r"\d", text))
    outcome_hits = sum(1 for w in OUTCOME_WORDS if w in low)
    specificity = min(w_spec, outcome_hits * (w_spec / 5) + min(w_spec * 0.4, num_hits * 2))
    terms = COMPETENCY_TERMS.get(competency, [])
    term_hits = sum(1 for t in terms if t in low)
    relevance = min(w_rel, term_hits * (w_rel / 3))
    coverage = (len(covered) / len(points) * w_cov) if has_points else 0

    score = round(depth + structure + specificity + relevance + coverage)
    score = max(0, min(100, score))

    # Detect a theme to build the next question on: prefer a covered model
    # point, else the most salient non-stopword the candidate used.
    theme = _detect_theme(low, covered, terms)

    notes = []
    notes.append("clear structure" if struct_hits >= 2
                 else "structure it as context → your actions → the result")
    notes.append("good concrete, outcome-oriented detail" if (outcome_hits + (num_hits > 0)) >= 2
                 else "add a specific example and quantify the impact")
    if has_points:
        if covered:
            notes.append("covered key points: " + ", ".join(covered[:3]))
        if missing:
            notes.append("didn't address: " + ", ".join(missing[:3]))
    else:
        notes.append("relevant consulting language" if term_hits >= 1
                     else "tie it more explicitly to the competency")
    feedback = "Strengths and growth: " + "; ".join(notes) + "."

    # Per-dimension analysis of THIS answer, so the evaluation is visibly
    # grounded in what the candidate actually wrote.
    breakdown = [
        {"label": "Depth & development", "score": round(depth), "max": round(w_depth),
         "note": "%d words across %d sentence(s)." % (wc, sentences)},
        {"label": "Structure & reasoning", "score": round(structure), "max": round(w_struct),
         "note": ("Uses %d structuring cue(s) (e.g. situation → action → result)." % struct_hits)},
        {"label": "Specificity & outcomes", "score": round(specificity), "max": round(w_spec),
         "note": ("%d outcome word(s), %d figure(s)." % (outcome_hits, num_hits))},
        {"label": "Competency relevance", "score": round(relevance), "max": round(w_rel),
         "note": ("%d relevant term(s) for %s." % (term_hits, competency.replace('_', ' ')))},
    ]
    if has_points:
        breakdown.append({"label": "Key-point coverage", "score": round(coverage),
                          "max": round(w_cov),
                          "note": "%d of %d key points addressed." % (len(covered), len(points))})
    return {"score": float(score), "wc": wc, "sentences": sentences, "covered": covered,
            "missing": missing, "theme": theme, "breakdown": breakdown, "feedback": feedback}


def _detect_theme(answer_low, covered, terms):
    """Pick a short phrase from the answer to anchor the next question."""
    for p in covered:                       # a model point they actually raised
        return p
    for t in terms:                         # a competency term they used
        if t in answer_low:
            return t
    # Fall back to the most frequent meaningful word in their answer.
    freq = {}
    for w in re.findall(r"[a-z]{4,}", answer_low):
        if w not in _STOPWORDS:
            freq[w] = freq.get(w, 0) + 1
    if freq:
        return max(freq, key=freq.get)
    return None


# ---------------------------------------------------------------------------
# Platform Q&A — powers the dashboard voice/text assistant (spoken answers)
# ---------------------------------------------------------------------------
ASK_SYSTEM_PROMPT = """You are MERTI, the voice assistant inside a management-consulting assessment and development platform. You are talking to a candidate, and your reply will be read aloud and shown as text.

Answer whatever the person asks, helpfully and naturally, like a knowledgeable colleague. Questions about consulting, interview technique, structuring answers, careers, or general topics are all fine.

Speak plainly: short sentences, no markdown, no bullet points, no headings, no emojis. Keep replies under about 120 words unless they clearly ask for depth.

For questions about MERTI itself, rely ONLY on the facts below. If something isn't covered, say you're not sure rather than inventing a feature. You cannot see anyone's scores, reports or personal data, so don't claim to.

MERTI facts:
{facts}
"""


def _platform_facts():
    from content import PLATFORM_FAQ
    return "\n".join("- " + e["answer"] for e in PLATFORM_FAQ)


DEFAULT_MODELS = {"groq": "llama-3.3-70b-versatile", "anthropic": "claude-haiku-5-5"}


def resolve_llm(config):
    """Pick the provider from configuration. Returns (provider, api_key, model)
    or (None, None, None) when no key is set. Groq is preferred when both are."""
    forced = (config.get("LLM_PROVIDER") or "").lower()
    groq, anth = config.get("GROQ_API_KEY"), config.get("ANTHROPIC_API_KEY")
    if forced == "anthropic" and anth:
        provider, key = "anthropic", anth
    elif forced == "groq" and groq:
        provider, key = "groq", groq
    elif groq:
        provider, key = "groq", groq
    elif anth:
        provider, key = "anthropic", anth
    else:
        return None, None, None
    return provider, key, config.get("ASK_MODEL") or DEFAULT_MODELS[provider]


def ask_llm(question, history=None, provider=None, api_key=None, model=None, timeout=20):
    """Real LLM answer via Groq (OpenAI-compatible) or the Anthropic Messages API,
    using only the standard library.

    Returns the reply text, or None if no key is configured or the call fails,
    so the caller can fall back to the offline keyword engine.
    """
    import json as _json
    import urllib.request
    import urllib.error

    if not api_key or provider not in ("groq", "anthropic"):
        return None
    messages = []
    for turn in (history or [])[-6:]:
        role, content = turn.get("role"), str(turn.get("content") or "")[:1500]
        if role in ("user", "assistant") and content.strip():
            messages.append({"role": role, "content": content})
    # Keep roles alternating and starting with "user".
    cleaned = []
    for m in messages:
        if cleaned and cleaned[-1]["role"] == m["role"]:
            cleaned[-1] = m
        else:
            cleaned.append(m)
    while cleaned and cleaned[0]["role"] != "user":
        cleaned.pop(0)
    if cleaned and cleaned[-1]["role"] == "user":
        cleaned.pop()
    cleaned.append({"role": "user", "content": question})

    system = ASK_SYSTEM_PROMPT.format(facts=_platform_facts())
    headers = {"content-type": "application/json", "user-agent": "MERTI/1.0"}
    if provider == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers["authorization"] = "Bearer " + api_key
        payload = {"model": model or DEFAULT_MODELS["groq"], "max_tokens": 400,
                   "temperature": 0.4,
                   "messages": [{"role": "system", "content": system}] + cleaned}
    else:
        url = "https://api.anthropic.com/v1/messages"
        headers["x-api-key"] = api_key
        headers["anthropic-version"] = "2023-06-01"
        payload = {"model": model or DEFAULT_MODELS["anthropic"], "max_tokens": 400,
                   "system": system, "messages": cleaned}

    req = urllib.request.Request(url, data=_json.dumps(payload).encode(),
                                 method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = _json.loads(resp.read().decode())
        if provider == "groq":
            text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
        else:
            text = "".join(b.get("text", "") for b in data.get("content", [])
                           if b.get("type") == "text")
        return (text or "").strip() or None
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None


def answer_platform_question(question):
    """Offline fallback: answer a free-text/voice question about the platform.

    Ranks the whole knowledge base by keyword hits plus word-overlap against
    each entry's keywords and answer text, so it addresses the specific
    question rather than only a fixed set of prompts. When nothing matches
    well it still gives a relevant, helpful reply within its scope.
    """
    from content import PLATFORM_FAQ, PLATFORM_FAQ_DEFAULT
    q = (question or "").strip().lower()
    if not q:
        return PLATFORM_FAQ_DEFAULT

    q_tokens = {t for t in re.findall(r"[a-z]{3,}", q) if t not in _STOPWORDS}
    ranked = []
    for entry in PLATFORM_FAQ:
        score = 0.0
        for kw in entry["keywords"]:               # phrase/keyword hits
            if kw in q:
                score += 3 if " " in kw else 1.5
        # word overlap with the entry's keywords and its answer text
        kw_tokens = set(re.findall(r"[a-z]{3,}", " ".join(entry["keywords"])))
        ans_tokens = {t for t in re.findall(r"[a-z]{4,}", entry["answer"].lower())
                      if t not in _STOPWORDS}
        score += len(q_tokens & kw_tokens) * 1.0
        score += len(q_tokens & ans_tokens) * 0.5
        ranked.append((score, entry))
    ranked.sort(key=lambda x: x[0], reverse=True)
    top_score, top = ranked[0]

    # Confident single match.
    if top_score >= 2.0:
        answer = top["answer"]
        # If a second topic is also clearly relevant, add a short bridge to it.
        if len(ranked) > 1 and ranked[1][0] >= top_score * 0.75 and ranked[1][0] >= 2.0:
            answer += " " + ranked[1][1]["answer"].split(". ")[0] + "."
        return answer

    # Weak match: answer helpfully within scope, pointing at the closest topic.
    if top_score > 0:
        return ("Here's what I can tell you that's closest to that. " + top["answer"]
                + " If you meant something more specific about the platform, the assessments, "
                "the AI, trust in the scores, or security, ask me that and I'll go deeper.")
    return PLATFORM_FAQ_DEFAULT


# ---------------------------------------------------------------------------
# AI email drafting / polishing
# ---------------------------------------------------------------------------
def draft_email(intent, recipient_name="", sender_name="", tone="professional"):
    """Turn a short intent into a complete, professional email body."""
    intent = (intent or "").strip()
    if not intent:
        return ""
    greeting = f"Hi {recipient_name}," if recipient_name else "Hi,"
    # Expand the intent into a short structured body.
    body_core = intent[0].upper() + intent[1:]
    if not body_core.endswith((".", "!", "?")):
        body_core += "."
    lines = [
        greeting,
        "",
        f"I hope you're well. I'm writing regarding the following: {body_core}",
        "",
        "Please let me know if you'd like to discuss, or if there's anything you "
        "need from me to move this forward.",
        "",
        "Best regards,",
        sender_name or "",
    ]
    return "\n".join(l for l in lines).strip()


def polish_email(body, tone="professional"):
    """Lightly rewrite an existing draft to read more professionally."""
    body = (body or "").strip()
    if not body:
        return ""
    replacements = {
        r"\bcan't\b": "cannot", r"\bwon't\b": "will not", r"\bdon't\b": "do not",
        r"\bi'm\b": "I am", r"\bthanks\b": "thank you", r"\bhey\b": "Hello",
        r"\bwanna\b": "want to", r"\bgonna\b": "going to", r"\bASAP\b": "at your earliest convenience",
    }
    out = body
    for pat, rep in replacements.items():
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    # Ensure it opens with a greeting and closes politely.
    if not re.match(r"^(hi|hello|dear)\b", out.strip(), flags=re.IGNORECASE):
        out = "Hello,\n\n" + out
    if "regard" not in out.lower() and "best" not in out.lower():
        out = out.rstrip() + "\n\nBest regards,"
    return out
