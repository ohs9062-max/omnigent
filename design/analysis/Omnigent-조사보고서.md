# Omnigent 기능·요구사항 조사 보고서 — 부분 결과

결과: 1 (조사 및 요구사항별 판정 미완료)

> **후속 조사 집계 — 잠정:** 요구사항 원문 174개, 중복 ID 0개. 현재 행별 판정은 완전 충족 3개, 부분 충족 115개, 미확인 56개, 확장 가능·미연결·미구현·충돌·불필요 각 0개다. 이 수치는 조사 범위에서 얻은 분류이며 충족률이나 전수 검증 완료를 뜻하지 않는다. 이후 부록의 기존 부분 보고 문장은 작성 당시 상태를 보존한다.

## 범위와 판정 신뢰도

기준: 사용자의 A–M 요구사항과 `/home/hs/rang/omnigent/harness재정의.md`. Team Harness 종속 용어 및 Claude 전용 모델 조건은 이번 사용자의 지시대로 범용화했다. 그 외 계약은 제외하지 않았다. Omnigent 기준 HEAD `e7c44e7c1ca56f0c75e6848561f59ea56e0ee6bb`, Team Harness 기준 HEAD `fc339f7161d37ad3608d462b1e0412a4a9578332`. Omnigent의 요구 문서와 `designs/harness-{contracts,engine,legacy}.md`는 조사 전에 이미 존재한 미추적 파일이다. Team Harness에도 조사 전 미추적 파일이 있었다. 따라서 코드 줄은 조사 시점 워킹트리 기준이다.

실행 및 테스트는 수행하지 않았다. 소스 연결이나 테스트 존재는 실제 발동·테스트 통과·효과의 증거가 아니다. 아래는 정적 조사와 독립 소스 검토이며 전체 기능·호출 경로·예외 조건을 전수 확인한 결과가 아니다. A/C/D/E는 개별 항목에 가까운 표가 있으나 나머지는 관련 항목 묶음으로 기록되어 있어 요구사항별 필수 14개 필드를 모두 채우지 못했다. 전체 요구사항 수와 잠정 상태별 개수는 위에 집계했으나 최종 충족률은 산정하지 않는다. 미확인을 미구현으로 간주하지 않는다. R1–R17 및 C1 원문은 `/home/hs/rang/team-harness/design/requirements.md:21` 이하에 있으며 범용 적용에 필요한 대조도 완료되지 않았다.

## 주요 관찰과 통합 후보

| 영역 | 관찰과 근거 | 요구 대비 판단 및 다음 확인 |
|---|---|---|
| 다중 하네스·세션 | README.md:5–7, :24–57, `omnigent/harness_plugins.py:1124`, `omnigent/server/session_orchestration.py:254` | 공통 어댑터와 세션 통신은 재사용 후보. 사용자 원문 전달·역할 독립성·비용 기준 선택은 별도 확인 필요. |
| 정책·실행 경계 | `omnigent/runtime/policies/enforcement.py:20`, `omnigent/runner/policy.py:240`, `omnigent/harnesses/codex_native/hook.py:76` | 관리 세션의 정책 기능이 연결되어 있다. 독립 실행한 모든 순정 CLI에 전역 적용되는지는 미확인. 도구 호출·결과 등의 시간 초과 처리 차이를 확인할 것. |
| 검증 | `omnigent/factory/signoffs.py:156`; Team Harness `src/team_harness/crosscheck.py:954`, `auto_adopt.py:133` | Factory 승인과 독립 검증 관문은 다른 계약이다. TH 자동 검증도 제한된 대상에 적용된다. 모든 작업의 증거 연결·검증 상한·사용자 목표 판정은 미확인. |
| 사용량 | `omnigent/harnesses/codex_native/forwarder.py:10431`, `omnigent/harnesses/claude_native/status.py:32`, `omnigent/policies/builtins/cost.py:416` | Codex 누적 입력·캐시·출력 및 Claude 전달 금액과 비용 정책은 활용 후보. 구독 잔여량, 외부 CLI 전체 사용과 작업 전체의 완전한 비용 통합은 입증되지 않았다. |
| 복구 | `omnigent/runner/app.py:4091`, `omnigent/runner/subagent_recovery.py:41` | 사용자 취소 표시를 가진 턴을 복구 대상으로 삼지 않는 경로가 있다. 모든 실행 경로의 중단·완료 단계 중복 실행 방지는 미확인. |
| 자가 개선 | README.md:5–7, `omnigent/harness_plugins.py:1124` | README의 Meta-Harness는 여러 하네스를 묶는 실행 계층이다. GEPA 또는 자가 개선의 후보 생성·평가·독립 검증·승인·배포·롤백 전체 경로는 확인하지 못했다. 공식 계획 또는 실험 여부도 미확인. |
| 자원 | `omnigent/server/app.py:3120`, `:3169`, `omnigent/server/feature_flags.py:229` | 서버 성능 메트릭 주기 작업과 조건부 스케줄러가 있다. automations와 v2는 기본 활성화지만 스케줄러는 store 등 추가 조건에 좌우된다. 실제 소비량과 미사용 기능의 완전한 중단 여부는 미측정. |

### 잠정 통합 방향

- 그대로 활용 후보: 하네스 등록·모델 어댑터, 세션과 이벤트 전송, 조건부 하위 작업, 정책 판정과 승인, 사용량 수집, 컨텍스트 압축 및 일부 복구. 실제 범용 재사용과 경계는 별도 실행 검증이 필요하다.
- 설정 변경 후보: 정책 등록과 범위, 자동화·telemetry·모델별 설정. 기본값과 영향 범위가 확인되지 않은 설정을 운영에 적용하라는 제안은 아니다.
- 기존 기능 보완 후보: 사용자 목표·승인·원문을 유지하는 작업 원장, 세션 간 인계와 증거 연결, 누락 사용량과 예산의 통합, 중단·재시도 및 완료 판정.
- Team Harness에서 참고할 후보: 문서 열람 범위 추적, 검증 입력 해시와 캐시 무효화, 독립 반례 검토, 정지·쿼터 만료·배포 기록. 기존 구현의 전역 강제와 효과 역시 개별 경로 검증이 필요하다.
- 신규 설계 후보: 범용 직접 CLI의 적용 경계, 요구사항별 검증 계약과 독립성, 고비용 작업 사전 관문, 사용자 승인 아래 자가 개선. 이 분류는 구현 부재의 확정이 아니라 현재 근거로 확인하지 못한 영역이다.
- 정책 충돌: 전역 적용과 선택적 순정 세션 동시 사용의 적용 경계를 명확히 정의해야 한다. 이는 설계 과제이며 현 구현의 확정적 충돌 판정은 아니다. 사용하지 않는 웹·Factory·클라우드 기능은 유지하고 독립성 및 배경 비용을 확인한다.

## 남은 필수 조사

1. 사용자의 모든 개별 항목에 안정적인 ID를 부여하고 원문과 R1–R17/C1을 추적한 뒤 각 항목의 실행 경로·설정·기본값·테스트 단언·실행 증거·TH 중복·확장 가능성 등 14개 필드를 완성한다.
2. 관리 세션과 순정 CLI 직접 실행을 격리된 동일 입력으로 비교하여 정책·사용자 지시·문서·사용량·취소/재개·검증 이벤트를 확인한다. 기존 운영 환경은 건드리지 않는다.
3. 비용 정책의 관찰 누락과 병렬 예약, 검증 입력·결과의 최신성, 요구사항 충족 판정, 사용자 중단 후 복구와 장시간 GPU 작업 및 이미지 검증을 사례별로 추적한다.
4. 전체 기능의 선택 여부·프로세스·의존성 및 유휴 자원을 실제 측정하고, 라이선스 및 외부 CLI 조건을 배포 형태별로 검토한다. 코어 독립 실행 가능성은 미확인이다.
5. 행별 판정을 마친 다음 상태별 개수와 중복 처리 기준을 명시하고, 중요 결론을 원본과 독립 검증으로 재확인한다.

## 조사 메모와 독립 검토

아래 부록은 조사자가 원본 파일을 확인하며 작성한 부분 결과다. 경로 앞에 별도 루트가 없으면 Omnigent 또는 명시된 Team Harness 저장소를 뜻한다. 일부 표는 여러 항목을 한 행에 묶고 있으므로 최종 완성된 매트릭스로 보지 않는다.
# 범위 A/C/D/E 조사 (부분, 정적 소스만)

기준: /home/hs/rang/omnigent/harness재정의.md 3~5, 7, 9~11장. 실제 발동 로그·효과는 확인하지 않았으며 실행하지 않았다. 이 보고서는 전체 감사가 아니다.

## A 사용자 지시
- omnigent/runtime/prompt.py:181-199 `_assemble_instruction_parts`는 spec.instructions, per_request_instructions, 사용 가능한 skill 목록 순으로 수집한다. 221-255 `build_instructions`는 빈 경우 기본 문구를 넣고 프레임워크 지시를 뒤에 추가한다. AgentSpec.instructions 기본 None (omnigent/spec/types.py:1643). 모델에 전달하는 문구의 순서이지 지시 이행 강제의 증거는 아니다.
- 호출 예: omnigent/runtime/workflow.py:3188, runner/app.py:6855, 7667. Native startup은 prompt.py:302-314에서 작성자 지시와 이미지 지침만 합치며 codex_native/main.py:684-685, claude_native/main.py:4301-4302에서 호출한다. 다른 전달 경로 전체는 미확인.
- 요구 원문 3·7장은 사용자 목적·승인 범위를 우선하며 이미 명시한 승인 재요구를 금한다. Omnigent에서 이를 전역적으로 강제하는지 미확인.

## C 정책
- prompt.py:130-155 `_framework_instructions_for`: agents/spawn/web_fetch 중 하나면 하위 에이전트 완료 통지 지침, browser 그룹이면 내장 브라우저 우선 지침, 항상 workspace 이미지 지침. browser 기본 True (spec/types.py:919). 158-178에서 작성자 지시 뒤에 추가. 이는 프롬프트 안내이며 실행 차단 여부는 별도 조사 필요.
- Team Harness exec_pipeline.py:198-233 `_policy`는 작업/소유 경로와 모델·effort를 판별하고 launch_policy.check에 넘긴다. AGENTS.md:14,35-45는 전역 적용·공통 파이프라인과 shim/hook 경로를 요구한다. 모든 경로에서 실제 발동·예외·차단 강도는 미확인.
- 요구 7장 승인, 중단, 복구 및 관문 오류 계약과 Omnigent의 실제 차이는 미확인. 단순히 프롬프트에 없다는 이유로 기능 부재를 단정할 수 없다.

## D 문서
- Team Harness doc_triggers.py:154-161 `documents`는 지도 파싱 후 긴 작업 트리거가 없으면 기본 문서를 보충한다. 164-171 Codex project_doc_max_bytes 기본 32 KiB; 174-191 CLI별 자동 로딩 문서와 크기 제한을 판정한다. 실제 열람 강제 여부 및 다른 경로 미확인.
- 요구 5장 관련 원문 조회, 필요 시 상세 조회, 중복 주입 방지 및 오래된 결정 정정을 요구한다. Omnigent의 문서 지도·열람 확인 구현은 미확인. AgentSpec.instructions 주석은 AGENTS.md 내용이라 표기(spec/types.py:1643)하나 로딩 경로는 조사하지 못했다.

## E 생명주기
- Omnigent prompt.py:81-95는 하위 작업 종료 시 런타임 통지와 inbox 수집을 안내한다. 130-153에서 실제 dispatch 가능 여부 기준으로 이 지침을 선택한다. 302-306은 native startup 채널이 턴 간 지속되므로 턴별 메타데이터를 넣지 않는다고 설명한다. 런타임 자체의 종료·중단·재시도·복구·완료 판정은 미확인.
- Team Harness exec_pipeline.py:132-140 run_post는 등록된 post 단계 실행 후 자동 채택을 시도하며 예외는 무시한다. 관찰 기록 조회는 143-195에서 PID와 process_start 양쪽을 사용한다. 이것만으로 요구 4·7장 검증, 사용자 중단 후 재개 금지, 중대한 오류 차단을 충족한다고 볼 수 없다.

## 확인한 테스트 위치
- tests/runtime/test_prompt.py:260 이후 작성자·framework 순서, 빈 지침, 통지/브라우저 조건 테스트. tests/inner/test_pi_prompt_context.py:187에도 요청과 framework 지침 테스트 호출. 실행하지 않았다. Team Harness 테스트 및 동작 증거 미확인.

## 남은 조사
A/C/D/E 전체 경로, 설정 기본값, 테스트 매핑, 전역 우회 및 실행 로그와 요구사항 대조가 미완료다. 특히 문서 열람과 승인·중단·완료 관문은 근거 부족이다.

# 추가 행별 대조 (정적 확인, 테스트는 위치만 확인)

판정 표기: 부분 = 관련 수단 확인이나 요구 전부의 강제/효과 미확인; 미확인 = 조사 경로에서 구현 여부 판정 불가. 이 표의 미확인은 부재 판정이 아니다. 기본값은 확인된 경우만 적는다.

## A 사용자 지시
| 항목 | 분류와 근거 및 미확인 |
|---|---|
| 원문 보존 | 부분: parser.py:2467-2500 명시 텍스트는 그대로 반환하고 파일은 UTF-8 read_text. prompt.py:189-193 원문을 순서대로 추가. 전달 이후 저장/전송 변형과 모든 경로 미확인. |
| 목표/방법 | 미확인: prompt.py:181-199 문자열 조합 외 목표·방법을 구조적으로 분리하는 계약 미확인. |
| 필수/금지 | 미확인: 정책 엔진은 기계적 조건을 처리하나 자연어 지시를 필수/금지로 추출하는 경로 미확인. |
| 임의 축소 | 미확인: 사용자 요구 전체 추적과 조기 축소 차단 계약 미확인. |
| 최신 지시 | 부분: spawn.py:145-150 실행 중 자식에 메시지는 다음 단계 경계에서 전달; 장시간 단일 단계 중 즉시 반영되지 않음. 충돌 시 최신 지시 우선 판정 전체 미확인. |
| 문서 충돌 | 부분: parser.py:2471-2500 명시값 우선, 자동 발견 첫 문서만 사용. 의미적 충돌 검출은 미확인. |
| 워커/검증자 원문 | 부분: spawn.py:130-151 별도 자식 세션에 args 메시지 전달; 사용자 원문 전체 강제 전송·독립 검증자 원문 보존 미확인. pass_history 기본 False (spec/types.py:1668). |
| 목표 변경 | 부분: journal.py:136-144 목표가 커지거나 변경되면 재계획 지시; 사용자 승인 범위 확인·강제 미확인. |
| 승인 범위 | 부분: PolicyAction ASK (spec/types.py:1247-1260), approval 범위를 자연어 사용자 지시와 비교하는 계약 미확인. |

## C 정책
| 항목 | 분류와 근거 및 미확인 |
|---|---|
| 정책 엔진 | 부분: runtime/policies/engine.py:50-64 workflow별 PolicyEngine, function/prompt 정책. runner/policy.py:397-475 runner 측 별도 평가. Team Harness exec_pipeline.py:198-233 launch_policy 검사. 적용 범위 동일성은 미확인. |
| 사용자 정의 | 부분: spec/types.py:1407-1475 function spec 및 config, tools/manager.py:210-225 sys_add_policy/registry 자동 등록. 권한/격리 전체 미확인. |
| 우선순위 | 부분: engine.py:61-64 선언 순서, DENY 즉시 중단, ASK 누적, ALLOW 계속. runner/policy.py:403-413도 동일. 사용자 지시·시스템 간 전체 우선순위는 미확인. |
| 충돌 | 부분: runner/policy.py:407-413 후속 DENY는 ASK보다 우선, 첫 ASK 반환. 일반 자연어 충돌 검출 미확인. |
| 전후 가로채기 | 부분: spec/types.py:1201-1244 request/response, tool_call/result, llm_request/response 여섯 단계. runner/policy.py:240-263,350-395 tool 전후; 실제 전체 harness 적용은 미확인. TH exec_pipeline.py:507-512 pre 네 단계·post 두 단계 등록. |
| hook | 부분: native/native_policy_hook.py:314,409 hook 입력·결과 변환, harnesses/codex_native/hook.py:76, claude_native/hook.py:1173 평가 진입. 실제 CLI/버전별 완전성 미확인. TH launch_shim.py:209,226 전후 호출. |
| 허용/거부/변경 | 부분: spec/types.py:1247-1260 ALLOW/ASK/DENY; runner/policy.py:457-459 결과 data를 다음 입력에 합성, 378-383 결과 문자열 교체. tool 결과 ASK는 이미 실행됐으므로 거부 처리(350-363). |
| 프로젝트 | 미확인: entity 정책 scope default/session(entities/policy.py:31-35); 프로젝트별 별도 적용과 우선순위 미확인. |
| 세션 | 부분: entities/policy.py:31-35 session scope; engine.py:50-59 workflow별 엔진, 라벨 저장. |
| 범위 | 부분: 서버 default와 session scope 확인(entities/policy.py:31-35); 프로세스 외부 전역 범위 미확인. |
| 전역 | 부분: entities/policy.py:34 default는 server-wide, 운영체제 전체 CLI에 자동 적용된다는 근거는 없음. TH AGENTS.md:14 전역 요구. |
| 활성화 | 부분: DB policy enabled 기본 True(entities/policy.py:45-46,67); AgentSpec.guardrails 기본 None(spec/types.py:1673). 서버 기본 정책 실제 설치 기본값 미확인. |
| 순정 동시 | 미확인: Omnigent 외부 순정 CLI 직접 실행에도 정책 적용 여부 및 TH와 동시 충돌 미확인. |

정책 오류: runtime/harnesses/_scaffold.py:744-813은 runner/server 왕복 평가를 기다리며 제한 초과 시 TOOL_CALL 차단, TOOL_RESULT와 advisory LLM 단계 허용. human gated timeout 86400초, 나머지 120초(112-126). tests/runtime/harnesses/test_scaffold_policy_evaluation.py:185-317 해당 양쪽 테스트가 존재하나 실행하지 않음. 따라서 관문 오류의 안전성은 단계별로 구분해야 한다.

