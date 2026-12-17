# Omnigent를 위한 통합 분산 추적

**상태:** 제안됨 (Proposed)
**범위:** 모든 전송 경계에서 실제 W3C trace-context 전파와 함께 공식 OpenTelemetry 클라이언트를 사용하여, Omnigent의 분산 컴포넌트 간에 흐르는 모든 데이터에 대한 엔드투엔드 가시성 확보.

---

## 1. 동기

Omnigent는 분산 다중 프로세스 시스템(호스트 데몬, 러너/하네스, 서버, 클라이언트, 데이터베이스)입니다. 상당 부분이 바이브 코딩(vibe-coded)으로 작성되어 명확한 멘탈 모델이 부족하므로 안정성과 신뢰성 작업이 어렵습니다. 정적 분석만으로는 불충분함이 드러났으며, 모든 RPC, 메시지 및 프로세스 간 호출을 추적하여 **실제 사용(real usage)**으로부터 신호를 통합하고자 합니다.

현재 MLflow Tracing + OpenTelemetry 기반의 부분적인 텔레메트리 계층(`omnigent/runtime/telemetry.py`)이 존재하지만 다음과 같은 한계가 있습니다.

- 추적 컨텍스트가 **네트워크를 통해 전파되지 않습니다**. 대신 에이전트 턴 경로의 각 계층이 공유된 `response_id`로부터 동일한 W3C trace ID를 독립적으로 파생시킵니다(`telemetry.py:307`, `:340`). 우아하지만 `response_id`를 전달하는 경계만 포괄합니다.
- `response_id`가 **없는** 모든 것은 보이지 않는 상태(dark)입니다: 호스트 데몬 제어 프레임, 클라이언트 REST/SSE 제어 트래픽, 세션 목록 업데이트, 네이티브 정책 HTTP 훅, 그리고 모든 데이터베이스 쿼리가 여기에 해당합니다.
- `HTTPXClientInstrumentor`는 선언된 의존성이지만 **연결되어 있지 않습니다**.
- `FastAPIInstrumentor`는 기본값이 꺼짐으로 게이팅되어 있습니다.
- `get_traceparent_env()`(유일한 실제 OTel 하위 프로세스 전파 헬퍼)는 호출 지점이 전혀 없는 **죽은 코드(dead code)**입니다.
- SQLAlchemy 계측이 없습니다.

이 설계는 "어디서나 동일한 ID를 파생"하는 관례를 **표준 OpenTelemetry 컨텍스트 전파**로 대체합니다: 모든 송신 지점에서 W3C `traceparent`를 주입(inject)하고 모든 수신 지점에서 추출(extract)합니다. 결정적 `response_id → trace_id` 파생은 운영자가 응답 ID로 추적을 계속 조회할 수 있도록 **루트 trace-ID 시드(root trace-ID seed)**로서만 유지하지만, 경계 간 연속성은 실제 전파에서 나옵니다.

---

## 2. 목표 / 비목표

### 목표

- 하나의 `trace_id`가 **모든** 컴포넌트 간 경계를 넘어 처음부터 끝까지 흐르므로, 단일 사용자 작업이 자신이 거친 모든 컴포넌트를 아우르는 하나의 연결된 추적으로 렌더링됩니다.
- **공식 `opentelemetry-*` 클라이언트**와 W3C Trace Context 표준만 사용합니다. 자체 제작 전파 방식은 사용하지 않습니다.
- 개발 및 테스트를 위해 **로컬에서 실행 가능한** 추적 백엔드를 사용하며, 표준 OTLP 환경 변수를 통해 프로덕션 백엔드로 교체할 수 있습니다.
- 모든 경계 스팬은 방향, 메시지/작업 유형, 크기, 지연 시간, 상태, 그리고(플래그 뒤에서) 페이로드 내용을 기록합니다.

### 비목표

- 에이전트 동작에 대한 품질/평가(eval) 채점(OTel은 정확성이 아니라 구조를 캡처합니다).
- 영구 대화/이벤트 스토어 대체. 트랜스크립트 재구성을 위한 영구 추가 전용(append-only) 이벤트 로그는 상호 보완적이며 별도로 추적됩니다(§9 참조).
- 로그 집계 재설계. 로그에 `trace_id`/`span_id`가 포함되도록 Python `logging`을 OTel에 연결하기는 하지만(`telemetry.py`에 이미 구현됨), 로깅 파이프라인 자체는 범위 밖입니다.

---

## 3. 선택한 백엔드: Jaeger all-in-one (로컬), 어디서나 OTLP

**기본 로컬/테스트 백엔드: Jaeger `all-in-one`.**

근거:

- **단일 컨테이너, 제로 설정.** 하나의 이미지가 수집기, 스토리지(인메모리), 쿼리 UI를 모두 실행합니다.
- 표준 포트 — gRPC `4317` 및 HTTP `4318` — 에서의 **네이티브 OTLP 수집**을 지원하므로 애플리케이션은 순수하게 표준 `OTEL_EXPORTER_OTLP_*` 환경 변수만으로 구성되며 코드에 Jaeger 전용 항목이 전혀 들어가지 않습니다.
- 서비스 의존성 그래프와 스팬 워터폴 뷰를 갖춘 `:16686`의 **내장 추적 UI**는 추적이 실제로 daemon → server → runner → harness를 아우르는지 검증하는 데 이상적입니다.
- **일회성(Disposable).** 인메모리 스토리지는 재시작할 때마다 새롭고 깨끗한 상태를 의미하며, 이는 로컬 반복 개발과 통합 테스트가 정확히 원하는 바입니다.

