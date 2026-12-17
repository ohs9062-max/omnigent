# Omnigent 장애 재발 조사

조사일: 2026-12-17. TH 기준: `/home/hs/rang/team-harness`. O 설치본: `/home/hs/.local/share/uv/tools/omnigent/lib/python3.12/site-packages/omnigent` (0.26.0.dev0, 설치 메타데이터 Git SHA `9695f6f84110b861ae752a4faddb2c3b15c81d4c`).

TH 사건·결정 기록과 O 설치 코드의 정적 경로를 대조했다. 실제 TH 장애와 O의 정적 재발 가능성은 구분하며, 신규 문제 가능은 O에서 장애가 발생했다는 뜻이 아니다. 앞선 운영 관측은 세션 3개, 자식 세션 0개, 저널 0건, DB 정책 0건, 정책 평가 HTTP 200이다. 이번 조사에서 신규 모델 호출이나 장애 재현 시험은 수행하지 않았다. 미확인은 해당 사고·동등 경로·실제 조건의 근거 부족을 뜻한다. 각 행의 한계를 함께 읽어야 한다.

기본 70건 판정: 해결됨 1건, 부분 해결 31건, 동일 문제 존재 26건, 신규 문제 가능 11건, 미확인 1건. 추가 7건 판정: 해결됨 0건, 부분 해결 3건, 동일 문제 존재 1건, 신규 문제 가능 1건, 미확인 2건. 추가 사례는 기본 항목과 겹칠 수 있어 독립 원인 수에 합산하지 않는다. 서로 다른 범위의 부분 해결과 잔존 위험은 동시에 성립한다.

최종 검증(2026-12-17): W:1660–1661·1664의 실제 TH 사고를 E02·E04·E09·F06·F07에 반영했다. 판정 변경은 E02(미확인→동일 문제 존재), E07(동일 문제 존재→신규 문제 가능), E09(미확인→부분 해결), F04(미확인→부분 해결)이다. E05·XE01·XA02는 추가 근거를 찾지 못해 미확인을 유지했다.

근거키: W = `/home/hs/rang/team-harness/.claude/work_log.md`, S = `/home/hs/rang/team-harness/.claude/current_status.md`, F = `/home/hs/rang/team-harness/gpt_feedback.md`, R = `/home/hs/rang/team-harness/design/requirements.md`; O = 설치본. TH 기록은 당시 보고다.

## A

| ID | 증상 | TH 원인·기록 근거 | O 동작·근거 | 재발 조건·한계 | 판정 |
|---|---|---|---|---|---|
| A01 | 지시 미이행·임의 해석 | W:1708–1709 뭉개짐을 부족 칸으로 대체하고 이미지 열람 없이 선정 | O/runtime/prompt.py:181–197 `_assemble_instruction_parts`는 spec·요청 지시를 결합 | 사용자 지시 전달은 원문의 의미 보존이나 이행을 대조하지 않는다. 모델이 다른 기준으로 의역할 수 있다. | 동일 문제 존재 |
| A02 | 기술 조사 생략 | W:1708 선정 전 렌더 이미지 열람 시도 0회, W:1614 입력 오류 4건이 실행 뒤 조사에서 발견 | O/runtime/prompt.py:181–199 지시 전달, O/runner/policy.py:181–200, 240–263 설정된 호출 정책 적용 | 조사 근거를 요구하는 정책을 별도 적용하지 않으면 모델이 조사 없이 후속 도구를 호출할 수 있다. | 동일 문제 존재 |
| A03 | 근거 없는 설계·구현 | W:807 실피해 근거 없는 방어 기능 폐기 | O/tools/builtins/journal.py:225–255, O/stores/session_journal_store.py:535–552는 단계 목표·사유 기록을 안내하고 등록된 선행 상태를 검사 | 실피해 및 비용·이득 판단을 작성자에게 맡겨 근거 없이 설계할 수 있다. | 동일 문제 존재 |
| A04 | 전문 도구·대안 누락 | W:1708 선정 전 열람 시도 0회, 전날 가드 거부 9회 및 사용자 지시 3회 기록 | O/runtime/prompt.py:97–118, 148–155 웹 도구 우선·대체 도구와 이미지 첨부 방식 안내 | 적합한 도구의 선택과 실제 자료 확인은 모델에 맡겨진다. TH 이미지 차단과 같은 정책의 적용은 확인하지 못했다. | 동일 문제 존재 |
| A05 | 워커 대신 직접 수행 | W:1472 가드 예외로 코디가 직접 수정 | O/tools/manager.py:173–181 하위 작업 도구와 OS·로컬 도구 별도 등록, O/runner/policy.py:240–263 설정된 호출 정책 집행 | 직접 실행 도구가 허용되고 위임을 강제할 정책이 없으면 모델이 직접 수행할 수 있다. W:1472는 의도한 가드 예외였다. | 동일 문제 존재 |
| A06 | 사용자가 명시해야 조사·검증 | W:1650 사용자 지적 후 설계 검증 관문 0 실측, W:1614 독립 조사가 사용자 지시 뒤 학습 착수보다 늦게 시작 | O/runner/policy.py:181–200, 240–263 설정된 정책 평가, O/stores/session_journal_store.py:535–552 계획 상태 검사 | 사전 조사·검증 조건을 계획이나 정책에 넣지 않으면 사용자 지적 전에 검증 없는 착수가 가능하다. | 동일 문제 존재 |
| A07 | 워커 오류·모순 미발견 | W:530 독립 검수 PASS 뒤 코디가 결정 번호 중복 발견 | O/runner/subagent_work.py:939–960, 1183–1201은 자식 종료 상태·출력을 부모 inbox에 전달 | 부모가 PASS·결과를 근거와 대조하지 않으면 워커의 모순이 그대로 통과할 수 있다. | 동일 문제 존재 |
| A08 | 조사 결과 설계 미반영 | W:1516 재개 전 실패·쿼터·exit None을 재현했으면 재수정 감축 가능이라고 회고 | O/tools/builtins/journal.py:225–255, O/stores/session_journal_store.py:535–552는 단계 진행 상태와 의존성을 관리 | 조사 메모와 설계 내용의 대조를 모델에 맡겨 설계에서 확인 사항을 빠뜨릴 수 있다. TH는 사전 검증 효과에 대한 회고로, 확보한 조사 결과의 누락은 입증하지 않는다. | 동일 문제 존재 |
| A09 | 근거 없는 완료·실패·효과 없음 보고 | W:605 낡은 exit_code로 실패를 0으로 기록 | O/runner/app.py:9090–9157은 지원하는 native 종료와 단순 idle을 구분하고, O/runner/subagent_work.py:965–968은 오래된 타이머의 새 작업 반영을 방지 | 오래된 종료 신호가 신규 작업을 덮는 일부 경로를 보호한다. legacy idle은 미확인 completed가 가능하며 자식 출력이 실제 작업 성공을 입증하는지는 별개다. TH의 낡은 exit_code 재사용과 동등한 결함은 확인되지 않았다. | 부분 해결 |
| A10 | 사용자 개입 전 오판 반복 | W:688 사용자 정정 전 감시 부모 셸 의미 오해 | O/runtime/prompt.py:181–199 지시 조립, O/tools/builtins/journal.py:66–86 기록 조회 제공 | 이전 해석을 원문과 대조하는 판단이 모델에 맡겨져 정정 전에 오판을 이어갈 수 있다. W:688은 최초 오판과 정정을 확인한다. | 동일 문제 존재 |



