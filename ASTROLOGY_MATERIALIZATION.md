# Astrology Deterministic Core Materialization｜占星 deterministic runtime 按需載入契約

Status: **TASK-SPECIFIC CANONICAL CONTRACT**

本檔 §1–8 只在 explicit Astrology production 已命中 `ASTROLOGY.md`，且 local runtime 缺少所選路徑需要的 verified Astrology core tools、provider routing 依賴或 portable `astronomy` 時載入。本檔擁有 deterministic core 的 materialization 與 §9 本命出圖交付，不取得 provider-preference、method routing、interpretation、claim admission、place-resolution 或 research authority。

## 1. Canonical authority

Portable fallback calculation authority仍是：

```text
tools/astrology_runtime.py
tools/civil_time_normalizer.py
tools/astrology_provider.py
tools/astrology_transit_provider.py
tools/astrology_orchestrator.py
admissions/shared/CIVIL_TIME_NORMALIZER_ADMISSION_V1.json
admissions/astrology/ASTROLOGY_PROVIDER_ADMISSION_V1.json
admissions/astrology/ASTROLOGY_TRANSIT_PROVIDER_ADMISSION_V1.json
```

Provider preference／fallback policy 另由 `ASTROLOGY_PROVIDER_ROUTING_V1.json` 擁有。Core bundle 同版攜帶 provider selector、已准入的 Swiss natal／transit Python wrappers、routing manifest 與兩份 Swiss admission manifests，讓 `host_family=chatgpt` 可執行原有 probe 與 fallback。這些是 Repo 原始碼與治理檔，不是 Swiss binary 或星曆資料；仍不得安裝、下載或 vendor Swiss／PySwissEph。

Core astronomical dependency固定為：

```text
astronomy-engine==2.1.19
cosinekitty/astronomy@865d3da7d8112bbc7911238052c6af4aaf877181
MIT
```

`runtime/astrology/CHATGPT_DETERMINISTIC_CORE_BUNDLE.json` 是 CI-generated **derived transport cache only**；不得成為第二套 astronomical calculation、interpretation或admission authority。

## 2. Core / resolver split

A-MAT-1提供 **core deterministic calculation** 與未知出生時刻本命的精簡國別時區解析：

```text
explicit coordinates
+ explicit IANA timezone
→ shared civil-time normalizer
→ natal / transit provider
→ Astrology runtime Fact Gate
```

下列不在 core bundle：

```text
tools/astrology_place_resolver.py
geonamescache==3.0.2
full GeoNames city/country datasets
```

具名 locality（`place`）仍與 core bundle 分層：installed admitted resolver 可直接使用；resolver runtime/cache 缺失時，依 `ASTROLOGY_PLACE_RESOLVER_MATERIALIZATION.md` 的 profile-500 query-bounded locality transport。未知出生時刻本命的 `country` 則由 core bundle 內的同版、可驗證國別時區索引處理，不裝套件、不讀 locality shards。兩條路徑均在 provider selection 之前完成；不能用 core bundle 或 Swiss probe PASS 代替解析證據，也不得用 generic web geocoding 或模型猜測補洞。

## 3. Local miss is not source unavailability

聊天室沒有 repo checkout、沒有 `astronomy` package、或 `/mnt/data/divination-astrology-runtime` 不存在，本身都不等於 Astrology deterministic runtime unavailable。

在把 local checkout／package／verified cache MISS 分類為 provider、handoff 或 runtime unavailable 前，先套用 root `CHAT_INIT.md` → `GitHub Connect Minimum Capability Probe｜不得未試即判 unavailable`；ordinary Astrology production 不因這個 probe 本身啟動 shared development baseline。

Astrology production materialization在本 Repo內必須自足閉合；ordinary user execution不需要讀取其他 repository 才能判斷下一步。

本地最低 execution contract：

```text
verified local Astrology runtime/cache exists
→ cheap identity / integrity / executability probe
→ sufficient ? REUSE : continue
→ resolve ai-divination-playbook current ref to one exact commit
→ direct byte/file-aware connector→filesystem handoff available
   → materialize required same-commit core assets and verify identity
   → unavailable: use this owner’s admitted exact-commit handoff artifact or deterministic core bundle fallback
→ verify chunk/archive/per-file identity and pinned Astronomy Engine dependency identity as required below
→ deterministic materialization
→ final canonical identity + executability established
   → execute project-owned Astrology runtime/provider
   → otherwise fail closed at the observed handoff/materialization/integrity boundary
```