```bash
# Local backend for dev + tests
docker run --rm --name jaeger \
  -p 16686:16686 \   # Jaeger UI
  -p 4317:4317 \     # OTLP gRPC
  -p 4318:4318 \     # OTLP HTTP
  jaegertracing/all-in-one:latest
# Trace UI: http://localhost:16686
```

**프로덕션 / 대규모 환경(추후):** 동일한 OTLP 내보내기(export)가 통합 스택을 위해 Loki(로그) 및 Prometheus(메트릭)와 함께 **Grafana Tempo**(추적)를 가리키거나 OTLP 호환 벤더를 가리킵니다. OTLP로 표준화하므로 백엔드를 교체할 때 **애플리케이션 코드 변경이 필요 없으며** `OTEL_EXPORTER_OTLP_ENDPOINT`만 바꾸면 됩니다.

> 로컬 사례에서 고려했으나 선택하지 않은 백엔드와 그 이유: Grafana Tempo + Grafana(노트북용으로는 움직이는 부품이 너무 많음), Arize Phoenix / Langfuse / MLflow(일반 분산 시스템 추적이 아니라 LLM 평가 지향), SaaS(Datadog/Honeycomb; 로컬이 아님). Jaeger all-in-one은 실제 워터폴 UI를 제공하는 가장 단순한 선택입니다.

---

## 4. 공식 OpenTelemetry 클라이언트

모든 계측은 업스트림 OpenTelemetry 패키지를 사용하며 맞춤형 전파 코드를 작성하지 않습니다.

| 패키지 | 목적 | 저장소 내 상태 |
|---|---|---|
| `opentelemetry-sdk` | TracerProvider, 스팬 프로세서, 리소스 | 전이적 의존성 (존재함) |
| `opentelemetry-exporter-otlp-proto-grpc` | OTLP/gRPC 스팬+메트릭+로그 내보내기 | 선언됨 |
| `opentelemetry-exporter-otlp-proto-http` | OTLP/HTTP 내보내기 (대체 프로토콜) | 선언됨 |
| `opentelemetry-instrumentation-fastapi` | 서버 측 HTTP 스팬 + `traceparent` 추출 | 선언됨, 꺼짐으로 게이팅 |
| `opentelemetry-instrumentation-httpx` | 클라이언트 측 HTTP 스팬 + `traceparent` 주입 | **선언됨, 연결되지 않음** |
| `opentelemetry-instrumentation-sqlalchemy` | DB 쿼리 스팬 | **누락됨 — 추가 필요** |
| `opentelemetry-distro` | `opentelemetry-instrument` 제로 코드 에이전트 (개발 프로브 전용) | 선언됨 |

비-HTTP 경계의 전파에는 공식 API를 직접 사용합니다.

- 기본 전역 `TraceContextTextMapPropagator`(W3C `traceparent`/`tracestate`)와 함께 `opentelemetry.propagate`(`inject` / `extract`) 사용.
- 자동 계측이 볼 수 없는 병목 지점(웹소켓 메시지 프레임)의 수동 스팬을 위한 `opentelemetry.trace` 사용.
- 추출된 원격 컨텍스트를 수신 측의 활성 컨텍스트로 만들기 위한 `opentelemetry.context` `attach` / `detach` 사용.

> 전역 전파자(propagator)는 기본적으로 W3C Trace Context입니다. 이 설계는 해당 기본값에 의존하며 맞춤형 전파자를 등록하지 않습니다.

---

## 5. 전파 모델

### 5.1 원칙

데이터가 프로세스나 네트워크 경계를 넘는 **모든** 경계에서 다음을 수행합니다.

1. 송신 측에서 현재 추적 컨텍스트를 아웃바운드 캐리어(carrier)에 **주입(Inject)**합니다.
2. 수신 측에서 이를 **추출(Extract)**하고 `attach`하여, 거기서 생성되는 스팬이 호출자의 추적 아래에 중첩되도록 합니다.

캐리어는 전송 방식에 따라 다르지만 API는 일관됩니다(`inject(carrier)` / `extract(carrier)`).

### 5.2 루트 trace-ID 시드 (유지)

`response_id`를 소유하는 요청 루트의 경우, 운영자가 조회 테이블 없이도 응답 ID에서 해당 추적으로 바로 이동할 수 있도록 **루트 스팬의** trace ID는 여전히 응답 ID로부터 결정적으로 시딩됩니다(`trace_id_from_response_id`, `telemetry.py:271`). 이는 순전히 루트 ID 관례이며, **모든 하위 연속성은 재파생이 아니라 W3C 전파에서 나옵니다**. `response_id`가 없는 경계(호스트 제어 프레임, 세션 목록 업데이트)는 단순히 일반 생성된 trace ID를 받아 이를 전파합니다.

### 5.3 다섯 가지 전송 기법

