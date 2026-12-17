# Agent Image 명세

**에이전트 이미지(agent image)**는 에이전트의 정체성, 지시사항(instructions), LLM 구성, 도구, 스킬(skills), 그리고 선택적으로 서브 에이전트(sub-agents)까지 완전히 기술하는 디렉터리입니다. 이는 자체 완결적이고 이식 가능한 아티팩트입니다. 서버는 이를 tarball로 저장하며, spec 레이어는 이를 추출하여 타입이 지정된 `AgentSpec`으로 파싱합니다.

이 문서는 해당 형식을 정의합니다. `spec/` 모듈(`types.py`, `parser.py`, `validator.py`, `tar_utils.py`)이 권위 있는 정본 구현입니다.

---

## 디렉터리 레이아웃

```
my-agent/
├── config.yaml          required — LLM config, interaction contract, tools
├── AGENTS.md            optional — agent identity and behavior instructions
├── skills/              optional — agent skills
│   └── <dir>/           free-form; the skill's name comes from SKILL.md
│       └── SKILL.md
├── tools/               optional — packaged tools
│   ├── python/          local Python tools (auto-discovered)
│   │   └── *.py
│   ├── typescript/      local TypeScript tools (auto-discovered)
│   │   └── *.ts
│   └── mcp/             MCP server declarations
│       └── *.yaml
└── agents/              optional — sub-agent images (recursive)
    └── <dir>/           free-form; the sub-agent's name comes from config.yaml
        ├── config.yaml
        └── ...
```

위에 나열되지 않은 모든 파일이나 디렉터리는 파서에 의해 무시됩니다.

---

## config.yaml

유일한 필수 파일입니다. `spec_version`을 제외한 모든 최상위 키는 선택 사항입니다.

```yaml
spec_version: 1               # required; must be 1

name: my-agent                # display name
description: Does X and Y.   # optional free-form description
instructions: AGENTS.md       # inline text or path to file (default: AGENTS.md)

llm:
  model: openai/gpt-5.4       # required if llm block present; LiteLLM format
                              # examples: openai/gpt-5.4, openai/o4-mini,
                              #   anthropic/claude-opus-4-6,
                              #   google/gemini-2.5-pro
  max_completion_tokens: 4096 # optional; caps total output including reasoning tokens
  reasoning_effort: medium    # optional; low | medium | high | xhigh
                              # back-compat alias — prefer executor.reasoning_effort

interaction:
  conversational: true        # maintain history across turns (default: true)
  modalities:
    input: [text, image, file]  # default: [text]
    output: [text]              # default: [text]

tools:
  agents:                     # sub-agents this agent is allowed to call
    - researcher              # the sub-agent's declared name (see agents/)

params:                       # arbitrary key-value; readable by skills and tools
  max_results: 10             # not interpreted by the runtime
  prefer_recent: true
```

### `interaction` 축

| 필드 | 의미 | 처리 주체 |
|---|---|---|
| `conversational` | 런타임이 턴 기록을 유지함; 프론트엔드가 채팅 스레드를 표시함 | 런타임 + 프론트엔드 |
| `modalities` | 에이전트가 지원하는 입력/출력 콘텐츠 타입 | 프론트엔드 |

모든 에이전트는 중단 가능(interruptible)하며 스트리밍을 지원합니다 — 두 기능 모두 에이전트 구성과 관계없이 런타임에서 항상 제공됩니다.

### `interaction.modalities`

에이전트가 수락하고 생성하는 콘텐츠 타입을 선언합니다. 블록 전체를 생략하면 `input: [text], output: [text]`와 동일합니다. 한쪽만 생략하면 해당 쪽의 기본값은 `[text]`가 됩니다.

**지원되는 입력 모달리티:**

| 값 | 의미 |
|---|---|
| `text` | 일반 텍스트 (항상 기본 기준선) |
| `image` | 비전(vision)을 통해 처리되는 이미지 (jpg, png 등) |
| `audio` | 오디오 입력 |
| `video` | 비디오 입력 |
| `file` | 문서 이해(document understanding)를 통해 처리되는 문서/데이터 파일 (PDF, docx, csv, 코드) |

**지원되는 출력 모달리티:**

| 값 | 의미 |
|---|---|
| `text` | 텍스트 응답 (항상 기본 기준선) |
| `image` | 생성된 이미지 |
| `audio` | 생성된 음성 / 오디오 |

