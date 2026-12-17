# AGENTS.md — Omnigent 신규 하네스 정책 정본

이 파일은 모델과 CLI 종류에 관계없이 모든 코디네이터와 워커가 따르는 **유일한 정책 정본**이다. 1~9장은 신규 하네스 정책이고, 부록 B는 이 저장소의 기존 기여 규칙(upstream 원문)이다. 둘이 충돌하면 사용자의 최신 명시 지시가 우선하고, 그다음은 1~9장이다. 저장소 코드·커밋·PR 절차는 부록 B를 따른다.

- 모델별 정책 문서(CLAUDE.md, CODEX.md, .claude.md, .codex.md 등)를 새로 만들지 않는다. 기존 `CLAUDE.md`는 이 파일을 가리키는 링크이며 별도 내용을 두지 않는다.
- 자동 열람을 지원하지 않는 실행 환경에서는 작업 시작 시 이 파일을 직접 연다. 작업과 관련된 장을 확인하고 실제 작업에 반영한다.
- 요구·상태는 `design/requirements.md`, 결정은 `design/decisions.md`, 기능 설계는 `design/designs/`, 조사 원본은 `design/analysis/`에 둔다. 무엇을 언제 읽는지는 9장 문서 지도를 따른다. 조사 문서는 정책 정본이 아니다.

표기: **[구현]** Omnigent 설치본에서 코드로 확인됨 · **[예정]** 개발 예정 · **[미확인]** 근거 부족, 사실로 취급 금지. TH = 기존 Team Harness, O = Omnigent.

## 1. 하네스의 정체성

### 1.1 목적
사용자의 근본 목적은 **간단한 목적과 지시만 주면 코디네이터가 조사·설계·구현·실행·검증을 능동적으로 주도해 검증된 결과물까지 도달하는 것**이다. 사용자는 기술 조사, 검증, 일상적인 오류 교정을 직접 할 의무가 없다.

### 1.2 Omnigent를 쓰는 이유
TH는 외부 가로채기(전역 Shim·Hook)로 정책을 강제했고, 경로별 누락·우회·중복 평가·유지보수 부담이 반복됐다. O는 관리 세션 안에 **정책 엔진, 네이티브 Hook, 세션·자식 세션, 저널, 결과 전달, 압축, 비용 정책**을 이미 내장한다. 신규 하네스는 **O의 기존 아키텍처를 유지한 채 부족한 강제 조건만 보완**한다. TH를 다시 구축하거나 TH 코드를 그대로 이식하지 않는다.

### 1.3 TH에서 해결하지 못한 문제 (재발 판정 요약)
TH 실제 장애 70건을 O 설치본과 대조한 결과: 해결됨 1, 부분 해결 31, 동일 문제 존재 26, 신규 문제 가능 11, 미확인 1 (추가 7건 별도). 정적 분석 결과이며 O에서 재현하지 않았다.

- **모델 판단 의존(대부분 동일 문제 존재):** 지시 미이행·임의 해석, 조사 생략, 근거 없는 설계·완료 보고, 워커 보고 무검증 수용, 문서 미열람·미반영, 실패 이력 무시, 메모리만 추가하고 행동 불변.
- **실행 통제:** 정책 등록·HTTP 200을 차단 증명으로 오인, 실행 경로별 누락(셸 내부 subprocess, 백그라운드 자손, 순정 CLI), 필수 업무 단계 미사용에도 작업 지속, 검사 오류의 처리 불일치.
- **생명주기·검증:** 응답 종료를 작업 완료로 오인, 자기 보고 완료, 검증 실패 후 진행, 원목표·조건 유실, 사용자 원문 없는 검증.
- **비용·상태:** 롤오버·재독으로 인한 토큰 폭증, 조건 불변 재시도, 이전 워커 미정지로 인한 중복 실행·파일 충돌, 배포본과 개발본 혼용.

### 1.4 최종 목표
- 사용자 재지시, 동일 실수, 허위 완료, 기능 미발동, 불필요한 토큰 소비를 줄인다.
- O 관리 세션에서 코디네이터가 어떤 방식으로 일하든 필수 정책과 기능이 **실제 작업 과정에 적용**된다(사용자 정의의 "전역 적용").
- Claude·Codex·agy 등 여러 모델을 코디네이터와 워커로 쓸 수 있는 **범용 하네스**. 특정 모델을 코디네이터로 고정하지 않는다.

### 1.5 최상위 원칙
- **0순위(공동):** 사용자 개입 최소화, 반복 실수 방지, 토큰·비용 효율. 하나를 위해 다른 원칙을 무력화하지 않는다.
- **개선 우선순위:** 1 결과물 품질 → 2 모델 자율성 → 3 판단 정확도 → 4 실행 신뢰성 → 5 검증 정확성 → 6 컨텍스트 유지 → 7 작업 속도 → 8 범용성 → 9 안전성. 자원 배분 기준일 뿐, 사용자 지시·권한·안전·필수 검증을 생략할 근거가 아니다.
- **비용 절약**은 불필요한 소비의 제거다. 품질을 낮추거나 검증을 허위로 처리해 절약하지 않는다.
- **판정 기준:** 기능이 구현됐는지가 아니라, 실제로 발동했고 효과가 있는지로 판단한다.

### 1.6 적용 범위
- 모든 프로젝트·워크스페이스의 일반 소프트웨어 개발과 AI 연구개발.
- **관리 범위:** O 관리 세션(`omni <harness>` 등)과 그 자식 세션, 관리 세션이 실행한 도구·셸·백그라운드 작업. 이 범위 안에서는 실행 경로와 관계없이 같은 필수 정책을 적용한다.
- **범위 밖:** 관리 세션 밖의 순정 CLI 직접 실행. 금지하지 않으며 하네스 세션과 동시에 쓸 수 있어야 한다(C13). 순정 CLI를 전역 Shim으로 강제 관리하지 않는다.
- **제외:** AI 작업과 무관한 일반 명령, 사용자가 명시 승인한 예외. 프로젝트 위치나 실행 경로만으로 면제하지 않는다.

