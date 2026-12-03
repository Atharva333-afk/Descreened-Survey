import argparse
import json
from pathlib import Path
import sqlite3
import sys

import uvicorn

from .app import create_app
from .config import BUNDLED_REPORT, Settings
from .db import migrate
from .operations import backup, export_live, set_open, status
from .retention import prune_answers


def main(argv=None):
    parser = argparse.ArgumentParser(description="Descreened survey CLI")
    commands = parser.add_subparsers(dest="command", required=True)

    serve = commands.add_parser("serve", help="Serve the live survey application")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", default=8000, type=int)

    for name in ("migrate", "status", "pause", "resume"):
        commands.add_parser(name)

    for name in ("backup", "export-live"):
        cmd = commands.add_parser(name)
        cmd.add_argument("target", type=Path)

    prune = commands.add_parser("prune-answers", help="Prune published answer bodies")
    prune.add_argument("--before", required=True, metavar="YYYY-MM-DD")
    prune.add_argument("--apply", action="store_true")

    args = parser.parse_args(argv)
    settings = Settings.from_env()

    if args.command == "serve":
        uvicorn.run(
            create_app(settings),
            host=args.host,
            port=args.port,
            proxy_headers=bool(settings.trusted_proxies),
            forwarded_allow_ips=list(settings.trusted_proxies),
            access_log=False,
        )
        return

    if args.command != "migrate" and not settings.live_db.is_file():
        parser.exit(2, "No live database exists here. Start the service or run migrate first.\n")

    if args.command == "migrate":
        migrate(settings.live_db)
    elif args.command in ("pause", "resume"):
        set_open(settings.live_db, args.command == "resume")
    elif args.command == "prune-answers":
        print(json.dumps(prune_answers(settings.live_db, args.before, apply=args.apply), indent=2))
    elif args.command == "backup":
        backup(settings.live_db, args.target)
    elif args.command == "export-live":
        export_live(settings.live_db, args.target)

    if args.command in ("migrate", "status", "pause", "resume"):
        print(json.dumps(status(settings.live_db), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as exc:
        print(f"Operation failed: {exc}", file=sys.stderr)
        sys.exit(1)