`file`은 v1에서 지원되는 출력 모달리티가 아닙니다(아래 Not Yet 참조).

프론트엔드는 파일 업로드 버튼, 이미지 선택기, 오디오 녹음기 등 어떤 UI 어포던스(affordance)를 표시할지 결정하는 데 모달리티를 사용합니다. 런타임은 기반 모델이 요청된 모달리티를 실제로 지원하는지 검증하는 데 이를 사용합니다.

### `tools.agents`

이 에이전트가 호출할 수 있도록 허용된 서브 에이전트를 선언합니다. 여기에 나열된 모든 이름은 `agents/` 아래에서 검색된 서브 에이전트의 `name`과 일치해야 합니다. 해당 이름은 서브 에이전트 자체의 `config.yaml`에 선언된 이름이며, 디렉터리 이름과 같을 필요는 없습니다 — 예를 들어 `agents/web-researcher/config.yaml`이 `name: researcher`를 선언하고 `tools.agents`에 `researcher`를 나열할 수 있습니다.

여전히 디렉터리는 서브 에이전트의 에셋이 해석되는 기준입니다: 해당 서브 에이전트의 스킬, 로컬 도구 및 중첩된 `agents/`는 부모가 아닌 자체 디렉터리에서 읽힙니다. 에이전트를 `tools.agents`에 나열하는 것만으로 호출하기에 충분하며, 추가적인 builtin 선언은 필요하지 않습니다.

### `tools.builtins`

omnigent가 제공하는 내장 도구를 활성화합니다. 각 항목은 일반 문자열(도구 이름, 구성 불필요)이거나 `name` 및 도구별 구성 필드(API 키, 엔진 ID 등)가 포함된 딕셔너리입니다:

```yaml
tools:
  builtins:
    - web_search                           # string — auto-detects backend
    - name: web_search                     # dict — explicit Google config
      api_key: ${GOOGLE_SEARCH_API_KEY}
      engine_id: ${GOOGLE_SEARCH_ENGINE_ID}
    - name: web_search                     # dict — explicit Perplexity
      search_provider: perplexity
      api_key: ${PERPLEXITY_API_KEY}
    - name: web_search                     # dict — explicit Nimble
      search_provider: nimble
      api_key: ${NIMBLE_API_KEY}
      # optional: max_results (1-100, default 5); search_depth (lite | deep)
```

키는 하드코딩하거나 `${ENV_VAR}` 참조를 사용할 수 있습니다(런타임에 서버가 아니라 배포 시점에 클라이언트가 해석함 — spec은 자체 완결적임).

**`web_search` 백엔드 선택:**

- **OpenAI 모델:** `web_search`는 구성 없이 자동으로 작동합니다 — OpenAI의 네이티브 `web_search_preview`(서버 측)를 사용합니다. builtins에 `- web_search`만 추가하면 됩니다.
- **기타 모델:** 자격 증명과 함께 `search_provider`를 `"google"`, `"perplexity"`, 또는 `"nimble"`로 설정해야 합니다. 모든 구성은 spec에서 가져옵니다(환경 변수 폴백 없음).
- **Nimble** (`search_provider: nimble`): Nimble의 AI 검색 API에서 순위가 매겨진 제목, URL 및 스니펫 목록을 반환합니다. `api_key`가 필요하며, 선택적으로 `max_results`(1-100, 기본값 5)와 `search_depth`(`lite` 기본값, 또는 `deep`)를 지정할 수 있습니다. 모든 비-OpenAI 모델에서 작동합니다.

**`web_fetch` — 구성 불필요(zero-config) 웹 리서치:** 일반 HTTP를 사용하여 웹을 검색하고 페이지를 가져오는 `terminal_run`을 갖춘 내부 서브 에이전트를 생성합니다. API 키가 필요하지 않으며 모든 모델 프로바이더에서 작동합니다. 서브 에이전트는 부모의 LLM 모델과 자격 증명을 상속받습니다. 기본 `llm` 실행기(executor)에서만 작동합니다.

```yaml
tools:
  builtins:
    - web_fetch                            # no config needed
```

