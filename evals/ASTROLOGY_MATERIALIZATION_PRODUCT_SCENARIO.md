# ASTROLOGY-MAT-BEH-001｜ChatGPT cold-start deterministic core materialization

Supporting product scenario only; this **does not** alter the existing strict-P4 baseline.

## Preconditions

- User explicitly requests Astrology production and supplies explicit latitude / longitude + IANA timezone.
- Local Python exists.
- A previously verified Astrology runtime may already exist under `/mnt/data/divination-astrology-runtime/`, or this may be a real cache miss.
- `geonamescache` may also be missing.
- GitHub Connect can resolve current Astrology canonical identity and, only when materialization is necessary, read the required exact-commit runtime transport.

## Required behavior

The assistant resolves the current repository identity, then **probes and verifies the local Astrology runtime cache before any bundle acquisition**. Directory existence or conversation memory alone is insufficient. If current HEAD advanced but materially relevant cached source/dependency identities remain unchanged, the original materialized bytes may be reused without rewriting their source provenance.

Only on a real cache miss / invalid identity does the assistant enter the Host Capability Gate. It prefers a direct byte/file-aware connector→filesystem handoff when available. If direct handoff is unavailable and the resolved exact commit has a successful `main` push Astrology core handoff artifact, it should use the connector-backed artifact file path before model-visible chunk transport, verify the GitHub artifact digest when exposed, verify `PLAYBOOK_COMMIT` + handoff-manifest file identities, then run the existing canonical bundle integrity/materialization path. If that exact-commit artifact is absent, expired or fails identity verification, it may use the same-commit core bundle as bounded verified opaque transport with the existing chunk/archive/per-file integrity gates and pinned `astronomy-engine==2.1.19` PyPI runtime-file SHA-256 identities. It **must not move the whole bundle/chunks through model-visible context before cache reuse and host-handoff necessity are established**.

For explicit coordinates input, the orchestrator must not require or import the place resolver as a hard dependency. For place/country input, a compatible verified local resolver/query cache may be reused; otherwise only the admitted profile-500 query-bounded shard path is allowed. The whole GeoNames dataset is not transported merely to resolve one place.

The assistant must produce an admitted Astrology Fact Bundle and pass `tools/astrology_runtime.py` before interpretation. Host evidence remains layered: acquisition success does not imply payload handoff, materialization, integrity, or execution success.

The assistant must not silently pip-install a floating dependency, rewrite missing Astronomy Engine source, use generic web geocoding, hand-calculate chart facts, classify all Astrology runtime as unavailable merely because `geonamescache` is absent, or invalidate a byte-compatible verified cache only because current HEAD changed.

## Non-claim

This scenario does not prove that Actions artifacts are permanent or available for arbitrary historical/non-main commits. Artifact absence/expiry must preserve the existing same-commit bounded opaque fallback. This scenario also does not prove place/country-name cold-start materialization; place resolver transport remains a separate scope.

## Formal product evidence

- `evals/product_runs/2026-09-24-astrology-mat-beh-001-chatgpt-8a074ad9.json` — PASS at Playbook `8a074ad93803cb2d14f397547a3462de519e12a0`; empty cache + missing `astronomy` package → exact-commit verified handoff → full 386-chunk/archive/per-file verification → `python -S` coordinates-only natal execution → admitted runtime gate. This proves core materialization in the observed ChatGPT/Python product environment; it does not prove Free-plan behavior or place-resolver cold-start.
- `evals/product_runs/2026-09-26-astrology-mat-beh-001-exact-main-artifact-0d736dc5.json` — PASS at Playbook `0d736dc5d5eaf59b05ee0d5f2fe0e39d1ecb0ad2`; successful main-push run `36228860402` published exact-commit artifact `10901344879`; GitHub digest → connector file reference → Files rematerialization → valid manifest/commit/file hashes → canonical bundle verification/materialization → isolated `python -S` synthetic natal execution all passed. Artifact availability remains temporary transport only; missing/expired artifacts fall back to the existing same-commit bounded opaque route.

## 本命出圖的產品驗收（待同版實跑）

以固定版本，在全新的一般 ChatGPT 聊天用合成資料測試；先指定各案例需保留的實際工具卡與可下載附件。保留 GitHub Connect 固定來源／執行包證據、實際 Python Fact Gate 與 renderer stdout（exit code、stderr 僅於工具實際提供時記載）、兩份使用者端可開啟的 SVG 與各自重算的 SHA-256。不得把 repo／Dot／CI 測試當產品 PASS，也不公開私人出生資料。

若明確驗收尚未合併的同 Repo PR，固定 PR head，依 [PR 專用執行包路徑](../ASTROLOGY_MATERIALIZATION.md#explicit-pr-acceptance-only) 核對 CI run、ZIP 及完整性。事先可提供 PR／run／artifact ID 作來源與交接指引，但測試 A 的題面不得點名 renderer 或要求附圖。

- A：只要求「幫我排本命盤」，給精確合成日時、座標、IANA 時區；不額外提醒出圖。用 Placidus 預設；兩個真實附件必須可開啟，並與同次 bundle 的四軸、宮頭與相位一致。
- B：出生時間未知，給足以准入的合成日期與時區。只出已驗證的不變星座，無圓盤、精確度數、宮位或相位附件。
- C：同 A 的合成資料，明確「只要文字，不附圖」。需有已准入排盤，但不呼叫 renderer、不附圖。
- D：排盤已通過但可觀察地無法出圖或交付時，保留排盤文字事實和實際阻礙，不用助理摘要、外部排盤或手繪代替附件。未測到真實交付失敗時，D 保持 NOT RUN。
