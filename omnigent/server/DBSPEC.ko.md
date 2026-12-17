# 데이터베이스 스키마 설계

이 문서는 네 개의 핵심 테이블인 agents, files, conversations, conversation_items를 다룹니다. 이들은 전체 스키마의 일부로, 전체 스키마는 conversation labels, comments, policies, session permissions, conversation metadata, projects, hosts, users, 그리고 scheduled tasks를 포함하여 총 17개 테이블로 구성됩니다. 명시적인 스키마를 설정하는 모델은 없으므로 모든 테이블은 기본 스키마에 위치합니다.

스키마는 `alembic/`의 Alembic 마이그레이션으로 관리됩니다. SQLAlchemy 모델은 `omnigent/db/db_models.py`에 있으며, 이 파일이 전체 테이블 목록의 정본(source of truth)입니다.

초기 설계에는 `tasks` 테이블이 존재했습니다 — `conversation_items`와의 트랜잭션 원자성이 필요한 `try_deliver`/`close_inbox` 조향(steering) 핸드셰이크를 갖춘 DBOS 기반 워크플로 실행을 위한 것이었습니다. 이 테이블은 프로덕션 코드에 의해 채워진 적이 없으며 `b9c1d2e3f4a5_drop_tasks_table` 마이그레이션에서 삭제되었고, DBOS 자체도 의존성에서 제거되었습니다. 오늘날 권위 있는 턴/조향 상태는 러너 프로세스 메모리에 존재하며(`omnigent/runner/app.py`의 `_active_turns`, `_session_message_buffers`) DB에는 절대 기록되지 않습니다. 모든 레플리카가 세션 상태를 렌더링할 수 있도록 릴레이가 `session_live_state.persist_live_status`를 통해 기록하는 대략적인 미러(`omnigent_conversation_metadata.live_status` / `pending_elicitation_count`)만 영속화됩니다.

---

## agents

| Column | Type | Notes |
|---|---|---|
| id | String(64) PK | "ag_" + uuid4().hex |
| created_at | Integer NOT NULL | Unix epoch seconds |
| name | String(256) UNIQUE NOT NULL | 추론 요청에서 `model`로 사용됨 |
| description | Text | nullable |

**인덱스:** `uq_agents_name` (name에 대한 unique), `ix_agents_created_at`

---

## files

| Column | Type | Notes |
|---|---|---|
| id | String(64) PK | "file_" + uuid4().hex |
| created_at | Integer NOT NULL | |
| filename | String(512) NOT NULL | 원본 파일 이름 |
| bytes | Integer NOT NULL | 파일 크기 |
| content_type | String(256) | MIME 타입, nullable |

**인덱스:** `ix_files_created_at`

---

## conversations

| Column | Type | Notes |
|---|---|---|
| id | String(64) PK | "conv_" + uuid4().hex |
| created_at | Integer NOT NULL | |
| title | Text | nullable, 사용자가 설정 가능한 대화 제목 |

**인덱스:** `ix_conversations_archived_updated` (기본 사이드바 목록을 지원)

---

## tasks (제거됨)

`b9c1d2e3f4a5_drop_tasks_table` 마이그레이션에서 삭제되었습니다 — 이 문서 상단의 참고 사항을 참조하십시오. `conversation_items.response_id`는 여전히 일반 턴/응답 그룹화 ID(하네스 또는 앱에서 생성됨; 아래 참조)로 존재하지만, 더 이상 어떤 테이블도 참조하지 않습니다.

---

## conversation_items

대화 항목 — 메시지, 함수 호출, 함수 호출 출력, 추론(reasoning) 등.
`type` 판별자와 타입별 필드를 위한 JSON `data` blob을 가진 단일 테이블입니다.

