# Zi Wei Dou Shu｜紫微斗數方法契約

Status: **PRODUCTION NATAL SCOPE-A V1 + TEMPORAL CALCULATION V2–V6 + BOUNDED DECADAL V7 / YEARLY V8 / MONTHLY V9 / DAILY V10 / HOURLY V11 METHODOLOGY INTERPRETATION + EXPLICIT-REQUEST ONLY**

本檔是 Zi Wei Dou Shu 的 root production method owner。Production authority 以 **bounded natal Scope-A 為核心**，另包含 admission manifests 明確列出的 temporal calculation layers 與 bounded decadal/yearly/monthly/daily/hourly methodology interpretation；typed production composition 由 `tools/ziwei_runtime.py` 擁有；deterministic fact providers 與 machine admission truth 分別由 `tools/ziwei_*_provider.py` 與 admission manifests 擁有。Research history 仍由 `references/ziwei/**` 擁有，不因 production admission 回寫其歷史 authority。

## 1. Activation / Routing

Zi Wei production 不參與 ordinary auto-routing。只有使用者明確要求「紫微／紫微斗數／看紫微命盤／大限／流年／流月／流日／流時」等 Zi Wei production intent 才啟動對應 admitted path。

```text
explicit Zi Wei production
→ ZIWEI.md
→ Gregorian birth datetime + explicit IANA timezone (CE or explicit 民國 year notation)
   OR Gregorian birth datetime + admitted Taiwan birthplace text → deterministic birthplace→Asia/Taipei pre-adapter
→ shared civil-time validation → optional explicit true-solar profile + longitude → admitted year-notation/calendar adapters
   OR already-normalized lunar input + provenance
→ tools/ziwei_runtime.py (`run_ziwei`)
→ admitted natal_baseline facts
→ allowlisted 52-claim first-layer retrieval + 2 sparse same-palace pair claims + 5 bounded Body-Palace overlay claims + 11 sparse star×palace contextual claims
→ natal_synthesis_v1 selects 4–6 highest-distinctiveness evidence-bounded signals when enough eligible signals exist
→ bounded conflict / uncertainty / safety delivery
→ CHATGPT_OUTPUT.md
```

研究排盤規則、來源、未 admission 的四化解讀、輔星或 dynamic architecture → `RESEARCH_ROUTING.md` → `references/ziwei/**`。若使用者明確要求廟旺／亮度、M0 輔星 facts 或生年四化 facts，可啟動對應 optional module；未要求時維持原 Scope-A 行為。

## 2. Production Scope

IN — natal core:

- `natal_baseline` Scope-A;
- 14 major-star first-layer claims;
- 12 palace first-layer claims;
- 52 first-layer claims + 2 source-explicit same-palace pair claims + 5 bounded Body-Palace claims + 11 sparse star×palace contextual claims = 70 base natal claims total;
- natal synthesis v1 is a deterministic selection/ranking layer over those 70 base claims only: it retains the full selected-claim evidence trace, prefers exact contextual/pair/Body-Palace signals, then concrete fact-gated conditionals, then bounded star-core + palace-domain L5 composition; availability-only meta-conditionals remain in selected-claim evidence but do not consume focus slots, targets 4–6 non-redundant focus signals when enough eligible signals exist, and creates no new doctrine;
- 宮位定向的本命請求如果只指定現有宮位、且初次篩選完全沒有解讀焦點，可在已命中的宮位範圍內補取該宮實際主星的 admitted 基礎星性，僅用於既有 L5 星性＋宮位組合；不得繞過來源、必要事實或排除條件。已有焦點或混合主題時不啟用補取；沒有本宮主星或證據不足的宮位仍不補；不因此引入其他宮位、借對宮、流運、同宮專則或新斷語。
- admitted deterministic natal provider facts, including natal-baseline per-palace major-star occupancy / count / empty-palace applicability facts and deterministic Body-Palace overlay projection (`body_palace.branch` → existing palace identity);
- bounded same-palace pair interpretation: only `武曲×天相` in `兄弟宮` / `官祿宮`, sourced from the pinned practitioner corpus and activated only by exact canonical occupancy facts; no Cartesian pair dictionary;
- bounded Body-Palace interpretation: one `身宮=後天發展 overlay` methodology claim + exact overlay claims for `夫妻宮` / `財帛宮` / `官祿宮` / `遷移宮`; Body Palace remains `overlay_not_thirteenth_palace`, and all other overlay contexts remain without new doctrine;
- sparse star×palace contextual interpretation: exact bounded overrides for practitioner-bounded `天相×命宮` / `天梁×官祿宮` plus historical-bounded `貪狼×夫妻宮` / `破軍×遷移宮` / `武曲×田宅宮` / `天機×田宅宮` / `破軍×夫妻宮` / `廉貞×財帛宮` / `武曲×命宮`, practitioner-bounded `巨門×兄弟宮`, plus historical-condition + practitioner-bounded `七殺×福德宮`; exact canonical occupancy facts are required, generic star/palace evidence remains context, the Nihai spouse-age heuristic remains non-production, `破軍×遷移宮`不得擴張成出外必凶或事故預測，`武曲×田宅宮`不得擴張成保證繼承、必然置產或固定財富結果，`天機×田宅宮`不得擴張成必然失去祖產或保證另置新產，`破軍×夫妻宮`不得擴張成必然離婚、分居、克配偶、固定婚次或 guaranteed relationship event，`巨門×兄弟宮`不得擴張成必然反目、訴訟、背叛、破財或 categorical no-cooperation doctrine，`七殺×福德宮`不得擴張成心理疾病、工作成癮、必然勞苦、固定幸福程度或具體人生事件, and all non-admitted pairs fall back to bounded L5 composition without model-memory filler;
- Gregorian birth datetime input via `ziwei.calendar.civil_v2` with an explicit IANA timezone within the admitted local-date range 1900-01-01..2100-12-31; `civil-time-zoneinfo-v1` validates DST/local-wall-time identity. When explicit IANA timezone is omitted and birthplace either begins with a recognized Taiwan top-level administrative region or exactly matches an explicitly allowlisted Taiwan locality-only alias, `tools/ziwei_birthplace_timezone.py` may resolve only the timezone identity to `Asia/Taipei` with explicit provenance; it does not geocode coordinates/longitude and does not activate true solar time. Civil time remains the default. When `ziwei.true_solar.noaa_fractional_year_v1` + explicit longitude is requested, `tools/ziwei_true_solar_time.py` derives local apparent-solar Gregorian fields before Gregorian→lunar lookup; otherwise lookup uses validated civil local fields. Resolved UTC remains provenance rather than a lunar-conversion calendar. Explicit 民國年份 notation is deterministically converted by `tools/ziwei_year_notation.py` (`民國 N 年 → CE N+1911`) while preserving timezone / true-solar profile / longitude;
- explicit provenance, omission, conflict and safety delivery.

SEPARATELY ADMITTED TEMPORAL LAYERS:

- V2–V6: explicit `decadal → yearly → monthly → daily → hourly` calculation-only contracts;
- V7: bounded decadal methodology interpretation only;
- V8: bounded yearly methodology interpretation only;
- V9: bounded monthly methodology interpretation only;
- V10: bounded daily methodology interpretation only;
- V11: bounded hourly methodology interpretation only;
- temporal layers do not widen parent claims or authorize generic fortune/event filler.

OPTIONAL / explicit add-on:

- `brightness_v1`: 14 主星 profile-bound brightness facts（廟／旺／得／利／平／不／陷），只用來滿足既有 admitted claim 的 dignity applicability；不得生成 brightness-only doctrine。
- `m0_auxiliary_v1`: 左輔／右弼／文昌／文曲四星的 profile-bound natal placement + self/sanfang modifier facts；只 admission 4 個 bounded auxiliary-role **policy** claims 與既有 major-star conditional activation，不代表 blanket minor-star admission，也不代表四星各自 historical semantic core 已 production admission。
- `m1_auxiliary_v1`: 天魁／天鉞／祿存／天馬／擎羊／陀羅／火星／鈴星／地空／地劫十星的 natal placement + self/sanfang modifier facts；必須與 `m0_auxiliary_v1` 同時啟用。只有 M0+M1 union 才提供 broader `auxiliary_stars` / `star_relations` availability，並 admission 10 個 bounded modifier-role policy claims；不 admission M2/M3、flow identity、高風險事件斷語或十星各自的獨立 historical semantic core。
- `sihua_v1`: `sihua.default_v1` profile-bound 生年四化 deterministic facts + 3 條 source-explicit、fact-gated transformed-star conditionals（貪狼化祿四墓、太陽化忌五支例外、太陰化忌四支例外）。不得由四化 label 自動推導通用吉凶，也不得跨 profile 平均；未符合 exact profile / sihua / star-location facts 時不得啟動。
- input clock profile `ziwei.true_solar.noaa_fractional_year_v1`: only when the user explicitly supplies both the profile and longitude; civil time remains default. This is local apparent solar time (longitude correction + equation of time), not birthplace inference or a universal tradition claim.