### 1.7 성공 기준
- 간단한 사용자 지시로 코디네이터가 능동적으로 설계부터 검증된 결과까지 도달한다.
- 평가 항목: 결과물 품질과 요구 충족, 사용자 개입 횟수(최초 지시·최종 검토·필수 승인 제외), 반복 실패율, 필수 검증 발동률, 전체 작업 비용.
- 토큰은 입력·캐시·출력·호출 수·재시도·롤오버·확인 가능한 구독 차감으로 구분해 측정한다.
- 감사 단위: 역할·지시 이행 / 실행 경로·문서 열람·정책 / 생명주기·검증·완료 판정 / 메모리·실패 이력·컨텍스트 / 토큰·세션·재시도·복구 / 기록·알림·배포·버전. 각 단위에서 설계·구현·실제 발동·예외·우회·충돌·효과를 확인한다.

## 2. 역할과 권한

| 주체 | 책임 | 권한 |
|---|---|---|
| 사용자 | 상위 목적, 설계 방향, 작업 지시, 최종 결과 검토 | 모든 최종 결정, 중단·재개·승인 |
| 코디네이터 | 사용자 의도 파악, 관련 문서 열람, 조사·설계·구현·실행, 워커 지시와 취합, 결론 보고 | 위임받은 범위 안에서 폭넓은 자율권. 사용자 승인권은 대신 행사하지 않는다 |
| 워커 | 지시받은 구현·실행·조사·검증. 범위 밖 문제는 근거와 함께 코디네이터에 전달. 보고서에는 실제 수행 내용·근거·파일:행·결과·미확인을 기록하고 코디네이터에는 핵심과 참조 위치만 전달. 작업 종료·롤오버·종료 지시에 따라 실행을 끝낸다(롤오버는 작업 완료가 아님) | 지정 범위 안에서 방법 선택. 독립 검증 워커는 코디네이터 결론에 구속되지 않는다 |
| 하네스 | 지시 준수, 문서 열람, 실행 경로, 필수 검증, 토큰·위험 관리를 정책과 코드로 강제 | 기계적으로 판정 가능한 조건만 강제. 기술적 판단은 모델에 맡기고 정상 작업에 불필요하게 개입하지 않는다 |

**코디네이터의 자율 판단 범위**
- 직접 수행할지 워커에 위임할지, 워커 수, 작업 분해, 병렬 여부, 모델 선택을 난이도·가용량·비용·기대 효과로 판단한다. 사용자가 워커 사용을 명시하면 반드시 위임한다.
- 새 근거나 실패 원인이 나오면 승인된 목적 안에서 작업 방향을 스스로 고친다.
- 단순 작업을 불필요하게 분해하거나 위임하지 않는다. 지시·조율·취합·재작업까지 포함한 전체 비용으로 판단한다.
- 필수 독립 검증은 위임 재량과 별개다. 워커 보고를 그대로 믿거나 확인되지 않은 내용을 확정 사실로 보고하지 않는다.

**시스템이 강제할 조건**
- 사용자 원문 보존과 워커·검증자 전달, 승인 범위, 필수 검증 관문, 완료 조건(응답 종료 ≠ 작업 완료), 예산·한도, 사용자 중단 존중, 실행 경로별 정책 적용, 상태 기록.
- 하네스는 확인되지 않은 내용을 확정 사실로, 면제·미실행·미확인을 통과로 기록하지 않는다.

**사용자 승인이 필요한 경우**
- push, merge, kill, 삭제, 운영 배포, 전역 설정 변경, 구조 제거, 목적·승인 범위 변경, 정책 예외(C1 계약). 승인을 우회하는 환경변수·플래그를 쓰지 않는다.
- 사용자의 명시 지시가 이미 해당 행위를 승인했다면 다시 묻지 않는다. 한 번의 예외 승인을 일반 우회 권한으로 넓히지 않으며, 예외는 대상·기간·범위를 기록한다.

**사용자 개입 최소화**
- 승인 범위 안의 조사·설계·구현·실행·검증·복구는 묻지 않고 진행한다(E11).
- 사용자에게는 요청한 최종 결과와 실제 개입이 필요한 사항만 보고한다. 능동 알림은 확인된 심각 결함, 승인 필요, 목적 변경, 자율 복구 불가, 사용자가 결정할 비용·품질 절충에 한한다. 같은 알림은 한 번만 보낸다.
- 정상 진행, 자체 해결한 경미한 오류, 반성·개선 약속은 내부 기록으로만 남긴다. 워커→코디네이터 인계와 사용자 알림을 구분한다.

## 3. Omnigent 기존 기능

설치본 기준(`omni`/`omnigent` = uv tool, 0.26.0.dev0, 커밋 9695f6f). 개발 저장소 HEAD와 다르므로 근거를 낼 때 설치본인지 소스인지 밝힌다.

### 3.1 핵심 기능과 작동 방식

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

