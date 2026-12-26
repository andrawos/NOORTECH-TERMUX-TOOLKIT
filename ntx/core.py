#!/usr/bin/env python3
"""Read-only NOORTECH Termux audit primitives."""
from __future__ import annotations

import hashlib
import os
import platform
import shutil
import stat
import subprocess
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def status(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def run_readonly(argv: list[str], cwd: Path | None = None, timeout: int = 8):
    """Run a fixed argv without a shell; return UNKNOWN if unavailable."""
    exe = shutil.which(argv[0])
    if not exe:
        return {"status": "UNKNOWN", "reason": f"{argv[0]} not installed"}
    try:
        p = subprocess.run(
            [exe, *argv[1:]], cwd=str(cwd) if cwd else None,
            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, check=False,
        )
        return {
            "status": "PASS" if p.returncode == 0 else "FAIL",
            "exit_code": p.returncode,
            "stdout": p.stdout.strip(),
            "stderr": p.stderr.strip(),
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "UNKNOWN", "reason": str(exc)}


def doctor() -> dict:
    prefix = os.environ.get("PREFIX")
    home = os.environ.get("HOME")
    termux_marker = Path("/data/data/com.termux").is_dir()
    git_path = shutil.which("git") or "UNKNOWN"
    df_path = shutil.which("df") or "UNKNOWN"
    tm_status = status(termux_marker)
    ok_env = all([git_path != "UNKNOWN" and os.access(git_path, os.X_OK), df_path != "UNKNOWN" and os.access(df_path, os.X_OK), prefix and Path(prefix).is_dir() and os.access(prefix, os.R_OK | os.X_OK), home and Path(home).is_dir() and os.access(home, os.R_OK | os.X_OK)])
    android_ok = bool(os.environ.get("ANDROID_ROOT") and Path(os.environ["ANDROID_ROOT"]).is_dir())
    overall = "UNKNOWN" if not ok_env else "WARN" if (tm_status != "PASS" or not android_ok) else "PASS"
    return {
        "utc": utc_now(),
        "status": overall,
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "android_release": os.environ.get("ANDROID_ROOT", "UNKNOWN"),
        "termux_marker": tm_status,
        "prefix": {"value": prefix or "UNKNOWN", "exists": Path(prefix).is_dir() if prefix else False},
        "home": {"value": home or "UNKNOWN", "exists": Path(home).is_dir() if home else False},
        "git": git_path,
        "df": df_path,
    }


def path_record(path: Path) -> dict:
    raw = str(path)
    try:
        st = path.lstat()
    except FileNotFoundError:
        return {"path": raw, "status": "UNKNOWN", "reason": "NOT_FOUND"}
    except OSError as exc:
        return {"path": raw, "status": "UNKNOWN", "reason": str(exc)}
    is_link = stat_is_symlink(st.st_mode)
    return {
        "path": raw,
        "status": "PASS",
        "type": "symlink" if is_link else "directory" if path.is_dir() else "file" if path.is_file() else "other",
        "symlink": is_link,
        "mode": oct(st.st_mode & 0o777),
        "size": st.st_size,
    }


def stat_is_symlink(mode: int) -> bool:
    import stat
    return stat.S_ISLNK(mode)


def storage_audit(paths: Iterable[str]) -> dict:
    records = []
    for item in paths:
        p = Path(item).expanduser()
        rec = path_record(p)
        if rec.get("status") == "PASS" and not rec.get("symlink"):
            try:
                usage = shutil.disk_usage(p if p.is_dir() else p.parent)
                rec["disk"] = {
                    "total_bytes": usage.total,
                    "used_bytes": usage.used,
                    "free_bytes": usage.free,
                }
            except OSError as exc:
                rec["disk"] = {"status": "UNKNOWN", "reason": str(exc)}
        records.append(rec)
    return {"utc": utc_now(), "paths": records}


def project_audit(project: str, required: Iterable[str], max_depth: int = 4) -> dict:
    if max_depth < 0 or max_depth > 12:
        raise ValueError("max_depth must be between 0 and 12")
    root = Path(project).expanduser()
    root_record = path_record(root)
    if root_record.get("status") != "PASS" or root_record.get("symlink") or root_record.get("type") != "directory":
        return {"utc": utc_now(), "project": str(root), "root": root_record, "required": [], "tree": [], "status": "FAIL"}
    resolved_root = root.resolve()
    req = []
    for rel in required:
        candidate = root / rel
        relpath = Path(rel)
        if relpath.is_absolute() or ".." in relpath.parts:
            req.append({"path": rel, "status": "FAIL", "reason": "UNSAFE_RELATIVE_PATH"})
            continue
        cur = root
        parent_symlink = False
        for part in relpath.parts[:-1]:
            cur = cur / part
            if cur.is_symlink():
                parent_symlink = True
                break
        if parent_symlink or not candidate.resolve().is_relative_to(resolved_root):
            req.append({"path": str(candidate), "status": "FAIL", "reason": "UNSAFE_SYMLINK_TRAVERSAL"})
            continue
        rec = path_record(candidate)
        rec["required"] = True
        # A required artifact absent or symlinked is a failed requirement.
        if rec.get("reason") == "NOT_FOUND":
            rec["status"] = "FAIL"
            rec["reason"] = "REQUIRED_FILE_MISSING"
        elif rec.get("symlink"):
            rec["status"] = "FAIL"
            rec["reason"] = "REQUIRED_FILE_SYMLINK_REJECTED"
        elif rec.get("status") == "PASS" and rec.get("type") != "file":
            rec["status"] = "FAIL"
            rec["reason"] = "REQUIRED_NOT_A_REGULAR_FILE"
        req.append(rec)

    tree = []
    root_depth = len(root.parts)
    try:
        def on_err(e):
            tree.append({"path": str(e.filename or root), "status": "UNKNOWN", "reason": str(e)})
        for current, dirs, names in os.walk(root, topdown=True, followlinks=False, onerror=on_err):
            cur = Path(current)
            depth = len(cur.parts) - root_depth
            if depth >= max_depth:
                dirs[:] = []
            # Record symlinked directories, then prune them.
            kept = []
            for name in sorted(dirs):
                p = cur / name
                if p.is_symlink():
                    tree.append({"path": str(p), "type": "symlink-directory", "status": "WARN"})
                else:
                    kept.append(name)
            dirs[:] = kept
            for name in sorted(names):
                p = cur / name
                tree.append({"path": str(p), "type": "symlink-file" if p.is_symlink() else "file", "status": "WARN" if p.is_symlink() else "PASS"})
    except OSError as exc:
        tree.append({"path": str(root), "status": "UNKNOWN", "reason": str(exc)})
    has_fail = any(x["status"] == "FAIL" for x in req)
    has_unknown = any(x.get("status") == "UNKNOWN" for x in (*req, *tree))
    has_warn = any(x.get("status") == "WARN" for x in (*req, *tree))
    overall = "FAIL" if has_fail else "UNKNOWN" if has_unknown else "WARN" if has_warn else "PASS"
    return {"utc": utc_now(), "project": str(root), "root": root_record, "required": req, "tree": tree, "status": overall}


def git_audit(project: str) -> dict:
    root = Path(project).expanduser()
    if not root.is_dir() or root.is_symlink():
        return {"utc": utc_now(), "status": "UNKNOWN", "reason": "PROJECT_NOT_A_REAL_DIRECTORY"}
    top = run_readonly(["git", "rev-parse", "--show-toplevel"], cwd=root)
    if top["status"] != "PASS":
        return {"utc": utc_now(), "status": "UNKNOWN", "reason": "NOT_A_GIT_REPOSITORY", "probe": top}
    branch = run_readonly(["git", "branch", "--show-current"], cwd=root)
    commit = run_readonly(["git", "rev-parse", "HEAD"], cwd=root)
    porcelain = run_readonly(["git", "status", "--porcelain=v1", "--untracked-files=all"], cwd=root)
    probes = {"branch": branch["status"], "commit": commit["status"], "status": porcelain["status"]}
    overall = "FAIL" if "FAIL" in probes.values() else "UNKNOWN" if "UNKNOWN" in probes.values() else "PASS"
    return {
        "utc": utc_now(), "status": overall,
        "root": top.get("stdout"), "branch": branch.get("stdout"),
        "commit": commit.get("stdout"), "working_tree": porcelain.get("stdout"),
        "working_tree_clean": (porcelain.get("stdout") == "") if porcelain.get("status") == "PASS" else None,
        "probes": probes,
    }


def _open_reg(p: Path):
    fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            os.close(fd)
            raise OSError("NOT_A_REGULAR_FILE")
        return os.fdopen(fd, "rb"), st
    except BaseException:
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def backup_audit(archive: str) -> dict:
    p = Path(archive).expanduser()
    try:
        stream, _ = _open_reg(p)
    except OSError as exc:
        return {"utc": utc_now(), "archive": str(p), "status": "UNKNOWN", "reason": str(exc)}
    findings = []
    try:
        with stream, tarfile.open(fileobj=stream, mode="r:*") as tf:
            for member in tf:
                name = member.name
                normalized = name.replace("\\", "/")
                parts = normalized.split("/")
                unsafe = normalized.startswith("/") or any(x == ".." for x in parts)
                if unsafe:
                    findings.append({"member": name, "finding": "PATH_TRAVERSAL_OR_ABSOLUTE_PATH", "status": "FAIL"})
                elif member.issym() or member.islnk():
                    findings.append({"member": name, "finding": "LINK_ENTRY_REQUIRES_REVIEW", "status": "WARN"})
                elif not (member.isfile() or member.isdir()):
                    findings.append({"member": name, "finding": "SPECIAL_ENTRY_REQUIRES_REVIEW", "status": "WARN"})
    except (tarfile.TarError, OSError) as exc:
        return {"utc": utc_now(), "archive": str(p), "status": "FAIL", "reason": f"ARCHIVE_READ_ERROR: {exc}"}
    overall = "FAIL" if any(x["status"] == "FAIL" for x in findings) else "WARN" if findings else "PASS"
    return {"utc": utc_now(), "archive": str(p), "status": overall, "findings": findings, "extracted": False}


def evidence(files: Iterable[str]) -> dict:
    records = []
    for item in files:
        p = Path(item).expanduser()
        try:
            stream, st = _open_reg(p)
            h = hashlib.sha256()
            with stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(chunk)
            records.append({"path": str(p), "status": "PASS", "size": st.st_size, "sha256": h.hexdigest()})
        except OSError as exc:
            records.append({"path": str(p), "status": "FAIL", "reason": str(exc)})
    return {"utc": utc_now(), "files": records}
