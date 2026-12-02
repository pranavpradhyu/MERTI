"""File storage service (BACKEND).

Stores user-generated files (profile pictures, resumes, interview recordings).

  * Supabase Storage  — when SUPABASE_URL and SUPABASE_SERVICE_KEY are set. Files go
    to a PRIVATE bucket and are only ever served through short-lived signed links,
    handed out by the login-protected /files route. This is what keeps uploads across
    Render deploys (Render's free disk is wiped on every restart).
  * Local disk (storage/) — fallback for local development.

Only the standard library is used (urllib), like the LLM client.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from flask import current_app

KINDS = ("uploads", "resumes", "recordings")
CONTENT_TYPES = {
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif",
    "webp": "image/webp", "pdf": "application/pdf", "txt": "text/plain",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "webm": "video/webm", "ogg": "audio/ogg", "mp4": "video/mp4",
    "wav": "audio/wav", "m4a": "audio/mp4",
}
_bucket_ready = False


class StorageError(ValueError):
    """Upload failed; the message is safe to show to the user."""


def _cfg(key, default=""):
    return (current_app.config.get(key) or default)


def is_remote():
    """True when Supabase Storage is configured."""
    return bool(_cfg("SUPABASE_URL") and _cfg("SUPABASE_SERVICE_KEY"))


def backend_name():
    return "supabase" if is_remote() else "local"


def origin():
    """The Supabase origin (for the Content-Security-Policy), or None."""
    return _cfg("SUPABASE_URL").rstrip("/") or None if is_remote() else None


def local_dir(kind):
    path = os.path.join(_cfg("STORAGE_FOLDER"), kind)
    os.makedirs(path, exist_ok=True)
    return path


def _headers(extra=None):
    key = _cfg("SUPABASE_SERVICE_KEY").strip()
    h = {"apikey": key, "user-agent": "MERTI/1.0"}
    if key.startswith("eyJ"):                 # legacy JWT-style service_role key
        h["authorization"] = "Bearer " + key
    h.update(extra or {})
    return h


def _request(method, path, body=None, headers=None, timeout=30):
    url = _cfg("SUPABASE_URL").rstrip("/") + "/storage/v1" + path
    req = urllib.request.Request(url, data=body, method=method, headers=_headers(headers))
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return json.loads(raw.decode()) if raw else {}


def _ensure_bucket():
    """Create the private bucket on first use (a 'already exists' reply is fine)."""
    global _bucket_ready
    if _bucket_ready:
        return
    bucket = _cfg("SUPABASE_BUCKET", "merti-files")
    body = json.dumps({"id": bucket, "name": bucket, "public": False}).encode()
    try:
        _request("POST", "/bucket", body, {"content-type": "application/json"})
    except urllib.error.HTTPError as e:
        if e.code not in (400, 409):          # 400/409 = bucket already exists
            raise
    _bucket_ready = True


def _object_path(kind, name):
    return urllib.parse.quote(f"{kind}/{name}", safe="/")


def put(kind, name, data, ext):
    """Store bytes as ``kind/name``. Raises StorageError if Supabase rejects it."""
    if kind not in KINDS:
        raise ValueError("unknown storage kind")
    if not is_remote():
        with open(os.path.join(local_dir(kind), name), "wb") as fh:
            fh.write(data)
        return name
    try:
        _ensure_bucket()
        bucket = _cfg("SUPABASE_BUCKET", "merti-files")
        _request("POST", f"/object/{bucket}/{_object_path(kind, name)}", data,
                 {"content-type": CONTENT_TYPES.get(ext, "application/octet-stream"),
                  "x-upsert": "true"})
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="ignore")[:200]
        current_app.logger.error("Supabase Storage upload failed: HTTP %s %s", e.code, detail)
        raise StorageError("File storage rejected the upload. Please try again or contact support.")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        current_app.logger.error("Supabase Storage unreachable: %s", e)
        raise StorageError("File storage is unreachable right now. Please try again shortly.")
    return name


def signed_url(kind, name, expires=300):
    """A short-lived link to a private object, or None if it can't be created."""
    bucket = _cfg("SUPABASE_BUCKET", "merti-files")
    try:
        data = _request("POST", f"/object/sign/{bucket}/{_object_path(kind, name)}",
                        json.dumps({"expiresIn": expires}).encode(),
                        {"content-type": "application/json"}, timeout=15)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    link = data.get("signedURL") or data.get("signedUrl")
    if not link:
        return None
    if link.startswith("http"):
        return link
    return _cfg("SUPABASE_URL").rstrip("/") + "/storage/v1" + (
        link if link.startswith("/") else "/" + link)
