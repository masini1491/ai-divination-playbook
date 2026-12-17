# AGENTS.md
## AI Development Playbook baseline
Shared AI Development Playbook: `masini1491/ai-development-playbook`
Playbook baseline: `main`
Project AI mode: ChatGPT-Only

Shared bootstrap: `CHAT_INIT.md`（依啟用閘門）
Shared reporting contract: declared Playbook baseline → `REPORTING.md`
Applicability: substantive user-facing engineering / repository-maintenance replies only; activation-independent and does not replace `CHATGPT_OUTPUT.md` for divination question delivery or interpretation output.
## Authority boundary

ChatGPT: within explicitly authorized Task/Stage paths, maintain governance, canonical docs, source, tests and tooling; validate and commit/push as approved.
Only the human maintainer changes actor/path/action permissions. No self-expansion or secrets access. Retain project exclusions and validation/approval gates; deletion, release, deployment and external-service changes need explicit approval.

公開、可重用的 AI 占卜方法與治理手冊，不儲存私人占卜日誌或個人預測資料。

本 repository 的 project-specific authority；adoption does not grant authority.

- `main` 是目前 canonical source of truth。
- 規則只留一個 canonical owner；索引、快取與生成物不是第二份 current state。
- `CHAT_INIT.md` 是 fresh-session bootstrap／repository access／freshness／task routing／handoff owner。
- `PLAYBOOK_INDEX.json` 是 machine-readable routing-only capability／owner index；不是 policy authority。
- `CHATGPT_LOAD_PACK.json` 是減少 cold-start 讀取的 **derived cache**，不具權威；衝突以 canonical owner 為準。

## Project-specific minimum contract

- Canonical technical source(s): `REPOSITORY_ARCHITECTURE.md` 與下表。
- Current coordination surface: `REPOSITORY_ARCHITECTURE.md`
- Required validation: canonical CI；依 `BEHAVIORAL_EVAL.md` 與 regression matrix 限定回歸範圍。
- Project-specific exceptions or restrictions: Connect-only、隱私、Runtime 與寫入限制見本文。

| Responsibility | Owner |
| --- | --- |
| Fresh-session bootstrap / GitHub access / freshness / handoff gate | `CHAT_INIT.md` |
| Repository topology / deterministic-data layering | `REPOSITORY_ARCHITECTURE.md` |
| Ordinary method selection | `METHOD_ROUTING.md` |
| Explicit research-line routing | `RESEARCH_ROUTING.md` |
| Input / provenance contract | `INPUT_CONTRACT.md` |
| Question decomposition / positions | `QUESTION_DESIGN.md` |
| Tarot / Meihua / Liuyao / Astrology / Zi Wei | `TAROT.md` / `MEIHUA.md` / `LIUYAO.md` / `ASTROLOGY.md` / `ZIWEI.md` |
| Stochastic Draw / Cast | `RUNTIME_DRAW.md` |
| Reading lifecycle / durable record | `READING_LIFECYCLE.md` / `READING_RECORD.md` |
| Tarot × Meihua reconciliation | `CROSS_VALIDATION.md` |
| User-visible output | `CHATGPT_OUTPUT.md` |
| Behavioral regression | `BEHAVIORAL_EVAL.md` + `evals/regression_matrix.json` |
| Machine routing | `PLAYBOOK_INDEX.json` |

## Runtime / engine boundary

各 owner：

- Stochastic → `RUNTIME_DRAW.md`（唯一 ordinary execution-surface owner）；canonical `runtime/casting/core.py`，full adapter `runtime/casting/randomizer.py`，入口 `core.execute_stochastic()`。
- Liuyao → `LIUYAO.md`；`tools/liuyao_calendar.py` / `tools/liuyao_engine.py` / `tools/liuyao_runtime.py`。
- Astrology → `ASTROLOGY.md` 的 Fact Gate 與 admitted resolver/provider；user-supplied facts 為 `user_asserted`。
- Meihua 衍生 facts → `MEIHUA.md` / `MEIHUA_MATERIALIZATION.md`；既有 Cast Fact → `tools/meihua_engine.py`，不重卦。
- Zi Wei → `ZIWEI.md` / `tools/ziwei_runtime.py`；僅依 admission manifests，不走自動選法。
- 模型手算不是 deterministic fact；research probe、legacy adapter、external calculator 不自動取得 production authority。

