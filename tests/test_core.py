import io
import os
import tarfile
import tempfile
import unittest
from pathlib import Path

from unittest.mock import patch
from ntx.core import project_audit, evidence, backup_audit, path_record, git_audit, doctor
from ntxctl import emit


class ToolkitTests(unittest.TestCase):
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
            self.assertEqual(result["files"][0]["sha256"],
                             "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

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
        with tempfile.TemporaryDirectory() as outside, tempfile.TemporaryDirectory() as proj:
            (Path(outside) / "secret.txt").write_text("secret", encoding="utf-8")
            (Path(proj) / "docs").symlink_to(outside)
            res = project_audit(proj, ["docs/secret.txt"])
            self.assertEqual(res["status"], "FAIL")
            self.assertEqual(res["required"][0]["reason"], "UNSAFE_SYMLINK_TRAVERSAL")

    def test_cli_exit_codes_for_warn_unknown_and_fail(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.stdout", new_callable=io.StringIO):
            root = Path(tmp)
            t = root / "real.txt"
            t.write_text("ok", encoding="utf-8")
            (root / "sym.txt").symlink_to(t)
            res_warn = project_audit(tmp, ["real.txt"])
            self.assertEqual(res_warn["status"], "WARN")
            self.assertEqual(emit(res_warn), 1)
            self.assertEqual(emit({"status": "PASS", "probes": {"a": "WARN", "b": "UNKNOWN"}}), 2)
            self.assertEqual(emit({"status": "WARN", "findings": [{"status": "FAIL"}]}), 1)

    def test_git_audit_propagates_probe_failure(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.stdout", new_callable=io.StringIO):
            def fake_run(argv, cwd=None, timeout=8):
                if "--show-toplevel" in argv:
                    return {"status": "PASS", "stdout": tmp}
                if "HEAD" in argv:
                    return {"status": "FAIL", "exit_code": 128, "stdout": "", "stderr": "bad"}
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
                    return {"status": "FAIL", "exit_code": 1, "stdout": "", "stderr": "err"}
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
            self.assertEqual(res_sym["required"][0]["reason"], "REQUIRED_FILE_SYMLINK_REJECTED")

            with patch("os.walk", side_effect=PermissionError("denied")):
                res_unk = project_audit(tmp, [])
                self.assertEqual(res_unk["status"], "UNKNOWN")

    def test_emit_handles_malformed_none_collections_and_doctor_contract(self):
        with patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(emit({"status": "PASS", "findings": None, "tree": None}), 0)
            with patch("shutil.which", return_value=None):
                doc = doctor()
                self.assertEqual(doc["status"], "UNKNOWN")
                self.assertEqual(emit(doc), 2)

    def test_rt13_walk_err(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "locked"
            sub.mkdir()
            orig = os.scandir
            with patch("os.scandir", side_effect=lambda p: (_ for _ in ()).throw(PermissionError("EACCES")) if Path(p) == sub else orig(p)):
                self.assertEqual(project_audit(tmp, [])["status"], "UNKNOWN")

    def test_rt14_req_unknown_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "secret.txt"
            f.write_text("x")
            orig = Path.lstat
            with patch.object(Path, "lstat", lambda s: (_ for _ in ()).throw(PermissionError("EACCES")) if s == f else orig(s)), patch("os.walk", return_value=[]):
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
                if Path(p) == tgt:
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
                if Path(p) == tgt:
                    tgt.unlink()
                    tgt.symlink_to(real)
                return orig(p, fl, *a, **k)
            with patch("os.open", side_effect=swap):
                self.assertEqual(backup_audit(str(tgt))["status"], "UNKNOWN")

if __name__ == "__main__":
    unittest.main()