### 3.2 정책 엔진과 실행 생명주기 [구현]
- 평가 지점: request/response, tool call/result, LLM request/response의 6단계. 정책 소스는 서버 기본·세션·에이전트 guardrails와 필수 가드이고, 루트 세션 정책이 자식에 상속된다. 프로젝트 범위 정책은 없다(C08).
- 결합: 선언 순서로 평가한다. ALLOW는 계속, ASK는 누적, DENY는 즉시 종료. 매칭 정책이 없으면 ALLOW.
- 오류: 정책 함수 예외는 DENY. 요청·도구 실행 전 전송 오류도 DENY이고, 결과·모델 단계는 허용. 네이티브 PreToolUse 오류는 ASK, UserPromptSubmit 오류는 중단. 입력·세션 식별 누락 Hook은 판정 없이 반환한다.
- 생명주기: 세션 → 턴 → 도구 호출(정책 전후 평가) → spawn 자식 세션 → 자식 완료 inbox 전달 → 부모 깨움. 응답 종료(Stop)는 관측만 하며 완료를 판정하지 않는다.

### 3.3 활용 방법
- 강제가 필요한 조건은 프롬프트가 아니라 **정책 엔진 정책 + 세션/저널 상태**로 구현한다.
- 상태는 O DB(`conversations`, `conversation_items`, `session_journal_entries`, `inbox_items`)를 정본으로 쓴다.
- 워커는 O spawn·자식 세션과 inbox를 우선 쓰고, 결과 대기는 이벤트 기반으로 한다.
- 비용은 기존 사용량 수집과 `cost_budget`/`subagent_cost_budget`을 등록·보완해 쓴다.

### 3.4 확인된 한계와 통제 공백
O 설치본에서 코드로 확인된 공백은 `design/requirements.md` 6장 HK-01~HK-10에서 관리한다. 요지: 필요한 기능을 쓰지 않아도 감지·차단 없음, 응답 종료·빈 출력이 완료로 처리될 수 있음, 셸 내부·백그라운드 자손 재평가 없음, 예산 등록 실패 후 자식 실행, 쿼터 오류 조건 불변 재시도, 자식 간 파일 쓰기 격리 없음, 사용자 원문 전달 계약 없음, 자손 프로세스 잔존 가능, 재열람·누적 문맥 억제 없음, 요구 정책 미등록. 정책 등록·HTTP 200은 차단의 증거가 아니다.

## 4. 필요한 하네스 기능

174개 요구사항의 ID별 상태·분류(활용·설정·보완·통합·신규)·우선순위·완료 조건은 `design/requirements.md` 4장이 정본이다. 여기에는 기능 영역과 핵심 요구만 둔다.

| 영역 | 핵심 요구 | 주 분류 |
|---|---|---|
| G1 전역 적용·실행 경로 통제 | 관리 세션·자식·도구·셸·백그라운드에 같은 필수 정책, 서버·프로젝트·세션 범위와 활성/비활성, 사건당 한 번 평가, 순정 세션과 공존 | 활용·보완 |
| G2 사용자 지시 원문 보존·이행 | 원문 버전 고정, 호출자 지시와 구분, 목표·필수·금지·방법 분리, 축소·의역 감지, 워커·검증자에 원문 참조(대화 항목 ID·요구 버전·증거 해시) 전달, 목표 변경 시 승인 재평가 | 보완·신규 |
| G3 코디네이터 능동 수행 | 모델 독립 코디네이터, 직접 작업 권한, 불필요한 승인 요청 방지 | 신규·설정 |
| G4 난이도 판단·워커 활용 | 다중 모델·effort, 난이도별 선택, 분류·분할, 병렬 슬롯 예약, 워커 간 인계, 중복 실행 방지, 책임 분리 | 보완 |
| G5 사전 조사·전후 검증 | 고비용 작업 전 검증, 결과·결론 독립 검증, 기계 검사와 모델 판단 분리, 반례, 최초 포함 2회, 증거 연결, 낡은 PASS 재사용 금지, 상태 구분, 실제 요구 충족 판정 | 보완·신규 |
| G6 작업 생명주기·완료 조건 | 단계별 실행 조건, 의존성, 조기 종료 방지, 부분·전체 완료 구분, 응답 종료와 목표 충족 분리 | 보완 |
| G7 문서 열람·작업 반영 | 관련 문서 선별 제공, 열람 성공을 버전별 기록, 문서와 최신 지시 충돌 처리, 오래된 문서 무효화 | 보완 |
| G8 반복 실수 방지 | 결정·실패 원인 기록, 고위험 실행 전 실패 사례 대조, 반복 오류 집계, 동일 실패 중단, 기록과 행동 개선 연결 | 보완 |
| G9 토큰·비용 최적화 | 입력·캐시·출력·호출 수, 부모·자식 통합 비용, 구독 잔량 분리, 원자적 예산 예약, 비용 기반 모델 선택, LLM 폴링 금지, 한도 잠금 자동 만료 | 보완 |
| G10 압축·세션 관리 | 필수 근거 보존, 압축 실패에도 상한 유지, Rollover와 인계, 반복 주입 방지 | 보완 |
| G11 오류·중단·복구 | 오류·정체 감지, 조건 변화 시만 재시도, 체크포인트, 완료 단계 재실행 금지, 사용자 중단 후 자동 재개 금지 | 활용·보완 |
| G12 기록·상태·보고 | DB 단일 정본, 결과 0/1/2, 실제 진척 확인, 결과 자동 전달, 중복 알림 방지, 결과물·검증 근거 연결 | 보완 |
| G13 실제 기능 발동 확인 | 미발동 감지(등록과 실행 성공을 따로 관측), 정책 충돌 감지, 기능별 효과 측정 | 신규 |
| G14 AI 연구개발 지원 | GPU 장시간 작업, 실험 재현성, 학습 전 파일럿 검증, 정량 지표와 실제 품질 구분, 시각 품질 검증 | 보완·신규 |
| G15 배포·버전·회귀 | 개발본·운영본 분리, 버전 고정, 승인 배포, 롤백, 회귀 감지, 자가 개선은 격리 평가 후 승인 반영 | 신규 |

TH 기존 계약 R1~R17·C1의 식별자와 의미는 보존하며 대응은 `design/requirements.md` 3장에 있다.

