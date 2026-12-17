# 하네스 테스트 벤치

하네스 동작을 프로브(probe)하고 관측된 판정 결과를 기능 모델과 대조하여 드리프트(drift)를 드러내는 플러그형 적합성 스위트(conformance suite)입니다. 설계 및 배경 설명: [`docs/harness-bench-design.md`](../../docs/harness-bench-design.md).

사용자 워크플로 수용 기준(acceptance)에 대해서는 feature map의 [하네스 체크리스트](../../feature-map/harness-acceptance.md)를 사용하십시오. 이 체크리스트는 이러한 프로브를 SDK/네이티브 여정에 매핑하고, 더 좁은 범위의 커버리지와 누락된 검사를 식별하며, 특정 하네스/실행의 결과와 가용 커버리지를 구분합니다.

## 실행하기

```bash
# List official harnesses (name, resolved transport, model).
python -m tests.harness_bench --list

# Force the declared-only matrix: no turns and no credentials required.
python -m tests.harness_bench --no-live

# Probe one harness. Credentials are resolved like `omni run`.
python -m tests.harness_bench --harness codex

# Run only Reasoning (plus its automatic Basic turn prerequisite).
python -m tests.harness_bench --harness codex --dimension reasoning

# Pin one harness to an exact model for this run.
python -m tests.harness_bench --harness codex=system.ai.gpt-5-6-sol

# Mix custom and default models in a multi-harness run.
python -m tests.harness_bench \
  --harness codex=system.ai.gpt-5-6-sol \
  --harness claude-sdk

# Override the configured/ambient Databricks profile.
python -m tests.harness_bench --harness codex --profile my-profile

# Probe several harnesses concurrently with the live table.
python -m tests.harness_bench --jobs 4 --rich
```

`--live` 또는 `--no-live`가 없으면 CLI는 게이트웨이 자격 증명을 해석할 수 있을 때 라이브로 실행하고, 그렇지 않으면 오프라인에서 선언된 매트릭스를 렌더링합니다. 자격 증명 해석은 `omni run`을 따릅니다. 기존 주변 환경의 `OPENAI_*` 라우팅은 유지되며, 그렇지 않으면 `--profile`이 설정된 프로필을 재정의합니다. 기본적으로 종료 코드 0은 드리프트가 발견되지 않았음을 의미하며, 프로브가 실제로 실행되었음을 의미하지는 않습니다.

### 자동화에서 결과 활용하기

실행을 통과한 검사로 취급하기 전에 관측 결과를 명시적으로 요구하십시오:

```bash
python -m tests.harness_bench --live --require-complete \
  --harness codex --dimension basic_turn,streaming,tool_calling \
  --json --report harness-results.json
```

`--require-complete`는 명시적인 `--live`를 필요로 하며, 선언된 매트릭스로 조용히 폴백하지 않습니다. 누락된 CLI, 시작 실패, 타임아웃, 프로브 예외 및 기타 `SKIPPED`/`UNKNOWN` 결과는 선택된 실행을 미완료(incomplete) 상태로 만듭니다. 해당 없음(non-applicable) 차원은 허용됩니다. 일부 트랜스포트는 모든 차원을 관측할 수 없으므로, 요구하려는 차원만 선택하십시오.

| 종료 코드 | 의미 |
| --- | --- |
| 0 | 드리프트 없음; `--require-complete`와 함께 사용 시 선택된 모든 검사에 확정적인 관측 결과도 있음. |
| 1 | 다른 검사가 미완료이더라도, 관측된 기능 중 하나 이상이 선언과 다름. |
| 2 | 잘못된 설정, 필수 자격 증명 누락, 또는 `--require-complete` 사용 시 미완료 결과. |

리포트에는 드리프트와 별개로 커버리지가 포함됩니다. JSON에는 `complete`와 `has_drift`가 포함되며, 텍스트와 Markdown에는 커버리지 행과 누락된 관측 사유가 포함됩니다. 완료된 실행도 드리프트 때문에 실패할 수 있습니다. 리포트는 전체 스위트가 아니라 선택된 하네스, 모델, 트랜스포트 및 차원을 설명합니다.