## B. 정책 발동과 실행 경로

TH 근거는 `/home/hs/rang/team-harness`의 `W=.claude/work_log.md`, `R=design/requirements.md`, `F=gpt_feedback.md`다. W는 당시 확인·재현 기록, R은 요구·알려진 한계, F는 코드 검토다. O는 `~/.local/share/uv/tools/omnigent/lib/python3.12/site-packages/omnigent` 설치본(0.26.0.dev0, `_build_info.py:14` 커밋 `9695f6f`)이다. 전달받은 가동 증거는 `omni claude` 정책 평가 HTTP 200과 DB 정책 행 0건이다. 판정은 아래 각 행의 재발 조건을 설치본 정적 근거로 평가한 결과다.

| ID | 증상 | TH 원인·기록 근거 | O 동작·근거 | 재발 조건·한계 | 판정 |
|---|---|---|---|---|---|
| B01 | 정책이 설치됐다고 표시되는데 미발동 | W:1342–1353의 운영 기록은 실행 전 기록 13,079건 중 block=True 0건, shim의 would_block 306/2,835건은 관찰 모드. 격리에서 같은 실패 작업 3회 통과 | `runtime/policies/builder.py:732–734,823–851`의 `build_policy_engine`이 DB 기본·세션·에이전트 정책과 필수 승인 가드를 조합. `server/routes/sessions/routes_hooks.py:1176–1210`의 `evaluate_policy`가 평가하고, `harnesses/claude_native/hook.py:1324–1337`가 판정을 hook 출력으로 전달 | 등록된 DENY가 전달되는 구조는 확인했다. 매칭 정책이 없으면 `runtime/policies/engine.py:378–436`은 ALLOW에 도달한다. DB 0행 및 HTTP 200만으로 특정 정책의 차단을 증명할 수 없다 | 부분 해결 |
| B02 | 진입점별 강제 적용 누락 | R:151,155–166의 K15는 지시서가 ‘th 밖’ 단어만 검사했고 실제 판정 입력은 작업 폴더에 의존했다고 기록. W:1372의 배포 직후 실세션은 Claude만 확인. W:1614에는 프로젝트 이름에 묶인 학습 전 hook 범위 누락 | `harnesses/claude_native/bridge.py:2981–3004`의 `build_hook_settings`와 `harnesses/codex_native/app_server.py:3613–3655`의 `_codex_policy_hooks_settings`가 관리 세션별 이벤트를 설정. `runner/policy_proxy.py:58–91`은 SSE 평가 요청을 받은 경로를 중계 | 해당 어댑터가 이벤트를 보내야 한다. 일반 CLI·로컬 셸·별도 앱까지 동일 정책을 전역 강제한다는 근거는 없다 | 동일 문제 존재 |
| B03 | 부모·워커 경로에서 정책 공백 | R:51,113은 부모 정지 시 TH 관리 검증 워커를 정지하되 TH 밖 관찰 후처리는 STOPPED를 확인하지 않는다고 기록. W:1413의 shim 경유 실험은 코디네이터 세션이 TH_JOB_TASK로 워커 취급되어 결과가 뒤집힘 | `runtime/policies/builder.py:762–809,810–851`은 최신 대화와 검증된 루트를 사용하고 루트 세션 정책을 상속. 자식 spec 정책을 추가하며 같은 이름의 부모 가드를 지우지 않는다. 네이티브 자식 이름이 표시용 라벨이면 자식 spec 해석은 없다 | 관리 계보 안에서 부모 정책 상속은 내장. 부모·워커가 외부에서 독립 프로세스로 생성되어 관리 세션 계보가 없으면 해당 상속이 성립하지 않는다 | 부분 해결 |
| B04 | 절대경로·subprocess·SDK·백그라운드 누락 | R:35,119,155–168은 SDK 워커·복합 셸·watchd의 일부 경로와 미실측 범위를 기록. W:1413은 동일 실험이 PATH shim 경유 여부에 따라 달라졌고 W:1372는 Claude 백그라운드 등록만 확인. 절대경로 자체의 정책 위반 실측은 확인하지 못했다 | `runner/tool_dispatch.py:9888–9899`의 `dispatch_tool_locally`는 셸 문자열을 실행기로 전달. `inner/os_env.py:2359–2422`의 `_shell_impl`는 한 셸 실행을 추적하며 각 하위 명령을 정책 API로 보내지 않는다. `runner/policy_proxy.py:78–91`의 SDK 도구 경로는 요청 이벤트가 있는 호출을 보호. `inner/os_env_serialization.py:51`의 미지정 입력 폴백 및 `runner/resource_registry.py:1554`의 일반 셸 경로는 sandbox none, `inner/sandbox.py:1078–1106`에서 OS 격리 비활성. sandbox 블록에서 타입 생략 시에는 별도로 플랫폼 기본값을 해석(`inner/sandbox.py:2539–2555,2592` ) | 관리 도구 한 번의 승인과 승인 후 자손마다의 승인·기록은 별개다. 외부 진입, 셸 내부 실행, 백그라운드 자손까지 동일 정책이 적용되거나 모든 배경 자손이 종료 추적에서 빠진다는 주장은 각각 입증되지 않았다 | 동일 문제 존재 |
| B05 | 정책 충돌·동일 검사 중복 | R:101,106의 K4·K9는 자동·수동·저널 검증 키가 다르면 같은 문제를 따로 세고 같은 작업 폴더 키를 공유하면 다른 검증을 생략. W:1376은 자동 계속으로 업무 중복 실행 기록 | `runtime/policies/builder.py:732–734,816–851`은 세션·에이전트·기본 정책을 결합하고 루트/자식의 정확히 같은 세션 정책만 제거하며 같은 이름의 부모·자식 spec 정책은 유지. `runtime/policies/engine.py:378–427`은 DENY 즉시 종료, ASK 사유 누적, 앞 정책의 변환 결과 전달 | 의도한 중첩 정책이라면 우선순위가 결정적이다. 같은 검사를 여러 계층에 등록하면 첫 DENY 전까지 평가·상태 갱신이 중복될 수 있다. O 운영 중복은 미실측 | 부분 해결 |
| B06 | 검사 오류가 실행 허용으로 이어짐 | F:179–221은 사전 준비 실패 시 직접 실행 및 위반을 기록하고 성공으로 반환하는 코드 검토. R:97,103은 깨진 검수 JSON 알림 누락 및 WARN을 PASS로 보고한 실제 검증 사례 | `runtime/policies/engine.py:1107–1147`의 `_dispatch_policy`는 정책 함수 예외를 DENY. `runner/policy_proxy.py:115–185`와 `policies/types.py:80`은 요청·도구 실행 전 전송 오류 시 DENY, 모델·결과 단계 기본 허용. `native/native_policy_hook.py:588–652`는 네이티브 PreToolUse 오류 기본 ASK, UserPromptSubmit 중단. `harnesses/claude_native/hook.py:1242–1293`, `harnesses/codex_native/hook.py:112–138`의 잘못된 입력·세션 식별 누락은 판정 없이 반환 | 평가된 정책의 함수 예외와 판정 인프라가 미연결된 경우의 결과가 다르다. 입력·식별 정보가 없는 경우와 사용자 수동 승인, 실행 후 단계에 무조건 거부가 필요한 운영 설계라면 공백이 남는다 | 부분 해결 |
| B07 | 필수 워크플로를 사용하지 않아도 업무 계속 | W:1342–1366은 실패 조회·직접 작업 검증·알림 대기 생략과 ‘hook에 기록됐으나 TH 기능을 쓰지 않음’을 확인. W:1650은 긴 작업 설계 관문 0건의 원인을 구현 부재로 기록 | `runtime/policies/builder.py:823–827`은 제품 필수 승인 가드를 추가. `runtime/policies/engine.py:378–381,428–440`은 각 정책의 발동 조건을 평가하고 거부가 없으면 허용 | 승인 가드가 있어도 작업의 사전 독립 검증, 문서 조회, 실패 이력 확인 같은 TH의 필수 업무 단계는 설치만으로 의무화되지 않는다. 해당 업무 사건과 연결된 정책/워크플로가 없으면 같은 누락 가능 | 동일 문제 존재 |
| B08 | 강제 적용으로 정상 작업이 막힘 | W:1376의 디스크 조사 답 ‘효과가 없는’ 오탐, W:1653의 `git -C` 검수 오거부. R:130은 이전 답·인용 문구 차단을 재현. W:1708의 이미지 가드 거부는 관찰됐고 최종 산출물과의 인과는 미확정 | `runtime/policies/engine.py:378–399,1141–1147`은 한 정책의 DENY 또는 함수 예외로 차단. `native/native_policy_hook.py:604–652`는 통신 실패 때 프롬프트를 막거나 도구 수동 승인을 요구 | 과도한 정책 조건, 정책 함수 오류, 평가 서버 불능이 정상 작업까지 멈출 수 있다. TH의 문자열 오탐 표현식이 O에 존재한다는 근거는 없다 | 신규 문제 가능 |
| B09 | 외부 CLI·hook 가로채기 유지보수 | R:90,119의 Claude hook/실행기 분열 및 복합 셸 경계. W:1416의 Codex 자체 trust hash 형식 불일치로 Stop hook 미작동. W:1432의 수동 복사 가드가 배포 추적 밖에 남음 | `harnesses/codex_native/app_server.py:4012–4066`의 `trust_native_policy_hooks`는 Codex가 보고한 currentHash를 사용하고 재조회하여 누락·미신뢰를 오류 처리. `harnesses/claude_native/bridge.py:2981–3004`는 별도 Claude hook 형식을 조립 | 수동 해시 재계산 문제는 그 경로에서 줄었지만, 외부 CLI 이벤트 이름·JSON·trust API·지원 버전 변경은 여전히 어댑터에 영향을 준다. 일반 외부 세션은 관리 세션의 시작 점검 밖 | 부분 해결 |
| XB01 | 시험 환경 때문에 정책이 빠졌다고 오판 | W:1411–1417의 직접 실험에서 PATH shim이 TH_JOB_TASK를 붙여 워커로 인식. 실제 바이너리 대조 후 가짜 실패 2건을 정정하고 두 번째 답변 우회는 별도 결함으로 남김. R:75,133에도 조상 프로세스로 인한 훅 건너뛰기 재현 | `harnesses/codex_native/hook.py:123–138` 및 `harnesses/claude_native/hook.py:1250–1264`는 bridge 세션 식별을 전제로 평가 | 정책 동작 비교 시 관리 세션 식별자가 달라지면 시험이 서로 다른 경로를 검증한다. O에서 동일한 TH_JOB_TASK 오분류는 미확인 | 신규 문제 가능 |
| XB02 | 정책 판정에 사용한 세션/계보가 평가 도중 바뀜 | 이 경쟁 조건과 일치하는 TH 사고 기록은 확인하지 못했다. 관련 실제 사례는 W:1445의 worktree owner와 대기 owner 불일치에 따른 인계 사건 누락 | `runtime/policies/builder.py:745–809,839–849`의 최신 행 선택, 삭제·에이전트 재결합·페이지 중 계보 교체 확인 및 검증된 루트 기준 상속 | 해당 엔진 구축 경로의 낡은 ID로 인한 허용을 줄인다. 페이지 밖 동시 변경과 전체 정책 평가의 종단 원자성은 이번 조사로 확정하지 않았다 | 부분 해결 |



