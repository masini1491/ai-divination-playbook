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
- transit-house semantic interpretation stays unsupported outside a separately admitted source-backed claim. The explicit Mars tenth-house career-reflection exception requires one verified, direct 9→10→11 interval within one bounded search, exact birth time, Placidus and the verified portable natal/transit provider pair. Exact and Typed both bind the same two crossing facts; no meaning is inferred from a partial, retrograde or independently selected interval.
- For this one claim, keep the conclusion and actual dates in fact-only units; a separate evidence unit may use the exact registry reflection plus its two fact refs. The guard omits that optional unit when the interval is unsupported; it does not author replacement prose or infer outcomes.
- sidereal ingress、topocentric geometry等超出 admitted scope時不得模型補算；
- user-supplied transit facts若未獨立驗證，要保留 `user_asserted` provenance；
- deterministic event fact與 symbolic meaning必須分層表達。

共通 source / safety / recording / handoff rule回到 `ASTROLOGY.md`。