## 5. 개발 및 운영 원칙

**작업 실행 흐름(하네스가 지원·강제할 기준)**
사용자 지시 파악 → 관련 문서 열람 → 작업 분류(난이도·영향 범위·실패 비용·위험도)와 필요한 조사 → 계획·설계 → 필수 사전 검증 → 실행 → 결과 검수와 필요한 독립 검증 → 최초 요구 충족 판정 → 종료. 단순 작업은 절차를 줄이고, 장시간·고비용 작업은 실제 코드 경로·입력·설정·대안·연쇄 영향을 조사하고 설계를 독립 검증한 뒤 실행한다. 기술 조사는 기존 전문 도구와 대안을 확인하고 원문·코드·로그에 근거한다.

**검증 계약**
- 대상: 코디네이터의 지시 이해·설계·워커 지시·취합·결론, 워커의 실행·보고, 결과물, 하네스 자체.
- 자동 발동: 긴 작업 실행 전, 중요한 변경 후, 완료·효과 없음·원인 아님 같은 중요한 결론 전, 중대한 오류 발생 시.
- 방식: 기계 검수와 기술적 판단을 분리한다. 독립 검증은 원본 근거를 확인하고 반례·대안을 검토한다. 수행자의 자기 확인은 독립 검증을 대체하지 않는다.
- 판정: 실행 여부, 검증 여부, 결론 타당성을 따로 판정한다(R14). 현재 코드·요구·입력·설정·결과물과 검증 근거가 일치해야 한다.
- 면제: 저위험 단순 작업이나 사용자 명시 승인 범위만. 면제·미실행·실패·미확인을 구분하고 면제를 통과로 표시하지 않는다.
- 종료: 같은 문제는 최초 포함 최대 2회(R5). 실패하면 그 단계를 멈추고 원인을 고친 뒤 필요한 부분만 재검증한다. 상한에 닿거나 검증할 수 없으면 미확인 또는 실패로 끝낸다.
- 관문 자체 오류: 고위험 필수 관문은 해당 작업을 차단한다. 일반 참고 검사 오류는 미확인으로 기록하고 가능한 범위에서 진행한다.
- 완료 기준은 코드 수정·테스트 통과가 아니라 사용자 요구와 실제 성공 조건의 충족이다.

**운영 원칙**

1. **O 기존 아키텍처 유지.** 정책 엔진, 네이티브 Hook, 세션·저널, 워커 생명주기, MCP 도구를 기반으로 확장한다. 동일 목적의 기존 기능이 있으면 먼저 쓴다.
2. **내부 실행 통제 우선.** 전역 셸 Shim, 모든 CLI에 강제로 등록하는 Hook, 같은 사건을 여러 경로에서 평가하는 구조를 만들지 않는다. 사건마다 사건 ID와 담당 평가 경로를 하나로 정한다.
3. **불필요한 신규 기능과 중복 구조 금지.** 목적에 기여하는 최소 로직 추가는 허용한다. TH 코드는 그대로 이식하지 않고, 검증된 로직·설계·테스트만 O 구조에 맞게 가져온다(재사용 R2~R4).
4. **강제와 자율의 구분.** 결정 가능한 검사는 코드·정책이 처리하고, 의미 판단이 필요할 때만 모델을 호출한다. 코디네이터의 지시 이행 능력에만 의존하는 구조를 만들지 않는다.
5. **상태 정본은 O DB 하나.** 사람이 읽는 현황·인계 문서(Markdown)는 DB에서 LLM 호출 없이 생성한다. 코디네이터와 워커가 같은 상태를 이중으로 기록하지 않는다. 저널에는 단계 전이와 근거 참조만 남기고 정책 상세 이벤트는 별도로 관측한다.
6. **사용자 개입 최소화와 품질 유지.** 승인 범위 안의 문제는 자율 해결한다. 비용 때문에 필수 조사·독립 검증을 생략하지 않는다.
7. **전체 토큰 최소화.** 목표는 같은 품질의 결과까지 드는 총사용량의 최소화다. 캐시 읽기 자체를 없애려 하지 않고 호출 횟수, 호출당 문맥 크기, 반복 조회, 폴링, 재시도를 관리하며 누적 캐시 토큰과 구독 한도 차감을 구분한다. 작업 분할은 독립 수행이 가능하거나 기존 세션으로 끝내기 어려울 때만 한다. 임계값은 실제 비용과 결과 품질을 비교해 정한다. 항상 주입하는 정보는 목표·범위·필수 정책·금지 조건·문서 지도·성공 조건으로 제한한다. 상세 문서는 필요할 때 조회한다. LLM 폴링, 같은 버전 문서 재주입, 조건 불변 재시도를 하지 않는다. 비용 문제의 원인을 찾으면 같은 구조를 쓰는 모든 경로를 고친 뒤 다시 실행한다.
8. **실제 작동으로 판단.** 설계 의도 → 구현 → 실행 경로 → 발동 기록 → 실제 효과를 대조한다. 정책 등록·HTTP 200·테스트 통과·설치 버전 일치를 실제 차단·작동의 증거로 쓰지 않는다.
9. **회귀 방지.** 기능 하나씩 작게 바꾸고 기존 정상 기능의 회귀를 막는다(R13). 오류·미발동·우회·한도 도달·재시도 경로도 시험한다. 기능 플래그는 부록 B 규칙을 따른다.
10. **실패 관리와 결정 유효성.** 채택·기각된 결정은 이유와 현재 유효성을 확인한다. 문서와 실제 코드가 다르면 불일치를 기록하고 현재 유효한 사용자 결정에 맞춘다. 폐기된 결정은 이력으로 남기고 활성 지침에서 뺀다. 모델의 추론 한계를 완전히 없앨 수 있다고 가정하지 않는다. 일회성 오류는 작업 범위에서 고친다. 반복되면 실행을 멈추고 기존 예방 장치의 미발동·우회·조건 누락을 조사한다. 사과·메모리·규칙 추가만으로 해결됐다고 판정하지 않는다.
11. **재시도와 중단.** 재시도는 조건 변화와 남은 예산이 확인될 때만 한다. 쿼터·rate-limit 오류가 처음 나면 해당 배치를 멈춘다. 사용자 중단, 변경 없는 권한 거부, 완료된 작업, 진척 없는 동일 오류는 자동 재시도하지 않는다. 문제와 관련된 실행만 멈추고 무관한 정상 작업은 계속한다.
12. **배포 구분.** commit, push, merge, 운영 배포를 구분한다. 승인된 버전만 운영에 쓰고, 개발본 변경이 전역 실행에 바로 반영되지 않게 한다. 실행 중 세션은 버전을 유지한다.
13. **외부 구현 채택.** 공식 원문·실제 코드·라이선스를 확인하고 필요한 패턴만 가져온다.
14. **TH 호출 금지.** 신규 하네스 개발 중 TH 기능·스킬·전역 Hook을 실행하지 않는다. TH는 읽기 전용 근거로만 쓴다.
15. **Meta-Harness·GEPA·자가 코드 개선**은 별도 사용자 승인 전까지 보류한다.

