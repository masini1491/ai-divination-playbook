"""Opt-in diagnostic CLI regressions against repository fixtures. No candidate execution."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = ROOT / "tools" / "verify_ordinary_single_capsule.py"
# Synthetic identity in test invocations only; production diagnostics resolve an exact ref.
TEST_COMMIT = "1" * 40


def fixture_blob(data):
    return hashlib.sha1(f"blob {len(data)}".encode("ascii") + bytes([0]) + data).hexdigest()


class OrdinarySingleCapsuleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.stage = self.work / "isolated"
        self.cap = ROOT / "runtime" / "casting" / "CHATGPT_RUNTIME_CAPSULE.json"
        self.manifest = ROOT / "runtime" / "casting" / "capsule-v3" / "MANIFEST.json"
        self.reference = ROOT / "runtime" / "casting" / "core.py"
        self.capsule_blob = fixture_blob(self.cap.read_bytes())
        self.manifest_sha256 = hashlib.sha256(self.manifest.read_bytes()).hexdigest()

    def invoke(self, phase="verify", want="PASS", reason=None, capsule=None, blob=None,
               manifest=None, run="prototype-d1", receipt=None):
        argv = [sys.executable, "-I", str(PROGRAM), phase,
                "--trusted-manifest", str(manifest or self.manifest),
                "--manifest-sha256", self.manifest_sha256, "--commit", TEST_COMMIT,
                "--capsule-blob", blob or self.capsule_blob, "--run-id", run, "--stage", str(self.stage)]
        if phase == "verify":
            argv += ["--capsule", str(capsule or self.cap)]
        if receipt is not None:
            argv += ["--verify-receipt", str(receipt)]
        cp = subprocess.run(argv, capture_output=True, text=True, timeout=10)
        self.assertEqual(cp.returncode, 2 if want == "REJECTED" else 0, cp.stderr + cp.stdout)
        self.assertEqual(cp.stderr, "")
        result = json.loads(cp.stdout)
        self.assertEqual(result["status"], want)
        self.assertEqual(result.get("reason"), reason)
        self.assertIs(result["runtime_imported"], False)
        self.assertIs(result["runtime_executed"], False)
        self.assertIs(result["reading_fact_created"], False)
        return result

    def assert_no_stage(self):
        self.assertFalse(self.stage.exists())

    def write_case(self, data):
        file = self.work / "test-fixture"
        file.write_bytes(data)
        return file

    def staged(self):
        self.invoke()
        return self.stage

    def test_verified_canonical_then_fresh_gate(self):
        evidence = self.invoke()
        capsule = json.loads(self.cap.read_bytes())
        reference = self.reference.read_bytes()
        self.assertEqual(evidence["chunks_verified"], capsule["chunk_count"])
        self.assertEqual(evidence["encoded_payload_chars"], capsule["encoded_size"])
        self.assertEqual(evidence["measured_size"], len(reference))
        self.assertEqual(evidence["measured_sha256"], hashlib.sha256(reference).hexdigest())
        self.assertEqual((self.stage / "core.verified-bytes").read_bytes(), reference)
        self.invoke("gate")

    def test_truncated_capsule(self):
        path = self.write_case(self.cap.read_bytes()[:-80])
        self.invoke(want="REJECTED", reason="CAPSULE_SOURCE_BLOB_MISMATCH", capsule=path)
        self.assert_no_stage()

    def test_changed_payload_with_real_connector_pin(self):
        body = json.loads(self.cap.read_bytes())
        old = body["chunks"][0]["payload"]
        body["chunks"][0]["payload"] = ("A" if old[0] != "A" else "B") + old[1:]
        path = self.write_case(json.dumps(body).encode())
        self.invoke(want="REJECTED", reason="CAPSULE_SOURCE_BLOB_MISMATCH", capsule=path)
        self.assert_no_stage()

    def test_inner_chunk_digest_guard_on_independent_fixture(self):
        body = json.loads(self.cap.read_bytes())
        body["chunks"][0]["encoded_sha256"] = "0" * 64
        data = json.dumps(body).encode()
        path = self.write_case(data)
        self.invoke(want="REJECTED", reason="CHUNK_SHA256_MISMATCH", capsule=path,
                    blob=fixture_blob(data))
        self.assert_no_stage()

    def test_duplicate_json_field_on_independent_fixture(self):
        data = b'{"schema_version":2,"schema_version":2}'
        path = self.write_case(data)
        self.invoke(want="REJECTED", reason="DUPLICATE_JSON_FIELD", capsule=path,
                    blob=fixture_blob(data))
        self.assert_no_stage()

    def test_missing_chunk_on_independent_fixture(self):
        body = json.loads(self.cap.read_bytes())
        del body["chunks"][-1]
        data = json.dumps(body).encode()
        path = self.write_case(data)
        self.invoke(want="REJECTED", reason="INVALID_CHUNK_COUNT", capsule=path,
                    blob=fixture_blob(data))
        self.assert_no_stage()

    def test_mismatched_trusted_manifest(self):
        path = self.write_case(self.manifest.read_bytes() + b" ")
        self.invoke(want="REJECTED", reason="TRUSTED_MANIFEST_HASH_MISMATCH", manifest=path)
        self.assert_no_stage()

    def test_missing_marker_does_not_get_recreated(self):
        marker = self.staged() / "diagnostic-marker.json"
        marker.unlink()
        self.invoke("gate", "REJECTED", "MISSING_MARKER")
        self.assertFalse(marker.exists())

    def test_stale_marker_cannot_admit_a_new_attempt(self):
        self.staged()
        self.invoke("gate", "REJECTED", "MARKER_MISMATCH", run="other-run")

    def test_staged_bytes_modified_same_length(self):
        core = self.staged() / "core.verified-bytes"
        data = core.read_bytes()
        core.write_bytes(bytes([data[0] ^ 1]) + data[1:])
        self.invoke("gate", "REJECTED", "STAGED_CORE_HASH_MISMATCH")

    def test_ordinary_admit_requires_verify_receipt(self):
        self.staged()
        self.invoke("admit", "REJECTED", "MISSING_VERIFY_RECEIPT")

    def test_ordinary_admit_with_receipt_rechecks_current_staging(self):
        receipt = self.write_case(json.dumps(self.invoke()).encode("utf-8"))
        result = self.invoke("admit", "READY_FOR_RUNTIME_PROBE", receipt=receipt)
        self.assertIs(result["verify_receipt_matched"], True)
        self.assertNotIn("result", result)
        (self.stage / "diagnostic-marker.json").unlink()
        self.invoke("admit", "REJECTED", "MISSING_MARKER", receipt=receipt)

    def test_ordinary_admit_rejects_old_attempt_receipt(self):
        self.staged()
        (self.stage / "diagnostic-marker.json").unlink()
        (self.stage / "core.verified-bytes").unlink()
        self.stage.rmdir()
        other = self.write_case(json.dumps(self.invoke(run="earlier")).encode("utf-8"))
        # Only synthesize the current marker in the test to isolate receipt identity.
        marker = self.stage / "diagnostic-marker.json"
        m = json.loads(marker.read_bytes())
        m["run_id"] = "prototype-d1"
        marker.write_text(json.dumps(m), encoding="utf-8")
        self.invoke("admit", "REJECTED", "VERIFY_RECEIPT_MISMATCH", receipt=other)

    def test_ordinary_admit_rejects_truncated_or_inferred_receipts(self):
        actual = self.invoke()
        for body, reason in [
            (b'{"status":"PASS"', "INVALID_JSON"),
            (b'{"status":"PASS"}', "VERIFY_RECEIPT_MISMATCH"),
            (json.dumps({**actual, "runtime_executed": True}).encode("utf-8"),
             "VERIFY_RECEIPT_MISMATCH"),
        ]:
            with self.subTest(reason=reason, body_length=len(body)):
                self.invoke("admit", "REJECTED", reason, receipt=self.write_case(body))

    def test_ordinary_admit_rejects_core_modified_after_receipt(self):
        receipt = self.write_case(json.dumps(self.invoke()).encode("utf-8"))
        core = self.stage / "core.verified-bytes"
        body = core.read_bytes()
        core.write_bytes(bytes([body[0] ^ 1]) + body[1:])
        self.invoke("admit", "REJECTED", "STAGED_CORE_HASH_MISMATCH", receipt=receipt)

    def test_ordinary_cold_start_load_pack_and_manifest_route(self):
        pack = json.loads((ROOT / "CHATGPT_LOAD_PACK.json").read_bytes())
        fragments = pack["profiles"]["ordinary_unspecified"]["fragments"]
        self.assertIn("runtime_fast_path", fragments)
        hot_path = pack["fragments"]["runtime_fast_path"]["content"]
        self.assertIn("Acquisition (text/Base64 only → B streaming v3)", hot_path)
        self.assertNotIn("A1 receipt gate if eligible", hot_path)
        index = json.loads((ROOT / "PLAYBOOK_INDEX.json").read_bytes())
        route = next(x for x in index["capabilities"] if x["id"] == "runtime.draw")
        self.assertEqual(route["ordinary_single_capsule_verifier"],
                         "tools/verify_ordinary_single_capsule.py")
        self.assertEqual(route["ordinary_single_capsule_activation"], "explicit-diagnostic-only")
        self.assertEqual(route["preferred_free_chatgpt_transport"],
                         "runtime/casting/capsule-v3/MANIFEST.json")
        owner = (ROOT / "RUNTIME_DRAW.md").read_text(encoding="utf-8")
        self.assertIn("### " + route["ordinary_single_capsule_section"], owner)
        acquisition = owner.split("## Acquisition｜", 1)[1].split("### A.", 1)[0]
        self.assertIn("→ connector text/Base64 only or bridge not established: B preferred capsule-v3 streaming transport", acquisition)
        self.assertNotIn("A1", acquisition)
        self.assertIn("只在使用者明確授權該診斷時啟動", owner)
        self.assertIn("Ordinary 預設直接選 **streaming v3**，不先嘗試 A1", owner)


if __name__ == "__main__":
    unittest.main()