## C

| ID | 증상 | TH 원인·기록 근거 | O 동작·근거 | 재발 조건·한계 | 판정 |
|---|---|---|---|---|---|
| C01 | 목표와 개별 작업 불일치 | W:1707 검증자 입력에 사용자 원문 없이 코디 작성 task·claim만 포함 | O/runner/tool_dispatch.py:1744–1763, 2815–2817, 3393–3426 부모 모델이 지정한 메시지·첨부로 자식 입력 구성 | 부모가 원목표 일부를 빼고 지시를 다시 쓰면 그대로 전송된다. 자식 입력 경로가 사용자 원문과의 일치를 검사하지 않는다. | 동일 문제 존재 |
| C02 | 장기 목표 조건 유실 | W:1654 롤오버 전 워커가 추가 조건을 못 읽을 가능성 지적, W:1655 후속 반영 확인 | O/runner/tool_dispatch.py:1926–1957, 1991–2016, 2058–2070은 활성 자식에게 메시지를 보내 턴에 버퍼링 | 롤오버 없이 메시지를 보낼 수 있다. 부모의 전송과 자식이 실행을 양보하는 시점에 의존한다. | 부분 해결 |
| C03 | 순서 의존 위반 | W:866 워커 DONE 전에 검증해 원본 변경 UNAVAILABLE | O/stores/session_journal_store.py:339–375, 537–550 `append`는 등록된 선행 단계의 done을 검사 | 등록된 의존성의 상태 기록을 보호한다. 계획 밖 실행과 done 자체의 신뢰성은 별개다. | 부분 해결 |
| C04 | 필수 단계 생략 | W:1650 job-start 164·th-launch 113회에 설계 검증 관문 0으로 측정 | O/stores/session_journal_store.py:339–375, 537–550 `append`는 등록된 선행 단계의 done을 검사 | 필수 단계를 계획 의존성으로 등록하면 후속 단계 상태 기록을 거부한다. 미등록 필수 단계와 기록 외의 실행에는 적용되지 않는다. | 부분 해결 |
| C05 | 사전 검증 미실시 | W:1707 실행 전 설계 검증 관문 없음, W:1614 독립 조사가 학습 착수 뒤 시작 | O/stores/session_journal_store.py:339–375, 537–550 선행 상태 검사, O/runner/policy.py:181–200, 240–263 설정된 호출 정책 집행 | 별도 검증 정책이나 의존성이 적용된 경로는 보호할 수 있다. 기본 의존성 검사는 상태 기록에 한정된다. | 부분 해결 |
| C06 | 사후 독립 검증 미실시 | F:290–308 Stop 차단만으로 검증 실행·결과 보장 못한다고 분석, W:1271 351작업 중 자동 검증 시도 4·판정 2 기록 | O/runner/subagent_work.py:939–960, 1183–1201 자식 상태·출력 전달 | 부모가 독립 검증 자식의 실행 및 근거 확인을 생략하고 작업 결과만 받아 종료할 수 있다. | 동일 문제 존재 |
| C07 | 기계 검사 오판 | W:605 수동 주입한 tasks.txt에 검사 PASS했으나 실제 post 0 | O/tools/builtins/journal.py:258–279 상태·단계·설명 입력, O/stores/session_journal_store.py:339–375, 537–550 최신 done 검사 | 검사가 외부 사실 대신 기록을 근거로 삼는다. 기록을 잘못 제공하면 검사도 그대로 통과한다. | 동일 문제 존재 |
| C08 | 미검증 성공 | W:1413 첫 차단 뒤 둘째 답은 검증 없이 통과 | O/runner/app.py:9090–9157 native 상태 판정, O/runner/subagent_work.py:1183–1201 자식 상태와 출력 전달 | 완료 상태를 결과 검증으로 읽거나 별도 확인을 생략하면 성공이 검증 없이 보고될 수 있다. TH의 두 번째 답 Stop 우회와 동등한 경로는 확인되지 않았다. | 동일 문제 존재 |
| C09 | 워커 자기 보고 완료 | W:1695 F0 결과 0 이후 코디가 배포본 .venv 부재 확인 | O/runner/subagent_work.py:939–960, 1183–1201 자식 턴 종료 상태와 출력 전달 | 부모가 completed 및 자식 자기 보고를 실제 성과로 받아들이면 산출물 확인이 빠질 수 있다. | 동일 문제 존재 |
| C10 | 검증 실패 후 진행 | W:1513 독립검증 FAIL 반례가 있었으나 실측 근거로 override 채택 | O/stores/session_journal_store.py:339–375, 537–550 `append`는 등록된 선행 단계의 done을 검사 | 검증을 선행 단계로 등록하고 failed를 유지하면 후속 상태 기록을 막는다. 검증 미등록 또는 결과와 달리 done을 기록하면 이 보호가 적용되지 않는다. TH는 실측 근거를 남긴 명시적 override였다. | 부분 해결 |
| C11 | 미해결 완료 | W:1703 사용자 지시 강제 push 후 실제 Codex 압축 발동 미확인 상태 명시 | O/tools/builtins/journal.py:225–255 목표 달성 시 done 기록 안내, O/runner/subagent_work.py:939–960 자식 턴 종료 기록 | 실제로 해결됐는지 확인하는 역할을 모델에 맡겨 미해결 항목을 완료로 보고할 수 있다. TH는 승인된 push 뒤에도 미확인 항목을 밝혔다. | 동일 문제 존재 |
| C12 | 일부 작업만 수행한 상태에서 조기 종료 | W:1401 경고 안내로 조기 반환해 완료 기록 누락, 이후 수정 | O/harnesses/claude_native/hook.py:231–242 Stop 사건을 관측; runner/subagent_work.py:939–960 자식 턴 종료 전달; stores/session_journal_store.py:339–375 등록된 단계의 의존성 확인 | Stop 관측과 자식 종료는 목표 전체 완료의 의미 검증이 아니며 저널은 사용과 계획 등록에 의존한다. TH의 경고 조기 반환과 같은 구현 원인인지는 미확인 | 신규 문제 가능 |