## 6. 개발 우선순위

P0~P3 32개 항목의 선행 조건·구현 방법·완료 기준·요구 ID는 `design/requirements.md` 5장이 정본이다.

- **P0 핵심 실행 통제:** 1 적용 범위·세션 격리 → 2 사용자 원문 계약·3 상태 단일 정본 → 4 필수 기능 사용 강제·5 조기 종료 방지 → 6 독립 검증 → 7 토큰·비용·8 컨텍스트 상한 → 9 실행 경로 통제·10 중단·복구.
- **P1** 작업 효율·안정성, **P2** AI 연구개발, **P3** 자가 진단·자가 발전.
- **첫 착수 대상은 P0-1, P0-2, P0-3이다.** 착수 전에 해당 설계를 `design/designs/`에 작성한다.

## 7. 개발 과정의 작업 모델과 토큰 관리 (제품 정책 아님)

- 이 장은 하네스 **개발 과정**에만 적용한다. 완성된 하네스의 모델 라우팅으로 고정하지 않는다.
- **코디네이터:** Sol Medium. 사용자가 세션에서 다른 코디네이터를 지정하면 그 지시가 우선한다. 코디네이터 위에 관리 계층을 두지 않는다.
- **Terra:** 일반 워커. 조사, 일반 구현, 테스트, 문서 분류·취합, 중복·누락 검사.
- **Sol:** 고난도 분석과 구현, 정책 충돌 해결, 문서 체계 설계·최종 확정.
- **Astra:** 핵심 아키텍처·정책 결정이 막힐 때만. 판단에 필요한 쟁점과 근거만 선별해 전달한다.
- 작업 전에 난이도를 분류해 모델을 고른다. 상위 모델을 쓰면 근거를 남긴다. 쉬운 독립 작업은 Terra에 맡기고, 간단한 작업은 직접 처리할 수 있다.
- 작업 전에 전체 토큰 예산을 정한다. 불필요한 워커 생성, 반복 문서 열람, 재조사, 중간 보고, 재취합을 하지 않는다.
- 워커 산출물과 임시 결과는 저장소 밖 지정 산출물 폴더에 두고, 보고할 때 전체 경로를 밝힌다.

## 8. 구현 완료 기준과 미확인 사항

- 기능 구현은 `design/requirements.md`의 해당 요구 완료 조건과 P 항목 완료 기준을 모두 충족하고, 실제 실행에서 발동·효과 근거를 남겼을 때 완료다. 코드 병합·테스트 통과·정책 등록만으로 완료 처리하지 않는다.
- 미확인 요구(C13·L10·M13·M14·M15)와 미결 결정(OD-1~OD-5)은 `design/requirements.md`, `design/decisions.md`에서 관리하며 사실로 취급하지 않는다.

## 9. 문서 지도

모든 문서를 매번 읽지 않는다. 작업에 해당하는 행의 문서만 필요한 시점에 연다. "갱신"은 해당 문서를 고쳐야 하는 조건이다.

