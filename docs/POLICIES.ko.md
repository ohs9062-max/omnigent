# 정책 (Policies)

정책은 에이전트 동작에 규칙을 강제하는 선언적 게이트입니다. 특정 적용 지점(enforcement point)에서 에이전트 액션을 평가하고 다음 세 가지 판정 중 하나를 반환합니다:

- **ALLOW** -- 액션이 진행됩니다.
- **DENY** -- 액션이 차단되며 에이전트는 오류를 수신합니다.
- **ASK** -- 사용자 승인을 위해 액션이 일시 중지됩니다. 승인되면 ALLOW가 되고, 거부되면 DENY가 됩니다.

정책은 조합(compose)됩니다. 여러 정책이 동시에 활성화될 수 있습니다. 엔진은 선언 순서대로 정책을 평가하며, 어느 한 정책에서라도 DENY가 나오면 나머지 평가를 단락(short-circuit) 중단합니다.

## 정책 구성 주체

정책은 세 가지 수준에서 설정됩니다. 각 수준은 서로 다른 페르소나를 대상으로 합니다:

| 수준 | 주체 | 방법 | 평가 순서 |
|------|------|------|-----------|
| **서버 전체(Server-wide)** | 관리자 | 서버 설정 YAML의 `policies`, 또는 REST API | 마지막 |
| **에이전트 스펙(Agent spec)** | 에이전트 개발자 | 에이전트 YAML의 `policies` | 중간 |
| **세션(Session)** | 최종 사용자 | UI의 세션 설정 패널 | 첫 번째 |

세션 정책은 가장 먼저 평가되며 스펙 또는 관리자 정책이 실행되기 전에 단락(DENY)시킬 수 있습니다.

![Policy trust model](images/policy-trust-model.png)

---

## 서버 관리자용

### 서버 전체 정책 설정

서버 전체(기본) 정책은 모든 세션에 적용됩니다. 조직 차원의 가드레일 역할을 합니다.