OUT / fail closed:

- auxiliary / minor-star interpretation beyond the separately admitted M0 + M1 modules;
- Four-Transformation interpretation beyond the 3 separately admitted source-explicit transformed-star claims in `sihua_v1`;
- star×palace contextual claims beyond the eleven separately admitted sparse overrides;
- decadal concrete-event / generic吉凶 prediction beyond the separately admitted bounded methodology claims;
- yearly generic吉凶 / concrete-event prediction beyond the separately admitted bounded methodology claims;
- monthly generic吉凶 / concrete-event prediction beyond the separately admitted bounded methodology claims;
- daily generic吉凶 / concrete-event prediction beyond the separately admitted bounded methodology claims;
- hourly generic吉凶 / concrete-event prediction beyond the separately admitted bounded methodology claims;
- other dynamic interpretation.

Unsupported layers不得用模型記憶、手算、research-only claims 或其他方法偷偷補齊。

## 3. Deterministic Fact Boundary

Language model 不得把 raw birth data 自由手算成 production chart facts。已 normalization 的農曆輸入仍可直接走 Scope-A；西元生日則必須先經 admitted `tools/ziwei_calendar_provider.py`。若 Gregorian input 未提供 explicit IANA timezone、但提供 Taiwan birthplace text，可先以 `tools/ziwei_birthplace_timezone.py` 做 bounded deterministic timezone pre-resolution；只接受 recognized Taiwan top-level administrative region prefix，或 exact match 的 explicitly allowlisted Taiwan locality-only alias（例如 `頭份市 → 苗栗縣`），並輸出 `Asia/Taipei`；unsupported／ambiguous input fail closed並要求 explicit IANA timezone。此 pre-adapter不得推導座標／longitude，也不得啟動 true-solar profile。若使用者明確使用民國紀年，必須先以 `tools/ziwei_year_notation.py` 做 deterministic 年份 notation conversion（`民國 N 年 = 西元 N+1911 年`），保留 source/converted facts，再送入同一 Gregorian provider；不得由模型心算或把民國誤當另一種 lunar calendar。Calendar v2 admission 接受 explicit IANA civil time與 1900-01-01..2100-12-31 source local Gregorian input range；shared normalizer先驗證 DST/local identity。Default civil profile 以 validated local fields 使用 `data/calendar/ziwei_tw_interval/v1/**`；explicit `ziwei.true_solar.noaa_fractional_year_v1` 則在 civil validation 後，以 explicit longitude + resolved UTC offset + equation-of-time 產生 apparent-solar local Gregorian fields，再以這組 corrected fields 做 Gregorian→lunar lookup。resolved UTC始終只保留 civil provenance；raw lunar conversion 後再明確套用 `next_day_at_23` 與 `split_after_day_15` Zi Wei policy。若 solar correction 讓 calendar lookup date 超出 admitted dataset range則 fail closed。不得由模型自行換農曆、猜 timezone／longitude 或偷偷套真太陽時。

Production runtime:

```text
typed Zi Wei request
→ tools/ziwei_runtime.py / run_ziwei()
→ Gregorian birth → tools/ziwei_calendar_provider.py
   OR normalized traditional-lunar birth
→ tools/ziwei_natal_provider.py
   → major-star placements + palace occupancy facts
   → empty-palace facts may activate only source-explicit fact-gated palace conditionals
   → exact 武曲×天相 same-palace facts may activate only the 2 separately admitted pair claims
   → body_palace.branch is projected onto the existing palace layout; exact admitted overlay facts may activate only the 5 separately admitted Body-Palace claims
   → exact admitted `star_in_palace` facts may activate only the 11 separately admitted sparse star×palace contextual claims
→ optional_modules includes brightness_v1
   → tools/ziwei_brightness_provider.py
→ optional_modules includes m0_auxiliary_v1
   → tools/ziwei_m0_auxiliary_provider.py
→ optional_modules includes m1_auxiliary_v1 (requires m0_auxiliary_v1)
   → tools/ziwei_m1_auxiliary_provider.py
   → only M0+M1 union marks bounded auxiliary_stars / star_relations availability complete
→ optional_modules includes sihua_v1
   → tools/ziwei_sihua_provider.py
   → 3 source-explicit transformed-star claims（exact fact-gated）
→ tools/ziwei_claim_retrieval.py
→ tools/ziwei_delivery.py
→ typed Zi Wei result

legacy run_scope_a_* entrypoints
→ compatibility adapters
→ tools/ziwei_runtime.py
```

