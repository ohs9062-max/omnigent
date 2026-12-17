# 업그레이드 경험: `omni upgrade` + 새 릴리스 알림

Omnigent가 PyPI 릴리스 전반에 걸쳐 사용자의 CLI와 CLI가 실행하는 로컬 프로세스를 최신 상태로 유지하는 방법입니다. 세 가지 구성 요소가 함께 제공됩니다:

1. 업그레이드 후 실행 중인 로컬 서버가 새 코드로 자동 교체되도록 하는 **버전 인식 서버 시그니처(version-aware server signature)**.
2. CLI를 업그레이드하고 로컬 서버 / 데몬 / 러너를 우아하게 교체(cycle)하는 **`omni upgrade`** 명령.
3. 실제로 PyPI에 더 새로운 릴리스가 있을 때만 표시되며 `omni upgrade`를 안내하는 **"release available" 알림**.

## 배경

- CLI는 `omnigent` / `omni` → `omnigent.cli:main()`으로 배포되며, 설치된 버전은 `importlib.metadata.version("omnigent")`에서 가져옵니다.
- 릴리스는 `.github/workflows/release-omnigent.yml`을 통해 세 개의 동일 버전(lockstep) 패키지(`omnigent`, `omnigent-client`, `omnigent-ui-sdk`)를 PyPI에 게시합니다. **GitHub Releases는 생성되지 않으므로**, "최신 버전"의 정본(source of truth)은 PyPI JSON API인 `https://pypi.org/pypi/omnigent/json` → `info.version`입니다.
- 로컬 서버는 `:6767`에서 실행되는 분리된(detached) 프로세스이며, `~/.omnigent/local_server.pid`와 설정 시그니처 사이드카 파일(`local_server.sig`)로 추적됩니다. `ensure_local_omnigent_server()`는 **기록된 시그니처가 일치할 때만** 정상(healthy) 서버를 재사용하며, 그렇지 않으면 중지하고 재시작(respawn)합니다. 모든 영구 상태는 프로세스 메모리가 아닌 sqlite(`~/.omnigent/chat.db`)에 저장되므로 서버를 교체(cycle)해도 안전합니다.
- PR #172는 *설치 경과 시간*을 기준으로 잔소리하던 초기 시작 시 검사(이미 최신 버전일 때도 발생함)를 제거했으며, 해당 검사는 핫 패스에서 동기식 `git fetch`를 수행하고 있었습니다. 모듈(`omnigent/update_check.py`)은 휴면 상태로 트리에 남아 있었고, 이 작업은 해당 모듈을 올바르게 다시 연결합니다.

## 핵심 제약사항

실행 중인 Python 프로세스를 핫패치(hot-patch)할 수는 없습니다. "실행 중인 서버/데몬/러너를 우아하게 업그레이드한다"는 것은 실제로 **교체(cycle)한다**는 의미입니다:

- **서버 / 데몬** — 중지하고 재시작해도 안전함; sqlite에서 상태를 복구(rehydrate)합니다.
- **러너(Runners)** — 실행 중인 러너는 *현재 동작 중인 에이전트 루프*이므로 실행 도중에 새 코드를 채택할 수 없습니다. 현실적인 선택지는 **드레인(drain)**(현재 작업을 마치게 두고 새 세션은 새 코드를 사용)하거나 **중지(stop)**(진행 중인 작업 손실)뿐입니다.

## 1. 버전 인식 서버 시그니처

`server_config_signature()` (`omnigent/host/local_server.py`)는 이제 해석된(resolved) 인증 소스와 함께 설치된 패키지 버전도 시그니처에 포함합니다:

```python
payload = json.dumps({"auth": resolve_auth_source(), "version": version}, sort_keys=True)
```

효과: `omni upgrade` **또는** 수동 `uv tool upgrade` 등 *어떤* 업그레이드 이후에도 다음 CLI 명령이 실행 중인 서버의 기록된 시그니처가 더 이상 일치하지 않음을 감지하고 **기존** 설정 불일치(config-drift) 재시작 경로를 통해 새 코드로 재시작합니다. 이것이 핵심입니다: 사용자가 전용 명령을 실행하지 않더라도 "실행 중인 서버의 업그레이드"가 동작합니다. (등록된 배포판(distribution)이 없는 소스 트리에서 실행할 때는 빈 버전이 들어가며 영향을 받지 않습니다.)

## 2. `omni upgrade`

`omnigent/cli.py`, `upgrade` 명령. 흐름:

1. 소스 체크아웃 / editable 설치(`_find_repo_root()` / `is_editable`)인 경우 중단하고 사용자에게 `git pull`을 실행하도록 안내합니다.
2. 설치 형태를 읽고(`_read_installed_wheel_info`) 설치된 버전을 구성된 인덱스의 최신 버전과 비교합니다(`fetch_latest_version`, PEP 440 비교).
   - 이미 최신 상태인 경우 → 보고하고 0으로 종료.
   - `--check` → 사용 가능한 버전 차이를 출력하고 0이 아닌 코드로 종료(스크립트에서 활용 가능).