| 전송 방식 | 기법 | 캐리어 |
|---|---|---|
| HTTP (REST, SSE 핸드셰이크, 정책 훅) | 자동: FastAPI extract + HTTPX inject | HTTP 헤더 |
| WS 역방향 터널 (runner ↔ server) | 자동 — 헤더가 있는 그대로 전달됨(`transport.py:149`); HTTPX/FastAPI가 처리 | `request` 프레임에 터널링된 HTTP 헤더 |
| WS 제어 프레임 (호스트 터널, session-updates) | JSON 엔벨로프에 **수동** `inject`/`extract` | 프레임의 새 `traceparent` 필드 |
| 하위 프로세스 (UDS를 통한 하네스/실행기) | 터널링된 HTTP 헤더를 통해 자동; 선택적으로 `get_traceparent_env()` 부활 | HTTP 헤더 / 환경 변수 |
| 데이터베이스 (SQLAlchemy) | 자동: `SQLAlchemyInstrumentor` (싱크이므로 전파 불필요) | 해당 없음 (n/a) |

---

## 6. 경계별 계측 사양

요청에 명시된 컴포넌트: **Host Daemon, Runners (Harnesses), Web UI, TUI, Server, Policy Server, Server database.** 아래 병목 지점(choke point)은 코드베이스 맵에서 가져온 것입니다.

### 6.1 Web UI ↔ Server

- **REST 명령** (`POST /v1/sessions/{id}/events`, 세션 CRUD, `/v1/me`, `/v1/info`): 서버 측 `FastAPIInstrumentor`가 들어오는 `traceparent`를 추출합니다. 브라우저 `fetch`는 OTel 웹 SDK를 통해 이를 설정합니다(또는 최소한 서버가 루트를 시작하고 응답이 클라이언트 측 상관을 위해 trace ID를 다시 전달합니다).
- **SSE 채팅 스트림** (`GET /v1/sessions/{id}/stream`): HTTP 핸드셰이크는 FastAPI가 추적합니다. 클라이언트가 UI 블록을 추적과 연결할 수 있도록 `_format_sse`(`sessions.py:1754`)에서 스트리밍되는 각 이벤트에 활성 `trace_id`가 주석으로 추가됩니다.
- **브라우저 기원 전파 (구현됨):** `web/src/lib/telemetry.ts`(`initBrowserTelemetry`, `main.tsx`에서 가장 먼저 호출됨)가 OpenTelemetry **웹 SDK**를 초기화하고 `@opentelemetry/instrumentation-fetch` 및 `-xml-http-request`를 등록하여 모든 `fetch`/SSE 호출이 브라우저를 루트로 하는 `traceparent`를 전달하도록 합니다. 따라서 추적은 서버가 아니라 브라우저에서 사용자의 클릭으로 시작됩니다. 이는 **구성에 의한 옵트인(opt-in)** 방식이며, `VITE_OTEL_EXPORTER_OTLP_ENDPOINT`가 설정된 경우에만 활성화되고(서버의 "백엔드가 구성될 때 켜짐" 규칙과 동일), 그렇지 않으면 오버헤드가 0인 no-op입니다. 브라우저는 OTLP/HTTP를 통해 `${endpoint}/v1/traces`로 내보냅니다. 서비스 이름은 `omni-web`(`VITE_OTEL_SERVICE_NAME`으로 재정의 가능)입니다. **CORS:** Omnigent는 동일 오리진(same-origin) 배포 — 서버가 단일 오리진에서 SPA와 API를 모두 제공(개발 환경에서는 vite가 프록시)하며 **`CORSMiddleware`가 없음** — 이므로 서버 변경 없이도 `traceparent`가 동일 오리진 API 호출로 전파됩니다. `propagateTraceHeaderCorsUrls`는 앱 자체의 오리진으로 범위가 제한되어 있어 헤더가 명시적으로 부착되되 관련 없는 서드파티 요청으로 절대 유출되지 않습니다. 향후 CORS를 추가하는 교차 오리진/임베디드 배포에서는 허용되는 요청 헤더에 `traceparent`/`tracestate`를 추가해야 합니다.
- **Session-updates WebSocket** (`/v1/sessions/updates`): **수동**. 송신 시 `_send(frame)`(`sessions.py:14076`)에서 주입하고, 수신 시 `_reader()` 루프(`sessions.py:14117`)에서 추출합니다. 엔벨로프에 `traceparent` 필드를 추가합니다(`{"type": "...", "traceparent": "..."}`).
- **Terminal-attach WebSocket**: 핸들러 `terminal_attach.py:130`에서 추출하고, `_shuttle_ws_frames`(`terminal_attach.py:324`)에서 주입합니다.

### 6.2 TUI ↔ Server

- `OmnigentClient`의 단일 `httpx.AsyncClient`(`_client.py:89`)를 통한 REST + SSE. `HTTPXClientInstrumentor`를 연결하면 모든 아웃바운드 호출에 자동으로 `traceparent`가 주입됩니다 — 한 줄로 전체 TUI 경계를 포괄합니다.

### 6.3 Runners (Harnesses) ↔ Server

- **WS 역방향 터널** (서버 `runner_tunnel.py:146`; 클라이언트 `ws_tunnel/serve.py:230`). 터널은 **HTTP 헤더를 있는 그대로 전달**하므로(`transport.py:149`), 서버의 아웃바운드 httpx 호출이 주입된 `traceparent`를 전달하고 서버 앱과 러너 ASGI 앱 **모두**가 FastAPI 계측되면 **엔벨로프 변경 없이** 추적이 터널을 통과합니다. 서버(`app.py:1254`)뿐만 아니라 러너 앱에서도 `instrument_fastapi_app`이 실행되는지 확인해야 합니다.
- **하네스/실행기 하위 프로세스** (Unix 소켓 위 HTTP, `process_manager.py:966`): 동일한 터널링된 헤더 전파로 포괄됩니다. 기존 `trace_context_for_response`(`_executor_adapter.py:398`)는 폴백으로 유지됩니다. HTTP 전파가 작동하면 `get_traceparent_env()`(`telemetry.py:426`)를 되살리는 것은 선택 사항입니다.

