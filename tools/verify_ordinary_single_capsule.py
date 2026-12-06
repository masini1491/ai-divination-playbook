"""Diagnostic only: verify and stage bytes; never import or run the candidate."""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import re
import sys
import zlib
from pathlib import Path

REPO = "masini1491/ai-divination-playbook"
CORE = "runtime/casting/core.py"
PROFILE = "chunked-model-mediated-opaque-handoff-v2"
RECEIPT = "ordinary-single-capsule-diagnostic-v1"
MAX_JSON = 64 * 1024
MAX_CORE = 64 * 1024


class Rejected(ValueError):
    pass


def check(condition, code):
    if not condition:
        raise Rejected(code)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_blob_sha1(data):
    header = f"blob {len(data)}".encode("ascii") + bytes([0])
    return hashlib.sha1(header + data).hexdigest()


def strict_pairs(pairs):
    output = {}
    for key, value in pairs:
        check(key not in output, "DUPLICATE_JSON_FIELD")
        output[key] = value
    return output


def read_limited(path, size):
    with path.open("rb") as f:
        body = f.read(size + 1)
    check(len(body) <= size, "INPUT_SIZE_LIMIT")
    return body


def json_object(body):
    try:
        value = json.loads(body, object_pairs_hook=strict_pairs)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise Rejected("INVALID_JSON") from exc
    check(type(value) is dict, "INVALID_JSON_OBJECT")
    return value


def trusted_identity(path, pinned_sha, commit):
    check(re.fullmatch(r"[0-9a-f]{40}", commit) is not None, "INVALID_COMMIT")
    data = read_limited(path, MAX_JSON)
    check(sha256(data) == pinned_sha, "TRUSTED_MANIFEST_HASH_MISMATCH")
    m = json_object(data)
    check(
        m.get("schema_version") == 3
        and m.get("authority") == "derived-transport-cache-only"
        and m.get("source_repository") == REPO
        and m.get("source_path") == CORE
        and m.get("payload_encoding") == "base64+zlib"
        and type(m.get("decoded_size")) is int
        and 0 < m["decoded_size"] <= MAX_CORE
        and re.fullmatch(r"[0-9a-f]{64}", str(m.get("decoded_sha256"))) is not None,
        "TRUSTED_MANIFEST_SCHEMA_MISMATCH",
    )
    return {
        "repository": REPO,
        "commit": commit,
        "core_source_path": CORE,
        "trusted_manifest_sha256": pinned_sha,
        "core_size": m["decoded_size"],
        "core_sha256": m["decoded_sha256"],
    }


def decode_capsule(body, expected_blob, identity):
    check(git_blob_sha1(body) == expected_blob, "CAPSULE_SOURCE_BLOB_MISMATCH")
    c = json_object(body)
    check(
        c.get("schema_version") == 2
        and c.get("authority") == "derived-transport-cache-only"
        and c.get("transport_contract") == PROFILE
        and c.get("source_repository") == REPO
        and c.get("source_path") == CORE
        and c.get("payload_encoding") == "base64+zlib"
        and c.get("chunk_encoding") == "ascii"
        and c.get("decoded_size") == identity["core_size"]
        and c.get("decoded_sha256") == identity["core_sha256"],
        "CAPSULE_IDENTITY_MISMATCH",
    )
    parts = c.get("chunks")
    check(type(parts) is list and 0 < len(parts) <= 32
          and c.get("chunk_count") == len(parts), "INVALID_CHUNK_COUNT")
    encoded = []
    for idx, part in enumerate(parts):
        check(type(part) is dict and type(part.get("index")) is int
              and part["index"] == idx, "INVALID_CHUNK_ORDER")
        s = part.get("payload")
        check(type(s) is str and s.isascii(), "INVALID_CHUNK_PAYLOAD")
        b = s.encode("ascii")
        check(len(b) == part.get("encoded_length"), "CHUNK_LENGTH_MISMATCH")
        check(sha256(b) == part.get("encoded_sha256"), "CHUNK_SHA256_MISMATCH")
        encoded.append(b)
    joined = b"".join(encoded)
    check(0 < len(joined) <= MAX_JSON and len(joined) == c.get("encoded_size"),
          "ENCODED_SIZE_MISMATCH")
    try:
        compressed = base64.b64decode(joined, validate=True)
        check(base64.b64encode(compressed) == joined, "INVALID_BASE64")
        dz = zlib.decompressobj()
        data = dz.decompress(compressed, identity["core_size"] + 1)
        check(len(data) <= identity["core_size"] and dz.eof
              and not dz.unused_data and not dz.unconsumed_tail, "INVALID_ZLIB_BOUNDARY")
    except (binascii.Error, zlib.error) as exc:
        raise Rejected("INVALID_BASE64_OR_ZLIB") from exc
    check(len(data) == identity["core_size"], "CORE_SIZE_MISMATCH")
    check(sha256(data) == identity["core_sha256"], "CORE_SHA256_MISMATCH")
    return data, len(parts), len(joined)


