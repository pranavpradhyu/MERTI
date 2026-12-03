"""AI interviewer & written-answer analyst  —  the "AI brain" (AI LAYER).

Plain English: this file is where the AI (Groq's Llama 3.3 70B by default) both
*asks* the questions and *marks* the answers for BOTH parts of an assessment.

Technical: it drives the two adaptive phases with a live LLM —

  Written phase
    * written_followup()  — writes each NEXT written question as a genuine
      follow-up to the candidate's previous answer, at a target difficulty
      (easy / medium / difficult), and
    * score_written()     — analyses every written answer in depth, scores it
      0-100 with a per-dimension breakdown, says which key points were and were
      not covered, and lists the specific areas to improve.

  AI interview phase
    * first_question() / next_question() — asks the first question, then each
      next one as a follow-up to the last answer, and
    * score_answer()      — scores each spoken/typed answer 0-100 with specific
      feedback and areas to improve.

If no API key is configured, or any call fails, every function falls back to a
transparent rule-based heuristic, so the platform always works end-to-end — but
when a key is present, the AI does all of the asking, analysing and scoring.
"""
import random
import re

from flask import current_app

from ai.llm import resolve_llm, chat, extract_json
from content.bank import (competency_name, INTERVIEW_COMPETENCY_PROMPTS,
                     RESUME_INTERVIEW_TEMPLATES, DEVELOPMENT_LIBRARY)
from ai.scoring import (evaluate_interview_answer, evaluate_written_answer,
                        _STOPWORDS)

# ---------------------------------------------------------------------------
# Difficulty labels — the human-friendly names for the 1-5 difficulty scale.
# 1-2 = Easy, 3 = Medium, 4-5 = Difficult.
# ---------------------------------------------------------------------------
def difficulty_label(d):
    try:
        d = int(d)
    except (TypeError, ValueError):
        return "Medium"
    if d <= 2:
        return "Easy"
    if d == 3:
        return "Medium"
    return "Difficult"


# ---------------------------------------------------------------------------
# System prompts (ask for genuine follow-ups at a target level, and
# answer-specific, evidence-based evaluation — never generic/boilerplate).
# ---------------------------------------------------------------------------
INTERVIEWER_SYSTEM = (
    "You are a senior management-consulting interviewer running a live, adaptive "
    "competency interview. Ask exactly ONE question at a time. Every question after "
    "the first MUST build directly on the candidate's most recent answer: quote or "
    "name a specific thing they said and probe it — ask for the concrete example, the "
    "action they personally took, the measurable result, a trade-off they skipped, or "
    "an assumption worth challenging. Match the requested difficulty level (easy, "
    "medium or difficult). Do not change the subject unless their answer opens a "
    "clearly stronger thread. Keep each question to one or two spoken sentences "
    "(no markdown, no lists, no preamble). Never answer for the candidate and never put "
    "feedback or praise inside a question. Return only the question text."
)

WRITTEN_FOLLOWUP_SYSTEM = (
    "You are a management-consulting assessor conducting an adaptive written assessment. "
    "Read the full exchange so far and write the SINGLE next question as a direct "
    "follow-up to the candidate's most recent written answer. Reference something "
    "specific they wrote and push them further: make them apply it, defend it, quantify "
    "it, handle a complication, or address a gap they left. Match the requested "
    "difficulty level (easy, medium or difficult). Stay on the competency being "
    "assessed. One or two sentences, plain text, no preamble, no markdown. If their last "
    "answer was thin or off-topic, ask a sharper, more concrete question on the same "
    "competency. Return only the question text."
)

SCORER_SYSTEM = (
    "You score ONE management-consulting interview answer. Judge only what the candidate "
    "actually said, on: structure (situation/task -> action -> result), specificity and "
    "concrete examples, measurable outcomes, and relevance to the stated competency. "
    "If the answer is empty, says nothing of substance, is off-topic, or does not actually "
    "address the question, say so plainly and score it near zero. "
    "Your feedback must be specific to THIS answer — name what they said, what worked, "
    "and the single most useful improvement. Never use generic or templated wording. "
    "Also give 'improve': 2-4 short, specific bullet phrases naming what THIS candidate "
    "should do to improve; if there is no real answer, list the full set of things a strong "
    "answer would need. Reply with ONLY JSON: "
    '{"score": <0-100 int>, "feedback": "<1-2 specific sentences>", '
    '"improve": ["<phrase>", "..."]}.'
)