## D

| ID | 증상 | TH 원인·기록 근거 | O 동작·근거 | 재발 조건·한계 | 판정 |
|---|---|---|---|---|---|
| D01 | 문서 안 읽음 | W:1590 알림 48건 중 28건 미열람 근사, 해당 코디도 알림 무시 | O/tools/manager.py:249–262, O/tools/builtins/journal.py:66–86은 세션 기록 조회 도구를 제공 | 어떤 문서를 실제로 열지는 모델에 맡겨져 안내와 조회 도구를 사용하지 않고도 진행할 수 있다. | 동일 문제 존재 |
| D02 | 읽고 미반영 | F:426–431 읽기 명령 감지는 내용 준수와 다르다고 지적 | O/tools/builtins/journal.py:66–86 `SysJournalReadTool`은 기록 읽기 도구를 제공 | 열람 뒤 정확한 해석·적용은 모델에 맡겨진다. F는 검사 방식의 한계를 지적하며 개별 TH 사고 원문은 확보하지 못했다. | 동일 문제 존재 |
| D03 | 결정·지시 누락 | W:883 지시서에 TH-D 형식과 th 밖 행 요구 누락 | O/runner/tool_dispatch.py:1744–1763, 3393–3426 부모가 지정한 지시·첨부를 자식에 전송 | 부모가 결정·형식 요구를 자식 지시에서 빠뜨리면 전달 경로에서 복원되지 않는다. | 동일 문제 존재 |
| D04 | 실패 이력 있어도 반복 | S:44 잘못된 원인 진단 및 자동 계속 미대기로 워커 2개, W:1345 동일 실패 3회 경고 없이 재시작 재현 | O/tools/builtins/memory.py:50–66 과거 기록 검색 안내, O/runner/policy.py:240–263 설정된 호출 정책만 평가 | 재실행 전에 이력 조회·원인 해결을 확인하는 정책을 적용하지 않으면 모델이 같은 실패를 반복할 수 있다. | 동일 문제 존재 |
| D05 | 규칙·메모리만 추가 | W:905 문서 생성 후 미열람을 지적하며 해당 세션도 미열람 확인, W:1403–1404 수정 뒤 검증 없이 메모리 저장으로 종료, F:426–432 형식 검사 지적 | O/tools/manager.py:280–296, O/tools/builtins/memory.py:87–102 메모리 저장·조회 제공 및 관련 내용 읽기 안내 | 새 규칙이나 메모리를 다음 작업에서 읽고 적용할지는 모델에 맡겨진다. 저장만 하고 후속 검증을 생략할 수 있다. | 동일 문제 존재 |
| D06 | 신구 정책 충돌 | W:1709 사용자 원문보다 이전에 직접 작성한 문서에 고정된 정황. 명시적 신구 정책 충돌 사례는 확인하지 못함 | O/runtime/prompt.py:181–199 기존 spec·요청 지시를 순서대로 결합 | 상충하는 지시를 함께 받으면 어떤 뜻을 우선할지 모델에 맡겨진다. | 동일 문제 존재 |
| D07 | 장기·교체 지시 유실 | W:1654 롤오버 전 추가 지시를 못 읽을 가능성 지적, W:1655 후속 반영 확인 | O/runner/tool_dispatch.py:1926–1957, 2058–2070 활성 자식에게 지시를 버퍼링하고 실행을 양보할 때 반영 | 실행 중 후속 전달 경로가 있으나 부모가 보내고 자식이 소비해야 한다. 세션 교체 후 미소비 지시의 자동 복원까지 확인하지 못했다. | 부분 해결 |
| D08 | 오정보 메모리 반복 | W:686–688 잘못 해석한 셸 관련 내용을 메모리에 저장한 뒤 사용자 정정으로 삭제. 정정 전 반복 재사용 사건은 미확인 | O/tools/builtins/memory.py:50–66, 87–102 이전 메모리를 검색·조회하여 판단에 활용하도록 안내 | 메모리가 부정확할 때 원출처를 대조하지 않고 재조회하면 같은 오판을 이어갈 수 있다. | 동일 문제 존재 |