이 도구는 동작 적합성 스위트이지 `dev/benchmarks/omnigent/`에 있는 릴리스 지연 시간 벤치마크가 아닙니다. 오프라인 테스트는 결정론적이지만, 라이브 턴은 여전히 모델 동작, 벤더 로그인, CLI 버전 및 타이밍에 의존합니다. 회귀 게이트로 사용하기 전에 이러한 입력을 고정하고 선택한 슬라이스를 반복 실행하십시오. 로컬 mock 프로바이더는 실행 배관(plumbing)을 검증할 뿐 라이브 모델 신뢰성을 검증하지는 않습니다. 이 옵션은 Resolve 게이트나 저장소 전체 게이트를 설치하지 않습니다.

### 플래그

- `--live` / `--no-live` -- 라이브 프로빙 또는 선언 전용 매트릭스를 강제합니다. `--live`는 선택된 모든 하네스가 자체 모델을 인증하는 경우(`agy`, cursor, goose, hermes, kimi, kiro, pi 및 qwen 네이티브)를 제외하면 해석 가능한 게이트웨이 자격 증명을 필요로 하며, 해당 경우에는 벤더 CLI 자체 로그인만으로 충분합니다. 자동 라이브 실행은 여전히 게이트웨이를 기준으로 동작하므로, 자격 증명이 없는 머신에서 기본 실행을 하면 벤더 CLI를 무단으로 시작하는 대신 선언된 매트릭스를 렌더링합니다.
- `--profile NAME` -- 선택적 Databricks 프로필 재정의; 설정이나 주변 환경의 `OPENAI_*`가 이미 자격 증명을 제공하는 경우에는 필요하지 않습니다.
- `--require-complete` -- 선택된 모든 검사에 대해 확정적인 결과를 요구합니다; `--live`와 함께 사용해야 합니다. 위 종료 코드를 참조하십시오.
- `--harness NAME[=MODEL]` -- 하나의 하네스를 프로브하며(반복 가능), 선택적으로 이 실행에 한해 해당 하네스 프로필의 모델을 교체합니다. `NAME`은 공식 이름 또는 `module:attr` / `module.ATTR` 커뮤니티 `BenchProfile`을 허용합니다. `=MODEL`을 생략하면 프로필 기본값이 유지됩니다. 이는 모델 풀 환경 변수를 테스트하는 간단한 대안입니다. 기본값은 모든 공식 하네스입니다.
- `--dimension NAME[,NAME...]` -- 선택된 차원만 실행합니다. 플래그를 반복하거나 쉼표로 구분된 목록을 전달하십시오. 이름은 `--list-dimensions`에 표시되는 식별자를 사용합니다; `basic_turn`은 실행 가능성 사전 조건으로 자동 추가됩니다.
- `--list-dimensions` -- 차원 식별자, 표시 제목 및 우선순위를 나열합니다.
- `--fast` -- SDK 하네스를 기본값인 `full-server` 대신 `sdk-inproc`에서 실행합니다. 이는 서버 시작을 건너뛰지만 정책 ALLOW/ASK/DENY는 관측할 수 없으며 도구/비용 판정은 wrap이 전달하는 범위로 제한됩니다. 네이티브 하네스에는 영향이 없으며 `--transport`와 함께 사용할 수 없습니다.
- `--transport NAME` -- `sdk-inproc`, `full-server` 또는 `native-tui`를 강제하여 하네스 계열 기본값을 재정의합니다.
- `--jobs N` / `-j N` -- 최대 N개의 하네스를 동시에 실행합니다(기본값 1). 단일 하네스 내 프로브는 순차적으로 실행되며 리포트 순서는 안정적으로 유지됩니다.
- `--rich` / `--no-rich` -- 라이브 진행률 테이블을 강제하거나 비활성화합니다. 자동 모드는 TTY에서 Rich를 사용하고 그 외의 경우 일반 줄 단위 출력을 사용합니다.
- `--report PATH` -- 최종 매트릭스를 파일로도 작성합니다. 형식은 `--json` 또는 `--markdown`을 따르며, 그다음 파일명 확장자를 따릅니다.

### 출력 형식

- 기본값: 정렬된 터미널 테이블과 지원되지 않는 모든 셀에 대한 Notes. 파이프로 연결되거나 `--no-color`가 지정되면 색상이 자동으로 비활성화됩니다.
- `--markdown`: 문서 및 풀 리퀘스트용 GitHub 스타일 테이블.
- `--json`: 실행 간 diff 비교 또는 문서 재생성을 위한 기계 판독 가능 출력.

