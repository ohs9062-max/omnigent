# 하위 세션 디스패치와 피어 메시징이 별도의 도구를 사용하는 이유

**결정 (2026-10-30):** 추적되는 하위(child) 작업에는 `sys_session_send`를, 소유한 다른 세션으로 보내는 일반 메시지에는 `sys_session_message`를 그대로 유지합니다. 도구 이름은 네이티브 승인 계약의 일부입니다. 내부 헬퍼는 계속 공유할 수 있습니다. 이 문서는 `main`의 기존 동작을 기록하며, 런타임 권한을 변경하지 않습니다.

## 사용자 여정으로 시작하기

| 관리자 A에 대한 요청 | 도구 및 예시 인자 | 결과 |
| --- | --- | --- |
| “하위 세션 B에게 리뷰를 계속하라고 요청해 줘.” | `sys_session_send(session_id="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", args="Continue the review.")` | 추적되는 하위 작업; 완료 결과는 A의 받은 편지함(inbox)으로 돌아옵니다. |
| “내 독립 세션 C에게 변경 사항을 리뷰해 달라고 요청해 줘.” | `sys_session_message(session_id="cccccccccccccccccccccccccccccccc", message="Review the change.")` | 일반 대기열/조향(queue/steering); A는 답을 얻기 위해 C의 상태/기록을 읽습니다. |

A에서 `sys_session_create(placement="same_host")` 또는 `placement="managed"`로 C를 생성해도 C가 하위 세션이 되지는 않습니다. C의 `created_by_session_id`는 생성 출처를 기록하며, `parent_session_id`가 하위 관계를 결정합니다. C는 A의 프로젝트에 분류되거나, A가 자동화의 실행 중 하나인 경우 해당 자동화의 현재 프로젝트에 분류되므로 트리거 자동화의 항목별 세션은 자동화의 프로젝트를 따릅니다. `project_name` 인자를 주면 대신 소유자의 해당 이름 프로젝트에 C를 분류하며, 없으면 생성합니다. `sibling_sessions`가 활성화된 경우 대상 프로젝트가 A의 프로젝트와 다르면 C는 독립 실행형(standalone)이 됩니다.
`sys_session_send(agent=..., args=...)`를 통한 명명된 하위 세션 디스패치도 계속 사용할 수 있습니다. 위 표는 의도된 선택을 설명할 뿐, 피어 메시지 도구가 지정할 수 있는 소유 대상에 새로운 제한을 두는 것은 아닙니다.

## 승인 경계

일부 Smart Routing 구성은 라우팅된 하위 세션이 무인(unattended) 권한 프롬프트 없이 작업을 받을 수 있도록 `sys_session_send`를 사전 승인합니다. Claude는 `--allowedTools`에 도구 이름을 받고, Codex는 도구별 `approval_mode = "approve"`를 받습니다. Cursor는 Smart Routing 게이트 없이도 생성된 MCP `autoApprove` 목록에 `sys_session_send`를 독립적으로 포함하고 기존 CLI 권한 구성에도 추가합니다. 이러한 프레임워크 예외(exemption)는 `sys_session_message`를 제외하며 대상의 부모-자식 관계를 검사하지 않습니다.

```mermaid
flowchart TD
    A["Agent chooses a messaging tool"] --> S["sys_session_send<br/>Child-tool exemption may apply"]
    A --> M["sys_session_message<br/>Ordinary native approval"]
    S --> C["Runner verifies direct parentage"]
    C --> I["Tracked child work → inbox result"]
    M --> G["Owner, source, runner and feature gates"]
    G --> P["Peer message → poll status/history"]
    style S fill:#e9f2ff,stroke:#426b9c
    style C fill:#e9f2ff,stroke:#426b9c
    style M fill:#fff2d9,stroke:#926619
    style G fill:#fff2d9,stroke:#926619
```

**서버 인가(authorization)와 네이티브 승인은 독립적인 검사입니다.** 소유권은 이 호출자가 해당 세션을 대상으로 메시지를 보낼 수 있는지 판단합니다. 네이티브 승인은 이 도구 호출에 사용자의 하네스 권한을 적용합니다. 서버 정책의 ALLOW는 네이티브 권한 처리를 그대로 두며, 그 자체로 이를 건너뛰도록 인가하지 않습니다. “일반 승인(Ordinary approval)”은 사용자 설정에 따라 허용, 묻기(ask) 또는 거부를 의미할 수 있으며, 모든 메시지마다 프롬프트를 띄운다고 보장하지는 않습니다. SDK 하네스 정책은 여기에서 설명하는 네이티브 구성과 별개입니다.

만약 `sys_session_send`가 해당 이름의 포괄적 예외(blanket exemption)를 유지한 채 피어 전달 기능을 얻게 되면, 자동 하위 세션 권한이 피어 쓰기까지 조용히 포괄하게 됩니다. 예를 들어, Pat의 비공개 관리자가 Bryan과 공유된 Pat의 독립 세션 C로 텍스트를 보낼 수 있습니다. 서버의 소유자/발신자 검사는 정당하게 통과할 수 있고, Bryan은 전달된 텍스트를 볼 수 있습니다. 여기서의 회귀(regression)는 네이티브 결정이 누락된다는 점이지, 소유권 검사가 작동을 멈추었다거나 공유된 발신자가 허용된다는 주장이 아닙니다. 이름을 분리해 두는 것은 프레임워크 예외의 범위를 보존하는 것이지, 제한 없는 셸이나 사용자가 부여한 접근 권한을 가진 에이전트에 대한 샌드박스는 아닙니다.

