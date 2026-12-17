# Agent YAML 사양

Omnigent는 단일 YAML 파일만으로 에이전트를 실행할 수 있습니다:

```bash
omnigent run path/to/agent.yaml
```

이 파일을 사용해 하네스/모델을 선택하고, 에이전트가 소유한 시스템 지침을 작성하며, 에이전트가 사용할 수 있는 도구, 서브에이전트, OS 접근 권한 및 정책을 선언합니다.

## 최소 에이전트

```yaml
name: hello_agent
prompt: |
  You are a concise assistant. Answer directly and ask a follow-up question when
  the request is ambiguous.

executor:
  harness: claude-sdk
  model: databricks-claude-sonnet-4-6
  auth:
    type: databricks
    profile: oss
```

`prompt`는 `instructions: AGENTS.md`로 대체할 수도 있습니다. 상대 경로는 YAML 파일이 위치한 디렉터리 기준으로 해석됩니다.

이러한 필드는 시스템 프롬프트 중 이식 가능하며 에이전트 작성자가 소유한 부분을 정의합니다. Omnigent는 런타임에 에이전트 지침 및 요청별 지침 뒤에 프레임워크 소유의 생명주기 또는 메타데이터 지침을 추가할 수 있으며, 이러한 추가 내용은 에이전트 YAML의 일부가 아닙니다.

## 주요 최상위 필드

| 필드 | 필수 여부 | 용도 |
| --- | --- | --- |
| `name` | 권장 | 세션과 로그에 표시되는 안정적인 식별자. |
| `prompt` | 일반적 | 인라인 에이전트 소유 시스템 지침. |
| `instructions` | 선택 | 인라인 지침 또는 지침 파일 경로. 설정된 경우 `prompt`보다 우선함. |
| `executor` | 권장 | 하네스, 모델 및 인증 설정. |
| `tools` | 선택 | MCP 도구, Python 함수 도구, 서브에이전트, 핸드오프 또는 상속된 도구. |
| `policies` | 선택 | 요청, 응답, 도구 호출 또는 도구 결과를 검사하는 가드레일. |
| `params` | 선택 | 도구/스킬에서 사용할 수 있는 타입 지정 사용자 매개변수. |
| `os_env` | 선택 | 파일 읽기, 쓰기, 편집 및 셸 명령과 같은 로컬 OS 도구를 활성화함. |
| `terminals` | 선택 | 에이전트가 실행할 수 있는 이름 지정 대화형 터미널 환경. |
| `async` | 선택 | 비동기 작업 도구를 노출할지 여부. 기본값은 `true`. |
| `cancellable` | 선택 | 세션을 취소할 수 있는지 여부. 기본값은 `true`. |
| `timers` | 선택 | 타이머 도구를 노출할지 여부. 기본값은 `true`; 끄려면 `false`로 설정. |
| `tool_groups` | 선택 | 에이전트가 사용할 수 없는 프레임워크 소유 도구 그룹을 제외(opt out)함. 모든 그룹의 기본값은 `true`. |

## Executor

```yaml
executor:
  harness: claude-sdk        # see the harness id list below
  model: databricks-claude-opus-4-7
  reasoning_effort: high     # optional spec default: low | medium | high | xhigh (harness-dependent)
  auth:
    type: databricks
    profile: oss             # Databricks profile for model routing
```

정규 `executor.harness` ID 목록:

| 계열 | 헤드리스 / SDK | 네이티브 TUI |
|---|---|---|
| Claude Code | `claude-sdk` | `claude-native` |
| Codex | `codex` | `codex-native` |
| Cursor | `cursor` | `cursor-native` |
| OpenCode | — | `opencode-native` |
| Goose | `goose` | `goose-native` |
| Kiro | — | `kiro-native` |
| Antigravity | `antigravity` | `antigravity-native` |
| GitHub Copilot | `copilot` | — |
| Devin | — | `devin-native` |
| Qwen Code | `qwen` | `qwen-native` |
| Kimi Code | `kimi` | `kimi-native` |
| Hermes | `hermes` | `hermes-native` |
| Pi | `pi` | `pi-native` |
| Grok Build | `grok` | — |
| Jcode | `jcode` | — |
| OpenAI | `openai-agents`, `open-responses` | — |
| 커스텀 ACP 에이전트 | `acp:<slug>` | — |

`claude`, `opencode`, `devin`, `agy`, `github-copilot`, `kimi-code`, `qwen-code`, `grok-build` 및 `native-goose`와 같은 별칭(alias)도 위 ID로 해석됩니다.

Databricks 프로필은 `executor.auth` 아래에 설정하십시오. 이전의 최상위 `executor.profile` 축약 표기는 레거시이므로 새 사양에서는 사용하지 않아야 합니다.

`executor.reasoning_effort`는 에이전트의 기본 추론 강도(reasoning effort)를 설정합니다. 이는 메인 세션과 자체 디스패치별 강도를 전달하지 않는 모든 서브에이전트 디스패치에 적용되며, 시작 시 하네스의 강도 어휘 목록을 기준으로 검증됩니다. 이전의 `llm.reasoning_effort`도 하위 호환 별칭으로 여전히 허용되며(파싱 시 `executor.reasoning_effort`로 승격됨), 둘 다 설정된 경우 `executor.reasoning_effort`가 우선합니다.

`cursor` 하네스(Cursor의 `cursor-agent`)는 예외입니다. 이는 Cursor 자체 백엔드와만 통신하며 커스텀 API 기본 URL(base-URL)이 없으므로 Databricks 게이트웨이 / `auth.type: databricks`가 적용되지 않습니다. `CURSOR_API_KEY`(또는 사전 실행한 `cursor-agent login`)로 인증하고, 선택적으로 `auth: {type: api_key, api_key: ${CURSOR_API_KEY}}`로 고정하며, `databricks-*` ID 대신 Cursor 모델 ID(예: `auto`, `gpt-5`)를 선택하십시오.

`kiro-native` 하네스는 `omnigent kiro`가 사용하는 네이티브 Kiro CLI 터미널 경로입니다. `PATH`에 `kiro-cli`가 있어야 하며 Kiro 자체 로그인/인증이 필요합니다. Databricks, OpenAI 또는 Anthropic 공급자 자격 증명을 사용하지 않습니다. 일반 `harness: kiro`는 범용 Omnigent 하네스 ID가 아닙니다. Kiro의 TUI가 여전히 권위 있는 승인 화면이며, 지원되는 일회성 도구 승인은 Chat 카드로 미러링될 수도 있지만 영구 신뢰 선택은 명시적인 Kiro TUI/플래그 작업으로 남습니다. `kiro-native-elicitation.md`를 참조하십시오.

### Antigravity (Gemini)