### 6.4 Host Daemon ↔ Server

- **WS, JSON 제어 프레임** (`host/frames.py`), HTTP가 *아님* — 자동 계측은 이를 볼 수 없습니다. **수동**: 프레임 엔벨로프에 `traceparent` 필드를 추가하고, 송신 시 `_serve_frames`(`connect.py:1432`)에서 주입하며 수신 시 `_receive_loop`(`host_tunnel.py:312`)에서 추출하여 `HostFrameKind`(`host.launch_runner`, `host.stop_runner`, `host.runner_exited`, fs ops)마다 스팬을 시작합니다. 기존 요청별 `request_id`는 스팬 속성이 됩니다.
- **Host → Runner 생성(spawn)**: 생성 시 환경 변수를 통한 단방향 전달(`connect.py:391`). 생성 시점에 스팬이 활성 상태인 **경우에만** 생성 환경 변수 허용 목록(`connect.py:313`)에 `TRACEPARENT`를 추가합니다. 그렇지 않으면 러너가 자체 추적을 루트로 시작합니다(실행은 사용자 요청의 일부가 아니라 데몬 제어 작업임).

### 6.5 Policy "Server"

- **별도의 정책 프로세스는 존재하지 않습니다.** 기본 적용(enforcement)은 인프로세스 Python 호출(`policies/engine.py:42`)이므로 → 각 평가를 decision/reason 속성과 함께 `policy.evaluate` 스팬으로 감쌉니다.
- **네이티브 하네스 HTTP 훅** (`POST /v1/sessions/{id}/policies/evaluate`, `sessions.py:15438`; 클라이언트 `native_policy_hook.py`): FastAPI extract + HTTPX inject가 모두 연결되면 별도 작업 없이 포괄됩니다.

### 6.6 Server ↔ Database

- **동기 SQLAlchemy** (sqlite / psycopg, `asyncio.to_thread`로 감싸짐); 엔진은 `db/utils.py`(`get_or_create_engine`, `:292`; `_create_engine`, `:198`)에서 생성됩니다.
- `opentelemetry-instrumentation-sqlalchemy`를 추가하고 `db/utils.py`에서 각 엔진 생성 시 `SQLAlchemyInstrumentor().instrument(engine=engine)`를 호출합니다. 모든 쿼리가 활성 요청 추적 아래의 자식 스팬이 됩니다.

---

## 7. SDK / 프로바이더 설정

기존 `omnigent/runtime/telemetry.py`의 `init()`를 기반으로 구축합니다. 이 함수는 이미 MLflow와 raw OTel 간에 공유되는 **통합 전역 `TracerProvider`**(`MLFLOW_USE_DEFAULT_TRACER_PROVIDER=false`)를 설정하고 `OTEL_EXPORTER_OTLP_ENDPOINT`가 설정되면 OTLP 내보내기를 켭니다. 변경 사항:

1. `init()`에서 **누락된 계측기 연결** (멱등, 가드 적용):
   - `HTTPXClientInstrumentor().instrument()`
   - 각 엔진 생성 지점에서 `SQLAlchemyInstrumentor().instrument(engine=...)`
2. 서버 및 러너 앱 모두에 대해 **`FastAPIInstrumentor`를 기본 활성화** (현재 `OMNIGENT_OTEL_FASTAPI_INSTRUMENTATION` 뒤로 게이팅됨; `telemetry.py:135`의 원격 부모 스팬 패치가 이미 MLflow의 raw-span 엣지 케이스를 처리함).
3. Jaeger에 `omni-host`, `omni-server`, `omni-runner`, `omni-harness`, `omni-tui`처럼 구분된 서비스가 표시되도록 `OTEL_SERVICE_NAME`(또는 `init()`에서 설정한 리소스 속성)을 통해 **컴포넌트별 `service.name`** 지정. 이것이 서비스 의존성 그래프를 읽기 쉽게 만듭니다.
4. 두 제어 프레임 웹소켓을 위한 **수동 전파 헬퍼** (`opentelemetry.propagate` 위의 얇은 래퍼, `telemetry.py`에 함께 배치):
   - `inject_into_frame(frame: dict) -> dict`
   - `extract_from_frame(frame: dict) -> Context`

`init()`는 이미 모든 프로세스 진입점(`cli.py:3079`, `runner/_entry.py:889`, `harnesses/_runner.py:364`)에서 실행되므로 모든 프로세스가 일관되게 프로바이더를 얻습니다 — 단일 프로세스만 감싸고 이 프로그래밍 방식 설정과 충돌하는 `opentelemetry-instrument` 래퍼에 의존하지 않습니다(일회성 로컬 프로빙 전용으로 예약).

---

## 8. 구성

모든 항목이 표준 OpenTelemetry 환경 변수이며, 코드에 백엔드 전용 설정은 없습니다.

