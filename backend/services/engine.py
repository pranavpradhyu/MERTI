"""Adaptive assessment engine  —  the "assessment runner" (BACKEND).

Plain English: this file runs an assessment from start to finish — it picks the
next question, hands each answer to the AI to mark, tracks how the candidate is
doing, spreads questions across easy / medium / difficult levels, and builds the
final analysis report.

Technical detail:

Phase 1 — adaptive WRITTEN answers: the candidate types an open answer; the AI
scores it (score_written), the engine updates an ability estimate (Rasch-style
theta), and the NEXT question is generated from the candidate's PREVIOUS answer
at a planned difficulty level — probing strong, on-topic answers more deeply and
moving thinner answers on to a new area.

Phase 2 — AI interview (camera + mic): the same question-from-last-answer and
AI-scoring loop, with spoken answers transcribed in the browser.

Difficulty: every question carries a 1-5 difficulty that maps to Easy (1-2),
Medium (3) or Difficult (4-5); the engine deliberately spreads these across each
phase (see _planned_difficulty / _level_difficulty) so the candidate always sees
a range of levels, nudged by how well they are doing.
"""
import json
import math
import random
from datetime import datetime, timedelta

from database.models import db, Question, AssessmentSession, SessionItem, Report
from content.bank import ASSESSMENT_TYPES, DEVELOPMENT_LIBRARY, competency_name
from ai import interviewer as interview_ai
from backend.services.settings import cfg

LEARN_RATE = 1.0
THETA_MIN, THETA_MAX = -3.0, 3.0


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _theta_to_difficulty(theta):
    return int(_clamp(round(theta + 3), 1, 5))


def _prob_correct(theta, difficulty):
    return 1.0 / (1.0 + math.exp(-(theta - (difficulty - 3))))


def _planned_difficulty(index, total):
    """Easy → medium → difficult ladder across the phase, so the candidate
    always sees a spread of levels. index is 0-based; total is how many
    questions the phase asks. For 6 questions this is [1,2,3,3,4,5]."""
    if total <= 1:
        return 3
    return int(_clamp(round(1 + index * 4 / (total - 1)), 1, 5))


def _level_difficulty(session, index, total):
    """The planned easy/medium/difficult level for this position, nudged by at
    most one step from the adaptive ability estimate. This keeps a visible
    spread of difficulty while still responding to how the candidate is doing."""
    planned = _planned_difficulty(index, total)
    nudge = 1 if session.ability > 0.8 else (-1 if session.ability < -0.8 else 0)
    return int(_clamp(planned + nudge, 1, 5))


# ---------------------------------------------------------------------------
# Session lifecycle
# ---------------------------------------------------------------------------
def start_session(user, type_key):
    if type_key not in ASSESSMENT_TYPES:
        raise ValueError("Unknown assessment type.")
    attempt = (AssessmentSession.query
               .filter_by(user_id=user.id, type_key=type_key).count()) + 1
    limit = cfg("ASSESSMENT_TIME_LIMIT")
    s = AssessmentSession(
        user_id=user.id, type_key=type_key, attempt=attempt, phase="written",
        ability=0.0, deadline=datetime.utcnow() + timedelta(seconds=limit),
    )
    db.session.add(s)
    db.session.commit()
    # Start on an EASY question (first position of the easy→difficult ladder).
    first_target = _planned_difficulty(0, cfg("WRITTEN_QUESTIONS"))
    _attach_base_written(s, _pick_competency(s), target=first_target)
    return s


def _used_question_ids(session):
    return {it.question_id for it in session.written_items if it.question_id}


def _pick_competency(session):
    comps = ASSESSMENT_TYPES[session.type_key]["competencies"]
    counts = {c: 0 for c in comps}
    for it in session.written_items:
        if it.competency in counts:
            counts[it.competency] += 1
    fewest = min(counts.values())
    return random.choice([c for c, n in counts.items() if n == fewest])


def _select_question(session, competency, target=None):
    """A written prompt for this competency closest to the target difficulty."""
    used = _used_question_ids(session) or {-1}
    if target is None:
        target = _theta_to_difficulty(session.ability)
    pool = Question.query.filter(Question.competency == competency,
                                 ~Question.id.in_(used)).all()
    if not pool:
        return None
    best = min(abs(q.difficulty - target) for q in pool)
    return random.choice([q for q in pool if abs(q.difficulty - target) == best])


