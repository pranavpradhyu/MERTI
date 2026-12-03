"""Assessment flow: instructions → single-page runner (adaptive written phase →
AI interview, all in one page so it stays fullscreen) → report."""
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, abort, Response, jsonify)

from database.models import AssessmentSession, Review, LearningTask
from content.bank import ASSESSMENT_TYPES, COMPETENCIES, competency_name
from backend.services.engine import (start_session, current_written, current_interview, answer_written,
                    record_interview_answer, abandon_session, skip_interview, check_deadline,
                    remaining_seconds, suggest_assessments)
from backend.security import login_required, roles_required, current_user, save_recording
from backend.services.settings import cfg

assess_bp = Blueprint("assess", __name__)


def _owned_or_404(sid):
    s = AssessmentSession.query.get_or_404(sid)
    if s.user_id != current_user().id:
        abort(403)
    return s


# ---------------------------------------------------------------------------
# 1. Instructions page (shown before an assessment starts)
# ---------------------------------------------------------------------------
@assess_bp.route("/assessment/instructions/<type_key>")
@roles_required("candidate")
def instructions(type_key):
    if type_key not in ASSESSMENT_TYPES:
        abort(404)
    meta = ASSESSMENT_TYPES[type_key]
    needs_resume = meta.get("resume") and not current_user().resume_skills
    return render_template(
        "assessment/instructions.html", type_key=type_key, meta=meta,
        competencies=COMPETENCIES, needs_resume=needs_resume,
        written_q=cfg("WRITTEN_QUESTIONS"), written_time=cfg("WRITTEN_QUESTION_TIME"),
        interview_enabled=cfg("INTERVIEW_ENABLED"),
        interview_q=cfg("INTERVIEW_QUESTIONS"), interview_time=cfg("INTERVIEW_QUESTION_TIME"),
        overall=cfg("ASSESSMENT_TIME_LIMIT"))


@assess_bp.route("/assessment/start/<type_key>", methods=["POST"])
@roles_required("candidate")
def start(type_key):
    if type_key not in ASSESSMENT_TYPES:
        abort(404)
    if ASSESSMENT_TYPES[type_key].get("resume") and not current_user().resume_skills:
        flash("Upload and analyse your resume first to take the personalised assessment.",
              "warning")
        return redirect(url_for("main.resume_skills"))
    s = start_session(current_user(), type_key)
    return redirect(url_for("assess.take", sid=s.id))


# ---------------------------------------------------------------------------
# 2. Single-page assessment runner (written + interview, no page navigation
#    between questions so the test stays fullscreen until it is over)
# ---------------------------------------------------------------------------
def _item_payload(it):
    from ai.interviewer import difficulty_label
    return {"prompt": it.prompt, "competency": competency_name(it.competency),
            "difficulty": it.difficulty, "level": difficulty_label(it.difficulty),
            "is_followup": bool(it.is_followup)}


def _runner_state(s):
    """Current question (or done) as JSON for the single-page runner."""
    check_deadline(s)
    if s.status == "completed":
        return {"done": True, "report_url": url_for("assess.report", sid=s.id)}
    if s.status != "in_progress":
        return {"done": True, "report_url": url_for("main.dashboard")}

    if s.phase == "written":
        it = current_written(s)
        if it is None:
            return {"done": True, "report_url": url_for("assess.report", sid=s.id)}
        answered = sum(1 for x in s.written_items if x.answer_text is not None)
        return {"done": False, "phase": "written", "item": _item_payload(it),
                "index": answered + 1, "total": cfg("WRITTEN_QUESTIONS"),
                "per_q": cfg("WRITTEN_QUESTION_TIME"), "remaining": remaining_seconds(s)}

    it = current_interview(s)
    if it is None:
        return {"done": True, "report_url": url_for("assess.report", sid=s.id)}
    idx = sum(1 for x in s.interview_items if x.answer_text is not None)
    return {"done": False, "phase": "interview", "item": _item_payload(it),
            "index": idx + 1, "total": cfg("INTERVIEW_QUESTIONS"),
            "per_q": cfg("INTERVIEW_QUESTION_TIME"), "remaining": remaining_seconds(s)}


@assess_bp.route("/assessment/<int:sid>")
@roles_required("candidate")
def take(sid):
    s = _owned_or_404(sid)
    check_deadline(s)
    if s.status == "completed":
        return redirect(url_for("assess.report", sid=s.id))
    if s.status == "abandoned":
        flash("This assessment session was closed.", "warning")
        return redirect(url_for("main.dashboard"))
    return render_template("assessment/runner.html", session=s,
                           meta=ASSESSMENT_TYPES[s.type_key], state=_runner_state(s))


# Legacy direct links -> the single-page runner.
@assess_bp.route("/assessment/<int:sid>/interview")
@roles_required("candidate")
def interview(sid):
    return redirect(url_for("assess.take", sid=sid))


