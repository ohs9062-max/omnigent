# Omnigent 엔진과 의존성

조사 기준은 체크아웃 `e7c44e7c1c`다. 아래 근거는 진입점과 호출 경로를 소스에서 추적한 결과다. 외부 CLI 설치, 계정 연결, 라이브 모델 호출, 플랫폼별 샌드박스 작동은 이 조사에서 확인하지 않았다.

## 실행 경계

1. 배포 진입점은 `omnigent.cli:main`이다. 서버 명령은 `create_app`에 설정을 전달한다. 에이전트 선언은 `spec.parser.parse`가 읽어 `AgentSpec`으로 구성한다. 런타임 지시는 `runtime/prompt.py`에서 합성한다. 근거는 `pyproject.toml:436`, `omnigent/cli.py:2393`, `omnigent/cli.py:5438`, `omnigent/spec/parser.py:213`, `omnigent/spec/types.py:1503`이다.
2. 세션의 생성·스트림·턴 실행은 runner 앱에 연결된다. 턴 실행은 세션 설정과 이벤트를 묶어서 실행 경로로 전달한다. 일반 하네스 프로세스는 프로세스 관리자가 수명과 소켓을 관리하고, 자식 진입점이 등록된 하네스 모듈의 FastAPI 앱을 로드한다. 이 프로세스 경로에는 FastAPI, uvicorn, 플랫폼별 프로세스 관리가 따라온다. 근거는 `omnigent/runner/app.py:1504`, `omnigent/runner/app.py:4268`, `omnigent/runner/app.py:4328`, `omnigent/runner/app.py:6614`, `omnigent/runtime/harnesses/process_manager.py:583`, `omnigent/runtime/harnesses/_runner.py:129`이다.
3. 하네스의 턴·입력·승인 프로토콜은 `TurnContext`와 `HarnessApp`에 있고 실행기 구현은 `omnigent/inner/`에 있다. 네이티브 경로에는 각 클라이언트와 상태 브리지가 있다. 모델 API 방식의 호출은 `llms.Client`가 담당하며, Codex 네이티브 경로에는 별도 App Server 클라이언트가 있다. 이 경계를 이용해 제품 앱과 독립적으로 검토할 수 있으나, 실제 재사용 단위는 첫 어댑터에서 import와 호출을 검증해 정한다. 근거는 `omnigent/runtime/harnesses/_scaffold.py:239`, `omnigent/runtime/harnesses/_scaffold.py:439`, `omnigent/runtime/harnesses/_scaffold.py:907`, `omnigent/llms/client.py:340`, `omnigent/harnesses/codex_native/app_server.py:1355`이다.

## 기능별 실제 구현과 재사용 판단