WRITTEN_SCORER_SYSTEM = (
    "You are a rigorous management-consulting assessor evaluating ONE written answer. "
    "Analyse only what the candidate actually wrote — do not invent content. Rate four "
    "dimensions 0-100: depth (how fully developed and reasoned), structure (clear logical "
    "flow / situation-action-result), specificity (concrete examples, numbers, named "
    "actions), and relevance (to the competency and the question). If key points are "
    "provided, decide which are genuinely addressed (covered) and which are not (missing), "
    "using the exact point strings given. If the answer is empty, says nothing of substance, "
    "is off-topic, or does not actually address the question, say so plainly and score it "
    "near zero with no covered points. Give an overall score 0-100 that reflects answer "
    "quality, and feedback that is specific to THIS answer: name what the candidate said, "
    "what was strong, and the most valuable improvement. Never use generic or repeated "
    "wording across answers. Also give 'improve': 2-4 short, specific bullet phrases naming "
    "what THIS candidate should do to improve; if there is no real answer, list the full set "
    "of things a strong answer would need. Reply with ONLY JSON: "
    '{"score": int, "depth": int, "structure": int, "specificity": int, "relevance": int, '
    '"covered": [..exact point strings..], "missing": [..exact point strings..], '
    '"feedback": "<2-3 specific sentences>", '
    '"improve": ["<phrase>", "..."], "theme": "<short phrase from their answer>"}.'
)


def _context_line(assessment_name, competency, resume_skills):
    line = (f"Assessment: {assessment_name}. Competency under assessment: "
            f"{competency_name(competency)}.")
    if resume_skills:
        line += " Candidate's resume skills: " + ", ".join(resume_skills[:8]) + "."
    return line


def _level_line(difficulty):
    """Tell the AI which level to pitch the next question at."""
    if difficulty is None:
        return ""
    return (f" Pitch this question at a {difficulty_label(difficulty).upper()} "
            f"level (difficulty {int(difficulty)} of 5).")


def _history_messages(items):
    msgs = []
    for it in items:
        if it.prompt:
            msgs.append({"role": "assistant", "content": it.prompt})
        if it.answer_text:
            msgs.append({"role": "user", "content": it.answer_text})
    return msgs


def _last_answer(items):
    """The candidate's most recent answer text (trimmed), so the follow-up can
    quote and build on exactly what they just said."""
    for it in reversed(items):
        if it.answer_text and not _is_blank(it.answer_text):
            return it.answer_text.strip()[:1200]
    return ""


def _clean_question(text):
    text = (text or "").strip().strip('"').strip()
    for line in text.splitlines():
        line = line.strip().lstrip("-•*0123456789. ").strip()
        if line:
            return line[:400]
    return text[:400]


def _is_blank(answer):
    """True when there is effectively no answer to analyse."""
    text = (answer or "").strip()
    if not text:
        return True
    return text.lower().startswith("(no answer")


# ===========================================================================
# AI INTERVIEW — question generation & scoring
# ===========================================================================
def first_question(competency, assessment_name, resume_skills=None, difficulty=None):
    provider, api_key, model = resolve_llm(current_app.config)
    if api_key:
        ctx = _context_line(assessment_name, competency, resume_skills)
        prompt = (ctx + _level_line(difficulty)
                  + " Ask the candidate your FIRST interview question for this "
                  "competency. Return only the question.")
        text, err = chat(INTERVIEWER_SYSTEM, [{"role": "user", "content": prompt}],
                         provider=provider, api_key=api_key, model=model,
                         max_tokens=120, temperature=0.6)
        if text:
            return _clean_question(text), True
        current_app.logger.warning("Interview first_question fell back: %s", err)
    return _fallback_first(competency, resume_skills), False


def next_question(history_items, competency, assessment_name, resume_skills=None,
                  difficulty=None):
    provider, api_key, model = resolve_llm(current_app.config)
    if api_key and history_items:
        ctx = _context_line(assessment_name, competency, resume_skills)
        last = _last_answer(history_items)
        msgs = [{"role": "user", "content": ctx + " Begin the interview."}]
        msgs += _history_messages(history_items)
        msgs.append({"role": "user",
                     "content": "Read my most recent answer carefully: \"" + last + "\". "
                                "Reference something specific I actually said and ask your "
                                "next question as a direct follow-up that builds on it."
                                + _level_line(difficulty) + " Return only the question."})
        text, err = chat(INTERVIEWER_SYSTEM, msgs, provider=provider, api_key=api_key,
                         model=model, max_tokens=120, temperature=0.6)
        if text:
            return _clean_question(text), True
        current_app.logger.warning("Interview next_question fell back: %s", err)
    return _fallback_followup(history_items, competency), False


