"""End-to-end smoke test (run from the project root):  python tests/smoke_test.py

Drives the real Flask app through the candidate journey with the test client:
landing -> login -> dashboard -> written phase -> AI interview -> report -> PDF,
then loads every admin page. Uses a throw-away SQLite database and no API key,
so the interview exercises the built-in fallback path.
"""
import os, re, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
# Set TEST_DATABASE_URL to run the same test against PostgreSQL / Supabase;
# otherwise a throw-away SQLite database is used.
_test_db = os.environ.pop("TEST_DATABASE_URL", None)
os.environ.pop("DATABASE_URL", None)
if _test_db:
    os.environ["DATABASE_URL"] = _test_db
os.environ.pop("GROQ_API_KEY", None)
os.environ.pop("ANTHROPIC_API_KEY", None)

from backend import create_app                       # noqa: E402
from backend.config import Config                    # noqa: E402
from content.bank import ASSESSMENT_TYPES            # noqa: E402

if not _test_db:
    tmp = tempfile.mkdtemp()
    Config.SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(tmp, "test.db")
print("database:", Config.SQLALCHEMY_DATABASE_URI.split("@")[-1].split("?")[0])
app = create_app()
app.testing = True


def client():
    c = app.test_client()
    def csrf():
        with c.session_transaction() as s:
            return s.get("csrf", "")
    return c, csrf


def login(c, csrf, email, pw):
    c.get("/login")
    r = c.post("/login", data={"email": email, "password": pw, "csrf_token": csrf()})
    assert r.status_code in (302, 303), f"login failed for {email}"


ANSWER = ("I would clarify the real question and break the problem into key drivers using an "
          "issue tree, form a hypothesis, isolate revenue versus cost, prioritise by impact, "
          "test with data, and recommend an action with an expected 15 percent improvement.")

c, csrf = client()
assert b"Start Assessment" in c.get("/").data;                       print("landing OK")
r = c.get("/login")
assert b"Welcome back" in r.data and b'id="themeToggle"' not in r.data; print("login OK (no toggle)")
# --- Email sign-up with 4-digit OTP verification, then sign in by email ---
rc, rcsrf = client()
rc.get("/register")
rc.post("/register", data={
    "first_name": "New", "last_name": "Candidate", "email": "newcand@example.com",
    "mobile": "9000000099", "role": "candidate", "password": "Password1",
    "confirm_password": "Password1", "consent": "on", "csrf_token": rcsrf()})
with rc.session_transaction() as s:
    code = (s.get("signup") or {}).get("code")
assert code and len(code) == 4, "signup OTP not issued"
r = rc.post("/verify-signup", data={"action": "verify", "code": code, "csrf_token": rcsrf()})
assert r.status_code in (302, 303), "OTP verification failed"
from database.models import User as _U     # noqa: E402
with app.app_context():
    assert _U.query.filter_by(email="newcand@example.com").first(), "user not persisted"
login(rc, rcsrf, "newcand@example.com", "Password1")
assert rc.get("/dashboard").status_code == 200
print("signup + email OTP + email login OK")

login(c, csrf, "candidate@merti.io", "candidate123")
d = c.get("/dashboard").data
assert b"Assessments &amp; Analysis" in d and b"Ask MERTI" not in d;  print("dashboard OK")

tk = next(k for k, v in ASSESSMENT_TYPES.items() if not v.get("resume"))
c.get(f"/assessment/instructions/{tk}")
r = c.post(f"/assessment/start/{tk}", data={"csrf_token": csrf()})
sid = int(re.search(r"/assessment/(\d+)", r.headers["Location"]).group(1))

# Single-page runner loads and stays on one page (no per-question navigation).
page = c.get(f"/assessment/{sid}").data
assert b"Save &amp; Next" in page and b'name="answer"' in page, "runner did not load"
print("runner page OK")

# Drive the JSON runner API: written answers, then interview answers, until done.
phase, written, interview, steps = "written", 0, 0, 0
while True:
    if phase == "written":
        st = c.post(f"/assessment/{sid}/answer",
                    data={"answer": ANSWER, "csrf_token": csrf()}).get_json()
        written += 1
    else:
        st = c.post(f"/assessment/{sid}/interview/answer",
                    data={"transcript": ANSWER, "csrf_token": csrf()}).get_json()
        interview += 1
    steps += 1
    assert steps < 40, "runner loop stuck"
    if st.get("done"):
        break
    phase = st["phase"]
assert written and interview, "expected both phases"
print(f"written phase OK ({written} answers); AI interview OK ({interview} questions)")

assert b"Download as PDF" in c.get(f"/report/{sid}").data;             print("report OK")
r = c.get(f"/report/{sid}/pdf")
assert r.mimetype == "application/pdf" and r.data[:4] == b"%PDF";      print("PDF OK")
for p in ("/me/assessments", "/resume/skills", "/messages", "/profile"):
    assert c.get(p).status_code == 200, p
print("candidate pages OK")

a, acsrf = client()
login(a, acsrf, "admin@merti.io", "admin123")
for p in ("/dashboard", "/admin/content", "/admin/reporting", "/admin/users", "/admin/config"):
    assert a.get(p).status_code == 200, p
print("admin pages OK")
print("\nALL SMOKE TESTS PASSED")
