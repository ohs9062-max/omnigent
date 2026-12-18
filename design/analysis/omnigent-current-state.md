# Omnigent 현재 기능·한계 (설치본 기준)

AGENTS.md 3장이 참조하는 기존 기능과 통제 공백 요약이다. 2026-12-17 AGENTS.md 개정 시 정책 본문에서 이 문서로 옮겼다. 정책 정본이 아니며, 결함 상태는 `design/requirements.md` 6장(HK)이 정본이다.


설치본 기준(작성 당시 `omni`/`omnigent` = uv tool, 0.26.0.dev0, 커밋 9695f6f. 2026-12-18 현재 운영본은 `e4d3ff1567`이며 `harness_controls` 꺼짐 — 5장 참조). 개발 저장소 HEAD와 다르므로 근거를 낼 때 설치본인지 소스인지 밝힌다.

## 1. 핵심 기능과 작동 방식

| 기능 | 작동 | 기본 상태 |
|---|---|---|
| 정책 엔진(함수 정책, ALLOW/DENY/ASK) | 자동 평가. 정책은 등록해야 효과 | 서버 기본 정책 목록 비어 있음, 운영 DB 정책 0건 관측 [구현] |
| 네이티브 Hook(`omni claude`: SessionStart/End, UserPromptSubmit, Pre/PostToolUse, PostToolUseFailure, TaskCreated/Completed, Stop, StopFailure, PreCompact, PermissionRequest, Elicitation, MessageDisplay — 14종) | 관리 세션에 자동 등록, 정책 평가 호출 | 활성 [구현]. Codex 등 다른 어댑터는 지원 이벤트 범위만 [구현] |
| 필수 승인 가드(ASK) | 자동 | 활성, 승인 대기 기본 86,400초 [구현] |
| 세션·자식 세션·부모 계보 | 자동 기록. 자식 생성은 모델이 호출 | spawn 기본 off, 자식 이력 전달 기본 off [구현] |
| Inbox 결과 전달·미수신 결과 복구·idle 부모 깨움 | 자동 | spawn 사용 시 [구현] |
| Session journal(계획·상태·메모, 선행 단계 done 검사, 중복 방지) | 모델이 `sys_journal_*` 호출 | workflow flag on, 운영 사용 기록 0건 관측 [구현] |
| 장기 memory | 설정 필요, 모델 호출 | 기본 off [구현] |
| Compaction(자체 압축, 일부 CLI 네이티브 compact 전달) | 조건부 자동 | 모든 경로의 강제 상한 [미확인] |
| 비용·예산 정책(`cost_budget`, `subagent_cost_budget`) | 정책 등록 필요 | 미등록 [구현] |
| 모델 라우팅(`resolve_subagent_route`) | 설정 | 자식 라우팅은 세션 override `on`일 때만 [구현] |
| 세션 복구(`restore_active_children`, 중단 턴 재개) | 조건부 자동 | `resume_interrupted_turn` 기본 false, 사용자 취소 marker 존중 [구현] |
| LLM 재시도(429·5xx·timeout) | 자동 | 최대 7회, 백오프 상한 60초, Retry-After 미반영 [구현] |
| 프로세스 정리(트리 종료, PDEATHSIG, zygote 수거, 기동 시 고아 정리) | 자동 | best-effort, zygote는 PID만 신호 [구현] |
| MCP 도구(세션·자식·저널·타이머·워크플로·모델 추천·정책 레지스트리·압축·스킬) | 모델이 호출 | 제공됨. 시작 프롬프트(455자)에는 사용 지시 없음 [구현] |
| Factory sign-off | Factory 워크플로에서 명시 승인 | Factory flag off. 범용 독립 검증이 아님 [구현] |

