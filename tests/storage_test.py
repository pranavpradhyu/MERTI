"""Supabase Storage integration test (run from the project root):  python tests/storage_test.py

Starts a tiny fake Supabase Storage server (bucket create / upload / sign / download),
points MERTI at it, then uploads a profile picture, a resume and an interview recording
through the real routes and checks the private-bucket rules:
  * files really land in the "bucket" and come back byte-for-byte via signed links
  * a different candidate cannot open someone else's resume or recording (403)
  * logged-out visitors are sent to login
  * staff can open resumes and recordings
  * the Content-Security-Policy allows the storage origin
Optionally set TEST_DATABASE_URL to run it against PostgreSQL.
"""
import io, json, os, re, sys, tempfile, threading, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_db = os.environ.pop("TEST_DATABASE_URL", None)
for k in ("DATABASE_URL", "GROQ_API_KEY", "ANTHROPIC_API_KEY"):
    os.environ.pop(k, None)
if _db:
    os.environ["DATABASE_URL"] = _db

BUCKET, OBJECTS, SEEN = {}, {}, []


class FakeSupabase(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, code, body=b"", ctype="application/json"):
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0); raw = self.rfile.read(n)
        SEEN.append((self.path, self.headers.get("apikey"), self.headers.get("x-upsert")))
        if self.path == "/storage/v1/bucket":
            if "merti-files" in BUCKET:
                return self._send(400, b'{"error":"Duplicate","message":"already exists"}')
            BUCKET["merti-files"] = True
            return self._send(200, b"{}")
        m = re.match(r"/storage/v1/object/sign/([^/]+)/(.+)$", self.path)
        if m:
            key = m.group(2)
            if key not in OBJECTS:
                return self._send(404, b'{"message":"not found"}')
            return self._send(200, json.dumps(
                {"signedURL": f"/object/sign/{m.group(1)}/{key}?token=t0k"}).encode())
        m = re.match(r"/storage/v1/object/([^/]+)/(.+)$", self.path)
        if m:
            OBJECTS[m.group(2)] = raw
            return self._send(200, b'{"Key":"ok"}')
        self._send(404)

    def do_GET(self):
        m = re.match(r"/storage/v1/object/sign/([^/]+)/([^?]+)\?token=t0k$", self.path)
        if m and m.group(2) in OBJECTS:
            return self._send(200, OBJECTS[m.group(2)], "application/octet-stream")
        self._send(403, b"bad token")


srv = HTTPServer(("127.0.0.1", 0), FakeSupabase)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"

from backend import create_app                    # noqa: E402
from backend.config import Config                 # noqa: E402
from database.models import db, User, SessionItem  # noqa: E402

Config.SUPABASE_URL = BASE
Config.SUPABASE_SERVICE_KEY = "eyJ.fake.service-role-key"
Config.SUPABASE_BUCKET = "merti-files"
if not _db:
    Config.SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "t.db")
Config.STORAGE_FOLDER = tempfile.mkdtemp()        # must stay EMPTY if Supabase is used
app = create_app(); app.testing = True

with app.app_context():
    other = User(username="other", email="o@x.io", first_name="Oth", last_name="Er", mobile="9999999999", role="candidate")
    other.set_password("other12345"); db.session.add(other); db.session.commit()


def new_client():
    c = app.test_client()
    def tok():
        with c.session_transaction() as s: return s.get("csrf", "")
    return c, tok


def login(c, tok, u, p):
    c.get("/login"); r = c.post("/login", data={"email": u, "password": p, "csrf_token": tok()})
    assert r.status_code in (302, 303), u


def fetch(url):
    return urllib.request.urlopen(url).read()


PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 64
PDF = b"Pranav V. Python, SQL, machine learning, Flask. Led a consulting analytics project."
REC = b"\x1aE\xdf\xa3-webm-recording-bytes"

c, tok = new_client(); login(c, tok, "candidate@merti.io", "candidate123")
r = c.post("/profile/edit", data={"csrf_token": tok(), "first_name": "Priya", "last_name": "Sharma",
           "email": "priya@example.com", "picture": (io.BytesIO(PNG), "me.png")},
           content_type="multipart/form-data")
assert r.status_code in (302, 303), ("profile", r.status_code)
r = c.post("/resume/upload", data={"csrf_token": tok(), "resume": (io.BytesIO(PDF), "cv.txt")},
           content_type="multipart/form-data")
