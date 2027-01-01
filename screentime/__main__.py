import argparse
import os
import sqlite3
import sys

import uvicorn

from .app import create_app
from .config import Settings
from .db import migrate


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(prog="python -m screentime")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Serve the live questionnaire and aggregate results")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", default=8000, type=int)
    commands.add_parser("migrate")
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    if args.command == "serve":
        uvicorn.run(create_app(settings), host=args.host, port=args.port,
                    proxy_headers=bool(settings.trusted_proxies), forwarded_allow_ips=list(settings.trusted_proxies),
                    access_log=False)
        return
    migrate(settings.live_db)


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as exc:
        print(f"Operation failed: {exc}", file=sys.stderr)
        sys.exit(1)