## D 문서
| 항목 | 분류와 근거 및 미확인 |
|---|---|
| AGENTS/CLAUDE | 부분: spec/parser.py:78 우선순위 AGENTS.md, CLAUDE.md, .cursorrules; 2467-2500 첫 파일만 사용. tests/spec/test_parser.py:716-758 발견 및 우선순위 테스트. |
| 자동 탐색 | 부분: 위 파서의 agent bundle root 내 탐색; TH doc_triggers.py:154-161 문서 지도와 기본값 보충. 상위 디렉터리·다른 harness의 탐색은 미확인. |
| 제공 | 부분: prompt.py:181-199,221-255 spec 지시를 시스템 텍스트에 조합. Native startup은 prompt.py:302-314. 모든 어댑터의 전송 보장 미확인. |
| 열람 확인 | 미확인: 파일 읽기와 모델이 실제로 열람/이해했는지는 다르다. 강제 확인 근거 미확보. |
| 정합성 | 미확인: 문서와 코드/다른 문서의 의미 불일치 자동 검사 근거 미확보. |
| 반복 주입 | 부분: build_instructions는 호출마다 조합, 모델 전송과 캐시 단위는 미확인; native startup은 여러 턴 지속(prompt.py:302-306). TH의 반복 제한 실제 강제 미확인. |
| 무효화 | 부분: runner/session_instructions_refresh.py:1-4,64-68 갱신 경로로 세션 지시 저장. 이미 시작된 각 native 세션 재적용·오래된 내용 제거 범위 미확인. |
| 우선순위 | 부분: parser.py:2467-2500 명시 지시가 자동 탐색보다 우선, 자동 탐색 첫 파일만; tests/spec/test_parser.py:575,716-725. |
| 근거 | 미확인: 최종 판단에 문서 원문 출처·줄을 강제하는 보편 관문 근거 미확보. |
| 세션간 전달 | 부분: session_init_protocol.py:104 session_instructions optional None, session_instructions_refresh.py:64-68 세션별 저장; 자식/롤오버 전파 전체 미확인. |

## E 생명주기
| 항목 | 분류와 근거 및 미확인 |
|---|---|
| 분류 | 미확인: 난도·실패 비용별 필수 검증 차등 자동 분류 근거 미확보. |
| 분할 | 부분: spawn.py:130-151 자식 세션 병렬 dispatch·계속 가능. spec/types.py:1681 spawn 기본 False; 필요성·비용에 따라 선택하는지 미확인. |
| 단계 연결 | 부분: journal.py:124-145 계획 전체 그래프와 상태 보존, 188-219 단계 의존 ID 표현. 자동 스케줄링/실행 강제는 미확인. |
| 상태 | 부분: journal.py:136-142 단계 ID 유지 시 상태 보존 설명; 변경·복구와 다른 세션 일치 전체 미확인. |
| 조건 | 부분: 위 depends_on 표현; 실제 선행 완료 확인/차단과 그 외 조건은 미확인. |
| 의존성 | 부분: journal.py:161-162 고유 ID·비순환, 213-216 선행 단계 ID 명세. 서버 검증 및 실행 강제 미확인. |
| 장시간 | 부분: spawn.py:145-150 단일 장시간 단계가 yield하기 전 새 메시지 미소비, 취소 도구 안내. 예산·장시간 사전 검증 전체 미확인. |
| 백그라운드 | 부분: spawn.py:141-161 병렬 자식, 완료 시 부모 깨움과 inbox; async_inbox.py:66 별도 background shell 구별. 프로세스 재시작 후 복구는 미확인. |
| 진척 | 부분: journal.py:136-138 사용자 Tasks 탭 단계, 상태 업데이트 도구 225행부터. 자동 감지·무진척 판정 미확인. |
| 자율 지속 | 부분: prompt.py:86-95 완료 통지 후 inbox 수집 지침, spawn.py:157-161 부모 idle일 때 새 턴. 원래 목표까지 지속 강제는 미확인. |
| 불필요 승인 | 미확인: 사용자 기존 명시 승인과 정책 ASK의 자동 대조 근거 미확보. |
| 조기 종료 | 미확인: 원래 요구 대비 완료되지 않은 경우 종료를 보편적으로 막는 관문 근거 미확보. |
| 전체 완료 | 미확인: 전체 요구·실행·검증·결론 별도 판정(R14) 전역 구현 근거 미확보. |
| 중단 재개 | 부분: runner/app.py:4091-4105 사용자 취소 marker면 자동 recovery turn 방지, 5637-5648 대기 메시지 삭제. session_init_protocol.py:84 resume_interrupted_turn 기본 False. tests/runner/test_app_sessions_native_workflow_messages.py:3004 중단 전달 등 테스트 존재. 모든 native 경로·경쟁 조건은 미확인. |
| 종료 조건 | 부분: 자식 완료 후 inbox 알림(spawn.py:157-161); 요구 충족을 검사한 종료 조건은 미확인. |

Team Harness 원문 요구 대비: harness재정의.md 4장은 필요 검증과 독립 검증, 5장은 문서 지도와 열람, 7장은 사용자 중단 후 자동 재개 금지, 8장은 실행/검증/결론 분리 판정을 요구한다. 위에서 관련 수단이 존재한다는 확인만으로 요구 충족을 판정하지 않는다. 런타임 발동 기록과 비교 테스트는 수행하지 않았다.
# 조사 메모 (부분 조사, 정적 읽기)

## B 코디네이터/워커
- Omnigent `omnigent/server/session_orchestration.py:61` require_owned_session, :157 require_private_bound_source, :254 require_orchestration_source는 세션 소유/비공개 경계를 검사한다. :366 orchestration_message, :394 peer_message_context, :415 resolve_manager_router_alias가 메시지와 라우팅 맥락을 다룬다. 호출부와 세부 구현은 미확인.
- `designs/FEATURE_FLAGS.md:46`은 session_orchestration 기본 On, 서버 전용, 새 orchestration 차단과 기존 작업 허용을 설명한다. 실제 플래그 선언과 테스트는 미확인.
- `examples/scribe/config.yaml:6`은 researcher 하위 에이전트 위임 예시이며 `examples/scribe/agents/researcher/config.yaml:15`은 파일 읽기 도구를 명시한다. 예시를 보편적 기본 동작으로 해석하면 안 된다.
- Team Harness는 `src/team_harness/coordinator/loop.py:75` run, :105 run_one_turn 루프와 `scripts/th-launch.sh:2` 별도 CLI 워커 실행이 있다. `design/decisions.md:19`은 coordinator 위임과 worker 실행 구분을 설명한다. 실제 전체 호출 경로와 설정 기본값 미확인.

## F 검증
- Team Harness `scripts/th-verify.sh:9`는 worker_digest.py verify를 호출하며 `src/team_harness/worker_digest.py:160` check_state, :175 check_artifacts, :250 check_numeric, :383 verification_key, :428 check_script, :500 check_hooks, :542 verify가 존재한다. `src/tests/test_initial_markdown_regression.py:6`에서 check_script를 가져온다. 세부 판정 및 기본값은 추가 확인 필요.
- Omnigent의 동등한 범용 검증 경로 및 테스트는 미확인. `examples/polly/skills/cross-review/SKILL.md:6,29`는 독립 교차 검토 예시 지시이며 강제 기능으로 입증되지 않는다.

## G AI 연구개발, M 자가발전
- 두 항목에 해당하는 구체 기능의 정의와 실제 구현, 호출 경로, 기본값, 테스트는 미확인. researcher라는 예시 이름만으로 해당 기능이 있다고 결론 내릴 수 없다.

## 범위 제한
정적 검색만 수행했고 어떤 기능이나 테스트도 실행하지 않았다. 위 내용은 완전한 기능 비교가 아니다.

## 요구사항 원본과의 관계
`/home/hs/rang/omnigent/harness재정의.md:19-21`은 전역 적용과 Claude Opus 전용 코디네이터를 요구하며 :32-44는 재량 위임, 명시적 워커 사용 시 필수 위임, 보고 근거와 독립성을 요구한다. :60-69는 기계 검수와 독립 기술 검증 분리, 실행·검증·결론의 별도 판정, 검증 상한 2회 및 성공 조건을 요구한다. :131-135는 전역 hook, 독립 반론, 실패 이력 등을 유지·보완 대상으로 든다. 위 구현의 존재만으로 이 계약 전체 충족을 입증하지 못한다. AI 연구개발은 :19에서 적용 범위로 명시되며 자가발전의 구체 조항과 구현 대응은 미확인.

## 세부 항목별 추가 조사 (미확인은 부재 판정이 아님)

| 항목 | 확인된 원본 및 판정 |
|---|---|
| B 다중모델·CLI 인증 | Omnigent `omnigent/models/codex_model_vocabulary.py:119`은 spawn 모델명 번역, `omnigent/harnesses/pi_native/credentials.py:607`은 저장된 Pi 인증 참조 확인. 전체 CLI 인증·모델 지원 범위와 기본값 미확인. TH `coordinator/system_prompt.py:83`은 단계별 모델·effort 권고이나 비용 최적화 보장은 미확인. |
| B 독립 코디네이터·직접작업·위임 | 요구사항 `harness재정의.md:21,32-36`은 Opus와 자율 직접 수행/위임을 요구. TH `design/decisions.md:19`은 기존 구현 위임 전용으로 서술하여 문서 간 차이가 있다. 실제 전역 정책 우선순위·강제 범위 미확인. Omnigent `server/routes/sessions/routes_core.py:1974`는 독립 세션에 orchestration source 요구. |
| B 인계·병렬·중복·책임 | TH `launch_prep.py:234-319`는 EXPERIMENT.md를 찾아 인계 문맥에 포함하는 경로, `coordinator/system_prompt.py:64`는 독립 작업 병렬화 지시. 중복 방지 및 책임 전체 강제와 Omnigent 비교 미확인. |
| B 독립검증 | TH `auto_adopt.py:133,183`은 조건 검사와 자동 채택 검증 시작 함수, `crosscheck.py:540,954,1059`는 채택·평가·판정 함수. 적용 범위 및 Omnigent 동등 기능 미확인. |
| F 사전검증·목표일치·요구판정 | 요구사항 `harness재정의.md:54,60-69`에 규정. 두 저장소에서 전체 요구사항 일치 기계 판정 경로는 미확인. |
| F 결과·기계분리·상태 | TH `worker_digest.py:542-618` verify는 상태·산출물·수치·스크립트·hook 결과를 합치고 전체 SKIP을 WARN 검증 없음으로 기록, 결과 JSON과 VERIFIED/VERIFY_NONE/VERIFY_FAILED 마커를 쓴다. 이 기계적 결과가 의미적 목표 검증을 보증한다고 볼 수 없다. |
| F 독립·원본·반례·증거 | TH `crosscheck.py:106,214` snapshot, :954 evaluate, :1089 반례와 증거 해시를 담는 보고서; 실제 원본 확인의 품질은 별도 검증 필요. `design/designs/independent_crosscheck.md:3`은 기본 1명, --two 2명 설명. |
| F 재검증·횟수·강도 | TH `worker_digest.py:428,856` force는 캐시를 무시한다. 요구사항 :67 최대 2회; 모든 경로에 대한 횟수·강도 강제 여부 미확인. |
| F 캐시 | TH `worker_digest.py:383-425`는 선언된 파일과 스크립트, git 상태, DONE 시각 등을 해시하며 누락·유효하지 않은 입력은 캐시를 끈다. :491 검사 중 입력 변경 시 저장하지 않는다. 검증 외부 의존성이 선언에 빠질 가능성은 호출자의 선언 정확도에 의존한다. |
| G GPU·설정·사전검증 | TH `exec_map.py:28,154-187`은 명령을 실험으로 분류, `doc_triggers.py:1460-1474`는 실험 감지 경로. GPU 자원·설정·실험 사전검증 완결성 및 Omnigent 대응 미확인. |
| G 산출물·정량·재현 | TH `worker_digest.py:250-280` 수치 검사는 results.json을 증거로 다룸. `launch_prep.py:234-319` 실험 문서 인계. 재현성 보장·정량 품질 판정 여부 미확인. |
| G 복구·시각·이미지·대리 | 실제 기능과 적용 범위 미확인. |
| M 자가진단·정책충돌·미발동·효과·실패 | TH `result_guard.py:32-33`은 검증 FAIL을 실패로 취급하는 일부 경로. 전체 자가진단 및 효과 평가 체계는 미확인. |
| M 개선생성·정책·프롬프트·코드·검증·회귀·비교·롤백·Meta·GEPA·승인 | 두 저장소의 해당 자동화 및 호출 경로 미확인. 검색 결과가 없다는 것은 구현 부재의 증거가 아니다. |

Omnigent 추가 호출 근거: `server/routes/sessions/routes_events.py:1964-2023`은 source 검사와 orchestration_message 구성을 연결하며, `server/routes/_agent_origin.py:26,178`은 호출 출처 식별과 소유 검사 경로를 포함한다. 해당 경로의 전체 테스트와 기본값을 조사하지 못했다.
# H–L 조사 (부분, 정적 확인)

- H Omnigent: `omnigent/tools/manager.py:280` 메모리 도구 등록, `tools/builtins/memory.py:50,87,114,147,184` 검색·읽기·목록·쓰기·삭제 도구. `runner/tool_dispatch.py:6481` 실행 및 `factory/beta/routes.py:190` API 경로, `db/db_models.py:767` 저장 모델, `runner/memory_guidance.py:306` 시작 안내. 호출 전체 및 기본 활성값 미확인. Team Harness의 대응 저장 기능은 미확인.
- I Omnigent: `llms/client.py:41,53` 응답 및 스트림 usage 관찰, `llms/_usage_observer.py:126` 관찰자 등록, `llms/context_window.py:261` 가격 기반 비용 계산. Cursor 외부 사용량은 `harnesses/cursor_native/usage.py:272,329` 전달·감독. Team Harness `usage_ledger.py:177,306,445` Codex 토큰과 시도 및 Claude usage 수집; `task_budget.py:26` 기본 예산 6,000,000, `:29` 적응 상한 150,000. 전체 경로와 비용 계산 비교 미확인.
- J Omnigent: `chat.py:3182` 재개 대상 결정, `harnesses/pi_native/resume.py:725,792` 세션 항목 조회 및 로컬 재개 세션 준비, Codex `harnesses/codex_native/app_server.py:5650` 재개 선적재. Team Harness `step_records.py:50,111` 단계 상태 파싱·복구 요약, `cli.py:1279` 프로토콜 재개, `protocol/mode_c.py:1102` 모드 C 재개. 장애별 복구 보장은 미확인.
- K Omnigent `spaces/progress.py:265` 세션 트리 상태; Cursor `harnesses/cursor_native/forwarder.py:740,785` 세션 및 압축 상태 게시. Team Harness `tools/agent_tools.py:1827` 에이전트 상태, `cli.py:1076` 프로토콜 상태, `status_archive.py:186` 상태 보관. 구체적 상태 전이 및 기본값 미확인.
- L Team Harness `deployment.py:173,663,801` shim·git hook·배포 상태, `:604` 워크트리 동기화. Omnigent 환경/버전 상세 미확인.
- 관련 테스트 후보: Team Harness `src/tests/test_protocol_usage.py`, `test_mode_c_resume.py`, `test_status_module.py`, `test_step_records.py`; 실행 및 각 단언은 미확인. Omnigent 테스트 상세 미확인.

정적 검색만 수행했고 두 저장소 코드나 Team Harness 기능을 실행하지 않았다. 기능의 완전성·호출 흐름·기본값·테스트 성공은 위의 제한을 넘어 확인하지 않았다.

## 요구 원문 대조
`/home/hs/rang/omnigent/harness재정의.md:83-87` 실패 기록의 재현 가능한 원인·해결·검증 및 오래된 기록 정정 요구; 89-99행 캐시·호출·재시도와 구독 차감 구분, 한도 시 정지 및 사용량 잠금 자동 만료 요구; 101-111행 사용자 중단과 무변경 권한 거부 등의 자동 재시도 금지; 131-145행 메모리·WORKLOG·감시 축소 검토, 실제 발동·효과 조사, 승인된 운영 버전과 롤백 요구; 151-153행 실제 개입·반복 실패·검증·전체 비용 지표 요구. 위 구현 후보만으로 이 요구들의 충족 여부는 판정할 수 없다. 실제 발동 기록, 테스트 단언, 적용 경로와 기본값 확인이 남았다.

