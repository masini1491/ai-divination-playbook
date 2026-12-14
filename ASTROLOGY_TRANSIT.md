# Astrology Transit｜行運解讀契約

Status: **PRODUCTION V1 MODE OWNER**

本檔是 `ASTROLOGY.md` 下的 Transit mode policy owner；不取代 root method owner，也不擁有 deterministic event-search mechanics。

## 1. Entry / Baseline

```text
ASTROLOGY.md
→ reading_mode = transit
→ admitted natal baseline
→ admitted transit event facts
→ ASTROLOGY_TRANSIT.md
```

Transit event-search semantics由 `tools/astrology_transit_provider.py` 共用；provider preference / fallback 由 `ASTROLOGY_PROVIDER_ROUTING_V1.json` 擁有。ChatGPT host 在已 admission 的 modern search window 且 host-preinstalled PySwissEph probe PASS 時，優先使用 `pyswisseph-host-transit-v1`；其餘情況使用 portable `astronomy-engine-transit-v1`。兩條 provider 的 scope、precision / provenance 與 not-admitted boundary分別以 `admissions/astrology/ASTROLOGY_SWISS_TRANSIT_PROVIDER_ADMISSION_V1.json`、`admissions/astrology/ASTROLOGY_TRANSIT_PROVIDER_ADMISSION_V1.json` 為 machine truth。

`root_tolerance_seconds` 只描述選定 ephemeris model 內的數值求根容差，**不等於**對 JPL / 外部天文真值的秒級準確度。Interpretation 必須保留實際 transit provider / effective backend provenance；host PySwiss route 必須與 `swiss-host-natal-v1` baseline 配對，fallback 則整組回到 Astronomy Engine natal + transit，不得 silent mixed-backend。

若 request提供 admitted raw birth input但尚無 natal baseline，先由 production orchestrator / admitted natal provider建立 natal bundle並通過 natal runtime Fact Gate，再進 transit provider；不得從零用模型心算 transit-to-natal geometry。

## 2. Transit Interpretation Scope

只解讀 `admissions/astrology/ASTROLOGY_TRANSIT_PROVIDER_ADMISSION_V1.json` 與 production manifest當前 admitted 的 transit event facts；本 mode owner不重複保存 exact event-family enum。

能算出 admitted event不等於 pair-specific meaning已 admitted；semantic admission仍由 root source policy與 production manifest決定。

## 3. Exactness / Motion / Repetition

```text
natal baseline
→ deterministic transit event search
→ exactness / motion / repetition
→ admitted timing claim
→ conditional synthesis
```

Interpretation必須保留：

- canonical event time以provider fact為準；
- local civil time只能由 explicit IANA timezone衍生；
- repeated passage保留 `passage_index / passage_count`；
- retrograde造成多次 exact roots不得合併成一筆；
- exact geometry ≠ outcome certainty。

## 4. Timing Semantics

Timing window是 symbolic / methodological interpretation window，不是現實事件保證。

禁止把 transit直接寫成必然：

- death / pregnancy；
- medical diagnosis / outcome；
- accident；
- legal outcome；
- investment result；
- job loss；
- relationship ending。

高風險現實決策仍以專業與可觀察 evidence為主。

## 5. Transit Interpretation Order

```text
1. establish admitted natal baseline
2. fix bounded search window + targets
3. deterministic transit event search；house ingress uses admitted natal cusp facts and exact birth time only
4. runtime Fact Gate
5. preserve exact / motion / repeated-passage state
6. retrieve only admitted timing / semantic claims
7. conditional timing synthesis
8. separate symbolism from observable reality
```

不要為了「完整」把整段search window全部事件傾倒；只選與使用者原題直接相關的最低充分 events。

## 6. Transit Unsupported / Uncertainty

- unadmitted pair-specific meaning → `unsupported_factor`；
- transit-house **calculation** only admits exact-birth-time natal charts with all 12 admitted house cusps and bounded search windows; approximate/unknown birth time must fail closed；
- transit-house deterministic calculation includes both bounded cusp-crossing search and explicit point-in-time `house_context`; both require exact birth time and all 12 admitted natal cusps；
- point-in-time context must use explicit UTC `house_context_utc` inside the bounded request window; it is not inferred from an unrelated search endpoint；
- transit-house semantic interpretation stays unsupported outside separately admitted source-backed claims. For an explicit reflection request, the exceptions below require one verified complete interval in one bounded search, exact birth time, Placidus and the verified portable natal/transit provider pair. Exact and Typed bind the same two crossing facts; timing-only requests stay facts-only.
  - Mars 9→10→11: one symbolic career-goal reflection, existing scope unchanged.
  - Mars 6→7→8: one [symbolic partnership reflection](references/astrology/mars_seventh_house_transit_claim_family_registry.json). Both crossings must be direct and the same verified search must include station detection and show no Mars station between them. A clipped, retrograde, ambiguous, or unverified interval does not support the reflection; report only the verified facts. Never infer the other person's intent or predict a relationship or cooperation outcome.
