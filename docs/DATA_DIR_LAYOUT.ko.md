# 런타임 데이터 디렉터리 레이아웃

Omnigent는 머신 로컬 상태를 모두 단일 **런타임 데이터 디렉터리**에 보관하며, 기본값은 `~/.omnigent`입니다. 여기에 런타임 데이터베이스, 로그, 자격 증명, 하네스별 세션 상태, 프로세스 레지스트리가 저장됩니다.

루트 경로는 `omnigent/process_logging.py`의 `data_dir()`에서 해석됩니다.

```python
def data_dir() -> Path:
    value = os.environ.get("OMNIGENT_DATA_DIR")
    return Path(value).expanduser() if value else Path.home() / ".omnigent"
```

전체 트리를 다른 위치로 옮기려면 `OMNIGENT_DATA_DIR`을 설정하십시오. 테스트 및 샌드박스 실행에서는 실제 `~/.omnigent`를 절대 건드리지 않도록 이 변수를 사용합니다. 설정 파일 위치 해석은 별개입니다: `OMNIGENT_CONFIG_HOME`이 `config.yaml`을 읽는 위치를 재정의합니다(`omnigent/config.py` 참조).

더 좁은 범위를 위한 두 개의 관련 리졸버가 존재합니다.

- 서버는 `omnigent/server/admin_list.py`의 `resolve_data_dir()`를 통해 운영자가 편집할 수 있는 상태를 해석합니다. 이 함수는 `OMNIGENT_ADMIN_CREDENTIALS_PATH`(마운트된 볼륨 위에서 그 상위 디렉터리가 데이터 디렉터리의 기준점이 됨)를 따르며, 그렇지 않으면 `~/.omnigent`로 폴백합니다.
- CLI 및 로컬 서버 흐름은 `omnigent/host/local_server.py`의 `_local_data_dir()`(`omnigent/cli.py`에서 임포트함)를 통해 데이터 디렉터리를 해석하며, 이 역시 `OMNIGENT_DATA_DIR`을 따르고, 없으면 `~/.omnigent`를 사용합니다. 두 개의 worktree가 각각 `OMNIGENT_DATA_DIR`을 설정하지 않는 한 여전히 `~/.omnigent/chat.db`를 공유합니다 — 이 환경 변수가 worktree의 런타임 DB를 격리하는 조절 장치이며, 자동 분리는 없습니다.

아래 경로 대부분은 `OMNIGENT_DATA_DIR`에 따라 이동합니다. **†** 표시가 된 소수의 경로는 이와 무관하게 `~/.omnigent`에 고정되어 있으며, `data_dir()`를 거치지 않고 `Path.home() / ".omnigent"`를 직접 해석합니다.

## 최상위 파일

| 경로 | 용도 | 정의 위치 |
|------|---------|------------|
| `config.yaml` | 사용자 수준 설정: 하네스 인증 참조, 각종 설정. `OMNIGENT_CONFIG_HOME`으로 재정의 가능. | `omnigent/config.py` |
| `chat.db` (+ `-shm`, `-wal`) | 메인 SQLite 런타임 DB — 대화, 세션, 메시지. 프로젝트 로컬 `.omnigent/`를 사용하지 않는 한 머신 전역임. | `omnigent/cli.py`, `omnigent/host/local_server.py` |
| `auth_tokens.json` / `auth_tokens.lock` | 서버 URL을 키로 하여 저장되는 서버별 OIDC/세션 토큰(소유자 전용 권한으로 기록됨) 및 그 락 파일(`.json`이 `.lock`으로 치환되므로 `auth_tokens.json.lock`이 아니라 `auth_tokens.lock`임). | `omnigent/cli_auth.py` |
| `local_server.pid` / `local_server.sig` | 실행 중인 로컬 서버의 기록된 pid/포트 및 서명. | `omnigent/host/local_server.py` |
| `host.pid` | 로컬 호스트 프로세스의 기록된 pid. | `omnigent/cli.py` |
| `telemetry.json` | 영구 `installation_id`를 포함한 텔레메트리 상태. | `omnigent/telemetry/installation_id.py` |
| `.update_check.json` **†** | (느릴 수 있는) 업데이트 확인의 캐시된 결과. | `omnigent/update_check.py` |
| `install_ledger.json` | 설치 프로그램이 기록한 항목의 목록, 제거(uninstall/purge) 시 사용. | `omnigent/install_ledger.py` |
| `admins`, `allowed_domains` | OSS 서버 운영자 상태: 관리자 목록 및 OIDC 허용 도메인. 운영자가 편집 가능한 파일들이 함께 있도록 같은 위치에 배치됨. 운영자가 관리하는 입력 파일이며 명시된 모듈들이 이를 읽음. 목록에 포함된 ID는 로그인 시(OIDC, 계정) 또는 첫 페이지 로드 시(헤더 인증) 데이터베이스의 관리자 플래그로 승격됨; `admins`에서 제거하더라도 해당 플래그는 해제되지 않으므로 별도로 초기화해야 함. | `omnigent/server/admin_list.py`, `omnigent/server/oidc_access.py`에서 읽음 |
| `sharing_mode`, `public_sharing`, `default_public_sessions` | Settings > Sharing에서 기록하는 서버 측 공유 설정. 각각 부팅 기본값을 재정의함: `OMNIGENT_SHARING_MODE`, `OMNIGENT_PUBLIC_SHARING` 및 `OMNIGENT_DEFAULT_PUBLIC_SESSIONS`(`off` / `sandbox` / `all`, 새 세션이 공개 읽기 접근 권한으로 시작할지 결정). | `omnigent/server/sharing_settings.py` |