def _attach_base_written(session, competency, target=None):
    """Attach a fresh base prompt from the bank (not built on a prior answer).
    `target` lets the caller aim for a particular easy/medium/difficult level —
    the first question starts easy so the candidate eases in."""
    q = _select_question(session, competency, target)
    if q is None:                      # bank exhausted for this competency
        comps = ASSESSMENT_TYPES[session.type_key]["competencies"]
        for c in comps:
            q = _select_question(session, c, target)
            if q:
                competency = c
                break
    if q is None:
        return None
    item = SessionItem(
        session_id=session.id, kind="written", question_id=q.id,
        competency=q.competency, order=len(session.items) + 1,
        difficulty=q.difficulty, prompt=q.text, is_followup=False,
        asked_at=datetime.utcnow())
    db.session.add(item)
    db.session.commit()
    return item


def _attach_followup(session, prev):
    """Build the NEXT written question as a follow-up to the candidate's
    PREVIOUS answer — generated by the LLM at a planned easy/medium/difficult
    level, with a templated fallback."""
    total = cfg("WRITTEN_QUESTIONS")
    index = len(session.written_items)          # 0-based position of the new question
    target = _level_difficulty(session, index, total)
    meta = ASSESSMENT_TYPES[session.type_key]
    resume = session.user.resume_skills if meta.get("resume") else None
    answered = [it for it in session.written_items if it.answer_text is not None]
    text, _live = interview_ai.written_followup(
        answered, prev.competency, meta["name"], resume, difficulty=target)
    item = SessionItem(
        session_id=session.id, kind="written", question_id=None,
        competency=prev.competency, order=len(session.items) + 1,
        difficulty=target, prompt=text, is_followup=True,
        asked_at=datetime.utcnow())
    db.session.add(item)
    db.session.commit()
    return item


def current_written(session):
    for it in session.written_items:
        if it.answer_text is None:
            return it
    return None


def current_interview(session):
    for it in session.interview_items:
        if it.answer_text is None:
            return it
    return None


def answer_written(session, answer_text):
    item = current_written(session)
    if item is None:
        return
    points = item.question.model_points if item.question else []
    # The LLM analyses the answer in depth and scores it; falls back to the
    # transparent rule-based evaluator when no API key is set or a call fails.
    result = interview_ai.score_written(item.prompt, answer_text, item.competency, points)

    item.answer_text = (answer_text or "").strip() or "(no answer submitted)"
    item.ai_score = result["score"]
    item.ai_feedback = result["feedback"]
    item.ai_detail_json = json.dumps({
        "breakdown": result.get("breakdown", []),
        "covered": result.get("covered", []),
        "missing": result.get("missing", []),
        "improve": result.get("improve", []),          # areas to improve for this answer
        "wc": result.get("wc", 0), "sentences": result.get("sentences", 0)})
    item.detected_theme = result["theme"]

    # Adaptive ability update: treat the answer quality (0-1) as the observed
    # outcome against the expected probability at this difficulty.
    observed = result["score"] / 100.0
    expected = _prob_correct(session.ability, item.difficulty)
    session.ability = _clamp(session.ability + LEARN_RATE * (observed - expected),
                             THETA_MIN, THETA_MAX)
    item.ability_after = session.ability
    db.session.commit()

    answered = sum(1 for it in session.written_items if it.answer_text is not None)
    if answered >= cfg("WRITTEN_QUESTIONS"):
        if cfg("INTERVIEW_ENABLED"):
            _begin_interview(session)
        else:
            _finalise(session)
        return
    _next_written(session, item)


def _next_written(session, prev):
    """Every next written question is a follow-up built on the candidate's
    previous answer (LLM-generated, templated fallback)."""
    if _attach_followup(session, prev):
        return
    # Safety net: if a follow-up could not be created, fall back to a base prompt.
    if _attach_base_written(session, _pick_competency(session)) is None:
        # Nothing left to ask — wrap up early.
        if cfg("INTERVIEW_ENABLED"):
            _begin_interview(session)
        else:
            _finalise(session)


# ---------------------------------------------------------------------------
# AI interview phase
# ---------------------------------------------------------------------------
def _interview_competency(session):
    """Focus the AI interview on the candidate's weakest written competency
    (so the follow-up chain digs into a real development area); fall back to
    the assessment type's first competency."""
    written = _written_competency_scores(session)
    comps = ASSESSMENT_TYPES[session.type_key]["competencies"]
    scored = [(written.get(c, 999), c) for c in comps]
    scored.sort()
    return scored[0][1] if scored else comps[0]


