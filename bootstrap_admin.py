#!/usr/bin/env python3
"""
Bootstrap script: create the first admin user.

Usage (with venv activated):
    python bootstrap_admin.py
    python bootstrap_admin.py --username admin --password changeme --email admin@afras.local
"""
import argparse
import sys
from datetime import datetime, timezone
from uuid import uuid4

# Ensure the project root is on the path
import os
sys.path.insert(0, os.path.dirname(__file__))

from backend.database import SessionLocal, engine, Base
from backend.models import *  # noqa — register all models
from backend.models.user import User
from backend.utils.auth import hash_password


def main():
    parser = argparse.ArgumentParser(description="Create first AFRAS admin account.")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", default="changeme123")
    parser.add_argument("--email", default="admin@afras.local")
    parser.add_argument("--name", default="System Admin")
    args = parser.parse_args()

    # Ensure tables exist
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        existing = db.query(User).filter_by(username=args.username).first()
        if existing:
            print(f"[SKIP] User '{args.username}' already exists.")
            return

        user = User(
            id=str(uuid4()),
            username=args.username,
            email=args.email,
            full_name=args.name,
            hashed_password=hash_password(args.password),
            role="admin",
            is_active=True,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        db.add(user)
        db.commit()
        print(f"[OK] Admin user created:")
        print(f"     Username : {args.username}")
        print(f"     Password : {args.password}")
        print(f"     Email    : {args.email}")
        print(f"     UUID     : {user.id}")
        print()
        print("⚠  Change the password immediately in production!")
    finally:
        db.close()


if __name__ == "__main__":
    main()
