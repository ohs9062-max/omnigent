# Omnigent 현재 기능·한계 (설치본 기준)

AGENTS.md 3장이 참조하는 기존 기능과 통제 공백 요약이다. 2026-12-17 AGENTS.md 개정 시 정책 본문에서 이 문서로 옮겼다. 정책 정본이 아니며, 결함 상태는 `design/requirements.md` 6장(HK)이 정본이다.


설치본 기준(`omni`/`omnigent` = uv tool, 0.26.0.dev0, 커밋 9695f6f). 개발 저장소 HEAD와 다르므로 근거를 낼 때 설치본인지 소스인지 밝힌다.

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

