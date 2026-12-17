# Omnigent 기여 가이드

Omnigent를 개선하는 데 관심을 가져 주셔서 감사합니다. 이슈와 풀 리퀘스트를
환영합니다. 규모가 큰 변경 사항의 경우 접근 방식을 논의할 수 있도록 먼저 이슈를 열어 주세요.

이슈, 테스트, 예제 또는 로그에 비밀(secrets), 내부 URL, 고객 데이터 또는 비공개 구성을
포함하지 마세요.

## 이슈 우선순위 지정

메인테이너가 가장 중요한 작업을 먼저 볼 수 있도록 열려 있는 커뮤니티 이슈의 순위를 매깁니다.
이 순위는 트리아지(triage) 보조 도구이며, 제공 약속이나 로드맵 공약이 아닙니다.

LLM이 이슈 제목, 본문 및 라벨을 읽고 유형, 심각도 및 영향받는 영역을 분류합니다.
LLM이 최종 우선순위를 직접 지정하지는 않습니다. 우선순위는 결정론적 산술식으로 계산됩니다:

이슈 템플릿이 초기 유형을 제공하지만, 이슈 내용이 다른 유형을 나타내는 경우 자동화가
`Bug`, `Feature` 또는 `Docs` 라벨을 수정할 수 있습니다. 예를 들어 깨진 기존 동작을 설명하는
기능 요청은 버그로 재분류되며 아래의 버그 리포트 증거 요구 사항을 따릅니다.

```text
score = severity points × component weight + community-demand points
```

| 신호 | 현재 처리 방식 |
| --- | --- |
| Severity | S0=100, S1=60, S2=30, S3=10. 영향도와 도달 범위를 나타냅니다. |
| Component | 일치하는 영역 중 가장 높은 가중치, 현재 0.9–1.4. |
| Community demand | GitHub `+1` 반응은 최대 15점까지 추가되며, 12개 반응으로 상한이 제한됩니다. |
| Needs information | `needs-info` 라벨이 붙은 이슈는 누락된 정보가 도착할 때까지 점수가 0점입니다. |

점수는 다음과 같이 우선순위 라벨에 매핑됩니다:

| Priority | Score |
| --- | ---: |
| `P0-critical` | 100 이상 |
| `P1-high` | 60–99.99 |
| `P2-medium` | 25–59.99 |
| `P3-low` | 25 미만 |

경과 시간(Age), 준비 상태(readiness) 및 중복 수(duplicate-count) 조정은 현재 활성화되어 있지 않습니다.
컴포넌트 중요도는 별도의 신호이므로, 이슈가 특정 하네스나 하위 시스템에 영향을 미친다는 이유만으로
심각도를 높이지 않습니다.

모델에 맥락이 누락된 경우 메인테이너가 심각도, 컴포넌트 또는 우선순위 라벨을 수정할 수 있습니다.
자동화는 이러한 재정의를 보존하며 메인테이너가 설정한 우선순위를 자체 제안으로 덮어쓰지 않습니다.
이슈가 변경되면 대기열이 다시 실행되며, 변경되지 않은 LLM 분류는 재사용됩니다.

버그의 경우 관찰된 영향, 재현 증거, Omnigent 버전, 플랫폼 및 영향받는 하네스나 인증 모드를
포함해 주세요. 직접적인 재현 단계가 가장 좋지만, 명확한 간헐적 관찰, 통제된 테스트, 진단 정보 또는
실패하는 코드 경로에 대한 구체적인 분석 역시 메인테이너가 조사하기에 충분한 정보를 제공할 수 있습니다.
기능 요청의 경우 사용자 문제와 예상 도달 범위를 설명하세요. 기존 이슈가 본인에게 중요하다면
`+1` 반응을 사용하세요. 일반 댓글은 투표로 집계되지 않습니다.

점수 계산 구성과 컴포넌트 맵은
[`default_scoring.json`](.github/triage_v2/src/issue_prioritization/default_scoring.json)과
[`areas.json`](.github/areas.json)에 공개되어 있습니다.

## 응답 시간 및 비활성 이슈

우선순위는 메인테이너가 작업을 검토하는 순서를 결정할 뿐, 응답, 리뷰 또는 해결 기한을 설정하지 않습니다.
공개된 응답 목표를 수립하기 위해 노력하고 있으나 아직 SLA는 아닙니다. 현재로서는 이슈나 풀 리퀘스트에
대한 특정 응답 시간을 보장하지 않습니다.

30일 동안 활동이 없는 이슈는 `stale`로 표시되며, 이후 14일 동안 활동이 없으면 닫힙니다.
새로운 활동이 있으면 해당 비활성 기간이 초기화됩니다. `pinned`, `security` 또는 `bug` 라벨이 붙은
이슈는 면제됩니다.

60일 동안 활동이 없는 풀 리퀘스트는 `stale`로 표시되며, 이후 14일 동안 활동이 없으면 닫힙니다.
새로운 활동이 있으면 라벨이 제거되고 비활성 기간이 초기화됩니다. 이는 초안(draft)을 포함하여
기여자 PR과 메인테이너 PR 모두에 적용됩니다. `pinned` 또는 `security` 라벨이 붙은 PR은 면제됩니다.
소스 브랜치는 유지되며, 자동 종료 후 작성자는 `/reopen` 댓글을 달아 작업을 재개할 수 있습니다.
이 정책은 아래의 리뷰 상태 라벨 도입 이전의 오래된 PR에도 적용됩니다.

