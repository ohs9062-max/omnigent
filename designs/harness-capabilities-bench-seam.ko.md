# 이음새(Seam): 하네스 기능(harness capabilities) → 하네스 벤치(harness bench)

**대상 독자:** 선언적 기능 모델을 소비하도록 하네스 벤치(`tests/harness_bench/`, `#1787 → #1790 → #1792` 스택)를 연결하는 담당자.
**상태:** 기능 모델은 PR #1847(열려 있음, base `main`)입니다. 이 문서는 벤치가 이 모델에서 파생되도록 만드는 후속 작업을 위한 계약(contract)입니다. 아직 벤치 코드는 변경되지 않았습니다.

---

## 한 문장 요약

오늘날 벤치는 `tests/harness_bench/manifest.py`에 "선언된 지원 매트릭스"(`_P0_ALL_SUPPORTED` 판정 + `_STATIC` 열)를 수작업으로 유지 관리합니다. 이는 "각 하네스가 지원하는 항목"의 *두 번째 사본*입니다. PR #1847은 *첫 번째 정본(canonical)* 사본인 `harness_capabilities()`를 추가합니다. **매니페스트가 `harness_capabilities()`에서 파생되도록 만들고 수작업으로 작성된 dict들을 삭제하여**, 진실 공급원을 하나로 통합하고 벤치의 역할을 "라이브 프로브 vs 수작업으로 입력한 추측"에서 "**하네스가 공개적으로 주장하는 바를 실제로 수행하는가?**"로 날카롭게 다듬으십시오.

---

## 두 개의 기능 계층 — 혼동하지 말 것

이제 하네스 능력을 설명하는 곳이 *두 군데* 존재합니다. 벤치는 반드시 **정적(static)** 계층을 읽어야 합니다.

| 계층 | 위치 | 성격 | 관찰 가능 시점 |
|---|---|---|---|
| **정적(Static)** (이것을 사용) | `omnigent.harness_plugins.harness_capabilities()` → `dict[str, HarnessCapabilities]` | 프로세스 생성(spawn) 이전의 *선언된* 특성/주장 | 즉시, 서브프로세스 없이 |
| 런타임(Runtime) | `omnigent.inner.executor.Executor.supports_streaming()` / `interrupt_session()` … | 서브프로세스 내부의 *실제* 동작 | 프로세스 생성 이후에만 |

매니페스트는 **기대치(expectations)**를 선언하므로 **정적** 계층에서 파생됩니다. 벤치의 *프로브*는 이미 런타임 동작을 라이브로 측정하며, 이는 검증 절반에 해당하므로 그대로 유지됩니다.

---

## 데이터 위치 (PR #1847)

- 타입: `omnigent/harness_capabilities.py` → `HarnessCapabilities` (frozen dataclass) 및 열거형 `IntegrationMode`, `Elicitation`, `Resume`, `EffortFamily`, `ModelFamily`, `AuthModel`. `harness_install_spec.py`처럼 임포트 안전(import-safe)합니다(onboarding/provider 임포트 없음).
- 데이터: 하네스별로 `HarnessContribution.capabilities`에 위치; 빌트인은 `harness_plugins._BUILTIN_CAPABILITIES`(전체 23개 하네스)에 위치.
- 접근자(Accessor): `harness_plugins.harness_capabilities() -> dict[str, HarnessCapabilities]` (기여분 전체에 걸쳐 병합되므로 커뮤니티 플러그인의 기능도 유입됨).
- 직렬화: `HarnessCapabilities.as_dict()` 및 각 `harness_catalog()` 행의 `"capabilities"` 키(이미 `GET /v1/harnesses`에 포함됨).

필드: `integration_mode`, `elicitation`, `resume`, `effort`, `model_family`, `auth`, `subagents`, `interrupt`, `streaming`.

---

## 축 매핑 (이 부분이 직관적이지 않은 핵심)

벤치의 축은 기능(capabilities)과 1:1로 대응하지 않습니다. 프로브는 **동작(behaviors)**을 측정하고, 기능은 **특성(traits)**을 설명합니다. 세 그룹으로 나뉩니다:

### A. 설명용 열 → 기능에서 직접 파생
수작업으로 작성된 `manifest._STATIC`을 대체합니다:

| `manifest._STATIC` 열 | 기능 필드 | 비고 |
|---|---|---|
| `implementation` | `integration_mode` | 예: `SDK_IN_PROCESS` → "SDK in-process". 헬퍼 하나에서 enum→문구로 매핑. |
| `auth` | `auth` | `OMNIGENT_CREDENTIAL` / `OWN_AUTH` / `SESSION_SCOPED_CONFIG`. 기존 자유 텍스트("Anthropic key / Databricks gateway")가 더 풍부한 문구이므로, 정확한 표현을 원하면 작은 enum→문자열 맵을 유지하거나 단순화하십시오. |
| *(무료로 추가 가능한 새 열들)* | `model_family`, `effort`, `resume`, `elicitation`, `subagents` | 별도 배관 작업 없이 보고서가 이제 표시할 수 있는 순수 메타데이터. |

### B. 선언된 판정 → 기능이 프로브를 뒷받침하는 경우 파생
`manifest._P0_ALL_SUPPORTED`를 대체합니다:

| 벤치 프로브 | 뒷받침하는 기능 | 선언된 판정 규칙 |
|---|---|---|
| `interrupt` | `interrupt: bool` | `True` → `SUPPORTED`, `False` → `UNSUPPORTED` |
| `streaming` | `streaming: bool` | `True` → `SUPPORTED` (deltas), `False` → `UNSUPPORTED` (아래 참고) |
| `model_override` | `SDK_MODEL_OVERRIDE_HARNESSES`(이미 `model_env_keys()`를 통해 레지스트리에 있음) 또는 `native` 메타데이터 | #1756에서 이미 파생 가능; 새 필드 불필요 |

> **정정 (구현 완료, 기존의 `False → PARTIAL` 아이디어를 대체함).**
> `streaming`은 **이진(binary)**입니다: `PARTIAL`이 아니라 `False → UNSUPPORTED`입니다. `PARTIAL`은 *프로브 관찰 전용* 값으로 — 스트리밍 프로브가 `SUPPORTED` 선언에 대해 단일 델타로 병합된 애매한 경우를 위해 반환하는 값 — **절대 선언되는 값이 아닙니다**. 비스트리밍 하네스를 `PARTIAL`로 선언하면 현실과 불일치(drift)가 발생하는데, 프로브가 0개의 델타를 `UNSUPPORTED`로 보고하기 때문입니다. 이는 라이브에서 확인되었습니다: kiro/cursor/qwen-native는 0 델타가 관찰되며 `False → UNSUPPORTED`로 선언됩니다(불일치 없음). 현재 규칙은 다음과 같습니다: **라이브에서 0 델타가 관찰된 경우에만 `streaming=False`를 선언하십시오** — 정적인 "포워더가 델타를 게시하지 않는다"는 grep만으로는 충분하지 않습니다(pi-native는 델타 게시 포워더가 없지만 라이브에서는 스트리밍함).

### C. 프로브 전용 — 뒷받침하는 기능 없음; 수동 선언 유지
단일 특성에 연결할 수 없는 동작들입니다. 매니페스트에 그대로(또는 작은 명시적 테이블로) 유지하십시오:

- `basic_turn` — 모든 하네스가 턴을 완료할 것으로 기대됨; 구별되는 기능이 아님.
- `tool_calling` — 기능 축으로 모델링되지 않음(모든 P0 하네스가 지원함; 변경되면 새 축이 필요함).
- `policy_deny` — `elicitation`과 관련은 있지만 동일하지 *않음*(정책 `DENY`는 강제 집행이고, elicitation은 `ASK` 표면임). `elicitation`에서 `policy_deny`를 파생하지 **마십시오**; 전용 축을 추가하지 않는 한 명시적으로 유지하십시오.

**경험 법칙:** A와 B는 파생하고, C는 남깁니다. 만약 프로브 전용 동작을 억지로 어떤 특성에 끼워 맞추고 있다면, 대신 새 기능 축을 추가하십시오(아래 참조).

---

## 연결 후의 의미적 변화

