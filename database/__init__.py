"""DATABASE layer: SQLAlchemy models + seed data.

  models.py  all tables (users, questions, sessions, reports, reviews, tasks, ...)
  seed.py    creates the demo users and the written-question bank on first run

Production DB = Supabase PostgreSQL (DATABASE_URL); local dev = SQLite in database/local/.
"""
