# Prime Agent 통합 설계 · 2026-12-23

비교 기준은 [Prime Agent 고정본](https://github.com/PrimeIntellect-ai/prime-agent/tree/b386e18e8d4f3e261cdee2a0d4790a2eceaee0cd)과 Omnigent a5a927c41d 위의 12월 22일 로컬 변경이다. Prime 경로는 prime-agent-runtime/src/rlm 기준이다. [기존 실험](prime-experiment.md)의 토큰 수는 아래 변경의 효과 측정에 쓰지 않는다.

| 분류 | Prime 원본 | Omnigent 접점과 판단 |
|---|---|---|
| 부분 이식 | __init__.py:381–462 spawn_many | 명시적인 일괄 입력에서만 전체 사전 검사, 세마포어 안의 실패 검사, 입력 순서 보존을 적용한다. MIT 원문과 원저작자 표시를 보존한다. |
| 기존 기능 활용 | board.py:97 claim | server/task_claim.py와 [트리 선점](task-claim.md)이 역할·키·영수증을 관리한다. 별도 TTL 저장소를 두면 실행 중 중복 선점 위험이 있다. |
| 기존 기능 활용 | file_guard.py:102,185 | policies/builtins/harness_controls.py와 server/verification_files.py가 로컬 문서 및 검증 의존성을 재확인한다. Prime의 커널별 편집 직전 검사는 셸과 원격 변경을 포괄하지 않는다. |
| 자체 구현 | repl.py:945,985 및 skills/rlm-review-evidence | 본문 재전송 억제는 tools/builtins/os_env.py의 versioned_read_result와 runner/tool_dispatch.py에서 처리한다. 검증 판정은 저널과 stop_gate에 남긴다. 원격 변경 감지는 별도 러너 증거 계약이 필요하다. |
| 이번 범위 제외 | Rust 호스트, 영속 REPL, 재귀 위임 및 객체 복원 | 별도 실행기와 직렬화 상태가 세션 권한·비용·복구 경로를 분리한다. 기존 압축과 저널을 유지한다. |

## 1차 적용 경계

tools/builtins/spawn.py의 sys_session_send는 각각 독립된 호출이다. 도착 시각으로 묶으면 다른 작업까지 중단할 수 있다. 먼저 dev/benchmarks에 명시적인 목록을 받는 어댑터를 두고 기존 러너·서버와 연결해 검사한다. 운영 도구를 추가하거나 개별 정책 평가를 묶지 않는다.

- 입력은 선언된 agent, 명시적 work 또는 verify 키를 포함한 title, 텍스트 args로 제한한다. 전체 요청을 복사하고 형식과 역할별 키 중복을 첫 호출 전에 검사한다. 서버의 동시 선점 판정은 그대로 둔다.
- 한도는 동시 접수 요청 수다. 실행 중인 자식 수나 모델 비용 한도로 해석하지 않는다. 기본 직렬, 병렬은 명시한 경우만 허용한다.
- 첫 거부, 한도 오류, 응답 해석 실패나 예외가 관측되는 즉시 대기 건의 진입을 막는다. Prime처럼 접수 중인 요청까지 취소하면 실제 생성 여부를 놓칠 수 있어 이미 전송한 건의 응답을 수집한다. 성공 핸들·실패 원문·미전송을 구분한다. 외부 취소는 전파하고 자동 재시도하지 않는다.
- 시험 기준은 잘못된 마지막 입력에서 전송 0건, 병렬 실패 직후 대기 건 0건 진입, 늦은 성공 보존, 실제 러너의 409 이후 다음 작업 미전송이다. 모델 호출은 필요 없다.

## 다음 관문

운영 노출 전에는 개별 정책·승인·비용 예약·취소 후 대조가 유지되는 호출 주체와 배치 식별자를 확정하고 혼합 버전을 검증한다. 별도 MCP 도구로 내부 execute_tool을 반복하면 호출별 정책 경계를 잃을 수 있다. 작업 키 없는 의미 중복은 자동 차단 대상에서 제외한다. 실사용 효과는 같은 입력의 모델 호출 수, 입력·캐시·출력, 실패 및 재시도, 구독 차감을 분리해서 판정한다.

## 구현 및 검증 기록

[개발 어댑터](../../dev/benchmarks/prime_spawn.py)는 원본의 사전 검사와 세마포어 내부 중단 로직을 수정 이식했다. [MIT 고지](../../dev/benchmarks/prime_spawn.LICENSE)는 고정본과 동일하다. 호출자는 같은 부모 명세와 해당 부모의 sys_session_send 콜백을 제공해야 한다. 어댑터에 별도 권한을 부여하지 않는다. 개별 호출이나 독립 세션 생성에 자동 적용되지 않는다.

| 반환 상태 | 판정 |
|---|---|
| launching | 러너가 시작 요청을 접수했다. 완료 판정은 별도다. |
| running | 실행 중인 자식에 추가 입력을 전달했다. |
| unconfirmed | 명시적 거부 또는 응답 확인 실패다. 원문이나 예외를 보존하며 재전송하지 않는다. |
| unsent | 앞선 실패로 호출하지 않았다. |

12월 23일 개발 wheel을 임시 경로에 풀어 omni-dev 인터프리터와 저장소의 테스트 의존성으로 검사했다. 개발 어댑터는 저장소에서, omnigent는 wheel에서 로드했다. 24건과 추가 회귀 2건이 통과했다. 이 중 서버 경계 5건은 루프백 HTTP로도 통과했다. HTTP 시험은 동일 앱과 격리 DB를 사용하고 수신 러너는 기록용 대역으로 교체했다. 외부 모델·실제 구독료·운영 정책 발동은 측정하지 않았다.

- [어댑터 시험](../../tests/dev/test_prime_spawn.py)에서 잘못된 마지막 입력, 역할 구분, 입력 변경, 429 모의 응답, 비정상 응답, 전송 중 실패와 외부 취소를 검사했다.
- [러너와 서버 시험](../../tests/server/routes/test_task_claim_dispatch.py)에서 첫 요청을 별도로 접수한 다음 같은 키의 다른 제목을 전송했다. 서버의 409 응답 뒤 다음 키는 전송되지 않았고 거부된 자식의 전달 기록이 정리됐다.
- [트리 선점 시험](../../tests/runtime/policies/test_task_claim.py)과 [정책 평가 시험](../../tests/server/integration/test_sessions_policy_evaluate.py)의 문서·비용 사례를 함께 확인했다. 개별 정책 시험은 일괄 위임의 실사용 증거로 집계하지 않는다.

## 관리 세션 적용

위 1차 어댑터는 runner/prime_spawn.py를 재사용한다. 관리 세션에서 위임 권한이 있으면 일반 러너와 네이티브 릴레이가 `sys_session_send_many`를 제공한다. 네이티브 자동 승인 목록은 유지한다. 도구 호출 예시는 다음과 같다.

```json
{"requests":[{"agent":"worker","title":"[work=index] 색인","args":{"input":"색인을 검사해","purpose":"누락 확인"}},{"agent":"worker","title":"[work=links] 링크","args":"링크를 검사해"}]}
```

- 이름이 등록된 워커 또는 기존 직속 자식 ID 중 한 방식으로 1~8건을 받는다. ID 방식은 `session_id`와 `args`만 사용한다. 형식·중복 검사는 전송 전에 끝내며 소유권과 실행 상태는 개별 전송 시 확인한다.
- 각 항목을 단건 도구로 정책 평가한다. 관리 상태를 확인한 서버의 명시적 허용이 있어야 접수한다. 결과 차단 시 본문을 숨긴다. 거부·응답 불명 시 후속 요청을 멈추며 앞선 접수는 유지한다. 완료 결과는 inbox에서 확인한다.
- 접수는 직렬이고 실행은 겹칠 수 있다. 신규 자식별로 부모 잔액을 조회한다. 동시 실행의 총액을 예약하거나 이후의 모델 한도 오류를 사전에 감지하지 않는다.
- tests/runner/test_subagent_spawn_constraints.py에서 일반·네이티브 도구 노출, 세션별 예산, 거부·취소·구버전·결과 차단을 검사한다. tests/server/routes/test_task_claim_dispatch.py는 실제 일괄 진입점에서 409 뒤 다음 요청이 전송되지 않는지 확인한다.