## 세부 항목 추가 (정적 근거)
| 항목 | 확인된 코드와 범위 | 미확인 |
|---|---|---|
| H 이력·원인·조회·재발 | TH `state_recall.py:38,125,173,320` 미해결 실패·서명·유사 실패·주제 이력 조회; `recall_hook.py:93` 프롬프트 회상; `failure_gate.py:98` 장시간 작업 전 미조회 최근 실패 차단. 세션 없음·워커·`TH_FAILURE_GATE=0`이면 통과, 실패 건당 최대 두 차례 거부, 예외는 통과. Omnigent `runner/session_history.py:63` 세션 이력 구성, `runner/journal_tools.py:389,783` 기록·조회. | 결정 정정, 오류감지·무한반복, 예방 미발동과 실제 행동 연결 보장 |
| I 토큰·상한·잠금 | TH `task_budget.py:197` 우선순위 task.md → `TH_TASK_BUDGET_TOKENS` → 600만; `:219` cap 우선순위 상태 → context budget → soft cap; `:228` 부모 사용량 최대 5단계 합산. `agents/rate_limits.py:266` 가족별 run-local 차단, reset 신호 또는 기본 cooldown 뒤 만료. Omnigent `llms/context_window.py:216,261` 가격 조회 및 비용 계산, `runner/native_controls.py:1983,2016` Claude/Codex `/compact` 전달. | 총비용·캐시/구독 차감 통합, 도구호출·재열람·주입·폴링·재시도 비용 및 루프 제한, 결과 보존, 실제 설정 기본값 |
| J 오류·정책·복구 | Omnigent `runner/launch_failure.py:295,409,486,509,619,664,684` 터미널·턴·클라이언트 업데이트·정책 거부·모델 거부/부재·압축 모델 오류 분류. TH `agents/api_error_classifier.py:103` 에이전트 오류 분류, `stop_policy.py:66,282` 중단 분류와 계속 처리, `worker_relaunch.py:76` 재실행 사전 검사, `protocol/worktree.py:195` 체크포인트. | 각 조건에서 재시도 허용·중지, 비용/횟수 한도, 완료 단계 보존 및 프로세스 복구의 실제 보장 |
| K 기록·상태·증거 | TH `status_registry.py:13` 등록, `step_records.py:50,111` 단계 파싱과 복구 요약, `status_archive.py:186` 보관. Omnigent `runner/journal_tools.py:345,389` 재시도를 거친 기록 요청, `spaces/progress.py:265` 세션 트리 상태. | 정본 충돌, 중복 전달·알림, 과거 상태 오인·허위 완료 방지 및 증거 연계 |
| L 격리·배포·버전 | TH `protocol/worktree.py:19,76,195` 기본 `~/.team-harness/worktrees`, 생성·체크포인트; `deployment.py:801` 매니페스트와 파일 해시, 심볼릭 링크, 소스 dirty/HEAD, 워크트리 revision 검사; `:865` 자동 동기화 진입점. Omnigent 세션/모델 설정 경로 및 IDE/CLI 호환 상세 미확인. | 충돌·작업 보호, 승인과 운영 분리, 자동 배포 조건, 롤백, 세션 버전 고정 |

테스트 위치 추가: Omnigent `tests/llms/test_usage_observer.py`, `tests/harnesses/pi_native/test_pi_native_resume.py`, `tests/harnesses/codex_native/session/test_resume_rollouts.py`; TH `src/tests/test_rate_limits.py`, `test_failure_gate.py`, `test_rollover_paths.py`, `test_mode_c_resume.py`. 파일 존재와 이름만 확인했고 단언·실행 결과는 확인하지 않았다.
결과: 1

# Omnigent 기능 표면 조사 (정적 조사, 부분)

대상 /home/hs/rang/omnigent. 실행이나 테스트 없이 README·코드만 확인했다. 전체 목록 및 기본 서버 자원 사용량은 완전하게 검증하지 못했다.

- 핵심 표면: 기기 간 세션 동기화, 다중 에이전트 감독, 모델/게이트웨이 선택, 공유 및 대화 포크, 클라우드 샌드박스, 정책·승인·비용 제한 (README.md:24). 구현의 세부 조건은 미확인.
- CLI `omnigent`, `omni`는 같은 `omnigent.cli:main` 진입점 (pyproject.toml:436). YAML 에이전트의 Python 함수, MCP 서버, 하위 에이전트 및 ACP 하네스 확장 (README.md:775). `editors/vscode` 확장 디렉터리 존재, 정확한 지원 범위 미확인.
- feature-map에 세션, 자동화, 터미널, GitLab/Azure DevOps, PR, 검색, Chrome, 샌드박스 등의 기능 문서가 있다. 각 기능의 기본 활성화 여부는 미확인.
- Apache 2.0 (LICENSE:1). Python >=3.12, 기본 의존성에 FastAPI, uvicorn, MCP, OpenAI, HTTPX, SQLAlchemy 관련 구성 등 (pyproject.toml:1). 선택 의존성의 전체 분류는 미확인.
- 사용 추적은 README.md:834에서 기본 수집으로 설명. 코드상 `OMNIGENT_ANALYTICS=0`, `OMNIGENT_DISABLE_TELEMETRY=true`, `DISABLE_TELEMETRY=true`, `DO_NOT_TRACK=1`, 또는 사용자 config의 `telemetry: false`로 억제하며 최초 판정 캐시 (omnigent/telemetry/client.py:250). 구체 전송량과 다른 관측 기능은 미확인.
- 자동화 스케줄러는 `automations_enabled` 및 저장소 존재 조건으로 시작 (omnigent/server/app.py:3169); 구현에 따라 타이머 또는 폴러. 설정 기본값 poll 15초, 재시도 30초, 갱신 30초, 복구 30초, 배치 100 (omnigent/server/scheduled/config.py:12). 이것이 기본 설치에서 활성인지는 미확인. 다른 백그라운드 작업과 CPU·메모리·DB·네트워크 소비는 미확인.
- 기능을 쓰지 않아도 코어가 반드시 실행하는 경로, 기능별 비활성화 가능성과 부작용, 테스트 근거는 아직 확인하지 못했다. 이 보고만으로 기능 전체나 경량화 가능성을 단정할 수 없다.

## 보완: 기능군별 근거 및 독립성

| 기능군 | 구현·문서 근거 | 기본/선택 및 독립 사용 확인 범위 |
|---|---|---|
| CLI·대화·서버 | `omnigent/cli.py`, `omnigent/chat.py`, `omnigent/server/app.py`, README.md:64 | CLI 실행점 두 개가 동일; 별도 서버 없이 모든 기능을 쓸 수 있는지 미확인 |
| 웹·모바일 세션·파일·터미널 | `web/`, `omnigent/server/routes/`, `omnigent/host/`, `omnigent/terminals/`; README.md:26 | 서버 기반 동기화 설명; 미사용 시 관련 프로세스가 완전히 꺼지는지 미확인 |
| 하네스·다중 에이전트 | `omnigent/harnesses/`, `omnigent/runtime/`, `omnigent/spec/`, README.md:30, 775 | YAML에서 하네스와 하위 에이전트 선택; 각각 단독 구동의 완전한 의존 관계 미확인 |
| 모델·제공자 | `omnigent/llms/`, `omnigent/inference_config.py`, README.md:36, 607 | 모델·API 키·게이트웨이 선택 가능; 각 제공자의 외부 설치 조건 미확인 |
| 공유·인증·권한 | `omnigent/server/auth.py`, `permissions.py`, `accounts_bootstrap.py`, README.md:39, 676 | 공유는 사용자가 선택; 인증 기본 조건과 비활성 시 보안 범위 미확인 |
| 클라우드·관리형 샌드박스 | `omnigent/sandbox/`, `omnigent/server/managed_hosts.py`, README.md:43 | 제공자별 extras 존재; 생성은 선택적. 서버에 구성 없을 때 reaper 미기동(app.py:3298); 설치만으로 독립 운용 가능 여부 미확인 |
| 정책 | `omnigent/policies/`, `omnigent/server/permissions.py`, README.md:56, 735 | 승인·도구 제한·비용 정책 기능. 기본 정책이나 사용 안 할 때 비용 미확인 |
| 자동화 | `omnigent/server/scheduled/`, `omnigent/server/feature_flags.py:229`, `tests/server/test_feature_flags.py:24` | `automations`, `automations_v2` 기본 true. app.py:3169는 store 존재도 요구. 플래그 해제 가능하나 전 서버·기존 작업에 미치는 영향 미확인 |
| 확장 | `docs/AGENT_YAML_SPEC.md`, `omnigent/tools/`, `omnigent/server/mcp_gateway.py`, README.md:775 | YAML 함수·MCP·하위 에이전트 선택 가능; MCP registry/gateway는 README에서 prototype. 외부 서비스와 자격 증명 필요 여부는 구성별 상이 |
| VS Code | `editors/vscode/README.md:1` | 실행 중 로컬 서버를 iframe으로 표시하는 별도 확장. 자동 탐지 또는 localhost URL; 원격 서버, 선택 전송 등은 지원 범위 밖 |
| Git·외부 연동·Factory | `omnigent/git_providers/`, `omnigent/integrations` 대신 저장소 최상위 `integrations/`, `omnigent/factory/`, `feature-map/` | 기능·구현 존재; 제공자별 활성 조건과 독립성 미확인 |

## 백그라운드와 자원

- app.py:2951의 lifespan은 telemetry 초기화, policy registry 로드 및 종료 정리를 수행한다. app.py:3120은 10초마다 성능 스냅샷을 OTEL publisher로 보내는 코루틴을 시작한다 (`performance_metrics.py:1097`). 실제 외부 전송 여부와 비활성화 방법은 미확인. 이는 위 사용량 telemetry opt-out과 동일하다고 단정할 수 없다.
- 자동화 두 플래그는 기본 true (`feature_flags.py:229`); store도 있을 때 스케줄러 시작 (`app.py:3169`, 3268). 기본 V2 경로의 폴링 설정은 15초 (`scheduled/config.py:16`). 쿼리 수와 빈 저장소 시 실제 실행량은 미확인. 시작 실패 시 30초 재시도 (`app.py:3280`).
- sandbox 설정과 host store가 있을 때 reaper 시작 (`app.py:3298`). Factory 인스턴스 존재 시 알림 시작, 추가 조건에서 stuck-tool 점검 시작 (`app.py:3337`). 각 설정의 기본값과 실제 반복 비용은 미확인.
- Telemetry opt-out은 `tests/test_telemetry.py:400` 및 464에 관련 테스트가 있으나 이 조사에서 실행하지 않았다. 기본 플래그 테스트도 `tests/server/test_feature_flags.py:24`에 있다.

## 패키징

기본 설치 의존성과 정확한 제한은 `pyproject.toml:24-151` 참조. 예: Python >=3.12, FastAPI, Starlette, uvicorn, HTTPX, MCP, OpenAI, SQLAlchemy/Alembic. `pyproject.toml:153` 이후 선택 extras에는 postgres/cockroachdb, tracing, agents-sdk, provider별 sandbox(Modal, Daytona, Blaxel, Boxlite, E2B, Kubernetes 등), AWS Bedrock/KMS/S3, Vertex, Vault, Cursor, Copilot, Slack, Databricks가 있다. extra가 비어 있어도 외부 실행 파일 또는 다른 경로가 필요할 수 있으며 확인하지 않았다. `default-groups=[]`는 개발 의존성 그룹의 기본 설치 제외를 뜻하며 모든 optional 기능의 런타임 비활성화를 증명하지 않는다.
결과: 1

# 독립 반증 검토

원본 위치는 Omnigent /home/hs/rang/omnigent, TH /home/hs/rang/team-harness. 정적 코드와 테스트 소스만 읽었다. 실제 설치본 설정, 순정 CLI 발동, 모델 호출, 비용 청구 및 테스트 성공은 미측정이다.

| 쟁점 | 독립 확인과 경계 |
|---|---|
| 순정 CLI 전역 정책 | ace의 프롬프트 결론만으로는 불충분하다. Omnigent의 실제 정책 표면은 docs/POLICIES.md:11–67의 서버/에이전트 정책 설정, omnigent/runner/policy.py:182,240,265,350의 spec 기반 도구·시작·결과 판정, runtime/policies/enforcement.py:20의 집행이다. omnigent/cli_native.py:245–265에서 Omnigent 래퍼가 백엔드를 확보하며 omnigent/cli.py:4363–4408에서 daemon이 runner를 띄운다. 이 호출 사슬의 보장 범위는 Omnigent 관리 세션이다. 직접 기동한 Claude/Codex를 Omnigent 전역 정책에 귀속시키는 설치 경로는 확인하지 못했다. TH는 src/team_harness/deployment.py:129,150,296,342–460,678에 PATH 설정·Claude 홈 설정·Codex 홈 훅 및 신뢰 등록·git hooks 설치 경로가 있다. 이것은 실제로 등록되고 해당 훅이 발동하는 경로를 통제할 수 있다는 소스 근거다. 모든 호스트·설치 상태·도구 이벤트의 포괄 관측은 입증되지 않았다. |
| 독립 검증 | Omnigent의 Polly 예시 외에도 Factory sign-off 구현(omnigent/factory/signoffs.py:65,92,156)이 있으며 tests/factory/test_signoffs.py:72,145,197,263,331에 승인 여정, 스냅샷/철회, 경합, 역할 확인 검증이 있다. 제품 워크플로의 명시적 승인이다. 이 근거로 임의 작업마다 독립 실행자를 띄워 원본과 반례를 확인하는 공통 관문을 인정할 수 없다. TH의 src/team_harness/crosscheck.py:106,214,954,1089는 입력 스냅샷, 평가, 증거 해시, 반례를 연결하며 src/tests/test_crosscheck.py:183,298,319의 중복·독립 지시서, 변경 감지 테스트로 보강된다. 자동 채택은 auto_adopt.py:133–153,183–217에 조건이 있다. 코드 2 또는 성공한 실험 등이 대상이며 중단·중복·쿼터 등을 제외하므로 모든 작업 자동 독립 검증 주장은 과장이다. |
| 원문 추적 | TH의 src/team_harness/doc_triggers.py:820–879,917–1020,1275는 셸/도구 열람과 행 범위를 기록하고 원문 인용을 파일과 대조해 조치 게이트에 연결한다. src/tests/test_doc_rule_gate.py:284,807은 오인용과 열지 않은 범위를 다룬다. 기록 가능한 열람과 인용 대조이며 이해 여부는 판정할 수 없다. 확인된 Omnigent의 작성자/프레임워크 지시 합성(omnigent/runtime/prompt.py:181–255)과 테스트(tests/runtime/test_prompt.py:260 이후)는 이 관문과 다른 계약이다. Omnigent 동등 범용 경로는 미확인. |
| Meta-Harness·GEPA | README.md:5–7에서 meta-harness는 여러 CLI의 공통 실행·조정 계층이다. omnigent/harness_plugins.py:1124와 api/routing/v1/routing.proto:19도 어댑터/라우팅 맥락이다. 현지 designs/harness-engine.md:26도 자기개선 실행 경로 미확인으로 표시한다. TH의 자동 채택 검증과 배포 검사는 피드백·배포 구성요소의 근거다. 두 구현 모두에서 GEPA식 후보 생성 → 동일 평가 입력 비교 → 사용자 승인 → 운영 반영/롤백의 자동 경로는 이 검토에서 입증되지 않았다. |
| CLI 모델비용 | hj는 Cursor만 언급했으나 Omnigent에서 Codex thread/tokenUsage/updated 처리(omnigent/harnesses/codex_native/forwarder.py:1095,10431–10460)와 캐시 입력 구분, 모델명 기반 서버 가격 산정이 확인된다. tests/harnesses/codex_native/session/test_usage.py:155–207,357이 누적/캐시 전달 및 모델 식별자 계약을 확인한다. Claude는 CLI statusLine의 누적 total_cost_usd를 캡처하며 omnigent/harnesses/claude_native/status.py:32–62와 tests/harnesses/claude_native/test_claude_native_status.py:82–106에서 값 저장을 확인한다. 보고값과 추정 달러는 구독의 실제 rate-limit 잔량·청구를 보증하지 않는다. TH usage_ledger.py:177,306,445 및 task_budget.py:197–228 역시 보고된 토큰과 작업 예산의 근거다. |
| 기본 백그라운드 | Omnigent 무인자 진입은 TTY에서 start, 비TTY에서 help(omnigent/cli.py:2441–2447), tests/cli/test_cli.py:6952,6976가 분기를 확인한다. omnigent server는 기본 포그라운드이고 --background 선택이 분리돼 있다(cli.py:4863–4871,4904–4913). run/attach/claude/codex 등은 설정 해석 후 로컬 daemon/서버를 재사용하거나 띄울 수 있다(cli.py:4363–4408). CLI 자체가 즉시 반환하거나 모든 에이전트 턴이 자동 분리된다는 결론은 이 daemon 수명 근거로 성립하지 않는다. |

검증 기준은 각 항목의 파일과 인용 테스트 단언 대조이다. 실제 정착 여부를 판단할 때에는 같은 표본 작업에 대해 순정 CLI 직접 호출과 관리 래퍼 호출 각각에서 정책·문서·비용·종료 이벤트를 비교해야 한다.

---

## 후속 조사: 원문 식별자와 실행 근거

사용자 지정 원문 `/home/hs/rang/omnigent/요구사항.md`에서 `- [A-M][0-9][0-9].` 형식의 항목을 추출한 결과 174개이며 중복 ID는 0개다. A 10, B 13, C 13, D 10, E 15, F 15, G 11, H 11, I 22, J 14, K 12, L 12, M 16이다. 원본과 저장소 HEAD는 이전 조사 시점과 같고 신규 요구사항 파일은 기존 미추적 파일로 확인했다. 이 절은 앞부분의 시험 미실시 진술 이후 수행한 추가 조사다.

### 선택된 격리 시험