def score_answer(question, answer, competency):
    """Score one interview answer. Returns
    (score 0-100, feedback, detail dict, live_bool) where detail carries the
    AI's model answer and the areas to improve."""
    # Explicit no-answer detection — the AI recognises a missing answer.
    if _is_blank(answer):
        return (0.0, "No answer was provided for this question.",
                {"improve": _fallback_improve_interview(competency, all_areas=True)},
                False)

    provider, api_key, model = resolve_llm(current_app.config)
    if api_key:
        user = (f"Competency: {competency_name(competency)}\n"
                f"Question: {question}\nCandidate answer: {answer}\n"
                "Score it now as JSON.")
        text, err = chat(SCORER_SYSTEM, [{"role": "user", "content": user}],
                         provider=provider, api_key=api_key, model=model,
                         max_tokens=700, temperature=0.2)
        data = extract_json(text) if text else None
        if data and "score" in data:
            try:
                score = max(0, min(100, int(round(float(data["score"])))))
            except (TypeError, ValueError):
                score = None
            if score is not None:
                fb = str(data.get("feedback") or "").strip() or \
                    "Scored by the AI interviewer."
                detail = {"improve": _clean_list(data.get("improve"))
                          or _fallback_improve_interview(competency)}
                return float(score), fb, detail, True
        current_app.logger.warning("Interview score fell back: %s", err)

    score, fb = evaluate_interview_answer(question, answer, competency)
    detail = {"improve": _fallback_improve_interview(competency)}
    return score, fb, detail, False


# ===========================================================================
# WRITTEN PHASE — follow-up generation & in-depth scoring
# ===========================================================================
def written_followup(history_items, competency, assessment_name, resume_skills=None,
                     difficulty=None):
    """Generate the next WRITTEN question as a follow-up to the previous answer
    (LLM), at a target difficulty level; fall back to a templated follow-up
    anchored on the last answer."""
    provider, api_key, model = resolve_llm(current_app.config)
    if api_key and history_items:
        ctx = _context_line(assessment_name, competency, resume_skills)
        last = _last_answer(history_items)
        msgs = [{"role": "user", "content": ctx + " The written assessment has begun."}]
        msgs += _history_messages(history_items)
        msgs.append({"role": "user",
                     "content": "Read my most recent answer carefully: \"" + last + "\". "
                                "Reference something specific I actually wrote and ask the "
                                "next written question as a direct follow-up that builds on it."
                                + _level_line(difficulty) + " Return only the question."})
        text, err = chat(WRITTEN_FOLLOWUP_SYSTEM, msgs, provider=provider, api_key=api_key,
                         model=model, max_tokens=130, temperature=0.6)
        if text:
            return _clean_question(text), True
        current_app.logger.warning("Written follow-up fell back: %s", err)
    return _fallback_followup(history_items, competency), False


def score_written(question, answer, competency, model_points=None):
    """Analyse a written answer in depth. Returns a dict with score, breakdown,
    covered/missing points, theme, feedback, and improve (areas to improve).
    Uses the LLM when available, else the transparent rule-based evaluator."""
    model_points = model_points or []
    # Explicit no-answer detection — the AI recognises a missing answer.
    if _is_blank(answer):
        return {"score": 0.0, "wc": 0, "sentences": 0, "covered": [],
                "missing": list(model_points), "theme": None, "breakdown": [],
                "improve": _fallback_improve_written([], model_points, competency, all_areas=True),
                "feedback": "No answer was provided for this question."}
    text = (answer or "").strip()
    wc = len(re.findall(r"[a-zA-Z%]+", text.lower()))
    sentences = len([s for s in re.split(r"[.!?]+", text) if s.strip()])

    provider, api_key, model = resolve_llm(current_app.config)
    if api_key and wc >= 3:
        pts = ("\nKey points a strong answer should cover (use these exact strings for "
               "covered/missing): " + " | ".join(model_points)) if model_points else ""
        user = (f"Competency: {competency_name(competency)}\nQuestion: {question}\n"
                f"Candidate answer: {answer}{pts}\nEvaluate it now as JSON.")
        resp, err = chat(WRITTEN_SCORER_SYSTEM, [{"role": "user", "content": user}],
                         provider=provider, api_key=api_key, model=model,
                         max_tokens=1100, temperature=0.2)
        data = extract_json(resp) if resp else None
        built = _build_written_detail(data, model_points, wc, sentences, competency) \
            if data else None
        if built:
            return built
        current_app.logger.warning("Written scoring fell back: %s", err)

    # Fallback: transparent rule-based evaluation, plus areas to improve.
    result = evaluate_written_answer(question, answer, competency, model_points)
    result["improve"] = _fallback_improve_written(
        result.get("missing") or [], model_points, competency)
    return result


