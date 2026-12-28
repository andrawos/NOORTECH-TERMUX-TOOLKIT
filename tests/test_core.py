import errno
import io
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import ntx
from ntx.core import (
    backup_audit,
    doctor,
    evidence,
    git_audit,
    path_record,
    project_audit,
)
from ntxctl import emit


def make_tree(tmp):
    real, outside = Path(tmp) / "real", Path(tmp) / "outside"
    for folder in (real, outside):
        folder.mkdir()
        (folder / "data.txt").write_bytes(b"abc")
        with tarfile.open(folder / "ok.tar", "w"):
            pass
    link = Path(tmp) / "link"
    link.symlink_to(real)
    return real, outside, link


class ToolkitTests(unittest.TestCase):
    def test_version_matches_release_contract(self):
        self.assertEqual(ntx.__version__, "0.1.5")

    def test_project_audit_detects_missing_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "present.txt").write_text("ok", encoding="utf-8")
            result = project_audit(tmp, ["present.txt", "missing.txt"])
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["required"][1]["reason"], "REQUIRED_FILE_MISSING")

    def test_project_audit_rejects_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = project_audit(tmp, ["../outside"])
            self.assertEqual(result["required"][0]["status"], "FAIL")
            self.assertEqual(result["required"][0]["reason"], "UNSAFE_RELATIVE_PATH")

    def test_evidence_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x"
            p.write_bytes(b"abc")
            result = evidence([str(p)])
            self.assertEqual(
                result["files"][0]["sha256"],
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            )

    def test_tar_traversal_detected_without_extracting(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.tar"
            with tarfile.open(p, "w") as tf:
                info = tarfile.TarInfo("../escape.txt")
                payload = b"no"
                info.size = len(payload)
                tf.addfile(info, io.BytesIO(payload))
            result = backup_audit(str(p))
            self.assertEqual(result["status"], "FAIL")
            self.assertFalse(result["extracted"])

    def test_symlink_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            link = Path(tmp) / "link"
            target.write_text("x")
            link.symlink_to(target)
            self.assertTrue(path_record(link)["symlink"])

    def test_project_audit_rejects_intermediate_symlink_escape(self):
        with (
            tempfile.TemporaryDirectory() as outside,
            tempfile.TemporaryDirectory() as proj,
        ):
            (Path(outside) / "secret.txt").write_text("secret", encoding="utf-8")
            (Path(proj) / "docs").symlink_to(outside)
            res = project_audit(proj, ["docs/secret.txt"])
            self.assertEqual(res["status"], "FAIL")
            self.assertEqual(res["required"][0]["reason"], "UNSAFE_SYMLINK_TRAVERSAL")

    def test_cli_exit_codes_for_warn_unknown_and_fail(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            root = Path(tmp)
            t = root / "real.txt"
            t.write_text("ok", encoding="utf-8")
            (root / "sym.txt").symlink_to(t)
            res_warn = project_audit(tmp, ["real.txt"])
            self.assertEqual(res_warn["status"], "WARN")
            self.assertEqual(emit(res_warn), 1)
            self.assertEqual(
                emit({"status": "PASS", "probes": {"a": "WARN", "b": "UNKNOWN"}}), 2
            )
            self.assertEqual(
                emit({"status": "WARN", "findings": [{"status": "FAIL"}]}), 1
            )

    def test_git_audit_propagates_probe_failure(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("sys.stdout", new_callable=io.StringIO),
        ):

            def fake_run(argv, cwd=None, timeout=8):
                if "--show-toplevel" in argv:
                    return {"status": "PASS", "stdout": tmp}
                if "HEAD" in argv:
                    return {
                        "status": "FAIL",
                        "exit_code": 128,
                        "stdout": "",
                        "stderr": "bad",
                    }
                if any(arg.startswith("--porcelain") for arg in argv):
                    return {"status": "PASS", "stdout": ""}
                return {"status": "PASS", "stdout": "main"}

            with patch("ntx.core.run_readonly", side_effect=fake_run):
                res = git_audit(tmp)
                self.assertEqual(res["status"], "FAIL")
                self.assertTrue(res["working_tree_clean"])
                self.assertEqual(emit(res), 1)

    def test_no_write_behavior(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("data", encoding="utf-8")
            before = {p.name: p.stat().st_mtime_ns for p in root.iterdir()}
            project_audit(tmp, ["a.txt"])
            after = {p.name: p.stat().st_mtime_ns for p in root.iterdir()}
            self.assertEqual(before, after)

    def test_git_audit_unknown_clean_state_on_probe_failure(self):
        with tempfile.TemporaryDirectory() as tmp:

            def fake_run(argv, cwd=None, timeout=8):
                if "--show-toplevel" in argv:
                    return {"status": "PASS", "stdout": tmp}
                if any(arg.startswith("--porcelain") for arg in argv):
                    return {
                        "status": "FAIL",
                        "exit_code": 1,
                        "stdout": "",
                        "stderr": "err",
                    }
                return {"status": "PASS", "stdout": "main"}

            with patch("ntx.core.run_readonly", side_effect=fake_run):
                res = git_audit(tmp)
                self.assertEqual(res["status"], "FAIL")
                self.assertIsNone(res["working_tree_clean"])

    def test_project_audit_propagates_walk_oserror_and_rejects_required_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dangling").symlink_to(root / "missing_target")
            res_sym = project_audit(tmp, ["dangling"])
            self.assertEqual(res_sym["status"], "FAIL")
            self.assertEqual(
                res_sym["required"][0]["reason"], "UNSAFE_SYMLINK_TRAVERSAL"
            )

            with patch("os.walk", side_effect=PermissionError("denied")):
                res_unk = project_audit(tmp, [])
                self.assertEqual(res_unk["status"], "UNKNOWN")

    def test_emit_handles_malformed_none_collections_and_doctor_contract(self):
        with patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(
                emit({"status": "PASS", "findings": None, "tree": None}), 0
            )
            with patch("shutil.which", return_value=None):
                doc = doctor()
                self.assertEqual(doc["status"], "UNKNOWN")
                self.assertEqual(emit(doc), 2)

    def test_rt13_walk_err(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "locked"
            sub.mkdir()
            orig = os.scandir

            def deny_sub(p):
                if Path(p) == sub:
                    raise PermissionError("EACCES")
                return orig(p)

            with patch("os.scandir", side_effect=deny_sub):
                self.assertEqual(project_audit(tmp, [])["status"], "UNKNOWN")

    def test_rt14_req_unknown_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "secret.txt"
            f.write_text("x")
            with (
                patch(
                    "ntx.core._open_beneath",
                    side_effect=PermissionError(errno.EACCES, "EACCES"),
                ),
                patch("os.walk", return_value=[]),
            ):
                res = project_audit(tmp, ["secret.txt"])
                self.assertEqual(res["status"], "UNKNOWN")

    def test_rt15_req_dir_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "README.md").mkdir()
            self.assertEqual(project_audit(tmp, ["README.md"])["status"], "FAIL")

    def test_rt16_neg_depth(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            project_audit(tmp, [], max_depth=-1)

    def test_rt17_invalid_emit(self):
        with patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(emit({"status": "BOGUS"}), 2)

    def test_rt18_evidence_toctou(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, tgt = Path(tmp) / "out.txt", Path(tmp) / "f.txt"
            out.write_text("secret")
            tgt.write_text("clean")
            orig = os.open

            def swap(p, fl, *a, **k):
                if Path(p) == Path("f.txt") and "dir_fd" in k:
                    tgt.unlink()
                    tgt.symlink_to(out)
                return orig(p, fl, *a, **k)

            with patch("os.open", side_effect=swap):
                self.assertEqual(evidence([str(tgt)])["files"][0]["status"], "FAIL")

    def test_rt19_backup_toctou(self):
        with tempfile.TemporaryDirectory() as tmp:
            real, tgt = Path(tmp) / "r.tar", Path(tmp) / "b.tar"
            with tarfile.open(real, "w"):
                pass
            tgt.write_bytes(real.read_bytes())
            orig = os.open

            def swap(p, fl, *a, **k):
                if Path(p) == Path("b.tar") and "dir_fd" in k:
                    tgt.unlink()
                    tgt.symlink_to(real)
                return orig(p, fl, *a, **k)

            with patch("os.open", side_effect=swap):
                self.assertEqual(backup_audit(str(tgt))["status"], "UNKNOWN")

    def test_sec01_anchored_parent_symlink_rejected(self):
        with (
            tempfile.TemporaryDirectory() as outside,
            tempfile.TemporaryDirectory() as anchor,
        ):
            (Path(outside) / "secret.txt").write_text("secret", encoding="utf-8")
            (Path(anchor) / "parent").symlink_to(outside)
            res = evidence(["parent/secret.txt"], anchor=anchor)
            self.assertEqual(res["files"][0]["status"], "FAIL")

    def test_sec02_anchored_parent_swap_during_open_prevented(self):
        with (
            tempfile.TemporaryDirectory() as outside,
            tempfile.TemporaryDirectory() as anchor,
        ):
            (Path(outside) / "secret.txt").write_text("secret", encoding="utf-8")
            parent = Path(anchor) / "parent"
            parent.mkdir()
            (parent / "clean.txt").write_text("clean", encoding="utf-8")

            swapped = False
            orig_open = os.open

            def racing_open(p, flags, *args, **kwargs):
                nonlocal swapped
                fd = orig_open(p, flags, *args, **kwargs)
                if Path(p) == Path("parent") and "dir_fd" in kwargs:
                    moved_parent = Path(anchor) / "parent_moved"
                    parent.rename(moved_parent)
                    parent.symlink_to(outside)
                    swapped = True
                return fd

            with patch("os.open", side_effect=racing_open):
                res = evidence(["parent/clean.txt"], anchor=anchor)

            self.assertTrue(swapped)
            self.assertEqual(res["files"][0]["status"], "PASS")
            self.assertEqual(
                res["files"][0]["sha256"],
                "3b066804f6d1d077173cfe4d06002e6a61e6f21c2b2e648417962115f1afcd8e",
            )

    def test_sec03_sec04_evidence_eacces_eperm_return_unknown(self):
        for err_no in (errno.EACCES, errno.EPERM):
            with patch("ntx.core._open_reg", side_effect=OSError(err_no, "denied")):
                path = os.path.join(tempfile.gettempdir(), "locked.txt")
                res = evidence([path])
                self.assertEqual(res["files"][0]["status"], "UNKNOWN")

    def test_sec05_evidence_read_failure_after_open_returns_unknown(self):
        class BrokenStream:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, _size=-1):
                raise OSError(errno.EACCES, "read blocked")

        fake_stat = os.stat_result((0o100644, 0, 0, 1, 0, 0, 10, 0, 0, 0))
        with patch("ntx.core._open_reg", return_value=(BrokenStream(), fake_stat)):
            path = os.path.join(tempfile.gettempdir(), "partial.txt")
            res = evidence([path])
            rec = res["files"][0]
            self.assertEqual(rec["status"], "UNKNOWN")
            self.assertNotIn("sha256", rec)

    def test_sec08_anchored_dotdot_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as anchor:
            res = evidence(["../escape.txt"], anchor=anchor)
            self.assertEqual(res["files"][0]["status"], "FAIL")
            self.assertEqual(res["files"][0]["reason"], "UNSAFE_RELATIVE_PATH")

    def test_sec09_unanchored_allows_parent_symlink_rejects_final_symlink(self):
        with tempfile.TemporaryDirectory() as base:
            real_dir = Path(base) / "real_android_dir"
            real_dir.mkdir()
            sym_dir = Path(base) / "sdcard_alias"
            sym_dir.symlink_to(real_dir)

            good_file = real_dir / "data.txt"
            good_file.write_bytes(b"abc")
            bad_link = real_dir / "evil_link.txt"
            bad_link.symlink_to(good_file)

            res_ok = evidence([str(sym_dir / "data.txt")], anchor=None)
            self.assertEqual(res_ok["files"][0]["status"], "PASS")

            res_fail = evidence([str(sym_dir / "evil_link.txt")], anchor=None)
            self.assertEqual(res_fail["files"][0]["status"], "FAIL")

    def test_sec10_backup_audit_separates_oserror_from_corrupt_tar(self):
        class BrokenArchiveStream:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, _size=-1):
                raise OSError(errno.EACCES, "read denied")

            def seek(self, *_args):
                return 0

            def tell(self):
                return 0

        fake_stat = os.stat_result((0o100644, 0, 0, 1, 0, 0, 10, 0, 0, 0))
        with patch(
            "ntx.core._open_reg", return_value=(BrokenArchiveStream(), fake_stat)
        ):
            path = os.path.join(tempfile.gettempdir(), "locked.tar")
            res = backup_audit(path)
            self.assertEqual(res["status"], "UNKNOWN")

    def test_f02_nested_status_is_collected(self):
        with patch("sys.stdout", new_callable=io.StringIO):
            data = {"status": "PASS", "x": {"y": [{"status": "FAIL"}]}}
            self.assertEqual(emit(data), 1)
            disk = {"status": "PASS", "disk": {"status": "UNKNOWN"}}
            self.assertEqual(emit({"paths": [disk]}), 2)

    def test_f02_invalid_status_values_return_2(self):
        with patch("sys.stdout", new_callable=io.StringIO):
            for bad in (None, 7, "BOGUS", [], {}):
                with self.subTest(bad=bad):
                    data = {"status": "FAIL", "x": {"status": bad}}
                    self.assertEqual(emit(data), 2)
            self.assertEqual(emit({"status": "PASS", "probes": {"a": None}}), 2)
            self.assertEqual(emit({"status": "PASS", "probes": ["PASS"]}), 2)
            self.assertEqual(emit({"utc": "x", "paths": []}), 2)

    def test_f02_fail_precedes_unknown(self):
        with patch("sys.stdout", new_callable=io.StringIO):
            data = {"status": "UNKNOWN", "x": {"status": "FAIL"}}
            self.assertEqual(emit(data), 1)
            data = {"status": "FAIL", "findings": [{"status": "UNKNOWN"}]}
            self.assertEqual(emit(data), 1)

    def test_f02_ignores_status_words_in_ordinary_text(self):
        with patch("sys.stdout", new_callable=io.StringIO):
            data = {
                "status": "PASS",
                "reason": "FAIL",
                "message": "UNKNOWN",
                "stdout": "WARN",
            }
            self.assertEqual(emit(data), 0)

    def test_f02_git_audit_outside_repo_exits_2(self):
        probe = {"status": "FAIL", "exit_code": 128, "stdout": "", "stderr": "x"}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("sys.stdout", new_callable=io.StringIO),
            patch("ntx.core.run_readonly", return_value=probe),
        ):
            res = git_audit(tmp)
            self.assertEqual(res["reason"], "NOT_A_GIT_REPOSITORY")
            self.assertEqual(emit(res), 2)

    def test_f03_append_during_read_returns_unknown(self):
        real_open = ntx.core._open_reg
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "f.txt"
            target.write_bytes(b"abc")

            def open_then_append(path, **kwargs):
                stream, st = real_open(path, **kwargs)
                with target.open("ab") as f:
                    f.write(b"more")
                return stream, st

            with patch("ntx.core._open_reg", side_effect=open_then_append):
                rec = evidence([str(target)])["files"][0]
            self.assertEqual(rec["status"], "UNKNOWN")
            self.assertEqual(rec["reason"], "FILE_MODIFIED_DURING_READ")
            self.assertNotIn("sha256", rec)

    def test_f03_each_fingerprint_field_is_compared(self):
        real_open = ntx.core._open_reg
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "f.txt"
            target.write_bytes(b"abc")
            for changed in fields:

                def open_with_old_stat(path, changed=changed, **kwargs):
                    stream, st = real_open(path, **kwargs)
                    old = {name: getattr(st, name) for name in fields}
                    old[changed] += 1
                    return stream, SimpleNamespace(**old)

                with (
                    self.subTest(field=changed),
                    patch("ntx.core._open_reg", side_effect=open_with_old_stat),
                ):
                    rec = evidence([str(target)])["files"][0]
                    self.assertEqual(rec["status"], "UNKNOWN")
                    self.assertNotIn("sha256", rec)

    def test_f03_short_read_returns_unknown(self):
        real_open = ntx.core._open_reg
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "f.txt"
            target.write_bytes(b"abc")

            def open_truncated(path, **kwargs):
                real, st = real_open(path, **kwargs)

                class ShortStream(io.BytesIO):
                    def fileno(self):
                        return real.fileno()

                    def close(self):
                        real.close()
                        super().close()

                return ShortStream(b"ab"), st

            with patch("ntx.core._open_reg", side_effect=open_truncated):
                rec = evidence([str(target)])["files"][0]
            self.assertEqual(rec["status"], "UNKNOWN")
            self.assertNotIn("sha256", rec)

    def test_f01_symlinked_anchor_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, link = make_tree(tmp)
            with self.subTest("evidence"):
                rec = evidence(["data.txt"], anchor=str(link))["files"][0]
                self.assertEqual(rec["status"], "PASS")
            with self.subTest("backup_audit"):
                res = backup_audit("ok.tar", anchor=str(link))
                self.assertEqual(res["status"], "PASS")

    def test_f01_symlink_below_anchor_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            real, outside, link = make_tree(tmp)
            (real / "sub").symlink_to(outside)
            (real / "last.txt").symlink_to(real / "data.txt")
            (real / "last.tar").symlink_to(real / "ok.tar")
            for name in ("sub/data.txt", "last.txt"):
                with self.subTest(name):
                    rec = evidence([name], anchor=str(link))["files"][0]
                    self.assertEqual(rec["status"], "FAIL")
            for name in ("sub/ok.tar", "last.tar"):
                with self.subTest(name):
                    res = backup_audit(name, anchor=str(link))
                    self.assertEqual(res["status"], "FAIL")
                    self.assertEqual(res["reason"], "UNSAFE_SYMLINK_TRAVERSAL")

    def test_f01_project_audit_rejects_symlinked_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, _, link = make_tree(tmp)
            res = project_audit(str(link), ["data.txt"])
            self.assertEqual(res["status"], "FAIL")

    def test_f01_project_audit_root_swapped_after_check_fails(self):
        real_beneath = ntx.core._open_beneath
        with tempfile.TemporaryDirectory() as tmp:
            real, outside, _ = make_tree(tmp)

            def swap_then_open(anchor, relative, **kwargs):
                real.rename(Path(tmp) / "moved")
                real.symlink_to(outside)
                return real_beneath(anchor, relative, **kwargs)

            with patch("ntx.core._open_beneath", side_effect=swap_then_open):
                res = project_audit(str(real), ["data.txt"])
            rec = res["required"][0]
            self.assertEqual(rec["status"], "FAIL")
            self.assertEqual(rec["reason"], "UNSAFE_SYMLINK_TRAVERSAL")

    def test_f09_rejects_compressed_size_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            arc = Path(tmp) / "big.tar"
            with tarfile.open(arc, "w") as tf:
                info = tarfile.TarInfo("a.txt")
                data = b"x" * 2048
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
            res = backup_audit(str(arc), max_compressed_bytes=512)
            self.assertEqual(res["status"], "FAIL")
            self.assertIn("ARCHIVE_LIMIT_EXCEEDED", res["reason"])

    def test_f09_rejects_uncompressed_size_limit_including_pax(self):
        with tempfile.TemporaryDirectory() as tmp:
            arc = Path(tmp) / "pax.tar.gz"
            with tarfile.open(arc, "w:gz", format=tarfile.PAX_FORMAT) as tf:
                info = tarfile.TarInfo("bomb.txt")
                data = b"A" * 16384
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
            res = backup_audit(
                str(arc), max_compressed_bytes=1048576, max_uncompressed_bytes=4096
            )
            self.assertEqual(res["status"], "FAIL")
            self.assertIn("ARCHIVE_LIMIT_EXCEEDED", res["reason"])

    def test_f09_rejects_member_count_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            arc = Path(tmp) / "many.tar"
            with tarfile.open(arc, "w") as tf:
                for i in range(5):
                    info = tarfile.TarInfo(f"f{i}.txt")
                    info.size = 0
                    tf.addfile(info, io.BytesIO(b""))
            res = backup_audit(str(arc), max_members=3)
            self.assertEqual(res["status"], "FAIL")
            self.assertIn("ARCHIVE_LIMIT_EXCEEDED", res["reason"])

    def test_f09_truncated_gzip_and_xz_return_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ext, mode in (("gz", "w:gz"), ("xz", "w:xz")):
                with self.subTest(ext=ext):
                    arc = Path(tmp) / f"trunc.tar.{ext}"
                    buf = io.BytesIO()
                    with tarfile.open(fileobj=buf, mode=mode) as tf:
                        info = tarfile.TarInfo("data.txt")
                        data = b"hello" * 100
                        info.size = len(data)
                        tf.addfile(info, io.BytesIO(data))
                    raw = buf.getvalue()
                    arc.write_bytes(raw[: len(raw) // 2])
                    res = backup_audit(str(arc))
                    self.assertEqual(res["status"], "FAIL")
                    self.assertIn("ARCHIVE_CORRUPT_OR_UNSUPPORTED", res["reason"])


if __name__ == "__main__":
    unittest.main()
