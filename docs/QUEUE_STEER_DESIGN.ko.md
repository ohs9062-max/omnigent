# Queue + steer 설계

SDK 및 네이티브 하네스 모두를 위한 edit / delete / steer / reorder 기능이 포함된 클라이언트 측 메시지 큐입니다.

## 1. 동기 (Motivation)

현재는 에이전트가 작업 중인 동안 입력한 후속 메시지를 포함해 모든 메시지가 **사용자가 전송(send)을 누르는 순간 바로 POST**되며, 즉시 낙관적(optimistic) 말풍선으로 렌더링됩니다. 러너(runner)는 턴(turn) 도중에 들어온 메시지를 활성 턴 뒤에 버퍼링했다가 나중에 전달하지만, UI는 이미 해당 메시지를 확정한 상태입니다. 이로 인한 문제는 다음과 같습니다:

- **edit / delete / reorder 불가.** 한 번 POST되면 메시지는 서버 소유가 되므로, 사용자가 급하게 큐에 넣은 후속 메시지를 되돌리거나 수정할 수 없습니다.
- **대기(queued) 상태와 전송(sent) 상태의 구분 불가.** 턴 도중에 보낸 후속 메시지가 일반 전송과 똑같이 보이므로, 사용자는 메시지가 활성 턴 뒤에서 대기 중인지 또는 언제 처리될지 알 수 없습니다.
- **하네스 간 소리 없는 불일치.** "에이전트가 작업 중일 때 후속 메시지 보내기"라는 *동일한* 동작이 하네스마다 다르게 동작하지만(라이브 큐 SDK에서는 턴 도중 steer, 그 외에는 다음 턴), 사용자에게 어느 쪽으로 동작할지 알려주는 신호가 전혀 없습니다.

이번 재설계는 **POST되기 전 클라이언트 측 큐**에 메시지를 보관함으로써 이 세 가지 문제를 모두 해결합니다. 사용자는 대기 중인 메시지를 edit / delete / reorder할 수 있고, 명시적으로 "queued" 상태임을 확인할 수 있으며, 언제 전송될지 제어할 수 있습니다(유휴 상태 시 자동 플러시 또는 지금 즉시 steer).

## 2. 제안 (Proposal)

큐를 **클라이언트 측**으로 이동합니다. 스트립(strip)은 POST 이전의 초안(draft) 버퍼가 되며, 메시지는 플러시(flush)되거나 steer될 때만 서버로 전송됩니다.

```
   type → client queue "⏱ Queued" (NOT posted) → flush/steer → POST → bubble
   (strip = "not yet sent, still editable"; bubble = "sent, in flight")
```

### 큐 동작

- 에이전트가 **유휴 상태가 아닐 때**(`sessionStatus` busy) **큐에 대기 중(queued)으로 표시** — SDK와 네이티브 모두 동일한 신호를 사용합니다.
- **유휴 상태에서 헤드 자동 플러시(FIFO):** 에이전트가 유휴(idle) 상태가 되면 큐의 맨 앞(head) 항목을 다음 턴으로 전송합니다. 클릭 없이도 선입력(type-ahead)이 "그냥 동작"합니다.
- 하드 리프레시 후에도 유지되도록 큐를 `localStorage`(세션별 키)에 영속화합니다. (트레이드오프: 기기 간 동기화는 지원하지 않음 — 미전송 초안에 대해서는 허용 가능한 수준입니다.)

### 메시지별 액션

| 액션 | 동작 |
|------|------|
| **Edit** | 순수 클라이언트 측에서 메시지를 입력창(composer)으로 되돌려 가져옴; 화면 이동/새로고침 후에도 유지됨 |
| **Delete** | 큐에서 메시지를 삭제 |
| **Steer** | 지금 바로 POST함(새치기) — 하네스가 지원하는 경우 턴 도중 전달 |
| **Reorder** | 대화 내에서 큐 순서를 바꾸기 위한 클라이언트 측 드래그(그립 핸들) |

### 말풍선 승격(Promote-to-bubble) 규칙

에이전트가 메시지를 소비할 때가 *아니라*, (플러시 또는 steer로) **POST되자마자** 스트립에서 일반 채팅 말풍선으로 승격시킵니다. 한 번 전송되면 더 이상 edit / delete / steer / reorder할 대상이 없으므로, 스트립이 메시지를 계속 붙들고 있을 이유가 없습니다.