## E. 비용

TH=/home/hs/rang/team-harness, O=/home/hs/.local/share/uv/tools/omnigent/lib/python3.12/site-packages/omnigent. TH 설계·정책 기록과 실제 사고·운영 로그를 구별했다. 판정은 확인된 코드의 구조적 가능성이지 운영 재현 결과가 아니다. 실제 기록 미확인은 이번 조사에서 사고 로그를 찾지 못했다는 뜻이다.

| ID | 증상 | TH 원인·기록 근거 | O 동작·근거 | 재발 조건·한계 | 판정 |
|---|---|---|---|---|---|
| E01 | 불필요한 모델 반복 호출 | TH design/designs/operating_policy.md:18 반복마다 새 에이전트 금지 결정; 실제 장애 로그 미확인 | O runner/subagent_work.py:861 `_recover_subagent_results_from_server`는 기존 결과를 복원하나 새 지시의 의미 중복 판별 근거는 없음 | 모델 또는 호출자가 같은 판단을 재요청하면 반복 가능이라는 구조적 추론 | 신규 문제 가능 |
| E02 | 동일 파일·범위 반복 읽기 | W:1664 실측: 롤오버 7회마다 새 세션이 같은 대형 파일(1,960·1,801·1,360줄)을 재독, 당일 Codex 입력 28.9M; TH operating_policy.md:18 규칙 1회 읽기 결정 | O runtime/prompt.py:512 `history_to_input_items`는 대화 이력을 입력으로 구성; 파일 읽기 중복을 막는 경로는 확인하지 못함 | 같은 범위 재독 여부는 모델 행동에 의존하고, 압축 뒤 원문이 빠지면 다시 읽을 수 있다. O는 새 세션 롤오버 대신 제자리 압축이라 TH의 촉발 경로와는 다르다 | 동일 문제 존재 |
| E03 | 초기 프롬프트·문서 과다 | TH operating_policy.md:18,20 필요 문서 절 지정; 사고 로그 미확인 | O runtime/prompt.py:181 `_assemble_instruction_parts`, 221 `build_instructions` 지시 조합 | 사용자 지시가 크면 초기 입력이 커질 수 있음; 크기 실측 없음 | 신규 문제 가능 |
| E04 | 누적 캐시 입력 증가 | W:1664 실측: 입력 28.9M 중 캐시 96%, 한 세션 75호출·문맥 최대 156k; TH worker_context_rollover.md:7,32–33 누적 입력과 캐시 만료 비용 분석 | O runtime/compaction.py:579 `compact`, 596–619 대화 압축; llms/client.py:260 `_execute_with_retry` 별도 전송 | 압축 전 대화 증가 및 호출마다 전체 문맥 재전송에 따른 캐시 과금은 여전히 가능; O 캐시 청구 실측 없음 | 부분 해결 |
| E05 | 워커 검증 비용 과다 | TH reliability-and-global-deployment.md:17–19 선언된 입력의 내용 기반 검증 캐시, 미선언 시 재실행 결정; 사고 로그 미확인 | O policies/builtins/cost.py:416 `cost_budget`은 구성된 비용 상한을 검사 | 비용 상한은 검증 중복 제거가 아님; 정책 설정과 반복 검증 방식 미확인 | 미확인 |
| E06 | 워커 대기 LLM 폴링 | TH operating_policy.md:23 LLM 폴링 금지, inbox waiter 사용 결정; 실제 장애 로그 미확인 | O runner/subagent_work.py:861 ` _recover_subagent_results_from_server`, 934–936 결과 복원 및 부모 깨움 | 이벤트 기반 경로가 있으나 모델의 별도 상태 조회 반복을 막는다는 증거는 아님 | 부분 해결 |
| E07 | 오류 거부 조건 불변 재시도 | TH worker-rate-limit-circuit-breaker.md:5,14,29 실패 워커가 남은 채 다음 턴마다 새 프로세스를 띄워 계정 전역 쿼터 거부를 반복한다는 설계 문서의 장애 설명과 공급자 패밀리 차단 결정; 개별 사고 로그 미확인 | O llms/client.py:260 `_execute_with_retry`, 279–299 같은 `call_fn` 재호출; spec/types.py:103–108 최대 7회 재시도, 429·5xx 대상, 백오프 상한 60초; Retry-After 미반영. 공급자 패밀리 차단·쿼터 실패 후 재스폰 경로는 찾지 못함 | TH의 워커·패밀리 단위 반복 재실행과 원인이 다르다. O는 단일 요청 안의 유한 재시도이나 일일 쿼터 소진 429도 조건 불변으로 최대 7회 재시도할 수 있다. O 재현 없음 | 신규 문제 가능 |
| E08 | Compact 미발동·실패 | TH bounded-coordinator-file-reading.md:9 실제 1.9MiB 단일 보고서가 문맥 초과를 일으켜 영수증 발행 전 실패 | O runtime/compaction.py:579 `compact`, 596–619 입력 복사본 계층 압축; runtime/prompt.py:468 `dedupe_tool_output_images`의 474 장문 재개와 압축 교착 설명 | 대형 단일 입력과 공급자 네이티브 경로의 성공 미보장. Claude autoCompactEnabled=true는 설정 관측일 뿐 | 부분 해결 |
| E09 | Rollover 불필요 재구축 | W:1664 실측: 롤오버 7회마다 새 세션 재구축·대형 파일 재독, 작업 분할 뒤에도 이전 워커 계속(K90); TH worker_context_rollover.md:32–33 재독 비용 분석 | O에 워커 문맥 롤오버(새 세션 재구축) 경로는 확인되지 않음(rollover 검색 결과 무관 1건). runtime/compaction.py:579 제자리 압축; server/child_session_recovery.py:117 `restore_active_children`, 303–308 중단 턴 재개 | TH의 롤오버 재구축 경로는 O에 없다. 압축 뒤 원문 재독(E02)과 복구 재개 비용은 남으며 실제 비용 측정 없음 | 부분 해결 |
| E10 | 문맥 상한·작업 예산 초과 | TH bounded-coordinator-file-reading.md:9 실제 보고서 문맥 초과; worker_context_rollover.md:117 무진척 상한 재시작 대신 분할 결정 | O runtime/compaction.py:579 `compact`; policies/builtins/cost.py:809 `subagent_cost_budget` 하위 트리 예산 | 금액 정책은 선택 설정이며 이미 진행 중인 호출의 비용 초과와 단일 거대 입력을 완전히 방지하지 못함 | 부분 해결 |
| E11 | 부모·워커 통합 사용량 실패 | TH worker_context_rollover.md:182 프로세스 사용량 한 번만 합산 결정, 실제 집계 실패 로그 미확인 | O server/routes/_sessions/orchestration.py:1662 `_sum_subtree_usage` 호출, 1846–49 자식 포함; policies/builtins/cost.py:793 `_subtree_cost_usd` | 자식 기록과 가격 정보가 존재해야 함. DB 자식세션 0이라 실제 합산 검증 불가 | 부분 해결 |
| E12 | 난이도 대비 비싼 모델 | TH operating_policy.md:10 난이도별 모델 선택 결정, 사고 로그 미확인 | O runner/subagent_routing.py:684 `resolve_subagent_route`, 554 `candidate_models`; policies/builtins/cost.py:305 `_model_blocked_over_budget` | 라우팅과 비용 제한은 선택 설정 및 분류 품질에 의존하며 최저 적정 비용 보장 안 함 | 부분 해결 |