def _begin_interview(session):
    """Start the AI interview: generate ONLY the first question. Each later
    question is generated as a follow-up once the previous answer is in."""
    session.phase = "interview"
    comp = _interview_competency(session)
    meta = ASSESSMENT_TYPES[session.type_key]
    resume = session.user.resume_skills if meta.get("resume") else None
    total = cfg("INTERVIEW_QUESTIONS")
    target = _level_difficulty(session, 0, total)
    text, _live = interview_ai.first_question(comp, meta["name"], resume, difficulty=target)
    db.session.add(SessionItem(
        session_id=session.id, kind="interview", competency=comp,
        order=len(session.items) + 1, prompt=text,
        difficulty=target, asked_at=datetime.utcnow()))
    db.session.commit()


def record_interview_answer(session, transcript, recording_filename):
    """Score the current interview answer, then either generate the next
    follow-up question (built on this answer) or finalise the assessment."""
    item = current_interview(session)
    if item is None:
        return False
    score, feedback, detail, _live = interview_ai.score_answer(
        item.prompt, transcript, item.competency)
    item.answer_text = transcript or "(no answer captured)"
    item.recording = recording_filename
    item.ai_score = score
    item.ai_feedback = feedback
    item.ai_detail_json = json.dumps({
        "improve": detail.get("improve", [])})          # areas to improve for this answer
    db.session.commit()

    answered = sum(1 for it in session.interview_items if it.answer_text is not None)
    total = cfg("INTERVIEW_QUESTIONS")
    if answered >= total:
        _finalise(session)
        return True

    # Build the NEXT question as a follow-up to everything answered so far,
    # at the next planned easy/medium/difficult level.
    meta = ASSESSMENT_TYPES[session.type_key]
    resume = session.user.resume_skills if meta.get("resume") else None
    answered_items = [it for it in session.interview_items
                      if it.answer_text is not None]
    target = _level_difficulty(session, len(session.interview_items), total)
    text, _live = interview_ai.next_question(
        answered_items, item.competency, meta["name"], resume, difficulty=target)
    db.session.add(SessionItem(
        session_id=session.id, kind="interview", competency=item.competency,
        order=len(session.items) + 1, prompt=text, is_followup=True,
        difficulty=target, asked_at=datetime.utcnow()))
    db.session.commit()
    return False


def skip_interview(session):
    """Bypass the AI interview: score from what has been answered and report."""
    if session.status != "in_progress":
        return
    for it in list(session.interview_items):
        if it.answer_text is None:
            db.session.delete(it)
    db.session.commit()
    _finalise(session)


def abandon_session(session):
    if session.status == "in_progress":
        session.status = "abandoned"
        session.finished_at = datetime.utcnow()
        db.session.commit()


def check_deadline(session):
    """Finalise automatically if the overall time limit has elapsed."""
    if (session.status == "in_progress" and session.deadline
            and datetime.utcnow() > session.deadline):
        if sum(1 for it in session.items if it.answered) > 0:
            _finalise(session)
        else:
            session.status = "abandoned"
            session.finished_at = datetime.utcnow()
            db.session.commit()
        return True
    return False


def remaining_seconds(session):
    if not session.deadline:
        return None
    delta = (session.deadline - datetime.utcnow()).total_seconds()
    return max(0, int(delta))


# ---------------------------------------------------------------------------
# Scoring & report synthesis
# ---------------------------------------------------------------------------
def _written_competency_scores(session):
    """Difficulty-weighted mean of answer quality per competency."""
    buckets = {}
    for it in session.written_items:
        if it.answer_text is None or it.ai_score is None:
            continue
        got, total = buckets.get(it.competency, (0.0, 0.0))
        total += it.difficulty
        got += it.ai_score * it.difficulty
        buckets[it.competency] = (got, total)
    return {c: round(g / t) for c, (g, t) in buckets.items() if t}


def _interview_competency_scores(session):
    buckets = {}
    for it in session.interview_items:
        if it.ai_score is None:
            continue
        buckets.setdefault(it.competency, []).append(it.ai_score)
    return {c: round(sum(v) / len(v)) for c, v in buckets.items() if v}


def _level(score):
    if score >= 80: return "Advanced"
    if score >= 65: return "Proficient"
    if score >= 45: return "Developing"
    return "Foundational"