## 2. 정책 엔진과 실행 생명주기 [구현]
- 평가 지점: request/response, tool call/result, LLM request/response의 6단계. 정책 소스는 서버 기본·세션·에이전트 guardrails와 필수 가드이고, 루트 세션 정책이 자식에 상속된다. 프로젝트 범위 정책은 없다(C08).
- 결합: 선언 순서로 평가한다. ALLOW는 계속, ASK는 누적, DENY는 즉시 종료. 매칭 정책이 없으면 ALLOW.
- 오류: 정책 함수 예외는 DENY. 요청·도구 실행 전 전송 오류도 DENY이고, 결과·모델 단계는 허용. 네이티브 PreToolUse 오류는 ASK, UserPromptSubmit 오류는 중단. 입력·세션 식별 누락 Hook은 판정 없이 반환한다.
- 생명주기: 세션 → 턴 → 도구 호출(정책 전후 평가) → spawn 자식 세션 → 자식 완료 inbox 전달 → 부모 깨움. 응답 종료(Stop)는 관측만 하며 완료를 판정하지 않는다.

## 3. 활용 방법
- 강제가 필요한 조건은 프롬프트가 아니라 **정책 엔진 정책 + 세션/저널 상태**로 구현한다.
- 상태는 O DB(`conversations`, `conversation_items`, `session_journal_entries`, `inbox_items`)를 정본으로 쓴다.
- 워커는 O spawn·자식 세션과 inbox를 우선 쓰고, 결과 대기는 이벤트 기반으로 한다.
- 비용은 기존 사용량 수집과 `cost_budget`/`subagent_cost_budget`을 등록·보완해 쓴다.

## 4. 확인된 한계와 통제 공백
O 설치본에서 코드로 확인된 공백은 `design/requirements.md` 6장 HK-01~HK-10에서 관리한다. 요지: 필요한 기능을 쓰지 않아도 감지·차단 없음, 응답 종료·빈 출력이 완료로 처리될 수 있음, 셸 내부·백그라운드 자손 재평가 없음, 예산 등록 실패 후 자식 실행, 쿼터 오류 조건 불변 재시도, 자식 간 파일 쓰기 격리 없음, 사용자 원문 전달 계약 없음, 자손 프로세스 잔존 가능, 재열람·누적 문맥 억제 없음, 요구 정책 미등록. 정책 등록·HTTP 200은 차단의 증거가 아니다.


## 5. 전수 조사 (2026-12-18, 조사·설계만)

대조 기준: 문서(`AGENTS.md`·`design/`), 소스(로컬 `main` `6b0742c4e4`), 설치본(운영 `e4d3ff1567`·개발 `omni-dev`), TH 소스(`../team-harness` `fc339f7`, 2026-12-16부터 `~/.team-harness/deployment.disabled`=uninstalled), 실제 기록(운영·개발 `chat.db` 읽기 전용 조회, 최근 4일 Claude transcript, Codex rollout). 집계 스크립트와 원자료는 `~/다운로드/생성물/전수조사_20261218/`(`tok.py`, `codex_tok.py`, `reads.py`, `db*.py`, `*.txt`)에 있다.

### 5.1 공통 발견
- **운영 미적용(HK-21):** 운영 서버·러너 프로세스 환경에 `OMNIGENT_FEATURES`가 없다. 따라서 P0 관문, 워커 압축(HD-16), 예산 관문은 운영 세션에서 꺼져 있다. 운영 DB의 정책 테이블은 0건, Stop 관문 라벨은 0건이다. 관문 없이 적용되는 결함 수정(HK-04·07·14)만 운영에 해당한다.
- **설치본 차이:** 운영본에는 HD-17(워커 기능 끄기)과 `worker_routing`이 없다. `omni-dev`에는 HD-17이 있고 `worker_routing`은 없다. `main`의 `6b0742c4e4`(메시지 "1218")가 추가한 `worker_token_controls`(기본 켜짐)는 설계·결정 문서에 기록이 없고, HD-15 "새 강제 동작은 `harness_controls` 단일 관문" 원칙과 충돌한다.
- **관리 범위 밖 코디네이터:** 이번 조사 세션을 포함해 Orca에서 연 순정 `claude`가 코디네이터 역할을 한다(프로세스 환경에 `OMNIGENT_*` 없음). 이 경우 O 정책·Hook·저널은 전혀 적용되지 않는다. 워커도 메모리 규칙상 순정 `codex exec`로 띄워 O를 거치지 않았다.