| 영역 | 확인한 구현과 근거 | 신규 하네스 적용 |
| --- | --- | --- |
| 모델·CLI 어댑터 | 하네스 등록값에 모듈, 환경 빌더, 설치 정보와 기능 매트릭스가 등록된다. 실행 환경 세팅과 provider 선택은 workflow 안에서 하네스별로 분기한다. `omnigent/harness_plugins.py:117`, `:1233`, `:1248`, `:1278`, `omnigent/runtime/workflow.py:613`, `:1753`. | 공통 어댑터 계약과 첫 어댑터의 실제 코드만 사용한다. provider 자격 증명 및 바이너리 요구사항은 어댑터마다 분리한다. |
| 정책·승인·실행 통제 | 정책 평가기, 실행 결과 적용, runner 도구 게이트와 하네스 승인 이벤트가 구현되어 있다. 함수 정책과 실행 단계는 스펙에서 선언한다. 네이티브 Codex에는 훅 신뢰 설정 경로도 있다. `omnigent/runtime/policies/engine.py:239`, `omnigent/runtime/policies/enforcement.py:20`, `omnigent/runner/policy.py:169`, `omnigent/runtime/harnesses/_scaffold.py:357`, `omnigent/spec/types.py:1201`, `:1453`, `omnigent/harnesses/codex_native/app_server.py:4012`. | 평가 계약과 집행 연결부를 후보로 삼는다. 전역 정책과 사용자 의도 우선순위를 별도로 정하고, CLI·훅마다 통제 가능한 사건과 승인 타임아웃을 실측한다. |
| 작업·세션 상태와 이벤트 | runner가 턴 설치·전달을 수행하고, 세션 스트림에는 발행·구독과 오버플로 처리 계약이 있다. 서버는 라이브 상태, 복구 턴, 대기 입력 수를 보관하며 ConversationStore는 저장 경계다. Factory에는 티켓·단계·승인 상태가 있다. `omnigent/runner/app.py:6739`, `omnigent/runtime/session_stream.py:62`, `:363`, `:476`, `omnigent/server/session_live_state.py:152`, `:263`, `:474`, `omnigent/stores/conversation_store/__init__.py:57`, `omnigent/factory/signoffs.py:149`. | 이벤트 형태와 전송 경계를 우선 재사용한다. 사용자 목표의 변경 승인, 작업 수락 조건, 검증 상태는 작업 원장에 별도로 기록한다. 스트림 구독과 영속 이력은 각각 검증한다. |
| 모델 라우팅 | 턴 라우터가 경로를 결정하며, 서버에는 LLM 기반 및 외부 라우팅 구현이 있다. 하네스와 모델 후보는 지원 조건을 거친다. `omnigent/runner/turn_routing.py:565`, `:723`, `omnigent/server/smart_routing.py:159`, `:597`, `:1741`. | 호환 모델 필터와 선택 계약을 재사용한다. 필수 작업에 대해 사용자 고정 선택과 예산을 고려한 결정 및 근거를 저장하고, 분류 모델 호출은 선택 사항으로 둔다. |
| 워커·자식 세션 | 자식 수락과 전달 상태, 순번 복원, 실행 시작 타임아웃 정리, 재기동 복구가 구현되어 있다. `omnigent/runner/subagent_work.py:186`, `:221`, `:259`, `:1293`, `omnigent/runner/subagent_recovery.py:41`. | 기존 수락·복구 아이디어를 재사용한다. 독립 검증자의 입력 격리와 실행 담당자와의 역할 분리, 동일 작업 중복 소비 방지는 별도 계약과 테스트로 검증한다. |
| 컨텍스트 압축 | 토큰 추정과 도구 호출·응답 쌍을 보존하는 경계, 요약·압축 및 이력 반영 경로가 있다. `omnigent/runtime/compaction.py:135`, `:200`, `:370`, `:498`, `:579`, `omnigent/runtime/workflow.py:3492`, `:3634`. | 이력 변환 로직은 재사용 후보로 둔다. 원래 목표, 승인, 검증 증거의 식별자를 모델 요약 밖에 보존한다. 네이티브 CLI 자체 압축과 공통 이력 압축은 각각 검증한다. |
| 토큰·예산 | LLM 사용량 관찰기와 세션, 사용자 일별·기간별 및 자식 비용 정책이 구현되어 있다. 미가격 사용도 구분한다. `omnigent/llms/_usage_observer.py:238`, `omnigent/policies/builtins/cost.py:114`, `:416`, `:625`, `:809`, `:974`. | 비용 정책을 후보로 사용한다. 외부 CLI의 미보고 비용과 병렬 작업의 사전 예약·정산은 별도로 설계한다. 하네스별로 관찰할 수 있는 비용과 실제 차단 지점을 확인한다. |
| 반복 오류·정체 | 도구 재시도, 정체 판정 및 장기 열린 도구 호출 검사가 각각 구현되어 있다. `omnigent/runtime/tool_retry.py:93`, `omnigent/factory/stall.py:113`, `omnigent/factory/stuck_tool_calls.py:82`. | 분류 가능한 재시도와 진행 신호만 가져온다. 동일 입력·오류·상태의 재발을 작업 전체에서 묶고 진전 없는 루프를 멈추는 감시기는 신규 구현 대상으로 둔다. |
| 세션 복구 | 복구 레이블, host 재연결 시 복구, 자식 복구, runner의 복구 턴 재진입이 있다. `omnigent/session_recovery.py:34`, `omnigent/server/host_session_recovery.py:358`, `omnigent/runner/subagent_recovery.py:41`, `omnigent/runner/app.py:4199`. | 복구 상태와 턴 스케줄링 패턴을 검토한다. 외부 부작용을 다시 수행하기 전에 수락·완료 증거와 재시도 가능 여부를 확인하는 작업 원장이 필요하다. |
| 검증 | Factory의 sign-off는 산출물 승인 판단이고, 정책 엔진은 실행 이벤트를 통제한다. `omnigent/factory/signoffs.py:149`, `omnigent/runtime/policies/engine.py:239`. | 정책 차단과 산출물 독립 검증의 결과를 각각 수집한다. 작업별 수락 조건, 구체적 증거, 별도 검증자의 판정 및 실패 시 되돌림을 신규 구현한다. |
| 확장 | 하네스 플러그인 entry point와 커뮤니티 기여 검증, 별도 제품 확장 manifest가 있다. `omnigent/harness_plugins.py:994`, `:1050`, `:1124`, `omnigent/extensions/api.py:65`, `omnigent/extensions/registry.py:69`. | 하네스 등록과 기능 선언 재사용을 검토한다. 페이지·탐색 기여를 포함한 제품 확장 시스템은 초기 범위에서 제외한다. |
| Meta-Harness·자가 개선 | README의 Meta-Harness는 여러 에이전트 하네스를 제공하는 공통 실행·조정 계층을 뜻한다. 어댑터 로드와 정책 집행은 코드에서 확인했다. 반복 실패 진단에서 변경안 생성, 독립 검증, 승인과 배포까지 이어지는 자기개선 실행 경로는 이번 조사에서 확인하지 못했다. `README.md:5`, `omnigent/harness_plugins.py:1124`, `omnigent/runtime/policies/enforcement.py:20`. | 자가 진단과 개선 제안 수집을 설계한다. 정책·코드 적용은 사용자 승인 경계 뒤에 둔다. |