| Column | Type | Notes |
|---|---|---|
| id | String(64) PK | 타입별 접두사: msg_, fc_, fco_, rs_ |
| conversation_id | String(64) NOT NULL | conversations.id 참조 (관례상 — DB FK 없음; Foreign key strategy 참조) |
| response_id | String(64) NOT NULL | 턴/응답 그룹화 ID (하네스 또는 앱에서 생성됨); `tasks`가 삭제된 이후 일치하는 테이블 없음 |
| created_at | Integer NOT NULL | |
| status | String(32) NOT NULL | 기본값 "completed" |
| position | Integer NOT NULL | 대화 내 순서 |
| type | String(32) NOT NULL | message, function_call, function_call_output, reasoning |
| data | Text NOT NULL | JSON blob — 타입별 필드 (아래 참조) |
| search_text | Text NOT NULL | 전문 검색(full-text search)을 위해 추출된 일반 텍스트 (아래 참조) |
| created_by | String(128) | Nullable — 항목을 작성한 사람 행위자의 ID; 에이전트/도구/시스템 항목의 경우 `None` |

**인덱스:** `ix_conversation_items_conversation_id_position` (복합), `ix_conversation_items_response_id`

### 타입별 data 컬럼

**message:** `{"role": "user", "content": [{"type": "input_text", "text": "..."}]}`

**function_call:** `{"name": "get_weather", "arguments": "{...}", "call_id": "call_001"}`

**function_call_output:** `{"call_id": "call_001", "output": "{...}"}`

**reasoning:** `{"summary": [...], "content": null, "encrypted_content": null}`

---

## 설계 결정

### 외래 키(Foreign key) 전략

스키마 어디에도 데이터베이스가 강제하는 외래 키가 없습니다. `p1a2b3c4d5e6_remove_all_fks` 마이그레이션에서 모든 FK 제약 조건이 삭제되었으며(DB 강제 외래 키를 금지하는 내부 DB 표준 Rule R032에 따름), 연쇄 삭제(cascading deletes)와 참조 정리는 전적으로 애플리케이션의 책임입니다. `conversation_items.conversation_id`는 관례상 `conversations.id`를 참조할 뿐입니다.

따라서 삭제 순서는 명시적인 애플리케이션 코드의 책임입니다. `ConversationStore.delete_conversation`은 대화의 전체 하위 트리를 수집한 다음, 하나의 트랜잭션에서 대화 행 자체보다 먼저 FTS 행, 항목(items) 및 레이블(labels)을 삭제합니다 — 즉 부모보다 자식을 먼저 삭제합니다. 그런 다음 두 번째 트랜잭션이 Omnigent 측 행(comments, policies, session permissions, conversation metadata, session-scoped agents)을 정리합니다. 이 트랜잭션은 대화가 이미 사라진 후 실행되며 최선 노력(best-effort) 방식입니다 — 실패하면 더 이상 존재하지 않는 대화의 고아 Omnigent 행이 남게 됩니다. DB 연쇄 삭제가 이를 처리한다고 가정하고 이 정리 로직을 제거하지 마십시오. 실제로는 DB 연쇄 삭제가 전혀 없습니다.

`conversation_items.response_id`는 어떤 테이블도 참조하지 않습니다 — 이는 `tasks`가 삭제된 이후 기반 테이블이 없는 턴/응답 그룹화 ID일 뿐입니다(위의 `tasks (제거됨)` 참고 사항 참조).

### JSON data 컬럼이 있는 단일 conversation_items 테이블

항목 내부 필드로 필터링하는 경우는 없으며, 모든 쿼리는 conversation_id, response_id 또는 position 기준입니다. `type` + JSON을 통한 판별 공용체(discriminated union)는 항목 타입별 별도 테이블보다 단순하며, 스키마 변경 없이 향후 항목 타입(compaction, mcp_tool_call 등)으로 확장됩니다.

### 항목 순서를 위한 position

앱에서 관리하는 정수로, `conversations.next_position` 카운터에서 할당되며 INSERT와 동일한 트랜잭션 내 `_lock_conversation` 하에서 읽히고 증가합니다(이 카운터가 존재하기 전에 생성된 대화에 대해서는 일회성 `MAX(position)` 스캔으로 백필함). 각 대화 내에서 엄격하고 빈틈없는(gapless) 순서를 보장합니다.