### 5.2 코디네이터 캐시 읽기와 문맥 (최우선)
두 캐시는 구분된다. **API 프롬프트 캐시**는 공급자가 같은 접두 문맥을 싸게 다시 읽는 기능이다. **문서 조회 캐시**는 같은 버전 문서를 다시 문맥에 넣지 않는 하네스 기능이다(HD-09).

| 구분 | 실측(2026-12-14~18) | 해석 |
|---|---|---|
| API 프롬프트 캐시 | 캐시 적중률 96.5~99.0%. 캐시 생성은 입력의 1~4% | 캐시 자체는 잘 동작한다. 비용은 캐시 실패가 아니라 **호출 수 × 호출당 문맥**에서 나온다 |
| 코디네이터 문맥 | 코디네이터(메인) 11개 세션의 캐시 읽기 2.08억으로 Claude 전체 2.68억의 78%다. 최대 세션은 303회 호출 × 평균 42만 문맥 = 1.26억이다. 압축은 0회다. 관리 세션은 최대 30.7만으로 운영 DB `last_context_tokens` 최대값과 일치한다 | 루트에 압축 창이 없다(HK-18). 워커 창은 `_worker_auto_compact_window`(`runner/native/orchestration.py:1477`)로 자식에만 붙는다 |
| 워커 문맥 | Claude 서브에이전트 21개 세션의 캐시 읽기 0.60억. Codex 순정 워커 1개는 236회 × 최대 22만, 압축 0회 | HD-16·17은 개발본에서만 발동하고 순정 `codex exec`는 우회한다 |
| 시작 문맥 | 코디네이터 첫 호출 4.3만~6.3만. `AGENTS.md` 1.34만 자가 매 호출 실린다(깨진 중복 블록 포함, HK-22) | 호출당 고정분이 크면 호출 수만큼 곱해진다 |
| 문서 조회 | Read 도구는 6회뿐이다. 문서 읽기는 Bash `cat`·`sed`로 한다(Bash 명령의 `AGENTS.md` 언급 224회, `requirements.md` 68회, `decisions.md` 38회. 언급 수이며 모두 읽기는 아님) | Claude Code의 Read 중복 처리와 Read 도구 기준 기록은 효과가 없다. 같은 문서를 반복 출력해도 억제 장치가 없다(HK-20) |

### 5.3 기능별 판정
판정: 충족 / 부분 충족 / 미구현 / 미확인. "실동작"은 운영·개발 기록에서 발동을 확인했는지를 뜻한다.

