"""Runtime configuration: DB-backed settings that override config defaults.

The administrator edits these from the Configuration page; everything falls
back to the values in config.py when nothing has been set.
"""
from flask import current_app

from database.models import db, Setting

# key -> (human label, type, help)
EDITABLE = {
    "WRITTEN_QUESTIONS":      ("Written questions per assessment", "int",
                               "How many adaptive written questions a candidate answers."),
    "WRITTEN_QUESTION_TIME":  ("Time per written question (seconds)", "int",
                               "Per-question timer for the written phase."),
    "INTERVIEW_QUESTIONS":    ("AI interview questions", "int",
                               "How many questions the AI interview asks."),
    "INTERVIEW_QUESTION_TIME":("Time per interview question (seconds)", "int",
                               "Per-question timer for the AI interview."),
    "ASSESSMENT_TIME_LIMIT":  ("Overall time limit (seconds)", "int",
                               "Hard deadline for the whole assessment."),
    "INTERVIEW_ENABLED":      ("AI interview enabled", "bool",
                               "Turn the AI interview phase on or off platform-wide."),
    "OTP_DEMO_MODE":          ("Show OTP on screen (demo)", "bool",
                               "Demo only — display the reset OTP instead of sending by SMS."),
    "REGISTRATION_ROLES":     ("Self-registration roles", "csv",
                               "Which roles the public sign-up page may create."),
    "SUPPORT_EMAIL":          ("Support email", "str", "Shown to candidates who hit trouble."),
    "ADMIN_EMAIL":            ("Administrator email", "str", "Escalation contact."),
}


def _coerce(ktype, raw):
    if ktype == "int":
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None
    if ktype == "bool":
        return str(raw).strip().lower() in ("1", "true", "yes", "on")
    if ktype == "csv":
        return [p.strip() for p in str(raw).split(",") if p.strip()]
    return raw


def cfg(key):
    """Current value: DB override if present, else config.py default."""
    row = db.session.get(Setting, key)
    ktype = EDITABLE.get(key, (None, "str", None))[1]
    if row is not None and row.value not in (None, ""):
        val = _coerce(ktype, row.value)
        if val is not None:
            return val
    default = current_app.config.get(key)
    if key == "REGISTRATION_ROLES" and default is None:
        return ["candidate"]
    return default


def set_cfg(key, raw):
    row = db.session.get(Setting, key)
    if row is None:
        row = Setting(key=key)
        db.session.add(row)
    row.value = raw
    db.session.commit()


def editable_view():
    """List of dicts describing each editable setting + its current value."""
    out = []
    for key, (label, ktype, help_text) in EDITABLE.items():
        val = cfg(key)
        if ktype == "csv" and isinstance(val, list):
            val = ", ".join(val)
        out.append({"key": key, "label": label, "type": ktype,
                    "help": help_text, "value": val})
    return out
