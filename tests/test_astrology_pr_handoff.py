import hashlib
import json
from pathlib import Path
import tempfile
import unittest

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