## 디렉터리

| 디렉터리 | 용도 | 정의 위치 |
|-----------|---------|------------|
| `logs/` | 역할별로 분리된 프로세스 로그: `cli/`, `host/`, `runner/`, `server/`. | `omnigent/process_logging.py`의 `logs_root()` / `process_log_dir()` |
| `artifacts/` | 저장된 아티팩트, 아티팩트 ID당 디렉터리 하나; `chat.db`와 쌍을 이룸. | `omnigent/chat.py`, `omnigent/host/local_server.py` |
| `attachments/` | 네이티브 하네스 첨부 파일 사본, 불투명한 세션 캐시 키로 그룹화됨. 원본 업로드는 서버의 구성된 아티팩트 스토어에 남음. | `omnigent/inner/native_attachments.py`의 `attachment_cache_dir()` |
| `omnigent-terminal-files/` | `terminal_file_upload` 플래그가 켜져 있을 때 다른 컴퓨터에서 비샌드박스 터미널로 전송된 파일: `<terminal instance>/<random drop id>/<filename>`, 소유자 전용 권한(디렉터리 `0700`, 파일 `0600`). 샌드박스 터미널의 파일은 대신 자체 비공개 디렉터리 아래에 저장됨. 터미널이 닫히거나 종료될 때 삭제되며, 터미널이 사라졌거나 마지막 파일 이후 24시간이 지나면 매시간 실행되는 정리에 의해 삭제됨. | `omnigent/terminals/file_staging.py` |
| `runners/` | 러너 식별자: `identity.py`가 생성하는 `runner_id`(머신별 안정적 ID). 또한 러너별 작업 공간 하위 디렉터리 — `runner_<id>/` 및 토큰 바인딩된 원격 `run --server` 러너용 `runner_token_<hash>/` — 를 보관하며 각 디렉터리에는 `pending-tokens/` 디렉터리가 있음; 이들은 `identity.py`가 아니라 호스트/러너 실행 경로에서 생성함. | `omnigent/runner/identity.py` (`runner_id`) |
| `daemons/` | 데몬 수명 주기 레지스트리, 대상당 JSON 레코드 하나. | `omnigent/host/daemon_lifecycle.py`의 `daemon_registry_dir()` |
| `session-env/` | 실행하는 CLI가 `OMNIGENT_SESSION_ENV_PASSTHROUGH`로 전달한 변수를 담는 일시적 소유자 전용 파일. 각 파일은 세션과 실행별 핸드오프 ID로 키가 지정되며, 해당 ID를 전달한 실행 요청만이 이를 소비함. 5분보다 오래된 파일은 절대 소비되지 않으며 타이머가 아니라 다음 실행이 디렉터리를 정리할 때 삭제됨. Windows에서는 사용되지 않음. | `omnigent/host/session_env.py` |
| `crashes/` | 크래시 리포트, `crash-<timestamp>.md`. | `omnigent/crash_handler.py` |
| `cache/` | 파생 캐시: `model-catalogs/`(하네스별 모델 목록) 및 `codex-model-probe/` **†**. | `omnigent/models/model_catalog_store.py`, `omnigent/harnesses/codex_native/app_server.py` |
| `models/` **†** | 다운로드된 모델, 예: `dictation/asr` 및 `dictation/punct`. | `omnigent/server/dictation.py` |
| `agents/` **†** | 사용자 수준 에이전트 디렉터리 (`_GLOBAL_AGENTS_DIR`). | `omnigent/cli.py` |
| `profiles/` | CLI 프로파일링이 활성화된 경우의 cProfile 출력. | `omnigent/cli.py` |
| `debug/` **†** | 세션별 JSONL 이벤트 테이프, `events-<session_id>.jsonl`. | `omnigent/repl/_event_tape.py` |

