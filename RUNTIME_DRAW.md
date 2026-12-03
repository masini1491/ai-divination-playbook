# ChatGPT Runtime Draw｜程式抽牌／起卦治理

本章是 ChatGPT／AI 自行執行 stochastic draw / cast 的 canonical runtime authority。

Canonical stochastic core 與完整 Runtime adapter：

```text
runtime/casting/core.py        # canonical stochastic core
runtime/casting/randomizer.py  # full adapter layer（Python / CLI / HTTP），直接重用 core.py；HTTP 不屬 ordinary ChatGPT routing
```

Free ChatGPT cold-start transport artifacts：

```text
runtime/casting/capsule-v3/MANIFEST.json       # preferred streaming transport
runtime/casting/capsule-v3/chunk-XX.txt        # individually retrievable opaque chunks
runtime/casting/CHATGPT_RUNTIME_CAPSULE.json   # v2 compatibility fallback
```

這些檔案都只是由 `core.py` 產生的 derived byte-transport cache，不取得 stochastic policy／algorithm authority；只有 deterministic reassembly後的 decoded bytes以 size + SHA-256 驗證等於 canonical `core.py`，才可執行。

支援：Tarot、Meihua、Liuyao three-coin raw cast。六爻 deterministic structured facts 由 `LIUYAO.md` 治理。

> **Language-model generation ≠ random draw / cast。** 宣稱 Runtime Draw / Cast 必須有真正 canonical runtime execution result。

## Section Router｜最低必要載入

- **普通代抽／代起卦 + verified cache PASS** → `Fast Path` + 對應 Method Contract + `Execution` + `Fact / Fail-Closed`；STOP。
- **cache FAIL／首次 acquisition** → `Cold-start Recovery Gate` → 必要時再讀 `Acquisition`。
- **多個合法獨立 readings** → `Automatic Batching`。
- **完整 provenance／audit／保存** → 再讀 `Provenance` + `READING_RECORD.md`。
- **補占／重占／copy-ready** → `READING_LIFECYCLE.md`／`CHATGPT_OUTPUT.md`。
- **維護 Randomizer** → 本檔 `Validation` + `runtime/casting/**` + `tests/casting/**`。

不要為形式載入 acquisition／audit／maintenance sections。**Fast path 已足夠時就 STOP。**

## Explicit Git Sync MCP execution surface

此例外只適用於使用者明確指定 AI Divination Private – Git Sync 且 host 已配置合法工具的請求；不是 ordinary ChatGPT 對 project HTTP API 的 fallback。Repository read 仍遵守 GitHub Connect-only。此介面只支援 Tarot／Meihua／Liuyao；不得替換不支援的方法。

- 既有 Draw / Cast Fact：保留原事實、方法與來源；以 `get_interpretation_policy` 讀取適用的完整釘版 owner，必要時僅對固定事實做 deterministic derivation。不得呼叫新題抽牌／起卦工具。
- 新題：先呼叫 `get_routing_policy`，取得 complete=true 的完整 SHA-pinned METHOD_ROUTING.md；依其規則由 ChatGPT 選擇主要 judgment function／method，固定最小題目契約。原樣保留 source_commit、policy_sha256；依 client_contract 組合 route_decision。需要補充規則或澄清時先完成該步驟。
- 只傳與題目內容無關的 opaque question_id、route_decision 及契約允許的必要參數，不傳題目原文、摘要或文字衍生雜湊。單題走 `policy_divination`；多筆獨立題走 `policy_plan_batch_chunks` → 每次一個已規劃 digest 的 `policy_batch_divination` chunk → 驗證並保存完整原始 receipts 後才進下一組。
- 只接受 actual MCP execution 的原始結果與 provenance；依 Stochastic Fact Completeness Gate 核對必要欄位。解讀前取得完整方法 owner 與 CHATGPT_OUTPUT.md；不得將摘要當完整規則。
- 工具不可用、來源不符、契約拒絕或回應不確定時 fail closed；不得自動重抽、改叫已退役工具、默默切換 local runtime 或 HTTP endpoint。切換執行介面需使用者明確同意。

## Runtime Hot Path｜stochastic first-view recovery

```text
Question Contract fixed
→ stochastic method selected + fresh fact required: same-turn runtime.draw; DO NOT defer to a future runtime
→ ordinary ChatGPT: Vercel / Web UI / HTTP `/api/cast` = NON-ROUTING; DO NOT probe/call/wait/redirect
→ connector read-only / cannot execute source ≠ host Python unavailable
→ actual Python tool: local Runtime / capsule probe
→ PASS: execute canonical entrypoint → Draw / Cast Fact (actual tool envelope only)
→ MISS / import fail / canonical source readable but not directly executable
   → PLAYBOOK_INDEX.json → runtime.draw.materialization_contract
   → Cold-start Recovery Gate → Acquisition (A1 receipt gate if eligible)
```

Vercel／HTTP deployment state不影響 Runtime/Python capability判定；GitHub Connect limits或missing workflow dispatch也不是 Python-unavailable evidence。**MISS ≠ unavailable**：resolve `runtime.draw.materialization_contract`，exhaust admitted recovery。

Retrieval ≠ materialization ≠ execution. Capsule: actual Python verify + retain before next fetch. Before interpretation, no actual tool-returned execution envelope → STOP; no new fact or PASS.

## Cold-start Recovery Gate｜Free ChatGPT 首次不可過早判 unavailable