Omnigent 기존 Python과 pytest를 이용해 사용자 환경 설정 및 기존 데이터베이스를 쓰지 않도록 임시 데이터 경로·임시 SQLite fixture, `--confcutdir=tests/runtime`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`를 사용했다. 공통 루트 conftest를 제외하고 테스트 프로세스 안에서만 `db_uri`를 대체한 경계다. 실제 native CLI, 외부 서비스, 브라우저와 모델 API는 호출하지 않았다.

- `tests/runtime/policies/test_function_policy.py`, `test_approval.py`, `tests/runtime/harnesses/test_scaffold_policy_evaluation.py`: 합계 98 passed, 경고 8개. 함수 정책의 허용·거부, 오류, approval 및 정책 평가 통신 timeout 등을 다룬다.
- `tests/runtime/policies/test_ask_cycle_e2e.py`: 10 passed, 경고 7개. DB·엔진·MCP elicitation과 가짜 대기 경계에서 승인·거부·취소·timeout의 라벨 처리 및 복합 ASK를 확인한다. 이 테스트 이름의 e2e는 실제 CLI·서버·UI 전체 실행을 뜻하지 않는다.
- 오류 분류 테스트는 328 passed, 4 failed: httpx 및 SQLAlchemy 미설치로 관련 import가 실패했다. 전체 통과로 취급하지 않는다. 이 결과의 정확한 환경과 재현 명령은 추가 확인 중이다.

정책 시험 실행 방식: `/home/hs/rang/omnigent`에서 격리 디렉터리를 만들고 `OMNIGENT_DATA_DIR`을 지정한 후 `~/.local/share/uv/tools/omnigent/bin/python`에 설치된 pytest를 사용했다. PYTHONPATH에는 Omnigent checkout과 기존 Python 3.12 pytest 의존성 경로를 지정했다. 프로세스 내부 pytest plugin이 `tmp_path / 'isolated.db'`를 사용하도록 `db_uri` fixture를 제공했다. 기존 테스트 파일과 운영 DB는 수정하지 않았다. 개별 테스트의 코드·assert는 `tests/runtime/policies/test_function_policy.py:131`, `:681`, `tests/runtime/policies/test_ask_cycle_e2e.py:189`, `:220`, `:251`, `:275`, `:304`, `:338`, `:362`, `:407`을 참조한다.

### 추가 확인된 중요한 제한

- `omnigent/runner/tool_dispatch.py:3293–3319`의 선택적 자식 비용 예산 정책 등록이 HTTP 오류 또는 오류 응답으로 실패하면 경고만 남기고 계속 진행한다. 따라서 이 경로는 요청한 예산의 무조건적인 강제 관문이 아니다. 부모·전역 정책이 별도로 작동할 가능성까지 배제하는 주장은 아니다.
- `omnigent/runner/subagent_routing.py:289–305`에서 자식 라우팅은 session override가 정확히 `on`일 때만 활성화되고 매 spawn에서 읽는다. 모델 비용·난도·가용성을 종합한 최적 선택 보장은 별도다.
- `omnigent/server/feature_flags.py:363–370`의 장기 메모리 기능은 기본 off다. `omnigent/spec/types.py:927`의 도구 그룹 기본값만으로 서버 기능이 활성화된다고 판단할 수 없다.
- `omnigent/factory/signoffs.py:155–190`은 승인 상태 및 승인 대상 SHA 등을 확인한다. 독립 검증자가 원문·반례·실제 결과를 검사했다고 증명하는 기능과 구별해야 한다.
- `omnigent/runtime/compaction.py`에는 자체 압축, `omnigent/runner/native_controls.py:1983,2016`에는 일부 CLI의 native compact 전달 경로가 있다. 두 경로는 구분되며 압축 미발동 시 모든 실행 경로의 강제 상한은 미확인이다.
- `omnigent/server/app.py:3120` 및 `omnigent/server/performance_metrics.py:1097`은 기본 10초마다 서버 메트릭 snapshot을 발행한다. 자동화 플래그는 기본 on이지만 스케줄러의 시작에는 별도 store 조건이 있다. 실제 CPU·메모리·DB·네트워크 사용량은 미측정이다.

## A·C·D·E 요구 ID별 보강

원문은 `/home/hs/rang/omnigent/요구사항.md`에서 그대로 가져왔다. 근거는 Omnigent `e7c44e7c1` 및 TH `fc339f716`의 정적 경로와 아래 격리 실행이다. 행의 상태는 명시한 경계에 적용한다. 미확인은 확인한 경로와 조사 제약을 기록한다.

각 행에서 목적·설계 의도·충돌·모델 영향·비용·사용자 개입·유지 판단·연쇄 회귀(01·02·08–13)는 프로필을 참조한다. 코드 근거(03·14), 실행 경로(04), 발동 조건과 확인 가능한 기본 설정(05), 실제 기록(06), 예외·미발동(07)은 행에 적었다. 기본값이 행에 없는 경우 조사한 경로에서 별도 설정값을 확인하지 못했다.

| 프로필 | 01 존재 목적 | 02 설계 의도 | 08 충돌·중복 | 09 모델 판단 영향 | 10 토큰·실행 비용 | 11 사용자 개입 감소 | 12 유지·보완·통합·제거 | 13 연쇄 영향·회귀 |
|---|---|---|---|---|---|---|---|---|
| P | 사용자가 지시한 범위와 권한을 작업에 유지 | 원문 조합·전달·권한 수단을 작업 단계에 연결 | TH 지시·원문 전달 요구와 목적 겹침. 양쪽 지시의 의미 충돌 미검증 | 실제 지시 이행 변화 미측정 | 입력·재지시 비용 비교 미실행 | 기존 승인 재사용 횟수 비교 미실행 | 기존 전달 수단 유지 검토. 원문 식별자와 승인 범위 추적 보완 후보 | 초기·추가 메시지, 워커·검증자, native 재개 전파 회귀 |
| Q | 실행 관문에서 허용·거부·승인 및 변경 | 관리 정책의 단계별 합성과 adapter hook 연동 | TH 공통 execution policy와 중복 가능. 동일 입력의 양쪽 동시 실행 미검증 | 판정·승인 단언은 일부 통과. 모델 판단 변화 미측정 | 실제 요청 수·지연·토큰 미측정 | 승인 흐름 단위 검증만 수행, 실제 요청 빈도 미측정 | 관리 엔진 유지 후보. hook 중복 제거는 범위와 장애 동작 대조 후 판단 | 승인 차단·정책 순서·scope·timeout·입력 변경 계약 회귀 |
| R | 필요한 문서와 핵심 근거를 작업에 전달 | 문서 탐색, 채널별 전달과 갱신 | TH 문서 지도 및 열람 관문과 역할 일부 겹침. 직접 hook 동시 발동 미검증 | 문서 열람·이해 및 판단 변화 미측정 | 중복 주입·조회·압축 비용 미측정 | 문서 안내·재지시 감소 미측정 | 탐색·전달 유지 검토. 의미 대조·열람 근거 보완 후보 | 지시 선택 우선순위, 실시간 갱신, 자식·재개 문맥 회귀 |
| S | 작업을 단계로 실행하고 최초 요구를 기준으로 종료 | 계획 그래프·상태·백그라운드·중단·완료 이벤트 | TH 설계·Stop·검수와 일부 겹침. 상태 쓰기와 외부 실행 및 최종 목적은 별개 | 모델의 조기 종료 및 방향 유지 영향 미측정 | 장시간 작업·재개·폴링 비용 비교 미실행 | 사용자 중단과 반복 승인 실제 빈도 미측정 | 그래프·상태 수단 유지 검토. 종료 판정에 요구·검증 근거 연결 후보 | 상태 표시, 단계 차단, 자동 복구, 취소 및 통지 회귀 |

실행 근거 T1은 `tests/runtime/policies/test_function_policy.py` 42개, T2는 `tests/runtime/policies/test_approval.py` 44개, T3는 `tests/runtime/harnesses/test_scaffold_policy_evaluation.py` 12개로 총 98개 통과(8 warnings, 28.72초)다. T4는 `tests/runtime/policies/test_ask_cycle_e2e.py` 10개 통과(7 warnings, 8.70초)다. T1은 함수 ALLOW·DENY, config, data 및 예외 결과를, T2는 accept·decline·timeout 및 승인 데이터 처리를, T3는 tool-call timeout DENY 및 tool-result/LLM advisory timeout ALLOW를, T4는 승인·거절·취소·시간 초과, 복수 ASK 및 다음 평가의 라벨 상태를 단언한다. T4는 엔진·임시 DB·elicitation 이벤트 통합 경계에서 대기 대역을 사용했다. 경고는 제외한 pytest 플러그인 설정과 SQLAlchemy 폐기 알림이었다. native CLI와 TH 실제 실행은 하지 않았다.

실행은 Omnigent checkout에서 `~/.local/share/uv/tools/omnigent/bin/python`으로 했으며 checkout과 `/home/hs/orca/workspaces/team-harness/fix-sol61/.venv/lib/python3.12/site-packages`를 `PYTHONPATH`에 넣었다. `OMNIGENT_DATA_DIR`을 새 임시 디렉터리로 지정하고 `OMNIGENT_TEST_DB_URI`를 제거했다. `OMNIGENT_DISABLE_CATALOG_LOOKUP=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1`으로 실행했다. pytest 인자는 `-o addopts= -p no:cacheprovider -p pytest_asyncio.plugin --confcutdir=tests/runtime --tb=short -q` 뒤에 해당 파일 경로다. 루트 conftest의 visual snapshot 플러그인이 없어 이를 제외했으며 `pytest.main(args, plugins=[IsolatedDatabase()])`의 인메모리 플러그인이 `@pytest.fixture def db_uri(self, tmp_path)`에서 `f"sqlite:///{tmp_path / 'isolated.db'}"`를 반환했다. 기존 테스트·fixture·운영 설정을 변경하지 않았다.


### A

| ID | 요구 원문 | 상태 | 구현·실행 경로 및 근거 | 발동 조건·설정 | 예외·확인 경계 | 01·02·08–13 | 테스트 단언·실행 기록 |
|---|---|---|---|---|---|---|---|
| A01 | 사용자 지시 원문 보존 | 부분 | spec/parser.py:2467-2500 → runtime/prompt.py:181-199 | 명시 지시·bundle 파일의 문자열을 수집해 조합 | 빈 문자열 제외. 메시지 저장·압축·재개 원문 동일성 미확인 | P | 없음 |
| A02 | 사용자 목표와 구현 방법 분리 | 미확인 | runtime/prompt.py:181-199, tools/builtins/journal.py:128-162 | 문자열과 계획 도구를 대조 | 최초 사용자 목표와 구현 방법을 분리해 보존하는 필드 미확인 | P | 없음 |
| A03 | 필수 조건 및 금지 조건 관리 | 부분 | runtime/policies/engine.py:390-420 | 명시된 정책 결과를 합성 | 자연어 요구의 필수·금지 추출과 실행 적용 미확인 | P | 없음 |
| A04 | 사용자 지시의 임의 해석·축소 방지 | 미확인 | runtime/prompt.py:181-199, tools/builtins/journal.py:128-162 | 원문 조합 및 계획 생성 | 원문 범위를 설계·산출물과 대조하는 관문 미확인 | P | 없음 |
| A05 | 최신 사용자 지시 반영 | 부분 | tools/builtins/spawn.py:145-150 | 실행 중 자식에 다음 단계 경계에서 새 메시지 전달 | 긴 단일 단계에서는 즉시 반영 안 됨. 의미상 우선순위 미확인 | P | 없음 |
| A06 | 기존 문서와 최신 지시의 충돌 처리 | 부분 | spec/parser.py:2467-2500 | 명시 지시가 자동 문서 탐색보다 우선 | 문서와 최신 지시의 의미 충돌 해결은 미확인 | P | parser:716-758 탐색·우선순위, 미실행 |
| A07 | 사용자 원문의 워커 전달 | 부분 | tools/builtins/spawn.py:130-151, spec/types.py:1668 | 호출자가 작성한 메시지를 자식에 전달 | pass_history 기본 false. 원문 전체 의무 전달 미확인 | P | 없음 |
| A08 | 사용자 원문의 검증자 전달 | 미확인 | tools/builtins/spawn.py:130-151 | 일반 자식 메시지 경로 확인 | 독립 검증자 전용 원문 전달 계약 미확인 | P | 없음 |
| A09 | 작업 목표 변경 감지 | 부분 | tools/builtins/journal.py:136-144 | 목표 변경 시 새 계획을 쓰도록 지시 | 자동 감지 및 승인 강제 미확인 | P | 없음 |
| A10 | 사용자 승인 범위 관리 | 부분 | runtime/policies/approval.py:127-159, server/routes/sessions/routes_hooks.py:484-499,696-705 | elicitation 응답과 일부 native tool·host 허용 범위 처리 | 자연어 사용자 허가의 공통 권한 범위 변환 미확인 | P | T2 응답 판정 확인. native 범위 미실행 |

### C

| ID | 요구 원문 | 상태 | 구현·실행 경로 및 근거 | 발동 조건·설정 | 예외·확인 경계 | 01·02·08–13 | 테스트 단언·실행 기록 |
|---|---|---|---|---|---|---|---|
| C01 | 정책 엔진 | 완전 | runtime/policies/engine.py:239,390-420, runner/policy.py:397-475 | 관리 정책을 phase별로 평가 | 두 평가 경계의 모든 적용 조건 동등성 미확인 | Q | T1/T4 엔진·함수·ASK 경계 |
| C02 | 사용자 정의 정책 추가 | 완전 | spec/types.py:1407-1475 → tools/manager.py:210-225 → runtime/policies/builder.py:144-165,824-827 | 함수 정책을 구성하고 sys_add_policy를 승인 관문으로 전달 | 동적 등록의 native 실제 CLI·권한 격리 전수 미실행 | Q | T1 설정·결과·예외 및 함수 동작. 등록 경로 정적 |
| C03 | 정책 우선순위 관리 | 부분 | runtime/policies/builder.py:699,733-734,824-833,845-851 → engine.py:390-420 | 세션·루트→부모·자식 에이전트→DB default→caps default→필수 승인 순서. DENY 즉시 종료, ASK 누적 | 사용자 자연어 지시 우선순위에는 별도 계약 필요 | Q | T4 복수 ASK 합성. 전체 scope 순서는 정적 |
| C04 | 정책 충돌 감지 | 부분 | runtime/policies/engine.py:390-420, builder.py:816-833 | DENY가 ASK보다 우선하고 동일 이름 부모·자식 정책 모두 실행 | 충돌의 별도 진단 또는 자연어 정합성 탐지는 미확인 | Q | T4 복수 ASK 합성. 별도 진단 미실행 |
| C05 | 실행 전후 가로채기 | 부분 | spec/types.py:1201-1244 → runner/policy.py:240-263,350-395 | 여섯 phase 정의 및 tool 실행 전후 평가 | 모든 adapter·직접 실행 동등성 미확인 | Q | T3 왕복·단계별 timeout. CLI 미실행 |
| C06 | Hook 및 이벤트 기반 실행 제어 | 부분 | harnesses/codex_native/app_server.py:3623-3654, harnesses/claude_native/hook.py:1173-1213 → native/native_policy_hook.py:588-647 | native pre/post·submit 이벤트. 평가 불능시 대화형 pre 기본 ASK, deny 설정 시 DENY, submit 차단 | 실제 CLI·버전별 동작 미실행. scaffold와 fallback 다름 | Q | T3 scaffold 경계만 실행. native helper 기존 단언 tests/test_native_policy_hook.py:471-550 미실행 |
| C07 | 명령 실행 허용·거부·변경 | 부분 | runner/policy.py:240-263,378-383,457-459 → native/native_policy_hook.py:409-510 | 관리 tool 허용·차단·입력이나 결과 변환 | 외부 프로세스 전체 명령 변환 미확인. 실행 후 평가로 실행을 되돌릴 수 없음 | Q | T1 함수 정책 ALLOW·DENY·data. native CLI 미실행 |
| C08 | 프로젝트별 정책 | 미확인 | entities/policy.py:31-35 | default·session scope 확인 | 프로젝트 단위 별도 scope 및 우선순위 미확인 | Q | 없음 |
| C09 | 세션별 정책 | 완전 | entities/policy.py:31-35 → runtime/policies/builder.py:699,845-851,2087 | 세션 정책과 자식의 루트 세션 상속 | 루트 상속의 실제 CLI 발동 미실행 | Q | 기능 경로 정적. T2/T4 세션 상태 시험은 상속 검증에 미포함 |
| C10 | 정책 적용 범위 관리 | 부분 | runtime/policies/builder.py:535-563,845-851 | 서버 default·세션·자식 상속 및 phase/tool selector | 프로젝트·OS 범위 동등 적용 미확인 | Q | 없음 |
| C11 | 전역 적용 | 부분 | runtime/caps.py:97, server/routes/sessions/routes_hooks.py:1122-1185 | 서버 default 정책 목록 기본 빈 배열. 관리 hook에서 매칭 정책이 없으면 허용 fast path | 운영체제 모든 CLI 직접 실행에 적용되는 경로 및 실제 배포 상태 미확인 | Q | 없음 |
| C12 | 세션별 활성화 및 비활성화 | 부분 | entities/policy.py:45-46,67, runtime/policies/builder.py:144-165,824-827 | 개별 enabled 기본 true. 필수 승인 정책 별도 추가 | 세션의 전체 guardrails 일괄 토글 기능 미확인 | Q | 없음 |
| C13 | 하네스 적용 세션과 순정 세션의 동시 사용 | 미확인 | harnesses/codex_native/hook.py:102-110 | 관리 세션 밖 no-op 경로 확인 | 순정·관리 세션 동시 실행 및 TH hook 충돌 미실행 | Q | 없음 |

### D

| ID | 요구 원문 | 상태 | 구현·실행 경로 및 근거 | 발동 조건·설정 | 예외·확인 경계 | 01·02·08–13 | 테스트 단언·실행 기록 |
|---|---|---|---|---|---|---|---|
| D01 | AGENTS.md 및 CLAUDE.md 처리 | 부분 | spec/parser.py:78,2467-2500 | bundle root에서 AGENTS.md→CLAUDE.md→.cursorrules 첫 파일 | 모든 native 자체 탐색과 상위 디렉터리 일치 미확인 | R | tests/spec/test_parser.py:716-758 탐색·우선순위, 미실행 |
| D02 | 관련 문서 자동 탐색 | 부분 | spec/parser.py:2467-2500 | bundle root의 알려진 지시 파일 탐색 | 사용자 작업 의미 기반 관련 문서와 상위 탐색 미확인 | R | 없음 |
| D03 | 작업에 필요한 문서 자동 제공 | 부분 | runtime/prompt.py:302-314,373-383 | startup 및 턴 지시 전달 채널을 구분 | 미전달·미선언 native 채널은 텍스트 없음. 관련 문서 자동 선별 미확인 | R | 없음 |
| D04 | 필수 문서 열람 확인 | 미확인 | TH src/team_harness/doc_triggers.py:820-855,1275-1289 | 문서 읽기 이벤트 기록 및 조건부 gate | worker 및 TH_DOC_GATE=0 예외. Omnigent 자체의 전 경로 열람 확인 미확인 | R | TH 미실행 |
| D05 | 문서 내용과 사용자 지시의 정합성 확인 | 미확인 | spec/parser.py:2467-2500 | 명시 지시와 탐색 순서 규칙 확인 | 문서 내용과 사용자 지시의 의미적 대조 관문 미확인 | R | 없음 |
| D06 | 불필요한 문서 반복 주입 방지 | 부분 | runtime/prompt.py:302-306,373-383 | 영속 startup 채널과 턴 조합 구분 | 전 adapter 중복 제거 및 실제 입력 토큰 절약 미측정 | R | 없음 |
| D07 | 오래되거나 잘못된 문서의 무효화 | 부분 | runner/session_instructions_refresh.py:64-68 → runner/native/orchestration.py:2188,4476,8363 | 세션 지시 갱신 후 최신 텍스트 저장 및 읽기 | 문서 오류 자동 판정이나 live 세션 과거 지시 철회 범위 미확인 | R | tests/runner/test_session_instructions_refresh.py:58-95 저장·400 거부, 미실행 |
| D08 | 컨텍스트 우선순위 관리 | 부분 | spec/parser.py:2467-2500, runtime/prompt.py:181-199 | 명시 지시 우선 및 원본 문자열 조합 순서 | 압축·용량 한도에서 우선 보존 계약 미확인 | R | 없음 |
| D09 | 원본 지시 및 핵심 근거 보존 | 부분 | runtime/prompt.py:189-193, tools/builtins/journal.py:136-144 | 원문 문자열 조합과 이전 계획 보존 | 모든 판단에 원본 핵심 근거와 위치 첨부 강제 미확인 | R | 없음 |
| D10 | 세션 간 컨텍스트 전달 | 부분 | tools/builtins/spawn.py:130-151, spec/types.py:1668 | 별도 자식 세션 메시지와 선택적 history | history 기본 false. rollover 원문 의무 전달 미확인 | R | 없음 |

### E

| ID | 요구 원문 | 상태 | 구현·실행 경로 및 근거 | 발동 조건·설정 | 예외·확인 경계 | 01·02·08–13 | 테스트 단언·실행 기록 |
|---|---|---|---|---|---|---|---|
| E01 | 작업 분류 | 미확인 | tools/builtins/journal.py:128-162 | 계획 도구 경로 확인 | 난도·실패 비용별 검증 등급 자동 분류 미확인 | S | 없음 |
| E02 | 작업 분할 | 부분 | tools/builtins/spawn.py:130-151, tools/builtins/journal.py:188-219, spec/types.py:1681 | 병렬 dispatch와 계획 단계. spawn 기본 false | 비용·의존성 기반 자동 분할 판단 미확인 | S | 없음 |
| E03 | 조사·설계·구현·실행·검증 연결 | 부분 | tools/builtins/journal.py:128-162,188-219 | 계획과 의존 ID 연결 | 조사→검증의 필수 단계와 증거 연결을 강제하는 범용 관문 미확인 | S | 없음 |
| E04 | 작업 상태 관리 | 부분 | stores/session_journal_store.py:534-561,718-724,1109 → server/workflows.py:275-287 | 계획 및 단계 상태 쓰기·조회. WORKFLOWS 기본 ON | 플래그 off시 404. 외부 실행 상태와의 전체 동기화 미확인 | S | 저장 경로 정적. 기본값 server/feature_flags.py:464-468 |
| E05 | 단계별 실행 조건 | 부분 | stores/session_journal_store.py:544-556 → server/session_journal.py:187 | 미완료 선행 단계가 있는 status 쓰기에 conflict 반환 | 실제 외부 작업 실행 차단이나 선행 단계 외 조건 미확인 | S | tests/server/integration/test_session_journal_routes.py:757,870,1257,1630 conflict 단언, 미실행 |
| E06 | 작업 의존성 관리 | 부분 | entities/session_journal.py:287-306 → stores/session_journal_store.py:548-556 | 계획 API에서 순환 검출 및 선행 완료 검증 | 외부 프로세스 실행 스케줄링과 별개 | S | tests/server/integration/test_session_journal_routes.py:757,870,1257,1630 선행 상태 단언, 미실행 |
| E07 | 장시간 작업 관리 | 부분 | spec/types.py:613, tools/builtins/spawn.py:145-150 | executor 기본 3600초 및 장시간 작업 메시지 경계 | 사전 독립 검증과 비용 평가 연동 미확인 | S | 없음 |
| E08 | 백그라운드 실행 | 부분 | tools/builtins/spawn.py:141-161, async_inbox.py:66 | 백그라운드 자식·shell 알림 구분 | 프로세스 재시작 후 모든 작업 복원 미확인 | S | 없음 |
| E09 | 작업 진행 및 진척 감지 | 부분 | tools/builtins/journal.py:136-138,225-258 | 단계 상태 기록 | 실제 무진척 자동 판정 미확인 | S | 없음 |
| E10 | 해결 가능한 장애물에서 자율 실행 지속 | 부분 | runtime/prompt.py:86-95, tools/builtins/spawn.py:157-161 | 자식 완료 후 inbox 및 idle 부모 턴 | 모든 해결 가능한 장애에서 목표 완료까지 지속 보장 미확인 | S | 없음 |
| E11 | 불필요한 사용자 승인 요청 방지 | 부분 | runtime/policies/builder.py:144-165, server/routes/sessions/routes_hooks.py:696-705 | 일정 변경 승인 특례 및 일부 native 세션 허용 기억 | 자연어 사전 승인이 해당 명령을 허가하는지 공통 대조 미확인 | S | T2 ASK 판정 경계만 확인 |
| E12 | 작업 조기 종료 방지 | 부분 | TH scripts/hooks/th-answer-check.py:46-85,88-95 | 일부 코디네이터 답을 같은 내용당 한 번 막음 | worker·continuation 제외와 예외 fail-open. Omnigent 공통 완료 관문 미확인 | S | TH 미실행 |
| E13 | 일부 작업 완료와 전체 작업 완료 구분 | 부분 | tools/builtins/journal.py:128-162,225-258, TH src/team_harness/answer_check.py:183-205 | 단계 상태와 일부 결과 코드·증거 검사를 지원 | 원래 요구 대비 실행·검증·결론을 각각 자동 판정하는 관문 미확인 | S | TH 미실행 |
| E14 | 작업 중단 및 재개 | 부분 | runner/app.py:4091-4105,5637-5648, session_init_protocol.py:84 | 취소 표식은 자동 recovery 방지, 대기 메시지 삭제. resume_interrupted_turn 기본 false | native 전체 경쟁 조건 및 복구 범위 미확인 | S | tests/runner/test_app_sessions_native_workflow_messages.py:3004 interrupt 전달 순서, 미실행 |
| E15 | 종료 조건 관리 | 부분 | tools/builtins/spawn.py:157-161, TH src/team_harness/answer_check.py:183-205 | 완료 이벤트 및 일부 결과 보고 형식 관문 | 전체 성공 조건과 사용자 요구 충족을 판정하는 전역 종료 관문 미확인 | S | TH 미실행 |

### 사용자 지정 14개 필드의 항목별 대응

| 필드 | 읽는 위치 |
|---|---|
| 1 요구사항 ID 및 원문 | 각 행 ID 및 요구 원문 |
| 2 Omnigent 대응 기능 | 각 행 발동 조건·설정에 명시된 실제 기능. TH로 표시된 행은 TH 보완 기능 |
| 3 공식 문서 설명 | 아래 문서·모듈 프로필의 ID 범위. 관련 근거 없는 경우 이유 명시 |
| 4 실제 구현 위치 | 각 행 구현·실행 경로 및 근거의 파일과 줄 |
| 5 실제 실행 경로 | 각 행 근거와 발동 조건·설정을 함께 참조. 실행 기록은 8에 명시 |
| 6 발동 조건 및 설정 | 각 행 발동 조건·설정 |
| 7 기본 활성화 여부 | 각 행에서 명시했으며 공통 기본값은 아래 프로필 참조. 양쪽 어디에도 기본값이 없는 기능은 별도 활성화 설정 미확인 |
| 8 테스트 및 실행 근거 | 각 행 테스트 단언·실행 기록과 위 T1–T4. ‘없음’은 연결된 단언과 직접 실행 기록을 확보하지 못했다는 뜻 |
| 9 최종 충족 상태 | 각 행 상태. 완전은 요구 기능을 입증한 경계에 한함; 다른 실행 경로의 미확인은 행별 제약 참조 |
| 10 부족한 기능 및 제약 | 각 행 예외·확인 경계 |
| 11 관련 모듈과 의존성 | 각 행 코드와 아래 문서·모듈 프로필 |
| 12 기존 확장 인터페이스 활용 가능성 | 아래 문서·모듈 프로필의 확장 후보. 실제 개발·적용은 이번 조사에서 수행하지 않음 |
| 13 Team Harness 기능과의 중복 여부 | 아래 문서·모듈 프로필의 비교와 위 프로필 08. 동시 실제 발동은 미확인 |
| 14 추가 구현 필요 여부 | 아래 판정 기준과 각 행의 예외·확인 경계 |

| 적용 ID | 공식 문서 설명 | 모듈·의존성과 기본값 | 확장 인터페이스 활용 | Team Harness 중복 |
|---|---|---|---|---|
| A01–A06, D01–D09 | `omnigent/resources/skills/workflow/SKILL.md:107-144`는 기존 작업 읽기, 현재 지시 사용, 지시 변경 시 재계획을 안내한다. 파일 우선순위·정합성·원문 불변까지 문서에 공통 계약이 있는지는 미확인이다. | spec parser → AgentSpec → runtime prompt 또는 native delivery. D04의 TH read tracker는 별도 구성이다. | 기존 지시 합성·전달 경로에 원문 식별과 근거 링크를 붙일 후보가 있다. D04는 기존 read hook에서 증거를 수집할 수 있다. 의미 비교 기능의 적합성과 비용은 미확인이다. | TH `doc_triggers.py:820-855,1275-1289`의 열람 기록·관문과 목적이 겹친다. 계층별 동일 지시 중복 여부는 미확인. |
| A07–A09, D10 | `omnigent/resources/skills/workflow/SKILL.md:72-78,102-121,137-140`은 작업 요청 전파, 저널 기반 복구 및 재계획을 설명한다. 검증자 원문 의무 전달 문서 설명은 미확인이다. | spawn → child session message/history → journal. 기본 spawn false, pass_history false. | 메시지 또는 세션 상태에 최초 지시 참조를 전달하는 후보. 검증자 전용 계약·native adapter 전부 지원은 미확인이다. | TH의 워커 지시·인계 흐름과 바탕 기능이 겹친다. Codex native worker와 TH worker의 통합 경로는 미확인. |
| A10, C01–C13, E11 | `docs/POLICIES.md:179-224,226-240,625-657`은 선언 구문, 실행 중 정책 추가, 함수 정책 인터페이스를 설명한다. 프로젝트 정책·OS 전역·순정 동시성 보장은 해당 설명에서 확인하지 못했다. | client native hook/runner → server routes → PolicyEngine → policy store/elicitation. Guardrails 기본 None, caps 정책 목록 기본 빈 배열, 저장 정책 enabled 기본 true. 예외로 필수 ASK 유지. 승인 대기 기본 86400초(`spec/types.py:41,1499`), 정책별 override(`runtime/policies/approval.py:274-297`). | FunctionPolicySpec, registry와 phase selectors는 재사용 가능하다. 프로젝트 범위 및 OS 외부 접점은 인터페이스 추가나 기존 TH hook 연결 필요성이 있으며 비용·권한 설계를 별도 확인한다. | TH `exec_pipeline.py:198-233,507-522`의 실행 전후 정책과 일부 겹친다. 각 native fallback·승인 모드가 다르므로 같은 설정·정책으로 간주할 수 없다. |
| E01–E10, E12–E15 | `omnigent/resources/skills/workflow/SKILL.md:107-149,238`은 저널 계획 작성, 지속·재계획, 선행 조건을 설명한다. 최초 요구 전체의 자동 판정과 외부 실행 차단은 이 문서만으로 확인되지 않는다. | Agent tool → workflow flag(기본 ON) → session journal route·SQL store. spawn, inbox 및 취소 복구는 별도 runner 경계다. | sys_journal 계획/상태 및 기존 완료 이벤트에 검증 근거를 연결하는 후보. 실프로세스 사전 관문과 종료 자동 판정은 기존 상태 쓰기와 별도 연결이 필요하다. | TH `scripts/hooks/th-answer-check.py:46-95`와 `src/team_harness/answer_check.py:183-205`는 응답 근거 검사이며 journal의 단계 관리와 일부 목적을 공유한다. |

추가 구현 판정은 행마다 적용한다. 완전은 확인된 경계에서 추가 구현 근거가 없다. 부분은 부족 항목이 요구 범위에 있으므로 구현 보완 후보이며 기존 경로에서 충족되는지 먼저 확인한다. 미확인은 해당 구현 필요 여부도 미확인이다. TH 증거만 있는 D04·E12는 Omnigent의 요구 충족이나 TH 실제 발동 성공으로 집계하지 않는다.

## H–L 원문별 대조 · 71개

원문은 `/home/hs/rang/omnigent/요구사항.md` 113–195행이다. Omnigent 소스 `e7c44e7c1c`, Team Harness 소스 `fc339f7`를 기준으로 삼았다. 각 행의 프로필은 필드 3–8, 11–12에 해당한다. 가까운 확인 경로가 기재된 미확인 행은 그 경로가 요구사항을 충족한다는 뜻이 아니다. Team Harness는 소스와 단언만 대조했다.

### 공통 근거 프로필

| 프로필 | 3 공식 문서 | 4 구현 | 5 실행 경로 | 6 발동·설정 | 7 기본 | 8 테스트·실행 | 11 모듈·의존성 | 12 확장 |
|---|---|---|---|---|---|---|---|---|
| R 저널 | Workflow 내장 스킬 107–149행의 계획·저널·재개 | `runner/session_history.py:63`, `runner/journal_tools.py:389,783` | agent tool → 세션 journal route 및 저장소 | 관리 세션 도구 제공 필요 | workflow 기본 ON, 저장 요청은 명시 호출 | `test_journal_tool_dispatch.py:269,306` 재시도 동일 키, 호출 ID 없을 때 독립 키 | runner 도구·서버 journal store | 저널에 요구·결정·근거 메타데이터 연결 |
| M 메모리 | 기능 플래그 정의 `server/feature_flags.py:363–370`, 전용 공식 사용자 문서 미확인 | `spec/types.py:927`, `server/app.py:3794–3799`, `runner/_entry.py:1823–1826` | spec → 조회 헤더 → 도구 등록·전달 | store + live MEMORY 필요, search는 백엔드 지원 추가 | 도구 그룹 true, 서버 flag OFF | `tests/runner/test_memory_tool_dispatch.py:281,374,382` OFF 미전달·기본 그룹·검색 비지원 | AgentSpec, memory store 및 API | 메모리 수명과 조회·재발 관측을 정책에 연결 |
| U 사용량 | `docs/POLICIES.md:341–375` 비용 정책 설명, 구독 잔량 계약 미확인 | `llms/client.py:41,53`, `runtime/policies/engine.py:775–798`, Codex `forwarder.py:10431–10460` | 공급자 usage/CLI event → 관찰·토큰 집계 → 모델 단가 계산 | 어댑터의 reported usage와 등록 가격 필요 | 가격표 없을 때 local delta 비용 0, 카운터 미보고 가능 | Codex `tests/harnesses/codex_native/session/test_usage.py:155–207,357`, Claude status 테스트 82–106행 | 어댑터 이벤트, usage store, 가격표 | 원천별 토큰·요청·구독 상태 계량 분리 |
| B 예산 | `docs/POLICIES.md:341–375` 세션/일별 ASK 및 다운그레이드 | `runner/tool_dispatch.py:2499,3293–3319`, `runtime/policies/builder.py:894–905`, `policies/builtins/cost.py:883–949` | 관리 dispatch → 자식 정책 POST → subtree seed → 이후 phase 평가 | 선택적 budget, 등록 성공 및 평가 phase 필요 | spawn 예산 기본 없음. 등록 실패 시 경고 후 계속. 전 모델 상한은 최초 ASK | `tests/runtime/policies/test_builder.py:1291–1379,1500–1518` subtree 분리·조건 주입·읽기 횟수 | dispatch, 세션 정책 저장소, PolicyEngine, 사용량 | 부착 실패 표시/차단, 필요 시 지출 예약 및 실제 청구 결합 |
| C 압축 | `designs/harness-engine.md` 실행 구조 참고, 압축 전 어댑터 보장은 문서 미확인 | `runtime/compaction.py:50,647,680–739`, `runner/native_controls.py:1983,2016` | 자체 runtime context → 도구 결과 제거·요약·절단. Claude/Codex는 native control 전달 | 자체 추정 임계 및 provider 요약 가능성, native는 해당 control 사용 | 자체 0.8, 요약 실패 전파 설정 분기 있음 | `tests/runtime/test_compaction.py:364,392,466,890,990,1260` 임계·보존·fallback 단언 | runtime, tokenizer, summarizer, native adapter | 요약 실패 및 미발동 이벤트·교체 보호 검증 |
| F 오류 | `docs/POLICIES.md` 정책 계약, 오류별 재시도 전체 문서 미확인 | `runner/launch_failure.py:295,409,486,509,619,664,684`, `server/routes/sessions/routes_events.py:3520–3576` | native launch/turn 이벤트 → 오류 분류·진단 → 세션 상태 | harness와 관측 텍스트·오류 코드 필요 | 고정 retry 기본값은 경로별 상이하여 전체 미확인 | launch_failure 격리 실행 아래 참조. `tests/test_native_policy_hook.py:674,699,734,1068,1117` 정책 HTTP 단언은 읽기만 | native bridge, server event handler, policy callback | 오류·예방 발동·조건 변경을 구조화하여 저장 |
| S 복구 | Workflow 내장 스킬 102–144행에서 저널 기반 복구 안내 | `runner/app.py:4047–4125`, `chat.py:3182`, `server/routes/sessions/routes_events.py:2300–2315` | runner init history 또는 retry event → 복구 후보 → fence/single-flight | 이력 미완·무활동 및 미억제 필요, 사용자 stop 마커 제외 | init suppress 플래그 기본 false, 실행 관측 시 history resume 제외 | `tests/runner/test_suppress_recovery_turn.py:191,254,331,436,492,609,672`, native interrupt 테스트 254,285,310,341,481,507,537행 | ingest epoch, resource registry, cancellation marker, adapter | 장애·단절별 stop 및 결과 보존 검증 |
| T 상태 | `designs/SPACES.md` Spaces 표면, 단일 정본 계약 미확인 | `spaces/service.py:1819`, `spaces/progress.py:265–287`, `runner/tool_dispatch.py:3323+` | 세션 상태 및 descendants → API 상태, 세션 생성 SSE | 해당 세션 목록과 runner 활동 필요 | 누락 root unavailable, 잘린 tree는 idle 대신 unknown | `tests/runner/test_native_subagent_turn_outcome_delivery.py` 결과 전달 테스트 위치, 상세 단언 미검증 | session reader, SSE, runner status | 정본·이벤트 dedup·산출물 검증 연결 |
| V 검증 | Factory 승인 사용자 계약의 공식 문서 미확인 | `factory/signoffs.py:65,92,156`, `routes_events.py:3578+` | 명시적 Factory 승인 및 snapshot, session 완료는 별도 사건 | Factory 워크플로 및 승인 역할 | 보편 자동 승인/검증 게이트 근거 없음 | `tests/factory/test_signoffs.py:72,145,197,263,331` 승인·스냅샷·철회·경합·역할 | 승인 DB, 역할·snapshot, session events | 완료와 독립 검증 증거 ID를 연결 |
| E 환경 | `designs/FEATURE_FLAGS.md:49` scripted session 호스트 배치와 worktree | `runner/_entry.py:1620–1636,1789–1792`, `runner/session_init_protocol.py:20–21,71–82,278–288`, `cli.py:4363–4408` | 호스트/daemon → runner env·세션 init | 호스트/workspace 및 필요한 flag, operator 번들만 환경 변수 확장 | scripted_sessions ON 명세, isolate env는 1 필요, wire v2 | `tests/runner/test_runner_entry.py:3826,3839,3853,4710` workspace/cached agent 경로 단언 | CLI daemon, host, Git worktree, spec 및 runner envelope | 활성 세션 버전과 배포/롤백 경계 실측 |

오류 분류 테스트는 Omnigent 체크아웃에서 시스템 Python 3.12.3, pytest 7.4.4로 실행했다. 설정·설치 환경 및 Team Harness 실행은 변경하지 않았다.

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. python3 -m pytest --noconftest -c /dev/null -p no:cacheprovider -q tests/runner/test_launch_failure.py
```

