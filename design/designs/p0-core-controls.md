# P0 핵심 통제 (harness_controls)

## 1. 목적과 관련 요구
- P0-1~P0-10 (`design/roadmap.md`)과 관련 결함 HK-01~HK-04, HK-07~HK-12, HK-14 (`design/requirements.md`)
- 근거: `design/analysis/omnigent-current-state.md`, `design/analysis/기록전달검증.md`, `design/analysis/Omnigent-장애재발조사.md`

## 2. 원칙
- **단일 관문:** 새 강제 동작은 모두 릴리스 플래그 `harness_controls`(기본 Off, `OMNIGENT_FEATURES`) 하나 뒤에 둔다. 꺼져 있으면 기존 동작과 같다.
  - 세션 단위 끄기는 기존 session label·override를 쓴다(C12).
  - 단, 명백한 결함 수정(HK-04 예산 등록 실패 후 자식 시작)은 관문 없이 고친다.
- **재사용:** 정책 엔진(필수 가드 결합 지점 `runtime/policies/builder.py`), 네이티브 Hook(Stop), 세션 저널(plan·status), inbox·자식 상태, 기존 비용 정책을 쓴다. 새 Shim·감시 프로세스·스키마·API는 만들지 않는다.
- **조건부 강제:** 기계적으로 판정할 수 있는 조건만 막는다. 같은 턴에서 차단은 최대 2회까지 하고(R5), 그 뒤에는 기록만 하고 통과시킨다. 판정 오류가 나면 통과시키고 기록한다(정상 작업 차단 방지).

## 3. 항목별 설계
| P0 | 변경 | 위치 | 관문 |
|---|---|---|---|
| 1 적용 범위 | 플래그가 켜지면 harness 통제 정책 묶음을 관리 세션의 정책 엔진에 기본 결합한다. 루트 상속으로 자식에게도 적용된다. 세션 label로 끌 수 있다. 순정 CLI에는 손대지 않는다 | `runtime/policies/builder.py`, `policies/builtins/` | O |
| 2 원문 계약 | HK-07 남은 경로(관리 배치 `initial_input`, config_path)에도 원문 블록을 붙인다 | `runner/tool_dispatch.py` | X(기존 동작 확장) |
| 3 상태 정본 | native 완료 대기 분기에서도 `dispatch_result`를 남긴다(HK-14 예외) | `server/subagent_activity.py` | X |
| 4 필수 기능 | 필수 단계는 저널 plan의 단계로 선언한다. 미완료 필수 단계가 있으면 5의 완료 관문이 막는다. plan이 없으면 강제하지 않는다 | 5와 같음 | O |
| 5 조기 종료 | 네이티브 Stop Hook에서 다음 조건이면 응답 종료를 막고 이유를 전달한다: (a) 실행 중인 자식이 있거나 전달됐지만 읽지 않은 결과가 있음 (b) 활성 plan에 done이 아닌 단계가 있음(failed·blocked 포함) | `harnesses/*_native/hook.py`, Stop 정책 평가 | O |
| 6 독립 검증 | plan의 검증 단계가 failed면 5가 완료를 막는다. 같은 단계의 반복 실패는 2회 차단 후 통과·기록한다. 검증자 입력에는 2의 원문 블록이 들어간다 | 5와 같음 | O |
| 7 비용 | 자식 예산 정책 등록이 실패하면 자식을 시작하지 않는다(HK-04) | `runner/tool_dispatch.py` | X(결함 수정) |
| 8 컨텍스트 상한 | 압축이 실패하거나 발동하지 않을 때도 상한을 강제하는 최소 경로를 찾는다(HK-09). 불가하면 근거를 남긴다 | `runtime/compaction.py` | O |
| 9 실행 경로 | 셸 내부 자손·백그라운드는 기존 sandbox·프로세스 관리 범위 안에서만 다룬다. 새 가로채기는 만들지 않는다. 최소 조치가 가능하면 관문 뒤에 두고, 불가하면 결정 필요로 기록한다 | `inner/os_env.py`, `runtime/harnesses/process_manager.py` | O |
| 10 중단·복구 | 자손 프로세스 잔존(HK-08)을 안전하게 정리하는 최소 경로를 찾는다. 사용자 중단 후 자동 재개 금지와 완료 단계 재실행 금지는 기존 동작을 검증한다 | `runner/_zygote.py`, `process_manager.py` | O |

## 4. 결정 (OD 해소)
- **OD-1:** 같은 문제의 차단·검증 상한은 2회이고, 상한에 닿으면 통과시키되 "미확인"으로 기록한다(재정의 문서 기준).
- **OD-2:** 3계층은 (1) 기계 상태(plan 단계·자식 상태), (2) 근거 연결(저널 dispatch·dispatch_result, 결과 참조), (3) 모델 판단(검증 워커)이다. 하네스는 (1)과 (2)만 강제한다.

## 5. 예외·실패 처리
- 관문 판정이 실패(예외·조회 실패)하면 차단하지 않고 기록한다.
- 차단 사유는 모델이 읽을 수 있게 한 줄로 전달한다.

## 6. 토큰 영향
- 플래그가 꺼져 있으면 추가 비용이 없다.
- 켜져 있으면 Stop 1회당 DB 조회가 상수 개(저널 plan 1회, 자식 상태 1회) 늘어나고, 차단 시 짧은 사유 문장이 추가된다.

## 7. 검증과 완료 기준
- 항목별 단위 테스트: 플래그 켜짐·꺼짐 모두
- 기존 회귀: 서브에이전트·정책·저널·hook 관련
- 격리 e2e(모의 LLM)로 확인:
  - 관리 세션과 자식에서 DENY가 실제로 동작하는지
  - Stop 관문이 미완료 plan과 실행 중 자식을 막는지
  - 상한 2회 뒤 통과·기록되는지
  - 예산 등록 실패 시 자식이 시작되지 않는지
- 플래그를 끄면 기존 e2e 결과와 같아야 한다.