- Tarot／Meihua／Liuyao 的 local cache／tool／import MISS **≠ runtime unavailable**。
- ordinary ChatGPT 對 project-owned Vercel deployment／Web UI／HTTP casting surface一律 **non-routing**；不得把 probe／call／wait／redirect 插在 cache/direct MISS、materialization 或 fail-closed boundary之間。
- GitHub Connect 已能讀 canonical `core.py`，但 connector本身不能 execute connector-visible source，**也 ≠ runtime unavailable，更不等於 host Python unavailable**；這只建立 direct-execution path MISS。
- **Forbidden Python-unavailability inference：** GitHub Connect read-only、connector不能執行 source、沒有 workflow dispatch／遠端 runner權限、project HTTP unavailable，都不能單獨或合併證明 Python execution不存在。
- 若 current host實際暴露 Python execution surface，MUST 在同一 turn繼續 `runtime.draw.materialization_contract` → `Acquisition`；依執行介面的資格選 A／A1／B，不得先要求使用者提供 raw cast。
- 只有 current-host capability inspection／actual execution attempt顯示 Python surface不存在或被阻擋，才可標示 execution-capability boundary；不得用 connector限制代替這份 evidence。
- 同一 conversation/session 若剛完成過 verified canonical Python execution，該成功是正向 capability evidence；除非有 current tool removal／execution failure等新 evidence，不得無故降級成「Python 不可用」。
- AI 代抽／代起時，任一上述 MISS → `PLAYBOOK_INDEX.json → runtime.draw.materialization_contract` → 本檔 `Acquisition`；先 exhaust applicable admitted recovery，才可進 manual fallback。

## Stochastic Fact Completeness Gate｜不可跳過

任何 **AI／Runtime 新產生** 的 Tarot／Meihua／Liuyao stochastic result，只有在同一 canonical execution envelope 同時具備 stochastic result、`generated_at_utc`、`generated_at_taipei`、`timezone = Asia/Taipei` 與 runtime/source provenance 時，才成立為 Raw Draw / Cast Fact。此 envelope 必須來自本題實際合法執行工具回傳，不得由助理文字、預期 schema、manifest／blob metadata、source retrieval 或測試 PASS 補造。

Evidence boundary：retrieval PASS 只證明取得來源；materialization PASS 只證明完成適用 bytes／hash／import／invariants 驗證；execution PASS 必須有 canonical entrypoint 的實際 tool-returned execution envelope。Ordinary reading 先以實際 Python 工具做 cache／capability probe，依既有 recovery 走到執行或精確 blocker；未嘗試不能宣稱 Python unavailable。缺 execution envelope 時不得輸出新牌卦、衍生事實、timestamp 或成功狀態；已取得的合法既有 facts 仍按原 provenance 處理。

缺任一項 → `STOCHASTIC EXECUTION FACT INVALID` → **立即停止 interpretation / deterministic downstream / record / Vault write**。不得拿聊天室時間、commit time、事後 `now()` 或估計值補成原 execution timestamp；需要正式 reading 時只能重新執行 canonical stochastic entrypoint，形成新的 execution identity。

正式 stochastic execution entrypoint 只有 `core.execute_stochastic()`；full `randomizer.generate_payload()` 必須 delegate 到它。`core.py` 內 `_..._raw` helper 只是 implementation detail，其 bare return value永遠不是有效 Reading Fact。

## Fast Path｜普通占問預設

```text
Question Contract fixed
→ fixed-slot probe
→ PASS
→ reuse already-loaded module if available; otherwise import cached module
→ one direct generate_payload() call
→ compact_ai_payload()
→ Draw / Cast Fact fixed
→ Interpretation
```

條件：Python 可執行、fixed cache 通過最低 probe、方法已驗證、無 Randomizer-specific refresh trigger。


PASS 後：

- 不抓 GitHub、不重新 materialize、不跑 full smoke；
- 同 interpreter 且 cache identity 未變 → reuse imported module；不重啟 CLI/subprocess；
- runtime restart 後不得假設 module reuse；新 interpreter 從 verified cache import；
- 新 question identity 仍 fresh RNG；不得重用 outcome；
- compatible independent readings 依 `Automatic Batching` 合併 calls；
- 用 `compact_ai_payload()`／`ai-json`；新 stochastic result 須在牌／卦前列 `YYYY-MM-DD HH:mm:ss（Asia/Taipei）`，不顯示 `+08:00`；audit→full JSON。

核心：**verified runtime；每題 fresh draw；最低充分 facts。**

## Cache Probe｜先本地、後 GitHub

完整 Runtime fixed cache：

```text
/mnt/data/divination-casting-runtime/randomizer.py
/mnt/data/divination-casting-runtime/verification.json
```

Free ChatGPT capsule core cache（只在完整 Runtime cache FAIL 後於 `Acquisition` probe）：

```text
/mnt/data/divination-casting-runtime/core.py
/mnt/data/divination-casting-runtime/capsule_verification.json
```

`/mnt/data` 不可寫時唯一 fallback：

```text
<runtime-workspace>/.divination-casting-runtime/<same filenames>
```

不 broad filesystem search，不靠 memory 猜第三個位置。

完整 Runtime 最低 probe：

- `randomizer.py` + `verification.json` 存在可解析；
- marker SHA-256 與 script 一致；
- source repository / path / commit 符合 marker；
- algorithm/schema 與 script 一致；
- 本次方法最低 invariant PASS。

Capsule core 最低 probe：

