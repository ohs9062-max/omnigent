# 하네스 테스트 벤치: 표준화된 기능 적합성 스위트

사람이 스프레드시트를 수작업으로 관리하며 현실을 여전히 반영하고 있기를 바라는 대신, 하네스가 주어졌을 때 하네스 지원 매트릭스의 모든 기능 차원("모델 전환이 가능한가", "스티어링이 가능한가", "정책 `DENY`가 실제로 호출을 차단하는가")에 대한 판정을 경험적으로 보고하는 플러그형 벤치입니다.

> **상태:** 출시되어 사용 중입니다. `main`의 벤치에는 3개의 전송 드라이버, 6개의 P0 프로브, 5개의 보고 전용 P1 프로브, 자동 라이브/오프라인 선택, 그리고 실제 선언 불일치(declaration drift)를 이미 포착해 교정한 기능 기반 매트릭스가 포함되어 있습니다. 실제 적용된 항목과 아직 열려 있는 항목은 [현재 상태](#current-state-shipped)를 참조하십시오. 그 앞의 섹션들은 설계와 그 배경이 된 의사결정을 설명합니다.

## 동기

우리는 기능 매트릭스(네이티브 + SDK 지원 스프레드시트)를 수작업으로 유지 관리하고 있습니다. 하네스가 변경되는 즉시 아무도 모든 셀을 다시 테스트하지 않으면 매트릭스는 현실과 어긋납니다(drift). 더 나쁜 것은, 임의의 기능에 대해 이미 **서로 일치하지 않는 세 개의 진실 공급원**이 존재한다는 점입니다:

1. **스프레드시트** — 어느 시점에 사람이 사실이라고 믿었던 내용.
2. **`Executor` 기능 플래그** — `omnigent/inner/executor.py:541`에 있는 `supports_streaming()`, `supports_live_message_queue()`, `supports_tool_boundary_interrupt()`, `supports_stepwise_internal_turns()`, `handles_tools_internally()`.
3. **`omnigent/model_override.py`** — 이미 하네스별 사실을 선언적으로 인코딩하고 있습니다(`_SDK_MODEL_OVERRIDE_HARNESSES`, `_*_FAMILY_HARNESSES` 집합, 단일 모델 대 다중 모델 규칙).

이 벤치는 매트릭스를 **실행 가능한 적합성 스위트(executable conformance suite)**로 전환하여, 라이브 턴을 실행하고 이벤트 스트림을 검사해 각 셀의 판정을 얻은 다음 **관찰된 동작을 선언된 플래그와 대조·조정(reconcile)**합니다. 따라서 `✓`라고 표시되었지만 `✗`로 동작하는 플래그는 프로덕션에서의 돌발 사고가 아니라 테스트 실패(`DRIFT` 판정)가 됩니다.

## 목표

- 단일 명령으로 하네스의 지원 매트릭스를 차원별 판정과 함께 생성합니다.
- 새로운 *공식* 하네스를 추가할 때 기껏해야 레지스트리 한 줄 추가와 자체 선언 프로필(self-declared profile)만 필요하며, 프로브별 코드는 절대 필요하지 않도록 합니다.
- 벤치 프로필을 제공하는 *커뮤니티* / 저장소 외부 하네스도 벤치 수정 없이 `--harness <name>`으로 프로빙할 수 있습니다.
- 하네스가 *선언하는* 것과 실제로 *동작하는* 것 사이의 불일치(drift)를 탐지합니다.

## 비목표

- 기존의 하네스별 e2e 테스트를 대체하는 것이 아닙니다(기존 e2e 테스트는 특정 동작을 깊이 있게 검증하고, 벤치는 여러 차원에 걸친 폭넓은 검증을 수행합니다).
- 성능/지연 시간 벤치마크가 아닙니다. 여기서 "벤치(bench)"는 처리량이 아니라 적합성(conformance)을 의미합니다.
- 벤치는 모델 ID, 자격 증명, 전송 계층을 임의로 만들어내지 않습니다. 벤치가 추론할 수 없는 사실은 하네스가 자체 선언해야 합니다(`BenchProfile` 참조).

## 핵심 제약: 현재 등록 방식은 하드코딩된 dict

현재 하네스는 `omnigent/runtime/harnesses/__init__.py:34`에서 하네스 이름을 모듈 경로에 매핑하는 리터럴 `_HARNESS_MODULES: dict[str, str]`를 통해 등록됩니다. **엔트리포인트(entry-point) / 플러그인 탐색** 메커니즘이 없습니다. 저장소 외부의 하네스는 해당 파일을 수정하지 않고는 등록조차 할 수 없으며, 이는 #899에서 추적 중인 동일한 공유 파일 충돌 문제이고 당시 제안된 해결책은 하네스별 자체 등록(self-registration)이었습니다.

이 제약이 아래의 결합(coupling) 결정을 좌우합니다. 이는 벤치가 프로빙할 수 있는 대상의 한계가 *아닙니다*. 프로브는 하네스에 무관(harness-agnostic)합니다. 단지 하네스가 *탐색되는(discovered)* 방식에 대한 제한일 뿐입니다.

> **이 문서 작성 이후 업데이트:** 이제 엔트리포인트 플러그인 탐색이 존재합니다. `harness_capabilities()`가 `omnigent.community.harness` 엔트리포인트 그룹의 기여분(contributions)을 병합하며, 벤치는 모든 것을 이로부터 파생합니다. 따라서 옵션 B의 벤치 측 구현은 실현되었습니다. 즉, 플러그인의 하네스는 벤치 코드 수정 없이 그대로 유입됩니다. 남아 있는 하드코딩된 이음새(seam)는 여기가 *아니라* 서버의 네이티브 에이전트 시딩(native-agent seeding)입니다("플러그인 매끄러움(Plugin seamlessness)" 참조).

## 결정: 옵션 B (현재는 레지스트리 인덱싱, 첫날부터 프로필 기반)

두 가지 결합 옵션이 검토되었습니다:

- **(A)** 지금 당장 동적 탐색(엔트리포인트 / 플러그인 레지스트리) 위에 벤치를 구축한다. 진정한 플러그 앤 플레이 방식이지만, 저장소 외부 하네스가 아예 등록될 수 있으려면 자체 등록(#899)에 부분적으로 가로막혀 있습니다.
- **(B)** 현재는 기존의 하드코딩된 레지스트리에서 공식 하네스를 인덱싱하고(새 하네스당 레지스트리 한 줄 + 프로필 하나), 자체 등록이 도입되면 열거(enumeration) 방식만 동적 탐색으로 교체한다.

**우리는 B를 선택**했으며, 핵심 규칙은 **모든 하네스별 사실이 첫날부터 자체 선언된 `BenchProfile`에 위치해야 한다**는 것입니다 — 벤치나 프로브 코드에는 절대 두지 않습니다. 하드코딩된 목록은 공식 하네스에 대한 편의상 인덱스일 뿐, 벤치가 프로빙할 수 있는 대상을 제한하는 관문이 아닙니다.

이는 두 가지 사용 사례를 모두 충족합니다:

- **공식 하네스** — 이미 `_HARNESS_MODULES`에 존재합니다. 벤치는 목록을 순회하며 `--harness <name>`으로 하나를 선택합니다.
- **커뮤니티 하네스** — 이름이 레지스트리에 없을 때 `--harness <name>` 해석이 `BenchProfile`을 노출하는 임의의 하네스(예: `--harness mypkg.myharness`, 또는 설치된 플러그인을 통해 해석되는 이름)로 폴백합니다. 전체 탐색 시스템이 아닌 ~10줄짜리 해석 심(shim)입니다.

자체 등록이 도입되는 날에는 *열거* 방식만 "목록 읽기"에서 "탐색"으로 바뀔 뿐, 프로브, 프로필, 보고서는 손대지 않아도 됩니다.

## 무료로 제공되는 항목 vs. 하네스가 제공해야 하는 항목

**무료(하네스별 코드 불필요):**

- 모든 **동작 프로브(behavioral probe)** — 세션을 생성하고, 턴을 실행하며, 공통 이벤트 스트림(`TextChunk`, `ReasoningChunk`, `ToolCallRequest`, `TurnComplete`, elicitation 이벤트)을 검사합니다. 하네스 이름을 직접 지정하지 않습니다. 벤치가 실행할 수 있는 모든 하네스는 모든 차원에서 프로빙되며, 아직 프로브가 없는 차원은 `UNKNOWN`을 보고합니다.
- **선언 플래그 대조·조정(Declared-flag reconciliation)** — 모든 하네스가 기본 클래스로부터 상속받는 `Executor` 기능 메서드를 읽습니다.

**`BenchProfile`에 자체 선언해야 하는 항목(벤치가 추론할 수 없는 사항):**

- **테스트 모델**(또는 모델 패밀리) — 프로브는 유효한 모델 ID를 임의로 만들어낼 수 없습니다.
- 건너뛰기(skip-gate) 판단 기준이 될 **CLI 바이너리**(서브프로세스 / 네이티브 하네스의 경우).
- **전송 클래스**(아래 전송 드라이버 참조).
- 매트릭스가 기록하지만 검증할 수 없는 **정적 열(static columns)**: Owner, Auth method, Implementation, "inherits preexisting configs", 우선순위 티어.

**관례에 의해 파생되는 항목(수작업 작성 아님):** `env_prefix`(`HARNESS_<NAME>_`), `marker`(`<NAME>_BENCH_OK`).

## 아키텍처

구현은 세 개의 계층과 보고(reporting) 계층으로 구성됩니다:

```
tests/harness_bench/
  profile.py             # BenchProfile and profile-name resolution
  manifest.py            # official profiles derived from capabilities + e2e metadata
  verdict.py             # verdict vocabulary, priority, and drift reconciliation
  transport.py           # semantic Driver protocol and transport resolution
  driver.py              # sdk-inproc driver + shared TurnResult/usage helpers
  full_server.py         # shared server/runner lifecycle and registration
  full_server_driver.py  # full-server driver and session polling
  native_tui_driver.py   # native vendor CLI + host-daemon/tmux driver
  session_items.py       # shared session-item envelope parsing
  runtime_env.py         # config/credential resolution matching `omni run`
  probes/                # one module per capability dimension
  events.py              # structured progress events and plain sink
  richreport.py          # optional live Rich matrix
  bench.py               # orchestration, concurrency, and shared-server wiring
  report.py              # terminal, Markdown, and JSON rendering
```

재사용 가능한 구성 및 런타임 프리미티브는 테스트 아래에 재구현하지 않고 `omnigent.config`, `find_free_port`, 하네스 레지스트리 같은 프로덕션 모듈에 둡니다.

- **Layer 0 — 프로필 / 매니페스트.** 정적 사실과 선언된 판정은 `harness_capabilities()`와 기존 e2e 하네스 메타데이터에서 파생됩니다.
- **Layer 1 — 오프라인 적합성 검증.** 네트워크나 자격 증명이 필요하지 않습니다. 일반 CI에서 등록, 프로필 형태, 기능 파생, 전송 해석, 렌더링 및 오케스트레이션 동작을 검증합니다.
- **Layer 2 — 라이브 프로브.** 드라이버는 랩(wrap) 경계 또는 실제 서버/러너 세션 API를 통해 동작 프로브를 실행합니다. 자격 증명, 벤더 바이너리 또는 벤더 로그인이 누락된 경우 기능 판정에 중립적인 건너뛰기(skip)를 생성합니다.
- **보고(Report).** CLI는 오프라인으로 선언된 매니페스트 매트릭스를 렌더링하거나 라이브 관찰 결과를 터미널, Markdown, JSON 보고서로 조정하여 출력합니다. `DRIFT`는 0이 아닌 종료 상태를 반환합니다.

### `HarnessProbe` 위에 구축하고 재발명하지 말 것

`tests/e2e/_harness_probes.py`는 이미 모든 e2e 테스트가 매개변수화하여 사용하는 하네스별 행(name, model, env_prefix, marker, cli_binary)과 CLI 게이팅을 제공합니다. `BenchProfile`은 해당 행을 확장/포괄하여 거기에 하네스를 추가하면 기존 e2e 스위트와 벤치 양쪽 모두에 흘러 들어가도록 해야 합니다.

## 판정 어휘

스프레드시트 기호(glyph)에 직접 대응하며, 두 가지 운영 상태와 불일치(drift) 경보가 추가됩니다.

| 판정(Verdict) | 기호(Glyph) | 의미 |
|---|---|---|
| `SUPPORTED` | ✓ | 프로브 실행됨, 동작 확인됨 |
| `UNSUPPORTED` | ✗ | 프로브 실행됨, 기능 없음(그리고 없을 것으로 예상됨) |
| `PARTIAL` | ~ | 단서 조건부로 동작함(예: "TUI 전용", "hook-DENY 전용") |
| `NOT_APPLICABLE` | — | 해당 차원이 적용되지 않음(예: agy 자체 선택에서의 model override) |
| `UNKNOWN` | ? | 프로빙된 적 없음 / 아직 프로브가 작성되지 않음 |
| `SKIPPED` | | 이 환경에서 CLI / 자격 증명 / 전송을 사용할 수 없음 |
| `DRIFT` | !! | 관찰된 판정이 선언된 플래그 / 매니페스트와 일치하지 않음 |

각 차원은 또한 CI가 P0에 대해서는 게이팅하고 P1은 보고만 하도록 `P0` / `P1` 우선순위를 가집니다(스프레드시트에서 유래).

## 차원 카탈로그

두 가지 부류가 있습니다.

### 정적 / 선언적 항목 (기록만 하며 프로빙하지 않음)

존재 여부와 형태만 검증합니다: `Owner`, `Transport`, `Implementation`, `Auth` 방식, `Inherits preexisting configs`.

### 동작 항목 (라이브 턴으로 입증)

| 차원(Dimension) | 프로브가 입증하는 방식 |
|---|---|
| Basic turn (P0 사전 조건) | 마커 에코(marker-echo) 턴을 완료하고 어시스턴트 텍스트를 요구 |
| Fork replay (P1) | Basic turn 이후 세션을 복제(clone)하고, 복사된 마커 이력을 요구하며, 복제본이 이를 회상할 것을 요구 |
| Streaming (P0) | 출력 텍스트 델타 수를 셈; 반복적인 단일 델타 출력은 `PARTIAL` |
| Reasoning (P1) | 높은 effort를 요청하고 전달된 추론(reasoning) 델타 또는 영속화된 추론 항목을 요구; 모델이 아무것도 방출하지 않을 수 있으므로 미관찰은 판정 불가(inconclusive) |
| Tool calling (P0) | 전송 계층의 도구 메커니즘을 유도하고 표면화된 호출(surfaced call)을 요구 |
| Omnigent MCP (P1, 네이티브 전용) | 생성된 `omnigent` MCP 릴레이를 통해 읽기 전용 `sys_session_list`를 호출하고 일치하는 함수 호출 항목을 요구 |
| Policy DENY (P0) | 도구 호출 거부를 적용하고 차단된 호출 신호를 요구 |
| Policy ALLOW (P1) | 명시적 허용을 첨부하고 차단되지 않은 도구 출력을 요구; 네이티브 훅은 긍정적인 ALLOW 이벤트를 노출하지 않음 |
| Policy ASK (P1) | ask를 적용하고 elicitation/승인 요청을 요구 |
| Model override (P0) | 요청된 하네스/모델 쌍을 검증하고 턴을 완료 |
| Cost tracking (P1) | 턴/세션에서 과금된 비용 또는 토큰 사용량을 읽음 |
| Interrupt (P0) | 긴 턴을 중단하고 취소 또는 조기 종료를 요구 |

계획된 차원은 steering, live queue, resume, images, compaction입니다.

이들에 대한 선언은 이미 `HarnessCapabilities`에 자리를 잡고 있습니다: resume은 `Resume` 메커니즘 열거형을 사용하고, steering, live queue, images, compaction은 선택적 불리언(optional booleans)입니다. 설정되지 않은 선택적 값은 아무런 주장도 하지 않으므로 해당 프로브 작업이 하네스의 예상 동작을 확립할 때까지 `UNKNOWN`으로 유지됩니다.

모든 동작 프로브는 또한 해당하는 선언된 플래그를 읽고 관찰 결과가 선언과 다를 때 `DRIFT`를 반환합니다.

CLI는 반복 가능하거나 쉼표로 구분된 `--dimension` 값으로 이 카탈로그를 슬라이싱할 수 있습니다. 슬라이스에는 항상 `basic_turn`이 포함되는데, 다른 프로브의 결과를 해석하기 전에 해당 하네스를 실행할 수 있음을 입증해야 하기 때문입니다. 보고서와 라이브 Rich 그리드에는 선택된 열만 포함됩니다. 반복 가능한 각 `--harness NAME[=MODEL]`은 선택적 모델 오버라이드를 해당 하네스에 직접 바인딩하여, 테스트 모델 풀 환경 변수와 위치 기반 교차 패밀리 할당을 모두 피합니다. `=MODEL`을 생략하면 해당 프로필의 기본값을 유지합니다.

### 프로브 형태 예시

```python
class StreamingProbe(CapabilityProbe):
    name = "streaming"
    priority = P0
    applies_to = BOTH

    def declared(self, profile) -> Verdict:
        return SUPPORTED if executor_of(profile).supports_streaming() else UNSUPPORTED

    async def run(self, driver, profile) -> ProbeResult:
        deltas = await driver.count_text_chunks("Write a 3-sentence story.")
        observed = SUPPORTED if deltas > 1 else PARTIAL  # "complete-only"
        return ProbeResult(
            observed,
            note=f"{deltas} text chunks",
            drift=reconcile(observed, self.declared(profile)),
        )
```

## 전송 드라이버: "모든 차원"의 실제 상한선

동작 프로브는 `run_basic_turn`, `run_tool_turn`, `run_policy_turn`, `run_interrupt_turn`과 같은 시맨틱 드라이버 메서드를 호출합니다. 드라이버가 전송별 메커니즘을 소유하고, 프로브는 공통 `TurnResult`를 해석합니다.

세 가지 드라이버가 존재합니다:

- `full-server`는 SDK 패밀리의 기본값입니다. 실제 서버와 러너를 구동하고, 도구 프로브를 위해 서버가 디스패치하는 빌트인을 사용하며, 고정된 `ALLOW`/`ASK`/`DENY` 정책을 관찰합니다.
- `native-tui`는 서버 세션 API를 통해 러너가 소유한 tmux 페인에서 상주 벤더 CLI를 구동합니다. 네이티브 정책 훅을 통해 벤더 도구 호출과 도구 호출 `DENY`를 관찰합니다. `ALLOW`/`ASK`는 아직 구현되지 않았습니다.
- `sdk-inproc`은 하네스 랩(wrap)을 직접 구동합니다. `--fast`로 선택되며 더 저렴한 랩 수준 커버리지를 제공하지만, 서버 측 정책 표면은 없습니다.

따라서 `SKIPPED` 판정은 하네스에 해당 기능이 없다는 뜻이 아니라 해당 전송 계층이나 환경에서 그 동작을 측정할 수 없었다는 뜻입니다. 새로운 전송 클래스는 여전히 드라이버가 필요하지만, 이 패밀리 중 하나를 재사용하는 하네스는 하네스별 프로브 코드 없이 기존 프로브를 그대로 통과합니다.

## 현재 상태 (출시됨)

`main`의 벤치에는 다음이 포함됩니다:

- **6개의 P0 프로브:** Basic turn, Streaming, Tool calling, Policy DENY, Model override, Interrupt.
- **6개의 P1 프로브:** Fork replay, Reasoning, Omnigent MCP, Policy ALLOW, Policy ASK, Cost tracking. P1 판정은 보고 전용이며 P0 선언과 같은 방식으로 게이팅하지 않습니다.
- **3개의 전송 드라이버:** `full-server`, `native-tui`, `sdk-inproc` — 하네스 패밀리에 따라 선택되며 `--transport` 및 `--fast` 오버라이드 지원.
- **자동 라이브 선택:** 명시적 모드가 없으면 CLI는 자격 증명을 해석할 수 있을 때 라이브로 실행하고 그렇지 않으면 선언된 매트릭스를 렌더링합니다. `--live`와 `--no-live`는 각 모드를 강제합니다. 자격 증명은 `omni run`과 동일하게 파생되며, `--profile`은 오버라이드일 뿐입니다.
- **병렬 실행 및 공유 인프라:** `--jobs`는 보고서 순서를 유지하면서 하네스를 병렬로 실행하고, `full-server` 하네스들은 한 번의 실행 내에서 하나의 서버/러너 쌍을 공유합니다.
- **구조화된 진행 상황 및 보고서:** 일반 텍스트 또는 Rich 라이브 진행률 표시와 터미널, Markdown, JSON 및 선택적 보고서 파일 출력.
- **기능 기반 등록:** 공식 SDK 및 네이티브 프로필은 `harness_capabilities()`와 기존 e2e 메타데이터에서 파생됩니다. 세션 항목 파싱, 구성 로딩, 빈 포트 선택, 폴링 헬퍼는 중복되지 않고 공유됩니다.

### 아직 연결되지 않은 항목

- 커뮤니티 네이티브 UI 에이전트를 위한 레지스트리 기반 서버 시딩.
- Steering, live queue, resume, images, compaction 프로브.
- 네이티브 하네스를 위한 벤더 로그인/제공자 구성의 자동 프로비저닝; 사용할 수 없는 환경은 깔끔하게 건너뜁니다.

## CI 통합

- **매 PR마다:** Layer 1 오프라인 적합성 검증(빠름, 네트워크 없음, 자격 증명 없음).
- **야간 / 온디맨드:** Layer 2 라이브 프로브(실제 API 비용 + 플레이크 표면), CLI + 자격 증명으로 게이팅, P0 차단, P1 보고 전용. 매 PR을 라이브 턴으로 차단하는 대신 기존의 야간/플레이크-스트레스 패턴을 따릅니다.

## 벤치 실행 및 결과 읽기

```
# Declared matrix only, with no credentials.
python -m tests.harness_bench --no-live

# Auto-live when configured or ambient credentials are available.
python -m tests.harness_bench --harness codex

# Force a named profile and probe several harnesses concurrently.
python -m tests.harness_bench --profile oss --jobs 4 --rich

# A community harness that ships its own BenchProfile.
python -m tests.harness_bench --harness mypkg.harness:PROFILE --live
```

`--live`나 `--no-live`가 없으면 해석 가능한 자격 증명이 있을 때 라이브 모드를 선택하고 자격 증명이 없으면 오프라인 선언 매트릭스를 선택합니다. 네이티브 하네스는 또한 벤더 CLI가 설치되고 로그인되어 있어야 합니다. 벤치는 해당 계정을 프로비저닝할 수 없으므로 사용할 수 없는 하네스는 실행을 중단하지 않고 건너뜁니다.

오프라인 적합성 검증은 CI에서 등록된 모든 하네스를 다룹니다. 라이브 실행은 관찰된 동작의 스팟 체크이며 모델 동작과 타이밍에 따라 달라질 수 있으므로, 단발성 타임아웃이나 건너뛰기를 회귀로 취급하기 전에 다시 실행해 보십시오. 가장 중요한 신호는 실행 가능한 하네스에서의 `DRIFT`와 반복적이고 예기치 않은 `UNSUPPORTED`/`PARTIAL` 판정입니다.

## 스트리밍은 이진(binary) 선언 기능입니다

짚고 넘어갈 만한 반복적인 미묘함이 있습니다. `streaming` 기능은 **이진**입니다 — 하네스가 토큰 수준 델타를 전달(`SUPPORTED`)하거나 전달하지 않거나(`UNSUPPORTED`) 둘 중 하나입니다. `PARTIAL`은 *프로브 관찰 전용* 값입니다. 스트리밍 프로브는 `SUPPORTED` 선언에 대해 단일 델타로 병합된 애매한 경우를 위해 `PARTIAL`을 반환합니다. 이는 **절대 선언되는 값이 아닙니다**. 비스트리밍 하네스를 `PARTIAL`로 선언하면 현실과 불일치(drift)가 발생하는데, 프로브는 0개의 델타를 `PARTIAL`이 아니라 `UNSUPPORTED`로 보고하기 때문입니다.

**`streaming=False`는 라이브에서 0개의 델타를 관찰한 경우에만 선언하십시오** — 정적인 "포워더가 델타를 게시하지 않는다"는 grep 검색만으로는 충분하지 *않습니다*. 그 grep 때문에 한 번에 네이티브 7개가 일괄적으로 `False`로 뒤집힌 적이 있었는데, 이후 라이브 실행에서 pi-native가 델타 게시 포워더가 없음에도 스트리밍(7개 델타)하는 것으로 나타나 해당 변경을 되돌렸습니다. 오늘날 비스트리밍으로 선언된 네이티브는 모두 라이브에서 0 델타로 검증된 **kiro-native, cursor-native, qwen-native** 세 개뿐입니다. 나머지는 기본값이 `streaming=True`입니다(정직한 기본값: 실제로 스트리밍하지 않는 것으로 드러나면 다음 실행에서 벤치가 실제 불일치를 플래그로 잡아내며, 반대로 거짓 `False`는 하네스가 실제로 스트리밍을 *하는* 순간 조용히 불일치를 일으키게 됩니다).

## 어떤 전송 계층이 어떤 차원을 검증하는가

| 차원(Dimension) | `sdk-inproc` (`--fast`) | `full-server` (SDK 기본값) | `native-tui` |
|---|---|---|---|
| Basic turn, Streaming, Reasoning, Model override, Interrupt | 랩(wrap) 수준 관찰; reasoning effort는 요청별로 설정됨 | 종단 간 서버/러너 관찰; reasoning effort는 세션에 설정됨 | 종단 간 서버/러너/벤더 관찰; reasoning effort는 세션에 설정됨 |
| Fork replay | 관찰 불가 | 서버/러너를 통한 복제 + 복사된 이력 재생 | 서버/러너/벤더를 통한 복제 + 복사된 이력 재생 |
| Tool calling | 요청 수준 랩 도구 | 서버 디스패치 빌트인 | 세션 항목으로 미러링된 벤더 도구 |
| Omnigent MCP | 해당 없음 | 해당 없음 | 벤더가 지원할 때 생성된 `omnigent` MCP 릴레이 |
| Policy DENY | 관찰 불가 | 고정 정책이 빌트인을 차단 | 세션 CEL 정책이 네이티브 정책 훅을 트리거 |
| Policy ALLOW / ASK | 관찰 불가 | 고정 정책; ASK는 elicitation을 관찰하고 해결함 | 임시 세션 CEL 정책; ASK는 elicitation을 관찰하고 해결함 |
| Cost tracking | 전달된 경우 완료된 응답 사용량 | 세션 스냅샷 사용량/비용 | 벤더가 사용량을 전달한 경우 세션 스냅샷 |

`full-server`는 배포된 서버 경로와 세 가지 정책 동작을 모두 다루므로 여전히 SDK 기본값입니다. `--fast`는 더 낮은 시작 비용을 얻는 대신 해당 정책 커버리지를 포기합니다. `native-tui`는 이제 네이티브 훅 경로를 통해 실제 Tool calling과 세 가지 정책 동작 프로브를 모두 갖추고 있습니다.

## 플러그인 매끄러움(Plugin seamlessness): 어디까지 되어 있고 어디서 막히는가

원래 목표(옵션 B)는 *커뮤니티* 하네스가 `BenchProfile`을 제공하고 벤치 수정 없이 `--harness <name>`으로 실행되는 것이었습니다. **벤치 자체에 대해서는 이것이 성립합니다**: 프로필 해석, 기능 파생, `native_vendor()` 모두 `harness_capabilities()`를 읽으며, 이는 엔트리포인트를 통해 커뮤니티 플러그인을 탐색합니다. 플러그인으로 연결된 하네스는 벤치 코드 한 줄 없이도 인식됩니다.

이음새(seam)는 **한 단계 아래인 omnigent 서버에** 있습니다. 네이티브 하네스는 서버가 빌트인 `<harness>-native-ui` 에이전트를 시딩한 후에만 구동할 수 있으며, 그 시딩은 `server/app.py:_ensure_default_agents`의 **하드코딩된 목록** — 하네스당 하나의 `_ensure_default_<harness>_agent()` 호출 — 입니다. goose-native와 hermes-native는 기능 레지스트리에는 있었지만 그 목록에서 빠져 있었기 때문에, 시더(seeder)가 추가될 때까지 벤치가 (정확하게) `not auto-registered on the server`를 보고했습니다.

요컨대: **벤치는 플러그인에 매끄럽게 동작하지만, 서버의 네이티브 에이전트 시딩은 그렇지 않으며 벤치가 그 이음새를 그대로 물려받습니다.** 오늘날 커뮤니티 네이티브 플러그인은 벤치에서는 해석되지만, UI 에이전트를 시딩하는 것이 아무것도 없기 때문에 등록 단계에서 실패합니다. 깔끔한 해결책은 `_ensure_default_agents`가 하드코딩된 호출 목록 대신 레지스트리(이미 플러그인을 포함)의 `native_agents()`를 순회하도록 만드는 것입니다 — 그러면 네이티브 하네스와 플러그인이 자동으로 등록됩니다. 이는 남아 있는 가장 레버리지가 큰 항목으로, "벤치가 플러그인 준비가 되어 있음"과 "플러그인으로 연결된 네이티브 하네스가 종단 간으로 동작함"의 차이입니다.

## 실제 작동하는 자체 강제 테이블 (불일치 사례 연구)

`reconcile()`은 잘못된 기능 선언을 `DRIFT`로 바꿉니다. 이는 이론적인 이야기가 아닙니다 — 벤치는 이런 방식으로 여러 실제 선언 오류를 포착했으며, 매번 벤치가 아니라 *원본*(기능 모델)을 수정하여 해결했습니다:

- **kiro-native / streaming.** `SUPPORTED`로 선언되었으나 0 델타가 관찰됨(`!!✓>✗`). kiro는 토큰을 스트리밍하는 대신 완성된 각 어시스턴트 메시지를 미러링합니다. `streaming=False`로 교정됨.
- **pi-native / streaming (수정된 과잉 교정).** 정적 grep으로 pi를 `False`로 뒤집었으나, 라이브 실행 결과 델타 게시 포워더가 없음에도 7개 델타를 스트리밍함이 드러남(`!!✗>✓`). `True`로 복원됨. 이것이 바로 "라이브에서 0 델타 관찰 시에만 `False`로 선언하라"는 규칙이 존재하는 이유입니다 — grep은 거짓말을 했습니다.
- **cursor-native / streaming + provisioning.** cursor는 `lazy_chat` 수정 전까지 아예 프로비저닝할 수 없었습니다(`external_session_id`가 시작 시점이 아니라 첫 메시지에 의해 생성되므로 턴 전에 이를 기준으로 게이팅하면 교착 상태가 발생함). 실행 가능해진 후 0 델타가 관찰됨 → `streaming=False`.
- **qwen-native / streaming.** 0 델타가 관찰됨 → `streaming=False`.

매번 동일한 패턴이었습니다: 벤치가 불일치를 감지하고, 라이브 프로브가 어느 쪽이 틀렸는지 정확히 짚어내며, 벤치를 맞춰주도록 억지로 손보는 대신 기능 모델이 수정됩니다.

## 미결 항목

- **선언적 네이티브 도구 릴레이 메커니즘** — 하네스 기능 모델을 확장하여 생성된 MCP, 네이티브 등록, 릴레이 없음을 구분합니다. 벤치의 임시 `_NATIVE_OMNIGENT_MCP_HARNESSES` 목록 대신 해당 선언에서 Omnigent MCP 프로브의 적용 가능성을 파생합니다.
- **레지스트리 기반 네이티브 에이전트 시딩** — 하드코딩된 서버 시딩 목록을 레지스트리 순회로 대체하여 커뮤니티 네이티브 하네스가 플러그인 설치 후 종단 간으로 동작하도록 합니다.
- **하네스별 네이티브 프로비저닝** — 일부 벤더는 벤치가 의도적으로 생성할 수 없는 로그인이나 제공자 구성을 요구합니다. 깔끔한 건너뛰기를 유지하면서 가능한 범위에서 진단을 개선합니다.
- **추가 차원** — steering, live queue, resume, images, compaction.
