# 네이티브 하네스 플러그인 인터페이스 (모듈형 레지스트리 제안서)

상태: Phase 1 완료 (2026-07-31); Phase 2 (커뮤니티 + 웹) 대기 중.
대체하는 문서 없음; `designs/harness-plugin-interface.md`를 확장함.

## 문제점

오늘날 Omnigent는 **헤드리스(headless) / SDK 하네스**를 커뮤니티 플러그인으로 지원합니다(`designs/harness-plugin-interface.md` 참조). `omnigent-foo` 같은 패키지가 `HarnessContribution` 엔트리포인트를 선언하고 `harness_modules` / `aliases` / `install_specs`를 채우면 코어가 이를 범용적으로 연결합니다 — SDK 하네스는 *순수 데이터*로 플러그인되기 때문입니다: 즉, 하네스당 하나의 임포트 경로 문자열만 있으면 `omnigent.runtime.harnesses._HARNESS_MODULES`와 `runner/routing.py`를 통해 디스패치됩니다.

**네이티브 (터미널 / TUI) 하네스는 플러그형이 아닙니다.** 네이티브 하네스는 실제 벤더 CLI(Claude Code, Codex, Cursor, Pi, Goose 등)를 tmux/PTY 또는 로컬 서버 세션에서 감싸고, 트랜스크립트를 추적(tail)하며, 출력을 Omnigent로 다시 미러링하고, 인증 / 권한 / 재개(resume) / 중단(interrupt)을 중재합니다. 오늘날 네이티브 하네스를 하나 추가하려면 코어의 약 10곳을 수정해야 합니다. 레지스트리는 `native_harnesses` 또는 `native_agents`를 설정하는 모든 커뮤니티 기여분을 *거부*합니다:

```python
# omnigent/harness_plugins.py:716
if contribution.native_harnesses or contribution.native_agents:
    return (
        f"community harness plugin {entry_point_name!r} registers native terminal "
        "metadata, but community native terminal harnesses are not supported yet"
    )
```

`designs/harness-plugin-interface.md` § "Native TUI Harnesses"는 이미 차단 요인을 명시하고 있습니다: *"러너, 채팅 재개(chat-resume), CLI 명령, 중단/중지(interrupt/stop), 빌트인 에이전트 시딩 경로는 플러그형이 아닙니다."* 이 제안서는 그 목록을 구체적인 실행 계획으로 전환합니다.

## 이미 플러그형인 부분

**데이터 모델**은 완료되어 있습니다. `NativeCodingAgent`는 안정적인 와이어 메타데이터를 담는 frozen dataclass이며, 기여분은 이들의 튜플을 전달하고, 다운스트림의 모든 코드는 레지스트리 접근자를 통해 이를 읽습니다:

- `omnigent/harness_plugins.py` — `NativeCodingAgent`, `HarnessContribution`(`native_harnesses`, `native_agents` 필드), `native_agents()`, `native_harnesses()`.
- `omnigent/native_coding_agents.py` — `agent_name` / `harness` / `wrapper_label` / `terminal_name`별로 레지스트리 행을 색인합니다.
- `omnigent/_wrapper_labels.py` — 정본(canonical) 래퍼 레이블 문자열 상수들.
- `omnigent/harness_aliases.py` — 정본화(`native-pi` → `pi-native`).

이 제안서의 어떤 내용도 `NativeCodingAgent`의 *형태*를 변경하지 않습니다. 동작(behavior) 사이드 채널을 추가하고 현재 이를 무시하는 디스패치 로직을 재작성합니다.

## 플러그형이 아닌 부분 — 결합(coupling) 목록

모든 차단 요인은 `harness_name == "<x>-native"` 또는 `native_agent.key == "<x>"`로 분기하여 인라인 `import omnigent.<x>_native`를 수행하는 **명령형 하네스별 디스패치**입니다. 허브(hub)별로 묶으면 다음과 같습니다:

### 1. 러너 — `omnigent/runner/app.py` (~10.1k줄) + `omnigent/runner/native/orchestration.py` (~6.5k줄) — 진원지