328개 통과, 4개 실패로 종료 코드 1이었다. `test_forwarder_output_limit_fallback_is_classified`는 `httpx` 미설치로, `test_codex_compaction_model_failure_cause_fits_its_label`의 budget_exhausted·codex_turn_error·rate_limit_exceeded 매개변수 3건은 `sqlalchemy` 미설치로 테스트 대상 모듈을 불러오지 못했다. 이 절의 다른 테스트는 소스를 읽었다.

### 개별 요구사항

| 1 ID·원문 | 2 대응 | 근거 프로필 | 9 상태 | 10 결손 | 13 Team Harness 중복 | 14 추가 구현 |
|---|---|---|---|---|---|---|
| H01. 작업 이력 저장 | 세션 이력과 저널 | R | 부분 | 비관리 실행 이력 포착 미확인 | 주제별 이력 조회 | 결손을 우선 기존 경로에 연결 |
| H02. 사용자 요구 및 결정 기록 | 저널 계획·기록 | R | 부분 | 사용자 요구·결정 자동 정규화/갱신 미확인 | 주제별 이력 조회 | 결손을 우선 기존 경로에 연결 |
| H03. 성공·실패 이력 관리 | 단계·턴 결과 보존 | R | 부분 | 성공·실패 장기 통합 분류 미확인 | 단계 기록과 복구 요약 | 결손을 우선 기존 경로에 연결 |
| H04. 실패 원인 기록 | 실패 진단에 원인 필드 기록 | F | 부분 | 미분류 실패·재현 근거 미확인 | 실패 서명과 원인 조회 | 결손을 우선 기존 경로에 연결 |
| H05. 과거 실패 사례 자동 조회 | 기억 검색 도구 | M | 미확인 | 과거 실패 자동 조회 경로 미확인 | 회상 훅과 미조회 실패 관문 | 동등 경로 확인 후 필요 범위 확정 |
| H06. 유사 작업에서 실패 재발 방지 | 검색 결과를 다음 작업에 활용 가능 | M | 미확인 | 유사 실패의 재발 예방 관문 미확인 | 유사 실패 조회와 선행 관문 | 동등 경로 확인 후 필요 범위 확정 |
| H07. 오래되거나 잘못된 메모리 정정 | 기억 쓰기와 삭제 | M | 부분 | 오래되거나 잘못됐는지 판정하는 경로 미확인 | 정정 수명주기 미확인 | 결손을 우선 기존 경로에 연결 |
| H08. 반복 오류 감지 | 개별 오류 분류 | F | 부분 | 반복 패턴 계량 미확인 | 실패 서명·유사 사례 | 결손을 우선 기존 경로에 연결 |
| H09. 동일한 실패의 무한 반복 방지 | 복구 single-flight 및 오래된 실행 억제 | S | 부분 | 동일 실패의 시간상 반복 차단 미확인 | 실패 관문 최대 두 번 차단 | 결손을 우선 기존 경로에 연결 |
| H10. 기존 예방 기능의 미발동 감지 | 예방 기능 발동/우회의 실제 전역 관측 미확인 | F | 미확인 | 예상 발동과 실측 대조 없음 | 전역 미발동 탐지 미확인 | 동등 경로 확인 후 필요 범위 확정 |
| H11. 실패 기록과 실제 행동 개선의 연결 | 진단·조치 안내 | F | 부분 | 실제 행동 변화 및 재발률 불명 | 실패 조회 여부로 실행 제어 | 결손을 우선 기존 경로에 연결 |
| I01. 모델별 토큰 사용량 수집 | Codex 모델별 누적 사용량, Cursor·Claude 보고 경로 | U | 부분 | 모든 어댑터의 완전한 계량 미확인 | Codex·Claude ledger 및 모델별 집계 | 결손을 우선 기존 경로에 연결 |
| I02. 입력·캐시·출력 토큰 구분 | 입력·출력·캐시 입력/생성 카운터 분리 | U | 부분 | 공급자별 캐시 카운터 누락 가능 | Claude cache 구분, Gemini total만 | 결손을 우선 기존 경로에 연결 |
| I03. API 호출 횟수 추적 | 응답 usage 관측 | U | 미확인 | 공급자 실제 API 요청·실패 재시도 전수 계수 미확인 | 시도 장부와 실제 API 호출 수 구별 | 동등 경로 확인 후 필요 범위 확정 |
| I04. 작업별 누적 비용 관리 | 트리 비용 합계 및 정책 정규화 | B | 부분 | 실제 청구·미가격 사용량 차이 | 집계 및 미보고 부분 표시 | 결손을 우선 기존 경로에 연결 |
| I05. 코디네이터·워커 통합 비용 관리 | 루트 세션과 자식 트리 비용 | B | 부분 | 제품 외 워커 비용 통합 미확인 | 실행 장부 agent/model별 집계 | 결손을 우선 기존 경로에 연결 |
| I06. 사용량 한도 관리 | 전역·세션·사용자 기간·자식 비용 정책 표면 | B | 부분 | 구독 잔량과 공통 기본 예산 미확인 | 작업 기본 600만 토큰 | 결손을 우선 기존 경로에 연결 |
| I07. 예산 초과 차단 | 비용 초과 승인/차단 | B | 부분 | 자식 정책 부착 실패 시 계속, 승인 해제와 초과 전 지출 예약 부재 | 토큰 한도와 가로채기 범위 일부 중복 | 결손을 우선 기존 경로에 연결 |
| I08. 비용 기반 모델 선택 | 설정된 비싼 모델 차단 및 전환 안내 | B | 부분 | 비용으로 모델을 자동 선택하는 경로 미확인 | 비용 기반 모델 선택 미확인 | 결손을 우선 기존 경로에 연결 |
| I09. 불필요한 도구 호출 방지 | 조건별 도구 정책 | F | 부분 | 도구 호출 필요성 파악·억제 미확인 | 실패 선행 관문은 특정 작업만 | 결손을 우선 기존 경로에 연결 |
| I10. 반복 파일 열람 방지 | 저장된 기억 조회와 파일 재열람 억제는 별도 | M | 미확인 | 반복 파일 열람 추적·억제 경로 미확인 | 문서 열람 기록, 반복 방지 미확인 | 동등 경로 확인 후 필요 범위 확정 |
| I11. 반복 컨텍스트 주입 방지 | 압축 요약 경계로 기존 이력을 관리 | C | 부분 | 중복 컨텍스트 주입 전체 관문 미확인 | 훅 전반 중복 회피 미확인 | 결손을 우선 기존 경로에 연결 |
| I12. LLM 폴링 방지 | 저널 조회·대기와 모델 폴링 구별 | R | 미확인 | 모델 폴링 방지 장치 미확인 | 모델 폴링 방지 미확인 | 동등 경로 확인 후 필요 범위 확정 |
| I13. 중복 검증 방지 | 승인과 교차검증의 중복 제거는 별도 | V | 미확인 | 검증 작업 중복 ID·증거 정책 미확인 | 독립 지시서 중복 검사 | 동등 경로 확인 후 필요 범위 확정 |
| I14. 과도한 재시도 방지 | LLM retry 및 정책 HTTP retry 한계 | F | 부분 | `runtime/llm_retry.py:289–356`, `spec/types.py:103` 기본 7회 재시도; `tests/runtime/test_llm_retry.py:257,283,307,405` 소스 단언. 모든 작업·모델별 예산 결합 미확인 | relaunch 사전 검사와 rollover 제한 | 결손을 우선 기존 경로에 연결 |
| I15. 반복 루프 감지 | 반복 행동 감지 경로 미확인 | — | 미확인 | `runner/app.py:4081–4125`는 중복 복구 fence이며 모델 행동 반복 측정이 아님; 관련 구현·기본값·테스트·확장점 미확인 | WORKLOG 해시 및 무진척 감지 | 동등 경로 확인 후 필요 범위 확정 |
| I16. 컨텍스트 압축 | 자체 runtime 압축 경로 확인 | C | 부분 | 전체 native 어댑터 동일 적용 미확인 | 네이티브 세션 교체와 목적 일부 중복 | 결손을 우선 기존 경로에 연결 |
| I17. 네이티브 Compact 연동 | Claude/Codex compact 전달 | C | 부분 | 공급자 전부와 실제 종료 상태 미확인 | 공통 compact 연동 미확인 | 결손을 우선 기존 경로에 연결 |
| I18. Rollover | 세션/스레드 재개 표면 | S | 부분 | 컨텍스트 상한과 자동 세션 교체 연결 미확인 | 경계·초과·최대 3회 롤오버 | 결손을 우선 기존 경로에 연결 |
| I19. 세션 컨텍스트 상한 관리 | 자체 압축 입력 예산 | C | 부분 | 모든 native 상한 enforcement 미확인 | 상태/context/soft cap | 결손을 우선 기존 경로에 연결 |
| I20. 압축 실패 및 미발동 대응 | 요약 실패 또는 초과 시 fallback 분기 | C | 부분 | 요약 예외 전파 옵션 및 미발동 탐지 미확인 | 무진척 분할 표기, native 압축 실패 전수 미확인 | 결손을 우선 기존 경로에 연결 |
| I21. 세션 교체 시 기존 작업 결과 보존 | 재개 시 세션 이력 활용 | S | 부분 | 교체 전후 산출물·미체크포인트 작업 보존 미확인 | worktree 체크포인트와 기록 설계 재사용 | 결손을 우선 기존 경로에 연결 |
| I22. 사용량 한도 도달 및 자동 만료 처리 | 429 분류 및 사용량 수집 | U | 부분 | 구독 가족별 lock 및 자동 만료 확인 못함 | 가족별 reset 또는 기본 900초 cooldown | 결손을 우선 기존 경로에 연결 |
| J01. 실행 오류 감지 | native launch·turn 오류 관측 | F | 부분 | 비관리 실행 및 불명 오류 미확인 | 에이전트 오류 분류 | 결손을 우선 기존 경로에 연결 |
| J02. 모델 오류 감지 | 모델 거부·부재·압축 모델 분류 | F | 부분 | 공급자 전체 시그니처 미확인 | 429 등 CLI 오류 감지 | 결손을 우선 기존 경로에 연결 |
| J03. 정책 엔진 오류 감지 | 정책 HTTP 실패 테스트 및 제한 | F | 부분 | 모든 정책 엔진 장애 중앙 감시 미확인 | failure gate DB 오류 fail-open | 결손을 우선 기존 경로에 연결 |
| J04. 작업 정체 감지 | 활동 지연·offline 표시 | T | 부분 | 실질 산출물 정체 미확인 | WORKLOG 변경 경계·무진척 표시 | 결손을 우선 기존 경로에 연결 |
| J05. 실패 원인 분석 | 실패 종류·원인·조치 진단 | F | 부분 | 분류 외 실제 원인 재현 미확인 | 정지 정책 및 서명 기록 | 결손을 우선 기존 경로에 연결 |
| J06. 조건 변화 기반 재시도 | 명시 retry와 일시 실패 코드 보존 | S | 부분 | 조건 변경 검증 뒤에만 재시도하는 계약 미확인 | 재실행 사전 검사·quota reset | 결손을 우선 기존 경로에 연결 |
| J07. 자동 복구 | 이력과 상태에 따른 자동 재개 | S | 부분 | 모든 장애/어댑터 복구 보장 미확인 | 정지 후 계속 및 롤오버 | 결손을 우선 기존 경로에 연결 |
| J08. 작업 체크포인트 | 세션 저널·이력 | R | 부분 | 코드와 산출물 원자적 체크포인트 미확인 | worktree 체크포인트 | 결손을 우선 기존 경로에 연결 |
| J09. 완료 단계 재실행 방지 | 동일·신규 턴과의 경합 중복 제거 | S | 부분 | 범용 워크플로 완료 단계 재실행 방지 미확인 | Mode C 완료 유료 단계 건너뜀 | 결손을 우선 기존 경로에 연결 |
| J10. 세션 복구 | Codex/Pi 재개 경로 | S | 부분 | 어댑터 전수·데이터 무손실 미확인 | Mode C 실행 재개 | 결손을 우선 기존 경로에 연결 |
| J11. 프로세스 복구 | runner 재초기화와 명시 single-flight 복구 | S | 부분 | 프로세스 장애 전수 복구·기존 실행 보호 미확인 | worker relaunch | 결손을 우선 기존 경로에 연결 |
| J12. 재시도 횟수 및 비용 제한 | LLM 및 정책 HTTP retry 제한 | F | 부분 | `runtime/llm_retry.py:289–356`, `spec/types.py:103` 기본 7회; 모델 비용과 재시도 합산 미확인 | 롤오버 3회와 작업 토큰 한도 | 결손을 우선 기존 경로에 연결 |
| J13. 사용자 중단 이후 자동 재개 방지 | 취소 마커·억제·경합 fence | S | 부분 | 모든 어댑터·장애에서 stop 이후 재개 금지 미입증 | 중단 분류 및 선택적 계속 | 결손을 우선 기존 경로에 연결 |
| J14. 해결 가능한 장애물과 불가능한 장애물 구분 | 일시·결정적·취소 오류 분류 | F | 부분 | 임의 장애의 자율 해결 가능성 판정 미확인 | 중단 정책과 에이전트 오류 분류 | 결손을 우선 기존 경로에 연결 |
| K01. 작업 상태의 단일 정본 | 서버 기반 세션 트리 상태 | T | 부분 | 저널·runner·UI 충돌의 단일 정본 계약 미확인 | 상태 등록과 단계 기록 | 결손을 우선 기존 경로에 연결 |
| K02. 실행 기록 | 관리 세션 이력과 저널 보관 | R | 부분 | 비관리 실행 기록 미확인 | 단계 기록과 상태 보관 | 결손을 우선 기존 경로에 연결 |
| K03. 작업별 성공·실패·미완료 판정 | running/interrupted/idle 등 실행 상태 | T | 부분 | 작업 결과 품질과 미완료 최종 판정 미확인 | 단계 종료 상태 파싱 | 결손을 우선 기존 경로에 연결 |
| K04. 실제 진행 상황 확인 | 연결·활동·하위 세션 추적 | T | 부분 | 실제 산출물·검증 진행 확인 미확인 | WORKLOG mtime/hash | 결손을 우선 기존 경로에 연결 |
| K05. 백그라운드 프로세스 상태 추적 | runner와 턴 상태 추적 | T | 부분 | 일반 백그라운드 OS 프로세스 상태 미확인 | 관리 worker 상태 조회 | 결손을 우선 기존 경로에 연결 |
| K06. 워커 결과 자동 전달 | 관리 subagent 상태와 결과 전달 | T | 부분 | 단절 후 모든 전달 보장 미확인 | 단계 결과·복구 요약, 모든 모드 전달 미확인 | 결손을 우선 기존 경로에 연결 |
| K07. 이벤트 기반 알림 | 세션 생성 SSE 등 이벤트 발행 | T | 부분 | 전 업무 알림 구독과 전달 미확인 | 상태·보고 경로, 알림 전체 미확인 | 결손을 우선 기존 경로에 연결 |
| K08. 중복 알림 방지 | Factory 전달 ID 재시도 중복 제거 | T | 부분 | `factory/notifications.py:1114–1117`; `tests/factory/test_notifications.py:2644,3117` Factory 범위 중복 제거, 전체 사용자 알림 중복 차단 미확인 | 중복 알림 방지 계약 미확인 | 나머지 알림 경로에 공통 사건 키 적용 여부 확인 |
| K09. 과거 상태의 잘못된 재사용 방지 | 최신 턴 우선과 후속 성공 시 오류 정리 | S | 부분 | 모든 상태 충돌 재사용 방지 미확인 | 미래/이전 종료 시각 배제 | 결손을 우선 기존 경로에 연결 |
| K10. 사용자 개입 필요 여부 판단 | pending input 및 비용 승인 상태 | T | 부분 | 범용 사용자 개입 필요 여부 판단 미확인 | 정지·계속 정책 | 결손을 우선 기존 경로에 연결 |
| K11. 결과물과 검증 근거 연결 | Factory 승인과 스냅샷 | V | 부분 | 임의 산출물·검증 증거 링크 강제 미확인 | 검증 근거 해시와 반례 | 결손을 우선 기존 경로에 연결 |
| K12. 근거 없는 완료 보고 방지 | 유휴와 명시 완료 구분 | V | 부분 | 성과 증거를 완료 보고에 강제하는 경로 미확인 | crosscheck 증거 조건 | 결손을 우선 기존 경로에 연결 |
| L01. Git 및 worktree 지원 | 호스트 세션 worktree 배치 명세 | E | 부분 | 전체 lifecycle 실측 미확인 | 기본 worktree 생성·체크포인트 | 결손을 우선 기존 경로에 연결 |
| L02. 작업 간 파일 충돌 방지 | 작업경로 및 opt-in 격리 | E | 부분 | 공유 파일·동시 작업 충돌 완전 차단 미확인 | 작업 tree 분리 | 결손을 우선 기존 경로에 연결 |
| L03. 실행 환경 격리 | sandbox와 환경 확장 제어 | E | 부분 | 모든 실행 경로의 실측 격리 미확인 | worktree 격리는 프로세스·자격증명 격리와 별개 | 결손을 우선 기존 경로에 연결 |
| L04. 개발본과 운영본 분리 | 배포와 개발본 분리의 운영 승격 계약 미확인 | E | 미확인 | 승인된 운영본 경로 확인 필요 | dirty source/revision 검사로 일부 대응 | 동등 경로 확인 후 필요 범위 확정 |
| L05. 세션별 설정 분리 | 세션 init envelope와 번들 | E | 부분 | 모든 네이티브 공유 설정 분리 미확인 | 작업별 예산 override | 결손을 우선 기존 경로에 연결 |
| L06. 모델별 설정 분리 | 모델/effort 정규화 및 세션 설정 | E | 부분 | `models/codex_model_vocabulary.py:140`, `harnesses/codex_native/app_server.py:492–527,2621`, `runner/session_init_protocol.py:235`; 모든 모델 설정의 격리 미확인 | 모델별 장부, 설정 분리 미확인 | 결손을 우선 기존 경로에 연결 |
| L07. 버전 고정 | init wire version 2와 서버 버전 | E | 부분 | 활성 세션 바이너리/정책 고정 미확인 | 설치 revision 검증, 활성 세션 고정 미확인 | 결손을 우선 기존 경로에 연결 |
| L08. 승인 기반 배포 | 운영 배포 승인 관문 미확인 | — | 미확인 | Factory 승인 스냅샷은 배포 관문이 아님; 운영 배포 연결·발동·기본값·테스트·확장점 미확인 | 배포 무결성 검사는 승인 여부와 별개 | 동등 경로 확인 후 필요 범위 확정 |
| L09. 자동 배포 | 운영 배포 자동 실행 경로 미확인 | E | 미확인 | 실제 배포 흐름 확인 필요 | th-sync 자동 동기화 진입점 | 동등 경로 확인 후 필요 범위 확정 |
| L10. 롤백 | 운영 설치 버전 롤백 경로 미확인 | E | 미확인 | 세션/PR 복구로 운영 롤백 입증 불가 | 승인된 운영본 롤백 실측 없음 | 동등 경로 확인 후 필요 범위 확정 |
| L11. 실행 중인 기존 작업 보호 | 초기화 중 활성·더 새 턴과 진행 중 전달 보호 | S | 부분 | 배포 중 전 세션 보존 미확인 | 체크포인트 재사용으로 일부 대응 | 결손을 우선 기존 경로에 연결 |
| L12. Orca IDE 및 기존 CLI 작업 환경과의 호환성 | Omnigent 관리 CLI·daemon 진입 지원 | E | 부분 | Orca 및 직접 띄운 순정 CLI 실측 미확인 | PATH 및 Claude/Codex/Git 훅 설치, Orca 실측 없음 | 결손을 우선 기존 경로에 연결 |

