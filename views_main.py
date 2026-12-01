"""Dashboard, profile, resume, attempts & analysis, the Ask-MERTI assistant,
and administrator tools: content CRUD, reporting, configuration, master access."""
import json
from collections import defaultdict

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, current_app, abort, jsonify)

from models import (db, User, Question, AssessmentSession, Report, Review,
                    LearningTask, ROLES, REVIEWER_ROLES)
from content import ASSESSMENT_TYPES, COMPETENCIES, competency_name
from engine import suggest_assessments
from resume import save_resume, analyze_skills
from ai_assist import answer_platform_question, ask_llm, resolve_llm
from security import (login_required, roles_required, current_user,
                      save_profile_picture, impersonate, stop_impersonating,
                      rate_limited, record_attempt)
from settings import cfg, set_cfg, editable_view, EDITABLE

main_bp = Blueprint("main", __name__)


@main_bp.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    if user.role == "candidate":
        reports = (Report.query.filter_by(user_id=user.id)
                   .order_by(Report.created_at.desc()).all())
        suggestions = suggest_assessments(user)
        in_progress = (AssessmentSession.query
                       .filter_by(user_id=user.id, status="in_progress")
                       .order_by(AssessmentSession.started_at.desc()).first())
        tasks = (LearningTask.query.filter_by(candidate_id=user.id)
                 .order_by(LearningTask.status, LearningTask.created_at.desc()).all())
        return render_template("dashboard_candidate.html",
                               assessment_types=ASSESSMENT_TYPES, reports=reports,
                               suggestions=suggestions, in_progress=in_progress,
                               latest=reports[0] if reports else None, user=user,
                               tasks=tasks, written_q=cfg("WRITTEN_QUESTIONS"))

    candidates = User.query.filter_by(role="candidate").order_by(User.first_name).all()
    rows = []
    for c in candidates:
        latest = (Report.query.filter_by(user_id=c.id)
                  .order_by(Report.created_at.desc()).first())
        completed = AssessmentSession.query.filter_by(
            user_id=c.id, status="completed").count()
        open_tasks = LearningTask.query.filter(
            LearningTask.candidate_id == c.id, LearningTask.status != "done").count()
        rows.append({"candidate": c, "latest": latest, "completed": completed,
                     "open_tasks": open_tasks})
    stats = None
    if user.role == "admin":
        stats = {"users": User.query.count(), "candidates": len(candidates),
                 "questions": Question.query.count(),
                 "assessments": AssessmentSession.query.filter_by(status="completed").count()}
    return render_template("dashboard_staff.html", rows=rows, stats=stats, user=user)


# ---------------------------------------------------------------------------
# Ask MERTI — dashboard voice/text assistant (spoken answers in the browser)
# ---------------------------------------------------------------------------
@main_bp.route("/assistant/ask", methods=["POST"])
@login_required
def assistant_ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or request.form.get("question") or "").strip()[:600]
    if not question:
        return jsonify({"question": "", "answer": answer_platform_question(""), "mode": "offline"})

    # Per-user throttle so a public deployment can't run up API costs.
    key = f"ask|{current_user().id}"
    if rate_limited(key):
        return jsonify({"question": question, "mode": "limited",
                        "answer": "You're asking quickly. Give me a moment and try again."}), 429
    record_attempt(key)

    history = data.get("history") if isinstance(data.get("history"), list) else []
    provider, api_key, model = resolve_llm(current_app.config)
    reply = ask_llm(question, history, provider=provider, api_key=api_key, model=model)
    if reply:
        return jsonify({"question": question, "answer": reply, "mode": "live"})
    return jsonify({"question": question, "answer": answer_platform_question(question),
                    "mode": "offline"})


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------
@main_bp.route("/profile")
@main_bp.route("/profile/<int:user_id>")
@login_required
def profile(user_id=None):
    viewer = current_user()
    target = viewer if user_id is None else User.query.get_or_404(user_id)
    if target.id != viewer.id and not (
        viewer.role in REVIEWER_ROLES and target.role == "candidate"):
        abort(403)
    return render_template("profile.html", target=target,
                           is_self=(target.id == viewer.id))