`schemas/ziwei/ZIWEI_READING_REQUEST_V1.schema.json` 與 `schemas/ziwei/ZIWEI_READING_RESULT_V1.schema.json` 定義 closed-world v1 interface。V1 natal transport 的 unsupported temporal scope、optional module 或 profile 必須 fail closed；不得靜默把 V1 schema 擴成 dynamic。Explicit decadal calculation 保留 V2 typed dynamic contract；V3 typed dynamic contract admission `decadal|yearly`；V4 admission `decadal|yearly|monthly`；V5 admission `decadal|yearly|monthly|daily`；V6 admission `decadal|yearly|monthly|daily|hourly` calculation-only；V7 additive contract 在不改寫 V1–V6 closed-world semantics 的前提下，另 admission decadal / 大限的 bounded methodology interpretation；V8 additive contract再 admission yearly / 流年的 bounded methodology interpretation；V9 additive contract再 admission monthly / 流月的 bounded methodology interpretation；V10 additive contract再 admission daily / 流日的 bounded methodology interpretation；V11 additive contract再 admission hourly / 流時的 bounded methodology interpretation。Monthly 必須提供 explicit normalized lunar year/month/day、`is_leap_month` 與 calendar provenance，沿用 project `split_after_day_15` profile且需相容的 yearly parent；Daily 使用獨立 `normalized_lunar_day` target identity，需相容的 monthly parent，僅以流月命宮加農曆日序推導流日宮位；Hourly 使用獨立 `normalized_lunar_hour` target identity，需相容的 daily parent、explicit `hour_branch` 與 project-admitted `rat_hour_policy=next_day_at_23`，僅以流日命宮加時支序推導流時宮位。V7 decadal interpretation 只使用獨立 decadal registry 的 source-backed methodology claims；不得把 natal 70 base claims（52 first-layer + 2 sparse pair + 5 Body-Palace + 11 sparse star×palace claims）改標為大限 claim，也不得由十年層單獨推導具體年份／月份／日期／時辰事件。V8 yearly interpretation 只使用獨立 yearly registry 的 3 條 bounded methodology claims：保留流年三方／對照拓撲、compatible decadal parent 合參與 no-generic-yearly-filler boundary；不得把 natal／decadal claims 改標為流年 claim，target-year `yearly_sihua` 仍是 calculation context，不自動取得流年四化 interpretation authority。V9 monthly interpretation 只使用獨立 monthly registry 的 3 條 bounded methodology claims：固定斗君／effective-month 月層 identity、與 compatible yearly parent 分層合參、no-generic-monthly-filler；不得把 natal／decadal／yearly claims 改標為流月 claim，也不建立 monthly Si Hua。V10 daily interpretation 只使用獨立 daily registry 的 3 條 bounded methodology claims：explicit lunar-day identity、與 compatible monthly parent 分層合參、no-generic-daily-filler；來源層級為 practitioner/tradition references，不宣稱 primary historical authority；不得建立 day pillar、daily Si Hua 或 flow stars。V11 hourly interpretation 只使用獨立 hourly registry 的 3 條 bounded methodology claims：explicit hour-branch identity、與 compatible daily parent 分層合參、no-generic-hourly-filler；只 admission project-named profile，不宣稱流時算法唯一。Physical hour pillar、五鼠遁時干、hourly Si Hua、flow stars與具體時段事件仍 fail closed。不得再為每個 module/input 組合新增 `with_x_and_y` canonical runtime。

