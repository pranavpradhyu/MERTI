"""Authentication: email login, email OTP sign-up & reset, registration."""
import re
import time

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, current_app, session as flask_session)

from database.models import db, User, Otp, ROLES
from backend.security import (login_user, logout_user, current_user, save_profile_picture,
                      rate_limited, record_attempt, clear_attempts, generate_otp)
from backend.services.resume import save_resume, analyze_skills
from backend.services.settings import cfg
from backend.services.mailer import send_otp, smtp_configured

auth_bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MOBILE_RE = re.compile(r"^[0-9+\-\s]{7,20}$")


def _password_issues(pw):
    issues = []
    if len(pw) < 8:
        issues.append("at least 8 characters")
    if not re.search(r"[A-Za-z]", pw):
        issues.append("a letter")
    if not re.search(r"[0-9]", pw):
        issues.append("a number")
    return issues


def _username_from_email(email):
    """Derive a unique internal username from an email (the column is still
    kept for compatibility; sign-in is by email)."""
    base = re.sub(r"[^a-zA-Z0-9_.]", "", email.split("@", 1)[0])[:28] or "user"
    cand = base
    i = 2
    while User.query.filter_by(username=cand).first():
        cand = f"{base}{i}"
        i += 1
    return cand


def _deliver_otp(email, code, purpose):
    """Email the OTP; fall back to an on-screen demo message if SMTP is unset."""
    sent = False
    try:
        sent = send_otp(email, code, purpose)
    except Exception:
        sent = False
    if sent:
        flash(f"We've emailed a 4-digit code to {email}. It expires in 5 minutes.", "success")
    elif cfg("OTP_DEMO_MODE") or not smtp_configured():
        flash(f"Demo mode — your code is {code} (email delivery is not configured).", "warning")
    else:
        flash("We couldn't send the email just now. Please try again.", "danger")


@auth_bp.route("/")
def index():
    """Public landing page: MERTI intro animation, a Start Assessment CTA, and
    full information about the platform below it."""
    if current_user():
        return redirect(url_for("main.dashboard"))
    return render_template("public/landing.html")


# ---------------------------------------------------------------------------
# Sign in (by email)
# ---------------------------------------------------------------------------
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        key = f"{email}|{request.remote_addr}"
        if rate_limited(key):
            flash("Too many attempts. Please wait a few minutes and try again.", "danger")
            return render_template("public/login.html", form={"email": email})

        user = User.query.filter(db.func.lower(User.email) == email).first()
        if user is None or not user.check_password(password):
            record_attempt(key)
            flash("Invalid email or password.", "danger")
            return render_template("public/login.html", form={"email": email})

        clear_attempts(key)
        login_user(user)
        flash(f"Welcome back, {user.first_name}.", "success")
        nxt = request.args.get("next")
        if nxt and nxt.startswith("/"):
            return redirect(nxt)
        return redirect(url_for("main.dashboard"))

    return render_template("public/login.html", form={})


# ---------------------------------------------------------------------------
# Forgot password -> email or mobile + 4-digit OTP
# ---------------------------------------------------------------------------
@auth_bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip()
        user = None
        if identifier:
            user = (User.query.filter(db.func.lower(User.email) == identifier.lower()).first()
                    or User.query.filter_by(mobile=identifier).first())
        # Always behave the same to avoid leaking which accounts exist.
        if user:
            code = generate_otp()
            db.session.add(Otp.new(user.mobile, code, current_app.config["OTP_TTL"]))
            db.session.commit()
            flask_session["otp_mobile"] = user.mobile
            _deliver_otp(user.email, code, "password reset")
        else:
            flask_session["otp_mobile"] = "none"
            flash("If that email or mobile is registered, a code has been sent.", "success")
        return redirect(url_for("auth.verify_otp"))
    return render_template("public/forgot.html")