@main_bp.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    user = current_user()
    if request.method == "POST":
        user.first_name = (request.form.get("first_name") or user.first_name).strip()
        user.last_name = (request.form.get("last_name") or user.last_name).strip()
        mobile = (request.form.get("mobile") or "").strip()
        if mobile and mobile != user.mobile:
            if User.query.filter(User.mobile == mobile, User.id != user.id).first():
                flash("That mobile number is already in use.", "danger")
                return render_template("edit_profile.html", user=user)
            user.mobile = mobile
        try:
            pic = save_profile_picture(request.files.get("picture"),
                                       current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
                                       current_app.config["UPLOAD_FOLDER"])
            if pic:
                user.picture = pic
        except ValueError as e:
            flash(str(e), "danger")
            return render_template("edit_profile.html", user=user)
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("main.profile"))
    return render_template("edit_profile.html", user=user)


# ---------------------------------------------------------------------------
# Resume management (candidate)
# ---------------------------------------------------------------------------
@main_bp.route("/resume/skills")
@roles_required("candidate")
def resume_skills():
    user = current_user()
    return render_template("resume_skills.html", user=user,
                           suggestions=suggest_assessments(user),
                           assessment_types=ASSESSMENT_TYPES)


@main_bp.route("/resume/upload", methods=["POST"])
@roles_required("candidate")
def resume_upload():
    user = current_user()
    try:
        resume_file, text = save_resume(request.files.get("resume"),
                                        current_app.config["ALLOWED_RESUME_EXTENSIONS"],
                                        current_app.config["RESUME_FOLDER"])
    except ValueError as e:
        flash(str(e), "danger")
        return redirect(url_for("main.resume_skills"))
    if not resume_file:
        flash("Please choose a resume file to upload.", "warning")
        return redirect(url_for("main.resume_skills"))
    user.resume_file = resume_file
    user.resume_skills = analyze_skills(text)
    db.session.commit()
    flash("Resume analysed. Review the detected skills below.", "success")
    return redirect(url_for("main.resume_skills"))


@main_bp.route("/resume/skill/remove", methods=["POST"])
@roles_required("candidate")
def resume_skill_remove():
    user = current_user()
    skill = (request.form.get("skill") or "").strip()
    user.resume_skills = [s for s in user.resume_skills if s != skill]
    db.session.commit()
    flash(f"Removed “{skill}”.", "success")
    return redirect(url_for("main.resume_skills"))


@main_bp.route("/resume/skill/add", methods=["POST"])
@roles_required("candidate")
def resume_skill_add():
    user = current_user()
    skill = (request.form.get("skill") or "").strip()
    if skill:
        skills = user.resume_skills
        if skill not in skills:
            skills.append(skill)
            user.resume_skills = skills
            db.session.commit()
            flash(f"Added “{skill}”.", "success")
    return redirect(url_for("main.resume_skills"))


# ---------------------------------------------------------------------------
# Assessments & Analysis
# ---------------------------------------------------------------------------
def _attempts_view(candidate, viewer):
    sessions = (AssessmentSession.query.filter_by(user_id=candidate.id)
                .order_by(AssessmentSession.attempt.desc(),
                          AssessmentSession.started_at.desc()).all())
    grouped = defaultdict(list)
    for s in sessions:
        feedback = (Review.query.filter_by(session_id=s.id)
                    .order_by(Review.created_at.desc()).all())
        grouped[s.type_key].append({"session": s, "feedback": feedback})
    ordered = [(k, ASSESSMENT_TYPES.get(k, {"name": k}), grouped[k])
               for k in ASSESSMENT_TYPES if k in grouped]
    tasks = (LearningTask.query.filter_by(candidate_id=candidate.id)
             .order_by(LearningTask.created_at.desc()).all())
    return render_template("assessments_analysis.html", candidate=candidate,
                           groups=ordered, viewer=viewer,
                           assessment_types=ASSESSMENT_TYPES,
                           competencies=COMPETENCIES, tasks=tasks)


@main_bp.route("/me/assessments")
@roles_required("candidate")
def my_assessments():
    user = current_user()
    return _attempts_view(user, user)


@main_bp.route("/candidate/<int:user_id>/assessments")
@roles_required("assessor", "mentor", "admin")
def candidate_assessments(user_id):
    candidate = User.query.get_or_404(user_id)
    if candidate.role != "candidate":
        abort(404)
    return _attempts_view(candidate, current_user())