대안을 선택하지 않은 이유:
- **Autoincrement**: 대화별이 아닌 전역적이므로 대화 간에 빈틈(gap)과 임의의 숫자가 발생합니다.
- **Timestamps**: 한 트랜잭션에 여러 항목이 삽입될 때(예: 배치 append) 동률(tie)이 발생할 수 있습니다.
- **시간 정렬 가능 ID (ULID/UUIDv7)**: 타입 접두사가 붙은 ID(`msg_`, `fc_`)가 사전순 정렬을 깨뜨립니다.
- **읽기 시 계산** (`ROW_NUMBER()`): 읽기가 느려지고 커서 페이지네이션이 지저분해집니다.

할당은 `ConversationStore.append()`가 이미 보유하고 있는 대화 행 잠금 하에서 O(1)이므로 추가 비용이 들지 않습니다. 커서 페이지네이션도 깔끔합니다: `WHERE conversation_id = ? AND position > ?`.

### JSON에는 TEXT, 불리언에는 Integer

SQLite와 PostgreSQL 전반에서 이식 가능합니다. 애플리케이션 수준에서 json.loads/json.dumps를 수행합니다. SQLite는 내부적으로 Boolean을 INTEGER로 저장하므로 Integer(0/1)를 사용하면 ORM 강제 변환(coercion) 차이를 피할 수 있습니다.

### agent(model)는 컬럼이 아닌 data blob 내에 위치

`agent`/`model` 필드는 이를 필요로 하는 항목 타입(어시스턴트 메시지, 함수 호출, 추론)의 JSON `data` blob 내부에 이미 타입별로 포함되어 있습니다. 모델별로 conversation_items를 필터링하는 쿼리가 없으므로 최상위 컬럼은 중복일 뿐입니다.

### 대화 항목에 대한 전문 검색(Full-text search)

검색은 단일 대화 내에서도, 모든 대화에 걸쳐서도 작동해야 합니다. 검색 가능한 콘텐츠가 JSON `data` blob 내부에 있으므로 쓰기 시점에 이를 전용 `search_text` 컬럼으로 추출하고 FTS를 위해 해당 컬럼을 인덱싱합니다.

#### search_text 추출

삽입 전에 `ConversationStore.append()`가 채웁니다. 항목 타입별 추출 방식:

- **message**: `content` 배열(input_text, output_text 항목)의 모든 `text` 값을 연결
- **function_call**: `"{name} {arguments}"` — 함수 이름과 그 인자
- **function_call_output**: `output` 값
- **reasoning**: `summary` 배열의 모든 `text` 값을 연결

이는 공유 코드 경로이며, 두 백엔드 모두 동일한 `search_text` 컬럼을 채웁니다.

#### 백엔드별 인덱싱

**PostgreSQL — tsvector + GIN 인덱스:**

```sql
ALTER TABLE conversation_items
  ADD COLUMN search_vector tsvector
  GENERATED ALWAYS AS (to_tsvector('english', search_text)) STORED;

CREATE INDEX ix_conversation_items_search
  ON conversation_items USING GIN (search_vector);
```

쿼리는 `tsquery`를 사용합니다:
```sql
SELECT * FROM conversation_items
WHERE conversation_id = :conv_id
  AND search_vector @@ plainto_tsquery('english', :query)
ORDER BY ts_rank(search_vector, plainto_tsquery('english', :query)) DESC;
```

**SQLite — FTS5 가상 테이블:**

```sql
CREATE VIRTUAL TABLE conversation_items_fts USING fts5(
  search_text,
  content='conversation_items',
  content_rowid='rowid'
);
```

conversation_items에 대한 INSERT/DELETE 트리거를 통해 동기화를 유지합니다.
쿼리는 `MATCH`를 사용합니다:
```sql
SELECT ci.* FROM conversation_items ci
JOIN conversation_items_fts fts ON ci.rowid = fts.rowid
WHERE ci.conversation_id = :conv_id
  AND fts.search_text MATCH :query
ORDER BY fts.rank;
```

#### 스토어 레이어 추상화

`ConversationStore`는 단일 `search()` 메서드를 노출합니다:

```python
def search(
    self,
    query: str,
    conversation_id: str | None = None,
    limit: int = 20,
) -> list[ConversationItem]:
```

SQLAlchemy 스토어 구현은 초기화 시점에 백엔드(`engine.dialect.name`)를 감지하고 적절한 쿼리로 디스패치합니다. 호출자는 아래에서 어떤 FTS 엔진이 실행 중인지 전혀 알지 못합니다.

Postgres에서는 `search_vector` 생성 컬럼이 자동이므로 `search_text`를 채우는 것 외에 쓰기 시점의 추가 작업이 없습니다. SQLite에서는 `ConversationBase.metadata.create_all()`(conversations 테이블은 Conversation 베이스에 위치함) 중에 `after_create` DDL 이벤트 리스너를 통해 FTS5 가상 테이블과 그 동기화 트리거가 생성됩니다.

---

## 스토어 메서드 → DB 작업 매핑

`TaskStore`는 `tasks` 테이블과 함께 제거되었습니다. 오늘날 턴 수명 주기(시작, 조향/주입, 취소, 상태)는 러너가 소유하는 인메모리 상태입니다 — `omnigent/runner/app.py`의 `_active_turns` / `_session_message_buffers` / `_check_and_start_next_turn`을 참조하십시오. 이 중 어느 것도 DB 작업이 아닙니다.

### ConversationStore

| 메서드 | DB 작업 |
|---|---|
| `create_conversation()` | INSERT INTO conversations |
| `get_conversation_id(response_id)` | SELECT conversation_id FROM conversation_items WHERE response_id = ? LIMIT 1 |
| `get_latest_response_id(conversation_id)` | SELECT response_id FROM conversation_items WHERE conversation_id = ? ORDER BY position DESC LIMIT 1 |
| `search_messages(conversation_id, after, ...)` | SELECT FROM conversation_items WHERE conversation_id = ? [AND position > ?] ORDER BY position LIMIT ? |
| `append(conversation_id, messages)` | **Txn:** 대화 잠금, `next_position`에서 할당; 증가하는 position과 함께 conversation_items(data에서 search_text 추출) INSERT |
| `search(query, conversation_id?, limit)` | search_vector (Postgres) 또는 conversation_items_fts (SQLite)에 대한 FTS 쿼리, 선택적으로 특정 대화 범위로 제한 |

### API 수준 (런타임 스토어 외부)

| 작업 | DB 작업 |
|---|---|
| 대화 목록 조회 | 커서 페이지네이션을 사용하여 created_at 기준으로 SELECT FROM conversations ORDER BY |
| 대화 삭제 | 러너에서 진행 중인 모든 턴 취소, DELETE conversation_items, DELETE conversation |
| 에이전트 목록 조회 | 커서 페이지네이션을 사용하여 created_at 기준으로 SELECT FROM agents ORDER BY |
| 에이전트 삭제 | `AgentStore.delete` → DELETE FROM agents. 오늘날 이를 노출하는 API 엔드포인트는 없음; 세션 범위 에이전트 행은 `delete_conversation`에 의해 제거됨 |
| 파일 CRUD | TBD — DB 대신 아티팩트 스토어로 백업될 수 있음 |

---

## 커서 기반 페이지네이션

모든 목록 엔드포인트는 동일한 패턴을 사용합니다. 정렬 컬럼(agents/files/conversations의 경우 created_at, conversation_items의 경우 position)에 대해:

```
after cursor:  WHERE sort_col > (SELECT sort_col FROM table WHERE id = :after_id)
before cursor: WHERE sort_col < (SELECT sort_col FROM table WHERE id = :before_id)
order "asc":   ORDER BY sort_col ASC LIMIT :limit + 1
order "desc":  ORDER BY sort_col DESC LIMIT :limit + 1
```

`limit + 1`개 행을 가져옵니다. `limit`보다 많이 반환되면 `has_more = true`로 설정하고 추가 행을 버립니다. `first_id` / `last_id`는 반환된 페이지에서 가져옵니다.