| 변수 | 개발용 값 | 효과 |
|---|---|---|
| `OMNIGENT_TELEMETRY_ENABLED` | `true` | **마스터 옵트인; 기본값은 꺼짐.** 설정되지 않았거나 false이면 `init()`는 no-op이며 어떠한 계측기도 설치되지 않음 — 텔레메트리 비용 0. 아래 행들이 효과를 발휘하려면 필수임. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://localhost:4317` | 옵트인된 상태에서 OTLP 내보내기를 활성화하고 수집기를 선택함 |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | `grpc` (기본값) | `grpc` 또는 `http/protobuf` |
| `OTEL_SERVICE_NAME` | 컴포넌트별 지정 | Jaeger 내 서비스 식별자 |
| `OTEL_TRACES_SAMPLER` | `parentbased_always_on` (개발) | 로컬에서는 항상 샘플링; 프로덕션에서는 비율 기반 |
| `OMNIGENT_OTEL_FASTAPI_INSTRUMENTATION` | `true` | 서버/러너 HTTP 스팬 + 추출 |
| `OMNIGENT_OTEL_CAPTURE_CONTENT` | `true` (개발 전용) | 스팬에 페이로드 포함; **프로덕션에서는 꺼짐** (PII) |

텔레메트리는 **옵트인(opt-in)** 방식입니다: `OMNIGENT_TELEMETRY_ENABLED`가 참값이 아니면 아무것도 계측되지 않고 스팬도 생성되지 않으므로, 기본 설치에는 요청하지 않은 텔레메트리 부담이 전혀 지워지지 않습니다. 먼저 옵트인한 다음 `OTEL_EXPORTER_OTLP_ENDPOINT`를 백엔드로 지정하십시오.

**세션 상관관계 (`session.id`).** 세션에서 비롯된 모든 스팬에는 `session.id` 속성 아래에 Omnigent 세션(대화) ID(`conv_…`)가 태그로 지정됩니다: FastAPI 서버 스팬(`/sessions/<conv_…>/` 요청 경로에서 파싱됨 — 서버와 러너 **모두**의 REST/SSE를 포괄), 에이전트/LLM/도구/정책 스팬(러너의 `TracingContext`에서), 인프로세스 `policy.evaluate` 스팬, 그리고 `terminal.attach`가 이에 해당합니다. 이것이 중요한 이유는 에이전트 턴이 **자체** 추적(response-id 시딩 루트)을 시작할 수 있고 응답 경로(JSONL 포워더 → SSE)가 **요청과 분리(decoupled)**되어 있어 거기에는 공유 요청 컨텍스트가 없기 때문입니다. 따라서 `session.id`는 **교차 추적 그룹화 키(cross-trace grouping key)** 역할을 합니다: 이를 통해 백엔드는 스팬들이 동일한 `trace_id`를 공유하지 않는 경우에도 세션의 모든 스팬을 한데 모을 수 있으며, 이는 분리된 경계 너머에서 순수 W3C 전파만으로는 할 수 없는 일입니다. 호스트 제어 평면 프레임은 설계상 세션 ID를 전달하지 않으며(데몬 제어 작업은 사용자 요청의 일부가 아님) 부모 스팬으로의 추적 전파에 의존합니다.

---

## 9. 페이로드 캡처: 메타데이터는 항상, 본문은 요청 시에만

기본적으로 스팬은 메시지의 **형태와 메타데이터**(라우트, 메서드, 상태, 지연 시간, 프레임 *종류*, 정책 *결정*)만 기록하고 **본문은 기록하지 않습니다**. 이는 올바른 기본값입니다: 본문에는 PII/시크릿이 포함될 수 있고, 추적 백엔드는 페이로드 저장소가 아니며, HTTP/WS 자동 계측기도 본문을 절대 기록하지 않습니다.

운영자가 서비스 간에 흐르는 실제 내용을 확인해야 할 때는 `OMNIGENT_OTEL_CAPTURE_CONTENT=true`를 설정하십시오. 이는 Omnigent가 제어하는 경계에 `should_capture_content()`(이전에는 휴면 상태이던 플래그)를 연결합니다.

- **호스트 터널 프레임** — 컨슈머 스팬(`consume_frame_span`)의 인바운드 및 `encode_host_frame`의 아웃바운드에서 `omnigent.message.payload`로 기록됩니다.
- **Session-updates WS 프레임** — `_send`의 아웃바운드 및 `watch` 컨슈머 스팬의 인바운드에서 기록됩니다.
- **정책 평가** — 평가 대상 콘텐츠가 `policy.evaluate` 스팬에 `policy.content`로 기록됩니다.

캡처된 모든 본문은 **마스킹(redacted)**되고(`_redact_payload`: `token`/`secret`/`password`/`authorization`/`credential`/`api_key`와 일치하는 키는 `[redacted]`가 되며, `traceparent`/`tracestate`는 제거됨) `_CONTENT_MAX_LEN`(4096자)으로 **길이가 제한**됩니다. 실제 동작 검증 결과: `host.stat` 프레임 스팬은 전체 결과 본문을 전달하고 `policy.evaluate`는 평가된 프롬프트를 전달하며, 프레임의 `binding_token`은 마스킹되었습니다.

**전송 계층에서 의도적으로 캡처하지 않는 항목:** 서버 ↔ 러너 ↔ 하네스 간의 raw HTTP 요청/응답 본문과 SSE 이벤트 프레임. 계측 훅에서 이를 읽으면 스트림을 소비해 버려 SSE(라이브 채팅 전송 수단)가 깨지게 되며, 해당 에이전트 턴 콘텐츠는 추적 계층이 아니라 아래의 **채팅 로그 / 영구 이벤트 로그** 영역에 해당합니다.

### 두 개의 계층: 스팬 대 영구 이벤트 로그