# ---------------------------------------------------------------------------
# Admin — assessment content CRUD (written prompts)
# ---------------------------------------------------------------------------
@main_bp.route("/admin/content")
@roles_required("admin")
def admin_content():
    questions = Question.query.order_by(Question.competency, Question.difficulty).all()
    by_comp = defaultdict(list)
    for q in questions:
        by_comp[q.competency].append(q)
    return render_template("admin_content.html", by_comp=by_comp,
                           competencies=COMPETENCIES, total=len(questions),
                           assessment_types=ASSESSMENT_TYPES)


def _parse_points(raw):
    """Model points from a textarea: newline or comma separated."""
    raw = (raw or "").replace(",", "\n")
    return [p.strip() for p in raw.splitlines() if p.strip()]


@main_bp.route("/admin/content/new", methods=["GET", "POST"])
@roles_required("admin")
def admin_new_question():
    if request.method == "POST":
        competency = request.form.get("competency")
        difficulty = request.form.get("difficulty")
        text = (request.form.get("text") or "").strip()
        points = _parse_points(request.form.get("points"))
        if competency not in COMPETENCIES or not text \
                or not (difficulty and difficulty.isdigit() and int(difficulty) in range(1, 6)):
            flash("A competency, difficulty (1–5) and the question text are required.", "danger")
            return render_template("admin_edit_question.html", competencies=COMPETENCIES,
                                   q=None, form=request.form, mode="new")
        q = Question(competency=competency, skill=competency_name(competency),
                     difficulty=int(difficulty), text=text)
        q.model_points = points
        db.session.add(q)
        db.session.commit()
        flash("Question added to the bank.", "success")
        return redirect(url_for("main.admin_content"))
    return render_template("admin_edit_question.html", competencies=COMPETENCIES,
                           q=None, form={}, mode="new")


@main_bp.route("/admin/content/<int:qid>/edit", methods=["GET", "POST"])
@roles_required("admin")
def admin_edit_question(qid):
    q = Question.query.get_or_404(qid)
    if request.method == "POST":
        competency = request.form.get("competency")
        difficulty = request.form.get("difficulty")
        text = (request.form.get("text") or "").strip()
        points = _parse_points(request.form.get("points"))
        if competency not in COMPETENCIES or not text \
                or not (difficulty and difficulty.isdigit() and int(difficulty) in range(1, 6)):
            flash("A competency, difficulty (1–5) and the question text are required.", "danger")
            return render_template("admin_edit_question.html", competencies=COMPETENCIES,
                                   q=q, form=request.form, mode="edit")
        q.competency = competency
        q.skill = competency_name(competency)
        q.difficulty = int(difficulty)
        q.text = text
        q.model_points = points
        db.session.commit()
        flash("Question updated.", "success")
        return redirect(url_for("main.admin_content"))
    form = {"competency": q.competency, "difficulty": q.difficulty, "text": q.text,
            "points": "\n".join(q.model_points)}
    return render_template("admin_edit_question.html", competencies=COMPETENCIES,
                           q=q, form=form, mode="edit")


@main_bp.route("/admin/content/<int:qid>/delete", methods=["POST"])
@roles_required("admin")
def admin_delete_question(qid):
    q = Question.query.get_or_404(qid)
    db.session.delete(q)
    db.session.commit()
    flash("Question removed.", "success")
    return redirect(url_for("main.admin_content"))


# ---------------------------------------------------------------------------
# Admin — platform reporting authority
# ---------------------------------------------------------------------------
@main_bp.route("/admin/reporting")
@roles_required("admin")
def admin_reporting():
    reports = Report.query.all()
    comp_totals = defaultdict(lambda: [0.0, 0])
    for r in reports:
        for c, v in r.skill_scores.items():
            comp_totals[c][0] += v
            comp_totals[c][1] += 1
    comp_avg = [{"key": c, "name": competency_name(c), "avg": round(t[0] / t[1]),
                 "n": t[1]} for c, t in comp_totals.items() if t[1]]
    comp_avg.sort(key=lambda d: d["avg"])
    overall_avg = round(sum(r.overall_score for r in reports) / len(reports)) if reports else 0

    level_counts = defaultdict(int)
    for r in reports:
        level_counts[r.level] += 1

    recent = (Report.query.order_by(Report.created_at.desc()).limit(12).all())
    totals = {
        "candidates": User.query.filter_by(role="candidate").count(),
        "assessors": User.query.filter_by(role="assessor").count(),
        "mentors": User.query.filter_by(role="mentor").count(),
        "completed": AssessmentSession.query.filter_by(status="completed").count(),
        "in_progress": AssessmentSession.query.filter_by(status="in_progress").count(),
        "reviews": Review.query.count(),
        "tasks": LearningTask.query.count(),
        "reports": len(reports),
        "overall_avg": overall_avg,
    }
    return render_template("admin_reporting.html", totals=totals, comp_avg=comp_avg,
                           level_counts=dict(level_counts), recent=recent,
                           assessment_types=ASSESSMENT_TYPES)


