import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from tools import build_astrology_interpretation_handoff as companion
from tools.build_astrology_pr_handoff import (
    BUNDLE, VERIFIER, PR_AUTHORITY, REPO, git, git_blob, prepare,
)


class AstrologyCandidateHandoffTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.out = self.root / "artifact"
        git(self.root, "init", "-q", "-b", "main")
        # Isolated local fixtures, not GitHub and not actual astronomical facts.
        git(self.root, "config", "user.email", "fixture@example.invalid")
        git(self.root, "config", "user.name", "PR handoff fixture")
        self.write(VERIFIER, b"# AST test fixture\n")
        self.project = "tools/example.py"
        self.write(self.project, b'# old bytes\n')
        self.write_bundle(b'# old bytes\n')
        self.commit("base init")
        self.base = self.head()
        git(self.root, "switch", "-qc", "candidate")
        self.after = b'# same-revision candidate bytes\n'
        self.write(self.project, self.after)
        self.write_bundle(self.after)
        self.commit("candidate")
        self.candidate = self.head()
        self.merge()

    def head(self):
        return git(self.root, "rev-parse", "HEAD").decode().strip()

    def write(self, name, data):
        p = self.root / name
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_bytes(data)

    def write_bundle(self, data):
        manifest = {
            "authority": "derived-transport-cache-only",
            "source_repository": REPO,
            "source_files": [{
                "path": self.project, "origin": "playbook", "byte_size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(), "git_blob_sha": git_blob(data),
            }],
        }
        self.write(BUNDLE, json.dumps(manifest).encode())

    def commit(self, name):
        git(self.root, "add", ".")
        git(self.root, "commit", "--no-gpg-sign", "-qm", name)

    def merge(self):
        git(self.root, "switch", "-q", "main")
        git(self.root, "reset", "--hard", self.base)
        git(self.root, "merge", "--no-ff", "--no-gpg-sign", "-qm", "test merge ref", "candidate")
        self.merge_id = self.head()
        self.event = {"number": 467, "pull_request": {"number": 467,
                      "base": {"repo": {"full_name": REPO}, "ref": "main", "sha": self.base},
                      "head": {"repo": {"full_name": REPO}, "sha": self.candidate}}}

    def run_prepare(self, event_name="pull_request", merge_sha=None):
        return prepare(self.root, self.out, event_name=event_name, event=self.event,
                       repository=REPO, merge_sha=merge_sha or self.merge_id)

    def test_artifact_records_exact_pr_head_not_merge_sha(self):
        m = self.run_prepare()
        self.assertEqual(m["authority"], PR_AUTHORITY)
        self.assertEqual(m["pull_request_number"], 467)
        self.assertEqual(m["playbook_commit"], self.candidate)
        self.assertEqual(m["validation_merge_commit"], self.merge_id)
        self.assertNotEqual(self.candidate, self.merge_id)
        self.assertEqual((self.out / "PLAYBOOK_COMMIT").read_bytes(), (self.candidate + "\n").encode())
        self.assertEqual(json.loads((self.out / "HANDOFF_MANIFEST.json").read_bytes()), m)
        self.assertEqual(set(m["files"]), {BUNDLE, VERIFIER, "PLAYBOOK_COMMIT"})
        for name, meta in m["files"].items():
            data = (self.out / name).read_bytes()
            self.assertEqual(meta, {"byte_size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        for name in (BUNDLE, VERIFIER):
            self.assertEqual((self.out / name).read_bytes(),
                             git(self.root, "cat-file", "blob", f"{self.candidate}:{name}"))

    def test_main_push_and_fork_leave_no_candidate_package(self):
        self.assertIsNone(self.run_prepare(event_name="push"))
        self.event["pull_request"]["head"]["repo"]["full_name"] = "another-owner/ai-divination-playbook"
        self.assertIsNone(self.run_prepare())
        self.assertFalse(self.out.exists())

    def test_non_main_base_leaves_no_candidate_package(self):
        self.event["pull_request"]["base"]["ref"] = "not-main"
        self.assertIsNone(self.run_prepare())
        self.assertFalse(self.out.exists())

    def test_wrong_pr_merge_checkout_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "validated checkout"):
            self.run_prepare(merge_sha=self.candidate)
        self.assertFalse(self.out.exists())

    def test_wrong_merge_parent_identity_fails_closed(self):
        self.event["pull_request"]["base"]["sha"] = self.candidate
        # This still has a DIFFERENT base bundle to ensure the packaging gate is reached.
        self.event["pull_request"]["head"]["sha"] = self.base
        with self.assertRaisesRegex(ValueError, "base/head pair"):
            self.run_prepare()
        self.assertFalse(self.out.exists())

    def test_unrelated_pr_skips_packaging(self):
        git(self.root, "switch", "-q", "candidate")
        git(self.root, "reset", "--hard", self.base)
        self.write("notes.md", b"no changes in scope\n")
        self.commit("unrelated candidate")
        self.candidate = self.head()
        self.merge()
        self.assertIsNone(self.run_prepare())
        self.assertFalse(self.out.exists())

    def bump_candidate(self, files):
        git(self.root, "switch", "-q", "candidate")
        git(self.root, "reset", "--hard", self.base)
        for path, contents in files.items():
            self.write(path, contents)
        self.commit("non-Core candidate")
        self.candidate = self.head()
        self.merge()
        for path in (BUNDLE, VERIFIER):
            self.assertEqual(git(self.root, "cat-file", "blob", f"{self.base}:{path}"),
                             git(self.root, "cat-file", "blob", f"{self.candidate}:{path}"))

    def test_allowlisted_companion_tool_only_stages_core_for_candidate_head(self):
        path = "tools/astrology_annual_relationship_summary.py"
        self.assertIn(path, companion.TOOLS)
        self.bump_candidate({path: b"# synthetic tool\n"})
        m = self.run_prepare()
        self.assertEqual(self.candidate, m["playbook_commit"])
        self.assertEqual(self.merge_id, m["validation_merge_commit"])
        self.assertEqual(git(self.root, "cat-file", "blob", f"{self.base}:{BUNDLE}"),
                         (self.out / BUNDLE).read_bytes())

    def test_companion_verifier_only_triggers_handoff(self):
        self.bump_candidate({companion.VERIFIER: b"# synthetic companion verifier\n"})
        self.assertIsNotNone(self.run_prepare())

    def test_companion_only_keeps_merge_checkout_and_event_gates(self):
        self.bump_candidate({"tools/astrology_output_guard.py": b"# fixture\n"})
        self.assertIsNone(self.run_prepare(event_name="workflow_dispatch"))
        with self.assertRaisesRegex(ValueError, "validated checkout"):
            self.run_prepare(merge_sha=self.candidate)
        self.event["pull_request"]["head"]["repo"]["full_name"] = "fork/other"
        self.assertIsNone(self.run_prepare())
        self.assertFalse(self.out.exists())

    def registry_fixture(self):
        allowed = "references/astrology/approved_claim_family_registry.json"
        other = "references/astrology/unused_claim_family_registry.json"

        def data(record, version):
            return json.dumps({"schema_name": "interpretation_claim_registry",
                               "record_id": record, "revision": version}).encode()

        git(self.root, "switch", "-q", "main")
        git(self.root, "reset", "--hard", self.base)
        self.write(companion.ADMISSION, json.dumps({
            "status": "PRODUCTION_ADMITTED", "admitted_research_registries": ["approved-v1"],
        }).encode())
        self.write(allowed, data("approved-v1", 1))
        self.write(other, data("unused-v1", 1))
        self.commit("registry fixture")
        self.base = self.head()
        return allowed, other, data

    def test_admitted_registry_only_triggers_handoff(self):
        approved, _, data = self.registry_fixture()
        self.bump_candidate({approved: data("approved-v1", 2)})
        self.assertIsNotNone(self.run_prepare())

    def test_unadmitted_registry_plus_docs_do_not_trigger_artifacts(self):
        _, unused, data = self.registry_fixture()
        self.bump_candidate({unused: data("unused-v1", 2), "notes.md": b"new documentation\n"})
        self.assertIsNone(self.run_prepare())
        self.assertFalse(self.out.exists())

    def test_moved_admitted_registry_is_not_missed(self):
        old, _, data = self.registry_fixture()
        dest = "references/astrology/renamed_claim_family_registry.json"
        git(self.root, "switch", "-q", "candidate")
        git(self.root, "reset", "--hard", self.base)
        (self.root / old).unlink()
        self.write(dest, data("approved-v1", 1))
        self.commit("rename admitted registry")
        self.candidate = self.head()
        self.merge()
        self.assertIsNotNone(self.run_prepare())

    def test_stale_source_metadata_is_not_packaged(self):
        git(self.root, "switch", "-q", "candidate")
        self.write(self.project, b"# different from committed manifest\n")
        self.commit("candidate with stale bundle")
        self.candidate = self.head()
        self.merge()
        with self.assertRaisesRegex(ValueError, "source does not match PR head"):
            self.run_prepare()
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
