# 기능별 설계 (신규·보완 기능)

신규 하네스에 추가하거나 보완하는 기능의 상세 설계를 한 기능당 한 파일로 둔다. Omnigent 기존 기능의 상세 문서는 다시 쓰지 않는다. 기존 문서와 소스를 참조하고, 바꾸거나 보완할 부분만 적는다. 같은 기능의 상세 명세를 여러 문서에 중복으로 쓰지 않는다.

설계 문서는 구현 착수 전에 작성하고, 확정되면 `AGENTS.md` 7장 문서 지도에 경로와 열람 조건을 등록한다.

## 필수 항목

1. 목적과 관련 요구(`design/requirements.md`의 ID, HK, 기존 계약 R/C1)
2. O 기존 기능과의 관계: 참조 문서·소스 위치, 그대로 쓰는 부분과 바꾸는 부분
3. 현재 문제와 부족한 부분(근거: 파일:행 또는 `design/analysis/` 위치)
4. 변경 대상과 책임 범위(담당 모듈 하나, 사건당 평가 경로 하나)
5. 실행 흐름과 발동 조건
6. 기능 간 의존성(선행 P 항목)
7. 예외·실패 처리(정책 평가 실패, 관문 자체 오류, 재시도·중단 조건)
8. 토큰 소비 영향(추가 호출·주입량, 상시 부하 여부, 기능 플래그 필요성 — `AGENTS.md` 6장·`designs/FEATURE_FLAGS.md`)
9. 검증 방법과 완료 기준(실제 발동 증거 포함, 회귀 범위)

## 예정 설계 (P0, 작성 전)

| 파일(예정) | P | 참조할 O 기존 문서 |
|---|---|---|
| `scope-and-session-isolation.md` | P0-1 | `docs/POLICIES.md`, `designs/FEATURE_FLAGS.md`, `designs/CLI_CONTRACT.md` |
| `user-instruction-contract.md` | P0-2 | `docs/QUEUE_STEER_DESIGN.md`, `docs/session-messaging-tool-boundary.md` |
| `state-source-of-truth.md` | P0-3 | `docs/session-journal.md`, `omnigent/server/DBSPEC.md`, `feature-map/session-orchestration.md` |
| `required-feature-enforcement.md` | P0-4 | `docs/POLICIES.md`, `omnigent/spec/AGENTSPEC.md` |
| `completion-gate.md` | P0-5 | `docs/session-journal.md` |
| `independent-verification.md` | P0-6 | `feature-map/session-orchestration.md` |
| `token-and-budget-control.md` | P0-7 | `docs/POLICIES.md`, `omnigent/llms/LLMCLIENT.md` |
| `context-limit-and-rollover.md` | P0-8 | `docs/session-compaction.md`, `docs/MEMORY.md` |
| `execution-path-control.md` | P0-9 | `docs/harness-diagnostics.md`, `docs/POLICIES.md` |
| `interruption-and-recovery.md` | P0-10 | `docs/runner-recovery-measurement.md`, `docs/network-resilience.md` |

P1~P3 설계는 해당 단계 착수 시 같은 형식으로 추가한다.