# ---------------------------------------------------------------------------
# Admin — runtime configuration
# ---------------------------------------------------------------------------
@main_bp.route("/admin/config", methods=["GET", "POST"])
@roles_required("admin")
def admin_config():
    if request.method == "POST":
        for key, (label, ktype, _h) in EDITABLE.items():
            if ktype == "bool":
                set_cfg(key, "1" if request.form.get(key) == "on" else "0")
            else:
                if key in request.form:
                    set_cfg(key, request.form.get(key).strip())
        flash("Configuration saved.", "success")
        return redirect(url_for("main.admin_config"))
    return render_template("admin_config.html", settings=editable_view())


# ---------------------------------------------------------------------------
# Admin — user management & master access to the three role logins
# ---------------------------------------------------------------------------
@main_bp.route("/admin/users")
@roles_required("admin")
def admin_users():
    users = User.query.order_by(User.role, User.first_name).all()
    grouped = defaultdict(list)
    for u in users:
        grouped[u.role].append(u)
    return render_template("admin_users.html", grouped=grouped, roles=ROLES)


@main_bp.route("/admin/users/new", methods=["POST"])
@roles_required("admin")
def admin_user_new():
    import re
    first = (request.form.get("first_name") or "").strip()
    last = (request.form.get("last_name") or "").strip()
    username = (request.form.get("username") or "").strip()
    mobile = (request.form.get("mobile") or "").strip()
    role = request.form.get("role") or ""
    password = request.form.get("password") or ""
    errors = []
    if role not in ("assessor", "mentor", "admin", "candidate"):
        errors.append("Choose a valid role.")
    if not re.match(r"^[a-zA-Z0-9_.]{3,32}$", username):
        errors.append("Username must be 3–32 characters.")
    if not first or not last:
        errors.append("First and last name are required.")
    if len(password) < 8:
        errors.append("Password must be at least 8 characters.")
    if User.query.filter_by(username=username).first():
        errors.append("That username is taken.")
    if mobile and User.query.filter_by(mobile=mobile).first():
        errors.append("That mobile number is already registered.")
    if errors:
        for e in errors:
            flash(e, "danger")
        return redirect(url_for("main.admin_users"))
    u = User(username=username, first_name=first, last_name=last,
             email=f"{username}@{current_app.config['EMAIL_DOMAIN']}",
             mobile=mobile or "0000000000", role=role, consent=True)
    u.set_password(password)
    db.session.add(u)
    db.session.commit()
    flash(f"Created {ROLES.get(role, role)} account “{username}”.", "success")
    return redirect(url_for("main.admin_users"))


@main_bp.route("/admin/users/<int:uid>/password", methods=["POST"])
@roles_required("admin")
def admin_reset_password(uid):
    u = User.query.get_or_404(uid)
    new_pw = request.form.get("password") or ""
    if len(new_pw) < 8:
        flash("New password must be at least 8 characters.", "danger")
        return redirect(url_for("main.admin_users"))
    u.set_password(new_pw)
    db.session.commit()
    flash(f"Password reset for “{u.username}”.", "success")
    return redirect(url_for("main.admin_users"))


@main_bp.route("/admin/users/<int:uid>/impersonate", methods=["POST"])
@roles_required("admin")
def admin_impersonate(uid):
    admin = current_user()
    master = request.form.get("master_password") or ""
    if not admin.check_password(master):
        flash("Master password incorrect. Access denied.", "danger")
        return redirect(url_for("main.admin_users"))
    target = User.query.get_or_404(uid)
    if target.id == admin.id:
        flash("You are already signed in as yourself.", "warning")
        return redirect(url_for("main.admin_users"))
    impersonate(target)
    flash(f"You are now signed in as {target.full_name} ({target.role_label}).", "success")
    return redirect(url_for("main.dashboard"))


@main_bp.route("/admin/stop-impersonating", methods=["POST"])
@login_required
def admin_stop_impersonating():
    if stop_impersonating():
        flash("Returned to your administrator account.", "success")
    return redirect(url_for("main.admin_users"))