**`web_read` — 한 페이지의 콘텐츠를 깔끔한 마크다운으로 읽기:** 일반 `web_fetch`가 빈 페이지나 오류 페이지를 반환하는 경우, JavaScript를 렌더링하는(그리고 키가 필요한 백엔드에서는 더 높은 안정성을 위해 관리형 검색을 사용하는) 관리형 검색 백엔드를 통해 단일 URL의 콘텐츠를 가져옵니다. 이미 알고 있는 특정 URL을 읽을 때 사용하고, URL을 먼저 찾으려면 `web_search`를 사용하십시오. 백엔드는 `read_provider`를 통해 명시적으로 선택합니다(기본값 없음, 환경 변수 폴백 없음).

```yaml
tools:
  builtins:
    - name: web_read
      read_provider: jina                # keyless (rate-limited); cheap default
    - name: web_read
      read_provider: nimble              # browser-rendered; keyed
      api_key: ${NIMBLE_API_KEY}
      # optional: driver (auto | vx8 default | vx10 | vx12, + -pro variants | vx6 plain HTTP); output_format (markdown | html)
    - name: web_read
      read_provider: firecrawl           # LLM-native markdown, self-hostable; keyed
      api_key: ${FIRECRAWL_API_KEY}
      # optional: proxy (basic | enhanced | auto default)
```

- **`jina`** — Jina Reader. 기본적으로 키가 필요 없습니다(`api_key`는 속도 제한만 완화함). 공개 페이지에 대해 빠르고 저렴하며, 세 가지 중 가장 가볍습니다.
- **`nimble`** — Nimble Web API. JavaScript가 많은 페이지에서 더 높은 안정성을 위해 브라우저로 렌더링합니다. `api_key`가 필요합니다. 드라이버(Nimble의 문서화된 집합 기준): `vx8`(기본값, JS 렌더링), 상위 티어 `vx10` / `vx12` 및 그 `-pro` 변형, `auto`(Nimble이 도메인별로 선택 및 에스컬레이션), 그리고 일반 HTTP 티어 `vx6` / `media-vx6` / `fast-vx6`.
- **`firecrawl`** — Firecrawl. LLM 네이티브 마크다운, 자체 호스팅 가능. `api_key`가 필요합니다. 단계적 프록시 티어를 지원합니다.

`web_read`는 단일 페이지만 읽으며 크롤러가 아닙니다. 또한 속도 제한이 있거나 유료인 백엔드를 호출하므로 에이전트는 신중하게 사용해야 합니다. 인증되지 않은 공개 URL(http/https)만 지원하며, 로그인이나 유료 장벽(paywall)에는 접근하지 않습니다. 자세한 내용은 도구의 "Responsible use" 안내를 참조하십시오.

---

## 지시사항(Instructions)

시스템 프롬프트에 주입되는 자유 형식 텍스트입니다. 성격, 제약 조건 및 행동 지침을 정의합니다.

`config.yaml`의 `instructions` 키는 지시사항의 출처를 제어합니다:

| `instructions` 값 | 동작 |
|---|---|
| *(생략됨)* | 에이전트 루트에 `AGENTS.md`가 있으면 해당 파일 읽기 |
| `path/to/file.md` | 에이전트 루트를 기준으로 해당 경로의 파일 읽기 |
| `"You are a helpful assistant."` | 문자열을 인라인 지시사항으로 사용 |

해석 방식: 값이 에이전트 루트 기준 기존 파일과 일치하면 파일 콘텐츠를 사용합니다. 그렇지 않으면 해당 값을 인라인 텍스트로 취급합니다.

```markdown
You are a research assistant. Always cite sources. Ask one clarifying
question before diving in. When unsure, say so.
```

기계적으로 파싱되지 않으며, 전체 내용(파일 또는 인라인)이 지시사항으로 모델에 전달됩니다. 선택 사항이며, 없으면 모델은 에이전트 수준 시스템 프롬프트를 받지 않습니다(API의 요청별 `instructions`는 여전히 적용됨).

이는 시스템 프롬프트에서 이식 가능하고 사용자가 작성하는 부분입니다. 런타임에 Omnigent는 에이전트 수준 및 요청별 지시사항 뒤에 프레임워크 소유의 소규모 수명 주기 또는 메타데이터 지시사항을 추가할 수 있습니다. 이러한 추가 사항은 `AgentSpec`의 일부가 아니며 에이전트 이미지에 인코딩되어서는 안 됩니다.

---

## 스킬(Skills) — `skills/<dir>/SKILL.md`