@assess_bp.route("/assessment/<int:sid>/answer", methods=["POST"])
@roles_required("candidate")
def answer(sid):
    """Written answer (AJAX). Returns the next state as JSON."""
    s = _owned_or_404(sid)
    if s.status == "in_progress" and s.phase == "written" and not check_deadline(s):
        answer_written(s, (request.form.get("answer") or "").strip())
    return jsonify(_runner_state(s))


@assess_bp.route("/assessment/<int:sid>/interview/answer", methods=["POST"])
@roles_required("candidate")
def interview_answer(sid):
    """Interview answer + optional recording (AJAX). Returns next state JSON."""
    s = _owned_or_404(sid)
    if s.status == "in_progress" and s.phase == "interview" and not check_deadline(s):
        transcript = (request.form.get("transcript") or "").strip()
        rec = None
        try:
            rec = save_recording(request.files.get("recording"))
        except Exception:
            rec = None
        record_interview_answer(s, transcript, rec)
    return jsonify(_runner_state(s))


@assess_bp.route("/assessment/<int:sid>/interview/skip", methods=["POST"])
@roles_required("candidate")
def interview_skip(sid):
    s = _owned_or_404(sid)
    if s.status == "in_progress":
        skip_interview(s)
        flash("AI interview skipped — here is your analysis based on your written answers.",
              "warning")
    return redirect(url_for("assess.report", sid=s.id))


@assess_bp.route("/assessment/<int:sid>/abandon", methods=["POST"])
@roles_required("candidate")
def abandon(sid):
    s = _owned_or_404(sid)
    abandon_session(s)
    flash("Your session was closed. If you hit a problem, the support team is here to help.",
          "warning")
    return redirect(url_for("main.dashboard"))


# ---------------------------------------------------------------------------
# 4. Analysis report (candidate owner + assessor/mentor/admin)
# ---------------------------------------------------------------------------
def _report_or_403(sid):
    """Load a completed session + enforce access. Returns (session, viewer,
    is_owner, is_staff) or aborts."""
    s = AssessmentSession.query.get_or_404(sid)
    viewer = current_user()
    is_owner = (s.user_id == viewer.id)
    is_staff = viewer.role in ("assessor", "mentor", "admin")
    if not (is_owner or is_staff):
        abort(403)
    if s.status != "completed" or not s.report:
        if is_owner and s.status == "in_progress":
            return redirect(url_for("assess.take", sid=s.id)), None, None, None
        abort(404)
    return s, viewer, is_owner, is_staff


def _report_data(s):
    """Assemble the data shared by the report page and the PDF export."""
    rep = s.report
    comp_detail = []
    for key, score in rep.skill_scores.items():
        items = [it for it in s.written_items
                 if it.competency == key and it.answer_text is not None]
        avg = round(sum(it.ai_score or 0 for it in items) / len(items)) if items else 0
        comp_detail.append({"key": key, "name": competency_name(key), "score": score,
                            "count": len(items), "avg": avg})
    comp_detail.sort(key=lambda d: -d["score"])
    reviews = (Review.query.filter_by(session_id=s.id)
               .order_by(Review.created_at.desc()).all())
    return {
        "report": rep, "meta": ASSESSMENT_TYPES[s.type_key], "comp_detail": comp_detail,
        "reviews": reviews,
        "written_evidence": [i for i in s.written_items if i.answer_text],
        "interview_items": [i for i in s.interview_items if i.ai_score is not None],
    }


@assess_bp.route("/report/<int:sid>")
@login_required
def report(sid):
    s, viewer, is_owner, is_staff = _report_or_403(sid)
    if viewer is None:            # redirect returned for an in-progress session
        return s
    data = _report_data(s)
    suggestions = suggest_assessments(s.user) if is_owner else []
    tasks = (LearningTask.query.filter_by(candidate_id=s.user_id)
             .order_by(LearningTask.created_at.desc()).all())
    return render_template("assessment/report.html", session=s,
                           is_owner=is_owner, is_staff=is_staff, viewer=viewer,
                           competencies=COMPETENCIES, tasks=tasks,
                           suggestions=suggestions, **data)


@assess_bp.route("/report/<int:sid>/pdf")
@login_required
def report_pdf(sid):
    s, viewer, is_owner, is_staff = _report_or_403(sid)
    if viewer is None:
        return s
    from backend.services.report_pdf import build_report_pdf
    data = _report_data(s)
    pdf = build_report_pdf(
        s, data["report"], data["meta"], data["comp_detail"],
        data["written_evidence"], data["interview_items"], data["reviews"])
    fname = f"MERTI_Analysis_{s.user.last_name or s.user.username}_attempt{s.attempt}.pdf"
    return Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})
