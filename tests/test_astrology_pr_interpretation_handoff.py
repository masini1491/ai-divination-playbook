import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import build_astrology_interpretation_handoff as companion
from tools import build_astrology_pr_handoff as core


class PrInterpretationHandoffTests(unittest.TestCase):
    NUMBER = 472
    RUN = 987654321
    ADMITTED = "fixture-admitted"
    EXTRA = "references/astrology/admitted_claim_family_registry.json"
    UNADMITTED = "references/astrology/reference_claim_family_registry.json"
    ARCHIVE_HASH = "a" * 64

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "source"
        self.repo.mkdir()
        self.git("init", "-qb", "main")
        self.git("config", "user.name", "Test Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.write(self.repo, core.VERIFIER, b"# core verifier fixture\n")
        # Include the real candidate PR verifier bytes in the head/merge trees.
        self.write(self.repo, companion.PR_VERIFIER, Path(companion.__file__).read_bytes())
        for path in companion.TOOLS:
            self.write(self.repo, path, f"# fixture for {path}\n".encode())
        for path, record in ((self.EXTRA, self.ADMITTED), (self.UNADMITTED, "research-only")):
            self.write(self.repo, path, json.dumps({
                "schema_name": "interpretation_claim_registry", "record_id": record,
            }).encode())
        self.write_admission("base")
        self.base = self.commit("base")
        self.git("switch", "-qc", "candidate")
        self.write_admission("head")
        self.head = self.commit("candidate")
        self.merge_head()
        self.core_dir = self.root / "core-handoff"
        self.manifest = self.core_dir / "HANDOFF_MANIFEST.json"
        self.pack_dir = self.root / "companion-handoff"
        self.verified = self.root / "verified-core"
        self.verified.mkdir()
        self.write(self.verified, companion.ADMISSION, self.admission)
        self.write(self.verified, companion.CORE_MARKER, json.dumps({
            "verified": True, "repository": core.REPO, "playbook_commit": self.head,
            "archive_sha256": self.ARCHIVE_HASH,
            "files": [{"path": companion.ADMISSION, **companion.identity(self.admission)}],
        }).encode())

    def git(self, *args):
        return core.git(self.repo, *args)

    @staticmethod
    def write(root, path, content):
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)

    def write_admission(self, revision):
        self.admission = json.dumps({"status": "PRODUCTION_ADMITTED",
                                    "admitted_research_registries": [self.ADMITTED],
                                    "fixture_revision": revision}).encode()
        self.write(self.repo, companion.ADMISSION, self.admission)
        self.write(self.repo, core.BUNDLE, json.dumps({
            "source_repository": core.REPO, "authority": "derived-transport-cache-only",
            "archive": {"sha256": self.ARCHIVE_HASH},
            "source_files": [{"path": companion.ADMISSION, "origin": "playbook",
                              **companion.identity(self.admission)}],
        }).encode())

    def commit(self, message):
        self.git("add", ".")
        self.git("commit", "--no-gpg-sign", "-qm", message)
        return self.git("rev-parse", "HEAD").decode().strip()

    def merge_head(self):
        self.git("switch", "-q", "main")
        self.git("merge", "--no-ff", "--no-gpg-sign", "-qm", "synthetic CI merge", "candidate")
        self.merge = self.git("rev-parse", "HEAD").decode().strip()
        self.event = {"number": self.NUMBER, "pull_request": {
            "number": self.NUMBER, "base": {"ref": "main", "repo": {"full_name": core.REPO}, "sha": self.base},
            "head": {"repo": {"full_name": core.REPO}, "sha": self.head},
        }}

    def core_prepare(self):
        return core.prepare(self.repo, self.core_dir, event_name="pull_request", event=self.event,
                            repository=core.REPO, merge_sha=self.merge)

    def companion_build(self, **override):
        options = dict(event_name="pull_request", event=self.event, repository=core.REPO,
                       merge_sha=self.merge, run_id=self.RUN)
        return companion.build_pr(self.repo, self.pack_dir, self.manifest, **(options | override))

    def zip_dir(self, root, edit=lambda content: content, name="test.zip"):
        files = {p.relative_to(root).as_posix(): p.read_bytes()
                 for p in root.rglob("*") if p.is_file()}
        zpath = self.root / name
        with ZipFile(zpath, "x") as z:
            for p, b in sorted(edit(files).items()):
                z.writestr(p, b)
        return zpath

    def package(self, **kwargs):
        self.core_prepare()
        self.companion_build()
        return self.zip_dir(self.pack_dir, **kwargs)

    def stage(self, zpath, *, digest=None, **override):
        options = dict(core_manifest=self.manifest, number=self.NUMBER, base=self.base,
                       merge=self.merge, run_id=self.RUN) | override
        return companion.stage_pr(zpath, self.verified, self.head,
                                  digest or companion.sha(zpath.read_bytes()), **options)

    def untouched(self):
        self.assertFalse((self.verified / companion.PR_RECEIPT).exists())
        self.assertFalse((self.verified / companion.RECEIPT).exists())
        self.assertFalse(any((self.verified / p).exists() for p in companion.TOOLS | {self.EXTRA}))

    def test_two_test_packages_bind_same_head_and_companion_has_verified_bootstrap(self):
        zpath = self.package()
        m = self.stage(zpath)
        self.assertEqual(m["authority"], companion.PR_AUTHORITY)
        self.assertEqual(m["playbook_commit"], self.head)
        self.assertEqual(m["validation_base_commit"], self.base)
        self.assertEqual(m["validation_merge_commit"], self.merge)
        self.assertEqual(m["validation_run_id"], self.RUN)
        self.assertEqual(m["registries"], {self.ADMITTED: self.EXTRA})
        self.assertEqual(set(m["files"]), companion.TOOLS | {self.EXTRA})
        paths = (*companion.TOOLS, self.EXTRA, companion.PR_VERIFIER)
        with ZipFile(zpath) as z:
            for p in paths:
                self.assertEqual(z.read(p), self.git("show", f"{self.merge}:{p}"))
                self.assertEqual(z.read(p), self.git("show", f"{self.head}:{p}"))
                if p != companion.PR_VERIFIER:
                    self.assertEqual(z.read(p), (self.verified / p).read_bytes())
            self.assertEqual(m["verifier"], companion.identity(z.read(companion.PR_VERIFIER)))
        self.assertTrue((self.verified / companion.PR_RECEIPT).is_file())
        self.assertFalse((self.verified / companion.RECEIPT).exists())
        self.assertFalse((self.verified / companion.PR_VERIFIER).exists())
        self.assertFalse((self.verified / self.UNADMITTED).exists())

    def test_fork_non_main_push_and_dispatch_do_not_build_companion(self):
        for event_name in ("push", "workflow_dispatch", "pull_request_target"):
            with self.subTest(event_name=event_name):
                with self.assertRaisesRegex(ValueError, "only same-repository PR tests"):
                    self.companion_build(event_name=event_name)
        pr = self.event["pull_request"]
        pr["head"]["repo"] = {"full_name": "fork/example"}
        with self.assertRaisesRegex(ValueError, "only same-repository PRs targeting main"):
            self.companion_build()
        pr["head"]["repo"] = {"full_name": core.REPO}
        pr["base"]["ref"] = "dev"
        with self.assertRaisesRegex(ValueError, "only same-repository PRs targeting main"):
            self.companion_build()
        self.assertFalse(self.pack_dir.exists())

    def test_validated_merge_with_different_interpretation_bytes_is_rejected(self):
        self.git("reset", "--hard", self.base)
        p = sorted(companion.TOOLS)[0]
        self.write(self.repo, p, b"# base advanced after PR diverged\n")
        self.base = self.commit("base advanced")
        self.merge_head()
        self.core_prepare()  # Existing core scope still matches head.
        with self.assertRaisesRegex(ValueError, "PR head differs from validated merge tree"):
            self.companion_build()
        self.assertFalse(self.pack_dir.exists())

    def test_wrong_commit_or_wrong_parent_pair_does_not_build(self):
        self.core_prepare()
        with self.assertRaisesRegex(ValueError, "validated checkout"):
            self.companion_build(merge_sha="f" * 40)
        self.event["pull_request"]["base"]["sha"] = "f" * 40
        with self.assertRaisesRegex(ValueError, "not the PR base/head pair"):
            self.companion_build()
        self.assertFalse(self.pack_dir.exists())

    def test_core_handoff_bundle_hash_mismatch_does_not_build_companion(self):
        self.core_prepare()
        m = json.loads(self.manifest.read_bytes())
        m["files"][core.BUNDLE]["sha256"] = "b" * 64
        self.manifest.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError, "bundle identity mismatch"):
            self.companion_build()
        self.assertFalse(self.pack_dir.exists())

    def test_wrong_core_manifest_or_run_rejected_without_writes(self):
        zpath = self.package()
        with self.assertRaisesRegex(ValueError, "PR/run identity mismatch"):
            self.stage(zpath, run_id=self.RUN + 1)
        self.untouched()
        with self.assertRaisesRegex(ValueError, "PR core handoff identity mismatch"):
            self.stage(zpath, number=self.NUMBER + 1)
        self.untouched()
        with self.assertRaisesRegex(ValueError, "PR core handoff identity mismatch"):
            self.stage(zpath, base="f" * 40)
        self.untouched()

    def test_pr_zip_cannot_enter_main_stage(self):
        zpath = self.package()
        with self.assertRaisesRegex(ValueError, "companion does not match verified core"):
            companion.stage(zpath, self.verified, self.head, companion.sha(zpath.read_bytes()))
        self.untouched()

    def test_main_zip_is_not_pr_companion_even_from_same_head(self):
        self.core_prepare()
        self.git("switch", "-q", "--detach", self.head)
        companion.build(self.repo, self.pack_dir, self.head)
        zpath = self.zip_dir(self.pack_dir)
        with self.assertRaisesRegex(ValueError, "companion does not match verified core"):
            self.stage(zpath)
        self.untouched()

    def test_wrong_outer_digest_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "artifact digest mismatch"):
            self.stage(self.package(), digest="b" * 64)
        self.untouched()

    def test_modified_verifier_rejected_even_with_new_outer_digest(self):
        def edit(content):
            content[companion.PR_VERIFIER] += b"# altered verifier\n"
            return content
        with self.assertRaisesRegex(ValueError, "PR verifier identity mismatch"):
            self.stage(self.package(edit=edit))
        self.untouched()

    def test_missing_registry_rejected_even_with_new_outer_digest(self):
        def edit(content):
            del content[self.EXTRA]
            return content
        with self.assertRaisesRegex(ValueError, "unexpected or missing payload files"):
            self.stage(self.package(edit=edit))
        self.untouched()

    def test_production_cache_is_rejected_before_writes(self):
        zpath = self.package()
        with patch.object(companion, "PRODUCTION_CACHE", self.verified):
            with self.assertRaisesRegex(ValueError, "not the production cache"):
                self.stage(zpath)
        self.untouched()

    def test_explicit_cli_modes_and_pr_receipt(self):
        self.core_prepare()
        event_file = self.root / "event.json"
        event_file.write_text(json.dumps(self.event))
        env = os.environ | {"GITHUB_EVENT_PATH": str(event_file), "GITHUB_EVENT_NAME": "pull_request",
                            "GITHUB_REPOSITORY": core.REPO, "GITHUB_SHA": self.merge,
                            "GITHUB_RUN_ID": str(self.RUN)}
        argv = [sys.executable, "-I", "-S", "-B", str(self.repo / companion.PR_VERIFIER)]
        p = subprocess.run([*argv, "build-pr", str(self.pack_dir), "--core-manifest", str(self.manifest)],
                           cwd=self.repo, env=env, capture_output=True, check=True)
        self.assertFalse(p.stderr)
        self.assertEqual(json.loads(p.stdout)["action"], "build-pr")
        zpath = self.zip_dir(self.pack_dir)
        p = subprocess.run([*argv, "stage-pr", str(zpath), str(self.verified), "--commit", self.head,
                            "--sha256", companion.sha(zpath.read_bytes()), "--core-manifest", str(self.manifest),
                            "--pr-number", str(self.NUMBER), "--base", self.base, "--merge", self.merge,
                            "--run-id", str(self.RUN)], cwd=self.repo, capture_output=True, check=True)
        self.assertFalse(p.stderr)
        expected_paths = companion.TOOLS | {self.EXTRA}
        self.assertEqual(json.loads(p.stdout),
                         {"action": "stage-pr", "commit": self.head,
                          "files": len(expected_paths), "registries": 1})
        receipt = json.loads((self.verified / companion.PR_RECEIPT).read_text(encoding="utf-8"))
        self.assertEqual(set(receipt["files"]), expected_paths)