def _build_written_detail(data, model_points, wc, sentences, competency):
    """Shape the LLM JSON into the detail dict the report/engine expect."""
    try:
        score = max(0, min(100, int(round(float(data["score"])))))
    except (KeyError, TypeError, ValueError):
        return None

    def dim(key):
        try:
            return max(0, min(100, int(round(float(data.get(key, 0))))))
        except (TypeError, ValueError):
            return 0

    has_points = bool(model_points)
    if has_points:
        weights = [("Depth & development", "depth", 22),
                   ("Structure & reasoning", "structure", 18),
                   ("Specificity & outcomes", "specificity", 18),
                   ("Competency relevance", "relevance", 12)]
    else:
        weights = [("Depth & development", "depth", 30),
                   ("Structure & reasoning", "structure", 25),
                   ("Specificity & outcomes", "specificity", 25),
                   ("Competency relevance", "relevance", 20)]
    breakdown = [{"label": label, "score": round(dim(key) / 100 * w), "max": w,
                  "note": "AI-assessed from your answer."} for (label, key, w) in weights]

    covered, missing = [], []
    if has_points:
        want = set(model_points)
        covered = [p for p in (data.get("covered") or []) if p in want]
        missing = [p for p in model_points if p not in covered]
        cov = round(len(covered) / len(model_points) * 30) if model_points else 0
        breakdown.append({"label": "Key-point coverage", "score": cov, "max": 30,
                          "note": "%d of %d key points addressed." % (len(covered), len(model_points))})

    feedback = str(data.get("feedback") or "").strip()
    if not feedback:
        return None
    theme = str(data.get("theme") or "").strip() or None
    if not theme:
        theme = covered[0] if covered else None

    improve = _clean_list(data.get("improve")) \
        or _fallback_improve_written(missing, model_points, competency)

    return {"score": float(score), "wc": wc, "sentences": sentences,
            "covered": covered, "missing": missing, "theme": theme,
            "breakdown": breakdown, "feedback": feedback, "improve": improve}


def _clean_list(value, limit=5):
    """Normalise an LLM 'improve' field into a short list of phrases."""
    if not value:
        return []
    if isinstance(value, str):
        parts = re.split(r"[\n;•]+", value)
    elif isinstance(value, list):
        parts = [str(v) for v in value]
    else:
        return []
    out = []
    for p in parts:
        p = p.strip().lstrip("-*0123456789. ").strip()
        if p and p not in out:
            out.append(p[:160])
    return out[:limit]


# ===========================================================================
# Heuristic fallbacks (shared) — used when no API key is set or a call fails.
# ===========================================================================
def _fallback_first(competency, resume_skills):
    if resume_skills:
        skill = random.choice(resume_skills[:6])
        return random.choice(RESUME_INTERVIEW_TEMPLATES).format(skill=skill)
    pool = INTERVIEW_COMPETENCY_PROMPTS.get(competency) or \
        INTERVIEW_COMPETENCY_PROMPTS["problem_solving"]
    return random.choice(pool)


def _fallback_followup(history_items, competency):
    last = history_items[-1] if history_items else None
    answer = (last.answer_text if last else "") or ""
    if answer.strip().lower().startswith("(no answer"):
        answer = ""  # treat a missing answer as no content to build on
    words = [w for w in re.findall(r"[a-z]{5,}", answer.lower()) if w not in _STOPWORDS]
    if words:
        theme = max(set(words), key=words.count)
        templates = [
            f"You mentioned {theme} — walk me through exactly what you did and what resulted.",
            f"You raised {theme}. What was the measurable impact, and what would you do differently?",
            f"On {theme}: what was the hardest trade-off, and how did you decide?",
        ]
        return random.choice(templates)
    pool = INTERVIEW_COMPETENCY_PROMPTS.get(competency) or \
        INTERVIEW_COMPETENCY_PROMPTS["problem_solving"]
    return random.choice(pool)


def _fallback_improve_written(missing, model_points, competency, all_areas=False):
    """Areas to improve. For a missing/blank answer, return the full set of
    things a strong answer should cover; otherwise the points not addressed."""
    if all_areas or not any([missing]):
        base = list(model_points) if model_points else []
    else:
        base = list(missing)
    improve = ["Address: " + p for p in base]
    improve += DEVELOPMENT_LIBRARY.get(competency, [])[:2]
    # De-duplicate while preserving order.
    out = []
    for i in improve:
        if i not in out:
            out.append(i)
    return out[:5] or ["Give a fuller, more structured and specific answer."]


def _fallback_improve_interview(competency, all_areas=False):
    tips = list(DEVELOPMENT_LIBRARY.get(competency, []))
    extra = ["Structure the answer as situation → action → result.",
             "Give a specific example and quantify the impact."]
    out = (extra + tips) if all_areas else (tips[:2] + extra[:1])
    seen = []
    for t in out:
        if t not in seen:
            seen.append(t)
    return seen[:5] or ["Give a fuller, more structured and specific answer."]