Local checkout/package/cache MISS alone is not unavailable; model-visible source alone is not verified materialization; and model reconstruction must never impersonate canonical source bytes. External engineering references may still be consulted during maintenance/design review, but they are maintenance-only references, not production runtime dependencies.

## 4. Runtime Reuse / Host Integration Fast Path

```text
explicit Astrology natal/transit request
→ resolve ai-divination-playbook current ref to exact commit
→ probe /mnt/data/divination-astrology-runtime/core_bundle_verification.json
→ cheap identity / integrity / executability verification
   → compatible verified cache
      → REUSE materialized Astrology runtime
   → cache MISS / invalid / materially changed / identity insufficient
      → Host Capability Gate
         → direct byte/file-aware connector→filesystem handoff available
            → direct verified materialization of required same-commit core assets
         → direct handoff unavailable
            → exact resolved commit has a successful main-push Astrology core handoff artifact?
               → yes: download exact-commit artifact through GitHub connector
               → materialize connector-backed file payload
               → verify artifact digest when exposed by GitHub
               → verify PLAYBOOK_COMMIT + HANDOFF_MANIFEST.json exact commit/file identities
               → load bundled canonical verifier + core bundle
               → materialize with the same chunk/archive/per-file integrity gates
               → no / expired / unavailable: fetch same-commit runtime/astrology/CHATGPT_DETERMINISTIC_CORE_BUNDLE.json
            → bounded verified opaque transport fallback
            → verify every chunk length + SHA-256
            → index-order concat
            → base64 decode + zlib decompress
            → verify archive size + SHA-256
            → slice every source_file by offset / byte_size
            → verify per-file SHA-256 + Git blob identity
            → astronomy dependency files must match pinned `astronomy-engine==2.1.19` PyPI distribution SHA-256 allowlist
            → write exact paths under /mnt/data/divination-astrology-runtime/
            → write + fresh-read core_bundle_verification.json
→ prepend verified cache root to Python sys.path
→ execute tools/astrology_orchestrator.py or admitted provider directly
→ Astrology runtime Fact Gate
→ ASTROLOGY.md + selected mode owner bounded synthesis
```

### Cache Identity Probe

Cache directory存在只代表 reuse candidate，不是 verified cache。Reuse前只驗證本次 execution correctness 真正需要的最低充分 identity：repository、materialized source revision、bundle/archive identity、所有 required source-file identities、pinned dependency identity，以及目前 executability。