| 기능 | 요구·정책 반영 | 실제 문서 조회 | Omni 구현 | TH 구현 | 실동작 검증 | 문제점·근거 | 방향 | 우선 | 판정 |
|---|---|---|---|---|---|---|---|---|---|
| 1 원문 보존·의역 방지 | 반영(A01~A09, AGENTS 2장). 의역 감지 기준은 없음 | 워커 프롬프트에 원문 참조 없음 | `_with_original_request`(`tool_dispatch.py:4013`, 4,000자 절단, 자식별 최초 1회, 러너 메모리) | 호출자 `user_request` 전달, `brief_check` 형식 검사 | 운영 18·개발 5 자식 모두 블록 0건 | 코드가 실경로에서 미발동(HK-19) | 통합·개선 | P0 | 부분 충족 |
| 2 코디네이터 문맥·캐시 읽기 | 일반 원칙만 있음(AGENTS 4장-7, HD-11). 루트 상한은 결정이 없고 HD-16이 루트를 제외함 | — | 루트 압축 창 없음. O 자체 압축(`runtime/compaction.py`)은 SDK 경로만 해당 | 워커 상한·롤오버(TH-D32), 코디네이터 읽기 크기 제한(TH-D9), 도구 스키마 축소(TH-D24, 기본 꺼짐). 코디네이터 압축은 없음 | 압축 0회, 최대 67만 | 5.2 참조(HK-18) | 신규 구현 | P0 최우선 | 미구현 |
| 3 선택적 문서 조회·중복 방지 | 반영(HD-09, P1-14) | Bash로 반복 출력 | 없음 | 읽기 기록·반복 읽기 거부(`doc_triggers.py`, 셸 읽기 파싱 포함). 오탐·비용 문제 | O 해당 없음. TH는 거부 기록 있음(uninstalled) | HK-20 | TH 선별 도입 | P1(코디네이터 상한 뒤) | 미구현 |
| 4 압축 시점·핵심 맥락 보존 | 반영(HD-11, HD-16) | — | 워커 창(HD-16), PreCompact Hook 등록. 압축 후 원문·계획 재주입은 없음 | 압축 시 문서 기록 초기화·제목 재표시(TH-D64), 롤오버 인계 | 개발본 워커 창만 확인 | 운영 꺼짐, 루트 없음. 압축 후 보존은 미검증 | 통합·개선 | P0 | 부분 충족 |
| 5 세션 재시작·상태 복원 | 반영(P0-3, P0-10) | — | 자식 복원, `resume_interrupted_turn` 기본 False(`session_init_protocol.py:84`). 저널 plan 사용 0건 | STATUS 단계 기록·replay(TH-D35), 코디네이터 일지 | 운영 저널 plan·status 0건 | 복원할 작업 상태가 DB에 없음 | Omni 기존 유지 + 저널 사용 유도 | P1 | 부분 충족 |
| 6 장기 작업 전 문서 필수 조회 | 반영(AGENTS 4장, P0-4 "버전별 열람") | 자동 로드되는 `AGENTS.md`만 확실히 읽힘 | 감지 없음(`p0-core-controls.md` 8장 P0-4) | 문서 관문·`th-rule` 기록(TH-D64), 실패 조회 관문(TH-D71) | O 없음. TH는 차단 기록 있음 | 프롬프트에만 존재 | TH 선별 도입(경량) | P1 | 미구현 |
| 7 난이도별 직접·위임 | 반영(AGENTS 2장, 개발 운영 5장) | — | 강제·권고 없음. `worker_routing`은 순정 agent CLI 실행 시 ASK(main만) | 등급 advisor·launch 정책(TH-D29) | 순정 `codex exec` 사용 확인(메모리 규칙) | 위임 경로가 O 밖으로 샘 | Omni 유지 + `worker_routing` 정리 후 배포 | P1 | 부분 충족 |
| 8 워커 문맥 전달·토큰 | 반영(HD-16·17) | 워커는 `AGENTS.md` 자동 로드 | 창 = 시작 + 6만, Claude 워커 기능 끄기, 결과 12,000자 절단(HK-13) | MCP 상속 차단(TH-D25), 일지 격리(TH-D34), digest | 개발본: 첫 호출 −40%(HD-17). 운영 미적용 | 운영 꺼짐·순정 워커 우회 | Omni 기존 유지(TH 흡수 완료) | P0(활성화) | 부분 충족 |
| 9 모델 선택·병렬 | 반영(P1-11·20, P0-7 원자적 예약) | — | `resolve_subagent_route`는 override 시만. 병렬 예산은 예약하지 않음(`tool_dispatch.py:3840` 주석) | 자원 슬롯·quota lock·계열 차단(TH-D10) | 미확인 | 병렬 예산 경쟁 | 양쪽 통합 | P1 | 부분 충족 |
| 10 요구사항 기준 완료 판정 | 반영(P0-5) | — | `stop_gate.py:79`(실행 중 자식, 미완료 plan, 검증 단계 누락, 2회 상한). 원문 대비 충족 판정은 없음 | 답변 근거 확인(TH-D67), 결과 코드 parser | 운영·개발 관문 라벨 0건. 개발 Codex 1회 시험만 | plan을 안 쓰면 발동 조건이 없음 | 통합·개선 | P0 | 부분 충족 |
| 11 독립 검증·실패 복구 | 반영(P0-6, HD-10). 상한 도달 처리 미결 | — | 검증 단계는 이름 키워드로만 판정(`stop_gate.py` `_VERIFY_WORDS`). 429 재시도 HK-05 | crosscheck 입력 스냅샷·검증자 분리, 자동 발동(TH-D65), 2회 상한(TH-D66) | TH 현장 기록 있음. O 미확인 | 검증자 독립성·증거 연결 없음 | TH 선별 도입 | P0 | 부분 충족 |
| 12 작업 기록·토큰 측정 | 반영(I01~I07, HK-16) | — | dispatch·dispatch_result 기록(운영 16/17), `last_context_tokens` 라벨, 사용량 관찰기. 부모는 토큰 없이 비용만 | 사용량 장부, 일일 손실 리포트(TH-D46) | 운영 기록 확인. 개발 DB는 dispatch 0·result 5로 불일치(미확인) | 네이티브 코디네이터 토큰은 transcript에만 있음 | 양쪽 통합 | P1 | 부분 충족 |