### 에이전트 캐시 스테이징 및 복구

서버 CLI는 압축 해제된 에이전트 캐시를 `<artifact_dir>/.cache/`에 배치합니다. `AgentCache`는 다른 캐시 루트로도 생성할 수 있습니다. 게시된 각 번들은 `<cache_root>/<agent_id>/`에 위치합니다. 예약된 `.staging/` 디렉터리는 번들을 교체하는 동안 사용되는 비공개 `bundle-*` 압축 해제 결과와 `backup-*/previous` 디렉터리를 보관합니다. 이들은 `rename()`을 위해 캐시 파일시스템 상에 유지됩니다.

정상 작업에서는 스크래치 디렉터리를 제거합니다. 교체와 롤백이 모두 실패하면 예외가 유지된 백업 이름을 명시하고, 이후 로드에서 ArtifactStore로부터 다시 시도할 수 있도록 메모리 캐시가 무효화됩니다. 정리 오류는 실패를 숨기거나 게시 결과를 바꾸는 대신 디렉터리 경로와 함께 경고를 발생시킵니다. 프로세스 크래시 역시 경고 없이 스크래치 파일을 남길 수 있습니다.

유지된 백업과 크래시 잔여물은 **자동으로 회수되지 않습니다**. 특히 스토리지 또는 권한 실패 이후에는 `.staging` 디스크 사용량을 모니터링하십시오. 이를 정리하려면:

1. 볼륨을 공유하는 다른 서버를 포함하여 해당 캐시 루트를 사용하는 모든 프로세스를 중지합니다. 생성 시간만으로는 스테이징 디렉터리가 미사용 상태임을 단정할 수 없습니다.
2. 지정된 백업을 검사하고 복구에 필요한 항목을 보존합니다. 필요한 에이전트 번들이 구성된 ArtifactStore에 있는지 확인합니다.
3. `.staging`에서 검토한 `bundle-*` 및 `backup-*` 항목만 제거하고, 디스크 공간 또는 권한 문제를 해결한 뒤 서버를 재시작합니다. 이후 캐시 미스가 발생하면 ArtifactStore에서 번들을 다시 압축 해제합니다.

### 첨부 파일

Claude Code와 Codex는 ZIP 아카이브, Office 문서(`.docx`, `.xlsx`, `.pptx`), SQLite 파일(`.db`, `.sqlite`, `.sqlite3`)을 허용합니다. 작성기(composer)는 아이콘, 파일명, 유형, 크기가 표시된 일반 파일 카드를 보여주며, 이미지는 썸네일과 미리보기를 유지합니다. 첨부 파일 스토리지 선택기나 작업 공간 배지는 없습니다.

서버는 원본 업로드를 구성된 아티팩트 스토어에 보관하고 `file_id`로 참조되는 세션 소유 파일 레코드를 유지합니다. 러너는 네이티브 하네스에 필요한 파일을 `~/.omnigent/attachments/<session-key>/<filename>` 아래에 실체화하며, 재정의된 경우 `$OMNIGENT_DATA_DIR/attachments/<session-key>/<filename>` 아래에 둡니다. 이 경로는 실행 호스트에 있으며, 서버나 브라우저의 머신과 다를 수 있습니다. 하네스는 절대 경로를 전달받습니다. 파일을 첨부하더라도 작업 체크아웃에는 파일, 디렉터리, 심볼릭 링크가 추가되지 않으며 아카이브는 압축 해제되지 않습니다.

캐시 키는 세션의 네이티브 브리지 경로에서 파생됩니다. Claude Code와 Codex는 세션 기록을 재구성할 때 아티팩트 스토어로부터 사본을 다시 생성할 수 있습니다. 네이티브 세션 정리 시 해당 캐시도 함께 제거됩니다. 이 캐시는 업로드의 영구 사본이 아닙니다. 다른 네이티브 하네스들도 기존에 지원하던 첨부 파일 유형에 대해 동일한 캐시를 사용합니다. Claude Code 세션은 자체 캐시 디렉터리에 대해 `Read` 허용 규칙을 부여받으므로 첨부 파일을 읽을 때 승인을 묻지 않습니다. 단, Claude의 거부(deny) 및 확인(ask) 규칙은 여전히 적용됩니다.