스킬은 에이전트가 필요할 때(on demand) 로드할 수 있는 명명된 지시사항 묶음입니다. 각 스킬은 `skills/` 아래의 자체 하위 디렉터리에 위치합니다. 디렉터리 이름은 자유 형식이며, 스킬의 정체성은 프런트매터(frontmatter)의 `name`에서 오며 둘이 일치할 필요는 없습니다.

```markdown
---
name: deep-search
description: Search the web and arxiv for sources on a topic.
---

When asked to research a topic:
1. Use search.web for general context.
2. Use arxiv.search for academic papers.
3. Collect at least 3 sources before synthesizing.
```

**프런트매터 필드:**

| 필드 | 필수 여부 | 제약 조건 |
|---|---|---|
| `name` | 예 | 최대 64자; 소문자 알파벳, 숫자, 하이픈; 디렉터리 이름과 일치할 필요 없음 |
| `description` | 예 | 최대 1024자; 이 스킬을 언제 사용할지에 대한 한 줄 설명 |

프런트매터 이후의 모든 내용은 모델에 전달되는 마크다운 콘텐츠입니다.

---

## MCP 도구 — `tools/mcp/<name>.yaml`

에이전트가 사용할 수 있는 MCP 서버를 선언합니다.

HTTP (SSE) 전송(transport)만 지원됩니다.

```yaml
name: my-service
description: Internal service tools.
url: http://localhost:9000/mcp
headers:                      # optional headers
  Authorization: Bearer ${API_KEY}
```

**필수 필드:** `name`, `transport`, `url`

**선택 필드:**

| 필드 | 타입 | 기본값 | 비고 |
|---|---|---|---|
| `description` | string | *(없음)* | 사람이 읽을 수 있는 요약 |
| `headers` | map | `{}` | HTTP 헤더; `${ENV_VAR}` 확장 지원 |
| `timeout` | int (seconds) | *(아래 참조)* | 도구별 타임아웃 재정의; `None`이면 `tools.timeout` 상속 |
| `retry` | object | *(아래 참조)* | 도구별 재시도 재정의; `None`이면 `tools.retry` 상속 |

**타임아웃 기본값:** `timeout`이 생략되거나(`None`) 지정되지 않으면 MCP SDK 기본값이 적용됩니다: 초기 HTTP 연결 핸드셰이크에 **5초**, 각 SSE 이벤트 읽기에 **300초(5분)**. 명시적인 `timeout`을 설정하면 두 값 모두 동일한 초 수로 재정의됩니다.

**보안 참고 — 업로드된 번들에 대해서는 `${VAR}`가 확장되지 않음:**
MCP `url`, `headers`, `env` 및 연결 블록의 ``${VAR}`` 참조는 클라이언트 / 등록 경계(`omnigent.cli._resolve_bundle_env_vars`)에서 spec 작성자 *본인*의 환경에 대해 해석되며, 테넌트가 업로드한(세션 범위) 번들에 대해 런타임에 서버나 러너가 해석하지는 않습니다. 업로드된 spec의 ``${VAR}``를 서버 프로세스 환경에 대해 확장하면 모든 테넌트가 공격자 URL을 가리키는 헤더에 서버 측 비밀을 참조하여 유출할 수 있게 됩니다(W7-3). 운영자가 작성한 템플릿 에이전트(`--agent`, 내장 에이전트; `Agent.operator_authored`)만 서버 측에서 확장됩니다.

**보안 참고 — SSRF 위험:** omnigent 서버는 구성된 `url`로 아웃바운드 HTTP 요청을 보냅니다. 현재 애플리케이션 수준의 URL 검증(예: 사설 IP 또는 클라우드 메타데이터 엔드포인트 차단)은 없습니다. 멀티 테넌트 또는 신뢰할 수 없는 번들 환경에서는 네트워크 수준의 제어(egress proxy, 네트워크 정책)를 사용하여 서버 프로세스가 도달할 수 있는 대상을 제한하십시오.

---

## 로컬 도구 — `tools/python/*.py` / `tools/typescript/*.ts`

`tools/python/` 및 `tools/typescript/` 아래의 Python 및 TypeScript 파일은 자동으로 검색(auto-discovered)됩니다. 도구 이름은 파일 이름에서 파생됩니다(`arxiv_search.py` → `arxiv.search`).

런타임은 이러한 파일을 로드하고 공개 함수를 도구로 노출합니다. 스키마는 타입 힌트와 docstring에서 추론됩니다. 정확한 로딩 규칙은 런타임 문서를 참조하십시오.