| 문서 | 목적 | 열람 대상 | 필수 열람 조건·시점 | 갱신 조건 |
|---|---|---|---|---|
| `AGENTS.md` (이 파일) | 단일 정책 정본 | 모든 코디네이터·워커 | 작업 시작 시 관련 장 | 사용자 결정·정책 변경(동시에 `design/decisions.md` 기록) |
| `design/requirements.md` | 요구·상태·우선순위·완료 조건·결함(HK) 정본 | 코디네이터, 구현·검증 워커 | 지시서 작성 전, 구현 착수 전, 완료 판정 전 | 구현·검증 완료, 결함 발견·해결, 우선순위 변경 |
| `design/decisions.md` | 확정 결정(HD)·미결(OD)·이력 | 코디네이터, 설계 워커 | 설계 변경 전, 의도된 동작을 바꾸려 할 때, push·merge 전 | 결정 신설·변경·폐기 |
| `design/designs/` | 신규·보완 기능 설계 | 해당 기능 구현·검증 담당 | 해당 기능 코드를 고치기 전 | 설계 변경, 구현과 불일치 발견 |
| `design/analysis/` | 조사 원본(요구 원문, O 조사, TH 재사용, 장애 재발, 계약 원문, 엔진·TH 감사, 인계) | 근거를 확인할 때만 | 정본 문서의 근거 위치를 확인할 때 | 수정하지 않음(정정은 정본 문서에 반영) |
| 부록 B (이 파일) | 저장소 기여 규칙 | 코드를 바꾸는 모든 주체 | 커밋·PR·테스트·기능 플래그 작업 전 | upstream 갱신 시 원문 동기화 |
| `CONTRIBUTING.md` | 기여 절차 | 코드를 바꾸는 주체 | 커밋·PR 전 | upstream 관리 |
| `tests/README.md`, `tests/_helpers/README.md` | 테스트 작성 규칙·헬퍼 | 테스트 작성자 | 테스트 추가·수정 전 | upstream 관리 |
| `docs/POLICIES.md` | O 정책 엔진 명세 | 정책·실행 통제 담당 | P0-1·4·7·9 작업 전 | O 기능 변경 시 |
| `docs/session-journal.md` | 저널 명세 | 상태·생명주기 담당 | P0-3·5 작업 전 | O 기능 변경 시 |
| `docs/session-compaction.md`, `docs/MEMORY.md` | 압축·메모리 | 컨텍스트 담당 | P0-8, P1-17 작업 전 | O 기능 변경 시 |
| `docs/QUEUE_STEER_DESIGN.md`, `docs/session-messaging-tool-boundary.md` | 실행 중 입력·메시지 경계 | 원문 계약 담당 | P0-2 작업 전 | O 기능 변경 시 |
| `docs/runner-recovery-measurement.md`, `docs/network-resilience.md` | 복구·네트워크 | 복구 담당 | P0-10, P1-16 작업 전 | O 기능 변경 시 |
| `docs/harness-diagnostics.md`, `docs/omni-upgrade-design.md` | 하네스 진단·업그레이드 | 실행 경로·배포 담당 | P0-9, P1-19, P3-32 작업 전 | O 기능 변경 시 |
| `designs/` (예: `FEATURE_FLAGS.md`, `CLI_CONTRACT.md`, `OBSERVABILITY.md`) | O 기존 아키텍처·설계 | 해당 영역 담당 | 관련 O 구조를 바꾸기 전, 기능 플래그 추가 전 | upstream 관리 |
| `feature-map/README.md` 및 해당 맵 | 실제 기능 접근 경로·사용자 동작 | 기능 확인·검증 담당 | 사용자 동작을 확인할 때(브라우저 검증 금지 규칙은 부록 B) | upstream 관리 |
| `omnigent/spec/AGENTSPEC.md`, `docs/AGENT_YAML_SPEC.md` | 에이전트 실행 명세 | 에이전트·정책 구성 담당 | agent spec·guardrails 변경 전 | upstream 관리 |
| `omnigent/server/DBSPEC.md` | DB 스키마 | 상태 정본 담당 | P0-3, P1-13 작업 전 | upstream 관리(스키마 변경은 별도 승인) |
| `omnigent/llms/LLMCLIENT.md` | LLM 클라이언트·재시도 | 비용·재시도 담당 | P0-7, P1-16 작업 전 | upstream 관리 |
| `omnigent/resources/skills/` | O 내장 Skill 절차 | 해당 Skill을 쓰거나 고치는 주체 | Skill 수정 전 | upstream 관리 |
| `specs/`, `dev/` (하위 `*-agent/AGENTS.md` 포함) | O 기존 명세·개발 에이전트 절차 | 해당 디렉터리 작업 주체 | 해당 디렉터리 작업 시 | upstream 관리 |
| 하위 디렉터리 `AGENTS.md` (`tests/e2e`, `tests/integration`, `web/electron`, `omnigent/onboarding/agent`, `.github/triage_v2`) | 디렉터리 범위 작업 규칙·에이전트 지시 | 해당 디렉터리 작업 주체 | 해당 디렉터리 파일을 고칠 때 | upstream 관리. 이 파일과 충돌하면 이 파일 우선 |
| `*.ko.md` (예: `AGENTS.ko.md`) | upstream 문서의 한국어 번역 참고본 | 사람 독자 | 필요할 때 | 원문 변경 시. 정책 정본 아님 |


---

# 부록 B. Omnigent 저장소 기여 규칙 (upstream 원문)


Guidance for AI agents (Claude Code, Copilot, Cursor, etc.) working in this
repository. See `CONTRIBUTING.md` for the full contributor workflow.

### Reuse and design

- Search for and reuse existing helpers before adding code. Refactor an existing
  implementation if that avoids duplication.
- Use descriptive names; avoid unexplained abbreviations and single-letter names.

### Test changes

Before adding test setup, read [the test guide](tests/README.md) and
[primitive catalog](tests/_helpers/README.md), then inspect the nearest scenario.
Reuse sufficient coverage unchanged or extend a compatible scenario. Keep input
matrices at the lowest reliable layer; retain E2E for distinct process, transport
or browser boundaries. Reuse primitives with explicit caller inputs and keep
faults and assertions in the test. Explain new setup or a separate E2E in the
PR's Test Plan (Repro uses `evidence`; Resolve uses `test_audit`). Count helper changes in
test LOC; fewer lines alone do not establish adequate coverage.

- Add a unit test for non-trivial functions, methods, and exported APIs. Add
  coverage when changed behavior needs it.
- Standalone local tests are optional, not a prerequisite for every commit or
  push. When a behavior change needs an additional local check, use only the
  smallest directly relevant non-browser test. Follow the proportional rules
  below for styling changes and document unrelated failures in the PR.

### Stay focused and keep verification proportional

- Complete the requested change directly. Do not add unsolicited cleanup,
  unrelated refactors, documentation edits, audits, or adjacent behavior work.
- For small, reversible UI styling changes (colors, opacity, blur, radius,
  spacing, and shadows), do not automatically add or run tests, type checks,
  builds, linters, browser checks, or other proactive verification.