각 행에는 `claude-sdk [full-server]` 또는 `kimi-native [native]`와 같이 실제로 실행한 트랜스포트가 포함됩니다. `--rich` 모드에서는 라이브 테이블이 stderr로 렌더링되며, stdout 리포트는 그리드를 두 번 출력하지 않지만 리디렉션된 출력은 자체 완결성을 유지합니다.

## 트랜스포트 선택

프로필의 `transport`는 하네스 계열 마커입니다. 해석된 드라이버는 다음과 같습니다:

- **SDK 계열:** 기본적으로 `full-server`. 실제 서버와 러너를 통해 실행되며 서버가 디스패치하는 도구와 고정된 ALLOW/ASK/DENY 정책 동작을 관측합니다. `--fast`는 더 저렴한 wrap 직접 호출 방식인 `sdk-inproc` 드라이버를 선택합니다.
- **Native 계열:** `native-tui`. 서버 세션 API를 통해 러너가 소유한 tmux 패인(pane)에서 상주 벤더 CLI를 구동합니다.
- 드라이버가 선택된 하네스를 지원하는 경우 `--transport NAME`이 계열 기본값을 재정의합니다.

## 차원

| 프로브 | 검증 내용 | 우선순위 |
| --- | --- | --- |
| **Basic turn** | 턴이 완료되고 어시스턴트 텍스트를 반환함. | P0 |
| **Fork replay** | 복제된 세션이 소스 히스토리를 복사하고 첫 번째 턴에서 이를 사용할 수 있음. | P1 |
| **Streaming** | 둘 이상의 출력 텍스트 델타가 방출됨; 반복된 단일 델타는 `PARTIAL`. | P0 |
| **Reasoning** | high-effort 턴이 추론 델타를 전달하거나 추론 항목을 저장함; 모델이 여전히 아무것도 방출하지 않을 수 있으므로 관측되지 않으면 `SKIPPED`. | P1 |
| **Tool calling** | 도구 호출이 표출되고 그 결과 이후 턴이 종료됨. | P0 |
| **Omnigent MCP** | 네이티브 하네스가 생성된 `omnigent` MCP 서버를 통해 읽기 전용 `sys_session_list` 릴레이 도구를 호출함. | P1 |
| **Policy DENY** | 도구 호출 정책이 호출을 차단함. | P0 |
| **Policy ALLOW** | 명시적 허용 정책이 연결된 상태에서 도구 호출이 진행됨. | P1 |
| **Policy ASK** | ask 정책이 승인 요청(elicitation)을 발생시킴. | P1 |
| **Model override** | 하네스가 요청된 모델을 수락하고 완료함; 트랜스포트가 이를 전혀 적용하지 않는 경우(`native-tui`) `SKIPPED`. | P0 |
| **Cost tracking** | 완료된 턴이 가격이 책정된 비용을 보고하거나(`SUPPORTED`) 토큰만 보고함(`PARTIAL`). | P1 |
| **Interrupt** | 실행 중인 턴이 인터럽트 후 중단됨. | P0 |

판정 값은 `SUPPORTED` (`✓`), `PARTIAL` (`~`), `UNSUPPORTED` (`✗`), `NOT_APPLICABLE` (`—`), `UNKNOWN` (`?`), `SKIPPED` (`·`), 및 `DRIFT` (`!!`)입니다. 스킵은 벤치가 해당 환경이나 트랜스포트에서 동작을 측정할 수 없었음을 의미하며, 하네스에 해당 기능이 없다고 주장하는 것은 아닙니다.

### 트랜스포트별 커버리지

| 차원 | `full-server` | `native-tui` | `sdk-inproc` (`--fast`) |
| --- | --- | --- | --- |
| Basic turn, Streaming, Reasoning, Model override, Interrupt | 서버 + 러너를 통한 E2E | 서버 + 러너 + 벤더 CLI를 통한 E2E | wrap 경계만 검증 |
| Fork replay | 서버 + 러너를 통한 복제 + 복사된 히스토리 리플레이 | 서버 + 러너 + 벤더 CLI를 통한 복제 + 복사된 히스토리 리플레이 | 관측 불가 |
| Tool calling | 서버가 디스패치하는 빌트인 도구 | 세션 항목으로 미러링되는 벤더 도구 | 요청 레벨 wrap 도구 |
| Omnigent MCP | 해당 없음 | 벤더가 지원할 때 생성되는 `omnigent` MCP 릴레이 | 해당 없음 |
| Policy DENY | 에이전트 스펙의 고정 정책 | 세션 CEL 정책 + 네이티브 정책 훅 | 관측 불가 |
| Policy ALLOW / ASK | 고정 정책; ASK는 승인 요청(elicitation)을 관측하고 해결함 | 임시 세션 CEL 정책; ASK는 승인 요청(elicitation)을 관측하고 해결함 | 관측 불가 |
| Cost tracking | 세션 스냅샷 | 벤더가 사용량을 전달할 때 세션 스냅샷 | 전달될 때 완료된 응답 사용량 |