## 대안 및 트레이드오프

| 선택 | 하위 후속 작업 | 피어 승인 | 비용 |
| --- | --- | --- | --- |
| **별도 도구 유지** | 기존 하위 도구 예외 보존 | 일반 네이티브 규칙 보존 | 에이전트가 적절한 도구를 선택해야 함; 명확한 설명/예시 유지 필요. |
| 하나의 도구, 포괄적 예외 제거 | 일반 네이티브 규칙도 따름; 무인 작업에서 프롬프트를 띄우거나 거부할 수 있음 | 보존됨 | 구현은 작지만 하위 세션 워크플로 동작이 바뀜. |
| 하나의 도구, 대상에 따라 승인 | 자동 하위 후속 작업 보존 가능 | 검증된 대상 인식(destination-aware) 게이트 필요 | 하네스 전반에 걸친 추가 승인 배관(plumbing) 및 통합 검사 필요. |

두 번째 선택지에서도 기존 `sys_session_create(message=...)` 경로를 통해 초기 라우팅된 하위 작업을 자동으로 시작하는 것은 여전히 가능합니다. 그 트레이드오프는 이후의 전송에 관한 것입니다. 하나의 도구를 유지**하면서** 기존 포괄적 예외도 유지하는 방안은 기각됩니다. 서버 피어 게이트가 네이티브 승인 변경을 보완해 주지 않기 때문입니다.

우리가 별도의 도구를 선택하는 이유는 두 도구의 승인 범위가 이미 존재하고 완료 동작이 다르기 때문입니다. 기존 이름을 유지하면 v0.20.0의 `sys_session_message` 호출자와 도구 이름 정책을 마이그레이션할 필요도 없습니다. HTTP 전송이나 구현 헬퍼를 공유한다고 해서 모델에게 노출되는 이름까지 공유할 필요는 없습니다. 이 결정은 생성 승인, 공유 자격, 응답 전달, 데이터베이스 스키마 또는 릴리스 플래그를 변경하지 않습니다.

## 근거 및 재고 시점

이 승인 관련 지적은 [통합 제안에 대한 리뷰](https://github.com/omnigent-ai/omnigent/pull/11802#issuecomment-6521147539)에서 나왔습니다. 이는 재현된 익스플로잇이 아니라 소스 코드 기반의 발견이었습니다. 아래의 소스 참조는 `main`의 `695db899f` 기준으로 확인되었습니다.

| 계약 | 소스 |
| --- | --- |
| ID 기반 하위 전용 디스패치 | [`_send_to_existing_session`](../omnigent/runner/tool_dispatch.py) |
| Claude 라우팅 도구 예외 | [`_ROUTED_SPAWN_ALLOWED_TOOLS`](../omnigent/runner/native/orchestration.py) |
| Codex 라우팅 도구 예외 | [`framework_approved_tools`](../omnigent/harnesses/codex_native/app_server.py) |
| Smart Routing과 독립적인 Cursor MCP 및 CLI 예외 | [`_CURSOR_AUTO_APPROVE_TOOLS`, `build_mcp_config`, `allow_mcp_tools_in_cli_config`](../omnigent/harnesses/cursor_native/bridge.py) |
| 서버 ALLOW가 네이티브 동의를 독립적으로 유지함 | [`evaluation_response_to_hook_output`](../omnigent/native/native_policy_hook.py) |
| 피어 전달 및 서버 인가 | [피어 헬퍼](../omnigent/runner/session_message.py), [서버 게이트](../omnigent/server/session_orchestration.py) |

통합 브랜치에서의 자연어 스모크 테스트는 처음에 Codex가 최상위 워커를 **생성**하기 위해 독립 실행형 CLI/서버 설정을 선택하면서 실패했습니다. 안내 문구를 수정한 뒤 Claude/Codex × 하위/최상위 각 경우의 새 시도가 한 번씩 통과했습니다. 이 결과는 더 명확한 생성 안내의 필요성을 뒷받침할 뿐, 메시징 도구 선택에 문제가 있음을 입증하거나 네이티브 동의 거부를 검증하지는 않습니다.

하위 후속 작업에 일반 승인을 허용하거나, 검증된 대상 인식(destination-aware) 승인을 갖추게 될 때 통합을 재고하십시오. 자동 승인되는 도구의 범위를 확장하기 전에, 검사는 네이티브 Chat과 터미널 경로를 모두 포괄해야 합니다. 즉, 피어 동의가 거부되면 대상 이벤트가 생성되지 않아야 하고, 하위 세션 완료/깨우기가 여전히 작동해야 하며, 조회 실패 시 절대 승인이 부여되지 않아야 하고, 실제로 생성된 Claude/Codex/Cursor 구성이 의도한 범위와 일치해야 합니다. 기존의 [Claude 실행](../tests/runner/test_app_claude_native_launch_args.py), [Codex 프로필](../tests/harnesses/codex_native/app_server/test_session_profiles.py), [Cursor MCP/CLI 구성](../tests/inner/test_cursor_native_executor.py) 및 [디스패치](../tests/runner/test_runner_dispatch.py) 시나리오는 출발점일 뿐, 구현되지 않은 승인 메커니즘의 증거는 아닙니다.