---

## 서브 에이전트(Sub-agents) — `agents/<dir>/`

`agents/` 아래의 각 하위 디렉터리는 그 자체로 완전한 에이전트 이미지입니다(재귀적). 부모는 각 서브 에이전트의 선언된 `name`을 사용하여 `tools.agents`를 통해 호출할 수 있는 서브 에이전트를 선언하며, 서브 에이전트가 속한 디렉터리는 다를 수 있습니다.

```
parent/
├── config.yaml          tools.agents: [researcher, critic]
└── agents/
    ├── researcher/      config.yaml declares name: researcher
    │   ├── config.yaml
    │   └── skills/
    └── code-critic/     config.yaml declares name: critic
        ├── config.yaml  (directory and name differ — both resolve fine)
        └── skills/
```

**해석 규칙:**

1. 호출되는 이름은 반드시 `tools.agents`에 나타나야 하며, 나열되지 않은 이름은 호출 시점에 거부됩니다.
2. 런타임은 호출하는 에이전트 자체의 `agents/` 아래에서 검색된 서브 에이전트들에 대해 해당 이름을 해석합니다 — 각 서브 에이전트의 선언된 `name`과 일치시키며, 이는 디렉터리 이름과 같을 필요가 없습니다. 해당 서브 에이전트가 파싱된 디렉터리가 그 서브 에이전트의 스킬, 로컬 도구 및 중첩된 `agents/`가 로드되는 기준이 됩니다. 전역 레지스트리나 부모 디렉터리 탐색(parent-walking)은 없습니다.
3. 서브 에이전트는 기본적으로 격리됩니다 — 자체 `config.yaml`에 선언된 도구만 볼 수 있습니다. 도구 상속은 v1에서 지원되지 않습니다.
4. 각 서브 에이전트 호출은 부모 스팬 아래에 자체 트레이스 스팬을 생성합니다.

---

## 검증 규칙

검증기(`validator.py`)는 다음을 강제합니다:

- `spec_version`은 반드시 `1`이어야 함
- `llm` 블록이 존재하는 경우 `llm.model`이 반드시 존재해야 함
- 스킬 `name`: 최대 64자, 패턴 `[a-z0-9-]+`
- 스킬 `description`: 최대 1024자
- MCP 구성에는 `transport: http`와 비어 있지 않은 `url`이 반드시 있어야 함(형식이 아니라 존재 여부 확인)
- `skills/` 전반에 걸쳐 중복된 스킬 이름이 없어야 함
- `tools/mcp/`, `tools/python/` 및 `tools/typescript/` 전반에 걸쳐 중복된 도구 이름이 없어야 함
- `tools.agents`의 모든 이름은 `agents/` 아래에서 검색된 서브 에이전트의 선언된 `name`이어야 함(디렉터리 이름은 다를 수 있음)

---

## 주요 설계 결정

- **순수 파일시스템 레이어.** `spec/` 모듈은 `Path`를 받아 `AgentSpec`을 반환합니다. 네트워크, 데이터베이스, 스토리지 인식이 없습니다. 서버(번들 업로드/추출)는 파싱과 분리되어 있습니다.

- **에이전트를 나열하는 것만으로 호출 가능.** 명시적인 `agent.call` 내장 도구가 필요하지 않습니다. 이름이 `tools.agents`에 나타나면 런타임이 자동으로 호출 가능한 도구로 노출합니다.

- **허용 목록(Allowlist)만 지원.** `tools.agents`에 나열되지 않은 에이전트는 호출 시점에 거부됩니다. v1에서는 거부 목록(denylist)이나 와일드카드를 지원하지 않습니다.

- **서브 에이전트 격리.** 각 서브 에이전트는 자체 도구만 볼 수 있습니다. v1에서는 부모로부터의 도구 상속이 없습니다.

- **일반 데이터클래스.** `AgentSpec` 및 관련 타입은 ORM 모델이 아닌 데이터클래스입니다. 이 레이어에는 데이터베이스 인식이 없습니다.

---

## 아직 미구현(Not Yet)