(a) 서버로 전송된 시점과 (b) 에이전트가 소비한 시점 사이의 간극은 사용자가 볼 필요 없는 **구현 세부 사항**이 됩니다. 스트립이 더 이상 서버 상태를 나타내지 않고 아직 편집 가능한 클라이언트 버퍼만 나타내기 때문입니다. 이로써 소비 타이밍 의존성이 완전히 제거됩니다.

### 하네스별 "steer"의 의미

Steer는 항상 즉시 POST되며, 어떻게 반영되는지는 하네스에 따라 달라집니다:

Steer는 항상 (러너 변경 없이 클라이언트 측에서) 즉시 POST되며, 어떻게 반영되는지는 하네스에 따라 달라집니다. steer 버튼은 **모든** 네이티브 세션에 표시됩니다 — 러너가 일관되게 전달하며(POST → 버퍼 → 드레인(drain) → 앱에 전달, 모든 네이티브의 `run_turn`은 전달 직후 반환됨), 응답 도중에 도착한 메시지를 어떻게 처리할지는 앱이 결정합니다:

| 하네스 | Steer 전달 방식 | 턴 도중 반영? |
|--------|-----------------|---------------|
| claude-sdk / codex-sdk / pi-sdk | 러너 **라이브 인젝션(live injection)** (`_live_response_id` 게이트) | ✅ 결정론적 |
| cursor-sdk / copilot-sdk | 버퍼 및 드레인(buffer & drain) | ❌ 다음 턴 |
| **codex-native** | 턴이 활성 상태일 때 명시적 **`turn/steer`** RPC | ✅ 결정론적 *(검증됨)* |
| **claude-native** | **라이브 창(live pane)**에 `send-keys`; TUI가 붙여넣은 입력을 응답에 반영 | ✅ 검증됨 (최선 노력 타이밍) |
| cursor-native / hermes-native | **라이브 창(live pane)**에 `send-keys` 붙여넣기 (`supports_enqueue=True`) | ⚠️ 앱 정의 — 코드에서 메커니즘 확인됨, **라이브 검증 아직 안 됨** |
| pi-native | **상주 확장(resident extension)**에 큐잉 (`supports_enqueue=True`) | ⚠️ 앱 정의 — 코드에서 메커니즘 확인됨, 라이브 검증 아직 안 됨 |
| opencode-native | 라이브 턴에는 `delivery:"steer"`, 큐잉된 입력에는 `delivery:"queue"`인 HTTP 프롬프트 (`supports_enqueue=True`) | ⚠️ 앱 정의 — 코드에서 메커니즘 확인됨, 라이브 검증 아직 안 됨 |
| qwen / goose / kimi / kiro / antigravity -native | 앱으로 붙여넣기 / 파일 / RPC (`supports_enqueue=True`) | ⚠️ 앱 정의 — 라이브 검증 아직 안 됨 |

> **TODO (라이브 검증):** 위의 모든 네이티브 하네스는
> `supports_live_message_queue = True`를 보고하며 코드 상으로 전달 메커니즘이 확인되었습니다(하네스별 enqueue 경로 참조). 그러나 벤더 앱이 steer된 메시지를 **응답 도중(mid-response)**에 합치는지 **다음 턴(next turn)**에 처리하는지는 *라이브* 러너를 대상으로 claude-native + codex-native에 대해서만 확인되었습니다. ⚠️ 행을 업그레이드하려면 하네스별로 라이브 steer를 실행해 확인하세요.

**네이티브 steer를 위해 러너를 변경할 필요는 없습니다** — 모든 네이티브 `run_turn`은 입력을 전달한 직후 반환되므로(응답과 분리됨), 드레인이 다음 메시지를 빠르게 내보내 이전 응답이 아직 실행 중일 가능성이 높은 시점에 앱에 도달하며, 앱이 자체적으로 steering을 수행합니다. UX 문구는 솔직하게 안내해야 합니다: *"지금 전송합니다. 에이전트가 가능하면 현재 작업에 반영합니다"* — 이는 네이티브 선입력(type-ahead)이 이미 주는 체감과 정확히 같습니다. 검증되지 않은 네이티브 하네스에 대해 결정론적인 턴 도중 처리를 약속하지 **마세요**.

