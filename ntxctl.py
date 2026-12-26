#!/usr/bin/env python3
"""NOORTECH Termux Toolkit CLI; read-only by contract."""
import argparse
import json
import sys
from ntx.core import doctor, storage_audit, project_audit, git_audit, backup_audit, evidence


def emit(data):
    print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))
    if isinstance(data, dict):
        statuses = set()
        if isinstance(data.get("status"), str):
            statuses.add(data["status"])
        for key in ("required", "files", "paths", "tree", "findings"):
            items = data.get(key)
            if isinstance(items, (list, tuple)):
                for item in items:
                    if isinstance(item, dict) and isinstance(item.get("status"), str):
                        statuses.add(item["status"])
        probes = data.get("probes", {})
        if isinstance(probes, dict):
            statuses.update(v for v in probes.values() if isinstance(v, str))
        if not statuses or not statuses.issubset({"PASS", "FAIL", "UNKNOWN", "WARN"}):
            return 2
        if "FAIL" in statuses:
            return 1
        if "UNKNOWN" in statuses:
            return 2
        if "WARN" in statuses:
            return 1
        return 0
    return 2


def main():
    parser = argparse.ArgumentParser(prog="ntxctl", description="Read-only Termux diagnostics and QA evidence")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    p = sub.add_parser("storage-audit")
    p.add_argument("paths", nargs="+")
    p = sub.add_parser("project-audit")
    p.add_argument("project")
    p.add_argument("--required", action="append", default=[])
    p.add_argument("--max-depth", type=int, default=4)
    p = sub.add_parser("git-audit")
    p.add_argument("project")
    p = sub.add_parser("backup-audit")
    p.add_argument("archive")
    p = sub.add_parser("evidence")
    p.add_argument("--file", action="append", required=True)
    args = parser.parse_args()

    if args.command == "doctor":
        data = doctor()
    elif args.command == "storage-audit":
        data = storage_audit(args.paths)
    elif args.command == "project-audit":
        if args.max_depth < 0 or args.max_depth > 12:
            parser.error("--max-depth must be between 0 and 12")
        data = project_audit(args.project, args.required, args.max_depth)
    elif args.command == "git-audit":
        data = git_audit(args.project)
    elif args.command == "backup-audit":
        data = backup_audit(args.archive)
    elif args.command == "evidence":
        data = evidence(args.file)
    else:
        parser.error("unsupported command")
    return emit(data)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("INTERRUPTED", file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