`harness: antigravity`는 Google의 [Antigravity SDK](https://pypi.org/project/google-antigravity/)(`pip install "omnigent[antigravity]"`)를 통해 에이전트를 실행합니다. 기본값은 **Gemini 3.5 Flash**이며 Claude / GPT-OSS도 구동할 수 있습니다. Antigravity / Gemini API 키 또는 Vertex AI(`project` / `location`)로 인증하십시오. 이 SDK는 Gemini 네이티브이므로 OpenAI 호환 게이트웨이 / Databricks 경로가 없습니다.

네이티브 `omni agy` CLI에 대해서는 `omni setup`을 통해 구성된 네이티브 Gemini 게이트웨이 및 Databricks 프로필을 다루는 별도의 [네이티브 agy 게이트웨이 가이드](native-agy-gateways.md)를 참조하십시오.

```yaml
executor:
  harness: antigravity         # aliases: agy, google-antigravity (native: antigravity-native, agy-native)
  model: gemini-3.5-flash
  auth:
    type: api_key
    api_key: ${GEMINI_API_KEY}     # or ANTIGRAVITY_API_KEY
```

### Codex 도구 스위치

`harness: codex`를 사용할 때 `web_search: false`는 Codex의 내장 웹 검색을 끄고 `disable_native_tools: true`는 네이티브 셸 도구를 끄므로, 셸 명령이 Omnigent 도구와 정책을 사용하게 됩니다. `config.yaml`을 사용하는 디렉터리 번들의 경우 `executor.config`에 배치하십시오:

```yaml
spec_version: 1
name: codex-worker
executor:
  type: omnigent
  config:
    harness: codex
    web_search: false
    disable_native_tools: true
```

이 스위치들은 YAML 불리언 값을 받습니다. 어느 스위치든 생략하거나 YAML `null`로 설정하면 미설정 상태로 남아 운영자 제한을 유지합니다. 불리언 설정은 ChatGPT 로그인, API 키 공급자, 브로커 게이트웨이 등 모든 Codex 경로에 적용됩니다. 이 설정은 도구를 제한만 할 뿐입니다: `web_search: true` 및 `disable_native_tools: false`는 러너 운영자가 끈 도구를 다시 활성화하지 않습니다. 잠긴 프로필은 여전히 `web_search: false` 및 `disable_native_tools: true`가 필요하며, `broker_gateway`는 `null`을 거부합니다.

일반 경로에서 이러한 제한에 의존하기 전에 러너를 업그레이드하십시오. 구버전 러너는 해당 경로에서 사양의 도구 스위치를 무시합니다.

### Pi 컨텍스트 파일

`harness: pi` 또는 `pi-native`를 사용할 때, Pi는 작업 공간, 그 상위 디렉터리 및 Pi의 전역 에이전트 디렉터리에서 `AGENTS.md` 및 `CLAUDE.md`와 같은 컨텍스트 파일을 자동으로 추가합니다. 일반 `pi`는 에이전트 번들의 루트에서도 컨텍스트를 로드합니다. 특정 에이전트에 대해 이 탐색을 비활성화하려면 `context_files: false`로 설정하십시오:

```yaml
name: focused-agent
executor:
  harness: pi
  context_files: false
prompt: |
  Follow these explicit agent instructions.
```

`config.yaml`을 사용하는 디렉터리 번들의 경우 `executor.config`에 옵션을 배치하십시오:

```yaml
spec_version: 1
name: focused-agent
executor:
  type: omnigent
  config:
    harness: pi
    context_files: false
instructions: AGENTS.md
```

기본값은 `true`이며 값은 YAML 불리언이어야 합니다. 명시적인 `prompt:` 또는 `instructions:` 내용(명시적으로 참조된 `AGENTS.md` 포함)과 Omnigent의 런타임 지침은 여전히 Pi로 전송됩니다. 이 옵션은 Pi의 `--no-context-files` 플래그에 매핑됩니다. 스킬, 확장(extension) 또는 Pi의 별도 `SYSTEM.md` 탐색을 비활성화하지는 않습니다. `pi`와 `pi-native`만 지원합니다.

### Pi 번들 리소스

`harness: pi` 디렉터리 번들은 Pi 고유의 프로젝트 로컬 리소스를 포함할 수 있으며, Pi가 번들이 아닌 세션 작업 공간에서 실행되더라도 세션이 이를 로드합니다:

- `.pi/extensions/<name>/` 디렉터리(또는 최상위 `.pi/extensions/*.ts` / `*.js` 파일)는 `--extension`으로 Pi에 전달됩니다. `package.json`의 `pi.extensions` 항목은 해당 확장 디렉터리 내부의 파일이어야 합니다. 확장은 Pi 프로세스 내부에서 코드로 실행되므로 신뢰하는 확장만 번들에 포함하십시오. 훅 스타일 확장(예: `before_agent_start`)은 완전히 적용되지만, 확장이 등록한 도구는 로드되더라도 모델에 제공되지 않습니다. 세션이 Pi에 Omnigent의 브리지된 도구만 노출하기 때문입니다.
- `skills/<name>/SKILL.md` 및 `.pi/skills/<name>/SKILL.md`는 `--skill`로 전달되며 `skills` 필터를 따릅니다. 두 루트 모두 동일한 이름을 정의한 경우 `skills/`가 우선합니다.
- 번들 루트의 `AGENTS.override.md`, `AGENTS.md` 또는 `CLAUDE.md`(Pi의 순서)는 자동 컨텍스트 파일로서 에이전트의 지침에 추가됩니다. 사양이 이미 그 동일한 파일을 `instructions:`로 채택한 경우 두 번 추가되지 않으며, `context_files: false`는 이를 비활성화합니다. 사양이 이미 에이전트 지침으로 채택한 `AGENTS.md`는 해당 옵션의 영향을 받지 않습니다.

`os_env` 샌드박스 하에서 Pi는 전달받은 `skills/`, `.pi/skills/` 및 `.pi/extensions/` 디렉터리에 대한 읽기 전용 접근 권한을 부여받으므로, 번들 리소스가 샌드박스 내부에서도 로드됩니다. 번들 루트 자체는 노출되지 않습니다.

### Pi 시스템 프롬프트

`harness: pi` 또는 `pi-native`를 사용할 때 `system_prompt_mode`는 Omnigent가 에이전트 지침을 Pi에 전송하는 방식을 제어합니다:

- `append`(기본값)는 Pi의 기본 프롬프트를 유지하고 `--append-system-prompt`를 사용해 에이전트 지침을 추가합니다. 기본 프롬프트는 Pi의 내장 코딩 프롬프트 또는 탐색된 `SYSTEM.md`입니다.
- `replace`는 `--system-prompt`를 사용해 에이전트 지침을 기본 프롬프트로 전송합니다. Pi의 내장 코딩 프롬프트와 탐색된 `SYSTEM.md`는 생략됩니다. 명시적으로 빈 `--append-system-prompt`를 전달하면 `APPEND_SYSTEM.md` 탐색도 방지됩니다.

추가(append) 모드의 네이티브 Pi에서는 작성된 지침이 일반적으로 선택되는 `APPEND_SYSTEM.md`(신뢰된 작업 공간의 `.pi/APPEND_SYSTEM.md`, 또는 폴백으로 활성 Pi 에이전트 디렉터리의 파일) 뒤에 추가됩니다. `--no-approve` / `-na`는 프로젝트 파일을 제외합니다. Pi 버전을 감지할 수 없는 경우 프로젝트 선택에는 명시적 `--approve` / `-a`가 필요하며, 저장되었거나 대화형으로 부여된 신뢰는 추론되지 않습니다. 명시적 네이티브 `--append-system-prompt` 인수는 Pi의 CLI 동작과 일치하도록 추가 입력을 직접 선택하고 이 자동 선택을 비활성화합니다. `context_files: false`는 `APPEND_SYSTEM.md`를 비활성화하지 않습니다. 이를 제외하려면 교체(replacement) 모드나 명시적 추가 인수를 사용하십시오. 일반 Pi SDK 세션은 `APPEND_SYSTEM.md`를 자동으로 로드하는 대신 명시적으로 구성된 지침을 사용합니다.

기본 프롬프트를 교체하고 작업 공간 컨텍스트 탐색을 비활성화하려면:

```yaml
name: support-agent
executor:
  harness: pi
  system_prompt_mode: replace
  context_files: false
prompt: |
  You are a customer-support assistant.
```

디렉터리 번들의 경우 `executor.config.system_prompt_mode`를 설정하십시오:

```yaml
spec_version: 1
name: support-agent
executor:
  type: omnigent
  config:
    harness: pi
    system_prompt_mode: replace
    context_files: false
instructions: AGENTS.md
```

일반 `pi`는 구성된 에이전트/요청/런타임 지침을 전달합니다. 네이티브 Pi는 터미널 시작 시 사양의 해석된 작성 지침을 로드하며, 교체 모드에는 비어 있지 않은 작성 지침이 필요하고 이는 사양 로드 시 검사됩니다. 턴별 런타임 전달은 변경되지 않습니다. 두 모드 모두 명시적인 에이전트 지침을 유지합니다. 교체 모드는 Pi의 기본 도구 요약과 코딩 가이드라인을 제거하지만, 도구 스키마와 실행은 계속 작동합니다. `context_files`는 독립적이며 여전히 기본값이 `true`입니다. 스킬, 작업 디렉터리 푸터 및 확장 훅은 활성 상태로 유지되며, 확장은 최종 프롬프트를 수정할 수 있습니다. 이 설정은 `pi`와 `pi-native`만 지원합니다. 네이티브 설정은 다음 터미널 시작 시 적용되며, 명시적 네이티브 CLI 인수는 계속 사용할 수 있습니다.

### GitHub Copilot

`harness: copilot`은 [GitHub Copilot SDK](https://pypi.org/project/github-copilot-sdk/)(`pip install "omnigent[copilot]"`)를 통해 에이전트를 실행합니다. 이 SDK는 백킹 서버로 구동하는 Copilot CLI를 번들로 포함하므로 별도의 CLI 설치가 필요하지 않습니다. cursor 및 antigravity와 마찬가지로 GitHub의 Copilot 백엔드와만 통신하며 Databricks 게이트웨이 / `auth.type: databricks` 경로가 없습니다. Copilot 접근 권한이 있는 **GitHub 토큰**(즉, "Copilot Requests" 권한이 있는 fine-grained PAT 또는 GitHub CLI(`gh auth token`) / Copilot CLI의 OAuth 토큰)으로 인증하십시오. 해석 순서: 사양의 `auth.api_key` → `omnigent setup`으로 등록된 토큰(`copilot:` 구성 블록) → 환경의 `COPILOT_GITHUB_TOKEN` / `GH_TOKEN` / `GITHUB_TOKEN`. `databricks-*` ID 대신 Copilot 모델 ID(예: `claude-haiku-4.5`, `gpt-5-mini`, 또는 자동 선택 시 생략)를 선택하십시오. 클래식 `ghp_` PAT는 Copilot에서 허용되지 않습니다.

```yaml
executor:
  harness: copilot             # alias: github-copilot
  model: claude-haiku-4.5      # a Copilot model id; omit for auto-select
  auth:
    type: api_key
    api_key: ${GH_TOKEN}       # a GitHub token with Copilot access
```

OpenRouter / 게이트웨이를 통해 라우팅하려면 `~/.omnigent/config.yaml`에 키/게이트웨이 공급자를 선언하고 참조(`auth: {type: provider, name: …}`)하거나, 키와 함께 `auth.base_url`을 OpenAI 호환 엔드포인트로 설정하십시오. Databricks의 경우 `auth: {type: databricks, profile: …}`를 사용하십시오.

### Kimi Code

`harness: kimi`는 Moonshot AI의 [Kimi Code CLI](https://github.com/MoonshotAI/Kimi-Code)를 턴마다 `kimi --print --output-format stream-json`을 통해 헤드리스로 실행합니다. `curl -fsSL https://code.kimi.com/kimi-code/install.sh | bash`로 바이너리를 설치하고 `kimi login`(OAuth 또는 Moonshot API 키)으로 한 번 인증하십시오.

```yaml
executor:
  harness: kimi               # alias: kimi-code
  model: kimi-k2-turbo
```

기본적으로 Kimi는 Moonshot AI 백엔드에 인증하므로 Omnigent는 `executor.auth` 블록을 선언하지 않습니다. 게이트웨이를 통해 라우팅하려면 셸에 `HARNESS_KIMI_GATEWAY_BASE_URL` + `HARNESS_KIMI_GATEWAY_API_KEY`를 설정하거나, `~/.omnigent/config.yaml`에 키/게이트웨이 공급자를 선언하거나, `executor.auth: {type: databricks, profile: …}`를 사용하여 Omnigent가 작업 공간을 해석하도록 하십시오.

`--harness` 및 `--model`과 같은 CLI 플래그는 실행 시 누락된 executor 값을 재정의하거나 제공할 수 있습니다. Databricks 자격 증명은 사양의 `executor.auth` 블록이나 `omnigent setup` 공급자 구성에서 가져오며, 별도의 프로필 플래그는 없습니다.

### OpenCode

`harness: opencode-native`는 `omnigent opencode`가 사용하는 것과 동일한 경로로 대화당 비공개 `opencode serve`에 연결하여 실제 OpenCode TUI를 실행합니다. OpenCode 2.0.x(`npm i -g @opencode/cli@2.0.32`)가 필요합니다. 무료 모델은 로그인이 필요 없으며, 자체 공급자를 추가하려면 `opencode auth login`을 실행하십시오. Omnigent는 OpenCode 자격 증명을 저장하지 않습니다. [OpenCode 하네스 가이드](opencode-native.md)를 참조하십시오.

```yaml
executor:
  harness: opencode-native     # aliases: opencode, native-opencode
  model: anthropic/<model-id>  # optional; OpenCode's provider/model form
```

### Goose

`harness: goose`는 Block의 [Goose](https://github.com/block/goose)를 ACP(`goose acp`)를 통해 헤드리스로 실행합니다. Goose의 턴 도중 도구 승인은 웹 elicitation 카드로 표시됩니다. `harness: goose-native`는 `omnigent goose`가 실행하는 터미널 우선 대응 항목이며, 여기서는 Goose 자체의 TUI 승인이 도구 게이트 역할을 합니다. 둘 다 `goose configure`를 통해 공급자가 구성된 `goose` CLI 1.38 이상(`brew install block-goose-cli`)이 필요하며, Omnigent는 Goose 자격 증명을 저장하지 않습니다.

```yaml
executor:
  harness: goose               # native: goose-native (alias: native-goose)
  model: <model-id>            # optional; forwarded as GOOSE_MODEL
```

`HARNESS_GOOSE_PROVIDER`로 재정의하지 않는 한 공급자는 `goose configure`에서 선택한 대로 유지됩니다.

### Devin

`harness: devin-native`는 `omnigent devin`이 사용하는 것과 동일한 경로로 Devin CLI TUI(Cognition)를 래핑합니다. `curl -fsSL https://cli.devin.ai/install.sh | bash`로 설치하고 `devin auth login`으로 로그인하십시오. Omnigent는 Devin 자격 증명을 저장하지 않습니다. 제거된 `devin-acp` ID도 여전히 여기로 해석됩니다. [Devin 하네스 가이드](devin-native.md)를 참조하십시오.

```yaml
executor:
  harness: devin-native        # aliases: devin, devin-acp, native-devin
```

### Hermes

`harness: hermes`는 턴마다 `hermes chat -q`를 통해 Hermes Agent CLI(Nous Research)를 실행하며 턴 간에 Hermes 자체 세션 저장소를 재개합니다. `harness: hermes-native`는 `omnigent hermes`가 사용하는 터미널 우선 경로입니다. `curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash`로 Hermes 0.17.0 이상을 설치하고 `hermes model`로 공급자를 선택하십시오. Omnigent는 Hermes 자격 증명을 저장하지 않습니다.

```yaml
executor:
  harness: hermes              # native: hermes-native (alias: native-hermes)
  model: <provider>/<model-id> # optional; omit for Hermes' configured default
```

### Grok Build 및 Jcode

`harness: grok`(별칭 `grok-build`) 및 `harness: jcode`는 내장 ACP CLI 하네스입니다. Omnigent는 `acp:<slug>`와 동일한 범용 ACP 래핑을 통해 `grok agent stdio` 또는 `jcode acp`를 구동합니다. 기본적으로 각 CLI는 자체 인증과 모델 선택(`grok login --device-auth`, 또는 `~/.jcode/config.toml`의 공급자)을 소유하므로 `model` 재정의가 거부됩니다. Omnigent의 추론 구성이 `jcode`를 OpenAI 호환 Chat Completions 공급자에 바인딩하면, Omnigent는 대신 세션 전용 비공개 Jcode 구성을 작성하고 `model`을 전달합니다. Jcode에는 Omnigent의 MCP 도구가 제공되지 않습니다. 설치 단계는 README의 *Grok Build and Jcode* 섹션을 참조하십시오.

```yaml
executor:
  harness: grok                # or: jcode
```

## Qwen Code

`harness: qwen`은 [Qwen Code](https://github.com/QwenLM/qwen)(`npm install -g @qwen-code/qwen-code`)를 통해 에이전트를 실행합니다. `qwen` CLI를 ACP 모드(`qwen --acp`)로 구동합니다.

```yaml
executor:
  harness: qwen                # aliases: qwen-code
  model: qwen/qwen-2.5-coder
```

`--harness qwen` 및 `--model <id>`와 같은 CLI 플래그는 누락된 executor 값을 재정의하거나 제공할 수 있습니다.

## 커스텀 ACP 에이전트

`harness: acp:<slug>`는 구성된 모든 Agent Client Protocol 서버 명령을 실행합니다. `~/.omnigent/config.yaml`의 `acp.agents` 아래에 명령을 등록하며, slug는 에이전트 이름에서 파생됩니다.

Goose 및 Qwen 프롬프트를 포함한 모든 ACP `session/prompt`에는 `params._meta["ai.omnigent/inputItemId"]`가 포함됩니다. 이 값은 영속화된 사용자 항목 ID이며, 프롬프트가 도착할 때 `GET /v1/sessions/{id}/items`를 통해 이미 읽을 수 있습니다. 값이 `null`이면 시작 시점의 영속화된 사용자 항목이 없는 합성 프롬프트 또는 도구 복구 프롬프트를 의미합니다. 키가 누락된 경우 구버전 Omnigent임을 나타냅니다.

OpenClaw의 Gateway ACP 브리지도 그러한 서버 중 하나입니다. 이는 세션별 `mcpServers`를 거부하므로, 해당 항목에 대해 Omnigent의 MCP 릴레이를 비활성화하고 OpenClaw가 자체 도구, 라우팅, 메모리 및 채널을 사용하도록 하십시오:

```yaml
acp:
  agents:
    - name: OpenClaw
      command: openclaw acp --url <gateway-url> --token-file <token-file>
      omnigent_mcp: false
```

그런 다음 `omni run --harness acp:openclaw`로 실행하거나 앱에서 `OpenClaw`를 선택하십시오. 레지스트리 가져오기, Gateway 설정 및 호환성 세부 사항은 [OpenClaw 연동 가이드](openclaw.md)를 참조하십시오.

커스텀 ACP 에이전트에 대해 선별된 모델 선택기(picker)를 제공하려면 에이전트 사양에서 이름 지정 공급자를 명시적으로 참조하십시오:

```yaml
executor:
  harness: acp:helper
  auth:
    type: provider
    name: team-gateway
```

`config.yaml`에 있는 해당 공급자의 계열 `models:` 맵에 최소 두 개 이상의 서로 다른 모델 ID를 구성하십시오(예: `models: {default: model-a, fast: model-b}`). 티어(tier) 별칭은 구체적인 ID로 해석됩니다. 공급자 기본값이 선택기의 맨 앞에 오며, 세션 선택으로 구성된 목록에 모델을 추가할 수는 없습니다. 기본값만 있는 맵은 모델 전환을 제한하지 않으며, 무관한 전역 기본 공급자는 커스텀 ACP 에이전트를 변경하지 않습니다. 명시적으로 선택된 공급자는 반드시 성공적으로 해석되어야 하며, 구성 오류가 있더라도 모델 제한이 제거되지는 않습니다.

선별 기능이 활성화된 경우 사양이나 ACP 에이전트 구성에 고정된 모델도 해당 목록에 나타나야 합니다. 목록에 없는 기본값은 유효한 재정의가 선택되었더라도 실행을 차단하며, 선택을 해제하면 승인된 기본값이 복원됩니다.

ACP 명령은 여전히 자체 게이트웨이 URL과 인증을 소유합니다. 이 공급자 참조는 자격 증명이 아니라 모델 선택지만 제공합니다. 서버와 실행 호스트 모두에 일치하는 공급자 정의를 구성하십시오. 명령이 ACP 모델 전환을 지원하는 경우 세션 작성기(composer)에서 모델을 선택하고 턴을 전송하면 라이브 세션을 잃지 않고 ACP를 통해 해당 모델이 적용됩니다. 전환에 실패하면 이전 모델로 프롬프트를 전송하지 않고 턴에서 오류를 보고합니다. 재시도하면 동일한 세션에서 전환을 다시 시도합니다.

실행 호스트에서 `OMNIGENT_ACP_ENV_UNSET`을 쉼표로 구분된 환경 변수 이름 목록으로 설정하면 ACP 명령의 환경에서 해당 변수들이 제거됩니다. 이 설정은 러너를 통해 전파되며 새로 생성되는 명령에 영향을 미칩니다.

## 로컬 OS 접근

로컬 파일/셸 도구가 필요한 에이전트에 대해서만 `os_env`를 선언하십시오.

```yaml
os_env:
  type: caller_process
  cwd: .
  sandbox:
    type: linux_bwrap
    write_paths:
      - .
    allow_network: true
```

`harness: claude-sdk`의 경우 활성 샌드박스는 인라인 스킬 셸 확장(``!`command` ``), 훅 및 플러그인 하위 프로세스를 포함하여 전체 Claude CLI와 그 하위 프로세스를 격리합니다. 시스템에 설치된 CLI와 SDK 번들 CLI 모두 동일한 런처를 사용합니다. 샌드박스 해석 또는 실행 실패 시 시작이 중단되며, `OMNIGENT_CLAUDE_SDK_NO_SANDBOX`로 요청된 샌드박스를 우회할 수 없습니다. 스킬이 셸 명령을 실행할 수 있도록 격리된 CLI 내부에서 Bash를 사용할 수 있습니다. 네이티브 Bash 호출은 Claude의 권한 모드가 도구를 자동으로 승인하더라도 Omnigent `PreToolUse` 정책 게이트를 통과하며, Claude 자체의 권한 규칙도 계속 유효합니다. Claude 자체의 Bash 샌드박스는 이 외부 프로세스 경계와 별개입니다. 격리에는 `linux_bwrap` 또는 `darwin_seatbelt`가 필요합니다. Windows `windows_jobobject`는 파일시스템이나 네트워크 격리 없이 프로세스 격리만 제공하므로 샌드박스된 Claude SDK 실행 및 콜백에서는 거부됩니다. `os_env`를 생략하거나 `sandbox.type: none`을 선택하면 이 경계가 요청되지 않으므로, 스킬, 훅 및 로컬 MCP 명령이 격리 없이 실행될 수 있습니다. Linux에서는 선택적 기본 CLI 래퍼가 설치된 Python 런타임에 변경 가능한 하드 링크 별칭이 있는지 여전히 확인합니다. 무결성 검사에 실패하면 `os_env`가 생략된 경우에도 시작이 중단될 수 있습니다. 이 문제가 발생하면 `uv tool upgrade --reinstall --link-mode copy omnigent`로 `uv tool` 환경을 재설치하십시오. 샌드박스를 요청하면서 `OMNIGENT_CLAUDE_SDK_NO_SANDBOX`를 설정하면 시작 오류가 발생하며, 옵트아웃하려면 명시적으로 `sandbox.type: none`을 사용하십시오.

모델 접근은 자동이므로 모델 이그레스(egress) 규칙이 필요하지 않습니다:

```yaml
executor:
  harness: claude-sdk
os_env:
  type: caller_process
  cwd: .
  sandbox:
    type: auto
    write_paths: ["."]
    allow_network: false
```

신뢰된 부모 프로세스는 선택된 공급자로부터 모델 호스트와 게이트웨이 접두사를 파생합니다. 이 부모는 해당 공급자의 `/v1/messages` 및 `/v1/messages/count_tokens` 경로(선택적으로 정확히 `?beta=true` 포함)로 가는 HTTPS `POST` 요청에만 서명합니다. 요청에는 일치하는 CONNECT, TLS SNI 및 Host authority, 세션 플레이스홀더, 그리고 크기가 제한된 JSON 본문이 있어야 합니다. 릴레이는 공급자 자격 증명을 첨부하기 전에 업스트림 헤더를 재구성합니다. 더 넓은 `egress_rules`라도 이 서명 권한을 확장할 수 없습니다. 리다이렉트, 계정 API 및 임의의 모델 호스트 경로는 자격 증명을 받지 못합니다. 게이트웨이 thinking 호환성은 유지됩니다.

CLI, 샌드박스된 세션 터미널 및 `sys_os_*` 셸 환경은 `allow_network: false`인 경우를 포함하여 이 모델 릴레이를 자동으로 제공받습니다. 이들은 플레이스홀더를 사용하여 추론 요청을 보낼 수 있으므로 스킬 역시 세션의 추론 기능을 갖게 됩니다. 실제 모델 토큰과 인증 명령은 신뢰된 부모에 유지됩니다. CLI, 샌드박스된 세션 터미널 및 `sys_os_*` 셸 환경은 비공개 HOME/config/scratch 디렉터리를 사용합니다. 따라서 홈 디렉터리 기준의 Git, 패키지 관리자 및 셸 구성은 세 곳 모두에서 사용할 수 없을 수 있습니다. 호스트 Claude 상태 및 자격 증명 파일은 제외되며, 충돌하는 파일시스템 허용이 있으면 시작이 중단됩니다. macOS는 Keychain 서비스 접근도 거부합니다. 번들 스킬은 계속 사용할 수 있으며, 호스트 Claude 상태 및 플러그인은 비공개 홈으로 가져오지 않습니다. 번들 스킬과 그 지원 파일만 별도의 플러그인 디렉터리에 복사됩니다. 자격 증명을 포함한 `config.yaml` 및 MCP 구성을 포함한 원본 에이전트 번들은 샌드박스 작업 공간과 읽기/쓰기 허용 경로 밖에 두십시오. 충돌하는 레이아웃은 실행 전에 실패합니다. Omnigent의 Python 런타임 및 프레임워크 설치 경로 역시 샌드박스 쓰기 가능 경로 밖에 있어야 합니다.

이전에 `allow_network: true`로 직접 네트워킹을 활성화했던 정책을 포함하여, 이러한 격리된 실행에서는 직접 네트워킹이 비활성화됩니다. 추가적인 일반 HTTP(S) 접근에는 `egress_rules`가 필요하며, 이러한 요청은 모델 자격 증명을 받지 못합니다. API 키 공급자, 명시적 Anthropic 베어러/OAuth 토큰 및 호스트 Claude OAuth 자격 증명이 지원됩니다. 호스트 OAuth 자격 증명은 자격 증명 파일 또는 macOS Keychain에서 다시 읽으며, 만료된 자격 증명은 다시 로그인해야 합니다. Databricks 프로필 자격 증명은 신뢰된 부모에서 갱신됩니다. 임의의 셸 인증 헬퍼, HTTP/비표준 포트 모델 엔드포인트 및 Bedrock/Vertex/Foundry 전송은 fail-closed로 차단됩니다. 이 자동 연동은 `claude-sdk` 전용이며, `claude-native` 실행이나 다른 하네스의 모델 인증 정책은 변경하지 않습니다.

프로필 인증을 사용하려면 부모의 `PATH`에 신뢰된 Python 프로필-토큰 헬퍼가 있어야 합니다. Databricks CLI를 통해서만 구성된 프로필은 샌드박스된 Claude 워커를 시작할 수 없습니다. 헬퍼에는 절대 Python 인터프리터 shebang이 필요하며, 해당 인터프리터와 설치된 모듈은 샌드박스 쓰기 허용 경로 밖에 있어야 합니다. 부모는 모든 `DATABRICKS_CONFIG_FILE` 선택을 유지합니다. 관리되는(managed) Claude 정책은 계속 적용되지만, 모델 자격 증명이나 `apiKeyHelper`가 포함된 관리 구성은 CLI가 읽을 수 있게 되기 전에 거부됩니다. 대신 부모 공급자 구성에 모델 자격 증명을 저장하십시오. 검증에는 설정 전용 디렉터리, 설정 drop-in, 그리고 macOS 기기 및 사용자별 MDM 환경설정 plist가 포함됩니다.

실제 CLI 테스트 매트릭스, 워커 사전 요구 사항 및 재현 가능한 명령은 [Claude 샌드박스 CLI 검증](CLAUDE_SANDBOX_TESTING.md)을 참조하십시오.

Linux에서 `openai-agents` 하네스는 일회용 copy-on-write 마운트를 지원합니다:

```yaml
executor:
  harness: openai-agents

os_env:
  type: caller_process
  cwd: .
  sandbox:
    type: linux_bwrap
    write_paths:
      - ./artifacts
      - path: ./dependencies
        copy_on_write: true

terminals:
  bash:
    command: bash
    os_env: inherit
```

세션을 시작하기 전에 `artifacts` 및 `dependencies`를 생성하십시오. 에이전트는 원래 경로에서 `dependencies`를 볼 수 있으며 거기서 파일을 생성, 편집, 이름 변경 및 삭제할 수 있습니다. `sys_os_*` 도구, 셸 명령 및 상속된 터미널은 턴을 넘나들고 터미널을 다시 연 후에도 이러한 변경 사항을 공유합니다. 호스트의 원본 파일은 변경되지 않은 채 유지됩니다. `artifacts`에 대한 쓰기는 정상적으로 영속화됩니다. 문자열 항목은 `{path: ..., copy_on_write: false}`의 축약 표기입니다.

일회용 뷰는 세션의 OS 환경에 속합니다. 해당 환경이 닫히면 변경 사항은 폐기되며 러너 재시작 후에도 복원되지 않습니다. 별도의 세션은 별도의 뷰를 가집니다. 유지할 항목은 세션을 닫기 전에 영구 쓰기 경로로 내보내십시오. 오버레이 데이터는 임시 메모리 기반 스토리지를 사용하므로 파일이 copy-up될 때 메모리/스왑을 소비합니다.

<a id="copy-on-write-requirements"></a>

**호스트 요구 사항은 `copy_on_write: true`인 경로에만 적용됩니다.** 일반 `read_paths` 및 영구 `write_paths`는 기존 샌드박스 요구 사항을 유지하며 OverlayFS나 Bubblewrap 0.11의 오버레이 옵션을 필요로 하지 않습니다. 요구 사항은 UI가 아니라 샌드박스를 실행하는 머신에서 확인됩니다:

- `--overlay-src` 및 `--tmp-overlay`를 제공하는 **Bubblewrap 0.11+**.
- **`userxattr` 지원이 포함된 비특권(unprivileged) OverlayFS 마운트.** 이는 업스트림 Linux **5.11+**에서 지원되며, 일부 배포판은 구버전 커널로 백포트합니다. 임시 상위(upper) 레이어에는 아래의 추가 요구 사항이 있습니다.
- Bubblewrap의 임시 상위 레이어를 위해 업스트림 **Linux 6.6**에 추가된 **tmpfs `user.*` 확장 속성**. 따라서 이 구현의 업스트림 기준은 **6.6+** 또는 두 기능 모두에 대한 동등한 배포판 백포트입니다. 구형 tmpfs는 마운트는 허용하더라도 이후 디렉터리 작업에서 실패할 수 있습니다.
- **커널 기능:** 사용자/마운트 네임스페이스(`CONFIG_NAMESPACES`, `CONFIG_USER_NS`), OverlayFS(`CONFIG_OVERLAY_FS`, 내장 또는 사용 가능한 모듈), 그리고 확장 속성이 포함된 tmpfs(`CONFIG_TMPFS`, `CONFIG_TMPFS_XATTR`).
- **해당 기능을 사용할 호스트 권한:** 충분한 `user.max_user_namespaces` 및 `user.max_mnt_namespaces` 할당량과, 해당 스위치를 노출하는 배포판에서의 `kernel.unprivileged_userns_clone=1`. AppArmor, SELinux, seccomp 또는 상위 컨테이너가 네임스페이스 생성/진입 및 OverlayFS 마운트를 허용해야 합니다. 예를 들어 Ubuntu 24.04의 AppArmor 제한은 최신 커널에서도 비특권 사용자 네임스페이스를 차단할 수 있으므로, 샌드박스 런처에 대해 관리자가 승인한 정책을 사용하십시오. Omnigent는 호스트 보안 설정을 변경하지 않습니다.

Omnigent는 copy-on-write 환경을 초기화할 때 실제 마운트를 시도하고 tmpfs 사용자 확장 속성을 테스트합니다. `uname`을 기준으로 작동하는 배포판 백포트를 거부하거나, 커널 버전만 충분히 높다는 이유로 호스트를 통과시키지 않습니다. 실패 시 실행 중인 커널, 이러한 사전 요구 사항 및 Bubblewrap의 원본 오류를 보고합니다. 지원되지 않는 호스트는 해당 환경에서 도구를 실행하기 전에 실패하며, 절대 원본 디렉터리에 쓰도록 폴백하지 않습니다. 누락되거나 실행 불가능한 Bubblewrap 바이너리와 마운트 시작 시간 초과 역시 copy-on-write 전용 오류를 생성합니다.

지원 여부를 확인하려면 러너와 동일한 사용자 및 동일한 컨테이너/VM 내부에서, 기존 `dependencies` 폴더가 있는 디렉터리로부터 다음을 실행하십시오:

```bash
uname -r
bwrap --version
cow_probe_dir=$(mktemp -d)
bwrap --unshare-user --ro-bind / / \
  --overlay-src "$PWD/dependencies" --tmp-overlay "$PWD/dependencies" \
  --tmpfs "$cow_probe_dir" \
  -- python3 -c 'import os,sys,tempfile; f=tempfile.TemporaryFile(dir=sys.argv[1]); os.setxattr(f.fileno(), "user.cow_probe", b"1")' "$cow_probe_dir"
cow_probe_status=$?
rmdir "$cow_probe_dir"
test "$cow_probe_status" -eq 0
```

이 프로브는 `dependencies`를 변경하지 않고 성공적으로 종료되어야 합니다. 알 수 없는 오버레이 옵션은 구형 Bubblewrap 빌드를 나타냅니다. 네임스페이스 또는 마운트 권한 오류는 호스트 정책 제한을 나타낼 수 있으며, 지원되지 않는 파일시스템/옵션은 커널 지원 누락을 나타낼 수 있습니다. 원본 진단 메시지와 호스트의 보안 로그로 이러한 경우들을 구분할 수 있습니다.

[Bubblewrap 매뉴얼](https://github.com/containers/bubblewrap/blob/v0.12.0/bwrap.xml), [커널 OverlayFS 문서](https://docs.kernel.org/filesystems/overlayfs.html) 및 [Linux 6.6 tmpfs 확장 속성 핸들러](https://github.com/torvalds/linux/blob/v6.6/mm/shmem.c#L3711)를 참조하십시오.

copy-on-write 경로는 기존 디렉터리를 지정해야 합니다. 중첩된 copy-on-write 루트, copy-on-write 루트 내부의 영구 쓰기 경로 및 그 내부의 `write_files`는 거부됩니다. `os_env.fork` 및 샌드박스 재정의 역시 copy-on-write 경로와 함께 지원되지 않습니다. copy-on-write 자식을 가진 영구 부모는 지원됩니다. 다른 하네스는 네이티브 도구가 아직 세션의 마운트 네임스페이스를 공유하지 않기 때문에 거부됩니다. 파일 업로드, 에이전트 번들 다운로드, 로컬 에이전트 구성 탐색, 스킬 로드/읽기 및 `config_path`로부터의 세션 생성은 copy-on-write 세션에서 명시적 지원되지 않는 작업 오류를 반환합니다. 파일시스템 작업에는 `sys_os_*` 및 상속된 터미널을 사용하고, 결과는 영구 쓰기 경로로 내보내십시오.

오버레이가 활성화된 동안 호스트의 하위 디렉터리는 변경되지 않아야 합니다. OverlayFS는 동시 호스트 편집에 대한 스냅샷을 제공하지 않습니다.

이 예제를 검증하려면 에이전트에게 `sys_os_write`를 사용하여 `dependencies/probe.txt`를 작성하게 한 다음, 상속된 bash 터미널에서 이를 읽고 편집하게 하십시오. 에이전트에게 터미널의 편집 내용을 읽고 `artifacts` 아래에 복사본을 저장하게 하십시오. 일반 호스트 터미널에서 `dependencies/probe.txt`가 생성되지 않았고 내보낸 아티팩트가 존재하는지 확인하십시오. 새 세션을 시작하고 해당 `dependencies` 뷰에 원본 파일만 포함되어 있는지 확인하십시오.

신뢰된 로컬 개발의 경우 예제에서 `sandbox.type: none`을 사용할 수 있습니다:

```yaml
os_env:
  type: caller_process
  cwd: .
  sandbox:
    type: none
```

작업을 지원하는 가장 좁은 범위의 파일시스템 및 네트워크 접근 권한을 우선 사용하십시오. 도구가 실제로 필요로 하지 않는 한 환경을 통해 비밀 정보를 전달하지 마십시오.

일반적으로 `sandbox.type`을 직접 선택할 필요가 없습니다. 이를 생략하면 Omnigent가 플랫폼 기본값(Linux에서는 `linux_bwrap`, macOS에서는 `darwin_seatbelt`, Windows에서는 `windows_jobobject`)을 선택합니다. 플랫폼 기본 샌드박스 백엔드를 명시적으로 요청하려면 `type: auto`를 사용하십시오:

```yaml
os_env:
  type: caller_process
  cwd: .
  sandbox:
    type: auto
```

`auto`와 생략된 `type`은 동일하게 해석됩니다. `type: null`과 `type: none`은 모두 샌드박스를 명시적으로 비활성화합니다. 전체 샌드박스 옵션 집합, `sys_os_*`와 터미널 간에 하나의 정책을 공유하는 방법 및 네트워크 이그레스 규칙을 설정하는 방법은 아래 `sandbox:` 예제와 `omnigent/inner/` 아래의 샌드박스 소스를 참조하십시오.

`sandbox.docker_build`는 Linux bwrap 빌드 지원에 대한 실험적 불리언 요청이며 기본값은 `false`입니다. 이 릴리스에는 빌드 엔진이 없으므로, `true`로 설정하면 읽기 전용 사전 요구 사항 진단만 로깅하고 기존 샌드박스 제한은 그대로 유지합니다. 검증되지 않은 스토리지, 런처 권한 및 공유 리소스 회계는 사용할 수 없음으로 보고됩니다. 호스트 Docker 데몬에는 절대 연결하지 않습니다. 옵션이 없거나 `false`이면 빌드 검사가 실행되지 않습니다.

러너 로컬 `sys_os_read`, `sys_os_write` 및 `sys_os_edit` 호출은 환경 사양, 샌드박스 마운트 및 상속된 환경 값이 변경되지 않은 경우 세션 내에서 헬퍼를 재사용합니다. `sandbox.credential_proxy`로 구성된 호출은 각 러너 로컬 도구 호출마다 일회용 환경을 사용합니다. 자격 증명 소스는 헬퍼 시작 시 해석되며, 스냅샷 및 변경 추적 읽기는 요청된 작업과 해당 헬퍼를 공유합니다. 안전한 재시도는 대체 헬퍼를 시작하고 소스를 다시 해석할 수 있습니다. 다음 도구 호출은 새 헬퍼를 시작하므로 이러한 호출에는 여전히 헬퍼 시작 비용이 발생합니다. `sys_os_shell` 호출은 성공 시를 포함하여 반환하기 전에 해당 도구 헬퍼를 종료합니다. 셸 하위 프로세스가 명령보다 오래 살아남을 수 있기 때문입니다. 따라서 다음 도구 호출은 새 헬퍼를 시작합니다. 그러므로 셸 호출에는 여전히 헬퍼 시작 비용이 들며, 웜 셸(warm shell) 재사용에는 완전한 요청별 프로세스 수명 경계가 필요합니다. 이 도구 임대(lease) 정책은 공유 copy-on-write 환경이나 포크된 환경을 변경하지 않습니다.

내부(inner) 하네스 어댑터는 요청된 파일시스템 및 네트워크 경계를 강제할 수 없으므로 Windows 기본값을 포함하여 `windows_jobobject`를 거부합니다. 격리된 하네스 프로세스에는 지원되는 Linux 또는 macOS 백엔드가 필요합니다. Codex는 워커를 시작하기 전 세션 초기화 중에 이러한 기능을 확인합니다. Claude SDK 격리에는 시스템에 설치되거나 SDK에 번들된 CLI도 필요하며, `OMNIGENT_CLAUDE_SDK_NO_SANDBOX`로 요청된 샌드박스를 우회할 수 없습니다.

Copilot, Cursor, Hermes 및 Antigravity 내부 어댑터는 프로세스 격리를 설치할 수 없으므로 이에 대한 요청을 거부합니다. 샌드박스 타입 없이 `os_env`를 제공하면 플랫폼 기본값이 선택되며, 이러한 어댑터는 이 역시 거부합니다. 격리를 위해서는 샌드박스를 지원하는 하네스를 선택하십시오. 무제한 실행이 의도된 경우에만 명시적 `sandbox.type: none`을 사용하십시오.

프레임워크가 생성한 `web_fetch` 리서처는 부모의 하네스를 상속하고, 부모에 `os_env`가 없는 경우 플랫폼 기본 샌드박스를 요청합니다. 따라서 Copilot, Cursor, Hermes 및 Antigravity에서는 해당 리서처가 시작을 거부합니다. 이 격리된 리서치 경로에는 샌드박스를 지원하는 하네스를 사용하십시오.

ACP, Claude SDK, Codex, Goose, Kimi, Pi 및 Qwen 워커 격리는 `os_env.type: caller_process`를 지원하며 `fork`, `start_in_scratch` 및 `sandbox.git_ssh`를 거부합니다. 워커 `egress_rules`는 Codex 및 Claude SDK에서 지원됩니다. 워커 `credential_proxy`에는 Codex의 지원되는 브로커 게이트웨이 구성 또는 Claude SDK의 소유 워커 환경 및 자격 증명 브로커가 필요합니다. 이후 턴에서 변경된 OS 정책을 제공하면 런타임은 해당 턴을 실행하기 전에 유지되던 워커를 교체하여 새 정책이 새 프로세스에 도달하도록 합니다. `enforce_sandbox`와 같은 실행 정책 재정의는 에이전트 리비전이 변경된 후를 포함하여 스폰 환경을 파생하기 전에 다시 적용됩니다. 전체 프로세스 `allow_network: false`는 워커로부터의 직접 외부 네트워크 연결을 거부합니다. Claude SDK의 소유 모델 브로커를 포함한 지원되는 브로커 추론은 직접 공급자 연결을 부여하지 않고도 계속 사용할 수 있습니다.

Claude SDK는 격리된 워커 외부의 소유 브로커를 통해 지원되는 HTTP 이그레스 및 자격 증명 주입을 라우팅합니다. 소유 워커 환경 없이 직접 CLI를 준비하는 경우에는 이러한 설정이 거부됩니다. `sys_os_shell`은 에이전트의 기본 `os_env`를 공유하며 워커 격리를 대체할 수 없습니다.

- 기본 워커 정책에서 HTTP 이그레스를 사용하려면 Claude SDK의 소유 브로커 또는 Codex의 지원되는 이그레스 구성을 사용하십시오. 자격 증명이 필요한 Codex 작업에는 `broker_gateway: true` 및 필수 게이트웨이 바인딩을 포함하여 아래의 [브로커 Codex 게이트웨이 구성](#secretless-credential-proxy)이 필요합니다. 브로커되지 않거나 서명자 기반의 Codex는 해당 구성을 대체할 수 없습니다.
- 자격 증명 없이 터미널 전용 HTTP 또는 TCP 이그레스를 사용하려면 터미널 자체의 `os_env`에 `egress_rules` 또는 `tcp_egress`를 넣으십시오. 터미널 실행은 `credential_proxy`를 무시하며 그 자격 증명을 주입하지 않습니다. 기본 워커의 필수 격리는 유지하십시오. 터미널 로컬 규칙은 워커 이그레스 경계를 대체하지 않습니다.

내부 워커는 `tcp_egress`를 강제할 수 없습니다. 해당 제한이 워커 자체를 포괄해야 하는 경우 아직 지원되는 내부 하네스 마이그레이션 경로가 없습니다. 제한을 유지하고 구성을 지원되지 않는 것으로 간주하십시오.

상대 경로 `os_env.cwd`는 러너가 선택한 작업 공간을 재정의하지 않습니다. Claude SDK는 추가로 해당 기준이 여전히 선택된 작업 공간일 때 `./project`와 같은 이름 지정 상대 디렉터리를 러너 기준에 대해 해석하며, `.`는 계속 선택된 작업 공간을 사용합니다. 다른 어댑터는 해당 Claude 전용 디렉터리 선택을 적용하는 대신 선택된 작업 공간을 유지합니다. Claude의 CLI 준비 콜백은 이미 이름 지정 상대 디렉터리를 해석하므로, SDK는 프로세스가 샌드박스로 보호되는 디렉터리에서 실행되도록 설정, 자격 증명, 실행 및 트랜스크립트 조회에 그 준비된 cwd를 사용합니다. 절대 경로 `os_env.cwd`는 선택된 세션 작업 공간을 포함해야 하며, 충돌하는 절대 경계는 실행을 거부합니다. Codex는 워커 정책이 루프백 전송을 차단할 때 선택적 공급자 탐색을 건너뛰며, 구성된 공급자는 여전히 적용됩니다.

샌드박스 런처는 설치된 `omnigent` Python 패키지에 대한 읽기 권한도 부여합니다. 편집 가능(editable) 설치의 경우 패키지 소스 디렉터리가 실행 파일의 설치 루트 밖에 있더라도 이를 포함합니다. 기존의 비공개 스크래치 및 벤더 런타임 상태 쓰기 허용도 유지됩니다.

<a id="secretless-credential-proxy"></a>

### 시크릿 없는 자격 증명 프록시

자격 증명 프록시(credential-proxy) 메커니즘을 사용하면 실제 시크릿이 샌드박스 내부로 절대 들어가지 않은 상태에서 샌드박스된 프레임워크 도구가 외부 호스트에 인증할 수 있습니다. 필수 L7 이그레스 프록시가 나가는 요청에 자격 증명을 첨부합니다. 이를 위해서는 `egress_rules`와 네트워크 격리 백엔드(`linux_bwrap` 또는 `darwin_seatbelt`)가 필요합니다. 전체 타입 표는 `designs/SANDBOX_CREDENTIAL_PROXY.md`를 참조하십시오.

내부 워커는 Codex의 지원되는 브로커 게이트웨이 구성 또는 Claude SDK의 소유 워커 환경 및 자격 증명 브로커와 함께 `sandbox.credential_proxy`를 허용합니다. 소유 워커 환경 없는 직접 Claude CLI 준비, 비브로커 Codex 및 기타 내부 어댑터는 이러한 정책을 거부합니다. 아래에 설명된 일반 프록시 타입이 이를 사용한 내부 워커 실행 지원을 의미하지는 않습니다.

`databricks_cli` 타입은 내부 워커가 아니라 프레임워크 도구를 위한 것입니다. 이는 Databricks CLI를 프록시합니다. 프록시할 프로필들을 나열하면, 해당 프로필들만(플레이스홀더 토큰과 함께) 샌드박스 내에 구체화되고 프록시에 의해 교체됩니다. 다른 모든 자격 증명 프록시 타입과 마찬가지로 `egress_rules`에 각 작업 공간 호스트를 직접 나열해야 합니다. 프록시는 자체적으로 이그레스를 확장하지 않습니다. OAuth 토큰은 세션 수명 동안 갱신됩니다. `databricks` extra 및 `linux_bwrap`이 필요합니다(Go CLI가 macOS에서 `SSL_CERT_FILE`을 무시하므로 `darwin_seatbelt`는 거부됩니다).

```yaml
os_env:
  type: caller_process
  cwd: .
  sandbox:
    type: linux_bwrap
    egress_rules:
      - "* pypi.org/**"                              # your other egress needs
      - "* dbc-87654321-dcba.cloud.databricks.com/**"  # the proxied workspace
    credential_proxy:
      - type: databricks_cli
        profiles: [dbc-87654321-dcba, oss]
        default: dbc-87654321-dcba   # optional; sets DATABRICKS_CONFIG_PROFILE
```

샌드박스 내부에서 `databricks --profile dbc-87654321-dcba current-user me`가 동작합니다. 샌드박스는 라이브 토큰이 아니라 `oa_cred_*` 플레이스홀더만 보유합니다.

샌드박스된 `codex` executor는 동일한 프록시를 통해 HTTPS 게이트웨이를 사용할 수 있습니다. `https_bearer`로 게이트웨이 호스트를 바인딩하고, `env`를 `OMNIGENT_CODEX_GATEWAY_TOKEN`으로 설정하며, 게이트웨이의 정확한 Responses 경로를 허용하십시오. 러너는 공급자의 인증 명령을 플레이스홀더만 출력하는 고정 명령으로 교체합니다. 신뢰된 부모가 보호된 소스를 읽고 토큰을 갱신하며, Codex는 호스트 인증이나 공급자 구성이 없는 비공개 홈을 받습니다. 잠긴 프로필에는 명시적인 `broker_gateway: true`가 필요하며, 바인딩이 누락되거나 일치하지 않으면 실행이 차단됩니다. 비브로커 게이트웨이 프로필은 `credential_proxy`가 없을 때만 기존 인증을 유지하며, 비브로커 Codex 워커에 이를 구성하면 실행이 차단됩니다.

```yaml
executor:
  model: gpt-daybreak-blue-latest
  auth:
    type: provider
    name: locked-model
  config:
    harness: codex
    broker_gateway: true
    web_search: false
    disable_native_tools: true
os_env:
  type: caller_process
  sandbox:
    type: darwin_seatbelt # or linux_bwrap
    egress_rules:
      - "POST model.example.com/cyber/v1/responses"
    credential_proxy:
      - type: https_bearer
        target: model.example.com
        env: OMNIGENT_CODEX_GATEWAY_TOKEN
        source:
          unix_socket: /private/model-token.sock
          refresh_interval_seconds: 300
```

호스트의 `~/.omnigent/config.yaml`에 이 공급자를 구성하십시오:

```yaml
providers:
  locked-model:
    kind: gateway
    openai:
      base_url: https://model.example.com/cyber/v1
      wire_api: responses
      auth_command: "false" # required by the provider schema; locked mode replaces it
      models:
        default: gpt-daybreak-blue-latest
```

게이트웨이 브로커 지원이 포함된 릴리스 이전의 최소 러너 빌드는 [8ee1f8558f](https://github.com/omnigent-ai/omnigent/commit/8ee1f8558fc8f5e86244e8ac9bbcb1189eb6e375) 또는 해당 구현이 포함된 이후 빌드입니다. 프로필을 활성화하기 전에 해당 프로필을 실행할 수 있는 모든 러너를 업그레이드하십시오. 구버전 러너는 `broker_gateway`를 무시하고 레거시 인증 동작을 유지합니다. 공급자의 `auth_command: "false"`를 표시된 대로 정확히 유지하십시오. 그러면 구버전 러너가 실제 토큰 명령을 실행하는 대신 인증에 실패하게 됩니다. 이 설정만으로는 구버전 러너를 보호하지 못합니다. 롤아웃 전에 업그레이드된 러너에서 실제 턴과 재개된 턴을 검증하십시오.

잠긴 프로필은 Codex가 시작되기 전에 `false`를 브로커 플레이스홀더 명령으로 교체합니다. 이 공급자의 다른 용도에서는 `false`가 실행되어 인증에 실패합니다.

예약된 게이트웨이 바인딩에는 Codex 릴레이와 Omnigent OS 도구 프록시 모두에서 포트 443의 플레이스홀더가 포함된 HTTPS 요청이 필요합니다. 베어 요청이나 평문 HTTP 요청은 베어러를 받지 못합니다.

소켓 경로는 절대 경로여야 하며 샌드박스 읽기/쓰기 허용 경로 밖에 있어야 합니다. 별도의 신뢰된 발급자가 `GET /token`을 서빙하고 베어러를 갱신해야 하며, Omnigent는 해당 발급자를 시작하지 않습니다. 그 코드, 종속성, 구성 및 자격 증명 스토리지도 샌드박스 쓰기 허용 경로 밖에 두십시오. 잠긴 Codex 프로필은 셸 및 파일 작업이 Omnigent 도구와 정책을 사용하도록 `web_search: false` 및 `disable_native_tools: true`를 설정해야 합니다. 설정이 누락되거나 안전하지 않으면 실행이 차단됩니다.

### 샌드박스에서 이름 지정 TCP 이그레스

macOS 및 Linux에서 실행 가능한 CLI 확인 방법은 [로컬 Python HTTP 리스너 및 공개 SSH 예제](../examples/tcp-egress/README.md)를 참조하십시오.

`sandbox.tcp_egress`는 샌드박스에 일반 네트워크 접근을 허용하지 않고도 하나의 이름 지정된 정확한 호스트와 포트로 불투명(opaque) TCP 스트림을 열 수 있도록 허용합니다. 부모는 연결마다 DNS를 해석하고, 반환된 **모든** 주소를 경로의 정책과 대조 확인한 뒤, 고정된 주소로 다이얼합니다. 샌드박스는 다이얼할 IP나 포트를 선택할 수 없습니다. 이 설정은 **자격 증명을 제공하지 않으며** 서버의 신원을 검증하지 않습니다. 클라이언트에서 TLS 또는 호스트 키 검증을 구성하십시오.

```yaml
os_env:
  type: caller_process
  cwd: .
  sandbox:
    type: auto # linux_bwrap or darwin_seatbelt
    allow_network: false
    tcp_egress:
      - name: analytics_db
        host: db.internal.example
        port: 5432
        allowed_cidrs: [10.42.0.0/16]
      - name: git_host
        host: github.com
        port: 22
terminals:
  shell:
    command: bash
    os_env: inherit
```

이 필드를 사용하기 전에 서버, 호스트 및 세션 러너를 TCP 이그레스 지원이 포함된 빌드로 업그레이드하십시오. 서버는 연결된 두 런타임 모두가 `tcp_egress` 기능을 알릴 것을 요구하며, 서브에이전트 및 터미널 환경의 경로를 포함하여 실행 또는 초기화 전에 구버전 빌드를 거부합니다. 서버만 업데이트하는 것은 불충분합니다. `tcp_egress`를 무시하는 구버전 서버와 러너가 여전히 직접 네트워킹을 거부하도록 `allow_network: false`를 명시적으로 유지하십시오.

부모는 모든 연결마다 DNS를 해석합니다. 사설 주소로 해석되는 공개 DNS 이름은 **기본적으로 거부**되므로, `allowed_cidrs`로 가장 좁은 관련 사설 CIDR을 명시적으로 허용하십시오. 지정된 경우 **모든** A/AAAA 응답이 CIDR과 일치해야 하며, 모든 주소가 명시적으로 허용되지 않는 한 공개/사설 혼합 응답은 거부됩니다. 선택된 IP는 다이얼 시 고정되므로 이후 DNS 변경으로 인해 기존 연결이 리다이렉트될 수 없습니다. 루프백, 링크 로컬, 메타데이터, 클라우드 제어 주소 및 허용/차단 혼합 DNS 응답은 계속 거부됩니다. 브로커는 샌드박스당 최대 8개의 동시 스트림을 허용합니다. 각 스트림에는 30분의 수명, 5분의 유휴 제한 및 2 GiB의 총 전송 제한이 있으며, 브로커가 스트림을 조기에 닫으면 커넥터가 0이 아닌 코드로 종료됩니다. 유휴 제한이 경과하지 않았더라도 피어가 10초 동안 읽기를 중단하면 스트림이 닫힙니다. 샌드박스는 `tcp_egress`와 HTTP `egress_rules`를 함께 구성할 수 없습니다. 다른 DNS 이름이라도 동일한 HTTP 엔드포인트로 이어져 메서드/경로 제한을 우회할 수 있기 때문입니다. 포트 80/443의 불투명 경로 역시 거부됩니다. stdin/stdout 프록시를 지원하는 클라이언트는 `sys_os_shell` 또는 상속된 샌드박스 터미널에서 `omnigent-egress-connect analytics_db`를 실행할 수 있습니다. 예를 들어 OpenSSH는 위의 `git_host` 경로, 별도로 사용 가능한 SSH 자격 증명 및 자체 고정 호스트 키와 함께 `ssh -o 'ProxyCommand=omnigent-egress-connect git_host' git@github.com`을 사용할 수 있습니다. 일반 `psql -h db.internal.example`은 이 커넥터를 직접 사용할 수 없으며, PostgreSQL 클라이언트 연결 및 시크릿 없는 자격 증명에는 별도의 PostgreSQL 기능이 필요합니다. 네이티브 Codex 워커와 `linux_bwrap` 및 `darwin_seatbelt` 외의 샌드박스 백엔드는 경로를 조용히 폐기하는 대신 `tcp_egress`를 거부합니다. TCP 브로커를 시작하지 않은 네이티브 런처 역시 직접 네트워크 접근을 유지하는 대신 스폰 시 실패합니다. Git SSH 바인딩은 이름 지정 TCP 경로와 공존할 수 있으며, HTTP `egress_rules`는 명시적인 중첩 정책이 마련될 때까지 공존할 수 없습니다.

### 샌드박스에서 SSH를 통한 Git

`sandbox.git_ssh`는 한 번에 하나의 Git 저장소와 하나의 SSH 작업을 허용합니다. 신뢰된 부모가 개인 키를 사용해 OpenSSH를 실행합니다. 샌드박스는 Git 전송 헬퍼와 비공개 Unix 소켓을 받으며, 키를 읽거나 SSH 호스트에 직접 연결할 수 없습니다. 서버가 지원하는 경우 `fetch`에는 읽기 전용 배포 키를 사용하십시오.

```yaml
os_env:
  type: caller_process
  cwd: .
  sandbox:
    type: auto # resolves to linux_bwrap or darwin_seatbelt
    git_ssh:
      - host: github.com
        port: 22
        username: git
        repository: my-org/my-repo.git
        operations: [fetch]
        identity_file: /home/runner/.ssh/my-repo-deploy-key
        known_hosts_file: /home/runner/.ssh/github-pinned-host-key
```

`known_hosts_file`에는 `host`에 대한 하나의 정확한 호스트 키 항목(예: `github.com ssh-ed25519 <public-key>`)이 포함되어야 합니다. 신뢰된 채널을 통해 예상 키를 기록하고, 검증되지 않은 `ssh-keyscan` 결과는 수락하지 마십시오. 두 파일 모두 샌드박스 읽기 및 쓰기 경로 밖에 두십시오. 리터럴 절대 파일 경로를 사용하십시오(`~`는 확장되지 않습니다). 동일한 바인딩을 `sys_os_shell`과 샌드박스된 터미널에서 사용할 수 있습니다. 평소처럼 `git clone git@github.com:my-org/my-repo.git` 또는 `git fetch`를 실행하십시오. 쓰기 가능한 키에 대해서만 `operations`에 `push`를 추가하고, 서브모듈이나 다른 저장소에 대해서는 별도의 바인딩을 추가하십시오.

DNS 이름은 각 연결마다 부모에 의해 해석되며, 반환된 모든 주소가 허용되어야 합니다. 공개 주소에는 추가 설정이 필요하지 않습니다. 사설 SSH 서버의 경우 해당 바인딩의 `allowed_cidrs`를 해당 주소를 포함하는 좁은 네트워크 범위로 설정하십시오. 부모는 SSH 연결을 위해 선택된 주소를 고정하고 구성된 이름에 대해 SSH 호스트 키를 검증합니다. 로컬 개발 바인딩이 루프백 IP 리터럴, 그 정확한 `/32` CIDR 및 `allow_loopback: true`를 함께 사용하지 않는 한 루프백은 계속 차단됩니다. 공유 또는 프로덕션 SSH 서버에는 해당 옵션을 사용하지 마십시오.

이 허용은 Git의 `git-upload-pack`과 명시적으로 허용된 경우 `git-receive-pack`을 다룹니다. 셸, 임의의 SSH 명령 또는 Git LFS HTTP 인증은 허용하지 않습니다. 로컬 `linux_bwrap` 및 `darwin_seatbelt` 샌드박스가 이를 지원하며, 다른 백엔드는 이 설정을 거부합니다.

### 프록시 자격 증명 갱신

파일 및 Unix 소켓 자격 증명 소스는 `refresh_interval_seconds`로 갱신(renewal)을 선택할 수 있습니다. 신뢰된 부모는 해당 간격 이후 첫 번째 요청 시 소스를 다시 읽으며, 샌드박스 플레이스홀더는 동일하게 유지됩니다. 예를 들어 로컬 토큰 브로커가 만료 전에 대체 GitHub App 토큰을 발급할 수 있습니다:

```yaml
credential_proxy:
  - type: gh_basic
    source:
      unix_socket: /private/broker.sock
      refresh_interval_seconds: 60
```

부모는 Unix 소켓을 통해 직접 HTTP `GET /token`을 요청합니다. 브로커는 비어 있지 않은 한 줄짜리 토큰(최대 64 KiB)과 함께 HTTP 200을 반환해야 합니다. 리다이렉트는 따라가지 않고, 셸이나 외부 실행 파일은 관여하지 않으며, 천천히 들어오는 응답을 포함해 연결 설정, 헤더 및 응답 본문 전체에 단일 5초 제한 시간이 적용됩니다. 하나의 소스 선언에서 비롯된 호스트 바인딩들은 캐시와 하나의 진행 중(in-flight) 갱신을 공유합니다. 동시 프록시 요청들은 추가 워커 스레드를 점유하지 않고 동일한 결과나 실패를 대기하며, 한 요청을 취소해도 다른 요청들의 갱신은 취소되지 않습니다.

브로커 소켓과 그 개인 키는 샌드박스 읽기/쓰기 경로 밖에 두십시오. 갱신 소스에는 절대 경로와 활성 Linux bubblewrap 또는 macOS Seatbelt 정책이 필요합니다. 런타임은 작업 공간이 읽기 전용인 경우를 포함하여 경로, 심볼릭 링크 대상 또는 부모 디렉터리가 샌드박스 읽기/쓰기 허용 경로 또는 작업 공간 내부에 속하는 소스를 거부합니다. 하드 링크된 파일과 소켓은 거부됩니다. 정규 소스 경로는 런처 직렬화를 통해 계속 보호됩니다: Linux는 암시적 툴체인 마운트를 포함하여 이를 노출하는 마운트를 거부하고, macOS는 암시적 읽기 허용 하에서도 파일 접근 및 Unix 소켓 연결을 거부합니다. 이러한 보호는 시작 전용(startup-only) Unix 소켓 소스에도 적용됩니다. 기존 시작 전용 파일, 환경 및 명령 소스는 변경되지 않습니다.

소스 검사는 시작 시 해석 전과 매 갱신마다 실행됩니다. 심볼릭 링크 소스는 세션 동안 원래의 정규 대상을 유지해야 하며, 동일한 정규 경로에서 파일을 원자적으로 교체하는 것은 계속 지원됩니다. 신뢰된 브로커 역시 자체 코드, 구성 및 종속성을 샌드박스 쓰기 가능 경로 밖에 두어야 합니다. 소스가 반환하는 토큰의 최소 잔여 수명보다 짧은 간격을 선택하십시오. 갱신에 실패하면 해당 요청도 실패하며, 이전 자격 증명을 재사용하지 않습니다. 프록시 요청은 소스 실패 시 정제된(sanitized) HTTP 502를 받으며, 이후 요청은 공유 시도가 끝난 후 다시 시도합니다. 브로커는 헬퍼가 시작되기 전에 준비되어 있어야 합니다. 시작 중 소스 실패는 복구 가능한 요청 시점 502를 생성하는 대신 실행을 차단합니다. 갱신 간격이 없으면 소스는 시작 시 한 번만 해석됩니다. 실행 중인 프로세스는 고정된 환경을 상속하므로 환경 소스는 갱신할 수 없습니다. 셸 명령 소스는 시작 전용으로 유지됩니다. 그렇지 않으면 신뢰된 부모가 다시 실행하기 전에 샌드박스가 스크립트나 종속성을 교체할 수 있기 때문입니다. 갱신 가능한 자격 증명에는 대신 비공개 브로커를 사용하십시오.

## 도구

도구는 `tools` 아래에 이름별로 선언됩니다.

### 업로드된 에이전트 호환성

HTTP로 업로드된 에이전트 번들은 서버 측 Python 또는 TypeScript 소스 파일 도구, 서버 측 호출 가능(callable) 도구, 등록되지 않은 정책 핸들러, 또는 절대 경로이거나 작업 공간을 벗어나는 작업 디렉터리를 선언할 수 없습니다. 여기에는 터미널과 중첩된 에이전트도 포함됩니다. 이러한 제한은 다중 사용자 서버와, 0.19.0부터는 `omnigent run`으로 업로드된 번들을 포함한 로컬 단일 사용자 서버에도 적용됩니다. 루프백 요청은 운영자뿐만 아니라 에이전트에서도 발생할 수 있습니다.

업로드된 번들은 `os_env.sandbox`의 `read_paths`, `write_paths` 또는 `write_files`에 절대 경로, `~` 또는 `..` 항목도 선언할 수 없습니다. 작업 공간 외부의 경로를 노출해야 하는 호스트는 자체 `config.yaml`(`$OMNIGENT_CONFIG_HOME/config.yaml`, 기본값 `~/.omnigent/config.yaml`)의 `runner.sandbox_grants.read_paths` / `write_paths` 아래에 절대 경로를 나열합니다. 러너는 해당 호스트가 실행하는 `os_env.sandbox` 블록을 가진 모든 에이전트, 터미널 및 중첩 에이전트에 이를 추가합니다.

유효하지 않은 업로드는 도구나 정책 핸들러를 임포트하기 전에 HTTP 400을 반환합니다. 이러한 기능을 사용하는 기존 업로드된 에이전트 역시 MCP 서버 설정을 추가, 업데이트 또는 삭제할 때 번들 검증에 실패하며, 거부된 편집은 저장된 번들을 변경하지 않은 채 유지합니다. 에이전트 구성 읽기/패치 엔드포인트도 레거시 번들에 동일한 검증을 적용합니다.

기존 업로드된 에이전트를 마이그레이션하려면:

1. 커스텀 도구를 MCP 서버를 통해 노출하고 아래 표시된 것처럼 소스 파일 도구 항목을 `type: mcp` 항목으로 교체하십시오. 중첩된 에이전트도 업데이트하십시오.
2. [서버에 커스텀 정책 핸들러를 등록](POLICIES.md#setting-up-server-wide-policies)하고 작업 디렉터리를 작업 공간 내부에 포함된 상대 경로로 변경하십시오.
3. `PUT /v1/sessions/{id}/agent`를 통해 세션의 번들을 교체하거나, 수정된 번들을 업로드하고 새 세션을 시작하십시오. 에이전트 버전을 설치하는 것만으로는 기존 세션을 다시 작성하지 않습니다.
4. 마이그레이션된 에이전트에서 이후 MCP 구성 변경을 수행하십시오. 이전 에이전트에서 MCP 서버를 제거하는 것만으로는 번들 검증을 우회할 수 없습니다.

신뢰된 인프로세스 도구에는 운영자가 등록한 에이전트(`omnigent server --agent ./my-agent`)를, 업로드된 에이전트에는 MCP/클라이언트 도구를 사용하십시오. `omnigent run ./my-agent --no-session`은 신뢰된 시작 등록으로 전용 로컬 서버를 시작하고 해당 등록으로부터 세션을 생성합니다. 직접적인 신뢰된 인프로세스 호출자는 명시적인 `validate_agent_bundle(..., enforce_handler_allowlist=False)` 옵트아웃을 유지하며, HTTP 요청은 이를 선택할 수 없습니다. 도구의 선언된 런타임만 변경하는 것은 마이그레이션이 아닙니다: 클라이언트 도구에는 클라이언트 측 구현이 필요합니다.

### MCP 서버

```yaml
tools:
  github:
    type: mcp
    command: uv
    args:
      - run
      - python
      - -m
      - my_package.github_mcp
    tools:
      - search_issues
      - get_pull_request
```

MCP 도구는 원격 URL을 가리킬 수도 있습니다:

```yaml
tools:
  docs:
    type: mcp
    url: https://example.com/mcp
    headers:
      Authorization: Bearer ${TOKEN}
```

### Python 함수 도구

```yaml
tools:
  summarize_file:
    type: function
    description: Summarize a local text file.
    callable: my_package.tools.summarize_file
    parameters:
      type: object
      properties:
        path:
          type: string
      required: [path]
```

클라이언트가 제공하는 도구의 경우 `runtime: client`를 사용하고 `callable`을 설정하지 마십시오.

### Linux 데스크톱 키링

호스트와 러너는 `omnigent setup`으로 저장된 자격 증명을 해석하기 위해 `DBUS_SESSION_BUS_ADDRESS` 및 `XDG_RUNTIME_DIR`을 상속합니다. 이 값을 변경한 후에는 데스크톱 세션에서 호스트를 재시작하십시오. 키링은 사용 가능하고 잠금 해제되어 있어야 합니다.

헤드리스 하네스는 기본적으로 이러한 데스크톱 변수를 상속하지 않습니다. `goose configure`로 구성된 Goose와 같이 자체 키링 조회를 수행하는 신뢰된 하네스의 경우, 명시적으로 샌드박스에서 옵트아웃하고 해당 변수를 요청하십시오:

```yaml
os_env:
  type: caller_process
  sandbox:
    type: none
    env_passthrough: [DBUS_SESSION_BUS_ADDRESS, XDG_RUNTIME_DIR]
```

샌드박스가 없는 터미널은 선언되거나 상속된 데스크톱 환경을 유지합니다. 활성 샌드박스는 호스트 버스 주소가 `env_passthrough`에 나타나더라도 이를 제거하며, 데스크톱 디렉터리 대신 비공개 쓰기 가능 `XDG_RUNTIME_DIR`을 제공합니다. 샌드박스된 하네스에는 인증을 별도로 구성하십시오. 데스크톱 키링은 거기서 사용할 수 있는 자격 증명 소스가 아닙니다.

환경 필터링만으로는 키링을 격리할 수 없습니다. 이러한 변수 없이도 데스크톱 주소를 찾을 수 있으므로, 소켓/파일시스템 접근 및 프로세스 격리가 경계를 강제해야 합니다. 신뢰하지 않는 샌드박스에 호스트 데스크톱 런타임 경로를 부여하지 마십시오. `sandbox.type: none`은 의도적으로 OS 격리를 제공하지 않습니다.

### 도구 샌드박스 컨테이너

로컬 Python 도구는 샌드박스 이미지를 선언하여 컨테이너 이미지 내부에서 실행될 수 있습니다. 새 사양에는 `container_image`를 사용하십시오. `docker_image`는 하위 호환성을 위한 사용 중단(deprecated) 별칭으로 계속 허용됩니다. Docker 대신 Podman으로 이미지를 실행하려면 `container_runtime: podman`을 설정하십시오.

런타임은 `OMNIGENT_CONTAINER_RUNTIME` 환경 변수를 통해 전역적으로 설정할 수도 있습니다(허용 값: `docker`, `podman`). 에이전트별 `container_runtime` YAML 키가 환경 변수보다 우선합니다.

```yaml
tools:
  sandbox:
    container_image: python:3.12-slim
    container_runtime: podman  # optional; defaults to docker (or OMNIGENT_CONTAINER_RUNTIME)
```

### 서브에이전트 도구

```yaml
tools:
  reviewer:
    type: agent
    description: Review proposed code changes.
    prompt: |
      You are a careful code reviewer. Focus on correctness, tests, security,
      and maintainability.
    executor:
      harness: claude-sdk
      model: databricks-claude-sonnet-4-6
    os_env: inherit
    pass_history: true
    max_sessions: 2
```

각 서브에이전트는 자체 `executor.harness`와 `model`을 선택하므로, 오케스트레이터가 역할별로 하네스를 혼합할 수 있습니다(예: `cursor` 코더와 `claude-sdk` 리뷰어):

```yaml
tools:
  coder:
    type: agent
    executor:
      harness: cursor      # Cursor model id (e.g. gpt-5, auto), not a databricks-* id
      model: gpt-5
```

부모 에이전트로부터 도구를 상속하려면 `tools.<name>: inherit`를 사용하고, 부모 사양을 복제하는 서브에이전트에는 `tools.<name>: self` / `spec: self`를 사용하십시오.

## 정책

정책은 요청, 응답, 도구 호출 및 도구 결과를 검사할 수 있습니다.

```yaml
policies:
  pii_guard:
    type: function
    handler: my_package.policies.pii_guard
    on: [request, response]
```

팩토리는 `factory_params`로 구성할 수 있습니다:

```yaml
policies:
  workspace_policy:
    type: function
    handler: my_package.policies.make_workspace_policy
    factory_params:
      allowed_hosts:
        - example.cloud.databricks.com
```

## 터미널

터미널은 에이전트가 실행할 수 있는 이름 지정 대화형 셸 환경입니다.

```yaml
terminals:
  bash:
    command: bash
    args: [-l]
    os_env: inherit
    allow_cwd_override: true
    allow_sandbox_override: false
    scrollback: 10000
```

터미널에 에이전트와 동일한 샌드박스를 부여하려면 `os_env: inherit`를 사용하거나, `sys_os_*`와 터미널이 동일한 정책을 강제하도록 공유 `sandbox:` 블록을 별칭(alias)으로 지정하십시오. 런처가 실행 시점에 샌드박스를 약화하도록 허용하려는 것이 아니라면 `allow_sandbox_override: false`를 유지하십시오.

## 도구 그룹

여러 프레임워크 소유 도구 그룹은 별도 선언 없이 모든 에이전트에 등록됩니다. 에이전트가 사용할 수 없는 그룹을 제외할 수 있도록 각 그룹에는 `tool_groups` 키가 있습니다. 헤드리스 서브에이전트에는 구동할 임베디드 브라우저가 없으며, 바이트 제한이 있는 공급자는 광고된 모든 도구를 제한에 산입합니다. `files` 그룹은 예외로, 에이전트가 켜기 전까지는 꺼져 있습니다.

```yaml
tool_groups:
  browser: false          # browser_navigate / _snapshot / _click / _type / _screenshot
  scheduled_tasks: false  # sys_scheduled_task_create / _list / _update / _delete, sys_reminder_set
  comments: false         # list_comments / update_comment
  policies: false         # sys_add_policy / sys_policy_registry
  agent_discovery: false  # sys_agent_get / sys_agent_download / sys_agent_list
  journal: false          # sys_journal_read / _write_plan / _write_status / _write_note, sys_workflow_request_input / _save / _load / _list
  projects: false         # sys_project_* / sys_session_update
  user_inbox: false       # sys_user_inbox_post / sys_user_inbox_list
  memory: false           # memory_search / _get / _list / _write / _delete
  files: true             # sys_files_upload / sys_files_list / sys_files_download (off by default)
  spaces: false          # sys_space_* (spaces: describe, create, records, actions, comments, revisions)
```

`files`를 제외한 모든 그룹의 기본값은 `true`이므로 블록을 생략해도 아무것도 변경되지 않습니다. `files`의 기본값은 `false`이므로 사용자와 파일을 공유하는 에이전트는 `files: true`로 설정합니다. 값은 불리언이어야 하며 그룹 이름은 정확히 일치해야 합니다. 오타가 있으면 그룹을 조용히 등록된 상태로 두는 대신 로드가 실패합니다. `journal` 그룹에는 기본적으로 켜져 있는 서버의 `workflows` 기능 플래그도 필요합니다. 모든 에이전트에 대해 워크플로를 비활성화하려면 서버의 `OMNIGENT_FEATURES`에 `-workflows`를 추가하십시오. 세션 소유자의 Inbox에 게시하고 읽는 `user_inbox` 그룹에는 기본적으로 켜져 있는 서버의 `user_inbox` 기능 플래그가 필요합니다. 이를 끄려면 `OMNIGENT_FEATURES=-user_inbox`를 사용하십시오. `spaces` 그룹에는 기본적으로 꺼져 있는 서버의 `spaces` 기능 플래그가 필요하며, 서버에서 `OMNIGENT_FEATURES=spaces`로 활성화하십시오. `browser`를 비활성화하면 구성된 시스템 프롬프트에서 임베디드 브라우저 안내도 제거되고, `journal`을 비활성화하면 `/workflow` 및 `/save-workflow` 스킬도 제거되며([세션 저널](session-journal.md) 참조), `spaces`를 비활성화하면 에이전트 대상 `space` 스킬도 제거됩니다. 이 블록은 `config.yaml` 번들과 단일 파일 에이전트 YAML에서 동일한 방식으로 읽힙니다.

`memory` 그룹은 장기 메모리 도구입니다. 이는 서버에 메모리가 켜져 있을 때(`OMNIGENT_FEATURES=memory`)만 적용되며, 그렇지 않으면 사양에 무엇이 적혀 있든 어떤 에이전트도 이를 받지 못합니다. 이 도구는 세션, 하네스, 모델 및 포크 전반에 걸쳐 유지되며 로그인한 사용자에게 속합니다. 누구의 메모리인지는 에이전트가 아니라 서버가 결정합니다. 입력을 추가할 수 있는 다른 사람과 공유된 세션에서는 거부됩니다. 다음 두 종류의 사양은 기본적으로 `memory: false`가 되며, 이에 대해 `memory: true`를 설정하면 오류가 발생합니다:

- 여전히 사용 중단된 `hindsight_*` 내장 도구를 선언하는 사양(경고와 함께). 대신 `omnigent server --memory-backend hindsight`로 Hindsight를 서버의 메모리 백엔드로 구성하십시오.
- 메모리 도구와 동일한 이름의 자체 로컬 도구 또는 MCP 서버를 가진 사양(해당 도구를 유지함). [MEMORY.md](MEMORY.md)를 참조하십시오.

`files` 그룹은 현재 세션의 파일 리소스(`/v1/sessions/{id}/resources/files`)를 통해 파일을 공유합니다. `sys_files_upload`는 세션 작업 공간 내부의 파일을 저장하고, `sys_files_list`는 세션의 파일을 나열하며, `sys_files_download`는 저장된 파일의 내용을 텍스트로 반환하므로 바이너리 파일보다는 텍스트 파일에 적합합니다. 이 그룹은 기본적으로 꺼져 있습니다: 에이전트는 `tool_groups.files: true`로 도구를 켜며, `tools.builtins` 아래에 나열할 수 없습니다. `os_env`가 필요하지 않으므로, `os_env`가 없는 에이전트도 세션 작업 공간에서 업로드할 수 있습니다. 제거된 `upload_file`, `list_files` 또는 `download_file` 내장 도구와 함께 `files: true`를 사용하는 것은 오류입니다. 이전 이름에 대해 작성된 정책이 새 이름과 일치하지 않기 때문입니다. 해당 항목을 제거하고 그러한 정책 선택자의 이름을 `sys_` 이름으로 변경하십시오.

`spawn: true`이거나 `scheduled_tasks` 그룹이 켜져 있는 동안 `agent_discovery: false`를 설정하는 것은 거부됩니다: `sys_session_create` 및 `sys_scheduled_task_create`는 모델이 `sys_agent_list` / `sys_agent_get`으로 조회하는 `agent_id`를 받기 때문입니다.

세션 읽기 도구(`sys_session_list` / `sys_session_get_history` / `sys_session_get_info`), `sys_session_rename`, `sys_session_compact`, `ui_open_file` 및 `sys_cancel_task`에는 키가 없습니다: 다중 에이전트 세션의 모든 에이전트에는 읽기 기능이 필요하며, 비동기 작업 핸들은 취소 도구를 가리킵니다. [`ui_open_file`](agent-ui-api.md)은 현재 세션 뷰어에게 세션을 전환하지 않고 작업 공간 상대 경로 파일을 열도록 요청합니다. `sys_session_compact()`는 호출한 세션의 턴이 끝난 후 컴팩션(compaction)을 대기열에 넣습니다. 먼저 필수 작업 상태를 저장하고, 이를 직접 호출한 뒤 턴을 종료하십시오. 대기 중인 요청은 병합(coalesce)되며, 대기열에 추가되었다는 결과는 완료가 아니라 수락을 확인하는 것입니다. 대기 중인 요청에는 시간 제한이 없으며, 세션을 중지·지우기·삭제하거나 러너를 재시작하면 삭제됩니다. 이는 Claude SDK와 네이티브 Claude, Codex, OpenCode, Cursor, Pi, Hermes, Qwen 및 Devin의 기존 컴팩션 지원을 사용합니다. 다른 하네스는 오류를 반환합니다.

## 전체 예제

```yaml
name: coding_agent
prompt: |
  You are a coding agent. Inspect files before editing, run targeted tests, and
  summarize changes with validation results.

executor:
  harness: claude-sdk
  model: databricks-claude-sonnet-4-6
  auth:
    type: databricks
    profile: oss

async: true
cancellable: true

os_env:
  type: caller_process
  cwd: .
  sandbox:
    type: linux_bwrap
    write_paths: [.]
    allow_network: true

terminals:
  zsh:
    command: zsh
    args: [-l]
    os_env: inherit
    allow_cwd_override: true

tools:
  repo_search:
    type: function
    description: Search repository files for a pattern.
    callable: my_package.tools.repo_search
    parameters:
      type: object
      properties:
        query:
          type: string
      required: [query]
```

## 검증 팁

- 예제가 명시적으로 내부용이 아닌 한 비밀 정보, 작업 공간 URL, 고객 데이터 및 비공개 Databricks 전용 구성이 포함되지 않도록 하십시오.
- 다른 도구와 공유되는 긴 프롬프트에는 `instructions: AGENTS.md`를 우선 사용하십시오.
- `examples/polly/config.yaml` 또는 `examples/debby/config.yaml`과 같은 번들 예제에서 시작하여 필요하지 않은 도구를 제거하십시오.
- 게시하기 전에 YAML을 실행해 보십시오:

  ```bash
  omnigent run path/to/agent.yaml -p "Say hello"
  ```