- `core.py` + `capsule_verification.json` 存在可解析；
- marker `cache_locator_version = 4`；
- marker SHA-256 與 `core.py` 一致；
- source repository / `runtime/casting/core.py` / commit 符合 marker；
- `core_version`／algorithm version／supported methods 與 module 一致；
- import 後呼叫穩定公開 probe `core.runtime_invariants()`，結果須與同 commit capsule 的 `runtime_invariants` 完全一致；不得自行猜 `TAROT_DECK`、`DECK` 等 implementation symbol；
- 本次方法最低 invariant PASS。

Method invariants：

```text
Tarot  → 78 unique cards
Meihua → A/B + 8×8 mapping
Liuyao → six 6/7/8/9 lines, bottom-to-top, 6/9 changing, 7/8 static
```

完整 Runtime probe PASS → Fast Path。Capsule core probe PASS → `Execution` 的 `D. Verified capsule core`。只有以下 trigger 才重新確認 source：使用者要求最新版／重新同步、concrete source-update evidence、audit 需要 marker 沒有的 provenance、相關 probe FAIL。

**Playbook HEAD 更新本身不是 Randomizer refresh trigger。Fresh question means fresh RNG, not fresh program acquisition。**

## Identity-First Refresh｜合法 refresh trigger 成立後仍先比 runtime identity

只有前節列出的 Randomizer-specific refresh trigger 已合法成立時才進本節。**Refresh trigger成立 ≠ 必須重新 materialize。**

最低成本順序：

```text
verified local cache + marker
→ cheap current repository HEAD/ref probe
→ compare cached runtime_source_commit ... current HEAD
→ inspect cached runtime_source_path only
   ├─ unchanged
   │  → reuse verified local bytes / imported module when safe
   │  → update observed currentness / provenance marker if needed
   │  → fresh stochastic execution
   └─ changed / renamed / compare incomplete / cached commit unavailable
      → exact current source identity verification
      → bytes unchanged
         → reuse verified local bytes
         → refresh provenance/currentness only
      → bytes changed / identity inconclusive
         → Acquisition
         → verify + materialize + bounded smoke
         → fresh stochastic execution
```

Identity rules：

- full Runtime cache identity owner path：`runtime/casting/randomizer.py`；
- capsule-core cache identity owner path：`runtime/casting/core.py`；
- cached `runtime_source_commit` 是 **materialized byte provenance**；current Playbook HEAD 是 **repository freshness observation**，兩者可以不同；
- compare 結果顯示 cached runtime source path 未變 → **MUST NOT** 為了 current HEAD 不同而重新抓 source/capsule、重新 materialize或重跑 full smoke；
- path changed、rename、compare truncation/ambiguity、cached commit無法比較，才進 exact current source identity fallback；
- exact current source hash/byte identity與 cache一致 → 保留 cache；只更新 currentness/provenance metadata，不重寫 executable bytes；
- 只有 source bytes真的改變或 identity 無法可信證明一致時，才進 Acquisition；
- provenance metadata若擴充，必須區分 materialized source identity 與 last-checked repository identity；不得把 current HEAD 回填成舊 executable bytes 的 source commit。

核心：**refresh currentness first；rematerialize only on material runtime identity change。**

## Acquisition｜只有 cache FAIL 或 identity change 才讀

```text
Python capability
→ full Runtime fixed-cache probe FAIL
→ capsule-core cache probe
→ PASS ? execute verified core : continue
→ GitHub Connect resolve ai-divination-playbook ref → exact commit
→ preferred: exact full-runtime handoff when product bridge exists
→ otherwise: A1 single-capsule receipt gate when eligible
→ if A1 is not eligible before handoff: B preferred capsule-v3 streaming transport
→ if v3 transport is unavailable/blocked: v2 single-file capsule compatibility fallback
→ write verified cache + marker
→ bounded smoke
→ import
→ fresh execution
```

### A. Preferred full-runtime byte-preserving bridge

這條路徑由三個彼此獨立的 capability 組成：

```text
GitHub source acquisition
→ connector→Python byte-preserving payload handoff
→ Python materialization / verification / execution
```

若產品能把 GitHub Connect 回傳的完整 payload 直接、可觀察、可驗證地交給 Python，優先使用完整 Runtime：

```text
GitHub Connect fetch exact runtime/casting/randomizer.py as base64
→ pass returned complete base64 payload into Python as data only
→ Python base64.b64decode(...)
→ write decoded bytes to fixed cache randomizer.py
→ SHA-256 / marker / method invariant verification
→ import or CLI execute that fixed-cache file
```

這條 bridge 只搬運 canonical bytes，不授權 Python 自己連 GitHub，也不授權模型重建 source。Python 端允許的 materialization logic 只應處理 base64 decode、filesystem write、hash／marker 驗證與 canonical module import／execution；不得在 bridge 中重寫 RNG、牌組、A/B、coin、mapping、schema 或 provenance core。

### A1. Ordinary single-capsule receipt gate｜冷啟動候選

限 Ordinary Tarot／Meihua／Liuyao 新事實需求、Python 實際可用、兩種本機 cache MISS，且 A 的 full-runtime 直接交接不成立。已驗 cache、既有事實、明確 MCP 或其他方法不進 A1。這是同一 canonical core 的 acquisition 路徑，不借用 C 相容備援的觸發條件。

