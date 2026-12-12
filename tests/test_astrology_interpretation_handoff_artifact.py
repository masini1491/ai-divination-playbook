import json
import stat
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile, ZipInfo
from warnings import catch_warnings, simplefilter

from tools.build_astrology_interpretation_handoff import (
    ADMISSION, BUNDLE, CORE_MARKER, MANIFEST, RECEIPT, REPO, TOOLS,
    VERIFIER, build, git, identity, sha, stage,
)

ADMITTED = "admitted-example"
EXTRA = "references/astrology/example_claim_family_registry.json"
REFERENCE = "references/astrology/qualified_claim_family_registry.json"
ARCHIVE_SHA = "a" * 64
SOURCE = Path(__file__).resolve().parents[1]


class InterpretationHandoffArtifactTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup((sandbox := tempfile.TemporaryDirectory()).cleanup)
        self.work = Path(sandbox.name)
        self.repo = self.work / "source"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        self.admission = json.dumps({"status": "PRODUCTION_ADMITTED",
                                     "admitted_research_registries": [ADMITTED]}).encode()
        self.write(self.repo, ADMISSION, self.admission)
        self.write(self.repo, BUNDLE, json.dumps({
            "source_repository": REPO, "authority": "derived-transport-cache-only",
            "archive": {"sha256": ARCHIVE_SHA}, "source_files": [{"path": ADMISSION}],
        }).encode())
        for path in TOOLS:
            self.write(self.repo, path, f"# fixture {path}\n".encode())
        for path, record in ((EXTRA, ADMITTED), (REFERENCE, "not-admitted")):
            self.write(self.repo, path, json.dumps({
                "schema_name": "interpretation_claim_registry", "record_id": record,
            }).encode())
        self.verifier = (SOURCE / VERIFIER).read_bytes()
        self.write(self.repo, VERIFIER, self.verifier)
        self.commit = self.commit_files()
        self.blob = git(self.repo, "rev-parse", f"{self.commit}:{VERIFIER}").decode().strip()
        self.core = self.work / "verified"
        self.core.mkdir()
        self.write(self.core, ADMISSION, self.admission)
        self.marker = {"verified": True, "repository": REPO, "playbook_commit": self.commit,
                       "archive_sha256": ARCHIVE_SHA, "files": [{"path": ADMISSION, **identity(self.admission)}]}
        self.write(self.core, CORE_MARKER, json.dumps(self.marker).encode())

    def commit_files(self):
        git(self.repo, "add", ".")
        git(self.repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "-qm", "fixture")
        return git(self.repo, "rev-parse", "HEAD").decode().strip()

    @staticmethod
    def write(root, name, data):
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def package(self, edit=lambda p: p, extra=None):
        root = self.work / "handoff"
        meta = build(self.repo, root, self.commit)
        content = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert set(content) == {MANIFEST, EXTRA, VERIFIER, *TOOLS}
        packed = self.work / "test.zip"
        with ZipFile(packed, "x") as z:
            for p, b in edit(content).items():
                z.writestr(p, b)
            if extra:
                with catch_warnings():
                    simplefilter("ignore", UserWarning)  # Intentionally test a duplicate ZIP entry.
                    z.writestr(*extra)
        return packed, meta

    def untouched(self):
        self.assertFalse((self.core / RECEIPT).exists())
        self.assertFalse(any((self.core / p).exists() for p in TOOLS | {EXTRA}))

    def test_exact_commit_stage_uses_tracked_bytes_and_omits_reference_only(self):
        # One tracked input's working copy is intentionally dirty.
        exact = (self.repo / EXTRA).read_bytes()
        self.write(self.repo, EXTRA, b"dirty uncommitted file")
        self.write(self.repo, VERIFIER, b"# dirty verifier must not be bundled")
        zip_path, meta = self.package()
        result = stage(zip_path, self.core, self.commit, sha(zip_path.read_bytes()))
        self.assertTrue(result["verified"])
        self.assertEqual(meta["schema_version"], 2)
        self.assertEqual(meta["registries"], {ADMITTED: EXTRA})
        self.assertNotIn(VERIFIER, meta["files"])
        self.assertEqual(meta["verifier"]["git_blob_sha"], self.blob)
        with ZipFile(zip_path) as z:
            self.assertEqual(z.read(VERIFIER), self.verifier)
        self.assertFalse((self.core / VERIFIER).exists())
        self.assertEqual(exact, (self.core / EXTRA).read_bytes())
        self.assertFalse((self.core / REFERENCE).exists())
        self.assertEqual(result, json.loads((self.core / RECEIPT).read_bytes()))

    def test_digest_mismatch_leaves_verified_core_unchanged(self):
        z, _ = self.package()
        with self.assertRaisesRegex(ValueError, "downloaded artifact digest mismatch"):
            stage(z, self.core, self.commit, "0" * 64)
        self.untouched()

    def test_wrong_companion_commit_refused_even_with_matching_outer_digest(self):
        def edit(entries):
            m = json.loads(entries[MANIFEST])
            m["playbook_commit"] = "b" * 40
            entries[MANIFEST] = json.dumps(m).encode()
            return entries
        z, _ = self.package(edit)
        with self.assertRaisesRegex(ValueError, "companion does not match verified core"):
            stage(z, self.core, self.commit, sha(z.read_bytes()))
        self.untouched()

    def test_modified_tool_refused_even_with_matching_outer_digest(self):
        def edit(entries):
            entries[sorted(TOOLS)[0]] += b"# modified bytes\n"
            return entries
        z, _ = self.package(edit)
        with self.assertRaisesRegex(ValueError, "companion file digest mismatch"):
            stage(z, self.core, self.commit, sha(z.read_bytes()))
        self.untouched()

    def test_missing_registry_refused_in_builder(self):
        (self.repo / EXTRA).unlink()
        self.commit = self.commit_files()
        with self.assertRaisesRegex(ValueError, "missing admitted"):
            self.package()
        self.untouched()

    def test_existing_file_not_overwritten(self):
        z, _ = self.package()
        path = sorted(TOOLS)[0]
        self.write(self.core, path, b"old file")
        with self.assertRaisesRegex(ValueError, "no overwrite"):
            stage(z, self.core, self.commit, sha(z.read_bytes()))
        self.assertEqual((self.core / path).read_bytes(), b"old file")
        self.assertFalse((self.core / RECEIPT).exists())

    def test_core_archive_mismatch_refused_before_staging(self):
        z, _ = self.package()
        self.marker["archive_sha256"] = "c" * 64
        self.write(self.core, CORE_MARKER, json.dumps(self.marker).encode())
        with self.assertRaisesRegex(ValueError, "companion does not match verified core"):
            stage(z, self.core, self.commit, sha(z.read_bytes()))
        self.untouched()

    def test_core_readback_integrity_checked_before_staging(self):
        path = "tools/core_fixture.py"
        original = b"# verified core fixture\n"
        self.marker["files"].append({"path": path, **identity(original)})
        self.write(self.core, CORE_MARKER, json.dumps(self.marker).encode())
        self.write(self.core, path, b"# changed after verification\n")
        z, _ = self.package()
        with self.assertRaisesRegex(ValueError, "core read-back mismatch"):
            stage(z, self.core, self.commit, sha(z.read_bytes()))
        self.untouched()

    def test_extra_unadmitted_registry_refused(self):
        def edit(entries):
            m = json.loads(entries[MANIFEST])
            entries[REFERENCE] = (self.repo / REFERENCE).read_bytes()
            m["files"][REFERENCE] = identity(entries[REFERENCE])
            entries[MANIFEST] = json.dumps(m).encode()
            return entries
        z, _ = self.package(edit)
        with self.assertRaisesRegex(ValueError, "unexpected or missing registry"):
            stage(z, self.core, self.commit, sha(z.read_bytes()))
        self.untouched()


    def bootstrap(self, package, *, digest=None, blob=None):
        # Exercise the canonical documented entrypoint, not a reimplementation.
        md = (SOURCE / "ASTROLOGY_MATERIALIZATION.md").read_text(encoding="utf-8")
        script = "# Main companion v2 bootstrap" + md.split(
            "```python\n# Main companion v2 bootstrap", 1
        )[1].split("```", 1)[0]
        return subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-c", script, str(package), str(self.core),
             self.commit, digest or sha(package.read_bytes()), blob or self.blob],
            capture_output=True, text=True, timeout=15, check=False,
        )

    def assert_preflight_refused(self, package, reason, **kwargs):
        proc = self.bootstrap(package, **kwargs)
        self.assertEqual(proc.returncode, 1, proc)
        self.assertEqual(proc.stdout, "")
        self.assertIn("STOP_BEFORE_VERIFIER_EXECUTION: ", proc.stderr)
        self.assertIn(reason, proc.stderr)
        self.untouched()

    def test_documented_main_bootstrap_executes_verified_bytes(self):
        package, _ = self.package()
        proc = self.bootstrap(package)
        self.assertEqual(proc.returncode, 0, proc)
        self.assertEqual(proc.stderr, "")
        self.assertTrue(proc.stdout.startswith("stage_argv="))
        self.assertEqual(json.loads(proc.stdout.splitlines()[-1])["action"], "stage")
        self.assertFalse((self.core / VERIFIER).exists())
        self.assertTrue(json.loads((self.core / RECEIPT).read_bytes())["verified"])

    def test_bootstrap_rejects_missing_verifier(self):
        def edit(entries):
            entries.pop(VERIFIER)
            return entries
        package, _ = self.package(edit)
        self.assert_preflight_refused(package, "missing, duplicate")
        with self.assertRaisesRegex(ValueError, "missing payload"):
            stage(package, self.core, self.commit, sha(package.read_bytes()))

    def test_bootstrap_rejects_missing_declared_payload(self):
        def edit(entries):
            entries.pop(EXTRA)
            return entries
        package, _ = self.package(edit)
        self.assert_preflight_refused(package, "missing or unexpected declared payload member")

    def test_bootstrap_rejects_verifier_replacement_even_if_manifest_agrees(self):
        def edit(entries):
            entries[VERIFIER] = b"# different fixture verifier\n"
            m = json.loads(entries[MANIFEST])
            m["verifier"] = identity(entries[VERIFIER])
            entries[MANIFEST] = json.dumps(m).encode()
            return entries
        package, _ = self.package(edit)
        self.assert_preflight_refused(package, "independent verifier Git blob mismatch")

    def test_bootstrap_rejects_duplicate_verifier(self):
        package, _ = self.package(extra=(VERIFIER, self.verifier))
        self.assert_preflight_refused(package, "missing, duplicate")

    def test_bootstrap_rejects_non_regular_verifier(self):
        def edit(entries):
            entries.pop(VERIFIER)
            return entries
        member = ZipInfo(VERIFIER)
        member.create_system = 3
        member.external_attr = (stat.S_IFLNK | 0o777) << 16
        package, _ = self.package(edit, extra=(member, self.verifier))
        self.assert_preflight_refused(package, "non-regular ZIP member")

    def test_bootstrap_rejects_wrong_outer_digest_before_launch(self):
        package, _ = self.package()
        self.assert_preflight_refused(package, "artifact digest or size mismatch", digest="0" * 64)

    def test_bootstrap_rejects_mixed_commit_before_launch(self):
        def edit(entries):
            m = json.loads(entries[MANIFEST])
            m["playbook_commit"] = "b" * 40
            entries[MANIFEST] = json.dumps(m).encode()
            return entries
        package, _ = self.package(edit)
        self.assert_preflight_refused(package, "commit mismatch")

    def test_bootstrap_rejects_other_core_archive_before_launch(self):
        package, _ = self.package()
        self.marker["archive_sha256"] = "c" * 64
        self.write(self.core, CORE_MARKER, json.dumps(self.marker).encode())
        self.assert_preflight_refused(package, "companion and verified core mismatch")

    def test_bootstrap_never_treats_legacy_schema_as_current(self):
        def edit(entries):
            m = json.loads(entries[MANIFEST])
            m["schema_version"] = 1
            entries[MANIFEST] = json.dumps(m).encode()
            return entries
        package, _ = self.package(edit)
        self.assert_preflight_refused(package, "schema, authority or commit mismatch")
        with self.assertRaisesRegex(ValueError, "companion does not match verified core"):
            stage(package, self.core, self.commit, sha(package.read_bytes()))

    def test_stage_rechecks_verifier_manifest_identity(self):
        def edit(entries):
            m = json.loads(entries[MANIFEST])
            m["verifier"]["sha256"] = "0" * 64
            entries[MANIFEST] = json.dumps(m).encode()
            return entries
        package, _ = self.package(edit)
        with self.assertRaisesRegex(ValueError, "verifier identity mismatch"):
            stage(package, self.core, self.commit, sha(package.read_bytes()))
        self.untouched()
