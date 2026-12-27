"""NOORTECH Termux Toolkit CLI; read-only by contract."""
import argparse
import json
import sys

from ntx.core import (
    backup_audit,
    doctor,
    evidence,
    git_audit,
    project_audit,
    storage_audit,
)


def _collect_statuses(data):
    """Collect status fields recursively and direct probes values."""
    statuses = []
    invalid = False
    found = False
    pending = [data]

    while pending:
        current = pending.pop()

        if isinstance(current, dict):
            for key, value in current.items():
                if key == "probe":
                    # Singular probe is diagnostic detail, not an exit status.
                    continue

                if key == "status":
                    found = True
                    if not isinstance(value, str):
                        invalid = True
                    else:
                        statuses.append(value)

                elif key == "probes":
                    if not isinstance(value, dict):
                        invalid = True
                    else:
                        for probe_status in value.values():
                            found = True
                            if not isinstance(probe_status, str):
                                invalid = True
                            else:
                                statuses.append(probe_status)

                if isinstance(value, (dict, list, tuple)):
                    pending.append(value)

        elif isinstance(current, (list, tuple)):
            pending.extend(current)

    allowed = {"PASS", "FAIL", "UNKNOWN", "WARN"}

    if not found or invalid or any(status not in allowed for status in statuses):
        return None

    return statuses


def emit(data):
    print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))

    if not isinstance(data, dict):
        return 2

    statuses = _collect_statuses(data)

    if statuses is None:
        return 2

    # Preserve the project's established FAIL-first exit-code contract.
    if "FAIL" in statuses:
        return 1
    if "UNKNOWN" in statuses:
        return 2
    if "WARN" in statuses:
        return 1

    return 0


def main():
    parser = argparse.ArgumentParser(
        prog="ntxctl",
        description="Read-only Termux diagnostics and QA evidence",
    )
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
    p.add_argument(
        "--root",
        default=None,
        help="Optional trusted directory anchor for relative archive path",
    )

    p = sub.add_parser("evidence")
    p.add_argument("--file", action="append", required=True)
    p.add_argument(
        "--root",
        default=None,
        help="Optional trusted directory anchor for relative file paths",
    )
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
        data = backup_audit(args.archive, anchor=args.root)
    elif args.command == "evidence":
        data = evidence(args.file, anchor=args.root)
    else:
        parser.error("unsupported command")
    return emit(data)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("INTERRUPTED", file=sys.stderr)
        sys.exit(130)
    except Exception as exc:  # noqa: BLE001 - Fail-closed CLI boundary
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
