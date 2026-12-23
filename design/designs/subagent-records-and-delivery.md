# 워커 기록·결과 전달 보완 (HK-07, HK-11~17)

## 1. 목적과 관련 요구
- 결함: HK-07, HK-11, HK-12, HK-13, HK-14, HK-15, HK-16, HK-17 (`design/requirements.md` 6장)
- 요구: A07, B04, E04, E11, E13, H01, I03, I04, I09, I12, J09, K01~K03, K06, K08, K11, K12
- 근거: `design/analysis/기록전달검증.md`

## 2. O 기존 기능과의 관계
기존 spawn → 자식 세션 → 결과 → 큐(inbox) → wake → `sys_read_inbox` 경로와 저널·세션 DB를 그대로 쓴다. 새 테이블·API·스키마·감시 프로세스는 만들지 않는다. 바꾸는 범위는 runner의 결과 포맷·전달 표시·wake 조건, spawn의 입력 구성·권한 기본값, 그리고 이미 선언돼 있는 저널 종류 `dispatch`·`dispatch_result`의 기록이다.

## 3. 변경 설계
| 결함 | 변경 | 위치(책임 모듈) |
|---|---|---|
| HK-17 | spawn에서 권한 모드를 생략하면 부모 세션의 현재 권한 모드를 상속한다. 부모보다 넓은 권한은 주지 않는다 | spawn 경로(`tools/builtins/spawn.py`, `runner/tool_dispatch.py`) |
| HK-07 | 자식 첫 입력 끝에 프레임워크 블록을 붙인다: 부모가 이번 턴에 받은 사용자 메시지 원문(대화 항목 참조 포함, 상한 4,000자, 넘으면 조회 안내). 부모가 쓴 지시는 바꾸지 않는다 | spawn 입력 구성 |
| HK-11 | API 상태값(completed/failed/cancelled)은 그대로 둔다. 모델에 전달하는 문구에만 세부 상태를 표시한다: 출력 없음 → "incomplete (no output)", 승인 대기·종료 전 보관 → "cancelled (closed before finishing)", 비네이티브 idle 추정 완료 → "completed (unconfirmed idle)" | runner 결과 포맷(`runner/tool_dispatch.py`), 상태 판단(`runner/subagent_work.py`, `runner/app.py`) |
| HK-13 | 상한 12,000자는 유지한다. 넘으면 앞부분+끝부분을 보존하고 가운데를 생략한다. 생략 표시에 전문 조회 경로를 넣고, 자식이 바꾼 파일 목록을 얻을 수 있으면 함께 전달한다 | runner 결과 포맷 |
| HK-12 | 결과가 실제로 부모 도구 결과로 반환된 뒤에만 수신 영수증을 남긴다. 반환 전에 턴이 실패하면 재전달한다 | `_drain_inbox`·영수증 기록 |
| HK-15 | wake 시점에 받을 결과가 없으면(이미 수거됨) 부모 턴을 열지 않는다. 이미 닫힌 자식의 승인 해소 알림으로 부모 턴을 열지 않는다 | runner wake 경로(`runner/app.py`) |
| HK-14·16 | 서버가 자식 생성 시 부모 저널에 `dispatch`(자식 id, agent, 제목, 모델·effort·권한, 지시 길이)를, 결과 반환 시 `dispatch_result`(상태, 실행 시간, 자식 토큰·비용, 출력 길이·잘림 여부)를 기록한다. 이 두 종류는 "Omnigent만 기록"으로 이미 선언돼 있다 | 서버 저널(`server/session_journal.py`)과 자식 생성·반환 지점 |

## 4. 실행 흐름과 발동 조건
spawn(권한 상속·원문 블록) → 자식 생성(dispatch 저널) → 자식 종료(세부 상태 판정) → 결과 포맷(앞뒤 보존) → 큐 → wake(받을 결과가 있을 때만) → `sys_read_inbox` 반환 후 영수증 → 결과 반환 이벤트(dispatch_result 저널).

## 5. 의존성
HK-17·HK-07(입력) → HK-11·HK-13(결과 형식) → HK-14·HK-16(기록) → HK-12·HK-15(전달·wake).

## 6. 예외·실패 처리
- 저널 기록 실패는 위임과 전달을 막지 않는다. 경고만 남긴다.
- 원문을 찾지 못하면 블록을 생략하고 이유를 로그에 남긴다.
- 권한 모드를 상속할 수 없으면 기존 기본값을 쓴다.

## 7. 토큰 영향
- spawn 1회당 원문 블록이 최대 4,000자 늘어난다.
- 결과 상한은 그대로다.
- 불필요한 wake 턴을 줄여 부모 호출이 감소한다.
- 저널 기록은 위임 1회당 DB 쓰기 2건이며, 모델 호출은 없다.

## 8. 검증과 완료 기준
결함별 단위 테스트를 추가하고, 기존 서브에이전트 e2e 7개와 단위 테스트 193개(`design/analysis/기록전달검증.md` 참조)가 회귀 없이 통과해야 한다. 그다음 모의 LLM e2e로 통합 시나리오를 확인한다:
- 원문 블록이 자식 입력에 들어간다
- 권한을 상속한다
- 세부 상태 문구가 나온다
- 13,000자 결과의 앞뒤가 보존된다
- 저널에 dispatch·dispatch_result가 남는다
- 이미 수거된 경우 wake 턴이 없다

## 9. 구현 결과 (2026-12-17)
- 구현 위치:
  - `runner/tool_dispatch.py`: 결과 포맷·앞뒤 보존, 원문 블록, drain 영수증 지연
  - `runner/subagent_work.py`·`runner/app.py`: status_detail, 빈 inbox wake 생략
  - `runtime/subagent_block_notifier.py`: 닫힌 자식 알림 차단
  - `server/scheduled/harness_settings.py`: 교차 하네스 권한 상속
  - `server/subagent_activity.py`·`entities/session_journal.py`·`stores/session_journal_store.py`: dispatch 저널
- 설계와 달라진 점:
  - 원문 블록은 혼합 버전 서버 호환을 위해 레거시 메시지 상한(8,000자)을 넘으면 생략한다.
  - 권한 상속은 서버의 기존 결정 지점(`creator_session_launch_options`) 한 곳에서 한다.
- 검증:
  - 관련 단위 테스트 967개와 추가 2개 통과
  - 서브에이전트 e2e 7개 통과
  - 모의 LLM 통합 e2e 1개로 HK-07·11·13·14·16 확인, HK-15는 정황 확인
  - 근거: `~/다운로드/생성물/HK수정_20261217/`
- 남은 항목: `design/requirements.md` HK-07·11·12·13·15·16·17의 "미해결"·"남은 창".

### HK-15 예약된 알림의 유효성

예약 후 전송 직전과 재시도 시 미수거 항목의 자식 핸들과 작업별 알림 키를 함께 비교한다. 같은 자식이 새 작업을 받더라도 이미 수거한 작업의 알림을 다시 보내지 않는다. 전송이 시작된 뒤의 수거와 경합하는 경우에는 이미 보낸 요청을 취소하지 못한다.

복구 알림을 생략할 때는 직전에 전송된 작업 키도 확인한다. 문구와 대기 개수가 같아도 직전 알림에 포함되지 않은 새 작업은 깨운다. 같은 작업에 대해 이미 전달된 동일 알림은 억제한다.
