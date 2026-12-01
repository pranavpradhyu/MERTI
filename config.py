"""Application configuration."""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # --- Security ---
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me-in-production")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8

    # --- Database ---
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(BASE_DIR, "instance", "merti.db"),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- Uploads ---
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    RECORDING_FOLDER = os.path.join(BASE_DIR, "static", "recordings")
    RESUME_FOLDER = os.path.join(BASE_DIR, "static", "resumes")
    MAX_CONTENT_LENGTH = 25 * 1024 * 1024  # 25 MB (interview recordings)
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
    ALLOWED_RESUME_EXTENSIONS = {"pdf", "docx", "txt"}

    # --- Assessment engine ---
    WRITTEN_QUESTIONS = 6            # adaptive written questions per session
    START_DIFFICULTY = 3
    INTERVIEW_QUESTIONS = 4          # AI interview questions per session
    INTERVIEW_ENABLED = os.environ.get("INTERVIEW_ENABLED", "1") == "1"  # 0 = written-only

    # Which roles the public registration page may create (admin can widen).
    REGISTRATION_ROLES = ["candidate"]

    # Timing (seconds) — 1hr overall, 3min/written question, 2min/interview question
    ASSESSMENT_TIME_LIMIT = 60 * 60
    WRITTEN_QUESTION_TIME = 180
    INTERVIEW_QUESTION_TIME = 120

    # --- Ask MERTI live AI (optional; falls back to the offline engine) ---
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY")            # free tier available
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
    LLM_PROVIDER = os.environ.get("LLM_PROVIDER")            # optional: "groq" | "anthropic"
    ASK_MODEL = os.environ.get("ASK_MODEL")                  # optional model override

    # --- OTP ---
    OTP_TTL = 300                    # 5 minutes
    OTP_DEMO_MODE = os.environ.get("OTP_DEMO_MODE", "1") == "1"  # show OTP on screen

    # --- Support / escalation contacts ---
    SUPPORT_EMAIL = os.environ.get("SUPPORT_EMAIL", "support@merti.io")
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@merti.io")
    EMAIL_DOMAIN = "merti.io"