스팬은 샘플링되고 보존 기간이 제한되므로 "한 요청 따라가기"에는 훌륭하지만 기록 시스템(system-of-record)으로는 부적합합니다. 트랜스크립트 재구성, 포크/재개, 로컬 대 서버 불일치 같은 질문에는 **완전하고, 순서가 보장되며, 영구적인** 기록이 필요합니다. 이는 **동일한 병목 지점**(SSE 프레임 빌더, 두 제어 프레임 웹소켓)에서 `(session_id, response_id|trace_id, seq, direction)`으로 키가 지정되고 전체 페이로드를 담는 추가 전용(append-only) 이벤트 로그에 기록됩니다. 이 설계는 **추적 계층**을 다루며, 영구 이벤트 로그는 상호 보완적이고 별도로 추적되지만 계측 지점이 공유되므로 둘을 함께 추가할 수 있습니다.

---

## 10. 테스트 및 검증

### 10.1 로컬 루프

1. Jaeger all-in-one을 시작합니다(§3).
2. `export OMNIGENT_TELEMETRY_ENABLED=true` (마스터 옵트인), 이어서 `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317`, `OMNIGENT_OTEL_FASTAPI_INSTRUMENTATION=true`, `OMNIGENT_OTEL_CAPTURE_CONTENT=true`를 설정합니다.
3. 서버 + 호스트 데몬을 시작하고 TUI에서 턴을 하나 실행합니다.
4. `http://localhost:16686`을 열고 서비스 `omni-tui`를 선택한 뒤 추적을 엽니다.

### 10.2 수용 기준

- 단일 TUI 턴이 하나의 `trace_id` 아래에서 `omni-tui → omni-server → omni-runner → omni-harness` 서비스들과 자식 DB 스팬들을 아우르는 **하나의 추적**을 생성합니다.
- `host.launch_runner` 제어 프레임이 트리거한 서버 스팬에 연결된 `omni-host` 스팬을 생성합니다(수동 프레임 전파 검증).
- 네이티브 하네스 정책 검사가 해당 턴 아래의 `omni-server` 자식 스팬으로 나타납니다.
- 루트 스팬의 trace ID가 `trace_id_from_response_id(response_id)`와 같습니다.

### 10.3 자동화된 테스트

통합 테스트(기존 텔레메트리 스위트 확장)는 **인메모리 스팬 내보내기(in-memory span exporter)**(`InMemorySpanExporter`)를 구성하고 로컬 server+runner에 대해 하나의 엔드투엔드 턴을 구동한 뒤 다음을 단언(assert)합니다: (a) 모든 스팬이 하나의 `trace_id`를 공유함, (b) 예상된 서비스 이름과 스팬 종류가 존재함, (c) 부모/자식 링크가 각 경계를 가로지름(고립된 로컬 루트 없음). CI에서는 Jaeger가 필요하지 않으며, 인메모리 내보내기가 공식 OTel 테스트 하네스입니다.

### 10.4 검증 결과 (로컬 Jaeger, 실제 턴)

로컬 Jaeger all-in-one에 대해 헤드리스 턴(`omnigent run --harness claude-sdk -p "…"`)을 실행한 결과 예상대로 연결된 추적이 생성되었습니다.

- **에이전트 턴 — 하나의 추적, 세 프로세스에 걸친 54개 스팬**(`service.name` ∈ {`omni-server`, `omni-runner`, `omni-harness`}): 서버의 FastAPI + httpx 스팬, 터널로 전달된 러너 스팬, 하네스 턴 이벤트 스팬이 모두 하나의 `trace_id`를 공유합니다. 서버 → 러너(WS 터널, 있는 그대로 전달되는 헤더) → 하네스(UDS) 경계에 걸친 httpx-inject → FastAPI-extract 전파를 확인합니다. 서버의 `policy.evaluate` 스팬과 네이티브 정책 HTTP 훅이 인라인으로 나타납니다.
- **호스트 제어 평면 — `omni-host` + `omni-server`에 걸친 하나의 추적**: 데몬의 `host.launch_runner` / `host.stat` 컨슈머 스팬이 서버의 `POST /v1/hosts/{host_id}/runners` 요청 아래에 중첩됩니다 — 실제 데몬과의 수동 JSON 프레임 `traceparent` 전파(§6.4)를 확인합니다.
- **컴포넌트별 `service.name`**이 백엔드에서 네 프로세스 모두를 구분합니다.

브라우저 전파(§6.1)는 `web/src/lib/telemetry.test.ts`와 프로덕션 빌드로 검증되며, 이 전파가 의존하는 서버 측 추출은 위의 라이브 턴에서 검증됩니다.

---

## 11. 롤아웃 단계

**1단계 — 자동 계측 + 척추(spine) (저위험; 7개 경계 중 ~5개):** `HTTPXClientInstrumentor` 연결; 서버 **및** 러너 앱 모두에서 FastAPI 계측 기본 활성화; `SQLAlchemyInstrumentor` 추가. Web UI, TUI, Runner↔Server, 정책 훅, DB를 포괄합니다. 로컬 Jaeger로 검증합니다.

**2단계 — 제어 프레임 웹소켓 (수동):** 호스트 터널 및 session-updates 프레임 엔벨로프에 `traceparent` 추가; 매핑된 병목 지점에서 주입/추출; 프레임 종류별 스팬 생성. Host Daemon ↔ Server 및 실시간 세션 목록 업데이트를 포괄합니다.