벤치는 서버 API의 헤드리스 클라이언트입니다. 웹 애플리케이션이 소비하는 계약을 검증하며 브라우저 렌더링은 검증하지 않습니다. UI 표현 테스트는 `tests/e2e_ui/`에 속합니다.

## 구성

| 파일 | 역할 |
| --- | --- |
| `verdict.py` | 판정, 우선순위, 프로브 결과 및 드리프트 대조 |
| `profile.py` | `BenchProfile` 및 프로필 이름 해석 |
| `manifest.py` | 기능 레지스트리와 e2e 프로브 메타데이터에서 파생된 공식 프로필 |
| `transport.py` | 드라이버 프로토콜, 레지스트리 및 트랜스포트 해석 |
| `driver.py` | `SdkInprocDriver`, 공유 `TurnResult` 및 사용량 헬퍼 |
| `full_server.py` | 공유 서버/러너 라이프사이클 및 에이전트/세션 등록 |
| `full_server_driver.py` | Full-server 프로브 구현 및 공유 폴링 |
| `native_tui_driver.py` | 네이티브 벤더 CLI 프로비저닝 및 네이티브 프로브 구현 |
| `session_items.py` | 세션 항목 엔벨로프 형태에 대한 공유 파싱 |
| `runtime_env.py` | 일반 런타임 동작과 공유되는 자격 증명/설정 해석 |
| `probes/` | 차원별 모듈 하나; `ALL_PROBES`가 표시 및 실행 순서를 정의함 |
| `events.py` / `richreport.py` | 구조화된 진행 이벤트 및 선택적 Rich 렌더링 |
| `bench.py` | 오케스트레이션, 동시성, 사전 조건 처리 및 공유 서버 연결 |
| `report.py` | 터미널, Markdown 및 JSON 렌더러 |

재사용 가능한 프로덕션 헬퍼는 벤치에 중복 구현하지 않고 `omnigent.config` 및 기존 런타임 유틸리티 모듈에 위치합니다.

## 벤치 확장하기

### 하네스 추가

- **공식 SDK:** 하네스를 일반 방식대로 등록하십시오. 기본 프로브 메타데이터와 기능이 새 드라이버 없이 매니페스트로 흘러 들어갑니다.
- **Native:** `NATIVE_TUI`로 표시된 모든 하네스는 자동으로 파생됩니다. `native_vendor()`가 기능에서 실행 메타데이터를 파생합니다.
- **커뮤니티:** `BenchProfile`을 제공하고 `--harness mypkg.harness:PROFILE`로 선택하십시오.

커뮤니티 네이티브 하네스는 벤치에서 인식되지만, 서버에는 여전히 시딩된(seeded) 네이티브 UI 에이전트가 필요합니다. 레지스트리 기반 네이티브 에이전트 시딩은 미해결 플랫폼 항목으로 남아 있습니다.

### 차원 추가

`probes/` 아래에 `CapabilityProbe`를 추가하고, `probes/__init__.py:ALL_PROBES`에 등록하며, 드라이버 프로토콜에 시맨틱 메서드를 추가하고, `HarnessCapabilities` 선언을 예상 판정에 매핑하십시오. 선택적 기능 값은 하네스가 명시적으로 선언할 때까지 `UNKNOWN`으로 유지됩니다. 프로브가 하네스에 종속되지 않도록 트랜스포트별 메커니즘은 드라이버 내부에 유지하십시오.

## 현재 한계

- 서버의 네이티브 에이전트 시딩이 하네스 레지스트리에 의해 구동되지 않고 여전히 하드코딩되어 있어, 커뮤니티 네이티브의 E2E 실행이 제한됩니다.
- 일부 네이티브 하네스는 벤치가 프로비저닝할 수 없는 벤더 로그인/프로바이더 설정을 필요로 하므로 깔끔하게 스킵됩니다.
- 스티어링(steering), 라이브 큐, 재개(resume), 이미지 및 컴팩션(compaction)에는 아직 프로브가 없습니다.