## F. 워커 상태

| ID | 증상 | TH 원인·기록 근거 | O 동작·근거 | 재발 조건·한계 | 판정 |
|---|---|---|---|---|---|
| F01 | 부모·워커 상태 불일치 | TH process-lifecycle-and-reaping.md:39–47 부모 크래시 시 핸들 소실 문제 기록 | O runner/subagent_work.py:861 `_recover_subagent_results_from_server`, 885–936 자식 상태와 전달 ID로 결과 복구 | 복구 판정은 서버의 상태와 라벨에 의존하며 읽기 실패 시 다음 drain까지 지연 | 부분 해결 |
| F02 | 정본 다수 | TH embedded-caller-run-and-spawn-contract.md:10 과거 SDK 실행 레코드와 워커 로그 분산 기록, 40 단일 실행 디렉터리 결정 | O runner/subagent_work.py:861–878 서버 자식 기록·전달 라벨에서 inbox 재구성 | 서버 상태와 일시적 메모리 inbox가 구별됨; 모든 저장 정본 계약은 미조사 | 부분 해결 |
| F03 | 완료·실패 알림 누락 | TH worker_digest.md:3–5 watcher와 inbox 전달 결정; 개별 누락 로그 미확인 | O runner/subagent_work.py:861–878 미수신 결과 재큐, 934–936 wake; runtime/subagent_block_notifier.py:394 전달 실패 기록 | 서버 기록·dispatch 라벨 유실이나 wake 재시도 소진 시 보장 불명 | 부분 해결 |
| F04 | 종료 후 프로세스 잔존 | TH process-lifecycle-and-reaping.md:39–47 부모 크래시 후 고아 비용·추적 누락 기록; 122–126 PID 기록 및 수거 테스트 체크 | O runtime/harnesses/process_manager.py:1270,1560 정상 종료 시 프로세스 트리 신호·대기·강제 종료(최선 노력); runtime/harnesses/_runner.py:105 Linux `PR_SET_PDEATHSIG`; runner/_zygote.py:803–835 runner 연결 종료 시 하네스 PID에 신호, 534 `waitpid` 수거; process_manager.py:1722–1793 이전 소유자가 사라진 인스턴스의 소켓 보유 PID를 다음 기동에서 SIGTERM→SIGKILL | 정상 종료·부모 사망·다음 기동 정리 경로가 있다. zygote는 그룹이 아닌 PID에만 신호하고(_zygote.py:827), 기동 정리는 소켓 보유 PID만 대상이라 하네스가 띄운 자손은 남을 수 있다. 운영 잔존 실측 없음 | 부분 해결 |
| F05 | 중단 작업 자동 재실행 | TH operating_policy.md:29–31 완료 단계 replay=safe/never/inspect, 사용자 중단 자동 계속 금지 결정 | O server/child_session_recovery.py:83 `_restorable` 의도적 중단·interrupt fence 제외; 104 `_interrupted`, 303–308 중단 턴 재개 | 비의도적 연결 끊김으로 분류된 중단 턴은 재개; 외부 부작용 단계의 replay 안전성은 이 분기에서 판별하지 않음 | 신규 문제 가능 |
| F06 | 동일 작업 중복 | W:1660–1661 실제 사고: 작업 분할 알림 뒤에도 이전 워커가 멈추지 않아 같은 worktree에서 후속 워커와 동시 실행, 코디는 정지 확인 없이 후속 워커 생성; TH worker_context_rollover.md:191–192 이중 실행 거부 테스트 계획 | O runner/subagent_work.py:861–878 동일 dispatch ID 수신 복구, 610 중복 종료 보고 억제 | 서로 다른 dispatch ID의 같은 의미 작업은 이 수신 중복 방지로 막지 못함. subagent_work.py:290 잠금은 같은 자식에 대한 요청만 직렬화하며 후속 자식 생성 전 이전 자식 정지 확인은 찾지 못함 | 부분 해결 |
| F07 | 워커 파일 충돌 | W:1660 실제 사고: 같은 worktree의 두 워커가 서로의 변경을 예상 밖 혼입으로 감지, 이전 워커가 커밋 생성·amend; TH operating_policy.md:8 이미 위임한 파일 중복 수정 금지; process-lifecycle-and-reaping.md:94–97 복구 전 drain으로 동시 쓰기 방지 결정 | O runner/subagent_work.py:861 복구는 결과 전달 중심; host/_daemon_entry.py:109 workspace 잠금은 호스트 데몬 선점용이며 자식별 파일 쓰기 잠금·작업 공간 격리 보장은 확인하지 못함 | 같은 작업 공간을 사용하는 서로 다른 워커의 동시 편집 가능성은 배제되지 않음; 실제 O 충돌 미관측 | 신규 문제 가능 |
| F08 | 백그라운드 상태 유실 | TH embedded-caller-run-and-spawn-contract.md:73 watcher 보존·종료 스캔 후 기록 결정 | O runner/subagent_work.py:861–936 서버의 상태·라벨·transcript로 미전달 결과 복구 | 해당 서버 기록이 지속돼야 함. DB 자식세션 0, 저널 0이므로 운영 복구 검증 불가 | 부분 해결 |
| F09 | 복구 잘못 재개 | TH operating_policy.md:29–31 replay 등급과 실패 원인 확인 결정 | O server/child_session_recovery.py:83–115 의도 중단·펜스 제외, 연결 오류 구분; 235–308 generation 검사·잠금·중단 턴 재개 | generation과 의도 중단 보호는 있으나 재개 단계의 외부 부작용 안전성 판단 근거는 없음 | 부분 해결 |

