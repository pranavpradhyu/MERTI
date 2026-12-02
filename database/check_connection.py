"""Check the Supabase / PostgreSQL connection (DATABASE layer).

Run from the project root, with DATABASE_URL set:

    python -m database.check_connection

Prints which host/user it is using (never the password), whether it can connect,
and a plain-English hint if it can't.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import create_engine, text          # noqa: E402
from sqlalchemy.engine import make_url               # noqa: E402

from backend.config import _database_uri            # noqa: E402


def hint(msg):
    m = msg.lower()
    if "failed to resolve host" in m or "getaddrinfo" in m or "name or service not known" in m:
        return ("The host name could not be found. Re-copy the string from Supabase "
                "(Connect -> Session pooler) and make sure the password is in place of "
                "[YOUR-PASSWORD] with no square brackets.")
    if "password authentication failed" in m:
        return ("Wrong password. Reset it in Supabase: Project Settings -> Database -> "
                "Reset database password, then use the new one.")
    if "tenant or user not found" in m:
        return ("The pooler did not recognise the user. The user must look like "
                "postgres.<project-ref> (copy it from the Session pooler string).")
    if "timeout" in m or "timed out" in m or "network is unreachable" in m:
        return ("Could not reach the server. Use the Session pooler string (it works over "
                "IPv4); the 'Direct connection' address is often IPv6-only.")
    if "ssl" in m:
        return "SSL problem. Keep sslmode=require in the connection string."
    return "See the message above."


def main():
    if not os.environ.get("DATABASE_URL"):
        print("DATABASE_URL is not set - MERTI will use local SQLite (database/local/merti.db).")
        print("To check Supabase, set it first, e.g. in PowerShell:")
        print('  $env:DATABASE_URL="postgresql://postgres.<ref>:<password>@aws-...pooler.supabase.com:5432/postgres"')
        return 1
    url = make_url(_database_uri())
    print(f"Driver : {url.drivername}")
    print(f"Host   : {url.host}:{url.port}")
    print(f"User   : {url.username}")
    print(f"DB     : {url.database}")
    try:
        engine = create_engine(url, connect_args={"prepare_threshold": None})
        with engine.connect() as conn:
            version = conn.execute(text("select version()")).scalar()
        print("\nCONNECTED OK")
        print(version.split(",")[0])
        return 0
    except Exception as e:                           # noqa: BLE001
        msg = str(e).splitlines()[0]
        print("\nCONNECTION FAILED")
        print(msg)
        print("Hint:", hint(msg))
        return 2


if __name__ == "__main__":
    sys.exit(main())
