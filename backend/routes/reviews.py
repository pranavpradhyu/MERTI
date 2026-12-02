"""Human oversight: assessor calibration, mentor development plans & tracking."""
from datetime import datetime

from flask import Blueprint, request, redirect, url_for, flash, abort

from database.models import db, User, AssessmentSession, Review, LearningTask
from content.bank import COMPETENCIES
from backend.security import roles_required, current_user

reviews_bp = Blueprint("reviews", __name__)

VALID_DECISIONS = {"validated", "adjust_up", "adjust_down", "flagged"}


@reviews_bp.route("/review/<int:sid>", methods=["POST"])
@roles_required("assessor", "mentor", "admin")
def review_session(sid):
    reviewer = current_user()
    s = AssessmentSession.query.get_or_404(sid)
    if s.status != "completed" or not s.report:
        abort(404)
    comment = (request.form.get("comment") or "").strip()
    rating_raw = request.form.get("rating")
    decision = request.form.get("decision") or None
    if decision not in VALID_DECISIONS:
        decision = None
    if not comment:
        flash("A feedback comment is required.", "danger")
        return redirect(request.referrer or
                        url_for("main.candidate_assessments", user_id=s.user_id))
    rating = None
    if rating_raw and rating_raw.isdigit() and int(rating_raw) in range(1, 6):
        rating = int(rating_raw)
    db.session.add(Review(session_id=s.id, candidate_id=s.user_id,
                          reviewer_id=reviewer.id, reviewer_role=reviewer.role,
                          rating=rating, comment=comment, decision=decision))
    db.session.commit()
    msg = ("Calibration recorded." if reviewer.role == "assessor"
           else "Your feedback has been recorded.")
    flash(msg, "success")
    return redirect(request.referrer or
                    url_for("main.candidate_assessments", user_id=s.user_id))


# ---------------------------------------------------------------------------
# Mentor: assign & track development (learning) work for a candidate
# ---------------------------------------------------------------------------
@reviews_bp.route("/candidate/<int:user_id>/task", methods=["POST"])
@roles_required("mentor", "admin")
def assign_task(user_id):
    candidate = User.query.get_or_404(user_id)
    if candidate.role != "candidate":
        abort(404)
    title = (request.form.get("title") or "").strip()
    detail = (request.form.get("detail") or "").strip()
    competency = request.form.get("competency") or None
    if competency not in COMPETENCIES:
        competency = None
    due_raw = (request.form.get("due_date") or "").strip()
    due = None
    if due_raw:
        try:
            due = datetime.strptime(due_raw, "%Y-%m-%d").date()
        except ValueError:
            due = None
    if not title:
        flash("A task title is required.", "danger")
        return redirect(url_for("main.candidate_assessments", user_id=user_id))
    db.session.add(LearningTask(candidate_id=candidate.id, mentor_id=current_user().id,
                                title=title, detail=detail, competency=competency,
                                due_date=due))
    db.session.commit()
    flash("Learning task assigned.", "success")
    return redirect(url_for("main.candidate_assessments", user_id=user_id))


@reviews_bp.route("/task/<int:tid>/status", methods=["POST"])
@roles_required("candidate", "mentor", "admin")
def update_task(tid):
    task = LearningTask.query.get_or_404(tid)
    user = current_user()
    # Candidate may only update their own tasks; mentor/admin may update any.
    if user.role == "candidate" and task.candidate_id != user.id:
        abort(403)
    status = request.form.get("status")
    if status in ("assigned", "in_progress", "done"):
        task.status = status
        db.session.commit()
        flash("Task updated.", "success")
    return redirect(request.referrer or url_for("main.dashboard"))


@reviews_bp.route("/task/<int:tid>/delete", methods=["POST"])
@roles_required("mentor", "admin")
def delete_task(tid):
    task = LearningTask.query.get_or_404(tid)
    uid = task.candidate_id
    db.session.delete(task)
    db.session.commit()
    flash("Task removed.", "success")
    return redirect(request.referrer or
                    url_for("main.candidate_assessments", user_id=uid))
