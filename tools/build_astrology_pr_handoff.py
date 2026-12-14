#!/usr/bin/env python3
"""Prepare a short-lived, same-repository PR test artifact (not a main release)."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

# CI invokes this file directly; resolve the sibling even in isolated Python.
if __package__:
    from .build_astrology_interpretation_handoff import pr_inputs_changed
else:
    from importlib.util import module_from_spec, spec_from_file_location

    _spec = spec_from_file_location("_astrology_companion", Path(__file__).with_name(
        "build_astrology_interpretation_handoff.py"))
    if _spec is None or _spec.loader is None:
        raise ImportError("could not load the adjacent Astrology companion builder")
    _companion = module_from_spec(_spec)
    _spec.loader.exec_module(_companion)
    pr_inputs_changed = _companion.pr_inputs_changed

REPO = "masini1491/ai-divination-playbook"
BUNDLE = "runtime/astrology/CHATGPT_DETERMINISTIC_CORE_BUNDLE.json"
VERIFIER = "tools/build_astrology_core_bundle.py"
PR_AUTHORITY = "workflow-pr-test-handoff-metadata-only"
SHA1 = re.compile(r"[0-9a-f]{40}")


def git(root, *args):
    p = subprocess.run(["git", *args], cwd=root, capture_output=True, check=True)
    return p.stdout


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def checked_sha(value):
    if not isinstance(value, str) or not SHA1.fullmatch(value):
        raise ValueError("expected full Git commit SHA")
    return value


def prepare(root, output, *, event_name, event, repository, merge_sha):
    if event_name != "pull_request" or repository != REPO:
        return None
    pr = event["pull_request"]
    if (not pr["head"].get("repo") or pr["head"]["repo"]["full_name"] != REPO
            or pr["base"]["repo"]["full_name"] != REPO or pr["base"]["ref"] != "main"):
        return None
    number = event["number"]
    if type(number) is not int or number <= 0 or pr.get("number") != number:
        raise ValueError("PR identity mismatch")
    head = checked_sha(pr["head"]["sha"])
    base = checked_sha(pr["base"]["sha"])
    merge_sha = checked_sha(merge_sha)
    blob = lambda commit, path: git(root, "cat-file", "blob", f"{commit}:{path}")
    bundle_bytes = blob(head, BUNDLE)
    verifier_bytes = blob(head, VERIFIER)
    core_changed = bundle_bytes != blob(base, BUNDLE) or verifier_bytes != blob(base, VERIFIER)
    if not core_changed and not pr_inputs_changed(root, base, head):
        return None
    if git(root, "rev-parse", "HEAD").decode().strip() != merge_sha:
        raise ValueError("validated checkout does not match CI merge commit")
    if git(root, "rev-list", "--parents", "-n", "1", merge_sha).decode().split() != [merge_sha, base, head]:
        raise ValueError("CI merge commit is not the PR base/head pair")

    if bundle_bytes != blob(merge_sha, BUNDLE) or verifier_bytes != blob(merge_sha, VERIFIER):
        raise ValueError("PR head bundle bytes differ from validated merge checkout")
    bundle = json.loads(bundle_bytes)
    if (bundle.get("source_repository") != REPO
            or bundle.get("authority") != "derived-transport-cache-only"):
        raise ValueError("unexpected bundle authority")
    # CI already ran the canonical generator in --check mode. Also bind every
    # project entry to the candidate head (not only the validated merge tree).
    project = set()
    for row in bundle["source_files"]:
        if row["origin"] != "playbook":
            continue
        path = row["path"]
        rel = PurePosixPath(path)
        if (rel.is_absolute() or ".." in rel.parts or str(rel) != path
                or "\\" in path or ":" in path or path in project):
            raise ValueError("invalid or duplicate bundle source path")
        project.add(path)
        data = blob(head, path)
        if (len(data) != row["byte_size"] or hashlib.sha256(data).hexdigest() != row["sha256"]
                or git_blob(data) != row["git_blob_sha"]):
            raise ValueError(f"bundle source does not match PR head: {path}")
    if not project:
        raise ValueError("bundle project source files missing")

    payload = {BUNDLE: bundle_bytes, VERIFIER: verifier_bytes, "PLAYBOOK_COMMIT": (head + "\n").encode("ascii")}
    manifest = {
        "schema_version": 1, "authority": PR_AUTHORITY, "source_repository": REPO,
        "playbook_commit": head, "pull_request_number": number, "validation_base_commit": base,
        "validation_merge_commit": merge_sha, "bundle_path": BUNDLE, "verifier_path": VERIFIER,
        "files": {
            path: {"byte_size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            for path, data in payload.items()
        },
    }
    output.mkdir(parents=True, exist_ok=False)
    for path, data in payload.items():
        dest = output / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    (output / "HANDOFF_MANIFEST.json").write_bytes(
        (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    result = prepare(Path.cwd(), args.output, event_name=os.environ["GITHUB_EVENT_NAME"],
                     event=event, repository=os.environ["GITHUB_REPOSITORY"], merge_sha=os.environ["GITHUB_SHA"])
    if result is None:
        print("No in-scope PR Astrology handoff input change; no acceptance artifact.")
        return
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as fp:
        print("package_ready=true", file=fp)
        print(f"playbook_commit={result['playbook_commit']}", file=fp)
    print(f"Prepared test-only Astrology artifact for PR #{result['pull_request_number']} "
          f"at {result['playbook_commit']}.")


if __name__ == "__main__":
    main()
