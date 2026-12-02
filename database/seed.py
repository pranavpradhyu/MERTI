"""Seed the written-prompt bank and demo accounts. Idempotent."""
import json

from database.models import db, User, Question
from content.bank import WRITTEN_PROMPTS, competency_name

DEMO_USERS = [
    ("candidate", "Priya", "Sharma", "candidate", "candidate123", "9000000001"),
    ("assessor", "Arjun", "Mehta", "assessor", "assessor123", "9000000002"),
    ("mentor", "Nadia", "Rao", "mentor", "mentor123", "9000000003"),
    ("admin", "Sam", "Kapoor", "admin", "admin123", "9000000004"),
]


def seed_all():
    if Question.query.first() is None:
        for comp, prompts in WRITTEN_PROMPTS.items():
            skill = competency_name(comp)
            for p in prompts:
                db.session.add(Question(
                    competency=comp, skill=skill, difficulty=p["difficulty"],
                    text=p["text"], model_points_json=json.dumps(p.get("points", [])),
                ))
        db.session.commit()

    if User.query.first() is None:
        for username, fn, ln, role, pw, mob in DEMO_USERS:
            u = User(username=username, first_name=fn, last_name=ln,
                     email=f"{username}@merti.io", role=role, mobile=mob,
                     consent=True)
            u.set_password(pw)
            db.session.add(u)
        db.session.commit()
