#!/usr/bin/env python3
"""Build or stage an exact-commit companion to the verified Astrology core."""

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
from zipfile import ZipFile

REPO = "masini1491/ai-divination-playbook"
AUTHORITY = "workflow-interpretation-handoff-metadata-only"
MANIFEST = "INTERPRETATION_HANDOFF_MANIFEST.json"
CORE_MARKER = "core_bundle_verification.json"
RECEIPT = "interpretation_handoff_verification.json"
PR_AUTHORITY = "workflow-pr-test-interpretation-handoff-metadata-only"
PR_CORE_AUTHORITY = "workflow-pr-test-handoff-metadata-only"
PR_RECEIPT = "interpretation_pr_test_handoff_verification.json"
VERIFIER = "tools/build_astrology_interpretation_handoff.py"
PR_VERIFIER = VERIFIER
MAIN_SCHEMA = 2
PR_SCHEMA = 1
PRODUCTION_CACHE = Path("/mnt/data/divination-astrology-runtime")
BUNDLE = "runtime/astrology/CHATGPT_DETERMINISTIC_CORE_BUNDLE.json"
ADMISSION = "admissions/astrology/ASTROLOGY_PRODUCTION_ADMISSION_V1.json"
TOOLS = {
    "tools/astrology_annual_career_summary.py",
    "tools/astrology_career_year_index.py",
    "tools/astrology_annual_relationship_summary.py",
    "tools/astrology_relationship_year_index.py",
    "tools/astrology_reading_pipeline.py",
    "tools/astrology_typed_reading_pipeline.py",
    "tools/astrology_evidence_selector.py",
    "tools/astrology_interpretation_handoff.py",
    "tools/astrology_output_guard.py",
}
REGISTRY = re.compile(r"references/astrology/[a-z0-9_]+_claim_family_registry\.json")
MAX_BYTES = 1_048_576


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(data):
    return {
        "byte_size": len(data),
        "sha256": sha(data),
        "git_blob_sha": hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest(),
    }


def require(condition, message):
    if not condition:
        raise ValueError(message)


def admitted_ids(admission):
    require(admission.get("status") == "PRODUCTION_ADMITTED", "production admission required")
    ids = admission.get("admitted_research_registries")
    require(isinstance(ids, list) and ids and all(isinstance(i, str) and i for i in ids)
            and len(set(ids)) == len(ids), "invalid admitted registry ids")
    return set(ids)


def registry_selection(paths, read, ids):
    selected = {}
    for path in sorted(paths):
        require(REGISTRY.fullmatch(path), f"not a claim-family registry: {path}")
        row = json.loads(read(path))
        record = row.get("record_id")
        if record not in ids or row.get("schema_name") != "interpretation_claim_registry":
            continue
        require(record not in selected, f"duplicate admitted registry: {record}")
        selected[record] = path
    require(set(selected) == ids, "missing admitted interpretation registry")
    return selected


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout


def tree_entries(root, commit):
    entries = {}
    for entry in git(root, "ls-tree", "-rz", commit, "--", "tools", "references/astrology",
                     BUNDLE, ADMISSION).split(b"\0"):
        if not entry:
            continue
        header, path = entry.split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        entries[path.decode("utf-8")] = (mode, kind, blob)
    return entries


def build(root, output, commit):
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "full commit SHA required")
    require(git(root, "rev-parse", "HEAD").decode().strip() == commit, "checkout commit mismatch")
    return _build(root, output, commit)


