"""MERTI — entry point (run with `python app.py` or `gunicorn app:app`).

The real application lives in the `backend/` package; this file only builds it.
"""
import os

from backend import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