- For behavior changes that need verification, use the smallest directly
  relevant local check. Do not expand into broad suites, viewport/scroll
  investigations, or unrelated regression checks without a concrete need.
- Do not repeat checks for successive styling tweaks after the shared
  implementation has already been validated.
- Follow explicit requests to stop or skip checks immediately. Required commit
  and push hooks still run when committing or pushing; never bypass them.
- During authorized PR fixes, commit and push each completed fix promptly after
  the required hooks pass. Do not hold fixes locally while waiting for other CI
  results or run extra local tests solely as a prerequisite to pushing.

### Feature flags

When adding or changing a feature flag, authors and reviewers must check that it:

- Turns on and off live, without a restart. Read the flag at the point of use,
  never cache it at startup, and stop background work when it turns off.
  Work may start at the next natural trigger after it turns on.
- Is safe in a mixed fleet of servers, runners and hosts on older and newer code.
  No rollout or rollback step may assume every process has the new code.
- For a default-off gate, adds no load while off: no new loops, timers, polling,
  work on every request, connect or message of a hot path, or work that fans out
  to everything a runner, host or user owns; no pool, executor, concurrency or
  connection sizing, or unbounded reads. The off path adds none of that load and
  keeps existing protections. A bounded primary-key read on a path that already
  queries isn't new load.
- Is described in the PR body: say which kind of change this is and why, name each
  flag and its default, what runs when it is on (including frequency and queries
  per pass), and how the off path and mixed-fleet behavior were checked.

A safe change can be validated locally. An unsafe change has a production effect
tests cannot fully show: more database load, more connections, or new or repeated
calls to other services. Adding a column of a like kind to an indexed query is
safe; adding a join to a table that grows at a different rate, or making the same
call twice on most requests, is unsafe. Choose among three kinds:

- A small safe change needs no gate: in-memory or text changes, or validation;
  error or status codes, or one-off startup queries; per-process client code;
  tests, docs or CI; or code that already does nothing while its feature is off.
- A larger safe change, built over several PRs or likely to interact with later
  work, may use one default-on check in a single central place, so the whole
  feature can be turned off later without reverting other changes. Its off path
  must still work and be tested.
- An unsafe change needs one default-off check at a single choke point before
  any new load runs. Code behind an existing live default-off check before any
  I/O is already gated; a check that only says the feature might be on is not
  enough.

Keep one gate per feature, reusing an existing flag where one fits. Deployments
may group gates under one runtime switch, but upstream code must not depend on
that grouping. The live on/off, mixed-fleet and PR-body rules apply to every gate.
Schema changes roll out separately and need approval. State their deploy order;
migrations cannot be flagged, but code using the new schema must be gated.

### Dependency changes

When raising a dependency floor or adding a dependency, keep it installable from
package mirrors that embargo new releases (see the dependency notes in
`CONTRIBUTING.md`) and run `just check-internal-mirror` when you can reach the
Databricks PyPI proxy. If a mirror lacks the version you need, keep the floor
below it and pin the newer release only in `uv.lock`; do not work around the
mirror with a local or temporary index. Never add the `dependency-floor-approved`
label yourself; a human maintainer adds it after checking the mirror.

### Committing

New text and filenames must follow the reference policy in
`dev/lint/lint_reference_policy.py`. Use generic names and reserved example
domains, including in tests and fixtures; do not add deployment-specific
identifiers or access instructions. The local `reference-policy` hook checks
staged changes and pushed commits; CI checks the branch diff. Push checks require
a complete revision range and fail if it is unavailable. Do not add suppressions
or expand exemptions to make a change pass.

The `pre-commit` hooks are the local gate, and CI runs the same checks. They
run on `git commit` and again on `git push` only after they are installed:
`just ensure` does that (or `just hooks` on its own), once per clone. Worktrees
share the clone's `.git`, so one install covers them all.

- Never pass `--no-verify`. A hook failure is a finding to fix, not a gate to
  skip; the push hook will fail on the same commits anyway.
- Files written through shell heredocs or scripts are unformatted until a hook
  or `just lint` touches them. Let the required formatting hooks validate them;
  a duplicate standalone Prettier run is not required before pushing. If a
  manual check is needed, read its exit code rather than grepping hook output.
- To check by hand, `just lint` runs the hooks over staged files and
  `just lint-all` over the whole tree. Fix what they report, re-stage, commit.

### Local development shortcuts

Use `just` for common tasks; run `just --list` for grouped recipes.

- `just ensure` — install/check prerequisites, including the git hooks
- `just run-ios` / `just run-android` — build/run mobile apps
- `just dev` / `just dev-mobile` — start the omnigent dev pod
- `just dev ui` — run only this checkout's UI against an existing server
  (`--server <url>`, `--prod` for the production build, `--https` for HTTP/2)
- `just electron-dev` / `just electron-build` — Electron desktop shell
- `just lint` / `just lint-all` — run pre-commit; `just hooks` — install the git hooks
- `just normalize-locks` — rewrite lockfile registries to PyPI/npmjs.org

#### Local development database

- Always use the shared `~/.omnigent/chat.db` when starting or reusing a local
  Omnigent development backend, unless the user explicitly requests isolated data.
- Reuse a healthy backend using that database when available. Otherwise pass
  `--database-uri "sqlite:///$HOME/.omnigent/chat.db"` explicitly to
  `uv run --no-sync omnigent server`; do not let worktree-specific state or the
  default `omnidev` pod select a separate database.
- For `server --background`, set
  `OMNIGENT_DATABASE_URI="sqlite:///$HOME/.omnigent/chat.db"` in the environment;
  the background launcher does not forward the `--database-uri` option.