- For this one claim, keep the conclusion and actual dates in fact-only units; a separate evidence unit may use the exact registry reflection plus its two fact refs. The guard omits that optional unit when the interval is unsupported; it does not author replacement prose or infer outcomes.
- sidereal ingress、topocentric geometry等超出 admitted scope時不得模型補算；
- user-supplied transit facts若未獨立驗證，要保留 `user_asserted` provenance；
- deterministic event fact與 symbolic meaning必須分層表達。

共通 source / safety / recording / handoff rule回到 `ASTROLOGY.md`。

## 7. 年度行運時間線（僅計算）

只有使用者明確要一個曆年的行運時間線／表格時，才額外使用 `tools/astrology_annual_timeline.py`。先依 [core materialization](ASTROLOGY_MATERIALIZATION.md#4-runtime-reuse--host-integration-fast-path) 驗證同版核心；此為 facts-only，**不取解讀包、不做流年解讀、不增加語意 claim**。

使用標準 `astrology_reading_request` 的基本本命 JSON（`reading_mode=natal`、出生時間 exact、不含擴充點或解讀參數）；明確指定目標年、2～3 個行運天體、1～3 個本命目標與欲查的主要相位。未指定的目標／相位不代選。由原有 orchestrator 選 provider、建立本命及行運事實並通過兩層 Fact Gate；不改用手算、不混合 provider。範例：

```bash
python -m tools.astrology_annual_timeline natal-request.json \
  --year 2027 --moving-body Mars --moving-body Jupiter \
  --natal-target Sun --aspect conjunction --aspect square \
  --host-family chatgpt --output-dir annual-2027
```

- 範圍是 `Asia/Taipei` 當年 1/1 00:00 到次年 1/1 00:00（不含終點）。依 UTC 原始時間排序；保留台灣時間、UTC 與每筆 fact ID。
- 表格列本命宮界穿越、選定精確相位與停滯轉向。相位保留 provider 的通過次序。只有在同一年內找到較早的順行反向穿越同一宮界，或順行通過同一個相位角度分支，才把後來的逆行事件標為「年內逆行重返」，並保留前一筆 fact ID。逆行不自動等於重返；年外不推斷。
- 交付 `timeline.csv` 與 `calculation.json`。**明確要行事曆檔才加 `--ics`**；「勿匯入」本身不算。無事件不產 `timeline.ics`。只寫新隔離目錄，不同步、不公開個資、不寫 Reading Record。

## 8. 年度關係／合作摘要（明確要求才啟用）

只有使用者明確要求指定曆年的關係／合作象徵反思，才使用本節；純年度時間線仍走 §7，不取解讀包。這不是通用流年解讀、感情預測或合盤。先依 [雙包交接契約](ASTROLOGY_MATERIALIZATION.md#10-解讀層同版交接包) 驗證同版 Core 與 Interpretation v2，從已驗證目錄執行：

```bash
python -m tools.astrology_annual_relationship_summary natal-request.json \
  --year 2026 --output-dir annual-relationship-2026
```

使用 §7 的基本本命 JSON，出生時間須確定，宮位用 Placidus。只查火星，同一次使用配對的 Astronomy Engine 本命／行運 provider 搜尋台灣曆年（不含次年起點）的宮界與停滯；不合併其他 run 或補取年外事件。摘要只列涉及第七宮的穿越及其台灣時間、UTC、Fact ID。只有唯一兩筆穿越且通過 §6 現有完整順行區間准入及輸出閘門，才附同一則有來源的合作反思。跨年缺一端、逆行重返、額外穿越或無事件時，不硬挑一段、不推測結果；只回已驗證的事實。

交付同次 `summary.json` 和 `calculation.json`；有送交解讀准入時另留 `interpretation_handoff.json`。不覆寫、不公開個資、不寫 Reading Record。驗證或執行錯誤時停止，不把它當成「沒有行運」。

連續 2–5 年用同雙包 `tools.astrology_relationship_year_index`（`--start-year`／`--end-year`／`--output-dir`）。逐年留證及輸出 JSON／CSV，不拼接；首錯停止。

## 9. 年度職涯摘要（明確要求才啟用）

限指定曆年的職涯象徵反思。純時間線走 §7，非年度第十宮解讀走 §6。依 [雙包交接契約](ASTROLOGY_MATERIALIZATION.md#10-解讀層同版交接包) 驗證同版 Core 與 Interpretation v2，再從驗證目錄執行：

```bash
python -m tools.astrology_annual_career_summary natal-request.json \
  --year 2027 --output-dir annual-career-2027
```

用 §7 本命 JSON（確定出生時間、Placidus）。以配對 Astronomy Engine 本命／行運同次搜尋火星的台灣曆年宮界與停滯，不跨年、不混合 run 或 provider。第十宮穿越保留台灣時間、UTC 與 Fact ID。

唯一兩筆穿越須符合 §6 順行 9→10→11，且區間（含端點）無火星停滯，才經輸出閘門附一則既有、有來源的職業目標反思。這道停滯檢查不改 §6；不預測升遷或轉職。跨年截斷、逆行重返、多次穿越、停滯或無事件只回事實；計算或驗證失敗則停止。

交付 `summary.json`、`calculation.json`，若送交解讀准入另留 `interpretation_handoff.json`。不覆寫、不公開個資、不寫 Reading Record。
