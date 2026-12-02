"""Protected file access (BACKEND / routes).

Every uploaded file (profile picture, resume, interview recording) is served through
here, so only logged-in users with the right role can open it:

  uploads    (profile pictures)  any signed-in user
  resumes                         the owner, or assessor / mentor / admin
  recordings (interview answers)  the candidate who made it, or assessor / mentor / admin

With Supabase Storage the visitor is redirected to a 5-minute signed link; locally
the file is sent from disk.
"""
import os

from flask import Blueprint, abort, redirect, send_from_directory

from backend.security import login_required, current_user
from backend.services import storage
from database.models import User, SessionItem

files_bp = Blueprint("files", __name__)

STAFF = ("assessor", "mentor", "admin")


def _allowed(kind, name, viewer):
    if kind == "uploads":
        return True
    if viewer.role in STAFF:
        return True
    if kind == "resumes":
        return User.query.filter_by(id=viewer.id, resume_file=name).first() is not None
    if kind == "recordings":
        item = SessionItem.query.filter_by(recording=name).first()
        return bool(item and item.session.user_id == viewer.id)
    return False


@files_bp.route("/files/<kind>/<path:name>")
@login_required
def serve(kind, name):
    if kind not in storage.KINDS or "/" in name or ".." in name:
        abort(404)
    if not _allowed(kind, name, current_user()):
        abort(403)
    if storage.is_remote():
        link = storage.signed_url(kind, name)
        if not link:
            abort(404)
        return redirect(link)
    folder = storage.local_dir(kind)
    if not os.path.isfile(os.path.join(folder, name)):
        abort(404)
    return send_from_directory(folder, name)