若 local runtime、calendar manifest 或 required year shard 缺失，先依 `ZIWEI_MATERIALIZATION.md` 走 verified runtime reuse / host-aware materialization fast path；verified cache可安全重用時不得為形式重新搬 bundle，真正 cache miss 才依 host capability依序選 direct byte/file handoff、successful exact-main Zi Wei handoff artifact，再到既有 same-commit bounded opaque bundle fallback；calendar data仍保持 same-commit query-bounded acquisition，year shards不進 handoff artifact，ordinary production 也不依賴 `lunar_python` runtime。只有 admitted materialization/direct-source paths 都失敗才停在 Fact Gate；不得改用 Tarot / Meihua / Liuyao 冒充 Zi Wei reading。

## 4. Interpretation / Evidence Boundary

Production v1 只可使用 pipeline allowlist 選出的 admitted claims。Research registry 的歷史 `production_routable=false` 不被改寫；production authority 來自獨立 admission manifest與 production wrapper。

Dynamic V7 另只 admission `decadal` 的兩條 bounded methodology claims（`ZW-D10-METHOD-CONTEXT-001`、`ZW-D10-METHOD-CORROBORATION-002`）。它們把已計算的大限區間／大限命宮位置當作十年 context，並要求較細事件敘述等待 lower-layer admitted facts／claims；不 admission 星曜／宮位吉凶結果、不 admission具體事件預測、不重用 natal registry。

Dynamic V8 再 admission `yearly` 的三條 bounded methodology claims（`ZW-Y1-METHOD-TOPOLOGY-001`、`ZW-Y1-METHOD-PARENT-002`、`ZW-Y1-METHOD-BOUNDARY-003`）。它們要求流年保留三方／對照拓撲、與 compatible 大限 parent 分層合參，並禁止在沒有另行 admitted contextual claim 時補成 generic「流年吉凶」；target-year 四化 facts不因此取得 yearly interpretation authority，月／日／時的具體應期也仍需等待 lower-layer admission。

Dynamic V9 再 admission `monthly` 的三條 bounded methodology claims（`ZW-M1-METHOD-IDENTITY-001`、`ZW-M1-METHOD-PARENT-002`、`ZW-M1-METHOD-BOUNDARY-003`）。它們要求先固定斗君／effective-month 的月層 identity，再與 compatible 流年 parent 分層合參；沒有另行 admitted 的月層 contextual claim 時不得補 generic「本月吉凶」，也不得直接推出流日／流時事件。Monthly Si Hua 與 flow stars仍未 admission。

Dynamic V10 再 admission `daily` 的三條 bounded methodology claims（`ZW-D1-METHOD-IDENTITY-001`、`ZW-D1-METHOD-PARENT-002`、`ZW-D1-METHOD-BOUNDARY-003`）。它們只承認 practitioner/tradition references 一致支持的「流月命宮起初一、按日序逐宮」日層 identity，並要求與 compatible 流月 parent 分層合參；沒有另行 admitted 的日層 contextual claim 時不得補 generic「今日吉凶」或直接推出流時事件。Day pillar、daily Si Hua 與 flow stars仍未 admission。

Dynamic V11 再 admission `hourly` 的三條 bounded methodology claims（`ZW-H1-METHOD-IDENTITY-001`、`ZW-H1-METHOD-PARENT-002`、`ZW-H1-METHOD-BOUNDARY-003`）。本 profile 以 compatible 流日命宮起子時、按時支逐宮；來源顯示流時另有其他派法，因此只 admission named/profile-bounded methodology，不宣稱唯一傳統法。沒有另行 admitted 的時層 contextual claim 時不得補 generic「某時辰吉凶」或具體事件。Physical hour pillar、hour stem、hourly Si Hua 與 flow stars仍未 admission。

- no admitted claim → omit / insufficient;
- missing fact → do not guess;
- conditional rule relevance ≠ demonstrated chart condition;
- `empty_palace:<palace>` is a raw natal applicability fact derived from admitted major-star placements, not a borrowing/opposite interpretation conclusion;
- `context_only` conditional rules may remain active as methodology/profile/safety context;
- `fact_gated` conditional claims enter selected claims only when activation = `satisfied`; `not_computed` / `unsatisfied` remain explicit omissions/evaluations;
- registered conflict → preserve and present separately;
- source-backed / project-adopted / profile-specific state不得混成無來源 certainty;
- final prose不得創造新的 Zi Wei doctrine。

## 5. Uncertainty / Safety