Team Harness 비교 근거는 `state_recall.py:38,125,173,320`, `recall_hook.py:93`, `failure_gate.py:98`, `task_budget.py:26,29,197–228`, `usage_ledger.py:177,306,445`, `config.py:69`, `agents/rate_limits.py:266–288`, `rollover_paths.py:32–96`, `agents/api_error_classifier.py:103`, `stop_policy.py:66,282`, `worker_relaunch.py:76`, `protocol/mode_c.py:1102`, `protocol/worktree.py:19,76,195`, `status_registry.py:13`, `step_records.py:50,111`, `status_archive.py:186`, `crosscheck.py:214,954,1089`, `doc_triggers.py:820–1020`, `deployment.py:129,150,296,342–460,678,801,865`다. 정적 단언은 `test_failure_gate.py:83,88,148,182`, `test_rate_limits.py:126,145`, `test_protocol_usage.py:36,51,118,135,155,183,207`, `test_rollover_paths.py:55–90`, `test_mode_c_resume.py:56,81,98,139,185`, `test_step_records.py:83`, `test_crosscheck.py:183,298`을 대조했다.


## B·F·G·M 요구사항별 추적

아래 14개 항목 중 3–8, 11–12는 공통 근거 프로필을 참조하고 1·2·9·10·13·14는 각 행에 기재했다. 테스트는 소스 단언을 확인했으며 이 절에서는 직접 실행하지 않았다. 미확인은 조사 범위에서 입증되지 않았다는 뜻이다.

