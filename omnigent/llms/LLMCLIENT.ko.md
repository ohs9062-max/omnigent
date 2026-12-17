# LLM Client 설계

## 개요

`llms/` 모듈은 litellm을 대체하는 클라이언트 측 멀티 프로바이더 LLM SDK입니다. 공개 인터페이스로 **OpenAI Responses API**를 제공하며, 지원되는 모든 LLM 프로바이더로 요청을 라우팅합니다. 내부적으로는 **링구아 프랑카(lingua franca)로 Chat Completions**를 사용하며, 각 프로바이더 어댑터가 Chat Completions 형식과 프로바이더의 네이티브 API 간을 변환합니다.

변환 로직은 MLflow AI Gateway 어댑터(master + TomeHirata의 프로바이더 PR #21990–#21999)에서 포팅되었습니다.

## 공개 API

```python
from llms import Client

client = Client()

# Non-streaming
resp = client.responses.create(
    input=[{"role": "user", "content": "Hello"}],
    instructions="You are a helpful assistant.",
    model="anthropic/claude-sonnet-4-20250514",
    tools=[{"type": "function", "function": {...}}],
    reasoning={"effort": "high", "summary": "concise"},
)
# resp.output -> list of MessageOutput / FunctionCallOutput items
# resp.model -> str
# resp.usage -> Usage

# Streaming
for event in client.responses.create(..., stream=True):
    if event.type == "response.output_text.delta":
        print(event.delta, end="")
    elif event.type == "response.completed":
        final = event.response
```

모델 문자열은 `"provider/model-name"` 형식을 사용합니다. 프로바이더 접두사가 주어지지 않으면 기본값은 `"openai"`입니다.

---

## 아키텍처

```
llms/
  __init__.py              # exports Client
  client.py                # Client class with .responses.create()
  types.py                 # Response/streaming dataclasses
  routing.py               # "anthropic/claude-..." -> provider + model
  _responses_to_chat.py    # Responses API <-> Chat Completions translation
  adapters/
    __init__.py            # get_adapter() registry
    base.py                # BaseAdapter ABC
    openai.py              # OpenAI + OpenAI-compatible (Groq, DeepSeek, xAI, OpenRouter, Ollama)
    anthropic.py           # Anthropic Messages API
    gemini.py              # Gemini generateContent API
    bedrock.py             # AWS Bedrock Converse API
    vertex.py              # Vertex AI (Gemini format + GCP auth)
    databricks.py          # Databricks (OpenAI-compat + OAuth)
```

### 요청 흐름

```
client.responses.create(input, instructions, model, tools, stream)
  │
  ├─ routing.parse_model_string(model) -> (provider, model_name)
  │
  ├─ _responses_to_chat.responses_input_to_chat_messages(input, instructions)
  │     Responses API items -> Chat Completions messages
  │
  ├─ adapter = get_adapter(provider)
  │
  ├─ adapter.chat_completions(messages, model_name, tools, stream, extra)
  │     Chat Completions -> Provider Native -> HTTP -> Provider Response -> Chat Completions
  │
  └─ _responses_to_chat.chat_response_to_response(chat_dict)
        Chat Completions response -> Response dataclass
        (or chat_stream_to_response_events for streaming)
```

---

## 타입 — `types.py`

`workflow.py`의 `_response_to_dict()` 및 `_accumulate_stream()`에 있는 속성 접근 패턴과 일치하는 데이터클래스입니다.

### 응답 타입

```python
@dataclass
class OutputText:
    type: str = "output_text"  # always "output_text"
    text: str

@dataclass
class MessageOutput:
    type: str = "message"  # always "message"
    content: list[OutputText]

@dataclass
class FunctionCallOutput:
    type: str = "function_call"  # always "function_call"
    call_id: str
    name: str
    arguments: str

@dataclass
class Usage:
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None

@dataclass
class Response:
    output: list[MessageOutput | FunctionCallOutput]
    model: str
    usage: Usage | None
```

### 스트리밍 이벤트 타입

```python
@dataclass
class ResponseTextDeltaEvent:
    type: str = "response.output_text.delta"
    delta: str

@dataclass
class ResponseCompletedEvent:
    type: str = "response.completed"
    response: Response
```

Reasoning 이벤트(`response.reasoning_text.delta`, `response.reasoning_summary_text.delta`)는 OpenAI에서만 방출됩니다. 비-OpenAI 프로바이더는 단순히 이를 방출하지 않으며, `_accumulate_stream()`은 이를 매끄럽게 처리합니다.

---

## 라우팅 — `routing.py`

```python
@dataclass
class RoutedModel:
    provider: str   # e.g. "anthropic"
    model: str      # e.g. "claude-sonnet-4-20250514"

def parse_model_string(model: str) -> RoutedModel:
    """
    Parse "provider/model-name" -> RoutedModel.
    No "/" defaults provider to "openai".
    """
```

---

## 변환 레이어 — `_responses_to_chat.py`

### 입력: Responses API -> Chat Completions

| Responses API 입력 | Chat Completions 메시지 |
|---|---|
| `instructions` 문자열 | `{"role": "system", "content": instructions}` |
| `{"role": "user", "content": "..."}` | `{"role": "user", "content": "..."}` |
| `{"role": "assistant", "content": "..."}` | `{"role": "assistant", "content": "..."}` |
| `{"type": "function_call", "call_id": "...", "name": "...", "arguments": "..."}` | `tool_calls` 배열이 있는 assistant 메시지로 그룹화됨 |
| `{"type": "function_call_output", "call_id": "...", "output": "..."}` | `{"role": "tool", "tool_call_id": "...", "content": "..."}` |

### 출력: Chat Completions -> Responses API

| Chat Completions 응답 | Responses API 출력 |
|---|---|
| `choices[0].message.content` | `OutputText`가 포함된 `MessageOutput` |
| `choices[0].message.tool_calls` | `FunctionCallOutput` 항목 리스트 |
| `usage.prompt_tokens / completion_tokens` | `Usage(input_tokens, output_tokens, total_tokens)` |

### 스트리밍: Chat Completions 청크 -> Responses API 이벤트

- 텍스트 콘텐츠 델타 -> `ResponseTextDeltaEvent`
- 도구 호출 델타는 청크 전반에 걸쳐 누적됨
- `finish_reason` 설정됨 -> 조립된 `Response`가 포함된 `ResponseCompletedEvent`

---

## 어댑터

### 기본 어댑터 — `adapters/base.py`

```python
class BaseAdapter(ABC):
    @abstractmethod
    def chat_completions(
        self,
        messages: list[dict[str, Any]],
        model: str,
        tools: list[dict[str, Any]] | None,
        stream: bool,
        extra: dict[str, Any],
    ) -> dict[str, Any] | Iterator[dict[str, Any]]:
        """
        Send a chat completions request.
        stream=False: returns Chat Completions response dict.
        stream=True: returns iterator of Chat Completions chunk dicts.
        """
        ...
```

### OpenAI + 호환 프로바이더 — `adapters/openai.py`

Chat Completions가 바로 네이티브 형식입니다. 최소한의 변환(페이로드에 모델 추가)만 수행합니다. 스트리밍은 SSE 라인을 파싱합니다.

`OpenAICompatibleAdapter` 서브클래스는 모든 OpenAI 호환 프로바이더에 대해 구성 가능한 `base_url`과 `api_key_env`를 수락합니다:

| 프로바이더 | `base_url` | `api_key_env` |
|----------|-----------|---------------|
| `openai` | `https://api.openai.com/v1` | `OPENAI_API_KEY` |
| `groq` | `https://api.groq.com/openai/v1` | `GROQ_API_KEY` |
| `deepseek` | `https://api.deepseek.com/v1` | `DEEPSEEK_API_KEY` |
| `xai` | `https://api.x.ai/v1` | `XAI_API_KEY` |
| `openrouter` | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` |
| `ollama` | `http://localhost:11434/v1` | (없음) |

HTTP 통신은 동기 `httpx`(이미 프로젝트 의존성에 포함됨)를 사용합니다.

### Anthropic — `adapters/anthropic.py`

`mlflow/gateway/providers/anthropic.py`에서 포팅되었습니다. 주요 변환 사항:

**요청 (Chat Completions -> Anthropic Messages API):**
- 시스템 메시지 추출 -> 최상위 `system` 필드
- Assistant `tool_calls` -> `tool_use` 콘텐츠 블록
- Tool 메시지 -> user 역할 내의 `tool_result` 블록
- OpenAI 도구 -> `name/description/input_schema` 형식
- `tool_choice` 매핑: `"none"/"auto"/"required"` -> Anthropic 동등 항목
- Temperature 절반으로 축소 (OpenAI 0-2 범위 -> Anthropic 0-1 범위)

**응답 (Anthropic -> Chat Completions):**
- `text` 타입의 `content` 블록 -> assistant 메시지 콘텐츠
- `tool_use` 타입의 `content` 블록 -> `tool_calls` 배열
- `stop_reason` 매핑: `max_tokens` -> `length`, 그 외에는 `stop`
- `usage.input_tokens/output_tokens` -> `prompt_tokens/completion_tokens`

**스트리밍:** SSE 이벤트(`message_start`, `content_block_start`, `content_block_delta`, `message_delta`)를 파싱합니다. Chat Completions 스트리밍 청크로 조립합니다.

인증: `ANTHROPIC_API_KEY` 환경 변수. 헤더: `x-api-key`, `anthropic-version: 2023-06-01`.
엔드포인트: `https://api.anthropic.com/v1/messages`

### Gemini — `adapters/gemini.py`

`mlflow/gateway/providers/gemini.py`에서 포팅되었습니다. 주요 변환 사항:

**요청 (Chat Completions -> Gemini):**
- 메시지 -> 역할 재매핑(`assistant` -> `model`)을 적용한 `contents`
- 시스템 메시지 -> `system_instruction`
- 도구 호출 -> `functionCall` 파트
- 도구 결과 -> user 역할 내의 `functionResponse` 파트
- 도구 -> `parametersJsonSchema`가 포함된 `functionDeclarations`
- 생성 구성 키 매핑(`stop` -> `stopSequences`, `max_tokens` -> `maxOutputTokens` 등)

**응답 (Gemini -> Chat Completions):**
- `candidates[0].content.parts[0].text` -> assistant 콘텐츠
- `functionCall` 파트 -> `tool_calls`(Gemini의 누락된 ID에 대한 MD5 `call_id` 폴백)
- `usageMetadata` -> usage

인증: `x-goog-api-key` 헤더를 통한 `GOOGLE_API_KEY`.
엔드포인트: `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`
스트리밍: `:streamGenerateContent?alt=sse`

### Bedrock — `adapters/bedrock.py`

`mlflow/gateway/providers/bedrock.py`(Converse API)에서 포팅되었습니다.

**요청 (Chat Completions -> Bedrock Converse):**
- 시스템 메시지 -> `system` 프롬프트
- User/assistant 메시지 -> `text`가 포함된 콘텐츠 블록
- 도구 결과 -> user 역할 내의 `toolResult` 블록
- 도구 -> `toolSpec` 항목이 포함된 `toolConfig`
- 생성 매개변수 -> `inferenceConfig`(temperature, topP, maxTokens, stopSequences)

**응답 (Bedrock Converse -> Chat Completions):**
- `output.message.content` 블록 -> 텍스트 콘텐츠 및/또는 `tool_calls`
- `stopReason` 매핑: `tool_use` -> `tool_calls`, 그 외에는 `stop`
- `usage.inputTokens/outputTokens/totalTokens` -> Chat Completions usage

`boto3`(지연 임포트, 동기)를 사용합니다. 환경 변수 기반 인증: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`.

### Vertex AI — `adapters/vertex.py`

Gemini 변환 로직을 상속합니다. 인증 및 엔드포인트가 다릅니다:
- 인증: `google.auth` Application Default Credentials 또는 서비스 계정(지연 임포트)
- 엔드포인트: `https://{location}-aiplatform.googleapis.com/v1/projects/{project}/locations/{location}/publishers/google/models/{model}:generateContent`
- 환경 변수 기반 구성: `VERTEX_PROJECT`, `VERTEX_LOCATION`

### Databricks — `adapters/databricks.py`

Databricks 인증을 사용하여 OpenAI 호환 어댑터를 확장합니다:
- 인증: 환경 변수의 `DATABRICKS_HOST` + `DATABRICKS_TOKEN`. Bearer 토큰.
- 기본 URL: `{DATABRICKS_HOST}/serving-endpoints`

---

## workflow.py와의 통합

교체는 최소한으로 이루어집니다:

```python
# Before
import openai
_openai_client = openai.OpenAI()
resp = _openai_client.responses.create(
    input=input_items, instructions=instructions,
    model="gpt-5.4", tools=tools, stream=True,
)

# After
from llms import Client
_llm_client = Client()
resp = _llm_client.responses.create(
    input=input_items, instructions=instructions,
    model="openai/gpt-5.4", tools=tools, stream=True,
)
```

`_response_to_dict()` 및 `_accumulate_stream()`은 변경 없이 작동합니다 — 이들은 `llms.types` 데이터클래스가 제공하는 `.type`, `.output`, `.delta`, `.response`, `.content`, `.text`, `.call_id`, `.name`, `.arguments` 속성에 접근합니다.

프로바이더 접두사가 없는 모델 문자열은 하위 호환성을 위해 기본값으로 `"openai"`가 됩니다.

---

## 의존성

- `httpx` (이미 pyproject.toml에 포함됨) — 모든 프로바이더용 HTTP 클라이언트
- `boto3` — 지연 임포트, Bedrock 전용
- `google-auth` — 지연 임포트, Vertex AI 전용
- litellm 없음, aiohttp 없음, fastapi 없음
- `openai` SDK는 llms 모듈 자체에서 사용되지 않음 (직접 HTTP 호출을 수행)

## 구현 단계

1. **1단계 — 핵심 배관(Core plumbing)**: types, routing, _responses_to_chat, base adapter, client, __init__
2. **2단계 — OpenAI 어댑터 + workflow 교체**: adapters/openai.py, workflow.py 업데이트
3. **3단계 — Anthropic 어댑터**: adapters/anthropic.py
4. **4단계 — Gemini 어댑터**: adapters/gemini.py
5. **5단계 — 나머지**: adapters/bedrock.py, adapters/vertex.py, adapters/databricks.py