3. **드레인 후 대기(Drain and wait)** (기본값): 업그레이드가 실행 중인 에이전트 턴을 강제 중단시키지 않도록, 로컬 서버의 *연결된* 세션들이 유휴 상태가 될 때까지 폴링합니다. `--force`는 즉시 중지(SIGTERM→SIGKILL)합니다. `Ctrl-C`는 대기를 중단합니다.
4. 서버 + 데몬 중지 (`_stop_local_server_and_daemon`) — 실행 중인 프로세스가 절반만 업그레이드된 모듈을 제공하지 않도록 코드를 교체하기 *전에* 수행합니다.
5. 설치 도구에 맞는 업그레이드 명령 실행 (`_build_upgrade_suggestion` + `_run_upgrade_command`): `uv tool upgrade omnigent`, `pip install -U omnigent`, `pipx upgrade omnigent`, `--reinstall <vcs_url>` 등.
6. **지연 재시작(Lazy respawn)**: 서버를 바로 다시 시작하지 않습니다. 다음 `omni` 명령이 위의 시그니처 변경을 통해 새 코드의 새 서버를 시작합니다.

2단계와 5단계의 대부분은 이미 `update_check.py`에 있던 헬퍼를 재사용합니다.

## 3. "Release available" 알림 (PR #172 재구현)

`omnigent/update_check.py`, 설치된 wheel 경로; `main()`에서 `_should_skip_update_check(argv)`와 `sys.stderr.isatty()` 게이트 뒤에 연결됩니다.

- **더 새로운 버전일 때만**: 설치된 버전과 캐시된 최신 버전을 비교하며, `latest > current`일 때만 알립니다.
- **구성된 인덱스 인식**: `fetch_latest_version`은 PyPI의 Warehouse 전용 JSON API가 아니라 해석된 인덱스의 Simple Repository API(PEP 691 JSON, PEP 503 HTML 폴백)를 조회합니다. `_resolve_index_url()`은 `OMNIGENT_INDEX_URL` / `UV_INDEX_URL` / `PIP_INDEX_URL`을 확인한 다음 uv/pip **설정 파일**(`uv.toml`의 `index-url` 또는 기본 `[[index]]`, `pip.conf`의 `[global] index-url`)을 확인하며, 기본값은 `pypi.org/simple`입니다. 따라서 미러가 설정 파일에 들어 있는 일반적인 경우에도 사내 미러 / 폐쇄망(air-gapped) 환경에서 동작하며, `omni upgrade`가 가져오는 대상과 일치합니다.
- **릴리스당 한 번만 표시**: 캐시가 `last_notified_version`을 추적하므로, 알림은 새 버전당 한 번만 표시되고 매 실행마다 표시되지 않습니다.
- **핫 패스에서 절대 실행 안 함**: 포그라운드는 캐시만 읽습니다(즉시 완료). 네트워크 조회는 다음번 실행을 위해 캐시를 갱신하는 **분리된(detached)** 백그라운드 프로세스(`refresh_update_cache`, CLI로 재귀 호출되지 않도록 `python -c`로 실행)에서 수행됩니다.
- **조용함 + 옵트아웃**: TTY 전용이며, `--help` / `version` / 내부 TUI 명령 / `upgrade` 자체에서는 건너뛰고, `OMNIGENT_NO_UPDATE_CHECK`로 끌 수 있습니다.
- 개발 클론은 기존 git "commits behind origin/main" 알림(`git pull` 안내)을 변경 없이 유지합니다.

알림은 `omni upgrade`를 안내하며, 더 이상 스스로 대화형 업그레이드를 실행하지 않습니다(그 역할은 해당 명령으로 이전되었습니다).

## 결정 사항

- **정본(Source of truth)**: 구성된 패키지 인덱스의 Simple Repository API(기본값 `pypi.org/simple`; `OMNIGENT_INDEX_URL` / `UV_INDEX_URL` / `PIP_INDEX_URL` 및 uv/pip 설정 파일 준수). 프리릴리스가 아닌 최신 버전을 선택합니다. GitHub Releases는 생성되지 않습니다.
- **드레인 정책**: 기본값은 드레인 후 대기(drain-and-wait), 즉시 중지는 `--force`.
- **재시작**: 지연 재시작(자동 재시작 없음) — 가장 단순하고 예상치 못한 동작이 가장 적음.
- **알림 빈도**: 새 릴리스당 한 번.

## 범위 외 (향후 후속 작업 후보)

- 진정한 롤링 드레인(새 포트에 새 서버를 띄우고 이전 서버는 마무리) — 로컬 단일 사용자 서버에는 불필요함.
- 프리릴리스 / 채널 옵트인(현재 프로브는 프리릴리스를 필터링함).
- 프로젝트 로컬 `uv.toml` / `pyproject [tool.uv]` 인덱스 URL (`uv tool install`이 전역 도구를 해석하는 방식에 맞춰 사용자/시스템 uv 설정과 pip.conf만 읽음; 그 외에는 `OMNIGENT_INDEX_URL` 사용).
- 자신이 실행하지 않은 서버에 연결할 때의 `/api/version` 불일치 경고.
- `OMNIGENT_NO_UPDATE_CHECK`를 반영하는 `config` 토글.