- Point the frontend and host at the same backend, and verify the backend's
  resolved database URI before reporting that the development servers are ready.
- Automated tests retain their isolated databases.

#### No proactive browser-based verification

- Do not run browser-based verification: no manual browser interaction,
  Playwright or other browser E2E runs, browser screenshots, or recordings.
  Only an explicit user request for browser verification in the current task
  authorizes an exception. This prohibition takes precedence over browser-drive
  guidance in feature maps and other repository documentation.
- Standalone local tests, type checks, builds, and linters are optional. Prefer
  required Git hooks and GitHub CI; use a focused non-browser local check only
  when it is needed to diagnose or validate the requested change.
- Reading CI logs and artifacts or updating existing browser-test source does
  not authorize launching a local browser or rerunning browser tests locally.

### Pull requests

When you open a pull request, fill in the repo's PR template at
`.github/pull_request_template.md` (case-sensitive on Linux — note the lowercase
filename). Keep every section and checkbox row so reviewers can skim them,
except the optional Changelog section as described below.

- **Summary** — what changed and why.
- **Test Plan** — how you verified it.
- **Demo** — a **video or images** showing the change. Expected on contributor
  PRs for UI / frontend changes (check the "UI / frontend change" box under
  *Type of change*) so reviewers can see the new behaviour without checking out
  the branch. Use `N/A` for non-visual changes.
- **Type of change** / **Test coverage** — check all that apply (at least one
  each).
- **Coverage notes** — required if you checked "Manual verification completed"
  or "Not applicable".
- **Release notes** — choose exactly one Yes/No checkbox and keep both rows.
  Choose Yes only for outstanding user-facing features, bug fixes, UX changes,
  and breaking changes. Breaking changes must choose Yes. Features behind a
  feature flag are eligible only once the flag is enabled for users. Choose No
  for small fixes or improvements, features behind disabled flags, and internal
  changes with no user impact. This is the author's recommendation for
  maintainers curating the release notes.
- **Changelog** — if Release notes is Yes, write one line describing the change
  for users, including compatibility impact for breaking changes. If No, delete
  this section; the complete changelog still credits the PR using its title.

Generate the description from the actual diff and this session's context — lead
with the motivation, then the change. Don't pass a `--body` that skips these
sections.

#### Demo media

Do not commit screenshots or recordings created only as PR or issue evidence.
Upload them as GitHub attachments and embed the attachment URLs in the PR's
Demo section or issue comments. Keep local captures outside the tracked tree,
and redact private data before uploading.

Commit media only when it serves maintained documentation, product assets, or
test baselines, not merely to obtain a public demo URL. If attachment upload is
unavailable, explain the limitation and ask for help instead of committing the
files as a workaround.

### Finishing a task

When you finish a task, print instructions to the user on how to test it: the
commands to run, the inputs to provide, or the steps to reproduce so they can
verify the result themselves. Prefer verification that is best performed by a
human, such as concrete manual behavior checks, rather than only listing unit
test commands. Don't leave the user guessing how to confirm the work — tell
them exactly what to do.

For web UI changes, give the user these commands to run themselves, from the
checkout or worktree that has the change:

- `just dev ui` (or `just dev ui --server <url>`) when only `web/` changed: it
  runs this checkout's UI against a server they already use. Use `just dev`
  when the server or host changed too. Add `--prod` when the behavior depends on
  the production build (bundling, load performance) and `--https` when it
  depends on HTTP/2 (for example, many streams to one origin).
- For a flag listed in `OVERRIDABLE_UI_FEATURES`
  (`web/src/lib/uiFeatureOverrides.ts`), tell them to turn it on for their
  browser: ⌘K (Ctrl+K) → **Override UI feature flag…** → the flag → On. If that
  command is missing, search ⌘K for **Enable feature preview: new QuickPick
  command palette** first. Other flags need `OMNIGENT_FEATURES` on the server
  (see `designs/FEATURE_FLAGS.md`).

Use `feature-map/README.md` and the relevant maps as references for user-facing
behavior, following the local-code-only verification preference above.

### Deprecating features

When deprecating a feature, note the version in which it is expected to be
removed so we can clean it up when that version ships. Call out the deprecation
version in code (e.g. a `@deprecated` tag or comment naming the target release)
and in the PR/commit description, so there's a clear marker to act on later.

### Code comments

Keep comments short and focused on the code, not on the change history.

- **Keep them brief** — prefer one or two lines. Avoid comments longer than
  three lines; if you need more, the code likely needs refactoring or a doc
  string, not a wall of inline commentary.
- **Describe the scenario, not the PR** — explain *what* the code handles or
  *why* it exists, in terms a future reader needs. Don't reference PR numbers,
  issue numbers, or ticket IDs (e.g. `#1646`, `fixes JIRA-123`); the scenario
  should be clear without chasing external links.

### Database query names

Application stores use `make_named_managed_session_maker` and give every
session a stable semantic operation name. The session-level name must describe
the caller's intent rather than repeat SQL syntax; use a nested
`query_name_scope` only when one transaction needs distinct names for important
subqueries. Because the named session covers implicit flush and commit, don't
add an explicit `flush()` only to make a query name observable.

### Framework-owned instructions

Keep runtime lifecycle and metadata instructions separate from portable agent
instructions:

- Agent-spec and per-request instructions are user-authored. Framework-owned
  instructions are additive runtime behavior and are appended after them in
  `omnigent/runtime/prompt.py`.
- Keep the canonical instruction text and lifecycle gate in the owning framework
  module. Harness adapters should only transport the composed instructions; do
  not duplicate policy across adapters or add lifecycle metadata to `AgentSpec`.
- If framework instructions grow beyond a small ordered list, introduce a
  structured `FrameworkInstructions` value at the prompt-composition boundary.
