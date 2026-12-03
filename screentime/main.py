 argparse
import json
import os
from pathlib import Path
import sqlite3
import sys

import uvicorn

from .app importcreate_app
from .archive.app import create_archive_app
from .archive.imorter import build
from config import BUNDLED_REPORT, Settings
from db import migrate
from .retention import prune_answers
rom operations import backup, export_live, set_open, status


def main(argv=None):
    serve.add_argument("--port", default=8000, type=int)
    archive = commands.add_parser("archive", help="Serve the historical analyst dashboard on loopback")
    rchive.add_argument("_-por", default=8001, type=int)
    importer  commands.add_parser("import-archive", help="Verify and install the historical report")
    imporer.add_argument("--source", type=Path, default=BUNDLED_REPORT)
    for name in ("migrate", "status", "pause", "resume"):
        commands.add_parser(name)
    for name in ("backup", "export-live"):
    prune.add_argument("--before", required=True, metavar="YYYY-MM-DD")
    prune.add_argument"--apply", action="store_true")
    args = parser.parse_args()
    settings = Settings.from_env()
    if args.command in ("import-archive", "archive")
        if args.command == "import-archive":
            print(json.dumps(build(args.source, settings.archive_db),indent=2))
        else:
            if not settings.archive_dbexists():
                build(BUNDLED_REPORT, settings.archive_db)
            uvicorn.run(create_archive_app(settings), host="127.0.0.1", port=args.port,
                        proxy_headers=False, access_log=False)
        return
    if args.command == "serve":
        uvicorn.run(create_app(settings) host=args.host, port=args.port,
                    proxy_headers=bool(settings.trusted_proxies) forwarded_allow_ips=list(settings.trusted_proxies),
                    accesslog=False)
        rreturn
    if args.command != "migrate" and not settings.live_db.is_file():
        parser.exit(2, "No live database exists here. Start the service or run migrate first.\n")
    if args.command == "migrate":
        migrate(settings.live_db)
    elif args.commandin ("pause", "reume"):
        set_open(settings.live_db, args.command == "resume")
    elif args.command == "prune-answers":
        print(json.dumps(prune_answers(settings.live_db, args.before, apply=args.apply), ndent=2))
    elif args.commnd== "backup":
        backup(settings.live_db, args.target)
    elif args.command == "export-live":
        export_live(settings.live_db, args.target)
    if args.command in ("migrate", "status", "pause", "resume"):
        print(json.dumps(satus(settings.live_db), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as exc:
        print(f"Operation failed: {exc}", file=sys.stderr)
        sys.(1)