assert r.status_code in (302, 303), ("resume", r.status_code)
with app.app_context():
    me = User.query.filter_by(username="candidate").first()
    pic, cv = me.picture, me.resume_file
    assert pic and cv, "filenames saved"
    skills = me.resume_skills
assert f"uploads/{pic}" in OBJECTS and f"resumes/{cv}" in OBJECTS, list(OBJECTS)
assert skills, "skills still extracted from the uploaded resume"
assert os.listdir(Config.STORAGE_FOLDER) == [], "nothing may be written to local disk"
assert all(k == "eyJ.fake.service-role-key" for _, k, _ in SEEN) and ("x-upsert" or True)
print("upload picture + resume -> Supabase bucket OK; skills extracted:", skills[:3])

# record a full interview to produce a recording
from content.bank import ASSESSMENT_TYPES
tk = next(k for k, v in ASSESSMENT_TYPES.items() if not v.get("resume"))
c.get(f"/assessment/instructions/{tk}")
sid = int(re.search(r"/assessment/(\d+)", c.post(f"/assessment/start/{tk}", data={"csrf_token": tok()}).headers["Location"]).group(1))
ANS = "I would break the problem into drivers, test a hypothesis with data and recommend an action with a measurable 15 percent result."
# Written phase via the JSON runner API, until the interview phase begins.
st = {"phase": "written"}
for _ in range(30):
    st = c.post(f"/assessment/{sid}/answer", data={"answer": ANS, "csrf_token": tok()}).get_json()
    if st.get("done") or st.get("phase") == "interview":
        break
# First interview answer carries the recording we assert on.
c.post(f"/assessment/{sid}/interview/answer", data={"transcript": ANS, "csrf_token": tok(),
       "recording": (io.BytesIO(REC), "a.webm")}, content_type="multipart/form-data")
with app.app_context():
    rec = SessionItem.query.filter(SessionItem.recording.isnot(None)).first().recording
assert f"recordings/{rec}" in OBJECTS and OBJECTS[f"recordings/{rec}"] == REC
print("interview recording -> Supabase bucket OK")

# owner opens everything through signed links
for kind, name, want in (("uploads", pic, PNG), ("resumes", cv, PDF), ("recordings", rec, REC)):
    r = c.get(f"/files/{kind}/{name}")
    assert r.status_code == 302 and r.headers["Location"].startswith(BASE + "/storage/v1/object/sign/"), (kind, r.status_code)
    assert "token=" in r.headers["Location"] and fetch(r.headers["Location"]) == want
print("owner -> signed link -> exact bytes OK (picture, resume, recording)")
assert BASE in c.get("/").headers.get("Content-Security-Policy", "") or BASE in c.get("/dashboard").headers["Content-Security-Policy"]
print("CSP allows the storage origin OK")

# access control
anon = app.test_client()
assert anon.get(f"/files/resumes/{cv}").status_code in (302, 303), "anonymous must go to login"
o, otok = new_client(); login(o, otok, "o@x.io", "other12345")
assert o.get(f"/files/resumes/{cv}").status_code == 403, "other candidate must not see resume"
assert o.get(f"/files/recordings/{rec}").status_code == 403, "other candidate must not see recording"
assert o.get(f"/files/uploads/{pic}").status_code == 302, "avatars are visible to signed-in users"
a, atok = new_client(); login(a, atok, "assessor@merti.io", "assessor123")
assert a.get(f"/files/resumes/{cv}").status_code == 302 and a.get(f"/files/recordings/{rec}").status_code == 302
assert c.get("/files/resumes/..%2Fsecret").status_code in (404, 403) and c.get("/files/bogus/x").status_code == 404
print("access rules OK (anonymous->login, other candidate 403, assessor allowed, traversal blocked)")

# failure path: Supabase down -> friendly message, no crash
Config.SUPABASE_URL = "http://127.0.0.1:9"; app.config["SUPABASE_URL"] = "http://127.0.0.1:9"
r = c.post("/profile/edit", data={"csrf_token": tok(), "first_name": "Priya", "last_name": "Sharma",
           "email": "priya@example.com", "picture": (io.BytesIO(PNG), "me2.png")},
           content_type="multipart/form-data", follow_redirects=True)
assert r.status_code == 200 and b"unreachable" in r.data, r.status_code
print("storage outage handled with a friendly message OK")

# health endpoint
app.config["SUPABASE_URL"] = BASE
h = app.test_client().get("/health").get_json()
assert h == {"database": h["database"], "storage": "supabase", "status": "ok"}, h
print("/health ->", h)
print("\nALL STORAGE TESTS PASSED")