사용자 지정 샌드박스 및 프로바이더 구성에서는 러너가 이 캐시에 쓸 수 있고 하네스의 파일 읽기 도구가 전달된 절대 경로를 읽을 수 있도록 허용해야 합니다. 작업 디렉터리나 구버전 브리지 로컬 `uploads/` 디렉터리에 대한 읽기 권한만으로는 `attachments/`에 대한 접근 권한이 부여되지 않습니다. 하네스가 별도의 파일시스템 네임스페이스를 사용하는 경우 동일한 절대 경로에 세션 캐시를 노출하십시오. 자격 증명도 함께 들어 있는 전체 데이터 디렉터리가 아니라 필요한 캐시로만 추가 접근 범위를 제한하십시오. 런타임 기능 확인(capability check)에는 업데이트된 호스트/러너가 필요하지만, 샌드박스 접근 권한을 변경하지는 않습니다.

파일명 기반 제한과 그 범위는 [첨부 파일 허용 제어](POLICIES.md#attachment-admission-controls)를 참조하십시오.

### 네이티브 하네스 상태

네이티브 TUI 하네스는 재개 가능한 세션 상태를 다음 루트에 보관합니다: `data_dir()`를 통하는 `claude-native/` 및 `opencode-native/`, `bridge_root()`(`~/.omnigent`에 고정됨)를 통하는 `codex-native/` **†**, 그리고 `pi-native/` **†** 및 `antigravity-native/` **†**(역시 `~/.omnigent`에 고정됨). Codex 브리지 루트는 프로듀서 소유이며 `OMNIGENT_DATA_DIR` 또는 `OMNIGENT_CONFIG_HOME`으로 재배치되지 않습니다.

각 Codex-native 세션 디렉터리에는 `sessions/` 및 `archived_sessions/` 롤아웃 JSONL이 들어 있는 비공개 `codex-home/`도 포함됩니다. 로컬 세션 가져오기는 스레드 메타데이터를 위해 이러한 트랜스크립트 트리와 일치하는 홈의 `session_index.jsonl` 및 `state_*.sqlite`를 읽습니다. 주변 데이터 디렉터리를 스캔하거나 Codex 자격 증명 파일을 읽지는 않습니다.

각 디렉터리 내에서 세션 상태는 대화 ID의 다이제스트(해싱 전에 선행 `conv_`가 정규화되며, 이미 접두사가 붙은 다이제스트가 있는 경우 레거시 접두사 다이제스트가 사용됨)로 이름 지어진 하위 디렉터리에 저장되며, 여기에는 해당 네이티브 세션을 재개할 수 있도록 실행 방법을 담은 `launch.json` 등이 보관됩니다. `omnigent/harnesses/claude_native/state.py` 및 `omnigent/harnesses/codex_native/state.py`를 참조하십시오.

`codex-native/`에는 추가로 생성된 CLI 프로세스를 추적하는 `process-registry.json`(+ `.lock`)과 `process-owners/`가 보관됩니다(`omnigent/harnesses/codex_native/process_registry.py`).

모든 네이티브 하네스가 여기에 저장되는 것은 아닙니다: `qwen-native`, `hermes-native`, `cursor-native`는 세션별 브리지 디렉터리의 루트를 시스템 임시 디렉터리(`$TMPDIR/omnigent-<uid>/<harness>-native/`)에 두므로 데이터 디렉터리 밖에 위치합니다. 예를 들어 `omnigent/harnesses/qwen_native/bridge.py`를 참조하십시오.

## 참고

- 정본(canonical source of truth)은 이 문서가 아니라 코드입니다. `omnigent/process_logging.py`의 `data_dir()`와 `omnigent/harnesses/codex_native/bridge.py`의 `bridge_root()`에서 시작해 호출자를 따라가 보십시오. 각 하위 시스템은 docstring에 자체 경로를 문서화합니다.
- 기존 `~/.omnigent`에는 이 문서에 나열되지 않은 파일들이 있을 수도 있습니다: 수동으로 만든 백업(예: `chat.db.bak*`, `chat1.db`)이나 현재 코드가 더 이상 작성하지 않는 구버전 잔여물(예: `server.yaml`, `node-ca-bundle.pem`) 등입니다.
- 이 상태를 제거하려면 `omnigent uninstall --purge`가 트리를 처리합니다. `docs/UNINSTALL_DESIGN.md`를 참조하십시오.