1. 用 GitHub Connect 讀同一 exact commit 的 `tools/verify_ordinary_single_capsule.py`、`runtime/casting/CHATGPT_RUNTIME_CAPSULE.json`、`runtime/casting/capsule-v3/MANIFEST.json`。交接後用 Python 核對三份原始 Git blob，從獨立 manifest bytes 建立 SHA-256 pin。不得重建驗證器、正規化整檔或用 Python 連網。
2. 新建隔離 staging 與獨立 Run ID；以驗證器執行 `verify`。只把本次**實際 Python 程序退出碼 0 的 stdout**原樣留存為 receipt。不得將預期 schema、舊 receipt 或助理文字當成回傳。
3. 用同一驗證器執行 `admit`，沿用 exact commit、manifest pin、capsule blob、Run ID 與 staging，另傳 `--verify-receipt`。它核對 receipt 身分、marker 及 staged core SHA-256。只有本次實際回傳 exit 0 + `READY_FOR_RUNTIME_PROBE` 才可進既有 runtime probe。未見實際回傳就 STOP。
4. 只有已授權正式占問，才可在執行 Python 呼叫內讀同一 staging 的 `core.verified-bytes`，再核對 size/SHA，以 `compile` 載入 exact bytes、對照獨立 manifest 的 `runtime_invariants()`，然後進既有 `core.execute_stochastic()` 及 Fact Gate。不得用 stub 或改寫 core。A1 不搬入或變更普通 cache。若授權只到抽卦前，取得 READY 後 STOP，不載入或執行 core。

若交接前工具確實不支援 A1 必要的整檔取得，沿用既有 B／C eligibility；GitHub Connect authority 不足仍是 `ACCESS BLOCKED`。機器索引的 preferred streaming artifact 指 B，不代表跳過本節的 A1 qualification。一旦 A1 開始交接，截斷、hash mismatch、receipt 缺失／錯誤、staging 失效均 STOP，不自動改走 B／C／MCP。缺真實工具回傳不得報 materialization、admission、execution PASS 或生成 Reading Fact。Receipt 不是簽章，也不是 host 強制模型呼叫工具的證明。

候選驗收見 [cold-start receipt product scenario](evals/ORDINARY_COLD_START_RECEIPT_PRODUCT_SCENARIO.md)。

### B. Free ChatGPT streaming capsule transport v3｜優先

若 GitHub acquisition PASS、Python PASS，但產品沒有完整 connector→Python automatic payload bridge，優先使用 **streaming v3**。這條路徑的目的，是避免模型先承載整個 4–5K opaque payload再逐段轉送；每次只取得一個 chunk file，立即交給 Python驗證，PASS才進下一塊。

Canonical v3 transport：

```text
GitHub Connect fetch same exact commit runtime/casting/capsule-v3/MANIFEST.json
→ verify schema_version = 3
→ verify authority = derived-transport-cache-only
→ verify transport_contract = streaming-model-mediated-opaque-handoff-v3
→ verify source_path = runtime/casting/core.py
→ verify payload_encoding = base64+zlib
→ verify chunk_count / encoded_size / decoded_size admission bounds
→ initialize empty verified-payload accumulator in Python
→ for manifest chunk index 0..N-1:
     GitHub Connect fetch ONLY that exact chunk path from the same exact commit
     verify connector-returned Git blob SHA == manifest git_blob_sha1 before payload handoff
     source blob mismatch ? FAIL CLOSED as CHUNK_SOURCE_IDENTITY_MISMATCH; do not pass payload to Python
     derive verified_payload:
       fetched content endswith one LF ? exclude exactly that one terminal LF : keep content unchanged
       reject broad trim / any other normalization
     pass that exact verified_payload into Python
     verify encoded_length + encoded_sha256 on verified_payload
     mismatch with source blob identity PASS
              ? classify MODEL_MEDIATED_HANDOFF_INTEGRITY_FAILURE;
                fresh-read ONLY that same chunk path from same exact commit, up to chunk_retry_limit
              : retain that exact verified_payload in Python accumulator and continue
→ after every index PASS, concatenate ONLY retained verified_payloads in ascending index
→ NEVER re-read or reuse raw fetched file text for final reassembly
→ verify concatenated encoded length == manifest encoded_size
→ base64 decode + zlib decompress
→ verify decoded_size + decoded_sha256
→ only then write fixed-cache core.py + capsule_verification.json
→ import verified core.py
→ core.runtime_invariants() == manifest runtime_invariants
→ execute canonical core.execute_stochastic()
```

v3 rules：