**3단계 — 영구 이벤트 로그:** 공유 병목 지점에 추가 전용 기록 이벤트 로그(event-of-record) 구축; 트랜스크립트 재구성, 포크 및 재개를 위한 재생/비교(replay/diff) 도구 제공.

---

## 12. 위험 및 미해결 질문

- **MLflow raw-span 처리.** `_patch_mlflow_otel_remote_parent_spans` 패치(`telemetry.py:135`)는 원격 부모를 가진 자동 계측 서버 스팬에 필요합니다. 1단계에서는 FastAPI 계측이 기본 활성화되었을 때도 이 패치가 유효한지 확인해야 합니다.
- **러너 앱 계측.** 서버뿐만 아니라 러너의 ASGI 앱도 FastAPI 계측이 적용되었는지 확인해야 합니다(`app.py:1254`). 터널을 가로지르는 있는 그대로의(verbatim) 헤더 전파가 이에 의존합니다.
- **사용자 지정 전송 클라이언트 공백 (해결됨).** 프로세스 전역 `HTTPXClientInstrumentor`는 httpx의 *표준* 전송 계층만 패치합니다. server→runner 클라이언트는 사용자 지정 `WSTunnelTransport`(`runner/routing.py:_client_for_runner`) 위에 구축되어 있어 전역 훅에 보이지 않았습니다: 포워드가 `traceparent`를 주입하지 않아 이 홉이 동기 RPC임에도 러너가 *연결이 끊어진* 추적을 루트로 시작했습니다. 캐시된 해당 클라이언트 인스턴스를 `telemetry.instrument_httpx_client`로 직접 계측하여 server→runner 포워드가 호출자의 추적 안에 머무르도록 수정했습니다. (하위 턴 — claude-native `tmux send-keys` + 로그 폴링 포워더 — 은 별도의 비동기 경계이므로 이에 포함되지 *않으며*, `conversation_id`로 상관관계를 맺는 자체 추적으로 남습니다.)
- **PII / 시크릿.** `OMNIGENT_OTEL_CAPTURE_CONTENT`는 개발 환경 외에서는 반드시 **꺼짐** 상태를 유지해야 합니다. 적절한 접근 제어를 갖춘 전체 페이로드의 올바른 저장소는 스팬이 아니라 영구 이벤트 로그(§9)입니다.
- **샘플링 비용.** `always_on`은 개발/테스트 전용이며, 프로덕션에서는 경계 간 부모의 결정을 일관되게 따르도록 부모 기반 비율(parent-based ratio) 샘플링을 사용합니다.
- **브라우저 측 전파 (구현됨).** fetch/XHR 계측을 포함한 OTel 웹 SDK, `VITE_OTEL_EXPORTER_OTLP_ENDPOINT`를 통한 옵트인, OTLP/HTTP(`:4318`)로 내보내기. Omnigent는 `CORSMiddleware`가 없는 동일 오리진 구성이므로 동일 오리진 `traceparent` 전파에 서버 변경이 필요 없으며, `propagateTraceHeaderCorsUrls`는 앱 자체 오리진으로 범위가 제한됩니다. 향후 CORS를 도입하는 교차 오리진 배포에서는 서버와 모든 리버스 프록시에서 `traceparent`/`tracestate` 요청 헤더를 허용해야 하며, 그렇지 않으면 헤더가 조용히 제거됩니다.

## 13. 텔레메트리 확장: 새 스팬 및 메트릭 추가

텔레메트리 훅/플러그인 버스는 없으며, 새 텔레메트리는 아래 네 가지 이음새(seam) 중 하나를 사용합니다. 어느 것을 선택하든 §9의 콘텐츠 규율을 준수하십시오: **구조적 / ID / 열거형 / 낮은 카디널리티 속성은 무조건 내보내고, 자유 텍스트 또는 페이로드 속성은 `should_capture_content()` 뒤로 보냅니다**(또는 마스킹 + 길이 제한까지 수행하는 `record_message_payload` 사용). 메트릭에는 제한된 낮은 카디널리티 레이블만 포함하며 — 콘텐츠나 `session.id` 같은 ID는 절대 포함하지 않습니다.

| 필요 사항 | 이음새 (Seam) | 참조 |
|---|---|---|
| 구조화된 턴별 트리 중첩 스팬 (에이전트/도구/스킬 등) | `TracingContext`에 새 `start_X_span`/`end_X_span` 추가 + 실행기 어댑터 이벤트 루프에 `elif isinstance(event, …)` 분기 추가 | `omnigent/inner/tracing.py`, `omnigent/runtime/harnesses/_executor_adapter.py` |
| 주변 컨텍스트에서 **모든** 스팬에 교차 적용되는 속성 | `_init_otel_traces`에 등록되는 `make_span_attribute_processor(attr, get_value)` (예: `ContextVar`의 `.get`) | `telemetry.py` (`session.id`, `omnigent.skill.active`) |
| 집계 가능한 횟수 / 지연 시간 (대시보드, 알림) | `omnigent/db/metrics.py`에서 복사한 메트릭 모듈, 모듈 수준 `record_*`를 `@telemetry_guarded`로 감쌈 | `omnigent/runtime/skill_metrics.py`, `omnigent/db/metrics.py` |
| 코드 블록 주변의 임시(ad-hoc) 스팬 | `telemetry.span()` (+ 게이팅된 본문용 `record_message_payload`) | `telemetry.py`, `omnigent/runtime/policies/engine.py` |

두 개의 공유 헬퍼를 사용하면 일반적인 경우를 한 줄로 처리할 수 있습니다.

