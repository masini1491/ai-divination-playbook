"""Contract tests for independent Repo/MCP interpretation prompt packets.

Tests inspect *prompts only*, and never call or simulate two model runs.
"""
import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT/"tools/build_mcp_interpretation_pair_packets.py"
spec = importlib.util.spec_from_file_location("interpretation_pair_packets", P)
packets = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = packets
spec.loader.exec_module(packets)
CASEBOOK, _ = packets.load_cases(packets.CASEBOOK)
PACK = json.loads(packets.POLICY_PACK.read_text(encoding="utf-8"))
MANIFEST = json.loads((ROOT/"integrations/chatgpt-mcp/source_manifest.json").read_text(encoding="utf-8"))


def candidate_policy_casebook(pack=PACK, manifest=MANIFEST):
    """Build a fresh test-only request from frozen facts and exact Git source.

    The historical casebook, source pin, digests and results stay unchanged.
    A new request is not a historical parity verdict. Verify candidate owners
    independently of the pack, including when an owner legitimately evolves.
    """
    source = pack.get("source_commit")
    if not isinstance(source, str) or len(source) != 40 or any(c not in "0123456789abcdef" for c in source):
        raise ValueError("INVALID_CANDIDATE_SOURCE")
    if manifest.get("commit") != source:
        raise ValueError("SOURCE_MANIFEST_MISMATCH")
    try:
        subprocess.check_call(
            ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", source, "HEAD"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError("CANDIDATE_SOURCE_NOT_VERIFIED_ANCESTOR") from exc
    digests = {}
    for name in CASEBOOK["policy_owner_digests"]:
        try:
            raw = subprocess.check_output(["git", "-C", str(ROOT), "show", f"{source}:{name}"],
                                          stderr=subprocess.DEVNULL)
            blob = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", f"{source}:{name}"],
                                           text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError) as exc:
            raise ValueError(f"CANDIDATE_OWNER_SOURCE_UNAVAILABLE:{name}") from exc
        expected_sha = hashlib.sha256(raw).hexdigest()
        owner = pack.get("owners", {}).get(name, {})
        if not isinstance(owner, dict) or owner.get("sha256") != expected_sha:
            raise ValueError(f"POLICY_OWNER_DIGEST_MISMATCH:{name}")
        if not isinstance(owner.get("content"), str) or owner["content"].encode("utf-8") != raw:
            raise ValueError(f"POLICY_OWNER_CONTENT_MISMATCH:{name}")
        if owner.get("git_blob_sha1") != blob or owner.get("bytes") != len(raw):
            raise ValueError(f"POLICY_OWNER_IDENTITY_MISMATCH:{name}")
        digests[name] = expected_sha
    aligned = copy.deepcopy(CASEBOOK)
    aligned["policy_source_commit"] = source
    aligned["policy_owner_digests"] = digests
    return aligned

CANDIDATE_CASEBOOK = candidate_policy_casebook()