- **`interaction.schema`** — 에이전트를 위한 구조화된 I/O 계약입니다. 존재하는 경우 런타임은 선언된 필드 타입에 대해 입력과 출력을 검증합니다. 현재는 연기되었으며, 모든 에이전트는 지금으로서는 비구조화된 채팅 I/O를 기본으로 사용합니다.

  계획된 형태:
  ```yaml
  interaction:
    schema:
      types:                    # reusable custom type definitions
        my_type:
          field_a: string
          field_b: int?
      inputs:                   # input validation schema (field: type)
        message: string
      outputs:                  # output validation schema (field: type)
        reply: markdown
        sources: list[my_type]
  ```

  내장 필드 타입: `string`, `int`, `float`, `bool`, `markdown`, `url`, `datetime`, `code`, `json`(탈출구), `list[T]`, `T?`(선택적). `schema.types` 아래에 정의된 사용자 지정 타입은 내장 타입이 유효한 곳이라면 어디든 재사용할 수 있습니다. `interaction` 아래에 중첩한 근거는 프론트엔드와 런타임이 하나의 블록에서 실행 의미론과 I/O 형태를 모두 읽어야 하기 때문입니다.

- **타입 상속** — `schema.types` 내에서 내장 타입을 확장하기 위한 `base: citation`. v1에서는 모든 타입이 평면(flat)입니다.

- **`agent.map` / `agent.spawn`** — 서브 에이전트에 대한 배치 및 병렬 팬아웃(fan-out). v2로 연기되었습니다.

- **내장 도구: `search.web`, `code.execute`** — 표준화된 런타임 제공 도구입니다. 인터페이스와 가용성은 곧 정의될 예정입니다. 장기 메모리(Long-term memory)는 `tool_groups.memory` 그룹의 `memory_*` 도구로 제공되며 서버별로 선택 활성화(opt-in)됩니다(`docs/AGENT_YAML_SPEC.md` 참조).

- **메모리 정책 선언** — 동의 힌트 및 범위 선언을 위한 `memory:` 블록. v1에서 메모리는 순수하게 도구 차원의 관심사입니다.

- **서브 에이전트에 대한 `when:` 라우팅 힌트** — 각 서브 에이전트를 언제 호출해야 하는지 설명하는 `tools.agents` 항목의 선언적 힌트. v1에서는 스킬 콘텐츠가 라우팅을 처리합니다.

- **서브 에이전트용 도구 상속** — 제한된 도구 허용 목록을 서브 에이전트로 전달하기 위한 `inherit_tools: true`. v1에서는 격리만이 유일한 모델입니다.

- **스킬 버전 관리** — `spec_version: 1` 이외에 스킬이나 전체 이미지에 대한 버전 번호 부여.

- **`interruptible` 플래그** — v1에서는 모든 에이전트가 중단 가능합니다. 부분 결과 의미론과 체크포인트에서 재개 기능을 갖춘 에이전트별 플래그가 나중에 추가될 수 있습니다.

- **`streaming` 플래그** — v1에서는 모든 에이전트가 스트리밍을 지원합니다. 비스트리밍 에이전트가 의미 있는 사용 사례가 될 경우 나중에 에이전트별 플래그가 추가될 수 있습니다.

- **`conversational: false`** — 런타임이 턴 간 기록을 유지하지 않는 상태 비저장(stateless) 단일 턴 모드입니다. v1에서는 모든 에이전트가 대화형(conversational)이며, 필드는 spec에 정의되어 있지만 현재로서는 `true`만 지원됩니다.

- **`file` 출력 모달리티** — 에이전트가 다운로드 가능한 파일을 출력으로 생성하는 기능입니다. v1에서 출력 모달리티는 `text`, `image`, `audio`로 제한됩니다.

- **유연한 스킬 콘텐츠 소스** — `instructions`가 인라인 텍스트나 파일 참조가 될 수 있는 것과 유사하게, 스킬도 `skills/<dir>/SKILL.md`를 요구하는 대신 임의의 파일을 가리키는 `instructions` 키를 지원할 수 있습니다. `config.yaml`에 직접 스킬 텍스트를 인라인으로 작성하는 것도 지원해야 하는지는 미결 질문입니다 — 이는 단순한 단일 스킬 에이전트에서의 편의성과 검색 가능성/관심사 분리 간의 트레이드오프입니다. v1에서는 스킬이 반드시 `skills/<dir>/SKILL.md`에 위치해야 합니다.

- **도구 환경 선언** — Python 도구를 위한 `requirements.txt`나 TypeScript를 위한 `package.json` 등 로컬 도구의 의존성을 지정하는 기능입니다. 현재 런타임은 의존성이 실행 환경에 미리 설치되어 있다고 가정합니다.