### 5.4 분류 요약
- **Omni 기존 기능 유지:** 정책 엔진·네이티브 Hook·저널·inbox, 워커 압축 창(HD-16)·기능 끄기(HD-17), dispatch 기록, 자식 복원.
- **TH 기능 선별 도입:** 셸 읽기 포함 문서 열람 장부(TH-D64의 기록 부분만, 거부 대신 안내), 검증자 입력 스냅샷·증거 해시(crosscheck), 코디네이터 읽기 크기 제한(TH-D9).
- **양쪽 통합·개선:** 원문 블록(HK-19), 완료 관문(Stop + 원문 충족), 병렬 예산·쿼터 차단, 토큰 장부(DB + transcript).
- **신규 구현 필요:** 코디네이터(루트) 압축 창과 압축 후 상태 재주입.
- **불필요·중복:** TH PATH shim·전역 Hook·watcher 프로세스, 반복 읽기 일률 거부, TH-D24 Jev 라우터, `worker_token_controls` 별도 관문(`harness_controls`와 중복).
- **추가 확인 필요:** HK-19 원인 경로, Claude Code의 압축 창 상한·`SessionStart(compact)` 재주입 동작, 개발 DB dispatch 불일치, 코디네이터 상한값(재연 필요).

### 5.5 코디네이터 문맥·지시·문서 재조사 (2026-12-18 오후, 운영 `96c93ae020`)
5.1~5.4의 "추가 확인 필요" 항목을 코드와 DB로 다시 확인했다. 원자료는 `~/다운로드/생성물/코디네이터문맥_20261218/`(`root_replay.py`, `root_replay.txt`)에 있다.