- **one fetch = one chunk**；不得先把全部 chunk payload載入 model-visible context再轉送；只有當前 chunk 的實際 Python tool response 證明 encoded length/SHA-256 PASS 且 exact payload 已留存 accumulator，才可 fetch 下一塊。Git blob metadata PASS 不能取代此 response；缺 response 停在當前 handoff，不得宣稱 9/9 materialization PASS；
- manifest只帶 chunk path／length／SHA，不內嵌 opaque payload；
- manifest 每個 chunk 另外帶 `git_blob_sha1` 與 `raw_file_size`；其中 Git blob SHA-1 是 **Git object identity**，不是 security digest。GitHub Connect 若回傳 blob SHA，必須在 payload handoff 前與 manifest exact match；current surface若同時可靠暴露 raw byte size，也應比對 `raw_file_size`；
- source Git blob identity PASS、但 Python 端 `encoded_length`／`encoded_sha256` FAIL → 這是 `MODEL_MEDIATED_HANDOFF_INTEGRITY_FAILURE`，不得回報 canonical Repo artifact corruption；
- connector-returned Git blob identity 本身不符同 exact commit manifest → `CHUNK_SOURCE_IDENTITY_MISMATCH`，在 payload handoff 前 FAIL CLOSED；這才是 source-object identity evidence，不得與 model-mediated copy failure 混為一談；
- chunk file是 text transport envelope；如果 fetched content最後有 LF，只排除**最多一個 terminal LF**。不得使用 `strip()`／`rstrip()` 或其他會移除更多字元的 normalization；
- `encoded_length`／`encoded_sha256` 驗的是 extracted `verified_payload`，不是 raw file text；
- PASS後必須保留**同一份已驗證 verified_payload**；Python accumulator與 final concat都只能使用這份 representation；
- 禁止 per-chunk驗 normalized copy，final reassembly卻改用 raw fetched file text；這種 representation switch 必須視為 transport implementation failure，不得誤報 canonical artifact corruption；
- retry只重抓失敗的 single chunk file，不重抓 manifest以外的其他已 PASS payload；
- retry仍固定同一 resolved exact commit；不得換 ref、用 memory、舊聊天或另一 commit補資料；
- 每次 failed-chunk retry 都重新驗 connector-returned `git_blob_sha1`；若 source identity持續 PASS但 model-mediated payload在 `chunk_retry_limit` 後仍 mismatch，標記 `MATERIALIZATION HANDOFF CAPABILITY GAP (MODEL_MEDIATED_HANDOFF_INTEGRITY_FAILURE)` 並 FAIL CLOSED；
- v3 payload retry exhausted **不會**自行把 v3重新分類成 unavailable/blocked，也不會因此觸發 v2；v2 compatibility fallback仍只在 v3 connector capability unavailable/blocked時使用；
- manifest file set與 chunk paths由 generator deterministic產生；不得手工新增／省略 chunk；
- v3 final decoded bytes與 v2 capsule都必須 exact round-trip回同一 canonical `core.py`；
- v3 unavailable／connector無法逐檔取得時，才可進下一節 v2 compatibility fallback；**v3單一 chunk首次 mismatch不是整體 runtime unavailable。**

這次 transport只改 acquisition方式，不改 RNG、Tarot deck、Meihua A/B、Liuyao coin semantics、schema、timestamp或正式 execution entrypoint。

### C. Free ChatGPT verified bounded capsule transport v2｜compatibility fallback



若 GitHub acquisition PASS、Python PASS，但產品沒有完整 connector→Python automatic payload bridge，**不得立刻停止**。先嘗試本 Repo 專為 Free ChatGPT cold start 提供的 chunked bounded capsule。Canonical transport contract 是 `chunked-model-mediated-opaque-handoff-v2`：

```text
GitHub Connect fetch same exact commit runtime/casting/CHATGPT_RUNTIME_CAPSULE.json
→ verify schema_version = 2
→ verify authority = derived-transport-cache-only
→ verify transport_contract = chunked-model-mediated-opaque-handoff-v2
→ verify source_path = runtime/casting/core.py
→ verify payload_encoding = base64+zlib and chunk_encoding = ascii
→ verify chunk_count matches chunks[] and admission bounds
→ for each chunk in index order:
     copy only that opaque chunk payload + encoded_length + encoded_sha256 into Python data
     verify ASCII encoded length
     verify SHA-256 of the chunk text bytes
     mismatch ? fresh same-commit capsule read and retry only that failed chunk, up to chunk_retry_limit : accept chunk
→ after every chunk PASS, concatenate accepted chunks by ascending index
→ verify concatenated encoded length == manifest encoded_size
→ Python base64.b64decode(..., validate=True)
→ Python zlib.decompress(...)
→ verify exact decoded byte count == decoded_size
→ verify SHA-256 == manifest decoded_sha256
→ only then write bytes as fixed-cache core.py
→ write capsule_verification.json (locator v4)
→ import that verified core.py
→ `core.runtime_invariants()` == manifest `runtime_invariants`
→ execute canonical `core.execute_stochastic()`; bare raw helpers are not valid reading execution
```

Admission / retry contract：

- `chunk_size <= 512` chars、`chunk_count <= 16`、`encoded_size <= 5000` chars、`decoded_size <= 8192` bytes；任一超界 → FAIL CLOSED；
- `chunk_reassembly` 必須是 `index-ascending-concat`；index 必須唯一且完整覆蓋 `0..chunk_count-1`；
- 每個 chunk 都必須在 Python 端以 `encoded_length` + `encoded_sha256` **個別驗證**，不能只在最後驗整包；
- chunk mismatch 時，若 manifest `chunk_retry_required_on_mismatch = true`，**不得立即整次 fail closed**；必須從同一 resolved exact commit fresh-read capsule，僅重取失敗 chunk，再驗證；
- retry 上限使用 manifest `chunk_retry_limit`，目前 canonical v2 為 `2`；超過上限仍 mismatch 才視為 handoff failure；
- fresh retry 不得改 commit/ref、不得用 memory／舊聊天 payload，也不得重送已 PASS chunks 來覆蓋已驗證資料；
- 全部 chunks PASS 後仍須做 concatenated `encoded_size`、base64/zlib、`decoded_size` 與 final `decoded_sha256`；per-chunk PASS **不取代** final canonical-byte identity verification；
- 若所有 chunk hashes PASS、但 final decoded size/hash FAIL，視為 manifest/reassembly/integrity failure，直接 FAIL CLOSED；不得用模型猜哪裡錯、不得改寫 source。

這裡的 model-mediated step 是**明確 admission 的 bounded opaque transport**，不是 source transcription：