**1. 정책 선택.** 내장 정책 레지스트리(아래 [내장 정책](#내장-정책) 참조)를 살펴보거나 커뮤니티/커스텀 정책 모듈을 설치합니다.

**2. 커스텀 정책 모듈 등록** (선택 사항). 내장 정책 외의 정책을 사용하는 경우, 레지스트리에 표시되도록 해당 모듈 경로를 서버 설정에 추가합니다:

```yaml
# server_config.yaml
policy_modules:
  - myorg_policies
  - github_mcp_policy
```

**3. 서버 설정에 정책 추가.**

```yaml
# server_config.yaml
policies:
  session_budget:
    type: function
    handler: omnigent.policies.builtins.cost.cost_budget
    factory_params:
      max_cost_usd: 10.00
      ask_thresholds_usd: [5.00]
  global_rate_limit:
    type: function
    handler: omnigent.policies.builtins.safety.max_tool_calls_per_session
    factory_params:
      limit: 200
```

**4. 서버 시작.**

```bash
omnigent server --config server_config.yaml
```

서버 시작 후 REST API를 통해 런타임에 정책을 추가하거나 제거할 수도 있습니다([부록: 관리자 정책 REST API](#부록-관리자-정책-rest-api) 참조).

### 첨부 파일 허용 제어 (Attachment admission controls)

업로드, 복사(copy), 포크(fork) 라우트는 하네스의 파일시스템 도구를 통해 전달되는 파일에 추가 서버 설정을 적용합니다. 기본적으로 `.zip`, `.docx`, `.xlsx`, `.pptx`, `.db`, `.sqlite`, `.sqlite3`, `.mp4`, `.mov`, `.webm` 파일이 이에 해당합니다. 이 파일들을 전달하려면 업데이트된 실행 호스트/러너와 지원되는 네이티브 코딩 에이전트가 필요합니다. 파일은 압축 해제 없이 저장되며, 하네스는 작업 체크아웃(working checkout) 외부의 로컬 복사본을 읽습니다. [첨부 파일 및 샌드박스 접근](DATA_DIR_LAYOUT.md#attached-files)을 참조하세요.

지원되는 에이전트는 Claude Code, Codex, Pi, Cursor, Kiro, Goose, Antigravity, Qwen Code, Kimi, Hermes, Devin입니다. OpenCode 및 API/SDK 하네스는 파일시스템 첨부를 지원하지 않습니다. 전송된 파일 히스토리의 포크(forking)에는 Claude Code 또는 Codex가 필요합니다.

| 서버 설정 키 | 기본값 | 범위 |
|--------------|--------|------|
| `filesystem_attachment_allowed_extensions` | 위의 10개 확장자 | 파일로 전달할 대상 파일 (아래 참조) |
| `filesystem_attachment_max_bytes` | `52428800` (50 MiB) | 파일당 바이트 수 |
| `filesystem_attachment_max_files` | `20` | 세션당 저장 가능한 해당 유형의 파일 수 |
| `filesystem_attachment_max_total_bytes` | `209715200` (200 MiB) | 세션당 해당 유형 파일들의 총 바이트 수 |
| `filesystem_attachment_denied_extensions` | `[]` | 허용 목록을 추가로 제한, 예: `[".zip", ".db"]` |

`filesystem_attachment_allowed_extensions`는 다음 값을 허용합니다:

- 확장자 목록 — 기본값을 대체합니다. 예: `[".zip", ".gz", ".har"]`.
  파일은 마지막 확장자로 매칭되므로 `.tar.gz` 파일의 경우 `.gz`를 나열하세요.
  `.tar.gz` 같은 복합 확장자 항목은 경고와 함께 건너뜁니다.
  `.log` 또는 `.png`처럼 목록에 포함된 텍스트나 이미지 유형은 인라인 대신
  원본 바이트 그대로 파일로 전달됩니다. 이 경우 다른 파일로 전달되는 파일과
  마찬가지로 지원되는 네이티브 코딩 에이전트 세션이 필요합니다.
  목록에서 빠진 기본 확장자는 브라우저가 텍스트로 레이블을 지정하더라도 거부됩니다.
- `[]` — 파일시스템 첨부를 끕니다.
- `"*"` (또는 `"*"`를 포함하는 목록) — 기본값을 유지하면서 `.gz`, `.tar`, `.har`
  또는 기타 비디오 형식처럼 인라인할 수 없는 다른 모든 파일도 전달합니다.
  이미지, PDF, 텍스트/코드 파일은 인라인 상태를 유지하며, `"*"` 옆에
  나열된 확장자는 예외입니다: `["*", ".log"]`는 `.log` 파일도 파일로 전달합니다.

서버는 시작 시 이 키를 읽습니다. 각 업로드는 전달 방식을 기록하므로, 설정을 변경해도 세션에 이미 보관된 파일은 바뀌지 않습니다. MP4, MOV, WebM 비디오와 기존 아카이브, Office, 데이터베이스 확장자 이외의 형식은 `filesystem_attachment_delivery`를 알리는(advertise) 호스트와 러너가 필요하며, 구형 빌드는 업데이트 메시지와 함께 이를 거부합니다. `GET /v1/info`는 유효 설정을 `filesystem_attachments`로 보고하며, 웹 작성기(composer)는 파일을 업로드하기 전에 이를 사용해 허용 여부를 판단합니다.

MP4, MOV, WebM 비디오는 디코딩, 변환, 프레임 추출 없이 파일로 전달됩니다. 에이전트는 `ffmpeg` 같은 로컬 도구로 이를 검사할 수 있으며, Claude Code의 `Read` 도구는 비디오를 직접 읽을 수 없습니다.

이는 콘텐츠 검사가 아니라 파일 이름 기반의 허용 및 저장 제한입니다. 분류는 브라우저가 다른 MIME 유형을 보고하더라도 저장된 파일 이름의 확장자를 사용합니다. 바이트로부터 파일 형식을 식별하거나, 아카이브 항목을 검사하거나, 이름이 바뀐 바이너리 콘텐츠를 탐지하지 않습니다. 거부 목록(denylist)은 에이전트가 다른 도구를 통해 생성하거나 다운로드하는 파일을 제한하지 않습니다. 이미지, PDF, 텍스트/코드 업로드는 기존의 별도 제한을 유지하며, 웹 작성기에도 파일로 전달되는 파일에 대해 고정된 50 MiB 상한이 있습니다.

요청(request) 단계 정책은 이러한 파일에 대해 빈 `text` 값과 함께 파일 이름과 콘텐츠 유형을 수신합니다. 문서, 아카이브, 데이터베이스 내용은 텍스트로 스캔되지 않습니다. 일반 텍스트/코드 첨부는 계속해서 요청 단계 정책에 디코딩된 텍스트를 제공합니다. 정책 페이로드에 첨부 전달 모드 필드는 추가되지 않습니다.

---

## 에이전트 개발자용

### 에이전트 스펙에 정책 추가

정책은 에이전트 YAML의 최상위 수준에 `policies` 아래 선언되며, 선언 순서대로 평가됩니다.

```yaml
name: github_agent
prompt: You are a coding assistant with access to GitHub.

executor:
  harness: claude-sdk
  model: databricks-claude-sonnet-4-6

tools:
  github:
    type: mcp
    url: https://api.githubcopilot.com/mcp/

policies:
  limit_tool_calls:
    type: function
    handler: omnigent.policies.builtins.safety.max_tool_calls_per_session
    factory_params:
      limit: 100
  github_access:
    type: function
    handler: omnigent.policies.builtins.github.github_policy
    factory_params:
      write_repos:
        - myorg/my-repo
      write_branches:
        - "feature/*"
  google_policy:
    type: function
    handler: omnigent.policies.builtins.google.gdrive_policy
    factory_params:
      read_all: true
      allow_create: true
```

### 정책 선언 문법

각 정책 항목은 다음 필드를 가집니다:

| 필드 | 필수 | 설명 |
|------|------|------|
| `type` | yes | `"function"` |
| `handler` | yes | 콜러블 또는 팩토리에 대한 점으로 구분된 Python 임포트 경로 |
| `factory_params` | no | 빌드 시 팩토리에 전달되는 키-값 인자 |

**직접 콜러블(Direct callable)** (매개변수 없음):

```yaml
approve_file_ops:
  type: function
  handler: omnigent.policies.builtins.safety.ask_on_os_tools
```

**팩토리(Factory)** (매개변수 포함 -- 빌드 시 한 번 호출되어 평가자(evaluator)를 생성):

```yaml
rate_limit:
  type: function
  handler: omnigent.policies.builtins.safety.max_tool_calls_per_session
  factory_params:
    limit: 50
```

`factory_params`는 인라인 `function: {path, arguments}` 형식과 동일하므로, 위 블록은 다음과 같습니다:

```yaml
rate_limit:
  type: function
  function:
    path: omnigent.policies.builtins.safety.max_tool_calls_per_session
    arguments:
      limit: 50
```

둘 중 하나를 통해 인자를 제공하세요 — 동일한 정책에 `factory_params`와 `function.arguments`를 모두 선언하면 거부됩니다.

---

## 세션 사용자용

### 실행 중인 세션에 정책 추가

세션 수준 정책을 사용하면 현재 작업에 맞게 에이전트 동작을 사용자 지정할 수 있습니다. 추가하는 방법은 두 가지입니다:

1. **UI** -- 정보 창을 열어 사용 가능한 정책을 둘러보고 켜거나 끕니다.
2. **채팅** -- 에이전트에게 직접 지시합니다(예: *"add a policy that asks me before running shell commands"*). 에이전트에는 내장 `sys_add_policy` 도구가 있어 사용자를 대신해 정책을 구성합니다.

세션 정책은 에이전트 스펙 및 관리자 정책보다 먼저 평가되므로, 더 엄격한 규칙을 강제하거나 특정 워크플로에 대한 추가 게이트를 적용할 수 있습니다.

---

## 내장 정책

### 안전 (Safety)

#### `max_tool_calls_per_session`

세션 내 총 도구 호출 횟수를 제한합니다. 제한에 도달하면 DENY합니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `limit` | integer | `100` | 허용되는 최대 도구 호출 수 |

```yaml
rate_limit:
  type: function
  handler: omnigent.policies.builtins.safety.max_tool_calls_per_session
  factory_params:
    limit: 50
```

#### `ask_on_os_tools`

모든 `sys_os_read`, `sys_os_write`, `sys_os_edit`, 또는 `sys_os_shell` 도구 호출 전에 사용자 승인을 요구합니다. 매개변수 없음(직접 콜러블).

```yaml
approve_file_ops:
  type: function
  handler: omnigent.policies.builtins.safety.ask_on_os_tools
```

#### `block_skills`

에이전트가 특정 스킬을 로드하지 못하도록 차단합니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `blocked` | string[] | (필수) | 차단할 스킬 이름 (대소문자 구분 안 함) |

```yaml
no_deploy_skill:
  type: function
  handler: omnigent.policies.builtins.safety.block_skills
  factory_params:
    blocked: [deploy, rollback]
```

#### `enforce_sandbox`

에이전트 시작 시 특정 샌드박스 구성을 강제합니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `sandbox_type` | string | `"linux_bwrap"` | 샌드박스 백엔드 (`linux_bwrap`, `darwin_seatbelt`, `none`) |
| `allow_network` | boolean | `true` | 네트워크 접근 허용 여부 |
| `write_paths` | (string or object)[] | `null` | 쓰기 가능한 경로; 객체는 `path`와 `copy_on_write` 허용 (`null`이면 에이전트 설정 상속) |
| `read_paths` | string[] | `null` | 읽기 전용 경로 (`null`이면 에이전트 설정 상속) |
| `env_passthrough` | string[] | `null` | 에이전트 프로세스로 통과가 허용된 환경 변수 (아래 참조) |

`env_passthrough`는 환경 변수를 통해 인증하는 에이전트를 위한 탈출구(escape hatch)입니다. 에이전트 CLI는 **기본 거부(deny-by-default)** 환경으로 실행됩니다: 공통 기본값(`HOME`, `PATH`, 프록시/TLS, 로케일, `TMPDIR`, Omnigent 세션 마커)과 하네스 자체의 변수 패밀리만 포함되며 그 외에는 아무것도 전달되지 않습니다. 다른 프로바이더에 속한 호스트 시크릿은 상속되지 않습니다.

즉, 예전에는 암묵적으로 CLI에 전달되던 주변 환경(ambient) 키를 이제 명시적으로 선언해야 합니다. 알아둘 만한 두 가지 사례가 있습니다:

- **일반 ACP 에이전트** (`type: acp`)는 임의의 에이전트가 어느 벤더에 속하는지 Omnigent가 알 수 없으므로 벤더 변수 패밀리를 전혀 받지 못합니다. ACP를 통한 Gemini에는 `env_passthrough: ["GEMINI_API_KEY"]`가 필요합니다.
- **Goose**는 `GOOSE_*`만 소유합니다. Omnigent의 프로바이더/게이트웨이 라우팅을 통해 구성된 Goose는 영향을 받지 않지만, 주변 프로바이더 키(`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, ...)를 대상으로 설정된 goose는 여기에 해당 변수 이름을 선언해야 합니다.

특별한 이유 없이 `initialize` 핸드셰이크 중에 실패하는 에이전트가 있다면 이 부분을 먼저 확인해 볼 가치가 있습니다. ACP 실행기(executor)는 이 필드를 가리키는 힌트를 로그로 남깁니다.

> **시작 프로브가 평가되는 방식.** `enforce_sandbox`는 러너가 시작 시
> 가상의(synthetic) `sys_agent_start` 프로브에 대해 도구 호출 정책을 재생(replay)할 때
> 실행됩니다. 여기서는 변환(transform)만 효력을 발휘합니다: 프로브를 ALLOW하고
> (`name`과 `arguments` 필드를 유지한) 대체 페이로드를 반환하는 정책이 실행 구성을
> 재구성하며, 이후 정책들로 체이닝됩니다. 이 프로브에 대한 단순한 `DENY` 또는 `ASK`
> 판정은 에이전트 시작을 **차단하지 않습니다** — 로그로 기록되고 무시되므로,
> `sys_agent_start` 이름을 거부하게 된 범용 도구 허용 목록이나 비용 게이트가
> 에이전트 실행을 막지는 않습니다. 러너가 시작을 거부(fail closed)하는 경우는
> 정책을 전혀 평가할 수 없을 때뿐입니다 — 예외를 발생시켰거나, 해석할 수 없었거나,
> 프로브의 `name`/`arguments` 형태를 누락하는 변환을 반환한 경우 — 이 경우 의도된
> 샌드박스 변환을 알 수 없기 때문입니다. 어떤 에이전트를 실행할 수 있는지 게이팅하기
> 위해 도구 호출 `DENY`에 의존하지 마세요. 현재 에이전트 시작 정책 단계는 존재하지
> 않습니다.

#### `deny_pii_in_llm_request`

사용자 메시지와 LLM 프롬프트에서 PII 패턴(SSN, 신용카드, 이메일, 전화번호)을 스캔합니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `pii_types` | string[] | `["ssn", "credit_card", "email", "phone"]` | 스캔할 PII 범주 |
| `action` | string | `"DENY"` | PII 탐지 시 액션 (`DENY` 또는 `ASK`) |

### 비용 (Cost)

#### `cost_budget`

누적 LLM 지출을 기준으로 **요청(request)** 단계(LLM 턴 이전이므로 텍스트 전용 턴도 예산에 포함됨)와 **도구 호출(tool-call)** 단계에서 세션을 게이팅합니다. 지출이 각 소프트 경고 임계값을 처음 넘을 때 ASK합니다. 하드 리미트에 도달하면 강제 중단(hard stop)이 아니라 **다운그레이드 게이트(downgrade gate)**로 작동합니다: 세션이 고가 모델을 사용하는 동안에만 (`request`에서는 전체 턴을, `tool_call`에서는 각 도구 호출을) DENY하고 — `/model`로 더 저렴한 모델로 전환하도록 안내하며 — 세션이 전환되면 다시 허용합니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `max_cost_usd` | number | (필수) | USD 기준 하드 지출 한도. 도달하면 세션이 고가 모델을 사용하는 동안 턴 / 도구 호출이 차단됩니다. |
| `ask_thresholds_usd` | number[] | `null` | 지출이 각 값을 처음 넘을 때 ASK하는 소프트 경고 체크포인트 (각 값은 `< max_cost_usd`여야 함) |
| `expensive_models` | string[] | Fable + Opus + GPT-5 (`-mini`/`-nano` 제외) | 예산 초과 시 차단되는 모델 티어에 대한 대소문자 구분 없는 부분 문자열 토큰 (예: `"opus"`는 모든 Opus 배포와 일치). 기본값의 포괄적인 `gpt-5` 토큰은 저렴한 `-mini`/`-nano` 변형을 제외한 전체 GPT-5 패밀리와 일치하며, 명시적 목록은 예외 없이 문자 그대로 매칭됩니다. `[]`는 하드 리미트를 비활성화하여 소프트 임계값만 남깁니다. |

```yaml
budget:
  type: function
  handler: omnigent.policies.builtins.cost.cost_budget
  factory_params:
    max_cost_usd: 5.00
    ask_thresholds_usd: [1.00, 3.00]
    expensive_models: ["opus", "gpt-5"]
```

#### `user_daily_cost_budget`

`cost_budget`과 동일한 ASK / 다운그레이드 게이트 동작을 수행하지만, 예산 범위가 **현재 UTC 일자 동안 세션 소유자가 모든 세션에서 지출한 누적 비용**입니다. 소프트 임계값 승인은 사용자+일자별로 기억되므로, 승인된 체크포인트는 오늘 중 다른 세션에서도 해당 사용자에게 다시 묻지 않습니다. 서버 전체의 사용자별 일일 상한으로 유용합니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `max_cost_usd` | number | (필수) | USD 기준 일일 하드 한도. 소유자의 당일 지출이 여기에 도달하면 고가 모델을 사용하는 동안 턴 / 도구 호출이 차단됩니다. |
| `ask_thresholds_usd` | number[] | `null` | 소유자의 일일 지출이 각 값을 처음 넘을 때 ASK하는 일일 소프트 경고 체크포인트 (각 값은 `< max_cost_usd`여야 함) |
| `expensive_models` | string[] | Fable + Opus + GPT-5 (`-mini`/`-nano` 제외) | 일일 예산 초과 시 차단되는 모델 티어에 대한 대소문자 구분 없는 부분 문자열 토큰. 명시적 목록은 예외 없이 문자 그대로 매칭됩니다. `[]`는 하드 리미트를 비활성화하여 소프트 임계값만 남깁니다. |

```yaml
# server_config.yaml -- a per-user daily cap applied to every session
daily_budget:
  type: function
  handler: omnigent.policies.builtins.cost.user_daily_cost_budget
  factory_params:
    max_cost_usd: 25.00
    ask_thresholds_usd: [10.00, 20.00]
```

### GitHub

#### `github_policy`

MCP 도구와 `git`/`gh` 셸 명령 전반에서 GitHub 접근을 제어합니다. (`read_all`이 아닌 경우) 읽기를 허용 목록으로 제한하고 쓰기를 특정 저장소/브랜치로 제한합니다. 대상이 모호한 셸 명령은 ASK를 반환합니다.

셸 주석, 히어 도큐먼트(here-document, 히어 스트링 포함), 줄 연속(line continuation), 명령 치환(command substitution)은 분류되지 않습니다. 파서가 경계를 판별할 수 있는 경우 이러한 영역 앞뒤의 완료된 명령 세그먼트는(주석 주변의 명령을 포함하여) 자체 정책 판정을 유지합니다. 지원되지 않는 구문은 ASK 판정을 추가하며, DENY가 ASK보다 우선하고 ASK는 ALLOW보다 우선합니다. 큰따옴표 내부의 치환, ANSI-C(`$'...'`) 및 로케일별(`$"..."`) 따옴표 처리에도 승인이 필요합니다. 일반적인 작은따옴표 또는 이스케이프된 리터럴 구분자는 그대로 인자로 유지됩니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `read_all` | boolean | `true` | 모든 읽기 허용 |
| `read_repos` | string[] | `[]` | `read_all`이 false일 때 읽을 수 있는 저장소 (`owner/repo` 또는 URL) |
| `write_repos` | string[] | `[]` | 에이전트가 쓸 수 있는 저장소 |
| `write_branches` | string[] | `[]` | 허용된 저장소 내에서 쓸 수 있는 브랜치 (비어 있으면 모든 브랜치) |
| `mcp_tool_prefixes` | string[] | `["mcp__github__", "github__"]` | 매칭할 도구 이름 접두사 |
| `shell_tools` | string[] | `["sys_os_shell"]` | git/gh 파싱 대상인 셸 도구 |

```yaml
github_access:
  type: function
  handler: omnigent.policies.builtins.github.github_policy
  factory_params:
    write_repos:
      - myorg/frontend
      - myorg/backend
    write_branches:
      - "feature/*"
      - "fix/*"
```

### GitLab

#### `gitlab_policy`

지원되는 Git 다운로드 및 푸시와 더불어 `glab` 셸 명령을 통한 소규모 이슈 및 머지 리퀘스트(merge-request) 활동을 제어합니다. 에이전트가 읽고 쓸 수 있는 GitLab 서버와 프로젝트, 그리고 푸시나 지원되는 API 삭제를 받을 수 있는 브랜치를 구성할 수 있습니다. 프로젝트는 중첩 그룹(`team/subgroup/project`)을 가질 수 있습니다. 경로는 대소문자를 구분하지 않고 매칭됩니다. 이 정책은 옵트인(opt-in) 방식이며 기존의 ALLOW, DENY, ASK 승인 흐름을 사용합니다.

| 자동 분류되는 명령 | 범위 |
|--------------------|------|
| `glab issue list`, `view` | 이슈 목록 및 개별 이슈 읽기 |
| `glab mr list`, `view`, `diff` | 머지 리퀘스트 및 변경 사항 읽기 |
| `glab issue create` | 명시적 `--title` 및 `--description`으로 이슈 생성 |
| `glab issue note` | 명시적 `--message`로 숫자 이슈 ID에 댓글 작성 |
| `glab mr create` / `new` | 명시적 프로젝트, 브랜치, 텍스트 및 안전성 오버라이드로 동일 프로젝트 MR 생성 |
| `glab mr update` | 숫자 MR의 제목, 설명, 레이블, draft/ready 상태 또는 대상 브랜치 메타데이터 업데이트 |
| `git clone`, `fetch`, `pull` | 명시적 HTTPS 프로젝트 URL에서 다운로드 |
| `git push` | 명시적 HTTPS 프로젝트 URL로 개별적으로 명명된 ref 푸시 |
| `glab api` | 아래 나열된 명시적 REST 라우트 및 필드 분류 |

별칭 `ls`, `show`, `new`, `comment`, MR `accept`에도 동일한 검사가 적용됩니다. 이슈 및 MR 명령에서 자동 판정을 받으려면 `--repo` / `-R`이 전체 HTTPS 프로젝트 URL 또는 구성된 `host/group/project` 선택자를 지정해야 합니다. 조회(view), diff, 댓글(comment)에는 숫자 이슈 또는 머지 리퀘스트 ID도 필요합니다. 선택자 누락, 단순 프로젝트 경로(bare project path), 위치 기반 URL, 알 수 없는 옵션, 대화형 입력은 ASK를 반환합니다. 일반적인 목록 필터, 페이지네이션, JSON 출력, 조회 댓글, 이슈 레이블, 기밀(confidentiality) 설정은 지원되며, 그 외 옵션은 승인이 필요합니다.

`write_repos` 밖에서의 지원되는 쓰기는 DENY를 반환합니다. `read_all=false`일 때 `read_repos` 밖에서의 지원되는 읽기는 DENY를 반환하며, 그렇지 않으면 구성된 호스트에서의 지원되는 읽기가 허용됩니다. 단순(bare) 허용 목록 항목은 구성된 모든 호스트의 해당 프로젝트 경로에 적용되며, HTTPS URL은 이를 하나의 서버로 고정합니다. 잘못된 설정은 정책 로드 시 실패합니다.

MR 생성에는 `--repo` / `-R`과 `--head` / `-H`가 동일한 명시적 서버와 프로젝트를 식별해야 하며, 리터럴 `--source-branch` / `-s`와 `--target-branch` / `-b`, 비어 있지 않은 `--title` / `-t`와 `--description` / `-d`, 그리고 `--remove-source-branch=false`와 `--allow-collaboration=false`가 필요합니다. 이러한 오버라이드는 삭제를 활성화하거나 추가 소스 브랜치 권한을 부여할 수 있는 프로젝트 기본값을 배제합니다. `--yes`, draft/WIP 상태, 레이블은 지원됩니다. 입력 누락, 서로 다르거나 추론된 head 프로젝트, 푸시/자동 채우기(pushing/filling), 자동 머지(auto-merge), 브랜치 생성, 첨부 파일, 템플릿, 숨겨진 대상 프로젝트 오버라이드는 승인이 필요합니다.

MR 업데이트에는 하나의 숫자 ID, 명시적 `--repo`, 그리고 지원되는 메타데이터 변경 사항(제목, 설명, 레이블 추가/제거, draft/WIP/ready 상태, 또는 `--target-branch` — 업데이트에는 `-b` 별칭 없음) 중 최소 하나가 필요합니다. 비어 있거나 에디터 기반인 텍스트 및 파일 기반 입력은 승인이 필요합니다. MR 메타데이터를 생성하거나 업데이트하는 것은 브랜치 내용을 변경하지 않으므로 `write_branches`가 이를 제한하지 않으며, 자동 푸시를 받을 수 없는 대상 브랜치를 선택하는 것도 허용됩니다. 선택적 공백 뒤에 `/`로 시작하는 줄이 포함된 설명은 GitLab이 이를 빠른 액션(quick action)으로 해석할 수 있으므로 승인이 필요합니다. 이 검사는 코드 블록 줄과 인식되지 않는 슬래시 명령까지 보수적으로 포함합니다.

MR merge/`accept` 및 rebase는 승인 게이트 대상으로 남습니다. 숫자 MR ID만으로는 해당 MR의 대상 브랜치나 별도 포크(fork)일 수 있는 소스 프로젝트 및 브랜치를 확정할 수 없습니다. glab 1.123.0에서는 `merge --remove-source-branch=false`가 API 오버라이드를 생략하여 저장된 삭제 기본 설정이 미해결 상태로 남습니다. 금지된 것으로 알려진 머지 프로젝트는 거부(DENY)되며, rebase는 MR이 속한 프로젝트를 소스 쓰기 대상으로 간주하지 않습니다. create 또는 merge에서 명시적 삭제 요청은 MR ID가 생략된 경우에도 구성된 프로젝트가 확정되면 기본적으로 거부됩니다. `allow_destructive=true`는 이 가드를 자동 허용이 아니라 승인으로 바꿉니다. update의 `--remove-source-branch`는 저장된 상태를 토글하므로 ASK하며, `=false`는 기존 기본 설정을 끄는 방법이 아니라 no-op입니다.

커스텀 API 요청에는 하나의 명시적 `--hostname`, `projects/:project`로 시작하는 하나의 엔드포인트, 그리고 `--placeholder project=team/app`이 필요합니다. 커스텀 플레이스홀더는 glab이 하나의 라우트 세그먼트로 인코딩하는 리터럴 프로젝트 경로이며 현재 체크아웃을 사용하지 않습니다. API 호스트 이름은 glab API 플래그에 맞춰 스킴이나 포트 없이 구성된 호스트 이름이어야 합니다. 슬래시를 포함하는 브랜치 이름에는 브랜치 멤버 라우트 `repository/branches/:ref`와 함께 `--placeholder ref=feature/topic`을 사용하세요. 이 두 가지 전체 세그먼트(whole-segment) 커스텀 플레이스홀더 이름만 지원되며, 내장, 중복, 부분, 미사용 또는 미해결 플레이스홀더는 ASK합니다. 숫자 프로젝트 ID와 전체 URL 엔드포인트는 이 명시적 프로젝트 계약을 확립하지 않으므로 ASK합니다. 기존의 퍼센트 기호(`%`) 셸 가드는 그대로 유지되므로 `team%2Fapp` 같은 인코딩된 명령 텍스트는 여전히 ASK합니다.

`projects/:project` 아래에서 다음 접미사가 지원되며, 여기서 `N`은 양의 정수 이슈/MR/노트 ID입니다:

| API 메서드 및 접미사 | 판정 범위 |
|----------------------|-----------|
| 접미사 없는 `GET` | 프로젝트 메타데이터 읽기 |
| `GET issues`, `issues/N`, `merge_requests`, `merge_requests/N` | 목록 및 개별 객체 읽기 |
| `GET issues/N/notes`, `merge_requests/N/notes`, 및 숫자 노트 멤버 | 노트 읽기 |
| `GET merge_requests/N/changes`, `merge_requests/N/diffs`, `merge_requests/N/raw_diffs` | MR 변경 사항 읽기 |
| `GET repository/branches` 및 리터럴 브랜치 멤버 또는 `:ref` | 브랜치 읽기 |
| `POST issues` | 명시적 title/description, 선택적 labels 및 타입 지정된 confidentiality 쓰기 |
| `POST issues/N/notes`, `merge_requests/N/notes` | 명시적 본문 텍스트 쓰기 |
| `POST merge_requests` | 명시적 브랜치, title/description, 타입 지정된 false removal/collaboration 오버라이드를 사용한 동일 프로젝트 생성 |
| `PUT merge_requests/N` | title, description, labels/add_labels/remove_labels, 또는 target-branch 메타데이터 업데이트; 선택적 타입 지정된 false removal 할당 |
| `PUT merge_requests/N/merge`, `merge_requests/N/rebase` | 미해결 브랜치 효과에 대해 ASK; 금지된 것으로 알려진 머지 프로젝트는 거부 |
| `DELETE repository/branches/<branch>` 또는 `:ref` | 기본적으로 거부(DENY); 옵트인 시에도 쓰기 가능한 프로젝트 및 정확한 `write_branches` 확인 |

리터럴 문자열 필드에는 `-f` / `--raw-field key=value`를, 지원되는 불리언에는 `-F` / `--field key=true/false`를 사용하세요. 원시 `@example.txt`는 리터럴로 유지되며, 그 외 타입 지정된 값, 중복되거나 구조화된 키, 알 수 없는 필드는 ASK합니다. 명시적 메서드가 제공되지 않으면 필드는 POST를 암시하므로, 읽기 필터에는 `-X GET`이 필요합니다. 지원되는 읽기 필터는 `page`, `per_page`, `state`, `search`, `labels`, `source_branch`, `target_branch`, `order_by`, `sort`입니다. 충돌하는 메서드 선택자는 ASK합니다. 출력 제어 `--include`, `--silent`, `--output json/ndjson`이 지원됩니다.

API MR 생성에는 `-F remove_source_branch=false`와 `-F allow_collaboration=false`가 필요합니다. `target_project_id`를 생략하면 GitLab API에서 동일한 소스 프로젝트가 선택되며, 프로젝트 ID 오버라이드는 해당 프로젝트를 가리킨다고 주장하더라도 ASK합니다. API 메타데이터 쓰기는 `write_branches`를 무시하고, 빈 텍스트, 잘못된 리터럴 브랜치 이름, 설명 또는 노트 본문의 잠재적 빠른 액션 줄에 대해 ASK합니다. API removal true(타입 지정 또는 리터럴 원시 `true`)는 기본적으로 거부되며 파괴적 옵트인 시 ASK하고, 그 외 타입 지정되지 않은 removal 값은 ASK합니다. CLI 업데이트 플래그의 false no-op과 달리, 타입 지정된 false 업데이트는 false를 할당합니다. API는 false merge-removal 오버라이드를 보낼 수 있지만, 영향을 받는 브랜치나 소스 프로젝트가 여전히 미해결이므로 merge/rebase는 계속 승인이 필요합니다.

명시적으로 구성된 API 호스트에서는 파괴적 옵트인과 숫자 또는 미해결 프로젝트 선택자를 사용하더라도 인식된 프로젝트, 이슈, MR 객체 DELETE가 거부(DENY)됩니다. 브랜치 멤버 및 병합된 브랜치 일괄 삭제는 프로젝트를 해석하기 전에 기본적으로 거부됩니다. 일괄 삭제는 옵트인 시에도 계속 ASK하며, 멤버 삭제는 추가 필드나 형식 접미사 처리가 모델링되지 않은 점(`.`)을 포함하는 브랜치 이름에 대해서도 ASK합니다. 헤더, 페이지네이션, GraphQL, 멀티파트 폼, 파일/표준입력 본문(`--input`), 알 수 없는 라우트/메서드, 모델링되지 않은 필드는 승인이 필요합니다.

예를 들어 다음 명령은 체크아웃 추론이나 퍼센트 인코딩된 명령 텍스트 없이 고정된 프로젝트를 읽습니다:

```sh
glab api projects/:project --hostname gitlab.example.com --placeholder project=team/app
```

Git 전송에는 전체 HTTPS 프로젝트 URL이 필요하며, 명명된 원격 저장소(`origin`), 생략된 대상, SSH URL, 로컬 경로는 ASK를 반환합니다. 일반적인 clone의 브랜치/깊이(depth) 옵션, fetch의 깊이/정리(pruning) 옵션, pull의 `--ff-only` / `--no-rebase`, push의 상세 출력(verbosity)/upstream/atomic 옵션이 지원됩니다. 알 수 없는 옵션은 ASK를 반환합니다. 각 옵션은 다른 옵션처럼 보이는 값을 포함하여 자신의 값을 유지합니다.

일반 푸시는 대상을 전체 경로로 지정해야 합니다: `git push https://gitlab.example.com/team/app HEAD:refs/heads/feature`. `refs/heads/feature`만 단독으로 사용하는 것도 동작합니다. 단순 `feature`, `HEAD:feature`, `HEAD:heads/feature`는 기존 ref나 설정에 따라 의미가 달라질 수 있으므로 ASK를 반환합니다. 모든 대상 브랜치는 대소문자를 유지한 채 `write_branches`와 정확히 일치해야 하며, 쓰기 가능한 프로젝트에서 모든 브랜치를 허용하려면 이 설정을 생략하거나 빈 목록을 사용하세요. 브랜치 제한은 이슈, 태그 또는 MR 메타데이터에는 영향을 미치지 않습니다.

인식된 강제 푸시(force push), 태그 푸시, 원격 ref 삭제는 원격 이름이 지정되었거나 생략된 경우를 포함하여 기본적으로 DENY를 반환합니다. 구성된 GitLab 호스트 외부의 유효한 명시적 HTTPS 권한(authority)은 이러한 가드 이전에 ASK를 반환하며, 구성된 호스트의 잘못된 형식의 프로젝트 경로에는 여전히 가드가 적용됩니다. 권한에는 포트가 포함되며, 자격 증명을 포함한 URL은 미해결 상태로 남아 가드를 받습니다. 해당 작업을 프로젝트 및 브랜치 검사로 통과시키려면 `deny_force_push=false`, `deny_tag_push=false`, 또는 `allow_destructive=true`를 설정하세요. 명시적 태그 ref(`refs/tags/v1`)는 프로젝트 권한과 태그 가드를 사용합니다. 일괄 푸시(`--all`, `--mirror`, `--prune`, `--tags`, `--follow-tags`)는 전체 대상 집합이 미해결이므로 기본 가드를 비활성화한 경우에도 계속 승인이 필요합니다. 축약형 `push URL tag v1` 역시 태그 가드가 비활성화된 경우 승인이 필요합니다. 드라이 런(dry run)도 실제 푸시와 동일한 검사를 받습니다.

Git 전역 옵션(`-C` 및 `-c` 포함), `git config`, 원격 설정 명령, clone 설정, 커스텀 전송 프로그램, 재귀 서브모듈 옵션, 추가 저장소, push 옵션은 승인이 필요합니다. `--no-recurse-submodules`는 지원되며, 다른 재귀 모드는 승인 대상으로 남습니다. 그 외 머지 리퀘스트 액션, 포크, 모델링되지 않은 `glab api` 요청(읽기 포함), 기타 명령 패밀리 역시 승인이 필요합니다. 지원되는 셸 구문으로 인식된 직접 `glab issue`, `mr`, `repo` 삭제 액션은 `allow_destructive=true`일 때도 DENY를 반환하며, 해당 설정은 GitLab 이슈, 머지 리퀘스트 또는 프로젝트 삭제를 허용하지 않습니다. `status`, `diff`, `add`, `commit`, `branch`, `tag` 같은 로컬 Git 명령은 Git 전역 옵션 없이 호출될 때 정상 실행 대상이 됩니다. 이들의 하위 명령 옵션은 검사되지 않으며, 여기에는 로컬 업스트림 구성을 변경하는 `git branch -u origin/main`도 포함됩니다. 다른 forge 정책을 함께 연결하면 Git 전송에 여전히 승인이 필요할 수 있습니다.

셸 래퍼(wrapper)와 체이닝된 명령은 Windows 셸과 다른 구문에 대해 보수적인 승인 가드를 적용한 공유 POSIX 셸 파서를 사용합니다. 작은따옴표, 백슬래시, 캐럿(`^`), 퍼센트 기호(`%`), 스마트 따옴표, 내장된 `!`, 셸 확장, 따옴표로 묶이지 않은 셸 리디렉션, 모델링되지 않은 ASCII 제어 문자(탭/줄바꿈 제외), 탐지된 CLI 환경 변수 이름은 리터럴 이슈 텍스트에 나타나는 경우를 포함하여 승인이 필요합니다. 환경 가드는 래퍼 해석이나 명령 분류 이전에 원시 명령 세그먼트와 파싱된 토큰 텍스트에서 짧은 옵션에 붙어 있는 이름을 포함해 보호 대상 변수 이름(`HOME`, `PATH`, `XDG_CONFIG_HOME`, `XDG_CONFIG_DIRS`, GitLab 호스트/설정 선택자, `GIT_*` / `GITLAB_*` / `GLAB_*` 및 `LD_*` / `DYLD_*` 접두사, 대소문자 무관 표준 HTTP/프록시 변수, TLS 인증서 선택자, `SSH_ASKPASS`)의 식별자 경계를 검사합니다. 이름은 Windows 조회를 포괄하기 위해 호스트 전반에서 대소문자를 구분하지 않고 매칭됩니다. 이로 인해 `export GIT_CONFIG_COUNT`, `printf -v GIT_CONFIG_COUNT 1`, 심지어 `git commit -m HOME`이나 `git add git_helpers.py` 같은 리터럴 텍스트에 대해서도 보수적으로 ASK하며, 셸 변수의 효과를 해석하지는 않습니다. 공백이 포함된 텍스트에는 일반 큰따옴표를 사용하세요. 큰따옴표로 묶인 리터럴 `<`와 `>`는 일반 텍스트로 유지됩니다. 이러한 가드는 리터럴 GitLab 실행 파일 이름이 없는 명령을 포함하여 명령 인식 및 토큰화 이전에 실행됩니다. 셸 명령 문자열 플래그 뒤에 오는 옵션(예: `bash -c -- ...`)은 승인이 필요합니다. 단독 셸 부정(`!`)은 기반 명령의 판정을 유지합니다. 독립적으로 이해된 명령 세그먼트들 사이에서는 DENY가 ASK보다 우선합니다. `git` 또는 `glab`을 언급하는 인식되지 않은 명령 형식은 승인이 필요합니다. 실행 파일 인식은 대소문자와 `.exe` 접미사 대소문자를 무시합니다. 이는 완전한 cmd.exe 또는 PowerShell 파서가 아닙니다. 이 정책은 명령 텍스트를 검사하며 기존 CLI 설정과 실행 파일이 신뢰할 수 있다고 가정합니다. 여기에는 파일 도구를 통해 작성된 설정과 이전 도구 호출에서 확립된 환경 상태도 포함되며, 임의의 파일 쓰기와 스크립트 효과는 시뮬레이션되지 않습니다. 제거 명령(`env -u`, `unset`)에 포함된 리터럴 보호 대상 변수 이름 역시 승인이 필요합니다. 이 정책은 프로젝트 존재 여부를 확인하거나 구성을 해석하기 위해 GitLab에 연락하지 않습니다. GitLab MCP 도구, 직접 HTTP 클라이언트, GitLab에 접근하는 임의의 스크립트는 적용 범위 밖이므로, 해당 경로에는 추가 제어를 사용하세요. 정책 승인 이후에도 GitLab 계정 권한은 여전히 적용됩니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `hosts` | string[] | `["gitlab.com"]` | 명시적 포트를 포함한 신뢰할 수 있는 GitLab HTTPS 권한(authority) |
| `read_all` | boolean | `true` | 구성된 호스트의 프로젝트 전반에서 지원되는 읽기 허용 |
| `read_repos` | string[] | `[]` | `read_all=false`일 때 읽을 수 있는 프로젝트 |
| `write_repos` | string[] | `[]` | 지원되는 이슈/MR/API 쓰기 및 Git 푸시를 허용하는 프로젝트 |
| `write_branches` | string[] | `[]` | 대소문자를 구분하는 정확한 푸시 및 API 브랜치 삭제 이름; 비어 있으면 모두 허용 |
| `allow_destructive` | boolean | `false` | 쓰기 검사를 통해 명시적 Git ref 및 API 브랜치 삭제 허용; MR 소스 삭제 요청은 여전히 승인 필요 |
| `deny_tag_push` | boolean | `true` | 태그 푸시 차단 |
| `deny_force_push` | boolean | `true` | 강제 플래그 및 강제 접두사 refspec 차단 |
| `shell_tools` | string[] | 모든 하네스 셸 도구 | `command` 인자를 검사할 도구 |
| `deny_reason` | string | `GitLab operation blocked by policy.` | DENY 설명의 접두사 |

```yaml
gitlab_access:
  type: function
  handler: omnigent.policies.builtins.gitlab.gitlab_policy
  factory_params:
    hosts:
      - gitlab.example.com
    read_all: false
    read_repos:
      - https://gitlab.example.com/team/app
    write_repos:
      - https://gitlab.example.com/team/app
```

이 구성에서 `glab issue create -R https://gitlab.example.com/team/app -t Fix -d Details`는 이 정책에 의해 허용되고, `team/other`에 대한 동일한 쓰기는 거부(DENY)되며, `git push origin feature` 또는 불완전한 `glab mr create`는 승인을 요청(ASK)합니다. `refs/heads/main`으로의 푸시는 차단하면서 `git push https://gitlab.example.com/team/app HEAD:refs/heads/feature` 같은 푸시를 허용하려면 `write_branches: [feature]`를 추가하세요.

다음 명시적 동일 프로젝트 MR 생성도 허용됩니다:

```sh
glab mr create -R https://gitlab.example.com/team/app -H https://gitlab.example.com/team/app -s feature -b main -t Fix -d Details --remove-source-branch=false --allow-collaboration=false
```

### Google Workspace

#### `gdrive_policy`

Google Drive / Docs / Sheets / Slides 접근을 제어합니다. 쓰기는 현재 세션에서 에이전트가 생성한 파일과 명시적으로 허용된 파일로 제한됩니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `read_all` | boolean | `true` | 모든 읽기 허용 |
| `read_files` | string[] | `[]` | `read_all`이 false일 때 읽을 수 있는 파일 ID 또는 URL |
| `allow_create` | boolean | `false` | 새 파일 생성 허용 |
| `write_files` | string[] | `[]` | 항상 쓸 수 있는 파일 ID 또는 URL |
| `comment_files` | string[] | `[]` | 에이전트가 댓글을 달 수 있는 파일 ID 또는 URL |
| `tool_prefixes` | string[] | `["mcp__google__", "google__"]` | 매칭할 도구 이름 접두사 |

#### `gmail_policy`

Gmail 접근을 제어합니다. 기본값은 읽기 + 초안(draft) 허용, 전송(send) 불가입니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `allow_read` | boolean | `true` | 메일 읽기 허용 |
| `allow_send` | boolean | `false` | 메일 전송 허용 |
| `allow_drafts` | boolean | `true` | 자신의 초안 생성/편집 허용 |
| `allow_modify` | boolean | `false` | 메시지 수정(레이블, 휴지통) 허용 |
| `tool_prefixes` | string[] | `["mcp__google__", "google__"]` | 도구 이름 접두사 |

#### `gcalendar_policy`

Google Calendar 접근을 제어합니다. 기본값은 읽기 전용입니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `allow_read` | boolean | `true` | 캘린더/일정 읽기 허용 |
| `allow_create_events` | boolean | `false` | 일정 생성 허용 |
| `allow_modify_events` | boolean | `false` | 일정 업데이트/삭제 허용 |
| `tool_prefixes` | string[] | `["mcp__google__", "google__"]` | 도구 이름 접두사 |

### 작업 디렉터리 (Working directory)

#### `block_working_dir_changes`

작업 디렉터리를 변경하는 셸 명령(`cd`, `pushd`, `git -C`)이나 git worktree를 관리하는 명령을 차단합니다. 단순한 우회를 방지하기 위해 체이닝되거나 래핑된 명령을 파싱합니다.

셸 주석, 히어 도큐먼트(히어 스트링 포함), 줄 연속, 명령 치환은 파서가 이를 신뢰성 있게 분류할 수 없으므로 구성된 `action`을 따릅니다. 이는 눈에 보이는 명령이 디렉터리를 변경하지 않는 경우에도 적용됩니다. ANSI-C(`$'...'`) 및 로케일별(`$"..."`) 따옴표 처리 역시 이 액션을 따르며, 일반적인 작은따옴표 또는 이스케이프된 리터럴 구분자는 그대로 인자로 유지됩니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `block_cd` | boolean | `true` | cd/chdir/pushd/popd 및 git -C 차단 |
| `block_worktree` | boolean | `true` | git worktree add/move/remove 차단 |
| `allowed_dirs` | string[] | `[]` | cd로 이동할 수 있는 디렉터리 (하위 디렉터리 포함) |
| `action` | string | `"deny"` | 게이팅된 명령에 대한 판정 (`deny` 또는 `ask`) |
| `shell_tools` | string[] | `["sys_os_shell"]` | 파싱할 셸 도구 |

### 위험 점수 (Risk score)

#### `risk_score_policy`

도구 호출과 민감 데이터 레이블로부터 세션별 위험 점수를 누적합니다. 점수가 임계값을 초과하면 보호 대상(guarded) 도구를 ASK 또는 DENY로 격상합니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `threshold` | integer | `50` | 보호 대상 도구가 격상되는 점수 |
| `tool_points` | object | `{}` | 도구 이름과 점수 매핑, 예: `{"web_search": 10}` |
| `sensitive_labels` | object | `{}` | 데이터 분류 레이블과 점수 매핑, 예: `{"Highly Confidential": 30}` |
| `guarded_tools` | string[] | `[]` | 점수가 임계값에 도달했을 때 게이팅되는 도구 |
| `escalate_action` | string | `"ASK"` | 임계값을 넘은 보호 대상 도구에 대한 판정 |
| `initial_scores_by_actor` | object | `{}` | 액터 이메일별 시작 점수 오프셋 |
| `state_key` | string | `"risk_score"` | 누적 점수를 저장하는 세션 상태 키 |

### 라우팅 (Routing)

#### `deny_trivial_to_expensive_model`

서버 LLM을 사용해 사용자 메시지를 TRIVIAL 또는 COMPLEX로 분류합니다. 사소한(trivial) 작업이 고가 모델을 사용하는 것을 거부(DENY)합니다. 서버에 `llm:` 설정 블록이 있어야 합니다.

| 매개변수 | 유형 | 기본값 | 설명 |
|----------|------|--------|------|
| `expensive_models` | string[] | (필수) | 게이팅할 모델 ID, 예: `["databricks-claude-opus-4-6"]` |
| `classification_prompt` | string | (내장 기본값) | 분류기를 위한 시스템 지침 |

```yaml
# server_config.yaml
llm:
  model: databricks-gpt-5-4-mini

policies:
  deny_trivial_opus:
    type: function
    handler: omnigent.policies.builtins.routing.deny_trivial_to_expensive_model
    factory_params:
      expensive_models:
        - databricks-claude-opus-4-6
```

---

## 커스텀 정책 작성

### 정책 함수 인터페이스

정책 함수는 이벤트 딕셔너리를 받아 응답 딕셔너리(또는 기권할 경우 `None`)를 반환합니다.

```python
from omnigent.policies.schema import PolicyEvent, PolicyResponse

def my_policy(event: PolicyEvent) -> PolicyResponse | None:
    if event["type"] != "tool_call":
        return None  # abstain on non-tool phases
    tool = event["data"]["name"]
    if tool == "dangerous_tool":
        return {"result": "DENY", "reason": "This tool is blocked."}
    return {"result": "ALLOW"}
```

### 응답 세그먼트와 `turn_final`

`response` 정책은 `event["data"]`로 어시스턴트 텍스트를 수신합니다. 러너가 릴레이하는(runner-relayed) 세션에서는 도구 호출 전의 진행 텍스트를 포함하여 비어 있지 않은 각 텍스트 세그먼트가 영속화되기 전에 실행됩니다. 완료 시점에만 수행해야 하는 작업을 결정하려면 `event["context"]["turn_final"]`을 사용하세요:

| 값 | 의미 |
|----|------|
| `True` | 성공적으로 완료된 릴레이 턴의 마지막 텍스트 세그먼트. |
| `False` | 중간 세그먼트이거나, 실패, 취소 또는 미완료된 릴레이 턴의 텍스트. |
| `None` | 호출 경로가 세그먼트를 구분하지 않음. `response` 단계 밖에서도 사용됨. |

응답 정책 내에서는 `None`을 전달하는 호출자의 기존 동작을 유지하기 위해 명시적인 `False`만 건너뛰세요. `None`은 성공적인 완료를 단언하지 않습니다. 예:

```python
from omnigent.policies.schema import PolicyEvent, PolicyResponse

def count_responses(event: PolicyEvent) -> PolicyResponse | None:
    if event["type"] != "response":
        return None
    if event.get("context", {}).get("turn_final") is False:
        return None
    return {
        "result": "ALLOW",
        "state_updates": [{"key": "responses", "action": "increment", "value": 1}],
    }
```

콘텐츠 검사는 `False`로 표시된 세그먼트를 포함해 모든 세그먼트를 검사해야 합니다. 릴레이는 빈 세그먼트와 공백만 있는 세그먼트를 건너뛰므로, 후속 텍스트 없이 도구 호출로 끝나는 턴에는 최종 response-policy 호출이 없습니다. `turn_final`은 현재 평가를 설명할 뿐, 턴당 콜백 1회를 보장하지는 않습니다.

### 팩토리 형식

구성이 필요한 정책의 경우 팩토리 — 매개변수를 받아 실제 평가자를 반환하는 함수 — 를 작성하세요:

```python
def block_domains(blocked_domains: list[str]) -> callable:
    blocked = frozenset(d.lower() for d in blocked_domains)

    def evaluate(event: PolicyEvent) -> PolicyResponse | None:
        if event["type"] != "tool_call" or event["target"] != "web_fetch":
            return None
        url = event["data"]["arguments"].get("url", "")
        for domain in blocked:
            if domain in url.lower():
                return {"result": "DENY", "reason": f"Domain {domain} is blocked."}
        return {"result": "ALLOW"}

    return evaluate
```

### 이벤트 및 응답 예시

정책 콜러블에 전달되는 **이벤트 딕셔너리** (`tool_call` 단계 예시):

```json
{
  "type": "tool_call",
  "target": "sys_os_shell",
  "data": {
    "name": "sys_os_shell",
    "arguments": {"command": "rm -rf /tmp/data"}
  },
  "context": {
    "actor": {"run_as": "alice@example.com", "client_id": "oauth_abc"},
    "usage": {
      "input_tokens": 1520,
      "output_tokens": 340,
      "total_tokens": 1860,
      "total_cost_usd": 0.012
    }
  },
  "session_state": {"call_count": 5},
  "request_data": null
}
```

정책 콜러블이 반환하는 **응답 딕셔너리**:

```json
{
  "result": "DENY",
  "reason": "Destructive shell command blocked.",
  "state_updates": [
    {"key": "call_count", "action": "increment", "value": 1}
  ]
}
```

`result`만이 필수 필드입니다. 유효한 값은 `"ALLOW"`, `"DENY"`, `"ASK"`입니다. 기권하려면 `None`을 반환하세요.

`state_updates`는 네 가지 액션을 지원합니다: `"set"`, `"increment"`, `"delete"`, `"append"`.

### 정책을 검색 가능하게 만들기

커스텀 정책이 UI에 나타나도록 하려면 모듈에서 `POLICY_REGISTRY` 리스트를 내보내세요:

```python
# myorg/policies.py

POLICY_REGISTRY = [
    {
        "handler": "myorg.policies.block_domains",
        "kind": "factory",
        "name": "Block Domains",
        "description": "Block web access to specific domains.",
        "params_schema": {
            "type": "object",
            "properties": {
                "blocked_domains": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Domains to block"
                }
            },
            "required": ["blocked_domains"]
        }
    }
]
```

그런 다음 서버 설정에 모듈을 등록하세요:

```yaml
policy_modules:
  - myorg.policies
```

---

## 부록: 관리자 정책 REST API

서버를 시작한 후, 관리자는 다음 엔드포인트를 통해 런타임에 기본 정책을 관리할 수 있습니다:

```bash
# Create a server-wide policy
curl -X POST http://localhost:6767/v1/policies \
  -H "Content-Type: application/json" \
  -d '{
    "name": "global_rate_limit",
    "type": "python",
    "handler": "omnigent.policies.builtins.safety.max_tool_calls_per_session",
    "factory_params": {"limit": 200}
  }'
```

| 메서드 | 엔드포인트 | 설명 |
|--------|------------|------|
| `POST` | `/v1/policies` | 기본 정책 생성 |
| `GET` | `/v1/policies` | 모든 기본 정책 나열 |
| `GET` | `/v1/policies/{policy_id}` | 특정 정책 조회 |
| `PATCH` | `/v1/policies/{policy_id}` | 업데이트 (name, handler, enabled) |
| `DELETE` | `/v1/policies/{policy_id}` | 정책 제거 |

`GET /v1/policy-registry`는 매개변수 스키마와 함께 검색 가능한 모든 정책을 나열합니다 -- 관리자 UI를 구축할 때 유용합니다.