def marker_for(identity, blob, run_id):
    return {"schema": RECEIPT, "state": "VERIFIED_BYTES_ONLY", "run_id": run_id,
            "capsule_git_blob_sha1": blob, **identity}


def gate_readback(stage, expected):
    marker = stage / "diagnostic-marker.json"
    core = stage / "core.verified-bytes"
    check(marker.is_file() and not marker.is_symlink(), "MISSING_MARKER")
    check(json_object(read_limited(marker, MAX_JSON)) == expected, "MARKER_MISMATCH")
    check(core.is_file() and not core.is_symlink(), "MISSING_CORE")
    data = read_limited(core, MAX_CORE)
    check(len(data) == expected["core_size"], "STAGED_CORE_SIZE_MISMATCH")
    check(sha256(data) == expected["core_sha256"], "STAGED_CORE_HASH_MISMATCH")
    return data


def require_verify_receipt(path, marker):
    """Bind a persisted verify receipt to the independently supplied attempt."""
    check(path is not None and path.is_file() and not path.is_symlink(),
          "MISSING_VERIFY_RECEIPT")
    r = json_object(read_limited(path, MAX_JSON))
    check(
        r.get("schema") == RECEIPT and r.get("phase") == "verify"
        and r.get("status") == "PASS"
        and all(r.get(k) == marker[k] for k in (
            "repository", "commit", "run_id", "core_source_path",
            "trusted_manifest_sha256", "capsule_git_blob_sha1",
            "core_size", "core_sha256",
        ))
        and r.get("measured_size") == marker["core_size"]
        and r.get("measured_sha256") == marker["core_sha256"]
        and r.get("marker_readback") is True
        and r.get("verified_bytes_rehashed") is True
        and r.get("runtime_imported") is False
        and r.get("runtime_executed") is False
        and r.get("reading_fact_created") is False,
        "VERIFY_RECEIPT_MISMATCH",
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("phase", choices=["verify", "gate", "admit"])
    ap.add_argument("--trusted-manifest", required=True, type=Path)
    ap.add_argument("--manifest-sha256", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--capsule-blob", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--stage", required=True, type=Path)
    ap.add_argument("--capsule", type=Path)
    ap.add_argument("--verify-receipt", type=Path, help="Actual verify stdout, required by admit")
    args = ap.parse_args()
    evidence = {"schema": RECEIPT, "phase": args.phase, "run_id": args.run_id,
                "runtime_imported": False, "runtime_executed": False,
                "reading_fact_created": False}
    try:
        check(re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", args.run_id) is not None, "INVALID_RUN_ID")
        check(re.fullmatch(r"[0-9a-f]{40}", args.capsule_blob) is not None, "INVALID_BLOB_PIN")
        identity = trusted_identity(args.trusted_manifest, args.manifest_sha256, args.commit)
        marker = marker_for(identity, args.capsule_blob, args.run_id)
        check(not args.stage.is_symlink(), "INVALID_STAGE")
        evidence.update(identity)
        if args.phase == "verify":
            check(args.capsule is not None, "CAPSULE_REQUIRED")
            body = read_limited(args.capsule, MAX_JSON)
            data, count, payload_size = decode_capsule(body, args.capsule_blob, identity)
            args.stage.mkdir(mode=0o700, exist_ok=False)
            (args.stage / "core.verified-bytes").write_bytes(data)
            (args.stage / "diagnostic-marker.json").write_text(json.dumps(marker), encoding="utf-8")
            evidence.update(chunks_verified=count, capsule_json_bytes=len(body),
                            encoded_payload_chars=payload_size)
        if args.phase == "admit":
            require_verify_receipt(args.verify_receipt, marker)
        checked = gate_readback(args.stage, marker)
        if args.phase == "admit":
            evidence["verify_receipt_matched"] = True
        evidence.update(status="READY_FOR_RUNTIME_PROBE" if args.phase == "admit" else "PASS", capsule_git_blob_sha1=args.capsule_blob,
                        marker_readback=True, verified_bytes_rehashed=True,
                        measured_sha256=sha256(checked), measured_size=len(checked))
    except Rejected as exc:
        print(json.dumps({**evidence, "status": "REJECTED", "reason": str(exc)}, sort_keys=True))
        return 2
    except OSError as exc:
        print(json.dumps({**evidence, "status": "REJECTED", "reason": "IO_FAILURE",
                          "io_error_type": type(exc).__name__}, sort_keys=True))
        return 2
    print(json.dumps(evidence, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