- 模型只搬運 capsule manifest 中的 opaque chunk payload／length／hash 與 final size／hash metadata，不翻譯、不改寫、不補字元；
- Python 必須在寫入／import 前完成 per-chunk exact verification、deterministic reassembly、decode + decompress + final size + SHA-256 exact verification；
- 任一字元在搬運中遺失／改變 → 該 chunk length/hash 不一致；依上述 bounded retry contract 最小重取，而不是默默接受；
- 不得從 chunk／decoded payload 内容「理解後重寫」另一支 Python；
- manifest 與 retry 都必須由同一 resolved exact commit 的 GitHub Connect retrieval 取得；memory／舊聊天中的 payload 不可代替 current acquisition；
- `CHATGPT_RUNTIME_CAPSULE.json` 是 derived transport cache，canonical stochastic authority 仍是 `core.py`；CI 必須驗證 chunks deterministic reassembly 後可 exact round-trip 回該 core bytes。

v2保留為 compatibility fallback；current Free ChatGPT cold-start優先使用前節 streaming v3。只要任一 admitted transport完成 per-chunk與 final canonical bytes exact verification，這不再是 `MATERIALIZATION HANDOFF CAPABILITY GAP`。

只有以下情況才標記 `MATERIALIZATION HANDOFF CAPABILITY GAP`：

- direct full-runtime bridge不可用，且同 commit v3 manifest/chunks與v2 capsule都無法取得／使用；
- v3或v2 manifest／chunk metadata不符或超過 admission bounds；
- chunk payload 在 required fresh same-commit retries 後仍無法通過 encoded length/SHA-256；
- chunks 無法完整、唯一、依 index 重組，或 concatenated encoded_size 不符；
- base64／zlib decode、decoded size 或 final SHA-256 驗證失敗；
- Python execution capability 本身不可用。

任何「payload 已交給 Python」claim 都必須有本 session 可觀察的 **per-chunk verification + final decode/hash** evidence；只有看到 final size/hash PASS 才能宣稱 canonical `core.py` 已 materialize。

**不得只因 connector 與 Python 是不同 capability，就直接推論 canonical source 無法 materialize；也不得只因兩端都存在，就反向推論 handoff 一定可用。** Retrieval、handoff、execution 仍是獨立 capability；chunked capsule v2 是一條被逐段與最終驗證後才成立的 handoff implementation。

### Canonical Execution Identity｜取得哪份 source，就執行哪份 implementation

完整 Runtime 路徑真正被 import／CLI 執行的 stochastic implementation 必須是 canonical `randomizer.py`（及其 import 的 canonical core）或 byte-for-byte verified copy。

Capsule 路徑真正被執行的 stochastic implementation必須是 capsule exact 解碼、size/hash 驗證後得到的 canonical `core.py` bytes。`randomizer.py` production adapter 也直接 import 同一份 `core.py`，因此**不存在第二套 stochastic implementation**。

允許：

- 將 connector 取得的完整 Runtime canonical source 原樣 materialize 到 fixed cache，驗證後執行；
- 將 admitted capsule 的 opaque payload exact 解碼回 canonical `core.py`，驗證後執行；
- 寫最薄 caller／wrapper 去 import verified canonical module、呼叫 **唯一正式 stochastic entrypoint `core.execute_stochastic()`**；wrapper 不得直接把 `_draw_tarot_raw()`／`_cast_plum_raw()`／`_cast_liuyao_raw()` 的 bare output 當 Raw Draw / Cast Fact，也不得重寫 RNG、牌組、A/B、coin、mapping 或 method core。

禁止：

- 讀完 canonical source 後另寫 `/tmp/cast.py`、inline Python、shell heredoc 或其他 transcription／reimplementation，自己重做 stochastic core再拿結果當 Runtime Draw / Cast；
- 因「邏輯看起來等價」就以 `secrets`／`random`／手寫 modulo／手寫洗牌／手寫 three-coin 取代 canonical implementation；
- 未通過 capsule exact size/hash verification 就 import／execute；
- 自製程式輸出卻標示 canonical `source`、algorithm/schema version、runtime source commit 等 provenance，讓它看起來像 canonical execution。

若所有 admitted canonical materialization／capsule 路徑都無法可信執行，本次 runtime 必須 fail closed 或走本章明確允許的 runtime fallback；**不得用模型重寫 implementation 來補洞。**

完整 Runtime marker 最低（既有 locator v3）：

```json
{"verified":true,"cache_locator_version":3,"runtime_source_repository":"masini1491/ai-divination-playbook","runtime_source_path":"runtime/casting/randomizer.py","runtime_source_ref":"main","runtime_source_commit":"<SHA or unknown>","runtime_copy_sha256":"<sha256>","algorithm_version":"<version>","schema_version":"<version>","supported_methods":["tarot","plum","liuyao"],"tarot_deck_size":78}
```

Capsule core marker 最低（locator v4）：

```json
{"verified":true,"cache_locator_version":4,"runtime_source_repository":"masini1491/ai-divination-playbook","runtime_source_path":"runtime/casting/core.py","capsule_path":"runtime/casting/CHATGPT_RUNTIME_CAPSULE.json","runtime_source_ref":"main","runtime_source_commit":"<SHA>","runtime_copy_sha256":"<decoded_sha256>","core_version":"2","algorithm_version":"2","supported_methods":["tarot","plum","liuyao"],"tarot_deck_size":78}
```

`cache_locator_version = 3` 是 full-runtime repository/path authority locator；`cache_locator_version = 4` 是 verified capsule-core locator。兩者都不是 Randomizer algorithm/schema revision。

