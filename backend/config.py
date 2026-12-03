"""Application configuration."""
import os
import re
from urllib.parse import quote, unquote

# Project root (the folder that contains app.py).
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BASE_DIR = ROOT


def _encode_credentials(url):
    """Percent-encode the user/password part of a connection URL.

    Passwords may contain characters that are URL separators ("@", ":", "#", "/", "?"),
    which would otherwise make the parser mistake part of the password for the host.
    The real host always starts after the LAST "@" in the string, so everything before
    it is "user:password"; the user ends at the first ":".
    """
    m = re.match(r"^([a-z0-9+.\-]+://)(.*)$", url, re.I | re.S)
    if not m or "@" not in m.group(2):
        return url
    scheme, rest = m.groups()
    userinfo, _, after = rest.rpartition("@")
    user, sep, password = userinfo.partition(":")
    enc = quote(unquote(user), safe="")
    if sep:
        enc += ":" + quote(unquote(password), safe="")
    return f"{scheme}{enc}@{after}"


def _database_uri():
    """Resolve the database connection.

    In production the backend is Supabase (hosted PostgreSQL): set DATABASE_URL
    to the Supabase connection string (Project → Connect → ORMs / "Session
    pooler"). Locally, with no DATABASE_URL, it falls back to a SQLite file.

    We rewrite Supabase's ``postgres://`` to SQLAlchemy's ``postgresql+psycopg://``
    and require SSL to Supabase.
    """
    url = os.environ.get("DATABASE_URL")
    if not url:
        return "sqlite:///" + os.path.join(ROOT, "database", "local", "merti.db")
    url = url.strip().strip('"').strip("'")
    url = _encode_credentials(url)
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    # Use the modern psycopg (v3) driver: it ships prebuilt wheels for current
    # Python versions, unlike psycopg2.
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    # Supabase's transaction-pooler string carries "pgbouncer=true", which the
    # driver does not accept as a connection option - strip it.
    url = re.sub(r"([?&])pgbouncer=[^&]*&?", r"\1", url).rstrip("?&")
    if url.startswith("postgresql+psycopg://") and "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


class Config:
    # --- Security ---
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me-in-production")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8

    # --- Database (Supabase PostgreSQL in production, SQLite locally) ---
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 300}
    if SQLALCHEMY_DATABASE_URI.startswith("postgresql"):
        # Safe with Supabase's pgbouncer poolers (no server-side prepared statements).
        SQLALCHEMY_ENGINE_OPTIONS["connect_args"] = {"prepare_threshold": None}

    # --- Uploads ---
    # Files live in Supabase Storage when SUPABASE_URL + SUPABASE_SERVICE_KEY are set
    # (a private bucket, served via signed links); otherwise in ./storage on disk.
    SUPABASE_URL = os.environ.get("SUPABASE_URL")                  # https://<ref>.supabase.co
    SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY")  # server-side secret key
    SUPABASE_BUCKET = os.environ.get("SUPABASE_BUCKET", "merti-files")
    STORAGE_FOLDER = os.path.join(ROOT, "storage")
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

    # --- AI interview LLM (free Groq tier; falls back to heuristic if unset) ---
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY")            # free tier at console.groq.com
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")  # optional alternative
    LLM_PROVIDER = os.environ.get("LLM_PROVIDER")            # optional: "groq" | "anthropic"
    AI_MODEL = os.environ.get("AI_MODEL")                    # optional model override

    # --- OTP ---
    OTP_TTL = 300                    # 5 minutes
    # Show the OTP on screen when no SMTP server is configured (demo / local).
    OTP_DEMO_MODE = os.environ.get("OTP_DEMO_MODE", "1") == "1"

    # --- Email (SMTP) — used to send signup / reset OTPs by email ---
    # When these are set the OTP is emailed; otherwise it is shown on screen
    # (demo mode). Works with Gmail app passwords, SendGrid, Mailgun, etc.
    SMTP_HOST = os.environ.get("SMTP_HOST")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USER = os.environ.get("SMTP_USER")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD")
    SMTP_USE_TLS = os.environ.get("SMTP_USE_TLS", "1") == "1"

    # --- Support / escalation contacts ---
    SUPPORT_EMAIL = os.environ.get("SUPPORT_EMAIL", "support@merti.io")
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@merti.io")
    MAIL_FROM = os.environ.get("MAIL_FROM", SUPPORT_EMAIL)
    EMAIL_DOMAIN = "merti.io"