추가 장애: TH design/designs/reliability-and-global-deployment.md:5에서 DONE 시각만 같은 검수가 실제 검사 대상이 바뀌어도 이전 PASS를 반환한 사례를 기록한다. O의 동등한 검증 캐시 경로는 확인되지 않아 제품 재발 여부는 판정할 수 없다.

| ID | 증상 | TH 원인·기록 근거 | O 동작·근거 | 재발 조건·한계 | 판정 |
|---|---|---|---|---|---|
| XE01 | 변경 산출물에 오래된 PASS 재사용 | TH reliability-and-global-deployment.md:5,17 변경 전 DONE 시각 기반 캐시 오류, 선언된 입력 내용 해시로 개선 | O policies/builtins/cost.py:416 `cost_budget`은 비용 정책으로 검증 캐시가 아님 | 동일 캐시 구현의 존재 자체 미확인 | 미확인 |


## G. 개발·설치·운영 배포

G의 O 범위는 로컬 `omni`/`omnigent`와 관리 서버·호스트다. 두 명령의 경로는 uv tool 전용 환경을 가리키며 설치 메타데이터 `omnigent-0.26.0.dev0.dist-info/direct_url.json`에는 editable 경로 대신 Git 커밋 `9695f6f`가 기록되어 있다. 조사 체크아웃 HEAD `473e540`와 배포 설치본의 커밋 식별자가 다르다. 원격 서비스 배포나 관리자 설정은 별도 실행 경로다.

