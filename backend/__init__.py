"""MERTI backend package: Flask application factory (BACKEND).

Wires together the config, the database, the route blueprints and the
frontend (templates + static files) into one Flask app."""
import os

from flask import Flask, render_template, request

from backend.config import Config, ROOT
from database.models import db, Message, ROLES
from backend.security import (current_user, get_csrf_token, verify_csrf,
                      is_impersonating, real_admin)


def create_app(config=Config):
    app = Flask(__name__,
                template_folder=os.path.join(ROOT, "frontend", "templates"),
                static_folder=os.path.join(ROOT, "frontend", "static"))
    app.config.from_object(config)

    os.makedirs(os.path.join(ROOT, "database", "local"), exist_ok=True)

    db.init_app(app)

    from backend.routes.auth import auth_bp
    from backend.routes.main import main_bp
    from backend.routes.assessment import assess_bp
    from backend.routes.reviews import reviews_bp
    from backend.routes.messaging import mail_bp
    from backend.routes.files import files_bp
    for bp in (auth_bp, main_bp, assess_bp, reviews_bp, mail_bp, files_bp):
        app.register_blueprint(bp)

    @app.before_request
    def _csrf_guard():
        if request.endpoint == "static":
            return
        verify_csrf()

    @app.after_request
    def _headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        from backend.services import storage
        extra = " " + storage.origin() if storage.origin() else ""   # Supabase signed links
        resp.headers.setdefault(
            "Content-Security-Policy",
            f"default-src 'self'; img-src 'self' data: blob:{extra}; "
            f"media-src 'self' blob:{extra}; "
            "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'")
        return resp

    @app.route("/health")
    def health():
        """Deployment check: which database/storage are live (no secrets exposed)."""
        from sqlalchemy import text
        from flask import jsonify
        from backend.services import storage
        info = {"database": db.engine.dialect.name, "storage": storage.backend_name()}
        try:
            db.session.execute(text("SELECT 1"))
            info["status"] = "ok"
            return jsonify(info)
        except Exception as e:                       # noqa: BLE001
            info["status"] = "database unreachable"
            app.logger.error("Health check failed: %s", e)
            return jsonify(info), 503

    @app.context_processor
    def _inject():
        from backend.services.settings import cfg
        user = current_user()
        unread = 0
        if user:
            unread = Message.query.filter_by(recipient_id=user.id, is_read=False).count()
        return {"current_user": user, "csrf_token": get_csrf_token(),
                "unread_count": unread, "roles": ROLES,
                "impersonating": is_impersonating(), "real_admin": real_admin(),
                "support_email": cfg("SUPPORT_EMAIL"),
                "admin_email": cfg("ADMIN_EMAIL")}

    @app.errorhandler(403)
    def _forbidden(e):
        return render_template("layout/error.html", code=403,
                               message="You do not have access to that page."), 403

    @app.errorhandler(404)
    def _notfound(e):
        return render_template("layout/error.html", code=404, message="Page not found."), 404

    @app.errorhandler(400)
    def _badreq(e):
        return render_template("layout/error.html", code=400,
                               message=getattr(e, "description", "Bad request.")), 400

    with app.app_context():
        db.create_all()
        from database.seed import seed_all
        seed_all()
        from backend.services import storage
        app.logger.info("MERTI started - database: %s, file storage: %s",
                        db.engine.dialect.name, storage.backend_name())

    return app
