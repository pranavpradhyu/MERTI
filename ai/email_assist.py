"""AI email assistant (AI layer): drafts and polishes messages using templates."""
import re

# ---------------------------------------------------------------------------
# AI email drafting / polishing
# ---------------------------------------------------------------------------
def draft_email(intent, recipient_name="", sender_name="", tone="professional"):
    """Turn a short intent into a complete, professional email body."""
    intent = (intent or "").strip()
    if not intent:
        return ""
    greeting = f"Hi {recipient_name}," if recipient_name else "Hi,"
    # Expand the intent into a short structured body.
    body_core = intent[0].upper() + intent[1:]
    if not body_core.endswith((".", "!", "?")):
        body_core += "."
    lines = [
        greeting,
        "",
        f"I hope you're well. I'm writing regarding the following: {body_core}",
        "",
        "Please let me know if you'd like to discuss, or if there's anything you "
        "need from me to move this forward.",
        "",
        "Best regards,",
        sender_name or "",
    ]
    return "\n".join(l for l in lines).strip()


def polish_email(body, tone="professional"):
    """Lightly rewrite an existing draft to read more professionally."""
    body = (body or "").strip()
    if not body:
        return ""
    replacements = {
        r"\bcan't\b": "cannot", r"\bwon't\b": "will not", r"\bdon't\b": "do not",
        r"\bi'm\b": "I am", r"\bthanks\b": "thank you", r"\bhey\b": "Hello",
        r"\bwanna\b": "want to", r"\bgonna\b": "going to", r"\bASAP\b": "at your earliest convenience",
    }
    out = body
    for pat, rep in replacements.items():
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    # Ensure it opens with a greeting and closes politely.
    if not re.match(r"^(hi|hello|dear)\b", out.strip(), flags=re.IGNORECASE):
        out = "Hello,\n\n" + out
    if "regard" not in out.lower() and "best" not in out.lower():
        out = out.rstrip() + "\n\nBest regards,"
    return out