紫微是 symbolic interpretation method，不是 scientific predictive-validity、medical、legal、financial 或 safety decision authority。

不得把 Scope-A interpretation 寫成 death、疾病診斷／結果、法律結果、投資報酬／損失、懷孕／生育、暴力／重大傷害等必然結果。High-impact topic 必須遵守既有 bounded delivery contract。

## 6. Output Boundary

輸出先回答使用者在 Scope-A 內真正問的 natal question，再提供最低充分 admitted evidence。清楚區分：

```text
normalized input / chart fact
→ admitted claim
→ conflict / omission / uncertainty
→ bounded symbolic synthesis
```

不得把未支援的 dynamic timing 或 broader contextual inference包裝成 production Zi Wei 結論。

## 7. Research / Production Separation

```text
production reading
→ ZIWEI.md + admissions/ziwei/ZIWEI_PRODUCTION_ADMISSION_V1.json

research / source / architecture maintenance
→ RESEARCH_ROUTING.md → references/ziwei/**
```

Research evidence 詳細不代表自動 production-admitted；production admission 也不回寫 research history。

## 8. Authority Map

```text
ZIWEI.md
→ root production method owner / activation / scope / interpretation boundary

admissions/ziwei/ZIWEI_PRODUCTION_ADMISSION_V1.json
→ machine admission truth

admissions/ziwei/ZIWEI_CALENDAR_ADMISSION_V1.json
→ Gregorian input/calendar normalization admission truth

tools/ziwei_runtime.py + schemas/ziwei/ZIWEI_READING_{REQUEST,RESULT}_V1.schema.json
→ canonical typed request / composition / result owner

tools/ziwei_year_notation.py + tools/ziwei_calendar_provider.py + tools/ziwei_gregorian_pipeline.py
→ 民國年份 deterministic notation adapter + Gregorian normalization provider + legacy compatibility adapter

tools/ziwei_true_solar_time.py + admissions/ziwei/ZIWEI_TRUE_SOLAR_TIME_ADMISSION_V1.json
→ optional explicit local-apparent-solar clock policy；longitude + equation-of-time correction only after shared civil-time validation

tools/ziwei_natal_provider.py
→ admitted Scope-A deterministic natal provider

tools/ziwei_scope_a_pipeline.py
→ legacy normalized-lunar compatibility adapter

tools/ziwei_claim_retrieval.py + tools/ziwei_delivery.py
→ production claim retrieval / conditional activation / bounded delivery execution

tools/ziwei_brightness_provider.py + tools/ziwei_brightness_pipeline.py
→ optional profile-bound brightness facts + legacy compatibility adapter

tools/ziwei_m0_auxiliary_provider.py + admissions/ziwei/optional/ZIWEI_M0_AUXILIARY_ADMISSION_V1.json
→ optional M0 左輔／右弼／文昌／文曲 placement / modifier facts + bounded auxiliary-role policy claim admission; independent historical star semantics remain outside this admission

tools/ziwei_sihua_provider.py + admissions/ziwei/optional/ZIWEI_SIHUA_ADMISSION_V1.json
→ optional profile-bound 生年四化 facts + exactly 3 source-explicit fact-gated transformed-star claims; generic transformation doctrine remains unadmitted

admissions/ziwei/optional/ZIWEI_BRIGHTNESS_ADMISSION_V1.json
→ optional brightness production admission truth

ZIWEI_MATERIALIZATION.md + runtime/ziwei/CHATGPT_DETERMINISTIC_TOOL_BUNDLE.json
→ ChatGPT cold-start runtime + calendar-manifest transport；year shards依輸入 query-bounded same-commit取得；derived cache only

references/ziwei/**
→ research evidence and historical research contracts

CHATGPT_OUTPUT.md
→ final output / Pre-Send owner
```

核心原則：**Explicit Zi Wei 可直接給西元生日 + explicit IANA timezone，由 shared civil-time adapter + admitted calendar adapter 正規化後進 Scope-A；civil time 是 default，true solar 只在 explicit admitted profile + longitude 時啟用；birthplace→timezone／longitude 都不猜；optional facts modules 必須明確啟用且保留 profile/provenance；sihua_v1 只提供四化 facts、不自動創造四化斷語；unspecified reading → ordinary router；unsupported Zi Wei layers → fail closed。**
