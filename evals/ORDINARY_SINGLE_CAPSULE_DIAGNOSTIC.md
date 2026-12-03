# Opt-in Ordinary Runtime single-capsule diagnostic

This is a **non-stochastic, manually invoked diagnostic**, not part of the ordinary
reading route. It does not change the normal transport priority, v2 fallback
admission, MCP use rules, runtime cache contract, or product acceptance criteria.

## Inputs and transport

1. Resolve the target repository ref to an exact Git commit.
2. Using the repository's admitted GitHub Connect route, obtain the exact bytes
   of `runtime/casting/CHATGPT_RUNTIME_CAPSULE.json` and the independent
   `runtime/casting/capsule-v3/MANIFEST.json` at that commit. Record the returned
   Git blob IDs; verify the manifest's identity before passing its independent
   SHA-256 pin to the verifier. Do not derive the expected core digest from the
   candidate capsule. A digest supplied alongside an untrusted input is not
   independent evidence.
3. Transfer the full capsule as data, without line normalization. Record whether
   the handoff was tool-to-tool or model-mediated. Do not fetch individual
   chunk files or switch transports within this diagnostic.
4. Work in a fresh isolated directory. Pass the capsule and trusted manifest
   files into the local Python diagnostic. Do not use the ordinary Runtime cache.

The test fixture is the existing v2 single-file capsule; using its format here
neither admits it as a fallback nor makes it the default for a reading.

## Verify and negative control

From an isolated checkout or snapshot, set the variables below to the previously
verified values from the exact commit. Set `runid` to a diagnostic-only correlation
ID and use a working directory with no existing `verified` or `missing-marker`.

```sh
python3 -I tools/verify_ordinary_single_capsule.py verify \
  --capsule capsule.json --trusted-manifest manifest.json \
  --manifest-sha256 "$manifest_sha256" --commit "$commit" \
  --capsule-blob "$capsule_blob" --run-id "$runid" --stage verified
```

The expected verification exit code is 0. It checks the capsule blob, in-file
chunk order/length/digests, strict Base64, a complete bounded zlib stream, and
the independently pinned core size/digest. It stages the bytes in a file not
named as an importable Python module, writes the diagnostic marker, reads it
back, and rehashes the staged bytes.

Run `gate` with the same pin and run-ID arguments, without `--capsule`, to check
read-back independently. For a negative control, create a separate directory
with only an exact copy of `verified/core.verified-bytes` and use
`--stage missing-marker`. The expected exit code is 2 with `MISSING_MARKER`;
the command must not create a replacement marker. The verifier never imports
or executes the staged bytes. It does not create an ordinary runtime marker
or a Reading Fact.

## Evidence and test scope

Save actual Python stdout, exit codes and relevant stderr as separate evidence.
A successful diagnostic stdout is a process receipt, not a signature, product
enforcement mechanism, or a claim that a model cannot skip the tool. If the
underlying tool event is unavailable, describe the source as reported rather
than independently verified. An unexpected exit code, missing stdout, or
mismatched receipt is not PASS. Preserve environmental errors separately and
evaluate whether they affected the required outputs.

Run the repository regressions with:

```sh
python3 -m unittest discover -s tests -p 'test_ordinary_single_capsule.py' -v
```

These tests use a synthetic commit label and repository fixture bytes. For an
actual product diagnostic, use exact source pins, a real tool result, and the
current product surface. A passing opt-in probe does not close Fresh-chat C,
authorize a release, or prove a stochastic cast.