def pr_inputs_changed(root, base, head):
    """Trigger the same-run test pair for changes to actual companion inputs."""
    watched = TOOLS | {VERIFIER}
    delta = set(git(root, "diff", "--name-only", "--no-renames", "--no-ext-diff", "-z",
                    base, head, "--", *sorted(watched), "references/astrology").decode("utf-8").split("\0"))
    if delta & watched:
        return True
    changed_registries = {path for path in delta if REGISTRY.fullmatch(path)}
    if not changed_registries:
        return False

    # Resolve admitted registry paths on both sides to account for deletes or
    # renames. The normal pack builder still verifies HEAD against the merge.
    def admitted_paths(commit):
        entries = tree_entries(root, commit)

        def read(path):
            mode, kind, blob = entries[path]
            require((mode, kind) == ("100644", "blob"), f"not a tracked regular file: {path}")
            return git(root, "cat-file", "blob", blob)

        ids = admitted_ids(json.loads(read(ADMISSION)))
        selected = registry_selection((p for p in entries if REGISTRY.fullmatch(p)), read, ids)
        return set(selected.values())

    return bool(changed_registries & (admitted_paths(base) | admitted_paths(head)))


def _build(root, output, commit, *, pr=None, core_handoff=None):
    entries = tree_entries(root, commit)
    merged = tree_entries(root, pr["validation_merge_commit"]) if pr else None

    def read(path):
        entry = entries.get(path)
        require(entry is not None and entry[:2] == ("100644", "blob"), f"not a tracked regular file: {path}")
        if merged is not None:
            require(merged.get(path) == entry, f"PR head differs from validated merge tree: {path}")
        data = git(root, "cat-file", "blob", entry[2])
        require(len(data) <= MAX_BYTES and identity(data)["git_blob_sha"] == entry[2], f"Git identity mismatch: {path}")
        return data

    admit = read(ADMISSION)
    ids = admitted_ids(json.loads(admit))
    selected = registry_selection((p for p in entries if REGISTRY.fullmatch(p)), read, ids)
    payload = {p: read(p) for p in sorted(TOOLS | set(selected.values()))}
    bundle = read(BUNDLE)
    core = json.loads(bundle)
    require(core.get("source_repository") == REPO
            and core.get("authority") == "derived-transport-cache-only", "unexpected core authority")
    require(not payload.keys() & {row["path"] for row in core["source_files"]}, "core and companion overlap")
    meta = {
        "schema_version": PR_SCHEMA if pr else MAIN_SCHEMA,
        "authority": PR_AUTHORITY if pr else AUTHORITY,
        "source_repository": REPO,
        "playbook_commit": commit,
        "core_archive_sha256": core["archive"]["sha256"],
        "production_admission_sha256": sha(admit),
        "registries": selected,
        "files": {p: identity(data) for p, data in payload.items()},
    }
    if pr:
        require(core_handoff["files"].get(BUNDLE) == {
            "byte_size": len(bundle), "sha256": sha(bundle),
        }, "PR core handoff bundle identity mismatch")
        meta.update(pr)
    verifier = read(VERIFIER)
    meta.update(verifier_path=VERIFIER, verifier=identity(verifier))
    payload[VERIFIER] = verifier
    encoded_manifest = (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode("utf-8")
    require(sum(map(len, payload.values())) + len(encoded_manifest) <= MAX_BYTES,
            "interpretation transport size cap exceeded")
    output.mkdir(parents=True, exist_ok=False)
    for path, data in payload.items():
        dst = output / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    (output / MANIFEST).write_bytes(encoded_manifest)
    return meta


def pr_binding(number, head, base, merge, run_id):
    require(type(number) is int and number > 0, "invalid PR number")
    require(type(run_id) is int and run_id > 0, "invalid validation run ID")
    require(all(isinstance(s, str) and re.fullmatch(r"[0-9a-f]{40}", s)
                for s in (head, base, merge)) and len({head, base, merge}) == 3,
            "distinct exact PR head/base/merge SHAs required")
    return {"pull_request_number": number, "playbook_commit": head,
            "validation_base_commit": base, "validation_merge_commit": merge,
            "validation_run_id": run_id}


def read_pr_core_handoff(path, binding):
    manifest = json.loads(path.read_bytes())
    require(manifest.get("schema_version") == 1 and manifest.get("authority") == PR_CORE_AUTHORITY
            and manifest.get("source_repository") == REPO and manifest.get("bundle_path") == BUNDLE
            and type(manifest.get("pull_request_number")) is int
            and all(manifest.get(k) == v for k, v in binding.items() if k != "validation_run_id")
            and isinstance(manifest.get("files"), dict) and BUNDLE in manifest["files"],
            "PR core handoff identity mismatch")
    return manifest


def build_pr(root, output, core_manifest, *, event_name, event, repository, merge_sha, run_id):
    require(event_name == "pull_request" and repository == REPO, "only same-repository PR tests")
    pr = event["pull_request"]
    require((pr["head"].get("repo") or {}).get("full_name") == REPO
            and pr["base"]["repo"]["full_name"] == REPO and pr["base"]["ref"] == "main",
            "only same-repository PRs targeting main")
    require(event["number"] == pr["number"], "PR identity mismatch")
    binding = pr_binding(event["number"], pr["head"]["sha"], pr["base"]["sha"], merge_sha, run_id)
    head, base = binding["playbook_commit"], binding["validation_base_commit"]
    require(git(root, "rev-parse", "HEAD").decode().strip() == merge_sha,
            "validated checkout does not match CI merge commit")
    require(git(root, "rev-list", "--parents", "-n", "1", merge_sha).decode().split()
            == [merge_sha, base, head], "CI merge commit is not the PR base/head pair")
    core_handoff = read_pr_core_handoff(core_manifest, binding)
    return _build(root, output, head, pr=binding, core_handoff=core_handoff)


def checked_path(root, path):
    rel = PurePosixPath(path)
    require(not rel.is_absolute() and ".." not in rel.parts and str(rel) == path
            and "\\" not in path and ":" not in path, "unsafe relative path")
    item = root
    for part in rel.parts:
        item = item / part
        require(not item.is_symlink(), f"symlink under verified root: {path}")
    return item


def stage(package, root, commit, expected_digest):
    return _stage(package, root, commit, expected_digest)


def stage_pr(package, root, commit, expected_digest, *, core_manifest, number, base, merge, run_id):
    binding = pr_binding(number, commit, base, merge, run_id)
    require(not root.resolve().is_relative_to(PRODUCTION_CACHE.resolve()),
            "PR test requires an isolated root, not the production cache")
    read_pr_core_handoff(core_manifest, binding)
    return _stage(package, root, commit, expected_digest, pr=binding)


def _stage(package, root, commit, expected_digest, *, pr=None):
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "full commit SHA required")
    require(re.fullmatch(r"[0-9a-f]{64}", expected_digest), "expected artifact SHA-256 required")
    require(package.stat().st_size <= MAX_BYTES, "artifact exceeds size cap")
    archive = package.read_bytes()
    require(len(archive) <= MAX_BYTES and sha(archive) == expected_digest, "downloaded artifact digest mismatch")
    require(root.is_dir() and not root.is_symlink(), "verified core directory required")
    core = json.loads(checked_path(root, CORE_MARKER).read_bytes())
    require(core.get("verified") is True and core.get("repository") == REPO
            and core.get("playbook_commit") == commit, "core marker repository or commit mismatch")
    admit = checked_path(root, ADMISSION).read_bytes()
    ids = admitted_ids(json.loads(admit))
    core_paths = [row["path"] for row in core["files"]]
    require(ADMISSION in core_paths and len(core_paths) == len(set(core_paths)),
            "invalid verified core file inventory")
    for row in core["files"]:
        data = checked_path(root, row["path"]).read_bytes()
        found = identity(data)
        require(found["sha256"] == row["sha256"] and found["git_blob_sha"] == row["git_blob_sha"],
                f"core read-back mismatch: {row['path']}")
    with ZipFile(BytesIO(archive)) as z:
        infos = z.infolist()
        names = {i.filename for i in infos}
        require(len(names) == len(infos) and MANIFEST in names
                and sum(i.file_size for i in infos) <= MAX_BYTES
                and all(not i.is_dir() and not stat.S_ISLNK(i.external_attr >> 16) for i in infos),
                "invalid archive members")
        meta = json.loads(z.read(MANIFEST))
        require(meta.get("schema_version") == (PR_SCHEMA if pr else MAIN_SCHEMA)
                and meta.get("authority") == (PR_AUTHORITY if pr else AUTHORITY)
                and meta.get("source_repository") == REPO and meta.get("playbook_commit") == commit
                and meta.get("core_archive_sha256") == core["archive_sha256"]
                and meta.get("production_admission_sha256") == sha(admit),
                "companion does not match verified core and commit")
        files = meta["files"]
        require(names == set(files) | {MANIFEST, VERIFIER} and TOOLS <= set(files)
                and VERIFIER not in files, "unexpected or missing payload files")
        if pr:
            require(all(meta.get(k) == v for k, v in pr.items()), "companion PR/run identity mismatch")
        require(meta.get("verifier_path") == VERIFIER
                and meta.get("verifier") == identity(z.read(VERIFIER)),
                "PR verifier identity mismatch" if pr else "verifier identity mismatch")
        registries = set(files) - TOOLS
        require(meta["registries"] == registry_selection(registries, z.read, ids)
                and set(meta["registries"].values()) == registries, "unexpected or missing registry")
        payload = {p: z.read(p) for p in files}
    destinations = {p: checked_path(root, p) for p in payload}
    receipt = checked_path(root, PR_RECEIPT if pr else RECEIPT)
    require(not any(checked_path(root, name).exists() for name in (RECEIPT, PR_RECEIPT))
            and not any(dst.exists() for dst in destinations.values()),
            "fresh verified root required; no overwrite")
    for p, b in payload.items():
        require(identity(b) == files[p], f"companion file digest mismatch: {p}")
    for p, dst in destinations.items():
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("xb") as f:
            f.write(payload[p])
        require(identity(dst.read_bytes()) == files[p], f"companion read-back mismatch: {p}")
    result = {**meta, "verified": True, "artifact_sha256": expected_digest}
    with receipt.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    b = sub.add_parser("build")
    b.add_argument("output", type=Path)
    b.add_argument("--commit", required=True)
    pb = sub.add_parser("build-pr")
    pb.add_argument("output", type=Path)
    pb.add_argument("--core-manifest", type=Path, required=True)
    for action in ("stage", "stage-pr"):
        s = sub.add_parser(action)
        s.add_argument("package", type=Path)
        s.add_argument("verified_root", type=Path)
        s.add_argument("--commit", required=True)
        s.add_argument("--sha256", required=True)
        if action == "stage-pr":
            s.add_argument("--core-manifest", type=Path, required=True)
            s.add_argument("--pr-number", type=int, required=True)
            s.add_argument("--base", required=True)
            s.add_argument("--merge", required=True)
            s.add_argument("--run-id", type=int, required=True)
    a = parser.parse_args()
    if a.action == "build":
        result = build(Path.cwd(), a.output, a.commit)
    elif a.action == "build-pr":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        result = build_pr(Path.cwd(), a.output, a.core_manifest, event_name=os.environ["GITHUB_EVENT_NAME"],
                          event=event, repository=os.environ["GITHUB_REPOSITORY"],
                          merge_sha=os.environ["GITHUB_SHA"], run_id=int(os.environ["GITHUB_RUN_ID"]))
    elif a.action == "stage":
        result = stage(a.package, a.verified_root, a.commit, a.sha256)
    else:
        result = stage_pr(a.package, a.verified_root, a.commit, a.sha256, core_manifest=a.core_manifest,
                          number=a.pr_number, base=a.base, merge=a.merge, run_id=a.run_id)
    print(json.dumps({"action": a.action, "commit": result["playbook_commit"],
                      "files": len(result["files"]), "registries": len(result["registries"])}, sort_keys=True))


if __name__ == "__main__":
    main()
