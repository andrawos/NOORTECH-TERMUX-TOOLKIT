# Changelog

## 0.1.0
- Initial read-only Termux diagnostic toolkit.
- Added doctor, storage, project, Git, archive, and SHA-256 evidence commands.
- Added standard-library unit tests.

## 0.1.1
- Blocked intermediate symlink traversal in project-audit.
- Aligned CLI exit codes with WARN, UNKNOWN, and nested git-audit probe failures.
- Added regression tests for symlink escape, CLI exit codes, Git probes, and no-write guarantees.

## 0.1.2
- Unified exit code precedence (FAIL=1 > UNKNOWN=2 > WARN=1 > PASS=0) across all nested report keys.
- Fixed git_audit mock porcelain output and expanded UNKNOWN/WARN propagation tests.

## 0.1.3
- Fixed F-06: project_audit now propagates os.walk OSError as overall UNKNOWN.
- Fixed F-07: git_audit sets working_tree_clean to None when status probe fails or is UNKNOWN.
- Fixed F-08: emit() safely ignores non-sequence nested fields such as None.
- Fixed F-09 & Symlink policy: doctor() emits explicit status and project_audit rejects symlinked required files.

## 0.1.4
- Fixed F-10..F-16 (os.walk onerror, TOCTOU O_NOFOLLOW+fstat, regular-file check, required UNKNOWN aggregation, doctor checks, fail-closed emit).

## 0.1.5
- Enhanced security hardening: added `_open_beneath` with `dir_fd` and `O_NOFOLLOW` preventing race conditions and symlink escapes during anchored audits.
- Added archive safety limits (`max_compressed_bytes`, `max_uncompressed_bytes`, `max_members`) in `backup-audit`.
- Added support for optional trusted directory anchors (`--root`) in `evidence` and `backup-audit`.
- Improved recursive status collection and exit code precedence contract (`FAIL=1 > UNKNOWN=2 > WARN=1 > PASS=0`).
- Upgraded CI to Python 3.13 and Ruff 0.15.19 with explicit check rules.
