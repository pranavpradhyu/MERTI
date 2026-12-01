"""Assessment flow: instructions → adaptive written phase → AI interview → report."""
from datetime import datetime

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, current_app, abort)

from models import db, AssessmentSession, Report, Review, LearningTask
from content import ASSESSMENT_TYPES, COMPETENCIES, competency_name
from engine import (start_session, current_written, current_interview, answer_written,
                    record_interview_answer, abandon_session, skip_interview, check_deadline,
                    remaining_seconds, suggest_assessments)
from security import login_required, roles_required, current_user, save_recording
from settings import cfg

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
        "instructions.html", type_key=type_key, meta=meta,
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
# 2. Adaptive written phase
# ---------------------------------------------------------------------------
@assess_bp.route("/assessment/<int:sid>")
@roles_required("candidate")
def take(sid):
    s = _owned_or_404(sid)
    if check_deadline(s):
        flash("Time is up — your assessment has been submitted and scored.", "warning")
    if s.status == "completed":
        return redirect(url_for("assess.report", sid=s.id))
    if s.status == "abandoned":
        flash("This assessment session was closed.", "warning")
        return redirect(url_for("main.dashboard"))

    if s.phase == "interview":
        return redirect(url_for("assess.interview", sid=s.id))

    item = current_written(s)
    if item is None:
        return redirect(url_for("assess.interview", sid=s.id))
    answered = sum(1 for it in s.written_items if it.answer_text is not None)
    return render_template("assessment_written.html", session=s, item=item,
                           answered=answered, total=cfg("WRITTEN_QUESTIONS"),
                           meta=ASSESSMENT_TYPES[s.type_key],
                           competency_name=competency_name,
                           per_q=cfg("WRITTEN_QUESTION_TIME"),
                           remaining=remaining_seconds(s))


@assess_bp.route("/assessment/<int:sid>/answer", methods=["POST"])
@roles_required("candidate")
def answer(sid):
    s = _owned_or_404(sid)
    if check_deadline(s):
        return redirect(url_for("assess.report", sid=s.id))
    if s.status != "in_progress" or s.phase != "written":
        return redirect(url_for("assess.take", sid=s.id))
    text = (request.form.get("answer") or "").strip()
    answer_written(s, text)
    return redirect(url_for("assess.take", sid=s.id))


# ---------------------------------------------------------------------------
# 3. AI interview phase
# ---------------------------------------------------------------------------
@assess_bp.route("/assessment/<int:sid>/interview")
@roles_required("candidate")
def interview(sid):
    s = _owned_or_404(sid)
    if check_deadline(s):
        return redirect(url_for("assess.report", sid=s.id))
    if s.status == "completed":
        return redirect(url_for("assess.report", sid=s.id))
    if s.phase != "interview":
        return redirect(url_for("assess.take", sid=s.id))
    item = current_interview(s)
    if item is None:
        return redirect(url_for("assess.report", sid=s.id))
    idx = sum(1 for it in s.interview_items if it.answer_text is not None)
    return render_template("assessment_interview.html", session=s, item=item,
                           index=idx + 1, total=len(s.interview_items),
                           meta=ASSESSMENT_TYPES[s.type_key],
                           per_q=cfg("INTERVIEW_QUESTION_TIME"),
                           remaining=remaining_seconds(s),
                           support_email=cfg("SUPPORT_EMAIL"),
                           admin_email=cfg("ADMIN_EMAIL"))


@assess_bp.route("/assessment/<int:sid>/interview/answer", methods=["POST"])
@roles_required("candidate")
def interview_answer(sid):
    s = _owned_or_404(sid)
    if check_deadline(s):
        return redirect(url_for("assess.report", sid=s.id))
    if s.status != "in_progress" or s.phase != "interview":
        return redirect(url_for("assess.take", sid=s.id))
    transcript = (request.form.get("transcript") or "").strip()
    rec = None
    try:
        rec = save_recording(request.files.get("recording"),
                             current_app.config["RECORDING_FOLDER"])
    except Exception:
        rec = None
    complete = record_interview_answer(s, transcript, rec)
    if complete:
        flash("Assessment complete — here is your analysis report.", "success")
        return redirect(url_for("assess.report", sid=s.id))
    return redirect(url_for("assess.interview", sid=s.id))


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
@assess_bp.route("/report/<int:sid>")
@login_required
def report(sid):
    s = AssessmentSession.query.get_or_404(sid)
    viewer = current_user()
    is_owner = (s.user_id == viewer.id)
    is_staff = viewer.role in ("assessor", "mentor", "admin")
    if not (is_owner or is_staff):
        abort(403)
    if s.status != "completed" or not s.report:
        if is_owner and s.status == "in_progress":
            return redirect(url_for("assess.take", sid=s.id))
        abort(404)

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
    suggestions = suggest_assessments(s.user) if is_owner else []
    tasks = (LearningTask.query.filter_by(candidate_id=s.user_id)
             .order_by(LearningTask.created_at.desc()).all())
    return render_template("report.html", session=s, report=rep,
                           meta=ASSESSMENT_TYPES[s.type_key], comp_detail=comp_detail,
                           reviews=reviews, suggestions=suggestions,
                           is_owner=is_owner, is_staff=is_staff, viewer=viewer,
                           competencies=COMPETENCIES, tasks=tasks,
                           written_evidence=[i for i in s.written_items if i.answer_text],
                           interview_items=[i for i in s.interview_items if i.ai_score is not None])
