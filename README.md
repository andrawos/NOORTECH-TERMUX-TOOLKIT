# NOORTECH TERMUX TOOLKIT

**Version:** 0.1.4  
**Purpose:** Read-only diagnostics and QA evidence collection for Termux on Android.  
**Runtime:** Python 3.9+ (stdlib only); designed for Android/Termux ARM64.  
**Network:** None.  
**Mutation policy:** The toolkit does not install packages, modify projects, initialize Git, change permissions, or restore backups.

## Scope

Commands:
- `doctor` — runtime, Android, architecture, Termux paths, and storage overview.
- `storage-audit` — inspect selected paths, symlinks, permissions, and free space.
- `project-audit` — inspect required files and detect symlinks in a project tree.
- `git-audit` — read-only Git repository/branch/commit/status inspection.
- `backup-audit` — inspect a tar archive's members for traversal, absolute paths, links, and suspicious entries. It never extracts.
- `evidence` — emit UTC timestamp, command, exit code, and SHA-256 hashes for supplied regular files.

## Safety contract

1. All audits are read-only.
2. Symlinks are reported, not followed during recursive project traversal.
3. No archive is extracted.
4. No shell command is assembled from user input.
5. File hashes are computed only for explicitly supplied regular files.
6. A missing path or unavailable command is reported as `UNKNOWN` or `FAIL` as appropriate; it is never silently treated as success.
7. Exit codes: `0` = no detected failure; `1` = findings/failures; `2` = usage or execution error.

## Install on Termux

Copy the extracted directory into `$HOME`, then:

```sh
cd "$HOME/NOORTECH-TERMUX-TOOLKIT-v0.1.0"
python --version
python -m unittest discover -s tests -v
python ntxctl.py doctor
```

No `pkg install` is required if Python is already available.

Optional convenience:

```sh
chmod 700 ntxctl.py
./ntxctl.py doctor
```

## Example: inspect the NSI project

```sh
python ntxctl.py project-audit "$HOME/NOORTECH-NSI-spec" \
  --required schemas/social-post.schema.json \
  --required social-post.example.json \
  --required config/collection-policy.json \
  --required config/platform-registry.json \
  --required tests/test_nsi_g4.py \
  --required schemas/connector-interface.schema.json \
  --required schemas/resource-provenance.schema.json
```

This command only checks existence/type/symlink status. It does not infer that missing files are absent elsewhere.

## Evidence example

```sh
python ntxctl.py evidence \
  --file "$HOME/NOORTECH-NSI-spec/schemas/social-post.schema.json" \
  --file "$HOME/NOORTECH-NSI-spec/social-post.example.json"
```

The command prints hashes to stdout. It does not create an evidence file automatically.

## Limitations

- Android properties are read from environment and available system commands; unavailable values are `UNKNOWN`.
- Git details require Git to be installed and the target directory to be a repository.
- Tar inspection is conservative and does not prove an archive is safe to extract with every tar implementation.
- This release is a local diagnostic utility, not a security boundary or a replacement for independent review.

## Acceptance criteria

- Unit tests pass on the host Python runtime.
- No third-party Python dependencies.
- No network calls.
- No writes to audited targets.
- All findings include explicit status and path context.