## Repository / Git identity

`masini1491/ai-divination-playbook`；author：`masini1491`。其餘 Git identity 只於 maintenance 依 shared baseline處理。

## GitHub repository retrieval

Current GitHub repository authority is **GitHub Connect-only**；bootstrap／access／freshness細節由 `CHAT_INIT.md` 擁有。Alternate public/raw/Web/HTTP/clone transport不得取代 current Repo authority；required connector authority無法建立時 fail closed。

Retrieval capability ≠ connector→runtime handoff ≠ Python execution ≠ repository write ≠ Reading Record storage authority。

## 隱私與公開安全

不得提交：

- 真實姓名或可識別感情／關係細節；
- 可對應特定個人的出生日期、時間、地點；
- 健康、性相關私人紀錄；
- 私人公司未公開人事、薪資、客戶、專案資訊的可識別組合；
- 未去識別化截圖／聊天紀錄；
- secrets／credentials；
- 未授權第三方內容的大段複製。

`SESSION_HANDOFF.md` 只保存模板；真實 Reading Record 永遠不得寫入本公開 Playbook。

**Private inference egress：** private Context 的 disclosure permission 不隨 model／provider／router 或 Task 自動轉移；destination materially 改變時重新核准 disclosure scope，否則 minimize／redact 或 STOP。

正式說明與規則預設繁體中文；technical identifiers 保留原文。

## AI bootstrap / bounded-read discipline

明確指定 Git Sync → `CHAT_INIT.md`：`Explicit Git Sync MCP｜專用入口`；不套用 ordinary local-runtime load-pack profile。

Fresh session：

```text
resolve repo/ref when currentness matters
→ read AGENTS.md
→ apply CHAT_INIT.md activation / load-pack gate
→ same-revision CHATGPT_LOAD_PACK.json when eligible
→ selected method / research owner
→ task-required exceptions only
→ STOP
```

最低 invariants：

1. `CHATGPT_LOAD_PACK.json` 只是 derived cache；canonical owner 永遠優先。Pack miss／conflict／profile不涵蓋時 fallback `CHAT_INIT.md` + task owner。
2. 已指定 method或已有 Draw/Cast/Astrology facts時，保留既有 identity/facts；不為形式 reroute、redraw、recast、recompute。
3. AI 代抽／代起才進 `RUNTIME_DRAW.md`；cache/acquisition/materialization/handoff細節只由該 owner決定，language-model generation ≠ Runtime fact。
4. material/question/lifecycle/record需求才載 `INPUT_CONTRACT.md`／`QUESTION_DESIGN.md`／`READING_LIFECYCLE.md`／`READING_RECORD.md`。
5. `BEHAVIORAL_EVAL.md`、`references/`、`CASE_STUDIES/`預設 Cold；exact owner已知就直讀。
6. old chat／memory 不得覆蓋 current reality、原始 Input Contract、method facts或 current canonical rule。

## ChatGPT Coordination Write Mapping

`REPOSITORY_ARCHITECTURE.md` §2.7 只映射各方法 backlog 與寫入路徑，不是佇列；共通語意由已啟用的 `AI_CONTEXT.md` / `REPOSITORY_EXECUTION.md` 擁有。

## 維護與 validation

- 優先修改既有 canonical owner；不在 README／AGENTS／CHAT_INIT／index／load pack／method owner間複製完整 normative policy。
- Generated artifacts（含 `CHATGPT_LOAD_PACK.json`）只由 canonical generator產生；loader budget是 repository-payload proxy，不等同 wall-clock latency。
- Runtime stochastic implementation只在 `runtime/casting/**` 維護；external references仍需 source/ref/license/adopted-scope boundary。
- 變更 bootstrap／routing／Runtime／method owner／Reading lifecycle/record／output或 loader semantics時，依 `BEHAVIORAL_EVAL.md` + regression matrix選最低充分 regression。
- 維護的 GitHub 操作、Action Contract Closure 與驗證依已啟用的共通手冊及 canonical CI；本地覆寫優先。

## 外部參考

共通手冊依上方啟用契約；其餘外部 Repo 僅供參考，不取得本 Repo 權威。GitHub 來源只經 Connect。
