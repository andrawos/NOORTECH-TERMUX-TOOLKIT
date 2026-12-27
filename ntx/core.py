"""Read-only NOORTECH Termux audit primitives."""

from __future__ import annotations

import errno
import hashlib
import lzma
import os
import platform
import shutil
import stat
import subprocess
import tarfile
import zlib
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def status(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def run_readonly(argv: list[str], cwd: Path | None = None, timeout: int = 8):
    """Run a fixed argv without a shell; return UNKNOWN if unavailable."""
    exe = shutil.which(argv[0])
    if not exe:
        return {"status": "UNKNOWN", "reason": f"{argv[0]} not installed"}
    try:
        p = subprocess.run(
            [exe, *argv[1:]],
            cwd=str(cwd) if cwd else None,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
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
    ok_env = all(
        [
            git_path != "UNKNOWN" and os.access(git_path, os.X_OK),
            df_path != "UNKNOWN" and os.access(df_path, os.X_OK),
            prefix and Path(prefix).is_dir() and os.access(prefix, os.R_OK | os.X_OK),
            home and Path(home).is_dir() and os.access(home, os.R_OK | os.X_OK),
        ]
    )
    android_root = os.environ.get("ANDROID_ROOT")
    android_ok = bool(android_root and Path(android_root).is_dir())
    if not ok_env:
        overall = "UNKNOWN"
    elif tm_status != "PASS" or not android_ok:
        overall = "WARN"
    else:
        overall = "PASS"
    return {
        "utc": utc_now(),
        "status": overall,
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "android_release": android_root or "UNKNOWN",
        "termux_marker": tm_status,
        "prefix": {
            "value": prefix or "UNKNOWN",
            "exists": Path(prefix).is_dir() if prefix else False,
        },
        "home": {
            "value": home or "UNKNOWN",
            "exists": Path(home).is_dir() if home else False,
        },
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
    is_link = stat.S_ISLNK(st.st_mode)
    if is_link:
        ptype = "symlink"
    elif path.is_dir():
        ptype = "directory"
    elif path.is_file():
        ptype = "file"
    else:
        ptype = "other"
    return {
        "path": raw,
        "status": "PASS",
        "type": ptype,
        "symlink": is_link,
        "mode": oct(st.st_mode & 0o777),
        "size": st.st_size,
    }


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


def _open_beneath(anchor: Path, relative: Path, *, follow_anchor: bool = False):
    """Open a regular file beneath a trusted directory via dir_fd + O_NOFOLLOW."""
    parts = relative.parts
    if relative.is_absolute() or not parts or ".." in parts or "." in parts:
        raise ValueError("UNSAFE_RELATIVE_PATH")

    dir_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    )
    file_flags = (
        os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    )

    # Only the anchor may be a caller-trusted symlink; nothing below it may.
    anchor_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    if not follow_anchor:
        anchor_flags |= getattr(os, "O_NOFOLLOW", 0)

    directory_fd = os.open(anchor, anchor_flags)
    try:
        for component in parts[:-1]:
            next_fd = os.open(component, dir_flags, dir_fd=directory_fd)
            os.close(directory_fd)
            directory_fd = next_fd

        file_fd = os.open(parts[-1], file_flags, dir_fd=directory_fd)
        try:
            file_stat = os.fstat(file_fd)
            if not stat.S_ISREG(file_stat.st_mode):
                raise OSError(errno.EINVAL, "NOT_A_REGULAR_FILE")
            return os.fdopen(file_fd, "rb"), file_stat
        except BaseException:
            try:
                os.close(file_fd)
            except OSError:
                pass
            raise
    finally:
        os.close(directory_fd)


def _open_reg(p: Path, anchor: Path | None = None):
    if anchor is not None:
        anchor_path = Path(anchor).expanduser()
        rel = p if not p.is_absolute() else p.relative_to(anchor_path)
        return _open_beneath(anchor_path, rel, follow_anchor=True)

    parent = p.parent if str(p.parent) else Path(".")
    name = p.name
    if not name or name in (".", ".."):
        raise ValueError("UNSAFE_RELATIVE_PATH")
    dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    file_flags = (
        os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    )
    directory_fd = os.open(parent, dir_flags)
    try:
        file_fd = os.open(name, file_flags, dir_fd=directory_fd)
        try:
            st = os.fstat(file_fd)
            if not stat.S_ISREG(st.st_mode):
                raise OSError(errno.EINVAL, "NOT_A_REGULAR_FILE")
            return os.fdopen(file_fd, "rb"), st
        except BaseException:
            try:
                os.close(file_fd)
            except OSError:
                pass
            raise
    finally:
        os.close(directory_fd)


def _classify_os_error(exc: OSError) -> str:
    if exc.errno in (errno.EACCES, errno.EPERM):
        return "UNKNOWN"
    return "FAIL"


def project_audit(project: str, required: Iterable[str], max_depth: int = 4) -> dict:
    if max_depth < 0 or max_depth > 12:
        raise ValueError("max_depth must be between 0 and 12")
    root = Path(project).expanduser()
    root_record = path_record(root)
    if (
        root_record.get("status") != "PASS"
        or root_record.get("symlink")
        or root_record.get("type") != "directory"
    ):
        return {
            "utc": utc_now(),
            "project": str(root),
            "root": root_record,
            "required": [],
            "tree": [],
            "status": "FAIL",
        }

    req = []
    for rel in required:
        candidate = root / rel
        relpath = Path(rel)
        rec = {"path": str(candidate), "required": True}
        try:
            stream, st = _open_beneath(root, relpath)
            with stream:
                rec["status"] = "PASS"
                rec["type"] = "file"
                rec["symlink"] = False
                rec["mode"] = oct(st.st_mode & 0o777)
                rec["size"] = st.st_size
        except ValueError:
            rec["path"] = rel
            rec["status"] = "FAIL"
            rec["reason"] = "UNSAFE_RELATIVE_PATH"
        except OSError as exc:
            if exc.errno == errno.ENOENT:
                rec["status"] = "FAIL"
                rec["reason"] = "REQUIRED_FILE_MISSING"
            elif exc.errno in (errno.ELOOP, errno.ENOTDIR):
                rec["status"] = "FAIL"
                rec["reason"] = "UNSAFE_SYMLINK_TRAVERSAL"
            elif exc.errno == errno.EISDIR or "NOT_A_REGULAR_FILE" in str(exc):
                rec["status"] = "FAIL"
                rec["reason"] = "REQUIRED_NOT_A_REGULAR_FILE"
            else:
                rec["status"] = _classify_os_error(exc)
                rec["reason"] = str(exc)
        req.append(rec)

    tree = []
    root_depth = len(root.parts)
    try:

        def on_err(e):
            tree.append(
                {
                    "path": str(e.filename or root),
                    "status": "UNKNOWN",
                    "reason": str(e),
                }
            )

        for current, dirs, names in os.walk(
            root, topdown=True, followlinks=False, onerror=on_err
        ):
            cur = Path(current)
            depth = len(cur.parts) - root_depth
            if depth >= max_depth:
                dirs[:] = []
            kept = []
            for name in sorted(dirs):
                p = cur / name
                if p.is_symlink():
                    tree.append(
                        {
                            "path": str(p),
                            "type": "symlink-directory",
                            "status": "WARN",
                        }
                    )
                else:
                    kept.append(name)
            dirs[:] = kept
            for name in sorted(names):
                p = cur / name
                is_sym = p.is_symlink()
                tree.append(
                    {
                        "path": str(p),
                        "type": "symlink-file" if is_sym else "file",
                        "status": "WARN" if is_sym else "PASS",
                    }
                )
    except OSError as exc:
        tree.append({"path": str(root), "status": "UNKNOWN", "reason": str(exc)})

    has_fail = any(x["status"] == "FAIL" for x in req)
    has_unknown = any(x.get("status") == "UNKNOWN" for x in (*req, *tree))
    has_warn = any(x.get("status") == "WARN" for x in (*req, *tree))
    if has_fail:
        overall = "FAIL"
    elif has_unknown:
        overall = "UNKNOWN"
    elif has_warn:
        overall = "WARN"
    else:
        overall = "PASS"
    return {
        "utc": utc_now(),
        "project": str(root),
        "root": root_record,
        "required": req,
        "tree": tree,
        "status": overall,
    }


def git_audit(project: str) -> dict:
    root = Path(project).expanduser()
    if not root.is_dir() or root.is_symlink():
        return {
            "utc": utc_now(),
            "status": "UNKNOWN",
            "reason": "PROJECT_NOT_A_REAL_DIRECTORY",
        }
    top = run_readonly(["git", "rev-parse", "--show-toplevel"], cwd=root)
    if top["status"] != "PASS":
        return {
            "utc": utc_now(),
            "status": "UNKNOWN",
            "reason": "NOT_A_GIT_REPOSITORY",
            "probe": top,
        }
    branch = run_readonly(["git", "branch", "--show-current"], cwd=root)
    commit = run_readonly(["git", "rev-parse", "HEAD"], cwd=root)
    porcelain = run_readonly(
        ["git", "status", "--porcelain=v1", "--untracked-files=all"], cwd=root
    )
    probes = {
        "branch": branch["status"],
        "commit": commit["status"],
        "status": porcelain["status"],
    }
    if "FAIL" in probes.values():
        overall = "FAIL"
    elif "UNKNOWN" in probes.values():
        overall = "UNKNOWN"
    else:
        overall = "PASS"
    clean = (
        (porcelain.get("stdout") == "") if porcelain.get("status") == "PASS" else None
    )
    return {
        "utc": utc_now(),
        "status": overall,
        "root": top.get("stdout"),
        "branch": branch.get("stdout"),
        "commit": commit.get("stdout"),
        "working_tree": porcelain.get("stdout"),
        "working_tree_clean": clean,
        "probes": probes,
    }


MAX_ARCHIVE_COMPRESSED_BYTES = 512 * 1024 * 1024
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 2 * 1024 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 100_000


class _ArchiveLimitError(Exception):
    pass


class _BoundedRawStream:
    def __init__(self, stream, max_bytes: int):
        self._stream = stream
        self._max_bytes = max_bytes
        self._bytes_read = 0

    def read(self, size: int = -1) -> bytes:
        data = self._stream.read(size)
        if data:
            self._bytes_read += len(data)
            if self._bytes_read > self._max_bytes:
                raise _ArchiveLimitError(
                    f"COMPRESSED_SIZE_EXCEEDED ({self._bytes_read} > {self._max_bytes})"
                )
        return data

    def seek(self, offset: int, whence: int = 0) -> int:
        return self._stream.seek(offset, whence)

    def tell(self) -> int:
        return self._stream.tell()

    def close(self) -> None:
        self._stream.close()

    def __enter__(self):
        self._stream.__enter__()
        return self

    def __exit__(self, *args):
        return self._stream.__exit__(*args)


def backup_audit(
    archive: str,
    anchor: str | None = None,
    *,
    max_compressed_bytes: int = MAX_ARCHIVE_COMPRESSED_BYTES,
    max_uncompressed_bytes: int = MAX_ARCHIVE_UNCOMPRESSED_BYTES,
    max_members: int = MAX_ARCHIVE_MEMBERS,
) -> dict:
    p = Path(archive).expanduser()
    anchor_path = Path(anchor).expanduser() if anchor is not None else None
    try:
        stream, st = _open_reg(p, anchor=anchor_path)
    except ValueError as exc:
        return {
            "utc": utc_now(),
            "archive": str(p),
            "status": "FAIL",
            "reason": str(exc),
        }
    except OSError as exc:
        verdict, reason = "UNKNOWN", str(exc)
        if anchor_path is not None and exc.errno in (errno.ELOOP, errno.ENOTDIR):
            verdict, reason = "FAIL", "UNSAFE_SYMLINK_TRAVERSAL"
        return {
            "utc": utc_now(),
            "archive": str(p),
            "status": verdict,
            "reason": reason,
        }
    if st.st_size > max_compressed_bytes:
        with stream:
            pass
        return {
            "utc": utc_now(),
            "archive": str(p),
            "status": "FAIL",
            "reason": (
                "ARCHIVE_LIMIT_EXCEEDED: COMPRESSED_SIZE_EXCEEDED "
                f"({st.st_size} > {max_compressed_bytes})"
            ),
        }
    findings = []
    bounded = _BoundedRawStream(stream, max_compressed_bytes)
    member_count = 0
    uncompressed_total = 0
    try:
        with bounded, tarfile.open(fileobj=bounded, mode="r:*") as tf:
            for member in tf:
                member_count += 1
                if member_count > max_members:
                    raise _ArchiveLimitError(
                        f"MEMBER_COUNT_EXCEEDED ({member_count} > {max_members})"
                    )
                if member.size < 0:
                    raise tarfile.TarError("NEGATIVE_MEMBER_SIZE")
                uncompressed_total += member.size
                if uncompressed_total > max_uncompressed_bytes:
                    raise _ArchiveLimitError(
                        "UNCOMPRESSED_SIZE_EXCEEDED "
                        f"({uncompressed_total} > {max_uncompressed_bytes})"
                    )
                name = member.name
                normalized = name.replace("\\", "/")
                parts = normalized.split("/")
                if normalized.startswith("/") or any(x == ".." for x in parts):
                    findings.append(
                        {
                            "member": name,
                            "finding": "PATH_TRAVERSAL_OR_ABSOLUTE_PATH",
                            "status": "FAIL",
                        }
                    )
                elif member.issym() or member.islnk():
                    findings.append(
                        {
                            "member": name,
                            "finding": "LINK_ENTRY_REQUIRES_REVIEW",
                            "status": "WARN",
                        }
                    )
                elif not (member.isfile() or member.isdir()):
                    findings.append(
                        {
                            "member": name,
                            "finding": "SPECIAL_ENTRY_REQUIRES_REVIEW",
                            "status": "WARN",
                        }
                    )
    except _ArchiveLimitError as exc:
        return {
            "utc": utc_now(),
            "archive": str(p),
            "status": "FAIL",
            "reason": f"ARCHIVE_LIMIT_EXCEEDED: {exc}",
        }
    except (tarfile.TarError, EOFError, zlib.error, lzma.LZMAError) as exc:
        return {
            "utc": utc_now(),
            "archive": str(p),
            "status": "FAIL",
            "reason": f"ARCHIVE_CORRUPT_OR_UNSUPPORTED: {exc}",
        }
    except OSError as exc:
        return {
            "utc": utc_now(),
            "archive": str(p),
            "status": _classify_os_error(exc),
            "reason": f"ARCHIVE_READ_ERROR: {exc}",
        }
    if any(x["status"] == "FAIL" for x in findings):
        overall = "FAIL"
    elif findings:
        overall = "WARN"
    else:
        overall = "PASS"
    return {
        "utc": utc_now(),
        "archive": str(p),
        "status": overall,
        "findings": findings,
        "extracted": False,
    }


def _fingerprint(st: os.stat_result) -> tuple:
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def evidence(files: Iterable[str], anchor: str | None = None) -> dict:
    records = []
    anchor_path = Path(anchor).expanduser() if anchor is not None else None
    for item in files:
        p = Path(item).expanduser()
        try:
            stream, st = _open_reg(p, anchor=anchor_path)
            h = hashlib.sha256()
            bytes_read = 0
            with stream:
                while True:
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    h.update(chunk)
                    bytes_read += len(chunk)
                st_after = os.fstat(stream.fileno())
            if (
                _fingerprint(st) != _fingerprint(st_after)
                or bytes_read != st_after.st_size
            ):
                records.append(
                    {
                        "path": str(p),
                        "status": "UNKNOWN",
                        "reason": "FILE_MODIFIED_DURING_READ",
                    }
                )
            else:
                records.append(
                    {
                        "path": str(p),
                        "status": "PASS",
                        "size": st.st_size,
                        "sha256": h.hexdigest(),
                    }
                )
        except ValueError as exc:
            records.append({"path": str(p), "status": "FAIL", "reason": str(exc)})
        except OSError as exc:
            records.append(
                {
                    "path": str(p),
                    "status": _classify_os_error(exc),
                    "reason": str(exc),
                }
            )
    return {"utc": utc_now(), "files": records}