- **`telemetry.telemetry_guarded`** — 텔레메트리가 꺼져 있을 때 no-op으로 동작하고 절대 예외를 발생시키지 않는 데코레이터; 모든 `record_*`가 필요로 하는 `telemetry_enabled()` 가드 + 디버그 로그 후 예외 미발생 상용구(boilerplate)를 감쌉니다.
- **`telemetry.make_span_attribute_processor(attribute_key, get_value)`** — "모든 스팬에 `attribute_key` 스탬핑" 프로세서를 생성합니다. `session.id`와 `omnigent.skill.active`가 이를 사용합니다.

**실제 적용 예시 — 스킬 실행 텔레메트리 (턴 범위).** 실행기 어댑터는 `Skill` / `load_skill` 도구 호출을 관찰하고, 게이팅되지 않는 `omnigent.skill.name`을 해당 도구 스팬에 스탬핑(`TracingContext.set_skill_name`)하며, `set_active_skill(name)`을 호출해 턴의 업데이트된 컨텍스트에서 시작되는 이후 스팬들에 `omnigent.skill.active`가 기록되도록 합니다. 이를 통해 도구별 코드 없이도 스킬 수행 중 사용된 도구들을 식별할 수 있습니다. 턴이 끝나면 어댑터는 스킬 호출당 `omnigent.skill.invocations`(결과별)와 `omnigent.skill.execution.duration`을 기록하며, `omnigent.skill.tool_calls`는 이후의 각 도구 호출을 호출 ID 기준으로 한 번씩, 처음 관찰된 시점에 활성 상태였던 스킬에 대해 집계합니다(`omnigent/runtime/skill_metrics.py`). 그런 다음 활성 스킬 바인딩을 해제합니다. 경계는 턴 범위이므로 근사치입니다: 네이티브 "스킬 종료" 신호가 없으므로 각 호출의 구간은 Skill 호출 → 해당 에이전트 턴 종료까지입니다. 호출 수(invocations)는 실패한 로드를 포함한 시도를 나타내며, 결과(outcome)는 턴에서 가져오고, 실패한 로드는 활성 스킬 바인딩을 해제하지 않습니다.

스킬 이름은 도구의 이름 필드(`Skill`의 경우 `skill` / `command`, `load_skill`의 경우 `name`)에서만 읽으며 스킬 이름처럼 보여야 합니다(선택적으로 `plugin:skill`). 그 외의 값은 모두 콘텐츠로 취급하여 아무것도 내보내지 않으므로, 잘못된 형식의 호출이 콘텐츠 캡처를 우회해 인자 텍스트를 유출할 수 없습니다.

주변 속성(`session.id`, `omnigent.skill.active`)은 `_init_otel_traces`가 자신이 생성한 프로바이더에 등록하는 스팬 프로세서에서 나옵니다. 프로세스가 대신 외부에서 설치된 `TracerProvider`를 사용하는 경우, `omnigent.skill.name`은 여전히 스킬 도구 스팬에 스탬핑되지만 `omnigent.skill.active`는 스탬핑되지 않습니다.

**하네스 커버리지 및 알려진 공백.** 감지는(`_strip_mcp_tool_prefix` 이후) 이름이 `_SKILL_TOOL_NAMES`(`{"Skill", "load_skill"}`)에 속하는 `ToolCallRequest`에서만 작동합니다. 이는 스킬을 순수 또는 MCP 접두사가 붙은 `load_skill` 도구 호출로 노출하는 모든 하네스와 claude-sdk의 네이티브 `Skill`을 포괄합니다.

- **포괄됨:** claude-sdk(네이티브 `Skill` + `load_skill`), codex(`load_skill` 동적 도구), pi(브리지된 `load_skill`), openai-agents-sdk, copilot, cursor.
- **포괄되지 않음 (문서화된 공백):**
  - *네이티브 비-도구 호출(non-tool-call) 스킬 메커니즘* — codex의 `$CODEX_HOME/skills` 슬래시 메뉴(숨겨진 메시지로 확장됨) 및 pi의 `--skill` 실행 플래그(`SKILL.md`의 `read`로 나타남). 도구 호출이 아니므로 `load_skill`/`Skill` 이벤트가 발생하지 않습니다.
  - *사용 가능한 `ToolCallRequest`를 노출하지 않는 하네스* — goose(도구 호출 업데이트만 로깅됨), qwen(이벤트가 raw 도구 이름이 아니라 ACP 표시 제목을 전달함), kimi(`load_skill`이 노출되지 않음), hermes(텍스트 전용, 도구 이벤트 없음).
  - *모든 `*_native` 하네스* — 해당 실행기는 `TurnComplete`만 산출하며, `load_skill`은 러너 릴레이를 통해 대역 외(out-of-band)로 디스패치되므로 어댑터 루프가 이를 관찰하지 못합니다.
- **추후 커버리지를 확장해야 할 경우의 범용 병목 지점:** 러너의 `_execute_skill_tool`(`runner/tool_dispatch.py`) — `load_skill` 내장 기능을 실행하는 모든 하네스가 이 지점을 통과합니다. 여기서 계측하면(이 어댑터 경로와 중복 제거하여) 이들 모두에 대해 호출 수/결과/지연 시간을 추가할 수 있습니다. 포괄되지 않은 하네스는 태그할 도구 스팬을 내보내지 않으므로 "스킬 중 사용된 도구"는 어댑터 전용으로 남습니다.