class InterpretationPairedPacketTests(unittest.TestCase):
    def test_historical_source_mismatch_still_rejected(self):
        self.assertEqual(CASEBOOK["policy_source_commit"], "38898aec30668056459bb0551f77ba6e72f805d7")
        self.assertEqual(CANDIDATE_CASEBOOK["cases"], CASEBOOK["cases"])
        self.assertEqual(set(CANDIDATE_CASEBOOK["policy_owner_digests"]), set(CASEBOOK["policy_owner_digests"]))
        historical = json.loads(packets.CASEBOOK.read_text(encoding="utf-8"))
        self.assertEqual(CASEBOOK["policy_owner_digests"], historical["policy_owner_digests"])
        self.assertEqual(CASEBOOK["cases"], historical["cases"])
        self.assertEqual(CANDIDATE_CASEBOOK["policy_source_commit"], PACK["source_commit"])
        if PACK["source_commit"] != CASEBOOK["policy_source_commit"]:
            with self.assertRaisesRegex(ValueError, "SOURCE_REVISION_MISMATCH"):
                packets.build_packets(CASEBOOK, PACK)

    def test_six_cases_two_independent_route_prompts(self):
        result = packets.build_packets(CANDIDATE_CASEBOOK, PACK)
        self.assertEqual(result["kind"], "PROMPTS_ONLY_NOT_MODEL_RESULTS")
        self.assertEqual(result["case_count"], 6)
        self.assertEqual(len(result["packets"]), 6)
        for case, record in zip(CASEBOOK["cases"], result["packets"]):
            with self.subTest(id=case["id"]):
                self.assertEqual(record["id"], case["id"])
                self.assertEqual(record["fixture_sha256"], packets.case_digest(case))
                self.assertIn(case["question"], record["repo"]["prompt"])
                self.assertIn(case["question"], record["mcp"]["prompt"])
                self.assertIn('get_interpretation_policy(', record["mcp"]["prompt"])
                self.assertIn("GitHub Connector", record["repo"]["prompt"])
                self.assertIn("INCONCLUSIVE", record["repo"]["prompt"])
                self.assertIn("INCONCLUSIVE", record["mcp"]["prompt"])
                self.assertIn("請勿抽牌、起卦", record["repo"]["prompt"])
                self.assertIn("請勿抽牌、起卦", record["mcp"]["prompt"])
                self.assertNotIn("get_interpretation_policy(", record["repo"]["prompt"])
                self.assertEqual(record["source_commit"], CANDIDATE_CASEBOOK["policy_source_commit"])
                self.assertEqual(record["repo"]["sha256"], packets.digest(record["repo"]["prompt"]))
                self.assertEqual(record["mcp"]["sha256"], packets.digest(record["mcp"]["prompt"]))
                for owner, sha in record["policy_owner_digests"].items():
                    self.assertEqual(sha, CANDIDATE_CASEBOOK["policy_owner_digests"][owner])
                    self.assertIn(sha, record["repo"]["prompt"])
                    self.assertIn(sha, record["mcp"]["prompt"])

    def test_identical_frozen_input_despite_distinct_route_instruction(self):
        result = packets.build_packets(CANDIDATE_CASEBOOK, PACK)
        anchor = "這是固定案例的塔羅／梅花／六爻象徵性解讀評測。"
        for item in result["packets"]:
            repo_body = item["repo"]["prompt"].split(anchor, 1)[1]
            mcp_body = item["mcp"]["prompt"].split(anchor, 1)[1]
            self.assertEqual(repo_body, mcp_body)
            self.assertEqual(
                packets.digest(anchor + repo_body),
                item["frozen_input_sha256"])

    def test_unknown_or_changed_policy_source_fails_closed(self):
        for mutation in (
            lambda x: x.update(source_commit="0"*40),
            lambda x: x["owners"]["TAROT.md"].update(sha256="0"*64),
            lambda x: x["owners"].pop("LIUYAO.md"),
        ):
            with self.subTest(mutation=str(mutation)):
                altered = copy.deepcopy(PACK)
                mutation(altered)
                with self.assertRaises(ValueError):
                    packets.build_packets(CANDIDATE_CASEBOOK, altered)

    def test_candidate_independent_source_verification(self):
        # Even a self-consistent replacement of content, SHA-256, length and
        # Git blob SHA cannot replace the exact committed owner.
        altered = copy.deepcopy(PACK)
        owner = altered["owners"]["CHATGPT_OUTPUT.md"]
        owner["content"] += "\nunauthorized synthetic policy change\n"
        raw = owner["content"].encode("utf-8")
        owner["sha256"] = hashlib.sha256(raw).hexdigest()
        owner["bytes"] = len(raw)
        owner["git_blob_sha1"] = hashlib.sha1(
            f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
        with self.assertRaisesRegex(ValueError, "POLICY_OWNER_DIGEST_MISMATCH"):
            candidate_policy_casebook(altered, MANIFEST)
        altered = copy.deepcopy(PACK)
        altered["owners"]["CHATGPT_OUTPUT.md"]["git_blob_sha1"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "POLICY_OWNER_IDENTITY_MISMATCH"):
            candidate_policy_casebook(altered, MANIFEST)
        altered = copy.deepcopy(PACK)
        altered["owners"]["CHATGPT_OUTPUT.md"]["content"] += "\nchanged\n"
        with self.assertRaisesRegex(ValueError, "POLICY_OWNER_CONTENT_MISMATCH"):
            candidate_policy_casebook(altered, MANIFEST)
        altered = copy.deepcopy(PACK)
        altered["source_commit"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "SOURCE_MANIFEST_MISMATCH"):
            candidate_policy_casebook(altered, MANIFEST)
        manifest = dict(MANIFEST, commit="0" * 40)
        with self.assertRaisesRegex(ValueError, "CANDIDATE_SOURCE_NOT_VERIFIED_ANCESTOR"):
            candidate_policy_casebook(altered, manifest)

    def test_write_is_explicit_and_non_overwriting(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)/"paired"
            payload = packets.build_packets(CANDIDATE_CASEBOOK, PACK)
            written = packets.write_packets(payload, target)
            self.assertEqual(len(written), 13)
            self.assertTrue(all(x.is_file() for x in written))
            self.assertEqual(
                json.loads((target/"prompt_manifest.json").read_text(encoding="utf-8"))["kind"],
                "PROMPTS_ONLY_NOT_MODEL_RESULTS")
            with self.assertRaises(FileExistsError):
                packets.write_packets(payload, target)


if __name__ == "__main__":
    unittest.main()