| 프로필 | 3 공식 문서 | 4 구현 | 5 실행 경로 | 6 발동·설정 | 7 기본 | 8 테스트 단언 | 11 모듈·의존성 | 12 확장 방향 |
|---|---|---|---|---|---|---|---|---|
| 위임 | `examples/scribe/config.yaml:6` 예시 | `runner/subagent_routing.py:174,289,554,684,743`; `harnesses/codex_native/forwarder.py:770,8065` | native spawn → route → child 등록·이벤트 전달 | 세션 override on, 라우팅 client 및 후보 필요 | override 미설정은 off, cross_harness false, fork는 부모 모델 | `tests/server/test_subagent_routing.py:96,206,270`; `tests/harnesses/codex_native/session/test_subagents.py:409,970,1180` | runner·native adapter·server | 독립성·인계·작업 중복 억제 연결 |
| 승인 | Factory 승인 공식 사용자 문서 미확인 | `factory/signoffs.py:65,155` | 정책·라벨 → pending → land 판정 | 역할, 라벨 및 승인 SHA 필요 | 미승인·SHA 불일치 차단 | `tests/factory/test_signoffs.py:72–143` 권한·snapshot·감사 단언 | Factory store·권한·snapshot | 실제 독립 검증 증거와 요구 연결 |
| 연구 | `docs/databricks.md:486` MLflow 추적 설명 | `inner/acp_executor.py:1401`; `inner/pi_executor.py:1654` | 이미지 입력 → ACP/Pi 전달; 별도 trace 수집 | 유효 이미지 및 해당 adapter 필요 | Pi 이미지는 inline data URI 요구 | `tests/inner/test_cursor_native_executor.py:57–72` 이미지 파일·오류 표시 | adapter·모델·추적 백엔드 | 실험 입력·산출물 계보와 시각 품질 판정 |
| 개선 | `README.md:5–7` Meta-Harness 설명 | `harnesses/codex_native/app_server.py:3795` hook 발견 진단 | hooks/list → 발견 오류 진단 | 해당 Codex hook 신뢰 handshake 필요 | 전 기능 감시 여부 미확인 | `tests/harnesses/codex_native/app_server/test_policy_hooks.py:270–300` 빈 hook·모듈 불일치 오류 단언 | native adapter·hook | 자가 개선 후보·평가·승인·롤백 연결 |

| 1 ID·원문 | 2 대응 | 근거 프로필 | 9 상태 | 10 결손·미확인 이유 | 13 Team Harness 비교 | 14 추가 구현 |
|---|---|---|---|---|---|---|
| B01. 다중 모델 지원 | 다중 모델 후보 | 위임 | 부분 | 여러 계열 후보를 선택하지만 모든 모델 지원은 미확인 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B02. 모델 독립적인 코디네이터 | 코디네이터 모델 독립성 | — | 미확인 | 독립 코디네이터 구성·모델 교체 경로를 확인하지 못함 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B03. 코디네이터 직접 작업 | 직접 작업의 역할 보장 | — | 미확인 | 일반 세션 직접 작업과 코디네이터 역할 보장은 별도 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B04. 워커 위임 | 하위 에이전트 위임 | 위임 | 부분 | scribe 예시와 Codex 자식 등록은 전 하네스 위임 보장 아님 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B05. 작업 난이도별 모델 선택 | 작업 기반 모델 라우팅 | 위임 | 부분 | 작업 텍스트를 라우터에 전달하나 난이도 판정 품질 미측정 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B06. 모델별 effort 설정 | 지원 harness별 effort 검증 및 자식 생성 요청 전달 | 위임 | 부분 | `runner/tool_dispatch.py:2195,2834` effort 추출; `tests/runner/test_subagent_spawn_constraints.py:296,327,347` 지원 값 전달·미지원 거절·spec 기본값 단언; 전체 모델 조합 미확인 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B07. 비용 및 가용량 기반 모델 라우팅 | 비용·가용량 기반 라우팅 | 위임 | 부분 | 후보와 라우터는 존재하나 실제 가용량과 실시간 비용 반영 미확인 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B08. 네이티브 CLI 및 구독 인증 활용 | 네이티브 CLI 연동 | 위임 | 부분 | Codex native 연동은 확인; 구독 인증 종류별 적용 미확인 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B09. 워커 간 작업 인계 | 워커 간 인계 | — | 미확인 | 자식 이벤트 전달과 워커 간 인계는 별개이며 인계 경로 미확인 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B10. 병렬 작업 관리 | 하위 세션 추적 | 위임 | 부분 | 자식 등록·이벤트 추적은 확인; 동시 작업 제한과 전체 관리 미확인 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B11. 중복 실행 방지 | 중복 실행 방지 | — | 미확인 | 이벤트 dedup은 동일 작업 중복 실행 방지의 증거가 아님 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B12. 코디네이터와 워커의 책임 분리 | 부모·자식 세션 분리 | 위임 | 부분 | 부모·자식 세션 분리는 확인; 책임·권한의 독립 강제 미확인 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| B13. 독립 검증 워커 지원 | 독립 검증 워커 | — | 미확인 | 일반 자식 세션 생성만으로 검증자 독립성 보장 불가 | coordinator/loop.py:75,105 실행 루프·별도 워커; 책임 강제 범위 미확인 | 위임·설정·중복 방지의 미확인 범위를 구현·검증 |
| F01. 장시간·고비용 작업 실행 전 검증 | 고비용 작업 사전 검증 | — | 미확인 | 장시간·고비용 작업을 시작하기 전 자동 평가 관문 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F02. 설계와 사용자 목표의 일치 여부 검증 | 목표와 설계의 일치 | — | 미확인 | 사용자 목표와 설계의 일치 판정 경로 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F03. 구현 및 실행 결과 검증 | 승인 및 SHA 일치 | 승인 | 부분 | 승인 및 SHA 일치 검사는 구현의 실제 결과 품질 검증과 별개 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F04. 코디네이터 판단의 독립 검증 | 코디네이터 판단 독립 검증 | — | 미확인 | 코디네이터 판단을 독립 주체에 넘기는 강제 경로 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F05. 워커 결과의 독립 검증 | 워커 결과 독립 검증 | — | 미확인 | 워커 결과에 대한 독립 검증 생성·판정 경로 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F06. 기계적 검증과 모델 판단의 분리 | 기계·모델 판단 분리 | — | 미확인 | 결정론 검증 결과와 모델 판단의 별도 판정 경로 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F07. 원본 코드·로그·산출물 확인 | 원본 증거 확인 | — | 미확인 | 원본 코드·로그·산출물 열람 의무를 강제하는 관문 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F08. 반례 및 대안 검토 | 반례·대안 검토 | — | 미확인 | 반례·대안을 생성하고 판정에 반영하는 경로 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F09. 검증 실패 시 수정 및 재검증 | 실패 후 수정·재검증 | — | 미확인 | 검증 실패를 수정 작업과 재검증에 연결하는 경로 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F10. 검증 횟수 제한 | 검증 횟수 제한 | — | 미확인 | 동일 문제 기준의 검증 횟수 상한 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F11. 작업 유형별 검증 강도 조절 | 위험별 승인 요구 | 승인 | 부분 | risk 라벨·외부 요청자별 승인 요구는 확인; 검증 강도 조절 전체는 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F12. 검증 대상과 실제 증거의 연결 | 승인 커밋 연결 | 승인 | 부분 | 승인 SHA와 landing SHA 비교; 로그·산출물 및 검증 증거 연결 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F13. 과거 검증 결과의 잘못된 재사용 방지 | 승인 SHA 불일치 차단 | 승인 | 부분 | SHA 불일치 차단; `tests/factory/test_signoffs.py:96` 저장 커밋 freshness는 unverified | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F14. 미검증·실패·통과 상태 구분 | 승인 및 차단 사유 | 승인 | 부분 | land 가능 여부와 사유 구분; 범용 미검증·실패·통과 상태 통합 미확인 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| F15. 실제 사용자 요구사항 충족 여부 판정 | 요구 충족 판정 | — | 미확인 | 승인된 SHA만으로 사용자 요구의 실제 충족 여부는 판정 불가 | worker_digest.py:383,585 및 auto_adopt.py:253–304 검증·독립 검증 일부 | 해당 판정에 독립 검증과 원본 증거 연결 |
| G01. GPU 장시간 실행 관리 | GPU 장시간 관리 | — | 미확인 | GPU 자원 할당·장시간 작업 수명 관리 경로 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G02. 학습·추론·실험 작업 관리 | 학습·추론·실험 관리 | — | 미확인 | 범용 세션 외 학습·추론 실험 전용 관리 경로 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G03. 실험 설정 및 입력 보존 | 실험 설정·입력 보존 | — | 미확인 | 실험별 설정·데이터 입력과 버전을 묶는 정본 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G04. 실험 결과 및 산출물 추적 | 호출 추적 | 연구 | 부분 | MLflow는 호출 trace; 학습 실행과 결과·산출물 계보 연결 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G05. 학습 전 사전 검증 | 학습 사전 검증 | — | 미확인 | 학습 시작 전 데이터·설정·자원 검증 경로 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G06. 실패한 학습의 원인 분석 및 복구 | 학습 실패 복구 | — | 미확인 | 학습 실패 원인과 체크포인트 기반 복구 경로 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G07. 정량적 성능과 실제 결과 품질의 구분 | 정량·품질 구분 | — | 미확인 | 정량 지표와 실제 산출물 품질을 분리하는 평가 경로 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G08. 이미지·영상·3D 등 시각적 품질 검증 | 이미지 전달 기반 확장 가능 | 연구 | 미확인 | 이미지 전달은 가능; 영상 프레임·3D 렌더와 품질 판정 경로 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G09. 작업 특성에 따른 이미지 입력 허용 | 이미지 입력 전달 | 연구 | 부분 | 이미지 전달은 확인; 작업 특성별 허용 정책과 모델별 완전성 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G10. 대리 지표를 사용자 목표로 대체하는 문제 방지 | 대리 지표 방지 | — | 미확인 | 대리 지표와 사용자 목표를 대조하는 관문 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| G11. 실험 비교 및 재현성 관리 | trace 기반 확장 가능 | 연구 | 미확인 | MLflow trace는 존재하나 실험 설정·결과의 동일 조건 비교와 재현 관리 미확인 | exec_map.py:154–187 실험 분류; GPU 연구 전체 미확인 | 실험별 자원·입력·산출물·평가 경로 확인 후 결손 구현 |
| M01. 하네스 자체 결함 탐지 | hook 발견 오류 진단 | 개선 | 부분 | Codex hook 발견 오류 진단은 확인; 하네스 전체 결함 탐지는 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M02. 정책 충돌 자동 감지 | 정책 충돌 자동 감지 | — | 미확인 | 정책 간 의미 충돌 자동 판정 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M03. 필수 기능 미발동 감지 | hook 발견 오류 진단 | 개선 | 부분 | hooks/list 발견 실패 진단은 확인; 발견 후 실제 발동 감시와 전 기능 감지는 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M04. 기능별 실제 효과 측정 | 효과 측정 | — | 미확인 | 기능 적용 전후 동일 입력의 효과 측정 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M05. 반복 실패 원인 분석 | 반복 실패 분석 | — | 미확인 | 반복 실패 사건의 원인 집계·분석 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M06. 개선안 자동 생성 | 개선안 생성 | — | 미확인 | 관측 결과에서 개선 후보를 생성하는 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M07. 자체 정책 개선 | 정책 자동 개선 | — | 미확인 | 자체 정책 후보 생성·평가·반영 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M08. 자체 프롬프트 개선 | 프롬프트 자동 개선 | — | 미확인 | 자체 프롬프트 후보 생성·평가·반영 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M09. 자체 코드 개선 | 코드 자동 개선 | — | 미확인 | 자체 코드 개선 자동 생성·검증·반영 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M10. 개선 결과의 독립 검증 | 개선 독립 검증 | — | 미확인 | 개선 결과를 독립 검증자에 배정하는 강제 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M11. 회귀 감지 | 개선 회귀 감지 | — | 미확인 | 개선 전후 동일 기준 회귀 판정 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M12. 개선 전후 비용 및 품질 비교 | 비용·품질 비교 | — | 미확인 | 개선 전후 비용과 품질의 동시 비교 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M13. 실패 시 롤백 | 개선 롤백 | — | 미확인 | 실패한 개선을 운영 버전에서 되돌리는 경로 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M14. Meta-Harness | 다중 하네스 실행 계층 | 개선 | 부분 | README의 Meta-Harness는 여러 하네스 조정 계층; 자기개선 파이프라인 입증 아님 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M15. GEPA 등 자동 최적화 기능 | GEPA 자동 최적화 | — | 미확인 | GEPA 검색은 요구 문서만 일치; JSON·잠금파일 제외와 다른 명칭 가능성으로 부재 단정 불가 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |
| M16. 사용자 승인 기반 개선 및 운영 반영 | 승인 관문 | 승인 | 부분 | Factory 사람 승인 관문은 존재; 자체 개선 생성부터 운영 반영까지 연결 미확인 | auto_adopt.py:253–304 독립 검증 일부; GEPA 전체 미확인 | 해당 개선 단계와 독립 평가·승인·운영 연결 |