GitHub repository acquisition **只走 GitHub Connect**。connector unavailable／blocked 且無 verified cache → `ACCESS BLOCKED`。禁止 public HTML、raw URL、generic Web、Python HTTP、curl/wget/git clone。

GitHub retrieval capability ≠ connector→Python byte-preserving handoff capability ≠ Python execution ≠ repository write authority。

## Method Contracts

### Tarot

- 78 張；單題 1～24；同題不重複；
- 每個 question identity fresh full-deck shuffle；
- 每張 orientation 獨立；
- 多人物／多題各自獨立 draw identity。

### Meihua

- A/B 各 `000～999`；
- `A % 8` 上卦、`B % 8` 下卦、`(A+B) % 6` 動爻；餘 0 → 坤／第 6 爻；
- A/B 與 canonical derived 本卦／上下卦／動爻共同形成 Cast Fact。

### Liuyao Raw Cast

```text
3 fair binary coins per line
陰=2, 陽=3
6=老陰動, 7=少陽靜, 8=少陰靜, 9=老陽動
初爻 → 上爻 (bottom-to-top)
```

Raw Cast Fact 至少保留 six values；需要 audit／engine 時保留 coin values。Raw Cast ≠ 完整納甲盤；本卦／之卦／納甲／六親／世應／六神／伏神等依 `LIUYAO.md` 由 deterministic engine 建立。engine failure 不重起。

## Execution｜優先順序

### A. In-memory Python call｜最快

同一 persistent Python interpreter 且 verified full Runtime module 已 import：

```python
payload = randomizer.generate_payload("tarot", count=5, repeat=4, source_commit=SHA)
result = randomizer.compact_ai_payload(payload)
```

Meihua／Liuyao：

```python
randomizer.generate_payload("plum", repeat=4, source_commit=SHA)
randomizer.generate_payload("liuyao", repeat=4, source_commit=SHA)
```

這是 performance optimization，不是 correctness requirement。若 interpreter 不持久，直接從 verified cache import 後呼叫即可。

### B. CLI AI transport｜預設 subprocess fallback

```text
python /mnt/data/divination-casting-runtime/randomizer.py tarot --count 5 --repeat 4 --format ai-json --source-commit <SHA>
python /mnt/data/divination-casting-runtime/randomizer.py plum --repeat 4 --format ai-json --source-commit <SHA>
python /mnt/data/divination-casting-runtime/randomizer.py liuyao --method coins --repeat 4 --format ai-json --source-commit <SHA>
python /mnt/data/divination-casting-runtime/randomizer.py batch --counts 5,3,6,5 --method tarot --format ai-json --source-commit <SHA>
```

### C. Full JSON｜只在需要時

`--format json` 保留完整 canonical output，適用 audit、debug、完整 provenance、compatibility。普通 ChatGPT interpretation 不應為形式支付 full JSON token cost。

`ai-json` 是**transport projection**，不是新 RNG algorithm：

- algorithm version 不因此改變；
- full canonical schema 仍存在；
- `ai_schema_version` 獨立標示 compact projection；
- Tarot 保留 full card name + orientation；
- Meihua 保留 A/B、上下卦、本卦、動爻；
- Liuyao 保留 line values + coin values + line order；
- 保留 source、algorithm/schema、source commit、Taipei timestamp/timezone；
- 省略可由 canonical contract 推回或普通 interpretation 不需要的重複 descriptive fields。

### D. Verified capsule core｜Free ChatGPT cold-start path

當 capsule-core marker v4 PASS，或本次 acquisition 剛完成 exact capsule verification，可直接 import verified `core.py`：

```python
# Tarot
result = core.execute_stochastic("tarot", count=5, repeat=1, source_commit=SHA)

# Meihua
result = core.execute_stochastic("plum", repeat=1, source_commit=SHA)

# Liuyao
result = core.execute_stochastic("liuyao", repeat=1, source_commit=SHA)
```

`core.execute_stochastic()` 回傳同一 canonical execution envelope中的 stochastic result、runtime source identity與 UTC／Taipei timestamp；這個 envelope才可成立為新的 Raw Draw / Cast Fact。Capsule/core SHA等 materialization provenance可由 caller依實際 tool evidence另存，但不得事後補造 execution timestamp。多個已合法固定的 independent readings優先直接用 `repeat`／`batch` 參數交給同一 canonical entrypoint；不得在 caller重寫 stochastic core。

## Automatic Batching｜一次執行，多個獨立 Fact

同一 request 有多個**已合法成立且 contract 已固定**的 independent question identities 時，優先最少 execution calls。

- full Runtime：同方法同 contract → `--repeat N`／direct API `repeat=N`；Tarot 張數不同 → `batch --counts ...`／direct API batch；
- verified capsule core：直接使用 `core.execute_stochastic(..., repeat=N)`；Tarot 張數不同時使用 `core.execute_stochastic("batch", counts=[...], method="tarot")`；每個 child仍 fresh RNG；
- mixed methods → 依 method 分組，各自最少 calls；不要濫用 legacy `both`。

Batching Contract：

1. 先固定 child order／contracts，才 execution。
2. `results[0..N-1]` 依 pre-fixed order mapping；抽後不得重排。
3. 每個 child fresh RNG；batch 不使用上一題剩餘牌組。
4. `repeat=N` 或 bounded core loop 代表 N 個合法獨立 readings；不得拿同題 N 抽投票／挑最好。
5. execution envelope 可共享 timestamp，但 question／Draw-Cast Fact／Reading Record／Reality Update identities 分離。
6. compatible batch 可用時，無理由逐題啟動 Python 屬不必要 overhead。
7. output count/order/mapping 無法可信確認 → fail closed；不盲目重跑整批。