- **운영 적용:** 운영 서버·러너 환경은 `OMNIGENT_FEATURES=harness_controls`다. 이 조사 세션도 관리 루트(`OMNIGENT_HARNESS_CONTROLS` 있음)였지만 `CLAUDE_CODE_AUTO_COMPACT_WINDOW`가 없었다. 따라서 HK-18은 관리 세션에서도 재현된다. 운영 저널에는 여전히 dispatch(16)·dispatch_result(17)만 있고 plan·status는 0건이다.
- **HK-19 원인(코드 확정, 재현 시험 전):** `_original_request_block`(`runner/tool_dispatch.py:3930`)은 러너 메모리 `_session_histories_ref`에서 원문을 찾는다. 네이티브 TUI에 직접 친 입력은 Hook으로 서버 DB에만 기록되고 러너 메모리에는 들어가지 않는다(`runner/app.py`에 UserPromptSubmit 처리 없음). 게다가 네이티브 세션은 웹으로 받은 최신 입력 1건만 메모리에 둔다(`app.py:9091`). 그 결과 원문을 찾지 못해 빈 문자열을 반환한다(debug 로그만 남음). 부착 지점 4곳(`:2905` `:3418` `:4105` `:4343`)은 모두 이 함수를 지나므로 경로 우회 문제가 아니다. 운영 부모 4개 세션의 DB에는 사용자 항목이 17~34건씩 있었고, 자식 18개(개발 5개)의 첫 메시지에는 블록이 0건이었다.
- **워커 통제 관문 불일치(HK-23):** HD-16·17의 워커 압축과 기능 끄기는 `harness_controls`가 아니라 `worker_token_controls`(`policies/builtins/worker_routing.py:45`, 기본 켜짐)로 판정된다(`runner/native/orchestration.py:1466`). 세션 label `omnigent.harness_controls=off`로는 끌 수 없다. 두 플래그가 모두 기본 켜짐이라 현재 동작 차이는 없다.
- **압축 후 재주입 경로:** Claude 네이티브는 `SessionStart`에 matcher 없이 `startup-context` Hook을 등록한다(`harnesses/claude_native/bridge.py:2843`). 따라서 `source=compact`에서도 bridge의 시작 문맥 파일이 다시 주입된다(`hook.py:1510`). 상태 블록은 새 Hook 없이 이 파일 옆에 두면 된다. 압축 후 실제 주입은 아직 관측하지 않았다. Codex의 압축 후 Hook은 미확인이다.
- **루트 창 재연:** 최근 6일 루트 Claude transcript 23개(3,857회 호출, 기록 입력 8.19억, 최대 문맥 67만)를 대상으로 했다. 재연 모형은 실제 문맥 증감을 따르며 압축 시 요약·상태 8k와 재열람 R을 더한다.

| 루트 여유 | 입력(기록 대비, R=20k/40k) | 압축 1회당 호출 |
|---|---|---|
| 60k | 45% / 52% | 21 / 9 |
| 80k | 49% / 53% | 34 / 24 |
| **100k** | **52% / 56%** | **51 / 39** |
| 150k | 61% / 64% | 104 / 84 |
| 300k | 83% / 83% | 429 / 429 |

  이 수치는 모형 추정이며 실측 A/B가 아니다. 압축이 결과 품질에 주는 영향은 측정하지 않았다.

| 항목 | 정책 정의 | 구현 범위 | 실제 발동 | 미충족 |
|---|---|---|---|---|
| 캐시 반복 읽기·문맥 증가 | AGENTS 4장-7, HD-11 | 워커 창만 있음(HD-16) | 워커만 해당. 루트는 압축 0회 | 루트 상한(HK-18) |
| Compact·Rollover | HD-11 | 네이티브 압축 전달, PreCompact 관측 | 워커 창(개발본 확인) | 루트 창, 압축 실패 시 Rollover(I18·I20) |
| 원문 보존·전달 | A01~A09, AGENTS 2장 | 블록 코드 있음 | 0건(HK-19) | 원천을 DB로 바꿔야 함, 의역 대조(A04) |
| AGENTS.md·하위 문서 열람 | AGENTS 7장 문서 지도 | 자동 로드(AGENTS.md만) | 하위 문서는 Bash 열람, 기록 없음 | 열람 장부(D04, HK-20) |
| 장기 작업 전 필수 문서 | AGENTS 4장 | 없음 | 없음 | P0-4 관문 |
| 선택 열람·변경 감지·재열람 방지 | HD-09 | 없음 | 없음 | 장부 + 같은 버전 안내(I10, D06·D07) |
| 압축·재개 후 원문·목표·결정·상태 보존 | P0-8, D09·I21 | 시작 문맥 재주입 경로만 있음 | 상태 블록 없음, 저널 plan 0건 | DB 상태 블록, 저널 사용 유도 |
| 자율 판단·강제 경계 | HD-15(OD-2) | Stop 관문 3조건 | 운영 라벨 0건(plan 미사용) | plan 사용이 발동 조건이라 실효 낮음 |