버그에 `needs-info` 라벨이 붙으면 자동화가 작성자에게 구체적으로 누락된 정보를 요청하고 7일의 응답 기한을
줍니다. 작성자가 답변하면 트리아지 패스가 다시 실행되며, 새로운 정보가 실행 가능(actionable)할 때만
라벨이 해제됩니다. 여전히 충분한 증거를 제공하지 않는 답변은 원래 기한을 초기화하지 않습니다.

기한이 지났을 때도 요청된 정보가 여전히 누락되어 있으면 이슈는 계획되지 않음(not planned)으로
자동 종료됩니다. 나중에 작성자가 답변하면 이슈가 다시 열리고 트리아지를 다시 거칩니다.
이 수명 주기는 일반 stale 정책과 별개이며, 그렇지 않으면 stale 종료에서 면제되었을 버그 리포트에도
적용됩니다.

작성자 응답을 기다리는 풀 리퀘스트는 [리뷰 상태 라벨](#review-state-labels)에 설명된 별도의 7일 정책을 따릅니다.

## 개발 환경 설정

이 저장소는 `web/` 아래에 선택적 프론트엔드를 포함한 Python 패키지입니다. 로컬 개발에는
[`uv`](https://docs.astral.sh/uv/)를 사용하세요:

**지원되는 개발 OS: macOS 또는 Linux.** 네이티브 Windows는 개발용으로 지원되지 않습니다 — 일부 테스트
의존성이 POSIX 전용이며(`pexpect`/`pyte`는 Windows에서 제외됨), 몇몇 모듈이 임포트 시점에 POSIX
표준 라이브러리를 임포트하거나 `os.getuid()`를 호출하며, `pre-commit` 훅은 Unix의 `.venv/bin/`
레이아웃을 가정하므로 `pytest`와 `pre-commit`이 네이티브로 통과할 수 없습니다. Windows에서는
**WSL2 (Ubuntu)**를 사용하고 **Linux** 파일시스템(`/mnt/c`가 아닌 `~/…`)에 클론하세요. 이것이 CI와
일치합니다. Git Bash는 충분하지 않습니다 — 네이티브 Windows Python을 실행하기 때문입니다.

먼저 로컬 사전 요구 사항을 설치하세요:

- Python 환경 및 의존성 관리를 위한 [`uv`](https://docs.astral.sh/uv/getting-started/installation/).
- 로컬 호스트가 실행하는 네이티브 Claude/Codex 터미널에 필요한 `tmux`
  (macOS에서는 `brew install tmux`, Debian/Ubuntu에서는 `apt install tmux`).
- 이러한 네이티브 Claude/Codex/Pi 터미널을 OS 샌드박싱하는 데 사용되는 `bubblewrap` (`bwrap`),
  **Linux 전용** (Debian/Ubuntu에서는 `apt install bubblewrap`). macOS는 내장 `seatbelt` 샌드박스를
  사용하므로 추가 도구가 필요 없습니다.
- `web/` 작업 시 `pnpm`(`corepack enable` 또는 `npm install -g pnpm`으로 설치)이 포함된 Node.js 22 LTS 이상.
- 권장되는 `omnidev` 로컬 개발 감독자(supervisor)용 Rust 도구 체인.

```bash
git clone https://github.com/omnigent-ai/omnigent.git
cd omnigent

uv python install
uv venv --python "$(cat .python-version)"
uv sync --extra all --group dev
source .venv/bin/activate    # 또는 명령 앞에 `uv run` 접두사 사용
```

저장소 전용 의존성은 PEP 735 그룹을 사용합니다: 정적 검사 및 코드 생성용 `lint`, pytest용 `test`,
그리고 둘 다 포함하는 `dev`. 제품 기능은 계속 설치 가능한 엑스트라(extras)로 유지됩니다.
일반 `uv sync`는 기본적으로 어느 그룹도 설치하지 않습니다.

내부 빌드에 사용되는 Databricks PyPI 프록시처럼 새 릴리스에 유예 기간(embargo)을 두는 패키지 미러는
`uv.lock`이 아니라 `pyproject.toml`에 선언된 요구 사항으로부터 omnigent를 설치합니다. 의존성의 최소 버전
하한(floor)을 올리거나 의존성을 추가할 때는 해당 미러가 이미 제공하는 릴리스로 하한을 유지하고, 더 새로운
릴리스는 `uv.lock`에서만 고정(pin)하세요. 미러에 접근할 수 있다면 병합 전에
`just check-internal-mirror`를 실행하세요. 이 명령은 `uv.lock`을 쓰지 않고 프록시를 통해 의존성을
해결(resolve)합니다. `young-dependency-floor` 커스텀 린트는 하한이 uv 쿨다운 기간 내의 릴리스를 필요로 할 때
실패합니다. 보안 수정과 같은 긴급한 버전 상향은 미러가 해당 릴리스를 제공하게 된 후 그 하한을 유지할 수
있습니다: 이유를 명시한 `custom-lint: disable-next` 주석으로 해당 요구 사항의 린트를 억제하세요.
이 예외(waiver)를 추가하거나 변경하면 작성자를 포함한 메인테이너가 `just check-internal-mirror`를
실행하고 `dependency-floor-approved` 라벨을 추가할 때까지 필수 Maintainer Approval 검사가 실패(red) 상태로
유지됩니다.

아래 검사가 모든 커밋과 푸시에서도 실행되도록 클론당 한 번 git 훅을 설치하세요
(`just ensure`가 설정의 일부로 이를 수행합니다):

```bash
just hooks            # 또는: uv run --no-sync pre-commit install
```

락파일: `uv.lock`은 CI가 고정하는 uv 버전(`.github/actions/setup-uv`)의 락 형식을 따릅니다.
예약된 락파일 작업이 해당 핀이 이동할 때 이를 마이그레이션하며, Dependabot PR은 락파일이 자동으로
복구됩니다. 메인테이너는 여전히 동일 저장소 PR에 `/regen` 댓글을 달아 강제로 재생성할 수 있습니다.

일반적인 검사:

Pyrefly는 저장소의 표준 Python 타입 검사기입니다.

```bash
uv run --no-sync pytest                      # Python 테스트 (e2e/live는 기본적으로 건너뜀)
uv run --no-sync ruff check . && uv run --no-sync ruff format --check .
uv run --no-sync pyrefly check               # Python 타입 검사 (코어 및 클라이언트 SDK)
uv run --no-sync pre-commit run --all-files
```

`session-list-visibility` 커스텀 규칙은 Python, JavaScript/TypeScript 및 셸 클라이언트에서
세션 목록(session-list) 요청에 명시적 가시성(visibility)이 있는지 검사합니다. 로컬 쿼리 빌더와
동일 파일 헬퍼를 추적하며, API의 호환성 기본값을 테스트할 수 있도록 직접적인 서버 테스트와 모의(mock)
픽스처는 제외됩니다. 전체 커스텀 린트를 실행하기 전에 웹 의존성(`pnpm install --frozen-lockfile --filter web`)을
설치한 다음 `uv run --no-sync python -m dev.lint.custom_lint`를 사용하세요.
검사기가 지원하는 패턴 외부에서 빌드된 요청의 경우, 쿼리 빌더가 가시성을 전송함을 확인한 뒤
해당 요청 줄에 `custom-lint: disable=session-list-visibility -- <reason>` 주석(또는 앞 줄에
`disable-next`)을 달아야 합니다.

`server-call-retry` 커스텀 규칙은 러너, 호스트, CLI 및 네이티브 하네스 코드에서 공유 일시적 오류
재시도(`omnigent/util/http_retry.py`의 예: `wait_out_rate_limits`, `omnigent/sdk_rate_limit.py`의
`RateLimitRetryTransport`, 또는 동기 CLI 코드용 `omnigent/server_rejection.py`의
`send_waiting_out_rate_limits`)를 거치지 않고 서버의 `/v1` 라우트를 호출하는 코드를 검사합니다.
기존 호출은 `dev/lint/server_call_retry_baseline.json`에 파일별로 기득권 예외(grandfathered) 처리되어
있으므로, 호출을 마이그레이션할 때 파일의 카운트를 낮추세요. 라이브니스 프로브(liveness probe)처럼
빠르게 실패(fail fast)해야 하는 호출은 첫 번째 줄에 `custom-lint: disable=server-call-retry -- <reason>`
주석이 필요합니다.

`web/`을 수정할 때:

```bash
cd web && pnpm install && pnpm run lint && pnpm run type-check && pnpm run build
```

`editors/vscode/`를 수정할 때:

```bash
cd editors/vscode && pnpm install && pnpm run type-check && pnpm run test && pnpm run build
```

## 로컬에서 실행하기

[테스트](#tests)에 설명된 가장 작은 관련 자동화 테스트부터 시작하세요.
전체 스택 수동 테스트에는 `omnidev`를 사용하세요.

### 권장: `omnidev`를 사용한 워크트리 안전 테스트

`omnidev`는 현재 체크아웃의 서버, 호스트 및 Vite 프론트엔드를 하나의 터미널에서 실행합니다.
각 워크트리를 포함한 각 체크아웃 경로는 격리된 상태, 구성, 데이터베이스, 아티팩트, 로그 및
자동 할당된 포트를 얻으므로, 일반 Omnigent 설치 및 다른 워크트리와 나란히 실행할 수 있습니다.

최신 체크아웃에서 감독자를 한 번 설치하세요:

```bash
cargo install --path dev/omnidev --force
```

그런 다음 테스트하려는 브랜치 체크아웃이나 워크트리 내부 어디서든 실행하세요. 새 워크트리는
먼저 자체 Python 환경이 필요합니다:

```bash
cd /path/to/omnigent-worktree
uv sync --extra all --group dev
omnidev
```

헤더에 표시된 정확한 `ui` URL을 여세요. Vite 포트가 `5173`이라고 가정하지 마세요.
`omnigent/` 아래의 Python 변경 사항은 서버와 호스트를 다시 로드하고, 프론트엔드 변경 사항은
Vite HMR을 사용합니다.

전역으로 설치된 `omnigent` 대신 해당 체크아웃과 격리된 상태를 사용하도록 패스스루(passthrough)를 통해
개발 파드에 대해 CLI 명령을 실행하세요:

```bash
omnidev omnigent config show
omnidev omnigent agent list
```

세 개의 프로세스를 모두 깔끔하게 종료할 수 있도록 `omnidev`를 포그라운드로 유지하고 `q` 또는 `Ctrl-C`로
종료하세요. 기존 Omnigent 세션 내부의 대화형 터미널에서도 작동하며, 현재 체크아웃이 테스트하려는 대상인지
확인하려면 `git rev-parse --show-toplevel`을 사용하세요.

로그 제어, 클린 상태 테스트, 백엔드 전용 및 LAN 모드, 기타 옵션은
[`dev/omnidev/README.md`](dev/omnidev/README.md)를 참고하세요.

### UI 전용 변경 사항: `just dev ui`

`web/`만 변경되었을 때 `just dev ui`는 백엔드를 시작하지 않고 기존 서버(로컬 서버, 다른 체크아웃의 파드,
또는 배포 환경)에 대해 이 체크아웃의 Vite UI를 실행합니다. `--server <url>`을 전달하거나 최근 서버를
선택하세요. 프로덕션 빌드를 제공하려면 `--prod`를, HTTPS 및 HTTP/2로 제공하려면 `--https`를 추가하세요.
[Remote UI](dev/omnidev/README.md#remote-ui)를 참고하세요.

### 플래그 게이트가 적용된 UI 기능 사용해 보기

UI 플래그 선택기에 나열된 플래그는 서버의 `OMNIGENT_FEATURES`를 변경하지 않고도 하나의 브라우저 및
UI 주소에 대해 켜거나 끌 수 있습니다: ⌘K (Ctrl+K)를 누르고 **Override UI feature flag…**를 실행한 뒤
On, Off 또는 Automatic을 선택하세요. 페이지가 다시 로드되며, 재정의가 적용된 동안 채팅 헤더에
호박색(amber) 플래그가 표시됩니다. 명령어가 없으면 먼저 ⌘K에서 **Enable feature preview: new
QuickPick command palette**를 검색하세요.
[기기별 UI 재정의](designs/FEATURE_FLAGS.md#per-device-ui-overrides)를 참고하세요.

### 세션 목록 새로 고침 설정

웹 및 임베디드 클라이언트는 `web/src/appConfig.ts`의 기본값을 공유합니다.
`sidebar.mineRefreshMs`의 기본값은 60,000 ms이고 `sidebar.sharedRefreshMs`의 기본값은
180,000 ms입니다. Vite를 시작하거나 프론트엔드를 빌드하기 전에 `VITE_MINE_REFRESH_MS`와
`VITE_SHARED_REFRESH_MS`를 설정하여 양의 정수 밀리초로 재정의할 수 있습니다. 예:

```bash
VITE_MINE_REFRESH_MS=120000 VITE_SHARED_REFRESH_MS=300000 pnpm --dir web dev
```

각 새로 고침은 로드된 윈도우를 요청하며, `sidebar.maxRefreshSessions`(기본값 200)로 상한이 제한됩니다.
해당 상한까지는 응답이 윈도우를 대체합니다. 이를 초과하면 최신 200개 행이 새로 고침된 부분을 대체하고
이전에 로드된 행은 유지됩니다. 에이전트 탐색(discovery)은 해당 캐시에서 처음 30개의 Mine 세션을 읽으며
추가 세션 목록 요청을 보내지 않습니다. 더 오래되었거나 공유된 세션에서만 발견되는 에이전트는 탐색되지 않으며,
내장 `/v1/agents` 카탈로그는 여전히 별도로 로드됩니다.

페이지네이션은 여전히 요청당 30개 행을 추가합니다. Mine 및 Shared 결과는 프론트엔드에서도 보는 이의
소유권 메타데이터와 대조하여 확인됩니다. 새로 고침 도중 Load more를 클릭하면 클릭이 해당 새로 고침이
끝날 때까지 기다린 다음, 업데이트된 커서를 사용하여 다음 30개를 가져와 캐시에 추가합니다.
Archived는 예약된 폴링 없이 열릴 때마다 새로 고침됩니다.

### 수동 3터미널 폴백

각 컴포넌트를 개별적으로 실행하거나 디버깅해야 할 때는 수동 흐름을 사용하세요. `omnidev`와 달리
상태를 격리하거나 포트를 할당하지 않습니다. 다음 명령은 기본 포트가 비어 있다고 가정합니다:

```bash
# 터미널 1: :6767에서 로컬 서버 실행
uv run omnigent server

# 터미널 2: 머신을 호스트로 등록
uv run omnigent host --server http://localhost:6767

# 터미널 3: 프론트엔드 개발 서버
cd web
pnpm run dev
```

프론트엔드 개발 서버가 출력한 Vite URL(보통 `http://localhost:5173/`)을 여세요.
호스트 등록이 되어 있어야 웹 UI가 파일시스템을 탐색하고 머신에서 새 세션을 시작할 수 있습니다 —
등록하지 않으면 웹 UI는 읽기/이어하기 전용이 됩니다.

`omni`는 `omnigent`의 별칭이므로 `omni host --server ...`도 작동합니다.
호스트 URL은 위치 인자로도 전달할 수 있습니다(`omnigent host
http://localhost:6767`). 호스트, 하네스 및 자격 증명에 대한 자세한 내용은 [README](README.md)를 참고하세요.

### 일회용 백엔드 전용 검증

웹 UI를 빌드하거나, 제공자 자격 증명을 구성하거나, 세션을 생성하거나, 에이전트를 실행하지 않고
소스 체크아웃에서 Python 백엔드와 로컬 API 서버를 검증하고 싶을 때 사용하세요 -- 작업 사본이나
현재 `main`에 대한 빠른 서버/API 스모크 테스트입니다.

[`scripts/backend-smoke.sh`](scripts/backend-smoke.sh)가 이를 자동화합니다:

```bash
scripts/backend-smoke.sh              # 18080 포트에서 부팅
PORT=18090 scripts/backend-smoke.sh   # 18080이 사용 중이면 포트 재정의
```

이 스크립트는 일회용 도구 체인 venv에 `uv`를 설치하고, `uv sync --frozen`을 실행하며,
API 전용 모드(`OMNIGENT_SKIP_WEB_UI=true`)로 서버를 시작하고, `/health`를 기다린 뒤
`/`, `/health`, `/docs`, `/v1/agents`, `/v1/sessions`에 대해 스모크 테스트를 수행하여
다섯 곳 모두에서 HTTP `200`을 기대합니다. 어느 한 검사라도 실패하면 0이 아닌 종료 코드로 종료합니다.

참고 사항:

- **`bash` 또는 `zsh`가 필요합니다** (스크립트의 `#!/usr/bin/env bash` 셔뱅이 이를 보장합니다);
  POSIX-`sh` 이식 가능 스크립트가 아닙니다. **또한** `python3`로 Python 3.12+, `git`, `curl`,
  그리고 PyPI로의 네트워크 접근이 필요합니다. 제공자 자격 증명은 필요하지 않습니다. **Linux와 macOS에서 작동합니다.**
- **완전히 격리된 일회용 환경:** 도구 체인 및 프로젝트 venv, 구성, 데이터, SQLite 데이터베이스,
  아티팩트, 로그 및 `pip`/`uv` 캐시 등 모든 아티팩트가 종료 시 삭제되는 하나의 `mktemp -d`
  런타임 디렉터리 아래에 위치하므로, 실행이 실제 `~/.omnigent`, `~/.config` / `~/Library` 또는
  패키지 캐시를 절대 건드리지 않습니다. `HOME`이 주 격리 수단이며(Linux의 `~/.config` 및 macOS의
  `~/Library`를 리디렉션함), 명시적 `UV_*` / `PIP_*` / `OMNIGENT_*` 재정의가 OS와 무관하게
  도구 체인과 앱 상태를 고정하고, 셸에 이미 export된 `XDG_*`가 상태를 실제 홈으로 되돌리지 못하도록
  `XDG_*`도 설정됩니다.
- **다루지 않는 항목:** 웹 UI, 모바일 접근, 사람 개입(human-in-the-loop) 승인 흐름,
  제공자 기반 세션 또는 에이전트 실행. 해당 영역을 작업할 때는 위의 전체 로컬 개발 흐름을 사용하세요.

## 테스트

`omnigent/` 아래의 동작을 변경하는 수정은 테스트와 함께 제공되어야 하며, 버그 수정은 수정 전에 실패하는
테스트를 추가해야 합니다. 순수 리팩터링, 이름 변경, 타입 전용 변경, 의존성 버전 상향 및 관찰 가능한
동작 변화가 없는 편집에는 새 테스트가 필요하지 않습니다.

변경 사항을 다루는 가장 작은 테스트를 우선 사용하세요. 영역 스위트 내의 빠르고 집중된 **단위 테스트**가
기본이며 대부분의 변경 사항에 필요한 수준입니다. 동작이 진정으로 여러 컴포넌트에 걸치는 경우에만
`tests/integration/`을 사용하고, 단위 테스트로 포착할 수 없는 전체 스택 흐름에만 `tests/e2e/`를
사용하세요 — 이들은 더 느리고 (e2e의 경우) 게이트웨이에 의존하므로 단위 테스트로 충분한 곳에 사용하지 마세요.

변경한 영역과 일치하는 스위트에 테스트를 배치하세요 — 대부분의 백엔드 영역은 `tests/` 아래에
소스 디렉터리 구조를 그대로 따릅니다:

| 변경된 영역 (`omnigent/…`) | 테스트 스위트 (`tests/…`) |
| --- | --- |
| `server/` | `server/` |
| `runner/` | `runner/` |
| `runtime/` | `runtime/` |
| `tools/` | `tools/` |
| `inner/` | `inner/` |
| `llms/` | `llms/` |
| `db/` | `db/` (특히 스키마 마이그레이션에는 테스트가 필수적입니다) |
| `policies/` | `policies/` |
| `repl/` | `repl/` |
| `entities/` | `entities/` |
| `stores/` | `stores/` |
| `host/` | `host/` |
| `spec/` | `spec/` |

이 위에 두 개의 교차(cross-cutting) 스위트가 있습니다:

- `tests/integration/` — 여러 컴포넌트(예: server + runtime)에 걸치며 단일 영역의 단위 테스트로
  포착되지 않는 동작.
- `tests/e2e/` — 실제 LLM을 대상으로 구동되는 전체 스택 흐름(세션, 런타임, 하위 에이전트 디스패치,
  클라이언트 도구 터널링, 전송 계층, 네이티브 하네스 브리지, 조향(steering)/취소). 이들은 느리고
  게이트웨이에 의존하므로 진정한 엔드투엔드 동작에만 사용하세요 — 다만 새로운 사용자 대상 기능을
  추가하는 PR은 **반드시** 최소 하나의 e2e 정상 경로(happy-path) 테스트를 포함해야 합니다
  (`.github/copilot-instructions.md` 참조).
  프론트엔드 전용 변경 사항은 대신 아래 지침을 따릅니다.

### 프론트엔드 (`web/`)

프론트엔드 변경 사항은 다른 도구 체인을 사용해 동일한 기준을 따릅니다:

- **동일 위치(colocated) Vitest 테스트** — 변경한 컴포넌트나 모듈 옆의 `*.test.ts`/`*.test.tsx` 파일 — 를
  우선 사용하고 `pnpm test`로 실행하세요.
  기존 테스트가 변경된 동작을 이미 다루고 있다면 그것으로 인정되며, 구체적인 공백이 있을 때 테스트를
  추가하거나 업데이트하세요.
- 단위 테스트나 컴포넌트 테스트가 적절히 다룰 수 없는 브라우저 동작이나 전체 사용자 흐름에는
  `tests/e2e_ui/` 아래의 Playwright 테스트를 사용하세요. 가능하면 기존 테스트를 확장하고,
  브라우저 테스트가 고유하게 검증하는 바를 설명하세요.
  UI 변경이라고 해서 자동으로 새 E2E 테스트나 기존 E2E 테스트 수정이 필요한 것은 아닙니다.
  기존 E2E UI 스위트는 CI에서 계속 실행됩니다.
- 백엔드와 마찬가지로 스타일링/포맷팅 전용 변경, 흐름 변경이 없는 문구 수정, 동작 변화가 없는
  리팩터링은 면제됩니다.

## Developer Certificate of Origin

이 저장소에 기여하려면 코드를 기여할 권리가 있으며 해당 코드가 오픈소스 라이선스를 준수함을
인증하기 위해 커밋에 서명(sign off)해야 합니다. [DCO](DCO)의 내용을 인증할 수 있다면 각 커밋 메시지에
`Signed-off-by` 줄을 추가하세요:

```
Signed-off-by: Joe Smith <joe.smith@email.com>
```

실명을 사용해 주세요 — 가명/익명 기여는 허용되지 않습니다. git 구성에 `user.name`과 `user.email`이
설정되어 있으면 `git commit -s`가 자동으로 sign-off를 추가합니다. 모든 풀 리퀘스트의 DCO 검사가
이를 강제하므로 서명되지 않은 커밋은 병합이 차단됩니다.

## 풀 리퀘스트

- `main`에서 브랜치를 분기하고, 변경 사항을 집중적으로 유지하며, 관련이 있을 때 테스트나 문서를 포함하세요.
- `git commit -s`로 커밋에 서명하세요(위의 [Developer Certificate of Origin](#developer-certificate-of-origin) 참조).
- **이슈를 참조하세요**(아래 참조).
- PR 템플릿을 채우세요. 버그 수정과 기능 추가는 Demo 또는 Test Plan에 재현 가능한 증거를 포함해야 합니다.
  **UI / 프론트엔드 변경**의 경우 "UI / frontend change" 상자를 체크하고, 리뷰어가 브랜치를 체크아웃하지
  않고도 새 동작을 볼 수 있도록 `Demo` 섹션에 **동영상 또는 이미지**를 첨부하세요.
- **Release notes** 아래에서 Yes/No 체크박스 중 정확히 하나만 선택하고 두 행을 모두 유지하세요.
  두드러진 사용자 대상 기능, 버그 수정, UX 변경 및 주요 호환성 변경(breaking changes)에만 Yes를 선택하고,
  **Changelog**에 사용자를 위한 한 줄 설명을 작성하세요.
  주요 호환성 변경은 반드시 Yes를 선택하고 호환성 영향을 설명해야 합니다.
  기능 플래그 뒤에 있는 기능은 사용자에게 플래그가 활성화된 경우에만 해당됩니다. 작은 수정이나 개선,
  비활성화된 플래그 뒤에 있는 기능, 사용자 영향이 없는 내부 변경에는 No를 선택하고 Changelog 섹션을
  삭제하세요. 전체 변경 로그에는 여전히 PR 제목을 사용하여 크레딧이 표시됩니다. 이는 작성자의 권장 사항을
  기록하며, 메인테이너가 릴리스 노트를 큐레이션합니다.

### CI 신선도(CI freshness)

통과한 CI는 각 워크플로의 최초 생성 시간으로부터 24시간 동안 유효합니다.
`Merge Ready`는 필수 CI 검사 중 가장 이른 만료 시각을 표시합니다. 그 기간 동안의 `main` 변경은
통과한 결과를 무효화하지 않습니다.

만료 후에는 `main`에서 PR 브랜치를 업데이트하고 새로운 CI가 완료되도록 하세요. 브랜치가 이미 최신 상태라면
새 커밋을 푸시하여 새 PR 워크플로를 트리거하세요. `/rerun`을 포함해 기존 워크플로를 재실행하는 것은
원래 경과 시간을 유지하므로 유효 기간을 갱신하지 않습니다. DCO 및 의도적으로 건너뛴(intentionally skipped)
검사는 만료되지 않습니다.

15분마다 예약된 스윕(sweep)이 `automerge` 라벨이 없는 PR을 포함하여 열려 있는 PR의 만료된 녹색 상태를
다시 확인합니다. GitHub이 예약된 실행을 지연시킬 수 있으므로, 유휴 PR은 스윕과 게이트 평가가 완료될 때
차단(blocked) 상태가 됩니다. 각 스윕은 최대 50개의 PR을 재평가하며, 아직 만료 시각이 기록되지 않은
오래된 상태보다 알려진 만료 건을 우선 처리합니다. 백로그가 크면 여러 번의 스윕이 걸립니다.
알려진 만료 건은 전체 게이트 평가와 동일한 헤드별(per-head) 잠금 아래에서 현재 상태를 다시 읽는 경량
작업을 사용한 다음, 여전히 만료된 경우에만 빨간색(red)으로 표시합니다. 이는 검사 열거 및 의존성 보고서
평가를 건너뛰며, 유효한 만료 시각이 없는 레거시 상태는 여전히 전체 평가가 필요합니다. 상태 기록기(status
writer)는 보류 중인 평가를 교체하지 않고 대기열에 추가합니다(헤드당 최대 100개의 보류 작업, 추가
도착분은 GitHub이 취소함). 일반 게이트 평가 역시 만료를 강제하며, 전체 평가만이 녹색 상태를 복원할 수 있습니다.

GitHub의 일반 병합 버튼, 네이티브 auto-merge 및 별도의 Dependabot auto-merge 워크플로는 게시된
`Merge Ready` 상태에 의존합니다. 이들은 재평가가 녹색 상태를 철회할 때까지 기록된 기한 이후에도
병합할 수 있으며, 타임스탬프를 독립적으로 강제하지 않습니다. `Merge Ready` 워크플로 자체는
GitHub에 녹색 게이트 병합을 요청하기 전에 타임스탬프를 다시 확인합니다.

쓰기 권한이 있는 사용자의 `/merge` 명령은 `automerge` 라벨로 요청을 기록하고 확인 응답을 게시합니다.
이후의 모든 게이트 평가는 CI 신선도를 확인한 후 해당 요청에 따라 동작할 수 있으므로, 겹치는 CI 이벤트가
요청을 폐기할 수 없습니다. 라벨을 직접 추가하는 것도 동일한 경로를 사용합니다.
요청을 취소하려면 `automerge` 라벨을 제거하고 이미 활성화되어 있다면 GitHub auto-merge를 비활성화하세요.

### 데이터베이스 마이그레이션 리뷰

스키마, 쿼리, 트랜잭션 또는 스토리지 코드를 변경할 때는
[데이터베이스 모범 사례](docs/DATABASE_BEST_PRACTICES.md)를 따르세요. Polly는 리뷰에서 이 문서를
참조하며 필수 요구 사항 위반을 차단 결함(blocking findings)으로 취급합니다.

`omnigent/db/migrations/` 아래의 변경 사항, `omnigent/db/alembic.ini` 변경 사항, 또는
[`.github/CODEOWNERS`](.github/CODEOWNERS) 변경 사항은 Edwin He (`@Edwinhe03`),
Aravind Segu (`@aravind-segu`), Corey Zumar (`@dbczumar`), Bryan Qiu (`@bbqiu`), 또는
Aaron Davidson (`@aarondav`) 중 최소 한 명의 GitHub 승인이 필요합니다.
메인테이너가 작성한 PR을 포함하여 리뷰어는 반드시 PR 작성자가 아닌 다른 사람이어야 합니다.

GitHub이 이러한 리뷰를 자동으로 요청합니다. `main-no-force-push` 규칙 집합은 코드 소유자(code-owner)
승인을 요구하며 변경 사항이 푸시된 후 오래된(stale) 승인을 해제합니다. 이 요구 사항은 CI 검사와 함께
GitHub에서 강제됩니다.

<a name="every-pr-needs-an-issue"></a>

### PR에 이슈가 필요한 경우

아래 예외 사항을 제외하고, 기여자가 작성한 풀 리퀘스트에는 이슈가 필요합니다. 이슈는 작업의 우선순위를
정하는 수단이므로, 이슈가 없는 PR은 분류되지 않은 채 도착해 더 오래 기다리게 됩니다.

**메인테이너가 작성한 풀 리퀘스트는 변경 유형과 관계없이 면제됩니다.** 메인테이너는 유용할 때 기존 이슈를
연결할 수 있지만, 단지 이 요구 사항을 충족하기 위해 이슈를 새로 만들 필요는 없습니다.

PR 설명에 이슈를 참조하세요. 어떤 키워드를 사용할지는 PR이 이슈를 완료하는지 여부에 따라 다릅니다:

| 작성한 PR | 작성할 내용 | 효과 |
| --- | --- | --- |
| 이슈를 완료함 | `Closes #123` (또는 `Fixes` / `Resolves`) | GitHub이 PR을 연결하고 병합 시 이슈를 닫습니다 |
| 이슈를 향한 한 단계임 | `Part of #123` (또는 `Related to` / `Towards` / `Refs`) | 이슈가 열려 있는 상태로 유지됩니다 |

해당하는 경우 GitHub이 실제 링크를 기록하고 대신 이슈를 닫아 주므로 `Closes`가 선호됩니다.
부분적인 변경 사항에 대해서는 `Closes`라고 주장하지 마세요: 작업이 완료되기 전에 이슈가 닫히지 않도록
두 번째 행의 키워드 중 하나를 대신 사용하세요. 사이드바의 **Development** 섹션에서 닫을 이슈를 연결할
수도 있으며, 이는 `Closes` 키워드와 동일하게 취급됩니다.

단순히 `#123`만 적는 것은 충분하지 않습니다. 이는 이 PR에 대해 아무것도 말하지 않는 교차 참조만
생성하므로, 위의 키워드 중 하나와 짝지어 사용하세요. 또한 참조는 반드시 **이슈**를 가리켜야 합니다:
다른 풀 리퀘스트를 지정하는 것은 추적 기록이 아니므로 인정되지 않습니다.

**변경 사항에 대한 이슈가 아직 없나요?** PR에 이슈가 필요한 경우, 먼저 이슈를 연 다음 참조하세요.
이를 통해 코드를 작성하기 전에 메인테이너가 접근 방식을 확인할 수 있습니다.

순수 **Refactor / chore**, **Docs**, 또는 **Test / CI** 작업처럼 사용자에게 보이는 동작 변화가 없는
변경에 대해서는 기여자가 작성한 PR도 면제됩니다. PR이 이에 해당한다면 *Type of change* 아래에서 해당
상자를 체크하세요. 그러면 이슈가 필요하지 않습니다. 버그를 수정하거나, 기능을 추가하거나, UI를 변경하는
다른 기여자 작성 PR은 문서나 테스트를 함께 수정하더라도 이슈가 필요합니다.

봇은 이슈를 참조하지 않은 비면제 PR에 한 번 댓글을 달고 `needs-issue` 라벨을 붙입니다.
이슈를 참조하면 라벨이 자동으로 해제됩니다. **7일** 후에도 여전히 `needs-issue` 라벨이 붙어 있는 PR은
아래의 `waiting-on-author`와 동일한 방식 및 동일한 이유로 닫힙니다: 변경에 대한 판단이 아니라 리뷰 대기열을
읽기 쉽게 유지하기 위함입니다. 이는 되돌릴 수 있으므로 참조를 추가한 뒤 `/reopen` 댓글을 다세요.

### 리뷰 상태 라벨

두 개의 라벨이 누구의 차례인지 추적합니다. 둘 다 자동화로 관리되므로 직접 적용할 필요가 없습니다.

| 라벨 | 의미 |
| --- | --- |
| `waiting-on-author` | 메인테이너가 피드백을 남겼습니다. PR은 작성자 차례입니다. |
| `waiting-for-review` | 작성자가 응답했습니다. 리뷰어의 대기열로 다시 들어갔습니다. |

세 번째 라벨인 `needs-issue`는 이 두 개와 별개입니다: 누군가가 답변을 기다리고 있다는 뜻이 아니라 PR이
이슈를 참조하지 않았음을 나타냅니다. [PR에 이슈가 필요한 경우](#when-a-pr-needs-an-issue)를 참고하세요.

메인테이너가 PR을 리뷰하거나 댓글을 달면 `waiting-on-author`가 설정됩니다. 커밋을 푸시하거나,
댓글을 달거나, 리뷰에 답글을 달면 해당 라벨이 자동으로 해제되고 대신 `waiting-for-review`가 붙으며,
이는 리뷰어에게도 다시 알림(re-ping)을 보냅니다. 재리뷰를 따로 요청할 필요가 없습니다.

답변이나 새 커밋 없이 **7일** 동안 `waiting-on-author` 상태에 머문 PR은 리뷰 대기열을 읽기 쉽게
유지하기 위해 닫힙니다. 이는 변경에 대한 판단이 아니며 되돌릴 수 있습니다: `/reopen` 댓글을 다세요(아래 참조).

**2026년 8월 5일 기준**으로 메인테이너는 새 풀 리퀘스트에 대해 이 프로세스를 따릅니다. 그 이전에 열린
PR은 별도로 처리되고 있으므로 오래된 PR에는 아직 이러한 라벨이 없을 수 있으며, 그것이 잊혔다는 의미는
아닙니다. 이슈 연결 규칙 역시 해당 날짜 이후에 열린 PR에만 적용되므로, 오래된 PR에 소급하여 이슈를
연결하도록 요청받지 않습니다.

### 닫힌 PR 다시 열기

자동화가 PR을 닫았고(예: 중복으로 처리되어) 그것이 잘못되었다고 생각되면 PR에 `/reopen` 댓글을 다세요.
봇이 대신 다시 열어 줍니다. GitHub은 메인테이너만 Reopen 버튼을 누를 수 있도록 허용하므로, 이 명령이
작성자 본인이 직접 다시 여는 방법입니다. 손으로 직접 닫은 PR에도 사용할 수 있습니다.

PR 작성자만 이 명령을 사용할 수 있으며, 메인테이너가 의도적으로 닫은 PR은 덮어쓰지 않습니다. 그런
경우에는 대신 댓글로 요청하세요. 또한 소스 브랜치가 여전히 존재해야 합니다. 브랜치를 삭제했다면 다시
푸시한 뒤 이전 PR을 링크하여 새 PR을 여세요.
