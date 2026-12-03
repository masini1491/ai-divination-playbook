# AI Divination ChatGPT MCP (selective release)

This directory is the deployable FastAPI MCP service for **three explicitly
allowlisted divination methods only:** Tarot, Meihua, Liuyao. It is **not** the
whole `ai-divination-playbook` repository, and must not automatically admit
Palmistry, Astrology, Zi Wei or new methods simply because they appear on main.

## Authority and release flow

- Canonical sources: five source files in `runtime/casting/` and `tools/` plus
  eleven approved method-owner markdown documents in `release_profile.json`.
- Generator: `python tools/build_chatgpt_mcp_release.py` (repo root).
- Output: hash-pinned files inside this directory. `source_manifest.json`,
  `source_integrity.json`, `policy_pack.json` are generated, never hand-edited.
- The GitHub Action `chatgpt-mcp-selective-sync.yml` runs on the narrow
  source, policy, and integration allowlist. It validates the candidate and
  generates exact-commit runtime/policy files, but **never pushes main**.
  Instead it creates an isolated `automation/mcp-release-<source-sha>` branch
  and Draft PR with only generated files.
- PRs created using the built-in `GITHUB_TOKEN` do not automatically trigger
  `pull_request` Actions. The release job explicitly dispatches
  `validation.yml` for the candidate branch. This requires `actions: write`,
  `pull-requests: write`, and repository permission for Actions to create PRs.
  No third-party token is needed; inability to create or validate the PR
  is a **release blocker**, not authorization to push main.
- A Git-linked Vercel project with **Root Directory** `integrations/chatgpt-mcp`
  deploys Production when generated release paths or MCP service code change;
  unrelated files outside the MCP deployment allowlist are skipped by `ignoreCommand`. The generated-only Draft PR
  must receive the intended CI checks and be deliberately approved/merged
  before Production is eligible. Enforce Required Status Checks and PR reviews
  in GitHub before promoting this process to routine use. Vercel READY alone
  is not a functional MCP smoke-test result.
- Palmistry, Astrology and Zi Wei remain outside the allowlist.

## Git Sync MCP 1.6.2 Stable (published)