def _finalise(session):
    session.status = "completed"
    session.finished_at = datetime.utcnow()

    written = _written_competency_scores(session)
    interview = _interview_competency_scores(session)

    comps = set(written) | set(interview)
    skill_scores = {}
    for c in comps:
        if c in written and c in interview:
            skill_scores[c] = round(written[c] * 0.6 + interview[c] * 0.4)
        elif c in written:
            skill_scores[c] = written[c]
        else:
            skill_scores[c] = interview[c]

    overall = round(sum(skill_scores.values()) / len(skill_scores)) if skill_scores else 0
    written_overall = round(sum(written.values()) / len(written)) if written else 0
    iv_overall = round(sum(interview.values()) / len(interview)) if interview else None
    session.score = overall

    # Did the candidate give any real answer at all? (A blank/placeholder
    # answer scores 0.) If not, EVERY competency is an area to improve.
    any_real_answer = any((it.ai_score or 0) > 0 for it in session.items if it.answered)
    all_comps = ASSESSMENT_TYPES[session.type_key]["competencies"]

    strengths = sorted([c for c, v in skill_scores.items() if v >= 70],
                       key=lambda c: -skill_scores[c])
    if any_real_answer:
        weaknesses = sorted([c for c, v in skill_scores.items() if v < 50],
                            key=lambda c: skill_scores[c])
    else:
        # No real answer was given — surface all areas to improve.
        weaknesses = list(all_comps)

    recommendations = []
    targets = weaknesses or [c for c, _ in sorted(skill_scores.items(),
                                                  key=lambda kv: kv[1])[:2]]
    for c in targets:
        recommendations.append({"area": competency_name(c), "key": c,
                                "score": skill_scores.get(c, 0),
                                "advice": DEVELOPMENT_LIBRARY.get(c, [])})

    summary = _narrative(session, overall, written_overall, iv_overall, strengths, weaknesses)

    db.session.add(Report(
        session_id=session.id, user_id=session.user_id, overall_score=overall,
        mcq_score=written_overall, interview_score=iv_overall, level=_level(overall),
        skill_scores_json=json.dumps(skill_scores),
        strengths_json=json.dumps([competency_name(c) for c in strengths]),
        weaknesses_json=json.dumps([competency_name(c) for c in weaknesses]),
        recommendations_json=json.dumps(recommendations), summary=summary))
    db.session.commit()


def _narrative(session, overall, written_overall, iv_overall, strengths, weaknesses):
    type_name = ASSESSMENT_TYPES[session.type_key]["name"]
    wc = sum(1 for it in session.written_items if it.answer_text is not None)
    iv = sum(1 for it in session.interview_items if it.ai_score is not None)
    parts = [
        f"On the {type_name} assessment (attempt {session.attempt}), "
        f"{session.user.first_name} completed {wc} adaptive written question(s) "
        + (f"and {iv} AI-interview question(s)" if iv else "and skipped the AI interview")
        + f", for an overall capability score of {overall}/100 ({_level(overall)}). "
        + f"Written-answer score {written_overall}/100"
        + (f"; AI-interview score {iv_overall}/100." if iv else " (interview not included).")]
    if strengths:
        parts.append("Strengths: " + ", ".join(competency_name(c) for c in strengths) + ".")
    if weaknesses:
        parts.append("Priority development areas: "
                     + ", ".join(competency_name(c) for c in weaknesses) + ".")
    parts.append("Each written question was chosen from the previous answer — stronger answers "
                 "were probed further — and responses were scored for structure, specificity, "
                 "relevance and coverage of the key points a strong answer should address.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# AI next-assessment suggestions
# ---------------------------------------------------------------------------
def suggest_assessments(user):
    latest = (Report.query.filter_by(user_id=user.id)
              .order_by(Report.created_at.desc()).first())
    suggestions = []

    if latest:
        weak = {c: s for c, s in latest.skill_scores.items() if s < 65}
        for key, meta in ASSESSMENT_TYPES.items():
            hit = [c for c in meta["competencies"] if c in weak]
            if hit:
                suggestions.append({
                    "key": key, "name": meta["name"],
                    "reason": "Targets your lower-scoring areas: "
                              + ", ".join(competency_name(c) for c in hit),
                    "priority": min(weak[c] for c in hit)})
        suggestions.sort(key=lambda s: s["priority"])

    if user.resume_skills and not any(s["key"] == "resume_based" for s in suggestions):
        suggestions.insert(0, {
            "key": "resume_based", "name": ASSESSMENT_TYPES["resume_based"]["name"],
            "reason": "Personalised to the skills detected on your resume.",
            "priority": -1})
    return suggestions[:3]