같은 행의 `:줄`은 직전 파일을 참조한다.

## 초기 제외 범위와 의존성 절단

- **웹·모바일·데스크톱** 제품 표면은 `web/`, `web/ios/`, `web/electron/`에 있다. 서버가 정적 앱을 마운트한다. 첫 구현에는 로컬 CLI와 기계가 읽을 수 있는 이벤트 출력만 둔다. 기존 서버를 통째로 띄우면 정적 UI를 제외해도 서버 초기화와 연결 서비스가 남으므로 제품 앱을 가져오는 대신 실행기 진입점부터 경계를 검증한다. 근거는 `omnigent/server/app.py:2477`, `:7273`이다.
- **인증·공유·클라우드·원격 호스트**는 서버 앱, 호스트 연결·등록, 세션 오케스트레이션과 맞물린다. 원격 사용자 접근 권한, 공간·프로젝트 공유, 계정 서버, 관리형 샌드박스는 로컬 첫 구현에서 제외한다. 모델 자격 증명, OS 실행 경계, 도구 승인 및 작업공간 확인은 로컬에서도 필요하다. 근거는 `omnigent/server/auth.py`, `omnigent/server/host_registry.py`, `omnigent/server/managed_hosts.py`, `omnigent/server/session_orchestration.py:61`, `:254`, `omnigent/runtime/workflow.py:613`이다.
- `planes.inprocess`는 프로세스 내부 호출을 제공하지만 서버 스키마·스타트업 입력·세션 라우트와 Factory에 의존한다. 이 경로를 사용해도 제품 객체 의존성은 남는다. `RuntimeCaps`와 정책·이벤트·어댑터 타입부터 import 및 실행 스모크로 확인하고, 영속화·전송·provider 연결을 바깥에서 주입할 수 있는지 첫 수직 슬라이스에서 검증한다. 근거는 `omnigent/planes/inprocess.py:31`, `:142`, `:222`, `:283`, `omnigent/runtime/caps.py:24`이다.

## 라이선스와 검증 경계

저장소에는 Apache License 2.0과 Databricks 및 제3자 고지가 포함돼 있다. 코드를 추출해 배포할 때는 LICENSE와 해당 NOTICE·저작권 고지를 보존하고 수정 파일의 변경 표시를 검토한다. CLI 바이너리·외부 SDK·서비스 이용 조건은 각 배포물과 계정에 적용되는 조건을 별도로 확인한다. 근거는 `LICENSE` 제4절 및 `NOTICE`다.

첫 구현의 판정 조건은 선택한 어댑터 하나가 제품 서비스를 띄우지 않고 턴을 실행하고, 동일 경계에서 허용·차단·취소·완료 이벤트를 기록하며, 중단 후 동일 턴을 중복 실행하지 않고 복구하는 것이다. 보고서의 소스 근거는 파일과 줄 번호로 재확인할 수 있다. 런타임 판정은 설치 조건이 갖춰진 구현 단계에서 별도 수행한다.
