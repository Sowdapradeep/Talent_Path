"""Server commands for a real deployment.

  python -m app.admin_cli invite-admin EMAIL   prints a one-time link to create the first administrator
  python -m app.admin_cli wipe --yes           drops and recreates every table (removes all data, including demo data)
"""
from __future__ import annotations

import sys

from app.core import accounts
from app.db.models import Base
from app.db.session import SessionLocal, engine


def main(argv: list[str]) -> int:
    """Command line for the server operator: 'invite-admin EMAIL' prints a one-time invite link for the first
    administrator; 'wipe --yes' recreates all tables empty. Returns the exit code.
    """
    if len(argv) == 2 and argv[0] == "invite-admin":
        with SessionLocal() as db:
            raw = accounts.bootstrap_admin(db, argv[1])
            db.commit()
        print(accounts.invite_link(raw))
        return 0
    if argv == ["wipe", "--yes"]:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        print("all tables recreated (empty)")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
