"""
Create the first dashboard user (there is no public sign-up on purpose).

    python -m scripts.create_admin --email owner@example.com --name "Owner" --role owner
"""
import argparse
import getpass
import sys

from app.auth import repository
from app.auth.models import AdminRole
from app.core.database import SessionLocal
from app.core.security import hash_password

# make sure all models are registered
from app import models  # noqa: F401


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument(
        "--role",
        choices=[r.value for r in AdminRole],
        default=AdminRole.owner.value
    )
    parser.add_argument(
        "--password",
        help="optional; if omitted you will be prompted (safer: not in shell history)"
    )
    args = parser.parse_args()

    password = args.password or getpass.getpass("Password: ")

    if len(password) < 8:
        sys.exit("Password must be at least 8 characters.")

    with SessionLocal() as db:
        if repository.get_by_email(db, args.email):
            sys.exit(f"An admin with email {args.email} already exists.")

        repository.create(db, {
            "email": args.email,
            "full_name": args.name,
            "role": AdminRole(args.role),
            "password_hash": hash_password(password),
        })

        db.commit()

    print(f"Admin created: {args.email} ({args.role})")


if __name__ == "__main__":
    main()