> **Batch execution ≠ merged reading。**

## Fact / Fail-Closed

每個 child 都遵守：

```text
Contract fixed
→ Runtime execution
→ Raw result captured
→ Draw / Cast Fact fixed
→ Structured Method Fact if required
→ Interpretation
```

不得邊解讀邊重抽。Runtime／source／parse failure 不得由模型生成替代結果或偷換 RNG。

若 batch 部分 child 已可信固定、其他 child failure，不得重跑整批覆蓋已固定 facts；保留可信 child，對 unresolved child 最小修復或 fail closed。

若 direct connector→Python full-runtime handoff unavailable，**先嘗試本章 admitted verified capsule path**。ordinary ChatGPT 不得改試、等待或導向任何 project-owned Vercel／HTTP／Web UI surface。若 admitted capsule/materialization routes 已真正 exhaust，或 Python execution capability確實不可用，應在精確 execution boundary fail closed；只有既有 method contract允許時，才可接受使用者自行提供的合法 Raw Draw / Cast Fact，或請使用者獨立完成原始抽牌／起卦。**不得把使用者導向本專案 Vercel deployment 當成 runtime fallback。** 若 GitHub source acquisition 本身被阻擋，仍遵守 `ACCESS BLOCKED`。

Runtime 快、batch 方便都不創造補占 authority；同題／新題／補占仍由 `READING_LIFECYCLE.md` 決定。

## Provenance｜需要 audit／保存才讀

Canonical Randomizer version semantics：

```text
source: divination-casting-randomizer-python
algorithm_version: 2
schema_version: 4
ai_schema_version: 1  # compact transport only
core_version: 2      # stochastic core transport identity, not algorithm version
```

`source` 是 logical runtime identity；repository consolidation 或 wrapper/core split 不改 logical identity 或 algorithm/schema versions。

Runtime timestamp：**timestamp capture 是 canonical stochastic runtime responsibility，不是 caller responsibility。** Full Runtime 與 capsule core 都必須透過 `core.execute_stochastic()` 原子產生 stochastic result + `generated_at_utc` + `generated_at_taipei` + `Asia/Taipei`；GitHub commit time 不是 draw time。任何只有牌面／A-B／6-7-8-9、卻缺 execution timestamp 的新 stochastic output，都是 `STOCHASTIC EXECUTION FACT INVALID`，不得進 interpretation、deterministic downstream、Reading Record 或 Vault，也不得事後補時間冒充同一次 execution。

共同 provenance：source/tool、algorithm、source repository/path/ref/commit（能取得時）、actual draw/cast timestamp/timezone。full Runtime execution 的 source path 是 `runtime/casting/randomizer.py`；capsule core execution 的 canonical source path 是 `runtime/casting/core.py`，並可另記 capsule path／decoded SHA。歷史 legacy-repo commit provenance 保持有效，不重寫。Meihua 另存 A/B；Liuyao 另存 raw six lines + bottom-to-top；deterministic engine provenance 分開保存。

使用者可見預設只顯示必要結果、實際時間與 `Canonical Randomizer v2`，不要 dump audit metadata。

## Validation｜Randomizer 更新後

Common：

- `randomizer.py` stochastic functions 必須直接重用 `core.py`，不可保留第二套 RNG／牌組／A/B／coin implementation；
- full JSON 與 `ai-json` 都可解析；
- compact projection 與同一次 full payload 的 stochastic facts exact parity；
- `ai-json` 不改 RNG／algorithm version，`ai_schema_version` 獨立；
- direct `generate_payload()` 與 CLI contracts parity；
- UTC/Taipei 同一瞬間、Taipei `+08:00`；
- full-runtime cache marker/hash/version/invariant reuse；PASS 不重抓 source；
- capsule artifact 必須以 chunked v2 deterministic index-order reassembly 後 `base64+zlib` exact round-trip 回 current `core.py` bytes；每個 chunk encoded length/SHA-256、concatenated encoded_size、decoded size + final SHA-256 全部 exact match；
- capsule `chunk_size <= 512`、`chunk_count <= 16`、`encoded_size <= 5000` chars、decoded core ≤ 8192 bytes；超過即需重新檢討 transport admission；
- chunk mismatch 必須只 fresh-read 同 commit 的失敗 chunk 並依 manifest retry limit bounded retry；不得立即整次 fail closed，也不得覆蓋已 PASS chunks；
- capsule core marker v4 PASS 後可直接 reuse core，不重新抓 GitHub；new question 仍 fresh RNG；
- in-memory reuse 不重用結果；new question fresh RNG；
- `--repeat`／batch／bounded core loop result count/order/independent identity 正確；
- GitHub acquisition only through GitHub Connect；
- direct connector→Python handoff capability gate 能區分 PASS 與 gap；direct bridge unavailable 時 verified chunked capsule transport 可建立 bounded byte-preserving handoff，且不讓 Python 自己 retrieval GitHub；
- capsule per-chunk retry exhausted、reassembly、decode/final hash failure 必須 fail closed，不得 fallback 到模型重寫 stochastic core；
- `PLAYBOOK_INDEX.json` 與 method owners 的 full Runtime pointer 仍指向 `runtime/casting/randomizer.py`；
- `runtime/casting/MIGRATION_SOURCE.json` 永久保存 pinned legacy import provenance；current production files 可在 canonical repo 依正式 contract/version governance 演進，不再要求 byte-for-byte 等於 legacy snapshot。