**Steer는 인터럽트(interrupt)가 아닙니다.** 위의 모든 경우에서 steer는 실행 중인 턴을 *취소하지 않습니다* — 메시지는 에이전트의 다음 자연스러운 중단점(현재 도구/단계가 완료된 후)에 반영되며, 이는 네이티브 Claude가 작업 중일 때 타이핑하여 steer하는 것과 동일한 체감입니다. SDK의 경우 `enqueue_session_message`가 실행 중인 세션의 큐에 메시지를 추가하고, SDK는 다음 턴 경계에서 이를 꺼내 처리합니다 — 중단/해제(teardown)는 없습니다. 이는 실제로 턴을 취소(`turn.cancel()`)하는 **Interrupt** 버튼과 구별됩니다.

### 처리해야 할 엣지 케이스

| 엣지 케이스 | 규칙 |
|-------------|------|
| 승격(promote) 후 POST 실패 | 말풍선을 다시 큐로 되돌림(또는 오류 배지 표시) |
| 편집 도중 에이전트가 유휴 상태가 됨 | 편집 중일 때는 다시 확정할 때까지 자동 플러시에서 해당 메시지를 고정 제외 |
| 네이티브 미러백(mirror-back) | 네이티브 왕복 시 중복 렌더링되지 않도록 **조정(reconcile)** 신호(낙관적 말풍선과 실제 트랜스크립트 항목의 ID 매칭)로서 소비/미러가 여전히 필요함 |

## 3. 부록 — 수명 주기 및 토폴로지

### 컴포넌트 토폴로지

```
┌──────────┐  HTTPS+SSE  ┌──────────────┐  HTTP  ┌──────────┐  HTTP/UNIX socket  ┌─────────────────┐
│  CLIENT  │◄───────────►│  AP SERVER   │◄──────►│  RUNNER  │◄──────────────────►│ HARNESS SUBPROC │
│ (browser)│             │ persist+relay│        │ buffer + │  (1 per conv)      │ EXECUTOR=agent  │
└──────────┘             └──────────────┘        │ schedule │                    │ SDK: in-process │
                                                 └──────────┘                    │ native: →app ───┼─► tmux / RPC
                                                                                 └─────────────────┘
```

에이전트는 **하네스 서브프로세스 내부**에서 실행되거나(SDK 루프) 거기서 실제 앱으로 **브리지(bridged out)**됩니다(네이티브). 러너 프로세스 안에서 실행되지 **않습니다**.

### Busy/idle 신호 (큐를 구동)

| 하네스 | "running" 기준 | "idle" 기준 |
|--------|----------------|-------------|
| SDK | `response.created` → `_live_response_id` 설정 | `response.completed` / 스트림 종료 |
| native | `UserPromptSubmit` 훅 | `Stop` / `StopFailure` 훅 (트랜스크립트 포워더가 릴레이) |

둘 다 클라이언트에 동일한 `sessionStatus` 필드로 노출되며, 바인딩 시 스냅샷에서 초기값이 채워집니다(새로고침 후, 탭 간에서도 정확함).

### 라이브 인젝션 게이트 (SDK steer)

```python
_can_forward = (
    not _native                             # native uses paste / turn-steer, not this path
    and not _awaiting_approval              # don't steer a turn parked on a human gate
    and conversation_id in _live_response_id  # a response is actually streaming
)
```

### 네이티브 디커플링 (붙여넣기 steer가 동작하는 이유)

네이티브 `run_turn`은 (에이전트가 끝날 때가 아니라) `send-keys`가 붙여넣기를 마치자마자 반환됩니다. `_active_turns`가 즉시 지워지므로, 버퍼가 다음 메시지를 빠르게 드레인하여 여전히 살아 있는 창에 붙여넣고, 그다음 네이티브 앱이 이를 steer하기로 결정합니다. `_native_pane_status`는 긴 자율 네이티브 턴의 신뢰할 수 있는 활성(liveness) 신호입니다(`_active_turns`는 일찍 지워지기 때문입니다).