@auth_bp.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    mobile = flask_session.get("otp_mobile")
    if not mobile:
        return redirect(url_for("auth.forgot"))
    user = User.query.filter_by(mobile=mobile).first() if mobile != "none" else None

    if request.method == "POST":
        code = (request.form.get("code") or "").strip()
        new_pw = request.form.get("new_password") or ""
        confirm = request.form.get("confirm_password") or ""

        otp = (Otp.query.filter_by(mobile=mobile, code=code, used=False)
               .order_by(Otp.created_at.desc()).first()) if user else None
        if not user or not otp or not otp.is_valid:
            flash("Invalid or expired code. Please try again.", "danger")
            return render_template("public/verify_otp.html", email=(user.email if user else ""))

        if new_pw or confirm:
            issues = _password_issues(new_pw)
            if issues:
                flash("New password needs " + ", ".join(issues) + ".", "danger")
                return render_template("public/verify_otp.html", email=user.email)
            if new_pw != confirm:
                flash("Passwords do not match.", "danger")
                return render_template("public/verify_otp.html", email=user.email)
            user.set_password(new_pw)

        otp.used = True
        db.session.commit()
        flask_session.pop("otp_mobile", None)
        login_user(user)
        flash("Signed in. You can set a new password any time from your profile.", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("public/verify_otp.html", email=(user.email if user else ""))


# ---------------------------------------------------------------------------
# Registration — step 1: collect details, email a 4-digit OTP
# ---------------------------------------------------------------------------
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("main.dashboard"))

    allowed_roles = cfg("REGISTRATION_ROLES") or ["candidate"]
    reg_roles = {k: v for k, v in ROLES.items() if k in allowed_roles} or \
        {"candidate": ROLES["candidate"]}

    form = {}
    if request.method == "POST":
        form = {
            "first_name": (request.form.get("first_name") or "").strip(),
            "last_name": (request.form.get("last_name") or "").strip(),
            "email": (request.form.get("email") or "").strip().lower(),
            "mobile": (request.form.get("mobile") or "").strip(),
            "role": request.form.get("role") or "",
        }
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        consent = request.form.get("consent") == "on"

        errors = []
        if not form["first_name"] or not form["last_name"]:
            errors.append("First and last name are required.")
        if not EMAIL_RE.match(form["email"]):
            errors.append("Enter a valid email address.")
        if not MOBILE_RE.match(form["mobile"]):
            errors.append("Enter a valid mobile number.")
        if form["role"] not in reg_roles:
            errors.append("Please choose a valid role.")
        if _password_issues(password):
            errors.append("Password needs " + ", ".join(_password_issues(password)) + ".")
        if password != confirm:
            errors.append("Passwords do not match.")
        if form["role"] == "candidate" and not consent:
            errors.append("Candidates must provide consent to be assessed.")
        if User.query.filter(db.func.lower(User.email) == form["email"]).first():
            errors.append("An account with that email already exists.")
        if User.query.filter_by(mobile=form["mobile"]).first():
            errors.append("That mobile number is already registered.")

        picture = None
        resume_file, resume_text = None, ""
        if not errors:
            try:
                picture = save_profile_picture(
                    request.files.get("picture"),
                    current_app.config["ALLOWED_IMAGE_EXTENSIONS"])
            except ValueError as e:
                errors.append(str(e))
        if not errors and form["role"] == "candidate":
            try:
                resume_file, resume_text = save_resume(
                    request.files.get("resume"),
                    current_app.config["ALLOWED_RESUME_EXTENSIONS"])
            except ValueError as e:
                errors.append(str(e))

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("public/register.html", roles=reg_roles, form=form)

        # Hold the pending account in the (signed) session and email an OTP.
        code = generate_otp()
        flask_session["signup"] = {
            "first_name": form["first_name"], "last_name": form["last_name"],
            "email": form["email"], "mobile": form["mobile"], "role": form["role"],
            "consent": consent, "picture": picture, "resume_file": resume_file,
            "resume_skills": analyze_skills(resume_text) if resume_file else [],
            "pw_hash": None, "code": code,
            "expires": time.time() + current_app.config["OTP_TTL"],
        }
        from werkzeug.security import generate_password_hash
        flask_session["signup"]["pw_hash"] = generate_password_hash(password)
        flask_session.modified = True
        _deliver_otp(form["email"], code, "sign-up verification")
        return redirect(url_for("auth.verify_signup"))

    return render_template("public/register.html", roles=reg_roles, form=form)


# ---------------------------------------------------------------------------
# Registration — step 2: verify the email OTP, then create the account
# ---------------------------------------------------------------------------
@auth_bp.route("/verify-signup", methods=["GET", "POST"])
def verify_signup():
    pending = flask_session.get("signup")
    if not pending:
        flash("Your sign-up session expired. Please register again.", "warning")
        return redirect(url_for("auth.register"))

    if request.method == "POST":
        action = request.form.get("action")
        if action == "resend":
            pending["code"] = generate_otp()
            pending["expires"] = time.time() + current_app.config["OTP_TTL"]
            flask_session["signup"] = pending
            flask_session.modified = True
            _deliver_otp(pending["email"], pending["code"], "sign-up verification")
            return redirect(url_for("auth.verify_signup"))

        code = (request.form.get("code") or "").strip()
        if time.time() > pending.get("expires", 0):
            flash("That code has expired. We can send a new one.", "danger")
            return render_template("public/verify_signup.html", email=pending["email"])
        if code != pending.get("code"):
            flash("Incorrect code. Please check your email and try again.", "danger")
            return render_template("public/verify_signup.html", email=pending["email"])

        # Guard against a race where the email was taken after step 1.
        if User.query.filter(db.func.lower(User.email) == pending["email"]).first():
            flask_session.pop("signup", None)
            flash("An account with that email already exists. Please sign in.", "warning")
            return redirect(url_for("auth.login"))

        user = User(
            first_name=pending["first_name"], last_name=pending["last_name"],
            username=_username_from_email(pending["email"]), email=pending["email"],
            mobile=pending["mobile"], role=pending["role"], picture=pending["picture"],
            consent=pending["consent"], resume_file=pending["resume_file"])
        user.password_hash = pending["pw_hash"]
        if pending["resume_skills"]:
            user.resume_skills = pending["resume_skills"]
        db.session.add(user)
        db.session.commit()      # persisted to Supabase (users table)

        flask_session.pop("signup", None)
        flash("Your account has been created and verified. Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("public/verify_signup.html", email=pending["email"])


@auth_bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))