Phase 0(#3148)에서 네이티브 *빌더와 미러*를 `app.py`에서 `omnigent/runner/native/orchestration.py`(`omnigent/runner/native/__init__.py`를 통해 재내보내기됨)로 옮겨 `app.py`를 ~20.1k줄에서 ~10.1k줄로 줄였습니다. 명령형 하네스별 *디스패치*는 여전히 `app.py`에 남아 있으며, 이제는 로컬에 정의된 빌더 대신 임포트된 빌더를 호출합니다. 풀어야 할 결합은 다음과 같습니다:

- **Spawn-env 디스패치** (`app.py`, 11개 분기): `if harness_name == "<x>-native" and spawn_env is None: ... build_<x>_native_spawn_env`.
- **Launch 디스패치** (`app.py`, 11개 분기) → `_auto_create_<x>_terminal(...)`.
- **`_auto_create_<x>_terminal` 함수들** (11개) — 현재 `runner/native/orchestration.py`에 위치; 각각 자체 `<x>_native_bridge` / `<x>_native_forwarder` / `<x>_native_permissions`를 임포트하고 `_supervise_*_bridges` 미러(`_supervise_cursor_native_bridges`, `_supervise_goose_native_bridges`, `_supervise_hermes_native_bridges`, `_supervise_qwen_native_bridges`)와 함께 트랜스크립트 포워더 + 권한/사용량/압축(compaction) 미러를 연결합니다. 여전히 가장 지배적인 차단 요인입니다 — 분리를 통해 거처는 마련되었지만 여기에 도달하는 `if key ==` 디스패치는 변하지 않았습니다.
- **Interrupt / stop 디스패치** (`app.py`) → `_handle_<x>_native_interrupt` / `_handle_<x>_native_stop` 클로저(`app.py`에 유지됨, 추출되지 않음).
- **Terminal-route 디스패치** (`app.py`): `terminal_name == "<x>"` → `_auto_create_<x>_terminal`.
- 이에 더해 11개의 `*_NATIVE_TERMINAL_ROLE` 임포트와 비용 팝업(cost-popup) bridge-dir 디스패치(둘 다 `app.py`에 있음).

### 2. 네이티브 실행 — `omnigent/cli.py` (~14.5k줄)

각 네이티브 TUI는 수작업으로 작성된 `@cli.command`(`claude`, `codex`, `opencode`, `pi`, `cursor`, `kiro`, `goose`, `hermes`, `antigravity`, `qwen`, `kimi`)이며, 각각 `from omnigent.<x>_native import run_<x>_native`를 임포트하고 리터럴 이름으로 `_reject_native_on_windows("<x>")`를 호출합니다. 이를 생성하는 레지스트리 간접 참조가 없습니다.

### 3. 재개(Resume) / 재개 리다이렉트(resume-redirect)

- `omnigent/resume_dispatch.py:216` (`_dispatch_wrapper`) — 정본인 11개 분기 `if native_agent.key == "<x>":` 체인으로, 각각 `import run_<x>_native`를 수행합니다. `omnigent resume`에서 사용됩니다.
- `omnigent/chat.py:1057` (`_redirect_native_resume_if_needed`) — `native_agent.key`를 키로 하는 병렬적인, 부분 커버리지(11개 중 6개) 재개 리다이렉트로, 수작업으로 작성된 `_run_<x>_native_resume_redirect` 헬퍼를 가집니다.

### 4. 빌트인 `*-native-ui` 에이전트 시딩 — `omnigent/server/app.py`

`_ensure_default_agents`는 하드코딩된 11개의 `_ensure_default_<x>_agent(...)`를 호출하며, 각각은 `_materialize_<x>_agent_spec`을 임포트하는 `_build_<x>_native_bundle()`과 짝을 이룹니다. `omnigent/db/utils.py:builtin_agent_id`와 `omnigent/session_import/local.py`는 고정된 빌트인 이름에 의존합니다.

### 5. 레지스트리와 병렬로 존재하는 열거형들 (레지스트리에서 *파생*되어야 함)

- `omnigent/spec/_omnigent_compat.py:88` — `OMNIGENT_HARNESSES` / `OMNIGENT_HARNESS_ALIASES` frozenset이 모든 네이티브 ID + `native-*` 별칭을 중복 나열합니다.
- `omnigent/onboarding/harness_readiness.py` — 준비 상태/인증을 게이팅하는 패밀리별 frozenset.
- `omnigent/onboarding/harness_install.py:219` — `_HARNESS_NAME_TO_KEY`.
- `omnigent/model_override.py` / `omnigent/model_catalog.py` — `*_FAMILY` / `_CURSOR_HARNESSES` frozenset.
- `omnigent/server/routes/sessions.py` — `_FORK_HISTORY_NATIVE_HARNESSES`, `_CURSOR_FORK_HISTORY_HARNESSES`, 하네스별 래퍼 레이블/모델 상수, 포크/전환 게이팅.
- `omnigent/runner/resource_registry.py` — 11개의 `*_NATIVE_TERMINAL_ROLE` 상수 + 네이티브 역할 상태 집합.
- `omnigent/runtime/harnesses/__init__.py:36` — 모든 `<x>-native` 모듈을 나열하는 **죽은(dead)** `_HARNESS_MODULES` 리터럴(`:152`에서 덮어써짐). 삭제 대상.

### 6. 웹 미러 — `web/src/lib/`

`nativeCodingAgents.ts`는 11개 행 + 별칭을 모두 중복 정의하고 있으며, `forkHarness.ts`, `agentIcon.ts`(아이콘 switch), 그리고 `sessionStop.ts` / `sessionCapabilities.ts` / `codexPlanMode.ts`는 래퍼 레이블 리터럴을 하드코딩하고 있습니다. 진정으로 커뮤니티가 기여할 수 있는 네이티브 하네스를 위해서는 웹이 리터럴이 아니라 `GET /v1/harnesses`에 의해 구동되어야 합니다.

## 설계: `NativeHarnessProvider` 동작 이음새(behavior seam)

SDK 하네스가 *하나의 임포트 경로*(`harness_modules[id]`)를 제공하는 방식을 그대로 본뜹니다. 네이티브 하네스는 디스패치 허브들이 현재 하드코딩하고 있는 수명 주기 훅들에 대한 소규모 임포트 경로 집합을 제공합니다. `NativeCodingAgent`는 순수 데이터 식별 행으로 남고, 동작은 지연(lazily) 해석되는 형제 제공자(provider)에 위치합니다(플러그인 임포트 규칙 준수 — `get_contribution()`은 가볍게 유지되어야 함).

```python
# omnigent/harness_plugins.py (new)
@dataclass(frozen=True)
class NativeHarnessProvider:
    """Import paths for a native harness's lifecycle hooks.

    Every value is a dotted path resolved lazily at dispatch time, so
    get_contribution() never imports the runner/CLI/provider stack.
    """
    key: str                       # matches NativeCodingAgent.key
    run_native: str                # "...:run_<x>_native"  (CLI + resume launch)
    auto_create_terminal: str      # "...:auto_create_<x>_terminal"  (runner)
    spawn_env_builder: str | None = None   # "...:build_<x>_native_spawn_env"
    interrupt_handler: str | None = None   # "...:handle_<x>_native_interrupt"
    stop_handler: str | None = None        # "...:handle_<x>_native_stop"
    materialize_agent_spec: str | None = None  # "...:_materialize_<x>_agent_spec"
    bridge_dir: str | None = None          # "...:bridge_dir_for_session" (cost popup)
```

`HarnessContribution`에 다음을 추가합니다:

```python
    native_providers: tuple[NativeHarnessProvider, ...] = ()
```

그리고 `omnigent/harness_plugins.py`에 접근자를 추가합니다:

```python
def native_providers() -> tuple[NativeHarnessProvider, ...]: ...
def native_provider_for_key(key: str) -> NativeHarnessProvider | None: ...
```

작은 리졸버(새로운 `omnigent/native_dispatch.py`)가 `importlib`를 사용해 점으로 구분된 경로를 콜러블로 변환하고 경로별로 캐싱하므로, 각 허브는 `if/elif` 분기 대신 `resolve(provider.run_native)(server=..., session_id=..., args=...)`를 호출합니다. `run_native`는 통일된 `(*, server, session_id, extra_args: tuple[str, ...])` 시그니처를 받아야 합니다 — 하네스별 `run_<x>_native` 함수들은 이미 거의 통일되어 있으므로, 이는 재작성이 아니라 주로 키워드 인자 정규화 작업입니다.

### 시그니처 정규화

유일한 실질적인 API 변경: 오늘날 `run_claude_native(claude_args=...)`, `run_pi_native(pi_args=...)`는 각각 통과 인자(pass-through arg)의 이름을 다르게 붙입니다. 제공자 이음새는 단일 표기(`extra_args`)를 요구합니다. 기존 함수를 유지하되 얇은 `**kwargs` 허용 래퍼를 추가하거나, 한 릴리스 동안 하위 호환 별칭을 두고 매개변수 이름을 변경합니다(CLAUDE.md 지원 중단 정책에 따라 목표 릴리스를 명시).

### 각 허브 재작성

| 허브 | 현재 | 변경 후 |
|---|---|---|
| `resume_dispatch.py` `_dispatch_wrapper` | 11개의 `if key ==` 분기 | `resolve(provider.run_native)(...)` |
| `cli.py` 네이티브 하위 명령 | 11개의 `@cli.command` 함수 | `native_agents()`를 순회하며 각각 하나의 Click 명령을 등록; `_reject_native_on_windows`가 행을 읽음 |
| `runner/app.py` 실행 + 터미널 라우트 | 11개 분기 → `_auto_create_<x>_terminal` | `resolve(provider.auto_create_terminal)(...)` |
| `runner/app.py` spawn-env | 11개 분기 | 설정된 경우 `resolve(provider.spawn_env_builder)(...)` |
| `runner/app.py` interrupt/stop | 각각 11개 분기 | `resolve(provider.interrupt_handler / stop_handler)(...)` |
| `chat.py` resume-redirect | 6개 분기 | 동일한 제공자 `run_native`로 통합; 하네스별 리다이렉트 헬퍼 삭제 |
| `server/app.py` 시딩 | 11개의 `_ensure_default_<x>_agent` | `native_agents()`를 순회하며 `provider.materialize_agent_spec`을 통해 구체화(materialize) |
| 열거형 (§5) | frozenset/dict | `native_agents()` / 기능 플래그에서 파생 |

### 기능 기반 동작 (임시 frozenset 대체)

§5의 여러 집합은 정체성이 아니라 *동작*을 인코딩합니다 — 예: `_FORK_HISTORY_NATIVE_HARNESSES`("포크 트랜스크립트를 재구축함")와 `_CURSOR_FORK_HISTORY_HARNESSES`("이력을 텍스트 서문으로 재생함"). 이들은 이미 존재하며 `tests/test_harness_capabilities.py`에서 단언되는 `HarnessCapabilities`의 필드 — 예: `fork_history: Literal["none","rebuild","preamble"]` 축 — 가 되어야 하며, 이를 통해 서버는 수작업으로 유지되는 집합의 멤버십 대신 해당 기능을 읽게 됩니다. 이는 또한 `/v1/harnesses`로 공급되어 웹이 `forkHarness.ts` 하드코딩을 중단할 수 있게 합니다.

### 검증기 전환(Validator flip)

허브들이 레지스트리를 통해 해석되도록 바뀌면, `_validate_community_contribution`의 무조건 거부를 긍정적 검증(positive validation)으로 대체합니다:

- 모든 `native_agent.key`는 일치하는 `native_provider.key`를 가진다;
- 제공자 임포트 경로는 `COMMUNITY_MODULE_PREFIX`로 시작한다(`harness_modules`와 동일한 규칙);
- 네이티브 에이전트 정체성 값들이 기존 기여분과 충돌하지 않는다(`_native_agent_identity_values` 검사가 이미 존재함 — 유지);
- `run_native`와 `auto_create_terminal`이 비어 있지 않다.

## 단계별 계획(Phasing)

이는 **작은 확장이 아니라 상당한 규모의 리팩터링**입니다. 현실적인 경로는 먼저 내부 리팩터링(빌트인 네이티브 하네스는 코어에 계속 두되 범용 이음새를 통해 라우팅)을 수행하고, 그 다음 커뮤니티 패키지에 개방하는 얇은 후속 작업을 진행하는 것입니다.

### Phase 0 — 준비: 초대형 디스패치 파일 분할

리팩터링이 안전하게 편집하기에는 이미 너무 큰 파일들에 집중되어 있습니다. 목표는 **파일당 10k줄 미만**입니다. 이음새를 추가하기 전에 네이티브 전용 코드를 응집력 있는 모듈로 분리하여 제공자 재작성이 명확한 경계를 가진 작은 파일들만 건드리도록 합니다. 이는 동작을 보존하며 독립적으로 리뷰/병합 가능합니다. 각 추출은 기계적인 이동 + 임포트 수정이며, 기존 테스트 스위트와 `pre-commit run --all-files`로 검증됩니다. 동작 변경은 없으며, `if key ==` 분기도 아직 제거하지 않습니다.

완료됨:

- **`cli.py`** ✅ (#3047) — 네이티브 하위 명령 본문을 `omnigent/cli_native.py`로 이동함(이미 `run_<x>_native`에 위임함); `cli.py`는 이를 등록함. `cli.py`는 현재 9.6k줄, `cli_native.py`는 1.3k줄.
- **`server/routes/sessions.py`** ✅ (#3097) — 구현 패키지(`omnigent/server/routes/_sessions/`: `common.py`, `helpers.py`, `orchestration.py`)를 star-import하는 파사드(`sessions.py`, 현재 7.8k줄)로 분할함. `create_sessions_router`는 파사드에 유지.
- **`runner/app.py`** ✅ (#3148) — 네이티브 빌더와 브리지 미러(`_auto_create_*_terminal`, `_supervise_*_bridges`, 트랜스크립트 포워더 태스크 레지스트리, 비용 팝업 재채움 태스크)를 `omnigent/runner/native/orchestration.py`(~6.5k줄)로 이동하고 `omnigent/runner/native/__init__.py`를 통해 재내보내기함; `app.py`는 이를 임포트함. `app.py`는 ~20.1k줄에서 ~10.1k줄로 감소. 제안되었던 `terminals.py` / `supervise.py` / `interrupt.py` 3분할 대신 단일 `orchestration.py`로 병합됨 — 모듈이 계속 빈번히 수정된다면 이음새 도입 시 추가 세분화가 가능함. `if key ==` / `if harness_name ==` 디스패치 분기와 interrupt/stop 핸들러 클로저는 `app.py`에 남았으므로(Phase 1이 재작성할 진입점들), `app.py`는 여전히 10k줄 목표를 근소하게 초과함.
- **`tests/runner/test_app_sessions_native.py`** ✅ (#3149) — ~19.0k줄의 모놀리스를 9개의 관심사별 모듈(`test_app_sessions_native_{events_lifecycle,events_options,supervision,terminal_routing,terminals_autocreate,terminals_runtime,wake_forwarders,workflow_init,workflow_messages}.py`)과 스캐폴딩을 보관하는 공유 `tests/runner/conftest.py`(~0.7k줄)로 분할함. 각 새 파일은 3k줄 미만.

유예됨 (이미 10k줄 목표 미만; 이음새 도입 시 Phase 1에 통합):

- **`chat.py`** (4.2k줄) → 두 재개 경로를 하나로 축소하는 첫 단계로 `_run_<x>_native_resume_redirect` 헬퍼를 `resume_dispatch.py`로 이동(어차피 그 디스패치를 중복하고 있음).

### 현재 상태 (2026-07-24 검증됨, `main` `59e6b70e` 기준)

위의 결합 목록뿐만 아니라 실제 트리에 근거하여 계획을 세웠습니다:

- **데이터 모델은 준비됨.** `NativeCodingAgent`(`harness_plugins.py:49`)는 11개의 frozen 행; `HarnessContribution`(`:70`)은 `native_harnesses` / `native_agents`를 가지지만 아직 `native_providers` 필드는 **없음**; `native_coding_agents.py`는 이미 agent_name / harness / wrapper_label / terminal_name별로 행을 색인함. `HarnessCapabilities`(`harness_capabilities.py:79`)는 선택적 필드 확장 패턴(`steering`, `live_queue`, `images`, `compaction`)과 함께 존재하지만 `fork_history` 축은 **없음**.
- **`run_<x>_native`는 이미 거의 통일됨.** 11개 모두 `(*, server, session_id, <x>_args, resume_picker=..., ...)` 형태임. 차이는 통과 인자 *이름*뿐이며 여기에 4개 하네스가 추가 kwargs를 전달함: claude(`command`, `use_claude_config`), codex(`command`, `model`, `prompt`), antigravity(`command`, `model`, `permission_mode`), opencode(`model`). 따라서 시그니처 정규화는 재작성이 아니라 `**extra`가 전달되는 키워드 이름 변경이며 — 위험도 섹션에서 우려했던 "시그니처 통일성"보다 위험이 낮음.
- **허브 간 커버리지가 불균일함** (이음새가 해결하는 정확성 문제): `resume_dispatch._dispatch_wrapper`는 10개, `chat.py` `_redirect_native_resume_if_needed`는 6개만 커버하며(opencode/goose/hermes/antigravity/qwen 누락), 러너 interrupt 핸들러는 9개, stop 핸들러는 7개임. 모든 것을 하나의 리졸버로 라우팅하면 커버리지가 *정상화(정규화)*됨.
- **죽은 `_HARNESS_MODULES` 리터럴이 여전히 존재함** (`runtime/harnesses/__init__.py:36`, `:152`에서 덮어써짐) — 아직 삭제되지 않음.
- **`harness_catalog()` (`harness_plugins.py:899`)는 네이티브 에이전트 행을 내보내지 않음** — 하네스당 `{id, label, capabilities?, setup_steps?}`만 있으며 `agent_name` / `wrapper_label` / 아이콘이 없음. 웹은 여전히 100% 리터럴임.

약 **12개의 Python + 6개의 TS 파일에 걸친 60개 이상의 하드코딩된 중복 지점**과 다섯 개의 디스패치 허브가 남아 있습니다.

### Phase 1 — 내부 제공자 이음새 (코어 전용)

빌트인은 코어에 계속 머물지만 범용 이음새를 통해 라우팅됩니다. 여기서 모든 PR의 테스트 기준은 **"모든 네이티브 하네스가 변경 전후로 동일하게 동작한다"**입니다 — 분할된 네이티브 테스트 스위트(#3149)와 네이티브 e2e 스킬을 활용하십시오. 검증기는 Phase 1 전반에 걸쳐 커뮤니티 네이티브 메타데이터를 계속 거부합니다.

| PR | 범위 | 주요 파일 | 선행 조건 | 위험도 | 예상치 |
|---|---|---|---|---|---|
| **1.1 제공자 모델 + 리졸버** | `NativeHarnessProvider`(임포트 경로 문자열), `native_providers` 필드 + 접근자, `omnigent/native_dispatch.py`(지연 `importlib` 리졸버, 경로별 캐싱)를 추가. 기존 `omnigent.<x>_native` 함수를 가리키는 11개의 빌트인 제공자를 채움. 순수 추가 작업 — 아직 어떤 허브도 재연결하지 않음. | `harness_plugins.py`, 새 `native_dispatch.py` | — | 낮음 | 1–2일 |
| **1.2 시그니처 정규화** | `run_<x>_native`에 통일된 `extra_args` 표기를 부여하고 하위 호환 `<x>_args` 별칭을 둠(CLAUDE.md에 따른 한 릴리스 지원 중단 — 목표 릴리스 명시). 4개의 특수 kwarg 하네스(claude/codex/antigravity/opencode)를 위한 `**extra` 프로토콜 결정. | 11개 `omnigent/<x>_native.py`, `native_dispatch.py` | 1.1 | 낮음–중간 (기계적 ×11) | 2–3일 |
| **1.3 재개 허브** | `resume_dispatch._dispatch_wrapper`(10개 분기)와 6개의 `chat.py` `_run_<x>_native_resume_redirect` 헬퍼를 하나의 `resolve(provider.run_native)(...)` 경로로 통합. 리다이렉트 헬퍼를 삭제하고 10-vs-6 커버리지 격차를 정상화함. | `resume_dispatch.py`, `chat.py` | 1.1, 1.2 | 중간 | 2일 |
| **1.4 CLI 하위 명령** | `cli_native.py`의 수작업 작성된 11개 `@cli.command` 함수를 `native_agents()` 순회 루프로 대체해 각각 하나의 Click 명령을 등록; `_reject_native_on_windows`를 레지스트리 기반 가드로 만듦. 난점: 명령별 옵션(`--model`, `--command`)은 제공자/행 메타데이터에서 가져와야 함. | `cli_native.py`, `cli.py` | 1.1, 1.2 | 중간 | 2–3일 |
| **1.5a 러너 spawn-env** | spawn-env 디스패치 — **두 개의** 거의 동일한 11개 분기 블록(`app.py` ~2720 및 ~6236) — 을 통일된 `build_spawn_env(session_id, *, server_client, labels)` 제공자 훅 뒤로 통합. 해당 단일 시그니처 뒤에 세 가지 형태(기본 / 레이블 기반 bridge-id / hermes 정책 훅 쓰기)를 흡수함. 독립적이며 중복을 제거함. 러너의 범위가 한정된 첫 측정 작업. | `runner/app.py`, 11개 `<x>_native_bridge.py` | 1.1, 1.2 | 중간 | 2–3일 |
| **1.5b 러너 실행(launch)** | 진원지. 실행 분기들(`app.py` ~2841–3316 + ~6095의 elif 체인)은 시그니처를 공유하지 **않음** — `_auto_create_<x>_terminal`은 11개의 서로 다른 시그니처를 가짐(공통 매개변수 3개; claude는 추가 9개). `NativeLaunchContext` dataclass를 통일된 `provider.auto_create_terminal(ctx)` 어댑터에 전달해 통일하고, 비균일 분기(claude transfer-inbound + rebuild-on-switch, codex needs-terminal 검사, antigravity host-spawn + transfer, opencode 턴 경로 ~6329에서의 콜드 부트 terminal-ensure)를 위한 명시적 `pre_launch` 훅을 둠. **`_supervise_*_bridges`의 forward-cursor / double-post 불변식을 정확히 보존할 것.** | `runner/app.py`, `runner/native/orchestration.py` | 1.5a | **높음** | 4–6일 |
| **1.5c 러너 터미널 라우트** | `terminal/attach` `ensure_native_terminal` 디스패치(`app.py` ~7462–7908)를 통합. 11개 중 9개는 균일한 check→create→return; codex + antigravity는 소유권 검사 + 응답 래핑 훅(`_is_runner_owned_*`, `_codex_ensure_response_with_policy_notice`)이 필요함. 1.5b의 컨텍스트 객체를 재사용함. | `runner/app.py` | 1.5b | 중간 | 2일 |
| **1.6 러너 interrupt/stop** | 제공자를 통해 interrupt/stop을 라우팅; 모든 네이티브가 두 경로를 모두 가지도록 9-interrupt / 7-stop 커버리지 격차를 메움. **초기 범위 설정과 달리 순수 추가가 아님:** 모든 핸들러가 앱 범위 상태(`server_client`, `resource_registry`, `_publish_event`, `_AUTO_FORWARDER_TASKS` / `_session_*` 모듈 dict)에 대한 클로저이므로, 모듈 수준 제공자 함수로 추출하려면 단순 이동이 아니라 의존성 주입 컨텍스트로 이를 전달해야 함. | `runner/app.py`, `runner/native/orchestration.py` | 1.5b | 중간–높음 | 3–4일 |
| **1.7 시딩 루프** | `server/app.py`의 26개 `_ensure_default_<x>_agent` / `_build_<x>_native_bundle` 접점을 `provider.materialize_agent_spec`을 통해 구체화하는 루프로 대체. **재배포 시 시딩된 에이전트가 고아 상태가 되지 않도록 `builtin_agent_id` 출력이 바이트 단위로 동일하게 유지되어야 함** — 테스트로 이를 고정할 것. | `server/app.py`, `db/utils.py` | 1.1 | 중간 | 2–3일 |
| **1.8 열거형 파생** | `HarnessCapabilities`에 `fork_history: Literal["none","rebuild","preamble"]` 축을 추가; §5의 frozenset/dict들을 `native_agents()` / 기능에서 파생(8개 파일, ~35개 집합); 죽은 `_HARNESS_MODULES` 리터럴 삭제. 또한 하네스 벤치의 도구 호출 프로브가 하드코딩된 `_NATIVE_TOOL_PROVOCATION` 테이블 대신 기능에서 구동될 수 있도록 선택적 `shell_tool_name` / `shell_tool_prompt` 필드를 추가(아래 "하네스 벤치 호환성" 참조). | `harness_capabilities.py`, `_omnigent_compat.py`, `harness_readiness.py`, `harness_install.py`, `model_override.py`, `model_catalog.py`, `_sessions/common.py`, `resource_registry.py`, `runtime/harnesses/__init__.py`, `tests/harness_bench/native_tui_driver.py`, `tests/test_harness_capabilities.py` | 1.1 | 중간 | 2–3일 |

1.1 + 1.2가 병합되면, PR 1.3, 1.4, 1.7, 1.8은 대부분 서로 겹치지 않는 허브를 건드리므로 병렬로 진행할 수 있습니다. 러너 하위 스택(1.5a → 1.5b → 1.5c → 1.6)은 각 단계가 이전 단계의 컨텍스트 객체를 재사용하므로 직렬이며 크리티컬 패스입니다.
**Phase 1 소계 (추정치): ~20–29 엔지니어-일.** **실제 결과: 10개 PR 모두 병합됨(1.4는 범위에서 제외됨, 1.5b는 i/ii로 분할됨); 아래의 구현 진행 원장(ledger)과 보정(Calibration)의 Phase 1 회고를 참조하십시오.**

### Phase 2 — 커뮤니티 패키지에 개방

Phase 1에서 모든 빌트인이 이음새를 *통해* 실행된 이후에만 시작합니다.

| PR | 범위 | 주요 파일 | 선행 조건 | 위험도 | 예상치 |
|---|---|---|---|---|---|
| **2.1 검증기 전환** | `_validate_community_contribution`의 무조건 거부를 긍정적 검증으로 대체: 모든 `native_agent.key`는 일치하는 `native_provider.key`를 가짐; 제공자 임포트 경로는 `COMMUNITY_MODULE_PREFIX`로 시작함; 정체성 값은 충돌하지 않음(`_native_agent_identity_values`가 이미 이를 검사함); `run_native` + `auto_create_terminal`은 비어 있지 않음. | `harness_plugins.py` | 1.1 | 낮음–중간 | 1일 |
| **2.2 `/v1/harnesses` 네이티브 행** | 웹이 서버 진실 공급원을 갖도록 `harness_catalog()`를 확장하여 네이티브 에이전트 행 + 기능(`agent_name`, `wrapper_label`, `fork_history`, 아이콘/레이블 필드)을 내보냄. | `harness_plugins.py`, `server/routes/harnesses.py` | 1.8 | 낮음 | 2일 |
| **2.3 웹을 엔드포인트 기반으로 전환** | `nativeCodingAgents.ts` 리터럴 + `HARNESS_ALIASES`, `forkHarness.ts` 집합(`NATIVE_REBUILD_HARNESSES` / `PREAMBLE_FORK_HARNESSES`는 이제 `fork_history`에서 옴), `iconForAgent` 아이콘 switch, `sessionStop.ts` / `sessionCapabilities.ts` / `codexPlanMode.ts`의 래퍼 레이블 리터럴을 삭제 — 모두 `/v1/harnesses`로 구동됨. CLAUDE.md에 따라 **데모(스크린샷/녹화)** 필요; 2.3a 포크/기능 데이터 배관과 2.3b 아이콘/레이블 렌더링으로 분할될 가능성이 높음. | `web/src/lib/*`, `web/src/components/agentIcon.ts` | 2.2 | 중간–높음 (가장 큰 FE) | 4–6일 |
| **2.4 문서 + 예제 플러그인** | `designs/harness-plugin-interface.md` § "Native TUI Harnesses"를 네이티브 체크리스트로 확장하고, 계약을 종단 간으로 입증하는 예제 네이티브 플러그인(`examples/` 또는 형제 `omnigent-foo-native`)을 제공. **수락 기준: 예제 플러그인이 벤치 가능할 것** — `python -m tests.harness_bench --harness <plugin> --live`가 통과(선택 + native-tui 드라이버 + 프로비저닝)하는 것이 계약이 유효함을 보여주는 정직한 종단 간 증명임. | `designs/harness-plugin-interface.md`, `examples/` | 2.1, 2.2 | 낮음–중간 | 2–3일 |

**Phase 2 소계: ~9–12 엔지니어-일.**

### 하네스 벤치 호환성

이 리팩터링 이후 커뮤니티가 기여한 네이티브 플러그인으로 하네스 벤치(`tests/harness_bench/`, `designs/harness-capabilities-bench-seam.md` 기준)가 동작할까요? **대부분 예, 별도의 벤치 마이그레이션 PR 없이 동작합니다 — 벤치의 선택/드라이버 계층은 이미 레지스트리 기반입니다.** 현재 트리를 대상으로 검증된 내용:

- **선택은 이미 레지스트리 기반입니다.** `manifest.py`는 4개의 P0 SDK 프로브로부터 `OFFICIAL_PROFILES`를 시딩한 다음, `harness_capabilities()`를 순회하며 `integration_mode is NATIVE_TUI`인 모든 하네스(`_native_tui_harnesses()`)를 추가해 `_native_profile()`을 통해 네이티브별 `BenchProfile`을 자동 생성합니다. 커뮤니티 하네스 또한 `_registry_profile()`(`harness_modules()` / `harness_capabilities()`)을 통해 해석되며, CLI는 `module:attr` `BenchProfile` 참조를 수락합니다. 따라서 `native_agents` + `NATIVE_TUI` 기능을 선언하는 플러그인은 **벤치 수정 없이 열거되고 프로필을 얻습니다**.
- **드라이버는 이미 범용적입니다.** `transport.py`의 `driver_registry()`는 전송/통합 모드를 키로 사용합니다. 네이티브 프로필은 자동으로 `NativeTuiDriver`를 선택하며, 이는 실제 서버 + 러너를 생성하고 세션 API를 통해 벤더 TUI를 구동합니다. 드라이버 경로에는 `if harness == "x"`가 없습니다.
- **격차 1 — 프로비저닝은 레지스트리 기반 시딩을 필요로 하며, 이것이 바로 PR 1.7입니다.** 네이티브 드라이버는 사전 시딩된 `<harness>-ui` 에이전트(`native_tui_driver.py` → `_agent_id(vendor.agent_name)`)에 대해 세션을 프로비저닝합니다. 오늘날 해당 에이전트는 `server/app.py`가 시딩을 하드코딩하고 있기 때문에만 존재하므로, 커뮤니티 플러그인의 에이전트는 서버에 없어 프로비저닝 단계에서 실행이 실패합니다. **PR 1.7(레지스트리 기반 시딩 루프)이 이를 추가 비용 없이 해결합니다** — 별도의 벤치 작업 불필요.
- **격차 2 — 도구 호출 프로브 메타데이터, PR 1.8에 통합됨.** 도구/MCP 프로브는 하드코딩된 `_NATIVE_TOOL_PROVOCATION` 테이블(벤더별 "이 셸 도구를 실행하라" 프롬프트)을 읽습니다. 플러그인은 이를 제공할 수 없으므로 해당 프로브들은 *건너뜁니다*(NOT_APPLICABLE — 치명적이지 않음; basic-turn / streaming / interrupt / reasoning 프로브는 여전히 실행됨). **1.8**에서 추가되는 `shell_tool_name` / `shell_tool_prompt` 기능 필드를 통해 벤치가 대신 레지스트리에서 이를 읽을 수 있게 됩니다.

요약: **새로운 단계나 독립적인 벤치 마이그레이션 PR이 필요 없습니다.** 완전한 프로비저닝은 1.7에서 자연스럽게 해결되고, 도구 호출 프로브는 작은 1.8 필드를 통해 플러그인으로 구동 가능해지며, 2.4의 예제 플러그인은 `--live` 벤치 실행을 수락 기준으로 삼습니다.

### 공수(Effort) 요약

- **Phase 1** (내부 이음새): **완료됨.** 10개 PR에 걸쳐 ~20–29 엔지니어-일로 추정됨; 실제로는 집중 스택으로 4역일(calendar days, 07-28 → 07-31) 동안 10개 PR로 병합되어 출시됨(1.4는 범위에서 제외, 1.5b는 i/ii로 분할). 보정(Calibration)의 Phase 1 회고 참조.
- **Phase 2** (커뮤니티 + 웹): 4개 PR에 걸쳐 ~9–12 엔지니어-일 — **남은 작업.** 2.1(검증기 전환)은 1.1에만 의존하므로 즉시 시작할 수 있음; 2.2는 1.8의 기능 카탈로그(병합됨)에 의존; 2.3(웹)은 가장 큰 FE 작업이자 새로운 위험 중심; 2.4는 예제 플러그인 + 문서를 제공.
- **남은 크리티컬 패스: 2.1 → 2.2 → 2.3(웹), 그리고 2.4 병행.** 원래의 위험 중심이었던 러너 하위 스택은 불변식 회귀 없이 지나갔습니다.

### 보정(Calibration) — Phase 1 회고 (2026-07-31 업데이트, Phase 1 전체 병합 완료)

출시된 원장에 근거한 추정치 대비 실제 결과:

- **추정치: 10개 PR에 걸쳐 ~20–29 엔지니어-일. 실제: 4역일(07-28 → 07-31) 만에 10개 PR 병합.** 엔지니어-일 추정치는 일반적인 리뷰 지연 시간이 있는 가운데 다른 업무와 병행하여 작업이 진행된다고 가정한 것이었고, 집중 스택으로 실행하자 크게 압축되었습니다. 추정의 *형태*는 들어맞았으나(상대적 크기 산정은 정확함), 달력 기간 프레이밍(~2.5–3.5개월)은 전담 추진 앞에서 유효하지 않았습니다.
- **추가적/기계적 PR이 추정치보다 적게 걸림 — 확인됨.** 1.1, 1.3, 1.5a는 빠르게 병합되었고, 1.1은 미리 구축된 `load_object` 리졸버를 활용했습니다. "1.4, 2.1, 2.4 역시 적게 들 것"이라는 예측은 2.x에 대해서는 아직 검증되지 않았습니다(1.4는 범위에서 제외됨).
- **실제 비용은 이음새 자체가 아니라 테스트 형태 변경(churn) + 리뷰에서 포착된 동작 버그였음.** 모든 실질적인 PR의 시간은 기계적 통합이 아니라 정확한 호출 형태를 고정하는 테스트와 리뷰에서 포착된 동작 보존 결함에 쓰였습니다:
  - 1.2는 **커밋 경계 결함**(해당 프로덕션 코드가 필요로 하던 테스트 수정이 1.3에 커밋됨)을 포함해 출시되었고 — 1.2가 스택형/격리형으로 열렸기 때문에만 드러났습니다.
  - 1.5b-ii의 첫 번째 컷에는 **claude force-recreate/transfer-inbound 순서 버그**(inbound 검사 전에 단락됨)가 있었고 — 리뷰에서 포착되어 전용 테스트와 함께 수정되었습니다.
  - 1.7은 빌트인 에이전트 이름 상수를 제거해 테스트가 매직 스트링 리터럴로 떨어지게 했고, 리뷰 후 공유 공개 블록으로 복원했습니다. 또한 첫 번째 스위프에서 opencode e2e를 놓쳤습니다(후속 PR #3656).
  - 1.8의 첫 번째 파생 로직은 정본 전용 fork-history ID만 사용하여 **역순 `native-*` 표기 게이팅을 퇴행(regress)시켰으며**(`native-claude` 등은 정본화되지 않음) — 광범위한 실행 중 기존 테스트에 의해 포착되어 두 표기법 모두를 내보내도록 수정되었습니다.
- **러너는 올바르게 범위가 재조정되었고, 분할이 효과를 발휘함.** (추측이 아니라) 코드를 읽은 결과 1.5 → 1.5a/b/c 및 1.5b → 1.5b-i/ii 분할로 이어졌고, 8개의 균일한 실행 분기를 3개의 특수 분기로부터 격리했습니다. 1.6의 DI 추출(`CodexGoalRunner`를 본뜬 `NativeInterruptRunner`)은 interrupt/stop이 단순 이동이 아니라 의존성 주입 컨텍스트를 필요로 한다는 예측과 일치했습니다. `_supervise_*_bridges` 불변식은 아무런 사고 없이 보존되었습니다.
- **반복적인 운영 마찰(코드 문제가 아님):** 로컬 `uv` 셸 래퍼가 모든 `uv run`마다 `uv.lock` 레지스트리 URL을 내부 프록시로 재작성함 — 매 커밋마다 `command uv run --no-sync` + `git restore uv.lock`으로 방어함. 또한 일련의 **전체 스위트 전용 테스트 실패**(공유 모델 카탈로그 캐시가 `test_sessions_snapshot`을 오염시킴; 로컬에 설치된 `qwen-openclaw-test` 플러그인)가 깨끗한 `main`에서도 재현되고 단독 실행 시에는 통과함 — 회귀가 아닌 환경적 요인이지만 매 PR마다 검증 시간을 소모시켰음.
- **Phase 2를 위한 교훈:** 추정치 대 실제 격차는 크기 산정 오류가 아니라 거의 전적으로 달력 기간 대 공수 프레이밍 차이였습니다. PR 크기 산정은 같은 방식으로 유지하되, 집중 스택에 대해 달력 개월 수를 예측하는 것은 중단하십시오.

### 구현 진행 상황

실제로 출시된 항목의 원장 — 위의 계획 표는 안정적인 목표로 유지됩니다. **Phase 1이 완료되었습니다: 2026-07-28 → 07-31 동안 10개 PR이 병합됨.** 1.4(CLI)는 실행 중 범위에서 제외되었으며(아래 참고); 1.5는 러너 탐색 결과 실행 분기들이 시그니처를 공유하지 않음이 드러난 후 1.5a/b/c 및 1.5b-i/ii로 분할되었습니다.

| PR | 상태 | 링크 | 병합일 |
|---|---|---|---|
| 1.1 제공자 모델 + 리졸버 | 병합됨(landed) | #3239 | 07-28 |
| 1.2 시그니처 정규화 | 병합됨(landed) | #3244 | 07-29 |
| 1.3 재개 허브 | 병합됨(landed) | #3314 | 07-29 |
| 1.4 CLI 하위 명령 | **범위 제외(descoped)** | — | — |
| 1.5a 러너 spawn-env | 병합됨(landed) | #3495 | 07-29 |
| 1.5b-i 러너 실행 (스캐폴딩 + 8개 균일 분기) | 병합됨(landed) | #3500 | 07-29 |
| 1.5b-ii 러너 실행 (3개 특수 분기 + 턴 경로 opencode) | 병합됨(landed) | #3501 | 07-30 |
| 1.5c 러너 terminal-ensure (attach 경로) | 병합됨(landed) | #3543 | 07-30 |
| 1.6 러너 interrupt/stop (마이그레이션; 격차 메우기는 유예됨) | 병합됨(landed) | #3568 | 07-31 |
| 1.7 서버 시딩 루프 | 병합됨(landed) | #3599 | 07-31 |
| 1.7 후속: 공유 에이전트 이름 상수로 opencode e2e 전환 | 병합됨(landed) | #3656 | 07-31 |
| 1.8 열거형 파생 + fork_history/shell-tool 기능 축 | 병합됨(landed) | #3648 | 07-31 |

**1.4 범위 제외.** CLI 하위 명령 통합(`cli_native.py` → `native_agents()` 순회 루프)은 네이티브 하네스를 커뮤니티 플러그형으로 만드는 것과 직교합니다: 수작업으로 작성된 11개의 `@cli.command` 함수는 이음새가 소유해야 하는 디스패치 허브가 아니라 *지역적인* 가독성 개선일 뿐이며, Phase 2의 어떤 것도 여기에 의존하지 않습니다. 그 자체를 위해 실행하기보다 선택적 정리 작업으로 유예했습니다. `_reject_native_on_windows`가 명령별로 남는 점은 위험 요소 아래에 기록되어 있습니다.

**의도된 대로 반영된 두 가지 동작 보존 차이(delta)를 기록을 위해 여기에 명시합니다:** (1) 1.5b/c 러너 통합에서 qwen-native 오류 레이블이 소문자 `"qwen"` → `"Qwen Code"`(에이전트의 `display_name`)로 변경됨 — 외관상 변경; (2) antigravity attach 경로가 이제 MCP 코멘트 릴레이를 시작함(공유 실행 컨텍스트가 모든 하네스에 대해 이를 연결함) — 빌더가 이미 가드하고 있는 무해한 상위 집합. 둘 다 테스트로 고정되었으며 각 PR에서 드러났습니다.

## 위험 요소 및 미결 질문

- **러너 추출이 위험의 중심.** `_supervise_*_bridges` 미러들은 미묘한 forward-cursor / 재시작 / 이중 게시(double-post) 불변식을 보유하고 있습니다(현재 `runner/native/orchestration.py`에 있는 `_AUTO_FORWARDER_TASKS` 트랜스크립트 포워더 레지스트리 참조). Phase 0의 이동(#3148)은 분할된 네이티브 테스트 스위트(#3149)로 검증되어 이러한 동작을 보존했으므로, 남은 위험은 이 미러들에 도달하는 디스패치가 재작성되는 Phase 1로 이동합니다. 기존 네이티브 e2e 스킬(`claude-native-ui:build-omnigent`, `pi-native-e2e-dev` 등)을 활용하십시오.
- **시그니처 통일성 — 비균일함이 확인됨 (러너 탐색 결과).** `run_<x>_native` *런처*는 깔끔하게 정규화되었습니다(1.2). *러너* 빌더는 그렇지 않았습니다: `_auto_create_<x>_terminal`은 11개의 서로 다른 시그니처를 가지며(공통 매개변수 3개; claude는 9개의 추가 매개변수 — `bundle_dir`, `skills_filter`, `auth_token_factory`, `resolve_launch_config`, … — 를 전달), 실행 분기들은 줄일 수 없는 하네스별 사전 호출 작업(claude transfer/rebuild, codex/antigravity needs+transfer 검사, opencode 턴 경로 콜드 부트)을 수행합니다. 따라서 이음새는 단일 균일 위치 인자 호출이 아니라, 명시적 `pre_launch` 훅을 갖춘 통일된 `provider.auto_create_terminal(ctx)` 어댑터에 `NativeLaunchContext` dataclass를 전달합니다. interrupt/stop 핸들러는 앱 범위 상태를 클로저로 잡으므로 단순 추출이 아니라 DI 컨텍스트가 필요합니다. 이것이 1.5가 1.5a/b/c가 되고 1.6이 상향 재조정된 이유입니다.
- **Windows.** 기여된 네이티브에 대해서도 `_reject_native_on_windows`가 계속 작동해야 합니다 — 명령별이 아니라 레지스트리 기반 가드로 만드십시오.
- **임포트 위생.** 제공자는 *문자열*만 보유합니다. 리졸버만이 디스패치 시점에 하네스 모듈을 임포트하는 유일한 곳이어야 하며 — 이를 통해 `harness-plugin-interface.md`의 플러그인 임포트 규칙을 보존합니다.
- **기능 축 범위.** §5 집합 중 어느 것이 진정으로 동작 기능(`HarnessCapabilities`에 속함)인지 대 순수 정체성(행에서 파생)인지는 집합별 결정이 필요합니다. fork-history가 가장 명확한 기능 후보입니다.

## 결론

**Phase 1이 완료되었습니다 (2026-07-31).** 이제 모든 빌트인 네이티브 하네스가 `NativeHarnessProvider` 이음새를 *통해* 실행됩니다: launch, terminal-route, interrupt/stop, spawn-env, resume, 빌트인 시딩, 기능 파생 열거형이 모두 레지스트리 기반이며, 1.4(CLI)는 선택적 정리로 범위에서 제외되었습니다. 원래 위험 중심이었던 러너 하위 스택은 `_supervise_*_bridges`의 forward-cursor / double-post 불변식을 손상 없이 유지하고 두 가지 의도된, 테스트로 고정된 차이(qwen 오류 레이블, antigravity 릴레이) 외에 동작 회귀 없이 병합되었습니다.

**남은 작업은 실제 결실인 Phase 2입니다:** 네이티브 기여분을 수락하도록 `_validate_community_contribution`을 전환하고(2.1), `/v1/harnesses`에 네이티브 행 + 기능을 노출하며(2.2), `web/src/lib` 리터럴 대신 해당 엔드포인트로 웹을 구동하고(2.3, 가장 큰 프론트엔드 작업이자 새로운 위험 중심), 벤치 가능한 예제 네이티브 플러그인 + 문서를 제공합니다(2.4). 2.1은 차단 요소가 없어 지금 시작할 수 있고, 2.2는 1.8의 카탈로그(병합됨)가 필요합니다. Phase 1에서 얻은 추정치 대 실제 교훈: 크기 산정은 맞았고 달력 개월 프레이밍이 틀렸습니다 — Phase 2 PR들도 같은 방식으로 크기를 산정하되 집중 스택에 대해 개월 수를 예측하지 마십시오.