`verdict.reconcile()`은 선언된 값과 라이브 프로빙 결과를 비교합니다. 오늘날 "선언된 값"은 수작업으로 입력한 추측입니다. 이 이음새 연결 이후에는 "선언된 값" = 하네스의 **공개된 기능**이 됩니다. 따라서 `DRIFT`는 이제 **"하네스의 기능 선언이 거짓이다"**를 의미하게 되며 — 이로써 기능 테이블이 자체 강제성(self-enforcing)을 갖게 됩니다(다음 라이브 실행에서 벤치에 적발되지 않고는 `_BUILTIN_CAPABILITIES`에 거짓을 적을 수 없음). 신호가 명확히 읽히도록 reconcile 출력에 이 점을 명시하십시오.

---

## 신뢰도 주의사항 (정확성을 위해 중요)

오늘날 벤치에 의해 `interrupt`/`streaming`이 **라이브로 검증된** 것은 **네 개의 P0 SDK 하네스** — `claude-sdk`, `codex`, `pi`, `openai-agents` — 뿐입니다(선언 `True/True`; `test_harness_capabilities.py`의 테스트가 이를 고정함). 나머지 19개 하네스의 `interrupt`/`streaming` 값은 아직 프로브로 검증되지 않았으며 **통합 모드에 따라 최선 추정치(best-effort)로 선언**된 것입니다. 이는 정상이며 의도된 바 — 바로 선(先) 선언 후(後) 조정(declare-then-reconcile) 워크플로우 — 이지만, 벤치 연결 작업이 이 19개를 절대적 진실(ground truth)로 취급해서는 안 됩니다. Phase 2 하네스용 전송 드라이버가 도입되면, 해당 라이브 판정이 선언을 확정하거나 `DRIFT`를 발생시켜(그 후 선언을 교정하게 됨) 줄 것입니다. 최선 추정값이 맞다고 조용히 가정하지 마십시오.

---

## 새 축 추가하기 (프로브 전용 동작에 뒷받침이 필요한 경우)

1. `omnigent/harness_capabilities.py`의 `HarnessCapabilities`(+ `as_dict()`)에 필드를 추가합니다.
2. `_BUILTIN_CAPABILITIES`의 23개 모두에 대해 값을 채웁니다.
3. 기존 상수에서 파생 가능하면 `tests/test_harness_capabilities.py`에 선언이 원본과 일치하는지 단언하는 가드 테스트를 추가합니다(`test_model_family_matches_model_override_sets` 참조).
모델을 작게 유지하십시오 — 실제 소비자(프로브)가 필요로 할 때만 축을 추가하십시오.

---

## 권장 순서

1. #1847 병합(기능 모델 + `interrupt`/`streaming` 축).
2. 후속 벤치 PR:
   - 그룹 B를 위한 `manifest.py` 헬퍼 `_declared_from_capabilities(harness) -> dict[dimension, Verdict]`와 그룹 A를 위한 enum→문구 헬퍼;
   - `_P0_ALL_SUPPORTED`와 `_STATIC`의 파생 가능한 부분 삭제;
   - 그룹 C 차원은 명시적으로 유지;
   - `reconcile()` 문구를 "declared capability vs observed"로 업데이트.
3. 이후 Phase 2 하네스 롤아웃은 메타데이터를 무료로 얻게 되며(23개 모두 이미 선언됨) — 벤치 측 작업으로는 전송 드라이버만 남습니다.

---

## 주의사항 체크리스트

- [ ] `Executor.supports_*`가 아니라 **정적** `harness_capabilities()`를 읽으십시오.
- [ ] 그룹 A + B만 파생하고, `basic_turn` / `tool_calling` / `policy_deny`는 명시적으로 남기십시오.
- [ ] `policy_deny`를 `elicitation`과 동일시하지 마십시오.
- [ ] P0가 아닌 하네스의 `interrupt`/`streaming`은 프로빙될 때까지 최선 추정치로 취급하십시오.
- [ ] 커뮤니티 플러그인 하네스도 `harness_capabilities()`를 통해 유입됩니다 — 매니페스트는 `KeyError`를 발생시키지 않고 선언된 기능이 없는 하네스(희소 dict)를 허용해야 합니다.