**Published baseline:** [Git Sync MCP 1.6.2 Stable](https://github.com/masini1491/ai-divination-playbook/releases/tag/git-sync-mcp-v1.6.2); verified Production/tag target `44292f1ec5f3afa1696f8b7826299a67ee0b23a9`, canonical runtime source `4bb43124c30e59e5d34d32d30d4993e61c02fbf6`, runtime identifier `1.6.2-policy-first-only-rc`. PRs #445 and #446 were merged; the Stable Release was published and the temporary publisher removed. The RC identifier does not negate the Stable tag.

All six legacy MCP stochastic entrypoints (auto_divination, plan_batch_chunks, batch_divination, draw_tarot, cast_meihua, cast_liuyao) are unregistered, not merely hidden. Production direct JSON-RPC calls returned Unknown tool for all six. Historical records below do not describe callable current tools.

The only registered tools are `runtime_status`, `get_routing_policy`, `policy_divination`, `policy_plan_batch_chunks`, `policy_batch_divination`, `get_interpretation_policy`, `derive_meihua`, and `derive_liuyao`.

## Current Policy-first client contract

**Execution surface admission (client-side):** Only when the user explicitly requests Git Sync MCP for the current reading, or explicitly authorizes the specific MCP maintenance/test. A repository URL, ordinary divination request, tool availability or local runtime failure is not admission. Otherwise use repository-native GitHub Connect / local-runtime routing, without probing this MCP or silently switching surfaces. The server cannot verify user intent. `runtime_status.execution_surface_admission` and `get_routing_policy.client_contract.execution_surface_admission` advertise this constraint; they are not authentication or server-side enforcement. Existing facts remain no-recast. The eight tools, seven-field route decision and privacy boundaries are unchanged.

**Policy-first privacy boundary:** Question text, paraphrases and text-derived hashes remain with the caller. New casts use unrelated `question_id` matching `q_[0-9a-f]{16,32}`; IDs correlate receipts only, not idempotency or authentication. No legacy stochastic entrypoint is callable.

1. **Contract discovery:** After client-side execution-surface admission, call `get_routing_policy()` and read the full verified `METHOD_ROUTING.md`. Its `client_contract` additionally exposes exact seven-key `route_decision_schema`, complete `policy_batch_item_schema`, and batch limits. These schemas are derived from the actual runtime enums rather than an alternate policy source.
2. **Exact string values:** `psychology_comparison` -> tarot; `process_evolution` -> meihua; `outcome_completion` -> liuyao. `unclear` requests clarification. The English noun `comparison` alone is **not** an accepted judgment_function. `selection_basis` is `policy_routing` or `user_method_override`.
3. **Batch**: 1..12 independent items `{question_id, route_decision, tarot_count?}`; `chunk_size` 1..4 (default 3); `tarot_count` integer 1..24 (default 3). Four city-specific Tarot readings with counts 6/3/3/2 are **four items**, not 14. Preserve the position map locally before casting. Send only exact planned items and `expected_request_sha256` to `policy_batch_divination`.
4. **Interpretation:** `get_interpretation_policy(method, owner, offset=0, max_chars=12000)` supports lowercase `tarot|meihua|liuyao`; owner must be a full exact `.md` name (e.g., `TAROT.md`). `max_chars` is an integer between 1 and 16000 inclusive. All 11 approved owners are listed in the tool schema description.
5. **Failure observability:** New Policy-first preflight and invalid interpretation-owner parameters return `{status:"invalid_input",reason_code,field,expected,cast_executed:false,item_index?}` rather than opaque transport-level exceptions; malformed inputs are not echoed. Existing single-cast invalid statuses and no-RNG gate remain. Partial/randomized-batch failures preserve their separate receipt semantics; never automatically recast.
6. **Compact output:** `policy_divination(...,include_policy_excerpts=false)` preserves raw casts and SHA provenance without repeatedly returning the full manual. To interpret, fetch full selected method owner and `CHATGPT_OUTPUT.md` as needed; deterministic derive calls do not recast.

The 1.6.3 RC candidate aligns public metadata, explicit Git Sync routing and client-side execution-surface admission without changing canonical method-selection semantics, random draw engines or receipt storage. It is not a published Stable release; the 1.6.2 Stable baseline remains unchanged. Candidate public method identifiers are tarot, meihua, liuyao; internal randomizer provenance may still use plum. A successful single-cast response identifies the callable policy_divination endpoint in selected_tool rather than an internal legacy helper.

## Historical Git Sync MCP 1.4.2 stable runtime record (2026-11-04)

**Historical stable runtime:** `1.4.2-natural-language-timing` for **AI Divination Private – Git Sync only**. It is a separate MCP product release and does not change the whole Playbook `v0.x` release series.

| Identity / evidence | Verified 1.4.2 Stable |
| --- | --- |
| GitHub Tag and Release | [Git Sync MCP 1.4.2 — Stable](https://github.com/masini1491/ai-divination-playbook/releases/tag/git-sync-mcp-v1.4.2), `git-sync-mcp-v1.4.2` |
| Verified Production deployment commit / tag target | `3675ff4804bf5edcfbd7e871c2700ef618aadbce` (generated-release PR #428) |
| Exact pinned runtime/policy source | `fcefad4a591490351aef2d4d3edad297a0e9a5b0` (runtime identity PR #427; intentionally different from deployment commit) |
| Interpretation and routing | `canonical-owner-parity-v1`, `auto-routing-v2`, `runtime_status.verified=true` |
| Production | https://ai-divination-mcp-git-sync.vercel.app — Vercel `dpl_D3h9tYH9NDKHneGgXpp1DAaYYhJS` READY |
| Deployment CI | [Validate Playbook](https://github.com/masini1491/ai-divination-playbook/actions/runs/41753132278), `validate` and `casting-runtime` PASS |
| Publication | [One-shot publication PR #429](https://github.com/masini1491/ai-divination-playbook/pull/429); published, `draft=false`, `prerelease=false`; exact tag read-back PASS |

**Release delta:** Natural-language open-ended timing questions now request a usable horizon/window instead of being misrouted or raising an opaque batch-planning error. Numeric slash/ISO/Chinese calendar dates and cross-year discrete windows preserve Tarot/Meihua/Liuyao responsibilities. The connected Production MCP was exercised with independent nonrandom `plan_batch_chunks` probes for timing clarification, window comparison, bounded outcome and process evolution; no new user readings or casts were created.

**Unchanged guarantees and limits:** Tarot, Meihua and Liuyao remain the only admitted methods. Existing casting algorithms, raw receipts, request hash checks and pinned policy digests are unchanged; `storage=none`, no idempotency, no exactly-once or lost-response recovery. The older `git-sync-mcp-v1.4.1` Tag and Release remain intact. This release does not establish prediction accuracy or model-language equivalence.

## Historical Git Sync MCP 1.4.1 stable runtime record (2026-10-29)

**Stable runtime:** `1.4.1-private-acknowledged-chunks` for **AI Divination Private – Git Sync only**. This is a product-specific runtime status record; it is **not** a whole-Playbook `v1.4.1` tag/release and does not replace the repository's `v0.x` version series.

| Identity / evidence | Verified stable baseline |
| --- | --- |
| GitHub merged deployment commit | `c93bcc1bfa6855d71a298e93cf244ff23a88a67b` (PR #418; prior PR #416 merge: `8604ca2ee222ea96cccce5db3c72d9c5acea46fe`) |
| Exact pinned engine/policy source | `38898aec30668056459bb0551f77ba6e72f805d7` (intentionally different from the deployment commit) |
| Interpretation policy | `canonical-owner-parity-v1`; `runtime_status.verified=true` |
| Production | `https://ai-divination-mcp-git-sync.vercel.app` — Vercel deployment `dpl_G7cQgKGFRbV93bAr2nJdAvwvn7xC` READY, aliased to this URL |
| Main CI | [Validate Playbook](https://github.com/masini1491/ai-divination-playbook/actions/runs/40822874022) and [Selective ChatGPT MCP Release](https://github.com/masini1491/ai-divination-playbook/actions/runs/40822874006) both succeeded for `c93bcc1b` |

**Supported scope:** Tarot, Meihua and Liuyao only. `batch_divination` supports 1–12 independent mixed-method items per invocation with `compact-original-cast-v2` receipts, unique receipt IDs, and SHA-256. `plan_batch_chunks` performs **no casting**, with default `chunk_size=3`, producing four ordered groups for 12 items. Its `request_sha256` can be required by `batch_divination(expected_request_sha256=...)`; a mismatch rejects the request with `INVALID_ARGUMENT` **before** drawing. Completed receipts are retained in partial-failure responses, and clients must acknowledge/save each group's response before the next group.

**Acceptance provenance:** The 2026-10-29 ChatGPT web acceptance handoff reported 12/12 real readings across four acknowledged chunks, expected request hashes matched, four distinct batch IDs, unique receipt IDs, independently recalculated receipt SHA-256 values, complete Liuyao three-coin source data, and an intentional bad request hash rejected without a new receipt. These stochastic acceptance casts were **not rerun** for this documentation-only stable marking. Current independent checks confirmed the live MCP runtime identity, GitHub PR/CI state and Vercel Production deployment.

**Known limits:** `storage=none`. A completely lost response cannot be retrieved; **exactly-once**, server-side acknowledgement, idempotency and automatic safe retry after an ambiguous failure are **not supported**. A request hash is an input-consistency guard, not an idempotency/recovery token. Palmistry, Astrology, Zi Wei and any newly added repository methods are outside this Production allowlist. Runtime rule availability does not guarantee identical LLM prose or prediction accuracy.

**Tag/Release publication:** The dedicated [Git Sync MCP 1.4.1 — Stable](https://github.com/masini1491/ai-divination-playbook/releases/tag/git-sync-mcp-v1.4.1) GitHub Release is published with tag `git-sync-mcp-v1.4.1` pointing to verified deployment commit `c93bcc1bfa6855d71a298e93cf244ff23a88a67b` (not the pinned runtime source commit). This is specific to Git Sync MCP, not a whole-Playbook `v1.4.1` version; the repository `v0.x` releases remain independent.

## Failure-safe handling of lost batch responses (no persistence)

The MCP still has **no server-side reading storage**. A fully lost HTTP response
cannot be recovered, and no mechanism can guarantee exactly-once random casting
across an ambiguous network failure without additional durable state or a
different randomization protocol. Do not claim otherwise.

Use `policy_plan_batch_chunks(items, chunk_size=3)` when reliability matters. The
plan validates the client-selected route decisions **without drawing**. It
returns ordered small groups with input SHA-256. Call `policy_batch_divination` for
one group with `expected_request_sha256` set to its planned
`request_sha256`. A mismatch is rejected before a random cast.
Capture the complete receipts, compare the echoed `request_sha256` and
verify the labels/count/IDs,
then acknowledge locally by preserving the JSON before submitting the next.
A 12-question plan defaults to four groups of three. This can limit the
maximum ambiguous/lost group to three questions instead of twelve, but it
**does not** restore any lost output and it does not turn a failed call into a
safe automatic retry. Use a smaller group size (1–2) for especially important
questions.

This request digest checks only that the *submitted items* equal the planned
items. It is **not** an idempotency key, receipt recovery handle, authentication,
or durable server acknowledgement. Chunk acknowledgement is a CLIENT procedure:
the MCP service cannot verify that ChatGPT preserved a result or prevent an
unacknowledged next-chunk call because it intentionally stores no progress.

If any response is lost, stop. Previously acknowledged receipts remain
valid, and an unacknowledged group's result is **unknown**. Recasting is a
new reading and requires the user's explicit decision. Never mark unknown
casts as skipped, not executed, or successfully recovered.

## Repeated casts / multiple independent questions

- For two to **twelve** independent user-requested readings, call `policy_batch_divination` with distinct opaque question IDs and client-selected, SHA-pinned route decisions. Each item uses Tarot, Meihua or Liuyao, so interleaved order such as Tarot → Liuyao → Meihua → Tarot is supported. For more than 12, use successive batches without reusing old receipts. The server pre-validates all IDs, route decisions and applicable completion gates before any random cast.
- Every successful label receives its own **compact original stochastic-choice receipt**, timestamp and SHA-256, with an invocation-unique `batch_id`, per-receipt `receipt_id`, index and source identity. The original random choices are kept; redundant derivable line metadata is intentionally omitted to reduce ChatGPT transport/context pressure. For Liuyao, all six 6/7/8/9 raw lines **and the original three-coin values for each line** are retained, along with the cast timestamp. Meihua keeps original A/B, Tarot keeps all actual cards. These are sufficient to reconstruct deterministic method facts later without random recasting.
- Policy text is NOT repeated with each item: after storing receipts, read the pinned method owner and `CHATGPT_OUTPUT.md` once per distinct method using `get_interpretation_policy`.
- Multiple batch calls can be interleaved with single `policy_divination` or deterministic `derive_meihua`/`derive_liuyao` calls. Tests additionally run the *actual bundled hash-verified engines* and the local MCP HTTP transport with a fixed, nonrandom test source, checking that 12 receipts remain independently reconstructible. Preserve the per-batch IDs and the receipt hashes across those calls. An unchanged label in a later batch is NOT the same reading.
- The interleaving regression sends **ten distinct MCP HTTP tools/call invocations** (four two-item batches, three compact independent Policy-first casts, two deterministic derivations, one owner read). That gives **eleven new casts across all three methods** and rechecks each saved receipt after every later tool invocation; this complements the separate 12-casts-in-one-batch regression. These are fixed-test-source engine calls, not personal divinations.
- The service remains `storage=none`: if an original receipt is lost or truncated by the ChatGPT client, **it cannot be restored**. A partial failure returns all prior receipts; never rerun completed labels. Never claim a batch is complete unless all expected labeled receipts are present.
- This new tool does not make calls transactional across RNG failures: a failed current label may have consumed randomness. Do not automatically retry it without explicit user authorization.

## ChatGPT web plugin release acceptance

After a reviewed squash merge and **explicit authorization** for normal Production deployment, verify the existing connected **AI Divination Private – Git Sync** plugin from a fresh ChatGPT web conversation. Do not update or replace the legacy plugin. Do not mistake a READY Preview for a Production release.

1. Call `runtime_status` on **Git Sync**, not the legacy plugin. Expect the exact approved candidate runtime identifier, `interpretation_policy_version=canonical-owner-parity-v1`, `verified=true`, `policy_first_only=true`, and the pinned canonical `runtime_source_commit`. Compare public methods with the routing schema. Verify the eight-tool catalogue and six retired names at the transport boundary; READY alone does not prove the contract.
2. Confirm that `get_interpretation_policy` is available in the ChatGPT web tool catalogue. If missing after Production is READY, refresh/reconnect **only this Git Sync plugin** through ChatGPT's plugin settings, then recheck. Do not assume the tool manifest refreshes instantly.
3. With a fixed existing cast, read its pinned full method owner and `CHATGPT_OUTPUT.md` using `get_interpretation_policy`; derive fixed Meihua/Liuyao facts only when required. Do not call a stochastic endpoint for reinterpretation. Separate approved synthetic casting tests from no-draw checks.
4. For the three methods, read the full canonical owners via `get_interpretation_policy`, verify hashes and excluded methods, and separately carry out the paired model interpretation review. Report factual/policy availability separately from human-language interpretation equivalence.

The service only provides verified method facts and canonical interpretation source material. ChatGPT still synthesizes natural language; consistency depends on following the returned rules and the model's behavior.

## Interpretation policy parity (Tarot / Meihua / Liuyao)

- `policy_divination` defaults to compact evidence and pinned owner references. With `include_policy_excerpts=true`, it provides the full selected method owner and `CHATGPT_OUTPUT.md`; read any omitted required owners through `get_interpretation_policy` before interpreting. Partial text is not complete coverage.
- The advertised `get_interpretation_policy(method, owner, offset, max_chars)` retrieves exact original text for shared allowlisted owners or that method's own owner (eleven approved files in total) in bounded contiguous chunks. Cross-method document requests are rejected; for legitimate two-method reconciliation, fetch each method's owner under its correct method and consult the shared `CROSS_VALIDATION.md`. Follow `next_offset` to exhaustion and verify stable `source_commit`, `owner` and `sha256` across chunks before claiming full coverage.
- Apply `QUESTION_DESIGN.md` and `INPUT_CONTRACT.md` when contract/position/horizon design materially matters; `READING_LIFECYCLE.md` for follow-ups/recasts; `READING_RECORD.md` for user-managed records; `CROSS_VALIDATION.md` for admitted cross-method reconciliation. Do not imply those owners were read solely because the MCP bundled them.
- Existing fixed Tarot cards / Meihua / Liuyao facts: call `get_interpretation_policy` for the known method and output owners **without any new draw/cast**; only derive from fixed facts when needed. An unsupported or unknown method must not be replaced by another method.
- `include_policy_excerpts=false` is compact evidence mode, **not** permission to interpret without loading required canonical rules.
- Policy integrity is checked **before** invoking a new stochastic draw: a missing/tampered owner pack blocks casting instead of creating a partial reading. The loaded policy pack must contain **exactly the approved eleven owners**, match the engine source manifest's repository/commit, and retain valid SHA-256 **and Git blob SHA-1** for each owner.
- Transport smoke tests verify that complete method/output owners and exact SHA-pinned paginated rules reach the MCP caller, and that invalid owner requests or failed policy integrity do not yield a new cast.
- This service still produces method facts, not deterministic natural-language interpretations. Rule-access parity does not imply identical prose, validity of predictions, or reading-record persistence.

## Safety and guarantees

Canonical sources are read from an *exact Git commit* (not a moving HTTP URL)
with Git blob IDs, SHA-256 and sizes checked. The adapter fails closed on
hash/version violations. Selected policy-owner text is bundled verbatim and
short, explicitly marked excerpts accompany tool results; this is not a claim
that a single reading loads or enforces every section of the entire Playbook.
New methods require a reviewed change to profile, generator, server and tests.

Source-version equality means provenance and method rule sync, **not** identical
random draws, identical free-form LLM wording, or automatic Plugin UI refresh.

### Local check

```sh
python -m unittest discover -s tests/chatgpt_mcp -v
python tools/build_chatgpt_mcp_release.py
python tools/build_chatgpt_mcp_release.py --check
```

A Vercel deployment becoming READY is only a build result; actual `tools/list`
and Policy-first transport smoke tests are required before remapping an existing
user-facing plugin to the new service. The legacy MCP endpoint is not modified
by this repository change.