## R1–R17 및 C1 원문 계약 대조

정본 `team-harness/design/requirements.md:21–39`의 원문을 보존하고, TH 전용 실행점은 범용 대응 경계로 일반화한다. 표는 Omnigent에 대한 현재 근거 수준이며 미확인은 미구현이 아니다.

| ID | 원문 | 현재 상태 | 대응 ID | 확인 범위와 미확인 이유 |
|---|---|---|---|---|
| R1 | 중요한 결정·확인·채택·결과 순간에 검증이 **자동 발동**. 사용자가 "이거 중요하니 검증해"라고 하거나 코디네이터 재량으로 정하지 않고, **정책·로직이 정한다**. 학습·로직에 국한하지 않고 어떤 프로젝트·작업공간에서도 | 부분 | F01–F05 | Factory 승인만 확인; 중요 결정 전반 자동 독립검증 미확인 |
| R2 | team-harness에서 만들어 **전역 배포**(다른 프로젝트에 따로 만들지 않음) | 부분 | C10–C13 | 관리 서버 정책 및 어댑터; 전역 범위와 직접 실행 미확인 |
| R3 | 결과 코드: **0 = 성공**(요구 전부 완료·관문 통과), **1 = 애매·대기·멈춤**, **2 = 실패류**(실패·미달·구현 안 됨·효과 없음·기각). 문장 해석 없음 (11-26 개정: 11-24 원안은 2=정상) | 미확인 | K03,K12 | 요구된 결과 코드의 범용 관문 미확인 |
| R4 | **사실로 확인된 심각한 결함만 사용자에게**. 나머지는 워커끼리 조율. 사용자 개입 최소 | 미확인 | K07,K10 | 심각 결함 선별 알림 계약 미확인 |
| R5 | **같은 문제는 최대 2회 검증**. 하루 상한 없음(문제당 2회만) | 미확인 | F10 | 문제별 독립검증 2회 상한 미확인 |
| R6 | 코디네이터가 검증 없이 넘어가는 것 차단 + 워커와 싸우며 하루 허비하지 않기 | 부분 | F03,F12 | Factory 승인·SHA 확인; 모든 작업 검증 누락 차단 미확인 |
| R7 | 코디네이터 자신의 잘못(지시 오인, 워커 결과 그대로 믿기, 직접 한 실험 미검증)도 잡기 | 미확인 | F04,F07 | 코디네이터 판단에 대한 범용 독립관문 미확인 |
| R8 | 사용자가 멈춘 작업은 자동 재시도 금지 | 부분 | J13,E14 | 취소 marker 재개 방지는 일부 경로에서 실행 확인; 전 경로 미확인 |
| R9 | 사용량 한도 잠금은 만료되어야 함(수동 rm 불필요) | 미확인 | I22 | Omnigent 구독 한도 잠금 및 만료 관문 미확인 |
| R10 | 반복 알림은 한 번만 | 부분 | K08 | Factory 알림 전달 ID 중복 제거; 전체 알림 적용 미확인 |
| R11 | 손실 리포트 반복 버그 수정 | 미확인 | K02,K08 | 손실 리포트 재현 및 정확성 미측정 |
| R12 | 테스트가 감시 프로세스를 남기지 않기, 가짜 알림 금지, 판정 뒤 반례가 버려지지 않기, 감시 프로세스 자기 종료 | 미확인 | F08,K08 | 감시 종료·누출·가짜 알림·반례 보존 전체 미검증 |
| R13 | 반영은 **기능 단위로 작게**, 단계별로. 몰아서 하지 않기. 검증은 main 대비 회귀·심각 결함만 차단, 새 기능 경계 사례는 '알려진 한계' | 미확인 | M11 | 기능별 반영·회귀·경계 판정의 자동 강제 미확인 |
| R14 | 외부 분석 반영: 실행≠검증≠결론 타당(**VERIFIED/VALIDATED 분리**), 장시간 학습 전 메커니즘 측정 게이트, 3계층 검증(결정론 우선), 요구사항 ID 추적 | 부분 | F12,F14,G05 | 승인 SHA 연결 일부; 실행·검증·결론 분리와 사전 측정 미확인 |
| R15 | 모든 실행 경로 적용(th-launch·job-start·watchd·protocol A/B/C·run/repl·SDK + **th 밖 직접 실행**: Claude hook) — AGENTS.md 규칙 4 | 부분 | C05,C06,C11 | 관리 native hook과 runner는 확인; 일반 직접 CLI 전체 미확인 |
| C1 | 우회 환경변수(TH_CROSSCHECK_SKIP, TH_CANARY_SKIP, TH_PATHS_SKIP) 금지. main merge·push는 승인 범위 안에서만. kill·삭제는 승인 필요 | 미확인 | A10,C07,L08 | 승인 우회·merge/push/kill/delete 전 경로 관문 미확인 |
| R16 | **제1원칙**: 구현하는 모든 기능은 전역 설정으로 어디서든 실행된다. **제2원칙**: 앞으로 만들 모든 기능도 th로 가로채기할 수 있게 만든다 (R2·R15 상위 원칙) | 부분 | C05,C11 | 일부 공통 정책 및 adapter 존재; 모든 기능의 공통 pipeline 적용 미확인 |
| R17 | 문서 지도에 따라 필요한 시점에 세션별 문서 읽기 알림을 제공하고 압축 후 초기화 | 미확인 | D02,D04,D06 | 문서 지도 기반 세션 알림 및 압축 후 초기화 미확인 |


## 직접 수행한 추가 격리 시험과 독립 반증

- `tests/runtime/test_compaction.py::test_no_compaction_under_threshold`, `::test_layer1_clears_tool_results_outside_window`, `::test_layer2_failure_falls_back_to_layer3`와 `tests/harnesses/codex_native/session/test_usage.py::test_session_usage_data_extracts_cumulative_tokens`, `::test_session_usage_data_forwards_cached_input_tokens`: **5 passed**. 외부 모델 호출은 없고 테스트 대역을 사용했다.
- `tests/runner/test_suppress_recovery_turn.py::test_a_stopped_turn_starts_no_recovery_turn`: **1 passed**, mock runner/서버 경계. 실제 모든 CLI 및 비정상 종료의 재개까지 증명하지 않는다.
- `tests/runner/test_subagent_spawn_constraints.py`의 `test_cost_budget_is_normalized_and_attached_to_child_policy` 및 `test_invalid_cost_budget_is_rejected_before_server_side_effects`: 매개변수 포함 **17 passed**, mock HTTP 경계. `test_reasoning_effort_is_validated_and_carried_to_child_create`, `test_reasoning_effort_is_rejected_for_unsupported_harness`의 매개변수 **7 passed**. `test_spec_default_reasoning_effort_is_carried_to_child_create`는 격리 pytest의 asyncio mode 미설정으로 처음 실패했고 `--asyncio-mode=auto`로 수정 후 **1 passed**다. 시험 설정 오류와 제품 실패를 구별한다.
- 위 시험은 기존 프로젝트 소스와 테스트를 수정하지 않고 Omnigent의 기존 Python 및 `pytest_asyncio`를 사용했다. `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `PYTHONDONTWRITEBYTECODE=1`, `--noconftest -c /dev/null -p no:cacheprovider -p pytest_asyncio.plugin`, 기존 의존성 경로를 적용했다. 독립 정책 단일 시험은 처음 `db_uri` fixture 누락으로 setup 오류가 났으며 임시 SQLite fixture 제공 후 **1 passed**였다. 원래 공용 fixture 전체와 동등한 환경이라는 주장은 아니다.
- **하위 예산 실패 재현:** 기존 테스트의 fake HTTP handler를 재사용해 정책 POST만 503으로 응답시켰다. 관측된 요청 순서는 `/v1/sessions` → `/v1/sessions/conv_child_constraints/policies` → `/v1/sessions/conv_child_constraints/events`, dispatch 성공 및 child event 전송이 모두 참이었다. 실행은 `httpx.MockTransport`에 격리되어 실제 자식·모델 호출은 없었다. 원본 `runner/tool_dispatch.py:3293–3321,3418–3427`와 독립 검토가 같은 결론을 뒷받침한다. 별도 부모/서버 정책이 적용되는 상황까지 무방비라고 단정하지 않는다.
- 자체 격리 시험 중 프로젝트 오류 분류 328개 통과·4개 실패는 앞 절의 별도 시스템 Python 결과다. 실패 원인은 `httpx`/`sqlalchemy` 미설치이며 전체 통과로 계산하지 않는다.

## 기능 통합 및 남은 확정 조건

정책 엔진·세션 정책·함수 정책의 관리 세션 구현은 활용 가능하다. 하네스 플러그인과 모델 어댑터, 하위 세션 이벤트, 작업 저널, 메모리·사용량·압축·복구의 개별 경로도 기존 구조에서 확장 후보로 삼는다. 서버 관리 세션의 여러 구성요소가 이미 존재하므로 기존 구조를 유지하면서 개발하는 방향은 가능성이 있지만, 제품 서비스를 제외한 최소 구성의 독립 실행과 모든 native adapter의 적용은 실증되지 않았다.

Team Harness에서는 사용자 원문·읽기 범위 추적, 제한된 조건의 자동 독립검증과 증거 해시, 실패 사례 조회, 작업 예산·중단·롤오버 관리를 기능 단위로 참고한다. 이를 현재 Omnigent에 없다고 단정하거나 기존 코드를 그대로 이식할 근거는 아니다. 특히 사용자 목표와 승인 원장의 보편 계약, 독립 검증 및 완료 관문, 예산 실패 시 제어와 병렬 예약, 순정 CLI 적용 경계, GPU 실험 수명주기 및 승인 기반 자가 개선은 별도 설계·검증이 필요한 후보이다.

미사용 UI·모바일·공유·클라우드·외부 연동은 기능이 존재하고 선택적 사용 경로가 있으나 전체 독립성·비활성화·유휴 비용 및 LLM 호출 여부는 완전히 확인하지 못했다. Factory는 기본 off여도 인스턴스와 별도 gate 구성에 따라 background loop가 존재할 수 있다. 자동화 기본 on은 저장소가 있을 때 스케줄러가 켜질 수 있고, 서버 메트릭은 10초마다 snapshot을 만든다. telemetry는 기본 수집이며 별도 opt-out 경로가 있다. 이들은 사용자가 선택하지 않았다고 하여 모두 자원 소비 0이라고 단정할 수 없다.

174개 행은 확보했지만 여러 행의 구현·기본값·공식 문서·TH 중복이 공통 프로필 또는 미확인에 머무른다. 특히 F/G/M, 순정 직접 실행과 Orca IDE, 실제 구독 차감, 배포·롤백, 모든 네이티브 정책의 실제 발동, 미사용 기능의 실측 자원은 조사 완료·확정하지 못했다. 워커 사용량 제한이 발생해 추가 모델 위임이 중단됐으며 이는 조사 범위를 완료했다는 의미가 아니다. 기준선을 통일한 실측과 미확인 항목의 추가 코드 추적이 필요하므로 이 문서의 결과 코드는 1이다.

## 미사용 기능별 영향과 미측정 경계

아래 표의 자원 열은 소스에서 확인한 **가능성**이며 실측 비용을 뜻하지 않는다. 서버 메트릭과 제품 telemetry는 별개다. LLM 열의 미확인은 호출이 없다는 뜻이 아니다.

| 기능 | 기본·실행 조건과 끄기 | 코어 의존성·미사용 영향 | CPU·메모리·DB·네트워크 및 LLM |
|---|---|---|---|
| 웹 UI | 서버가 web 정적 리소스를 제공하는 경로가 있다(`server/app.py:7273`). 모든 배포 방식에서 UI 비활성화 설정과 기본값 미확인 | UI 접속 없이 서버 세션이 가능한지 전체 실행 시험 미실시. UI 폴더 미사용과 서버 의존성 제거는 다름 | 접속 시 정적 파일·API·네트워크 자원 사용 가능. 미접속 유휴량과 LLM 발생 여부 미측정 |
| 모바일·데스크톱 | 별도 `web/ios/`, `web/electron/` 제품 표면. 자동 시작 여부·전역 토글은 미확인 | 클라이언트를 실행하지 않을 수 있으나 서버 번들·공유 모듈 독립성 전체 미확인 | 기기 앱 미실행의 자원량 및 백그라운드 알림 호출 미측정; LLM은 세션 요청에 좌우될 수 있으나 전 경로 미확인 |
| 다중 사용자·협업 | 서버 인증·공유 API와 세션 권한(`server/auth.py`, `server/session_orchestration.py`). 설치별 기본 인증 조건 미확인 | 단일 사용자 모드와 완전한 인증·스토어 분리 여부는 미실측 | 계정·권한 저장소와 요청은 DB/CPU/네트워크를 쓸 수 있음. 유휴 비용 및 LLM 호출 관계 미측정 |
| 클라우드 sandbox | provider별 선택 extras; 서버의 `sandbox_config`와 host store 있을 때 reaper 시작(`server/app.py:3298–3313`) | 제공자 없는 설정에서 reaper 시작 안 함. 다른 관련 import·패키지 제거 후 전체 실행 가능성 미확인 | 생성·정리 시 네트워크·API·스토어·메모리 사용 가능. 실행 작업이 모델을 호출할 수 있으나 sandbox 자체의 LLM 호출은 미확인 |
| 외부 연동 | `integrations/`, `git_providers/` 및 provider별 설정·자격증명 | 각 연동 미사용 시 핵심 세션의 독립성 및 전역 등록 해제 방법은 각 provider별 미확인 | 활성 이벤트·API 요청 시 네트워크·DB·CPU 사용 가능, 유휴량과 각 연동의 모델 호출 미측정 |
| Factory | feature flag 기본 off(`designs/FEATURE_FLAGS.md:81`). off 경로와 인스턴스 존재에 따라 background hook·retention/notification 시작 조건이 다르다(`server/app.py:3137–3151,3337–3384`) | Factory를 사용하지 않더라도 서버 전체에서 객체·task가 전혀 없는 것은 보장되지 않음. 코어와의 완전 절단은 미확인 | retention·notification 및 stuck-tool 검사가 구성에 따라 task/DB/CPU를 쓸 수 있다. 실제 호출 빈도·네트워크·LLM 사용량은 미측정 |
| 자동화 scheduler | `automations` 및 `automations_v2` 기본 on; 저장소가 있을 때 시작(`server/app.py:3169,3268`). deployment 전체 off 및 재시작은 `designs/FEATURE_FLAGS.md:50–51` 참조 | 비활성화는 자동화 API/UI/도구/스케줄러에 영향을 주며 저장된 기록은 유지된다고 문서화. 일반 세션은 계속된다고 명시 | scheduler의 DB polling과 CPU·메모리 가능; 예약 실행이 모델을 호출할 수 있음. 빈 스토어에서 실제 쿼리량 미측정 |
| telemetry | 기본 수집, env·config opt-out(`README.md:834`, `telemetry/client.py:248–276,571–581`); 최초 비활성 판정은 캐시 | 사용 추적 비활성화가 서버 성능 메트릭 루프까지 끈다는 근거 없음 | 활성 시 telemetry thread 및 네트워크 사용 가능(`telemetry/client.py:434–441`). LLM 호출 여부 및 정량 유휴량 미확인 |
| 서버 메트릭 | server lifespan에서 10초 주기 task(`server/app.py:2997,3120`, `server/performance_metrics.py:1097–1114`). 별도 비활성 설정 미확인 | 서버 실행 경로의 loop이며 웹 UI 미접속만으로 사라지지 않음 | 주기별 snapshot에 CPU·메모리 사용 가능; exporter 설정에 따른 외부 네트워크 여부와 실제 비용 미측정. 이 함수 자체에서 모델 호출은 보이지 않음 |
| 세션 제목 자동 생성 | 조건부 background-title inference(`server/background_session_titles.py:44–55,265–297`), 특정 harness와 세션 요청·클라이언트 설정에 의존 | 사용자 세션과 제목 생성은 분리된 요청. 기본 선호값 및 완전 비활성화 범위 미확인 | 활성 시 별도 runner inference 경로이므로 모델 호출·토큰 사용 가능; 실제 빈도와 비용 미측정 |

## 판정 신뢰도 감사

이 문서는 원문 174개에 각 한 행을 기재했다. 공통 프로필은 관련된 구현의 후보 및 조사 출발점을 줄이는 용도이며 해당 프로필의 모든 구현·설정·기본값·테스트가 모든 행에서 반드시 발동한다는 뜻은 아니다. 해당 기능의 실행 경로를 찾지 못한 `—` 또는 미확인 행은 3–8·11–12 필드가 실제로 확정된 것이 아니라 미확인이다. 이 때문에 14개 조사 항목을 **모두 실증·확정했다는 종료 조건은 충족하지 못했다**. 부분·미확인의 행별 대조, 추가 테스트, 누락된 설치 조건·자원 실측 및 사용자 원문 기반 종단 간 검증이 필요하다.

최종 상태 확인에서 Omnigent 워킹트리에 조사 시작 시 목록에 없던 `*.ko.md` 번역 문서 여러 개가 미추적 상태로 나타났다. 생성 주체와 시점은 확인하지 못했으며 이번 조사에서 수정하거나 삭제하지 않았다. 두 저장소의 추적 파일 diff는 조사 시작 시 비어 있었고, 종료 시 tracked diff 전체는 별도로 재검증하지 못했다. 행별 코드 근거는 확인 시점의 워킹트리 기준이다.
