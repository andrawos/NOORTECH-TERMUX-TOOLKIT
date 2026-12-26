# Security and QA Notes

## Threat model

The toolkit is intended to inspect a user-selected Termux environment without modifying it. It assumes the Python interpreter and operating system are not already compromised.

## Controls

- subprocesses use argument arrays and `shell=False`.
- Git commands are fixed, read-only probes.
- recursive traversal uses `os.walk(..., followlinks=False)` and prunes symlink directories.
- required project paths reject absolute paths and `..` traversal.
- archive inspection never extracts; absolute and parent-traversal member names are flagged.
- evidence hashing rejects symlink files and non-regular files.

## Known limitations / residual risks

- A concurrent actor can replace a path between inspection and opening (TOCTOU). The tool is diagnostic, not a hardened forensic collector.
- Tar link entries are reported for manual review; link-target chains and every implementation-specific extraction behavior are not fully modeled.
- Mount points, Android scoped-storage behavior, SELinux labels, and app sandbox boundaries are not exhaustively analyzed.
- Hashes prove byte identity at collection time only; they do not prove provenance or authenticity.

## Release gate

Do not use this utility to restore archives, change permissions, delete files, initialize repositories, or install software. Such operations are deliberately out of scope.