| ID | 증상 | TH 원인·기록 근거 | O 동작·근거 | 재발 조건·한계 | 판정 |
|---|---|---|---|---|---|
| G01 | 개발 코드와 설치본 불일치 | W:1317–1319의 K59는 hook 관련 373건 통과·main push 뒤 tracked dirty로 배포 거부. W:1644는 revision·drift 정상이어도 실제 hook 등록 누락. F:353–386은 소스 링크와 배포 게이트 차이에 대한 코드 검토 | `update_check.py:187–206,693–725`의 `maybe_show_update_notice`/`_find_repo_root`는 소스 체크아웃과 설치 패키지를 분리. `cli.py:6651–6660`의 `upgrade`는 체크아웃에는 Git 갱신 경로를 안내 | 개발 변경이 곧바로 현재 wheel에 들어가는 구조는 해결됐다. 사용자가 어느 경로를 호출하는지 확인하지 않으면 개발 버전에서만 통과하거나 이미 수정된 결함을 설치본에서 다시 볼 수 있음 | 부분 해결 |
| G02 | 전역 배포가 정상 기능을 손상 | W:1372,1376,1383은 e632c01 운영 반영 뒤 실제 오탐과 중복 자동 계속을 확인해 bff644b로 수정. W:318은 TTY 감지 손상을 검증에서 발견한 사례이며 운영 배포 사고로 확인되지는 않음 | `cli.py:6781–6815`의 갱신은 로컬 서비스 전체를 내린 뒤 설치하고 fresh subprocess로 버전만 확인. `harnesses/codex_native/app_server.py:4012–4066`의 시작 검사는 정책 hook 등록·신뢰를 확인하는 별도 관문 | 새 패키지의 실제 워크플로가 깨져도 설치 버전 일치만으로 발견할 수 없다. 관리 대상 전체에서 새 버전을 쓰기 시작하면 정상 기능 회귀가 함께 노출될 수 있다 | 신규 문제 가능 |
| G03 | 작업 실행 중 버전이 달라짐 | W:1584–1585는 push 전에 전역 명령이 새 main 코드를 약 3분 실행. W:1644는 오래된 유지보수 프로세스가 새 배포 상태에 옛 설치 코드를 적용. W:1681은 새 전역 프로세스가 미push 브랜치 코드 import를 확인 | `cli.py:6232–6248,6266–6280`은 기본으로 running 턴을 기다리고 관리 로컬 서버·데몬을 멈춘 다음 교체. `cli.py:5577–5603`은 관리 대상 종료를 최선 노력으로 수행 | 공식 관리 서비스 업데이트 경로가 교체 중 혼합을 줄인다. 외부 패키지 관리자 직접 실행, 수동 포그라운드/원격 컴포넌트, 종료 실패, drain 점검과 교체 사이에 새 턴이 시작되는 조건의 보호는 미확인 | 부분 해결 |
| G04 | CLI 업데이트 뒤 실행 파일이나 의존 기능 손상 | TH에서는 W:1432의 수동 복사 Codex 가드 불일치, R:81의 부분 설치 미실행이 유사. CLI 자체 업데이트로 실행 파일이 손상됐다는 운영 사고는 확인하지 못했다 | `update_check.py:1528–1632`의 `_build_upgrade_suggestion`이 설치 형태·extras를 반영하며 uv에서 copy 방식 재설치 사용. `cli.py:6362–6399,6510–6521,6781–6815`는 설치 반환값 외에 새 프로세스로 커밋 또는 버전을 확인. `update_check.py:1814–1837`의 버전 조회는 제품 코드 import 없이 메타데이터를 읽는다 | 버전 조회가 성공해도 CLI 실행, 의존 실행 파일, 외부 하네스 연동의 정상 동작은 별도 확인이 필요하다. 실제 CLI 손상은 미실측 | 부분 해결 |
| G05 | 개발·운영 경로가 한 저장소를 공유 | W:1585 운영 명령이 체크아웃 import, W:1681 미push 브랜치 사용 관측. W:1692–1695에는 F0 배포본 분리 후보와 첫 실행 가상환경 생성 위험까지 기록되었으며 그 후보의 운영 배포는 이 기록으로 확인되지 않음 | 설치본 entry point → uv tool venv → site-packages. `update_check.py:693–725,1081–1128`이 설치 형태·메타데이터를 확인. 설치 경로·Git direct_url의 실관찰 근거는 위 문단 | 확인된 일반 uv 설치는 TH의 소스 직접 참조를 제거했다. 개발 실행을 명시적으로 사용하거나 PATH·PYTHONPATH를 재정의한 경로에는 경계가 달라진다 | 해결됨 |
| G06 | 일부 경로만 수정해 나머지가 뒤처짐 | W:1432의 가드가 수동 복사라 자동 배포 관리 밖. W:1644는 오래된 자동 설치기가 새 UserPromptSubmit·Read 등록을 누락. R:151,158에는 진입점 불일치 구조 기록 | `cli.py:6362,6510,6781`은 Git·nightly·registry에 공통 drain 적용. 반면 `harnesses/claude_native/bridge.py:2981–3004`와 `harnesses/codex_native/app_server.py:3613–3655`는 각 세션의 이벤트 등록을 별도로 구현 | 공통 CLI 흐름은 같은 수정의 누락을 줄인다. 외부 하네스마다 hook 이벤트·런처 경로가 달라 공통 정책 엔진을 고쳐도 이벤트 미생성 경로는 남는다 | 부분 해결 |
| G07 | 테스트 통과 뒤 설치본에서는 미발동 | W:1317–1319의 373건 통과 후 배포 실패. W:1416–1421은 실세션 시험에서 Codex Stop trust hash 불일치를 발견·수정. W:1644는 배포 상태 정상인데 hook 누락을 실세션에서 확인 | `harnesses/codex_native/app_server.py:4012–4066`은 실제 Codex 앱 서버 hook 목록을 재조회하여 누락·미신뢰를 탐지. `update_check.py:1801–1856`의 `_probe_installed_distribution`은 설치 메타데이터 확인 | Codex 신뢰 실패는 일부 시작 경로에서 잡는다. CLI 설치 확인, 평가 HTTP 200, 설정 생성 성공 각각은 실제 도구 거부 성공보다 좁은 증거다 | 부분 해결 |
| G08 | 결함 수정이 다른 동작을 회귀시킴 | W:1428은 단독 통과·후보 전체 시험 6 실패·main 2,401 통과. W:1584는 기존 검증을 모두 통과한 실제 자동 계속이 새 대화를 열어 canary가 차단. W:1624–1633은 작성 경로 변경과 읽기 경로 불일치로 알림 유실 후 수정·배포 | `cli.py:6371–6399,6790–6815`의 사후 판정은 커밋/버전 중심. `runtime/policies/builder.py:745–755`는 앞서 같은 stale snapshot 결함을 특정 호출 경로에서만 막아 다른 경로가 남았음을 코드 주석에 기록하고 현재 두 경로 모두 갱신 | O의 동일 운영 회귀는 미확인. 설치본 종단 확인 부재와 어댑터별 경로 차이 때문에 기능 하나의 정상 확인을 다른 경로까지 일반화하면 회귀가 남을 수 있다 | 신규 문제 가능 |
| G09 | 하네스 오류가 정상 업무·수정까지 중단 | W:1432,1442,1460,1468은 운영 옛 Codex 가드가 수정 워커·검증자를 막아 수정을 다시 막는 문제. W:1531은 옛 가드가 다른 작업 폴더 증거 읽기를 막아 워커 중단 | `native/native_policy_hook.py:563–576,604–652`은 평가 불능이면 관리 네이티브 프롬프트를 차단하고 도구는 수동 확인 또는 거부. `runner/policy_proxy.py:202–205`는 판정 전달 실패를 턴 취소 경로에 넘김 | 정책 서버 장애·브리지 장애·가드 오판이 관리 세션 업무 중단으로 이어질 수 있다. 기본 ASK가 일부 호출의 수동 진행을 제공하지만 요청 단계나 무인 실행을 복원하지 않는다 | 신규 문제 가능 |
| G10 | 배포 실패와 롤백 중 환경 손상 | W:1584–1585는 push 거절 뒤 체크아웃 복구까지 운영에 후보 코드 노출. 사용자 파일 무변경으로 기록. W:1317–1319는 추적된 일지로 배포가 멈추고 백업·이력 제거·ignore 뒤 복구. 롤백 자체의 사용자 환경 손상 사례는 확인하지 못했다 | `cli.py:6362–6369,6510–6517,6781–6788`는 서비스를 먼저 내리고 설치 실패를 보고. `update_check.py:1859–1886`의 `_upgrade_failure_message`는 uv/pipx가 기존 전용 환경을 교체한 뒤 빌드에 실패하면 CLI가 사라질 수 있다고 명시. 버전 메타데이터가 남으면 이전 설치가 보존됐다고 보고하고, 메타데이터가 없으면 수동 재설치를 안내한다. `install_ledger.py:266–304`의 원자적 장부 쓰기는 전체 패키지 롤백과 별개 | 설치 실패 후 커맨드 경로 안에서 이전 패키지와 서비스를 자동 복구하는 단계는 보이지 않는다. 관리 서비스 중단이 이어지고 CLI 재설치가 필요할 수 있다. 사용자 데이터 손상은 미실측 | 신규 문제 가능 |
| XG01 | 설치 상태가 정상인데 필수 hook 등록이 빠짐 | W:1644,1647은 오래된 maintenance 프로세스가 옛 설치 코드를 적용해 settings.json hook 두 개 누락. sudo나 강제 재설치 없이 당시 수동 동기화 및 실세션으로 확인 | `harnesses/codex_native/app_server.py:4012–4066`의 `trust_native_policy_hooks`는 실제 등록·신뢰를 읽고 실패를 반환. `cli.py:6790–6808`의 패키지 업그레이드 확인은 정책 등록과 독립 | O의 관리 Codex 시작 시 방어가 있으나 릴리스 설치 성공이 모든 네이티브 어댑터의 기능 상태 보증을 뜻하지 않는다 | 부분 해결 |
| XG02 | 실제 검증 관문 실패 뒤에도 배포 단계가 진행 | W:1391은 채택 기록 명령 실패 뒤 셸 명령 연결로 merge·push·배포가 진행된 후 채택 기록을 보완. W:1584–1585는 pre-push 실패 전 이미 운영 코드 노출 | `cli.py:6781–6815`는 설치 종료 코드 확인과 버전 확인 순서를 코드에서 강제. 관리 로컬 업그레이드에 TH의 독립 검증·실세션 관문 자체는 없음 | 단순 installer 실패 시 성공 안내는 막는다. 소스 병합·외부 배포 스크립트나 업무별 필수 관문까지 보호되는지는 별개 | 부분 해결 |


## XA

| ID | 증상 | TH 원인·기록 근거 | O 동작·근거 | 재발 조건·한계 | 판정 |
|---|---|---|---|---|---|
| XA01 | 검증 입력의 사용자 원문 누락 | W:1707 task.md와 claim만 전달, 사용자 원문 부재 확인 | O/runner/tool_dispatch.py:1744–1763, 2815–2817, 3393–3426 부모 지정 메시지·첨부를 자식으로 전송 | 부모가 요약과 주장만 넣어도 자식 검증 호출이 가능하다. 호출이 원문 입력을 요구하지 않는다. | 동일 문제 존재 |
| XA02 | 검증 시험 입력과 운영 입력 불일치 | W:1067 실제 알림 재생 시 FAIL·보류 99건 중 38건 누락 | O/runner/subagent_work.py:1183–1211 운영 inbox에 구조화된 터미널 결과 전달 | 운영 페이로드는 확인했다. 대응하는 검증 시험의 입력과 운영 입력을 대조할 근거가 부족하다. | 미확인 |