只在本次符合 [本命預設出圖](#9-natal-chart-delivery) 時，把 `tools/astrology_natal_chart.py` 納入 required source-file identities。Renderer 與現有 Fact Gate 同版攜於 core bundle；舊 cache 只有 renderer 不足時，不影響已驗證的純排盤能力，按本節既有 direct／artifact／bundle 路徑補足出圖所需 bytes。找不到已驗證 renderer 時保留文字結果。

Current `main` 前進本身 **不等於 cache automatically invalid**。有 freshness trigger 時，先比較 materially relevant owned source identities；若 bounded evidence 證明 materialized bytes / dependency identity仍一致，直接 reuse，並把新的 HEAD只記成 currentness / last-checked evidence。不得把較新的 repository HEAD 回填成既有 local bytes 的 `materialized_source_commit` 或其他 historical provenance。

Identity不足、material source changed、dependency impact unresolved、compare coverage不足或 executability probe失敗時，才把 cache視為 MISS / invalid並進入 Host Capability Gate。

### Host Capability Gate / No Full-Bundle-First Rule

只有 real cache miss / invalid identity 才判斷 connector→execution handoff。Host提供 direct byte/file-aware handoff時優先使用。Direct bridge unavailable時，若 resolved exact commit存在成功的 `main` push validation handoff artifact，優先使用該 connector-backed file payload；只有 artifact不存在、已過期、下載/identity驗證失敗或 resolved commit沒有對應 main-push artifact時，才進既有 bounded verified opaque bundle fallback。

Main-push handoff artifact只是 **temporary transport convenience**，不是 source authority、不是 production admission、也不取代 Git-tracked core bundle。Artifact名稱必須包含 exact playbook commit；payload至少包含同 commit的 `CHATGPT_DETERMINISTIC_CORE_BUNDLE.json`、canonical bundle verifier、`PLAYBOOK_COMMIT` 與 machine-readable handoff manifest。下載後若 GitHub connector提供 artifact digest，先驗 downloaded artifact bytes與該 digest；再驗 `PLAYBOOK_COMMIT`、manifest repository/commit與各 payload file SHA-256。任一 mismatch直接停止 artifact route，不把錯誤 bytes餵給 verifier。Actions artifact可能依 retention policy過期；availability miss只代表此 fast path不可用，不得升格成 Astrology runtime unavailable。

**不得在 cache reuse probe完成前，或 host handoff necessity尚未成立前，就把 full bundle / chunks 搬進 model-visible context。** Model-visible chunk/base64只證明 acquisition visibility；不等於 filesystem materialization。

Successful core materialization does **not require pip/network installation afterward**。

Chunk mismatch只 retry同一 exact commit bundle的失敗 chunk；archive/per-file identity PASS前不得import／execute。不得讀完 upstream source後由模型重寫一份「等價」Astronomy Engine。

### Explicit PR Acceptance Only

僅在使用者明確要求驗收同 Repo、目標為 `main` 的 PR，且指定完整 **PR head SHA** 時適用。真實 cache miss／invalid 且原生整檔直傳未成立後，可先使用同版成功 Validate Playbook `pull_request` run 的 `astrology-core-pr-handoff-<PR-head-SHA>`。這是短期測試包（7 天），不等於 production，普通排盤或只有 PR URL 不啟動；原本的 main-push 路徑不變。

使用 GitHub Connect 核對 PR number、同 Repo base/head、指定 head、成功 workflow run 的 `event=pull_request` 與 head SHA。用 `download_workflow_artifact` 取得該 run 的原生 ZIP，核對 GitHub 提供的 digest（若有）；核對安全路徑、`PLAYBOOK_COMMIT`、`HANDOFF_MANIFEST.json` 的 authority `workflow-pr-test-handoff-metadata-only`、repo／PR／head／merge 事件綁定、各 payload 長度及 SHA-256，然後才按本節既有 archive／逐檔驗證與隔離執行。包內 `playbook_commit` 是 head，不是 CI 測試的 merge SHA。兩者須對應該次 CI，不可交替引用。不得把測試包當主線 runtime 或在正式快取寫入測試版 marker。

沒有合格 ZIP／拿不到 Python 可讀的檔案／任一身分不符時停止該 ZIP 路徑，依 §4 原有的同版回退判斷，不以舊版、assistant 文字摘要或不相符的 GitHub 檔案代替。CI 成功或 ZIP 已產製並不表示一般 ChatGPT 已完成排盤或附檔。

### Layered Host Status

需要回報 host/materialization evidence時沿用 shared vocabulary，不建立 Astrology-specific status taxonomy：

```text
Acquisition: PASS | NOT ESTABLISHED
Payload handoff: VERIFIED | UNAVAILABLE | NOT ESTABLISHED
Materialization: VERIFIED | NOT ESTABLISHED
Integrity: VERIFIED | NOT ESTABLISHED | FAIL
Execution: RUN | NOT RUN | FAILED
```

較前層 PASS 不得推導較後層 PASS；尤其 GitHub Connect acquisition PASS 不等於 filesystem materialization VERIFIED。

## 5. Verified cache

Default cache：

```text
/mnt/data/divination-astrology-runtime/
core_bundle_verification.json
```

marker至少綁定 repository、materialized source revision、bundle contract、archive SHA、dependency identity與所有 files。新 session不得只靠記憶假設 cache存在；但 marker中的 source revision不同於 current HEAD也不自動等於 MISS，必須依上方 Cache Identity Probe 判斷 materially relevant identities 是否仍相容。

## 6. Extended ephemeris query-bounded materialization

Chiron / Ceres / Pallas / Juno / Vesta 的 production calculation facts 使用獨立 generated-data lane；它不屬於 Astronomy Engine core bundle，也不要求 ordinary runtime 連線 Horizons。

Canonical admission：

```text
provider: astrology-extended-ephemeris-c1-v1
dataset: astrology-extended-ephemeris-c1-f32-v1
data ref: refs/heads/data/astrology-extended-ephemeris-v1
exact data commit: 0052ba1c0a3b65238b4f9ec3a94a1aff47e341ea
dataset SHA-256: 580bb2a8ef463dfc6527ea611f27daad3562cb1fa5698391b3e2baeba64987bf
representation: c1-cheb-d7-w60-f32-c0mod360-v1
```

只有 explicit known-time natal request 的 `extended_objects` selector 才啟動：

```text
exact admitted data commit
→ fetch MANIFEST.json + GENERATED_IDENTITY.json
→ verify dataset / representation / generator-source identities
→ derive one required shard from UTC instant
→ GitHub Connect fetch_file(encoding=base64) for that shard only
→ strip transport whitespace
→ base64 decode exact binary bytes
→ verify byte_size + SHA-256 + Git blob identity
→ materialize under /mnt/data/divination-astrology-runtime/extended_ephemeris/v1/
→ tools/astrology_extended_ephemeris.py
→ Astrology Fact Gate
```

Maximum admitted shard = 30,720 raw bytes / 40,960 compact base64 characters. Missing manifest/identity/shard, wrong digest/blob, unsupported object, out-of-coverage date or generator-source mismatch全部 fail closed。不得 fallback live Horizons、Swiss Ephemeris、模型手算或其他近似軌道。

Generated-data branch 的 `GENERATED_CANDIDATE_ONLY` 不是 production authority；production admission 只由 main 的 `admissions/astrology/ASTROLOGY_EXTENDED_EPHEMERIS_ADMISSION_V1.json` 授權並 pin exact data commit。

## 7. Fallback / fail closed

Core bundle無法取得或驗證時，可退回同 exact commit repo-source + pinned upstream Astronomy Engine exact-source materialization；仍須 byte-preserving、逐檔 identity verification。

只有 admitted core materialization路徑都無法成立，或 Python execution不可用／verified source import execution failure時，才分類：

```text
ASTROLOGY DETERMINISTIC CORE RUNTIME UNAVAILABLE
```

此時不得由模型手算 planet longitude、houses、angles、aspects或transit events冒充 verified facts，也不得偷偷改用 Tarot / Meihua / Liuyao冒充 Astrology。

## 8. Authority boundary

```text
GitHub Connect → current source acquisition authority
core bundle → derived transport cache only
main-push handoff artifact → temporary exact-commit connector-backed transport only
this contract → core handoff / verification / cache policy only
Astronomy Engine → pinned astronomical calculation dependency
Astrology providers/runtime → deterministic production facts + Fact Gate
place resolver → separate admitted input-resolution authority
ASTROLOGY.md → interpretation / output governance
```

核心原則：**local package miss ≠ Astrology unavailable；core calculation與place resolution分層，只materialize本題真正需要的 deterministic workload。**

## 9. Natal Chart Delivery

- 使用者要求「排本命盤」或「畫星盤」時，若本次為本命模式、出生時間為 exact／approximate，且核准 provider 的同次 run 已通過 Fact Gate、有十二宮宮頭與四軸，預設交付兩個可開啟／下載的 SVG 附件：**星盤總覽**（圓盤、上升／太陽／月亮）和 **詳細參數**（已准入的天體與四軸、十二宮宮頭及主要相位）。不需要使用者另外說「附圖」。保留原宮位制度；估計時刻必須標示，不把版型當成排盤精度保證。
- 只問個別項目／解讀，或指定不附圖、純文字時，不觸發。未知出生時間、不完整的盤或僅有 `user_asserted` 資料不得出完整盤；文字只列原本可用的事實。不為出圖重算已准入的資料，也不補造缺失事實。
- 使用同版驗證過的 `tools/astrology_natal_chart.py`（按 §4 驗證同版執行包或可重用 cache）。將本次 `tools/astrology_orchestrator.py` 的原始 JSON run 保存於本聊天室隔離暫存，不由模型重抄或拼接；以 `python -B tools/astrology_natal_chart.py <原始run.json> <新的輸出目錄> --intent chart` 產生兩檔（明確「畫星盤」可用 `--intent draw`）。畫圖只讀已准入事實，不引入新算法、解讀或外部排盤服務。
- 確認程式實際產生且可讀回兩檔，再附於本聊天室。程式回傳 `rendered` 只代表產檔，只有使用者實際收到可開啟的附件才算交付。不把 SVG 原碼、助理宣稱或手繪圖冒充成品。無法驗證渲染器、產檔或附檔時，照實指出第一個阻礙，保留已驗證文字結果，不把排盤事實降級成未執行。不得因此送出私人出生資料、寫入 Repo、Vault 或 Reading Record。

### 額外點位（明確指定才算）

已知或估計出生時間的本命請求，可在同次 request 明確指定 `natal_points: ["Vertex", "MeanBlackMoonLilith"]` 或只列其中一項。宿命點採出生地卯酉圈與黃道的西側交點；平均黑月莉莉絲採 IERS 2003 平均月球遠地點（TT 自 J2000 起 ±2 儒略世紀），不是 Swiss 同名值、真黑月或插值黑月。不得推定與其他排盤服務同算法。估計時間照常標示；未知時間、行運、超出適用範圍或幾何失效時不補造。

此選項重用已驗證核心執行包、同次本命的時間／座標、宮頭與宮制，本身不取延伸星曆、不連網。Fact Gate 通過後可把星座、度數與落宮列入圓盤和詳細參數；不增加相位與解讀。它不同於 `extended_objects`（凱龍星和四顆女神星），兩者可以同次明確指定。普通本命請求不自動開啟。

### 下降與天底的宮位欄

已驗證的 Placidus 盤將下降與天底分別標成「第 7 宮宮頭」與「第 4 宮宮頭」。Whole Sign 盤則按同次已驗證宮頭列出實際落宮，不把天底固定為第四宮。此欄只改呈現，不建立新角度、改寫 Fact Bundle 或擴充解讀。

## 10. 解讀層同版交接包

本次要求已准入的解讀，且 exact-reference／typed-selector 所需素材尚未驗證時，才讀本節。自然問法不必指定入口名稱：依 mode owner 選到解讀入口後，即適用本節。純排盤、行運計算或出圖不取解讀包。先依 §4 在新隔離目錄驗過同 commit 的 core；不寫長期固定快取。

**主線 v2 ZIP：先固定外部預期值，再原樣啟動。**

1. 整檔無法直傳時，透過 GitHub Connect 選同一 exact commit 的成功 **main push** Validate Playbook run 及其未過期的 `astrology-interpretation-handoff-<完整 SHA>`。保留原始 run ID、artifact ID 與 GitHub 回傳的 ZIP SHA-256；去掉 `sha256:` 前綴後，原值就是預期 digest。用 `download_workflow_artifact` 取得原生 ZIP。**不得把本機 ZIP 的實算值、包內宣告或舊紀錄代入預期值。**
2. 另以同一完整 commit 的 GitHub Connect 檔案讀取，取 `tools/build_astrology_interpretation_handoff.py` 第 1 行回傳的**整檔 Git blob SHA-1**。不得從 ZIP 或其 manifest 取代，不必傳送完整程式碼。獨立的 ZIP 預期 digest 或 verifier blob pin 缺失時，停止此 ZIP 路徑，不執行包內程式。
3. **原樣執行下方程式碼塊**，不可自行重寫啟動程序、略過預檢或直接呼叫 `stage`。將原生 ZIP 路徑、已驗 core 目錄、完整 commit、步驟 1 的預期 digest、步驟 2 的獨立 blob pin，依序傳給 `sys.argv[1:]`。任何預檢不符即在執行 verifier 前停止。留存兩個預期值的 Connector 回傳、原樣啟動的實際命令與輸出（含成功進入 `stage` 時的 `stage_argv`）、stderr 和退出碼；不能只用 `stage` 的收據證明預期值取自哪裡。

**可下載留證（僅限產品驗收，或使用者要求交付執行紀錄）。** 將下列同次證據一併交付為隔離證據檔或 ZIP；一般問答不因此新增證據包步驟。

- **預期值來源**：保留本次 GitHub Connect 的原始 artifact metadata 回傳與獨立 verifier blob 回傳，或可直接開啟這兩項原始工具紀錄的參照。最低需可核對 exact commit、run ID、artifact ID、GitHub 回傳的 ZIP SHA-256，以及 verifier 路徑與 Git blob SHA-1。實際傳入的兩個預期值須能追溯到這兩筆回傳，與本機實算的 digest 分開標記。
- **實際啟動**：執行前保留實際交給 Python 的 bootstrap 檔原始 bytes 及該檔實算 SHA-256。驗收時，比對同 commit 下方 Python 區塊（不含圍欄，UTF-8、LF、保留末尾 LF）；另保留實際啟動 argv、stdout（含進入 `stage` 時的 `stage_argv`）、stderr 與退出碼。
- **缺證據的界線**：只有數值相等、事後重查、模型轉錄或 `stage` 收據，不足以證明本次預期值的來源或 bootstrap 原樣執行。原始紀錄無法交付或核對時，將相應的程序查核標為 `UNKNOWN`，明列缺項；不得補造紀錄或將程序標成 PASS。這不改寫已取得的計算／解讀結果，也不放寬步驟 1–3 的執行前停止條件。證據不得帶入憑證、簽名下載 URL 或不必要的個資。

此 companion 的 schema v2 只運送 companion builder 白名單中的解讀工具、production manifest 准入的 claim registries 與隔離啟動用 verifier。Verifier 不屬於解讀 payload，不安裝到 core。它不含星曆、個資、地名套件、Vault 資料或未准入 registry，不改 core 包、PR 測試包、地名資料或任何語意准入。ZIP 只負責交接，不是規則或來源權威。

```python
# Main companion v2 bootstrap
from hashlib import sha1, sha256
from io import BytesIO
import json, re, stat, subprocess, sys, tempfile
from pathlib import Path
from zipfile import BadZipFile, ZipFile

def main():
    zp, root, commit, digest, blob = sys.argv[1:]
    name = "tools/build_astrology_interpretation_handoff.py"
    mf = "INTERPRETATION_HANDOFF_MANIFEST.json"
    limit = 1_048_576
    repo = "masini1491/ai-divination-playbook"

    def require(ok, reason):
        if not ok:
            raise ValueError(reason)

    require(all(re.fullmatch(r"[0-9a-f]+", pin) and len(pin) == n
                for pin, n in ((commit, 40), (digest, 64), (blob, 40))),
            "invalid commit, artifact digest or independent verifier pin")
    package, core = Path(zp).resolve(), Path(root).absolute()
    with package.open("rb") as f:
        data = f.read(limit + 1)
    require(len(data) <= limit and sha256(data).hexdigest() == digest, "artifact digest or size mismatch")
    with ZipFile(BytesIO(data)) as z:
        entries = z.infolist()
        names = {i.filename for i in entries}
        require(len(names) == len(entries) and {name, mf} <= names
                and sum(i.file_size for i in entries) <= limit
                and all(not i.is_dir() and stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG)
                        for i in entries), "missing, duplicate, oversized or non-regular ZIP member")
        m = json.loads(z.read(mf))
        require(m.get("schema_version") == 2
                and m.get("authority") == "workflow-interpretation-handoff-metadata-only"
                and m.get("source_repository") == repo and m.get("playbook_commit") == commit
                and m.get("verifier_path") == name, "companion schema, authority or commit mismatch")
        files = m.get("files")
        require(isinstance(files, dict) and files and not ({name, mf} & files.keys())
                and names == {name, mf} | files.keys(), "missing or unexpected declared payload member")
        verifier = z.read(name)
    marker_path = core / "core_bundle_verification.json"
    require(core.is_dir() and not core.is_symlink() and not marker_path.is_symlink(),
            "verified core directory required")
    cm = json.loads(marker_path.read_bytes())
    require(cm.get("verified") is True and cm.get("repository") == repo
            and cm.get("playbook_commit") == commit
            and re.fullmatch(r"[0-9a-f]{64}", cm.get("archive_sha256", ""))
            and cm["archive_sha256"] == m.get("core_archive_sha256"), "companion and verified core mismatch")
    actual_blob = sha1(f"blob {len(verifier)}\0".encode("ascii") + verifier).hexdigest()
    require(actual_blob == blob, "independent verifier Git blob mismatch")
    require(m.get("verifier") == {"byte_size": len(verifier), "sha256": sha256(verifier).hexdigest(),
                                  "git_blob_sha": actual_blob}, "verifier manifest identity mismatch")
    with tempfile.TemporaryDirectory(prefix="ast-interpretation-verifier-") as tmp:
        runner = Path(tmp) / Path(name).name
        runner.write_bytes(verifier)
        require(runner.read_bytes() == verifier, "verifier read-back mismatch")
        argv = [sys.executable, "-I", "-S", "-B", str(runner), "stage", str(package),
                str(core), "--commit", commit, "--sha256", digest]
        print("stage_argv=" + json.dumps(argv), flush=True)
        return subprocess.run(argv, cwd=tmp, check=False).returncode

try:
    sys.exit(main())
except (AttributeError, BadZipFile, KeyError, OSError, TypeError, ValueError) as err:
    sys.exit(f"STOP_BEFORE_VERIFIER_EXECUTION: {err}")
```

`stage` 再驗 ZIP digest、允許的路徑、exact commit、同版 core archive、已納入的 registry 與逐檔 SHA-256／Git blob，再寫入讀回及 `interpretation_handoff_verification.json`。若 digest、來源、必要檔案、registry 集合或讀回不符，停止這條路徑；不可執行只有部分檔案落地的解讀入口。Schema v2 不把缺少 verifier 的 ZIP 降級成舊格式。需要核對歷史 schema v1 時，只依該固定 commit 的文件和工具，不把舊包帶入目前路徑。Artifact 缺失或過期不代表整體不可用；可依既有獨立逐檔核對，否則如實回報未完成，不能把 core-only PASS 當成解讀可執行。

驗證／保存 `interpretation_handoff_verification.json` 只證明素材交接，解讀入口的正負控制、同次輸出及獨立的新聊天室驗收仍需實際執行。

### Explicit PR interpretation acceptance only

只有 §4 的同 Repo／base main／完整 PR head 專用驗收才可用此路徑。若既有 PR core 測試包已產生，同一成功 Validate Playbook pull_request run 可另提供 `astrology-interpretation-pr-handoff-<PR-head-SHA>`（保留 7 天）；不新增事件，普通請求不取用。PR 若改動 Core bundle、Core verifier、准入的解讀交接工具／registry 或 companion verifier，CI 可產出同次雙包；只有解讀變更時仍以同 PR head 的未變 Core bytes 綁定本次驗證。純文件或未准入 registry 變更不觸發打包。

經 GitHub Connect 核對兩包同屬該 run，下載後分別實算 GitHub SHA-256。先通過 §4 的原版 core verifier；解讀包須核對 test-only authority、repo、run ID、PR number、head/base/merge、同版 core archive 及 admission。包內的原版 verifier 須先以同 head 的 Connector 回傳 Git blob 身分校驗，使用 `stage-pr`、已驗 core 的原始 `HANDOFF_MANIFEST.json` 和實際取得的 PR/run 身分；缺檔或混版停止，不得替換成主線解讀包。

啟動 PR 驗證器時，以實際 GitHub 結果替換參數，不使用 PR merge SHA 代替 head：
```text
python -I -S -B build_astrology_interpretation_handoff.py stage-pr <PR-interpretation.zip> <isolated-verified-core> --commit <head> --sha256 <GitHub ZIP SHA-256> --core-manifest <verified PR core HANDOFF_MANIFEST.json> --pr-number <PR> --base <base> --merge <CI merge> --run-id <CI run>
```

只在隔離目錄產生 `interpretation_pr_test_handoff_verification.json`，不寫 production cache 或正式 receipt。雙包通過只證明素材可用；Exact／Typed 正反例仍須另外實跑。
