"""AI interviewer (BACKEND).

Runs the adaptive AI interview using a live LLM (Groq by default). The model:

  * asks the FIRST question for a competency, tailored to the assessment and
    (for the resume-based assessment) the candidate's detected skills, and
  * reads the full conversation so far and asks each NEXT question as a genuine
    FOLLOW-UP to the candidate's previous answer, and
  * scores each answer 0-100 with short feedback.

If no API key is configured, or any call fails, it falls back to a transparent
rule-based heuristic (content.py prompt banks + ai_assist scoring), so the
interview still runs end-to-end without an API key.
"""
import random

from flask import current_app

from ai.llm import resolve_llm, chat, extract_json
from content.bank import (competency_name, INTERVIEW_COMPETENCY_PROMPTS,
                     RESUME_INTERVIEW_TEMPLATES)
from ai.scoring import evaluate_interview_answer

INTERVIEWER_SYSTEM = (
    "You are a senior management-consulting interviewer conducting a live, adaptive "
    "competency interview. You ask ONE question at a time. Every question after the "
    "first MUST be a genuine follow-up to what the candidate just said — probe their "
    "specific example, ask for the result/impact, challenge an assumption, or dig into a "
    "gap. Keep questions to one or two sentences, spoken plainly (no markdown, no lists). "
    "Stay on the stated competency unless the candidate's answer opens a stronger thread. "
    "Never answer for the candidate and never give feedback inside a question."
)

SCORER_SYSTEM = (
    "You are scoring a management-consulting interview answer. Judge it on structure "
    "(situation-action-result), specificity and concrete examples, measurable outcomes, "
    "and relevance to the competency. Reply with ONLY a JSON object: "
    '{"score": <integer 0-100>, "feedback": "<one or two sentences of specific, '
    'constructive feedback>"}. No other text.'
)


def _context_line(assessment_name, competency, resume_skills):
    line = (f"Assessment: {assessment_name}. Competency under assessment: "
            f"{competency_name(competency)}.")
    if resume_skills:
        line += " Candidate's resume skills: " + ", ".join(resume_skills[:8]) + "."
    return line


def _history_messages(items):
    """Turn answered interview SessionItems into chat messages."""
    msgs = []
    for it in items:
        if it.prompt:
            msgs.append({"role": "assistant", "content": it.prompt})
        if it.answer_text:
            msgs.append({"role": "user", "content": it.answer_text})
    return msgs


# ---------------------------------------------------------------------------
# Question generation
# ---------------------------------------------------------------------------
def first_question(competency, assessment_name, resume_skills=None):
    """The opening interview question for a competency (LLM, else template)."""
    provider, api_key, model = resolve_llm(current_app.config)
    if api_key:
        ctx = _context_line(assessment_name, competency, resume_skills)
        prompt = (ctx + " Ask the candidate your FIRST interview question for this "
                  "competency. Return only the question.")
        text, err = chat(INTERVIEWER_SYSTEM, [{"role": "user", "content": prompt}],
                         provider=provider, api_key=api_key, model=model,
                         max_tokens=120, temperature=0.6)
        if text:
            return _clean_question(text), True
        current_app.logger.warning("Interview first_question fell back: %s", err)
    return _fallback_first(competency, resume_skills), False


def next_question(history_items, competency, assessment_name, resume_skills=None):
    """A follow-up built on the candidate's PREVIOUS answer (LLM, else template)."""
    provider, api_key, model = resolve_llm(current_app.config)
    if api_key and history_items:
        ctx = _context_line(assessment_name, competency, resume_skills)
        msgs = [{"role": "user", "content": ctx + " Begin the interview."}]
        msgs += _history_messages(history_items)
        msgs.append({"role": "user",
                     "content": "Ask your next question as a direct follow-up to my last "
                                "answer. Return only the question."})
        text, err = chat(INTERVIEWER_SYSTEM, msgs, provider=provider, api_key=api_key,
                         model=model, max_tokens=120, temperature=0.6)
        if text:
            return _clean_question(text), True
        current_app.logger.warning("Interview next_question fell back: %s", err)
    # Fallback: a templated follow-up on the previous answer's theme.
    return _fallback_followup(history_items, competency), False


def score_answer(question, answer, competency):
    """Score an interview answer 0-100 with feedback (LLM, else heuristic)."""
    provider, api_key, model = resolve_llm(current_app.config)
    if api_key and (answer or "").strip():
        user = (f"Competency: {competency_name(competency)}\n"
                f"Question: {question}\nCandidate answer: {answer}\n"
                "Score it now as JSON.")
        text, err = chat(SCORER_SYSTEM, [{"role": "user", "content": user}],
                         provider=provider, api_key=api_key, model=model,
                         max_tokens=200, temperature=0.2)
        data = extract_json(text) if text else None
        if data and "score" in data:
            try:
                score = max(0, min(100, int(round(float(data["score"])))))
            except (TypeError, ValueError):
                score = None
            if score is not None:
                fb = str(data.get("feedback") or "").strip() or \
                    "Scored by the AI interviewer."
                return float(score), fb, True
        current_app.logger.warning("Interview score fell back: %s", err)
    score, fb = evaluate_interview_answer(question, answer, competency)
    return score, fb, False


# ---------------------------------------------------------------------------
# Heuristic fallbacks (no API key / API failure)
# ---------------------------------------------------------------------------
def _clean_question(text):
    text = text.strip().strip('"').strip()
    # If the model returned several lines, keep the first non-empty question.
    for line in text.splitlines():
        line = line.strip().lstrip("-•*0123456789. ").strip()
        if line:
            return line[:400]
    return text[:400]


def _fallback_first(competency, resume_skills):
    if resume_skills:
        skill = random.choice(resume_skills[:6])
        return random.choice(RESUME_INTERVIEW_TEMPLATES).format(skill=skill)
    pool = INTERVIEW_COMPETENCY_PROMPTS.get(competency) or \
        INTERVIEW_COMPETENCY_PROMPTS["problem_solving"]
    return random.choice(pool)


def _fallback_followup(history_items, competency):
    """Template follow-up anchored to a salient word in the last answer."""
    last = history_items[-1] if history_items else None
    answer = (last.answer_text if last else "") or ""
    import re
    from ai.scoring import _STOPWORDS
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
