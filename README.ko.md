<div align="center">

# <img src="https://raw.githubusercontent.com/omnigent-ai/omnigent/main/docs/images/omnigent-logo.svg" alt="" height="38" valign="middle" /> Omnigent

### 모든 AI 에이전트를 위한 오픈소스 메타 하네스.

Omnigent는 Claude Code, Codex, Cursor, OpenCode, Goose, Antigravity, GitHub Copilot, Devin, Kiro, Qwen Code, Kimi Code, Grok Build, Jcode, Hermes, Pi, OpenAI Agents / Open Responses 및 직접 작성한 에이전트를 아우르는 공통 오케스트레이션 계층을 제공하는 오픈소스 **메타 하네스(meta-harness)**입니다. 코드를 다시 작성하지 않고 하네스를 교체하거나 결합하고, 정책과 샌드박싱을 적용하며, 터미널·브라우저·휴대폰·네이티브 데스크톱 앱 등 어떤 기기에서든 실시간으로 협업하세요.

[![PyPI version](https://img.shields.io/pypi/v/omnigent.svg)](https://pypi.org/project/omnigent/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://github.com/omnigent-ai/omnigent/blob/main/LICENSE)
[![Discord](https://img.shields.io/badge/Discord-join-5865F2?logo=discord&logoColor=white)](https://discord.gg/omnigent)
![Status: alpha](https://img.shields.io/badge/status-alpha-orange.svg)

[omnigent.ai](https://omnigent.ai) · **[⬇️ macOS 데스크톱 앱 다운로드](https://omnigent.ai/quickstart/install#install-the-desktop-app)**

</div>

<p align="center">
  <img src="https://raw.githubusercontent.com/omnigent-ai/omnigent/main/docs/images/omnigent-desktop.png" alt="Omnigent 데스크톱 앱: 고정된 세션과 프로젝트별로 그룹화된 세션이 사이드바에 있는 상태에서 새 세션 시작하기" width="720" />
</p>

---

## 왜 Omnigent인가요?

Omnigent를 사용하면 다음을 할 수 있습니다:

- **📱 휴대폰을 포함한 어떤 기기에서든 에이전트와 작업하세요.** 세션이 어디서나 이어집니다: 터미널에서 시작하고, 브라우저에서 계속하고, 휴대폰에서 이어받으세요. 메시지, 하위 에이전트(sub-agents), 터미널, 파일이 계속 동기화됩니다.

- **🤖 여러 에이전트를 감독하세요.** Claude Code, Codex, Cursor, OpenCode,
  Goose, Antigravity, GitHub Copilot, Devin, Kiro, Qwen Code, Kimi Code, Grok
  Build, Jcode, Hermes, Pi, OpenAI Agents / Open Responses 및 커스텀 에이전트(YAML로 정의)를
  같은 세션에서 함께 조합하세요. 한 에이전트에게 다른 에이전트의 작업을 리뷰하도록 요청하거나,
  각기 다른 강점을 가진 에이전트들에 작업을 나누어 맡기세요.

- **🔌 어떤 모델이든 사용하세요.** 퍼스트 파티 API 키, Claude/ChatGPT 구독,
  또는 호환되는 모든 게이트웨이까지 모두 일급(first-class)으로 지원합니다.

- **🤝 협업하세요.** 세션을 공유하여 팀원들이 에이전트와 대화하고 실시간으로 작업하는 모습을 지켜보거나,
  내 머신에서 함께 조작(co-drive)하거나, 대화를 포크(fork)하여 각자 독립적으로 이어갈 수 있습니다.

- **☁️ 클라우드 샌드박스에서 에이전트를 실행하세요.** 노트북이 필요 없습니다: CLI에서 실행하거나
  서버가 세션별로 프로비저닝(*관리형 호스트(managed hosts)*)하는 일회용
  [Modal](https://modal.com), [Daytona](https://www.daytona.io),
  [Blaxel](https://blaxel.ai),
  [Islo](https://islo.dev), [E2B](https://e2b.dev),
  [Gensee](https://gensee.ai),
  [CoreWeave](https://docs.coreweave.com/products/sandboxes),
  [Kubernetes](https://kubernetes.io), [OpenShell](https://github.com/NVIDIA/OpenShell),
  [Boxlite](https://github.com/boxlite-ai/boxlite),
  [microsandbox](https://github.com/superradcompany/microsandbox), 또는
  [Databricks](https://www.databricks.com) 샌드박스에서 세션을 실행하세요.

- **🛡️ 에이전트를 거버넌스하세요.** 위험한 작업 전에 승인을 받기 위해 일시 중지하거나,
  비용 상한을 두거나, 에이전트가 접근할 수 있는 도구를 제한하는
  [정책(policies)](#6-govern-your-agents-with-policies)을 만드세요.
  정책은 서버 전체, 특정 에이전트, 또는 단일 채팅에 적용할 수 있습니다.

---

## 빠른 시작

### 1. 설치

명령어 한 줄로 Omnigent와 필요한 모든 항목을 설치합니다:

```bash
curl -fsSL https://raw.githubusercontent.com/omnigent-ai/omnigent/main/scripts/install_oss.sh | sh
```

설치 프로그램에는 Databricks 지원이 포함되어 있으며 Omnigent와 함께 Databricks CLI를
설치하거나 워크스페이스 로그인을 지원하는 기존 CLI를 재사용합니다.
이를 제외하려면 `--no-databricks`를 전달하세요.

<details>
<summary>선택적 통합 및 엑스트라(extras)</summary>

선택적 통합이 필요한가요? 설치 프로그램에 하나 이상의 엑스트라를 전달하세요:

```bash
curl -fsSL https://raw.githubusercontent.com/omnigent-ai/omnigent/main/scripts/install_oss.sh | sh -s -- --extra modal,e2b
```

Antigravity SDK 엑스트라는 Databricks 의존성과 충돌합니다.
`--no-databricks --extra antigravity`로 설치하세요.

사용 가능한 사용자용 엑스트라는 다음과 같습니다:

- **모델 제공자:** `databricks` (기본 포함), `bedrock`, `vertex`
- **샌드박스 제공자:** `modal`, `daytona`, `blaxel`, `boxlite`, `microsandbox`,
  `cwsandbox`, `e2b`, `openshell`, `kubernetes`
- **SDK 하네스:** `antigravity`, `copilot`, `cursor`, `agents-sdk`
- **스토리지 및 메모리:** `s3`, `hindsight`

</details>

<details>
<summary>수동 설치를 선호하시나요?</summary>

Omnigent에는 **Python 3.12+**가 필요합니다. `omnigent` 패키지를 설치하세요:

```bash
uv tool install omnigent        # 또는: pip install "omnigent"
```

수동 설치도 동일한 엑스트라 구문을 사용합니다. 예:

```bash
uv tool install "omnigent[databricks,modal]"
```

또는 [Homebrew](https://github.com/omnigent-ai/homebrew-tap)로 설치:

```bash
brew install omnigent-ai/tap/omnigent
```

패키지 미러가 필요한 네트워크에서 소스 빌드를 하려면 아래 예제 URL을
사용하는 미러로 바꾸세요:

```bash
HOMEBREW_PIP_INDEX_URL='https://pypi.example.com/simple' \
HOMEBREW_CARGO_INDEX_URL='https://cargo.example.com/index/' \
  brew install --build-from-source omnigent-ai/tap/omnigent
```

PyPI 설정은 pip의 격리된 빌드 의존성도 미러를 거치도록 라우팅합니다.
Cargo 설정은 `sparse+` 접두사 없이 `/`로 끝나는 sparse 레지스트리 인덱스 URL을 받습니다.
두 재정의(override)는 선택 사항이며 사전 빌드된 bottle 설치에는 영향을 미치지 않습니다.

또는 저장소에서 직접 설치:

```bash
uv tool install -q --python 3.12 git+https://github.com/omnigent-ai/omnigent.git
```

</details>

<details>
<summary>도구 체인 및 사전 요구 사항 (설치 프로그램이 누락된 도구를 보고하는 경우)</summary>

- **`uv`** (필수). https://docs.astral.sh/uv/getting-started/installation/
  설치 프로그램이 설치를 도와줍니다.
- **`git`** (필수).
- **`npm`**이 포함된 **Node.js 22 LTS 이상** (`omnigent run`이 설치하는
  코딩 하네스 CLI용) 및 **`pnpm`** (웹 UI용). 단일 Node 설치로
  둘 다 얻을 수 있으며, pnpm은 `corepack enable` 또는
  `npm install -g pnpm`으로 사용할 수 있습니다.
- **Devin CLI** (선택 사항), `omnigent devin`용:
  `curl -fsSL https://cli.devin.ai/install.sh | bash`로 설치한 뒤 `devin auth login`으로
  로그인하세요. Devin 도구 승인은 Chat 승인 카드로 표시되며
  (`PermissionRequest` 훅이 웹 UI로 미러링됨) 내장 Terminal에서도 응답할 수 있습니다.
  `docs/devin-native.md`를 참고하세요.
- **Kiro CLI** (선택 사항), `omnigent kiro`용:
  `curl -fsSL https://cli.kiro.dev/install | bash`로 설치한 뒤 Kiro에 로그인하세요.
  Kiro 도구 승인은 내장 Terminal에서 응답할 수 있으며, 지원되는
  일회성 승인은 Chat 카드로도 표시됩니다.
  `docs/kiro-native-elicitation.md`를 참고하세요.
- **`tmux`**, 네이티브 `omnigent <harness>` 터미널 래퍼
  (`claude`, `codex`, `cursor`, `devin`, `hermes`, `kiro`, `pi`)에 필요
  (`brew install tmux` / `apt install tmux`; 설치 프로그램이
  설치를 제안합니다).
- **`bubblewrap`** (`bwrap`), **Linux 전용**. 네이티브 `omnigent <harness>`
  터미널 래퍼와 `pi` 하네스는 각 에이전트 터미널을 `bwrap` OS 샌드박스로 감쌉니다.
  Linux에서는 이 격리가 필수이므로 `bwrap` 바이너리가 없으면 해당 터미널이 시작되지 않습니다
  (`apt install bubblewrap`; 설치 프로그램이 설치를 제안합니다). macOS는
  내장 `seatbelt` 샌드박스를 사용하므로 추가 도구가 필요 없습니다.
- **Databricks.** 부트스트랩 설치 프로그램에는 `databricks` 엑스트라와
  Databricks CLI가 포함됩니다. uv로 직접 설치하는 경우
  `uv tool install "omnigent[databricks]"`를 사용하고
  [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/install)를
  별도로 설치하세요. 워크스페이스 호스팅 서버에는
  `omnigent login <workspace-url>/omnigent`로 로그인하세요.

</details>

<details>
<summary>Windows (네이티브)</summary>

Omnigent는 Windows에서 네이티브로 제한된(degraded) 모드로 실행됩니다. `install_oss.sh`
부트스트랩은 POSIX 전용이므로 `uv`로 직접 설치하세요:

```powershell
uv tool install --python 3.12 omnigent
# 또는 저장소에서 설치:
uv tool install --python 3.12 git+https://github.com/omnigent-ai/omnigent.git
```

Windows에서 작동하는 기능: `omnigent server`, 웹 UI 및 SDK 기반
하네스(`claude-sdk` / `cursor` / `codex` 하네스를 사용하는 `omnigent run <agent.yaml>`).
에이전트는 프로세스 트리 격리를 위해 Windows **Job Object** 아래에서 실행됩니다.

Windows에서 지원되지 **않는** 기능 (이 기능들은 Linux/macOS 또는 WSL을 사용하세요):

- 네이티브 `omnigent claude` / `omnigent codex` / `omnigent cursor`
  tmux/PTY 터미널 래퍼 (대신 SDK 하네스나 웹 UI를 실행하세요);
- `bwrap`/`seatbelt` 파일시스템 및 네트워크 샌드박싱과 L7 이그레스(egress) 프록시
  — Job Object 백엔드는 프로세스 트리를 포함하고 리소스 제한을 적용하지만,
  파일시스템이나 네트워크는 격리하지 **않습니다**.

</details>

<details>
<summary>새 릴리스로 업데이트하기</summary>

PyPI에 더 새로운 릴리스가 올라오면 Omnigent는 여기를 안내하는 한 줄 알림을
(릴리스당 한 번) 표시합니다. 업데이트하려면:

```bash
omni upgrade            # 설치 방식을 감지하고, 로컬 서버를 드레인(drain) 및 중지한 뒤
                        # 일치하는 업그레이드 명령어를 실행합니다
omni upgrade --check    # 더 새로운 릴리스가 있는지만 보고합니다
```

`omni upgrade`는 로컬 서버를 중지하기 전에 진행 중인 에이전트 세션이 끝날 때까지 기다립니다
(즉시 중지하려면 `--force` 전달). 다음 `omni` 명령을 실행하면 새 버전으로 서버가 다시 시작됩니다.
소스 체크아웃은 대신 `git pull`로 업데이트합니다. 알림을 끄려면 `OMNIGENT_NO_UPDATE_CHECK=1`을 설정하세요.

`uv tool` 설치에서 `mutable hard-link alias` 오류로 샌드박스 시작에 실패하면,
의존성을 복사본으로 재설치하세요. 이 검사는 이전 릴리스에서 만든 설치를 포함해
설치된 런타임 레이아웃에 따라 달라집니다:

```bash
uv tool upgrade --reinstall --link-mode copy omnigent
```

이 검사는 구성된 패키지 인덱스(`UV_INDEX_URL` / `PIP_INDEX_URL` 및 `uv.toml` / `pip.conf`
준수, 기본값 PyPI)에 쿼리하므로 사설 미러도 별도 설정 없이 작동합니다. 필요한 경우 `OMNIGENT_INDEX_URL`로 재정의하세요.

**나이틀리 빌드(Nightly builds).** 매일 밤(약 04:30 UTC) CI가 통과한 `main`의
최신 커밋에 `vX.Y.Z.devYYYYMMDD` 프리릴리스 태그가 붙습니다. 나이틀리는 PyPI 릴리스가 아니라
git 태그이므로 설치 시 소스에서 빌드하며 `git`, Node.js 22+ 및 `pnpm`이 필요합니다:

```bash
omni upgrade --nightly          # 최신 나이틀리로 이동
omni upgrade --nightly --check  # 새 나이틀리가 나왔는지 보고
```

나이틀리 설치에서는 릴리스 알림이 표시되지 않으며 일반 `omni upgrade`는 현재 태그를 유지하므로,
최신 상태를 유지하려면 `omni upgrade --nightly`를 다시 실행하거나
[`scripts/update_nightly.sh`](scripts/update_nightly.sh)를 예약 실행하세요.
데스크톱 앱이 로컬 서버를 시작할 때는 설치된 `omni`를 사용하므로 나이틀리 웹 UI를 제공하지만,
데스크톱 앱 자체는 안정(stable) 릴리스에서만 업데이트됩니다. 최신 안정 릴리스로 돌아가려면
위의 설치 스크립트를(사용한 `--extra` 플래그가 있다면 동일하게 지정하여) 다시 실행하세요.

</details>

<details>
<summary>Omnigent 제거하기</summary>

기본으로 실행되는 CLI/프로필 정리를 미리 확인합니다:

```bash
omnigent uninstall
```

로컬 히스토리, 자격 증명 및 프로젝트는 유지한 채 CLI와 설치 프로그램이 관리하는 PATH 항목을 제거합니다:

```bash
omnigent uninstall --yes
```

`~/.omnigent` 아래의 Omnigent 상태까지 제거하려면 `--purge`를 전달하세요. Omnigent는
삭제 전에 대상 경로 외부에 백업을 생성합니다. `~/omnigent` 워크스페이스는
`--purge-workspace`를 명시적으로 추가하지 않는 한 유지됩니다.

```bash
omnigent uninstall --purge --yes
```

설치된 휠(wheel)이 손상되었거나 `PATH`에 `omnigent`가 없는 경우, 대신 독립 실행형 스크립트를 실행하세요:

```bash
curl -fsSL https://raw.githubusercontent.com/omnigent-ai/omnigent/main/scripts/uninstall_oss.sh | sh
```

미리 본 CLI 정리를 실제로 수행하려면 독립 실행형 스크립트에 `--yes`를 추가하세요.

</details>

### 2. 첫 번째 에이전트 시작하기

`omnigent`는 사용자와 함께 모델을 선택하고 터미널에서 세션을 시작합니다. 또한
`http://localhost:6767`에서 로컬 웹 UI를 실행하여 브라우저나 같은 네트워크의 휴대폰(4단계)에서
동일한 세션을 보여 줍니다.
[데스크톱 앱](https://omnigent.ai/docs/interact/desktop)은 이 동일한 UI를 네이티브 창으로 감싸고
OS 알림(사운드 설정 가능)과 독(dock) 배지를 추가합니다 —
[macOS용 다운로드](https://omnigent.ai/quickstart/install#install-the-desktop-app).

> [!NOTE]
> 설치하면 PATH에 동일한 CLI를 가리키는 두 개의 이름(`omnigent`와 더 짧은 `omni`)이 등록됩니다. 둘은 서로 바꿔 쓸 수 있습니다.

> [!TIP]
> 처음 실행할 때 Omnigent는 이미 환경에 있는 모델 자격 증명(`ANTHROPIC_API_KEY` / `OPENAI_API_KEY`, 또는 로그인된 `claude` / `codex` CLI)을 감지하여 기본값으로 제안합니다.

```bash
omnigent
```

또는 특정 에이전트 런타임을 실행하세요:

```bash
omnigent claude                      # Claude Code (팀이 참여할 수 있는 세션으로 실행)
omnigent codex                       # Codex
omnigent cursor                      # Cursor
omnigent agy                         # Antigravity
omnigent opencode                    # OpenCode
omnigent goose                       # Goose
omnigent kiro                        # Kiro
omnigent qwen                        # Qwen Code
omnigent kimi                        # Kimi Code
omnigent devin                       # Devin
omnigent hermes                      # Hermes Agent (Nous Research)
omnigent pi                          # Pi
omnigent copilot                     # GitHub Copilot (SDK 하네스, `omnigent run` 사용)
```

<details>
<summary>셸의 환경 변수를 한 세션으로 전달하기</summary>

세션은 다른 셸에서 시작되었을 수 있는 호스트 데몬 아래에서 실행되므로,
기본적으로 터미널의 변수가 에이전트에 전달되지 않습니다. 실행하려는 세션에
특정 변수를 전달하려면 해당 변수 이름을 나열하세요:

```bash
OMNIGENT_SESSION_ENV_PASSTHROUGH=TERMINAL_PANE_SOCKET,TOOL_TOKEN omnigent claude
```

값은 이 명령이 실행하는 러너(runner)에만 로컬 데몬이 실행 시 삭제하는 소유자 전용 파일을 통해 전달됩니다.
이 값들은 서버로 전송되거나 저장되지 않습니다. 해당 러너의 환경 일부가 되므로
에이전트와 `env`를 선언한 모든 stdio MCP 서버도 이를 상속받습니다.
러너가 이미 실행 중인 세션은 원래 값을 유지하며, 나중에 서버가 러너를 다시 시작할 때
(예: 유휴 타임아웃 후)에는 이 값들 없이 시작됩니다. `OMNIGENT`로 시작하는 이름과
`RUNNER_SERVER_URL`은 거부됩니다. 전달 기능은 아직 Windows에서 사용할 수 없습니다.

</details>

`omnigent agy`에는 agy 1.1.13 이상이 필요합니다. `GEMINI_API_KEY`가 설정된 경우
직접 Gemini API 인증이 agy에 저장된 OAuth 로그인보다 우선합니다.

네이티브 agy 자격 증명을 구성하려면 `omni setup` →
**Antigravity** → **Configure native agy API key / gateway** → **Add a credential**을
실행하고 연결에 맞는 옵션을 선택하세요:

- **Gemini — API key**: Google AI Studio 키용.
- **Gemini API gateway — URL + key**: 네이티브 Gemini 요청과 `x-goog-api-key` 인증을
  구현하는 외부 게이트웨이용. `/v1beta`나 모델 작업 경로 없이
  `https://gateway.example/gemini`와 같은 API 루트를 제공하세요.
- **Databricks — profile**: 네이티브 Gemini API 액세스가 있는 Databricks 워크스페이스용.
  Omnigent가 프로필 인증과 모델 이름 매핑을 관리하므로, 게이트웨이 양식에
  워크스페이스 URL이나 토큰을 붙여 넣을 필요가 없습니다.

OpenAI Responses 및 Chat Completions 엔드포인트는 Gemini 모델을 제공하더라도
**네이티브 agy에서 지원되지 않습니다**. 별도의 프로토콜 어댑터가 필요합니다.
첫 번째 Gemini 자격 증명이 기본값이 되며, 전환할 때는 **Make default for Gemini**를
선택한 다음 새 `omni agy` 세션을 시작하세요.

호환성 요구 사항, 모델 및 인증 동작, 문제 해결 및 스모크 테스트 단계는
[네이티브 agy 게이트웨이 가이드](docs/native-agy-gateways.md)를 참고하세요.
이 설정들은 네이티브 agy를 구성하며, Antigravity Python SDK는 별도의 키/Vertex 설정을 유지합니다.
`omnigent opencode`에는 OpenCode 2.0.x (`npm i -g @opencode/cli@2.0.32`)가 필요합니다.
무료 모델은 로그인 없이 사용할 수 있으며, 자체 제공자를 추가하려면 `opencode auth login`을
실행하세요. [OpenCode 하네스 가이드](docs/opencode-native.md)를 참고하세요.

OpenClaw를 사용 중이신가요? 코딩 에이전트를 가져오거나 ACP를 통해 실시간 OpenClaw Gateway 세션을
구동하려면 [OpenClaw 통합 가이드](docs/openclaw.md)를 참고하세요.

<details>
<summary>Grok Build 및 Jcode</summary>

두 개의 코딩 에이전트가 추가로 내장되어 있지만, 각각 자체 로그인이나 제공자 구성을 소유하는
CLI를 제공하므로 별도의 `omnigent <name>` 런처는 없습니다. 벤더 CLI를 설치하고 설정한 뒤
하네스 이름을 지정하세요:

```bash
# Grok Build (xAI)
curl -fsSL https://x.ai/cli/install.sh | bash
grok login --device-auth              # xAI OAuth
omnigent run --harness grok           # 'grok-build'도 작동합니다

# Jcode (https://jcode.sh)
curl -fsSL https://jcode.sh/install | bash
# ~/.jcode/config.toml에 제공자 구성
omnigent run --harness jcode
```

둘 다 stdio를 통해 [Agent Client Protocol](https://agentclientprotocol.com)로 통신하며,
Omnigent는 어느 쪽의 자격 증명도 저장하지 않습니다 — 각 CLI는 디스크에 기록한 로그인이나 구성을
다시 읽습니다. 이는 `--model`이 조용히 무시되는 대신 거부된다는 의미이기도 합니다: 각 CLI는
자체 기본 모델을 실행합니다. 특정 모델을 고정하려면 벤더 자체 모델 플래그를 전달하는 명령을 가진
`acp:` 에이전트를 구성하세요. 예외적으로 Jcode가 Omnigent의 추론(inference) 구성에서
OpenAI 호환 Chat Completions 제공자에 바인딩된 경우, Omnigent는 세션 전용 Jcode 구성을
작성하고 에이전트의 `model`을 전달합니다. Jcode의 ACP 서버는 세션 범위의 MCP 서버를
무시하므로 Omnigent의 MCP 도구는 제공되지 않습니다.

벤더 로그인을 사용하거나 API 키를 명시적으로 전달하세요. 내장 Grok 행은 러너에서 Grok으로의
전달을 위해 `XAI_API_KEY`를 선언합니다. 호스트에서 러너로의 전달에는 여전히
`OMNIGENT_RUNNER_ENV_PASSTHROUGH=XAI_API_KEY`가 필요하며, 호스트 셸에서 키를 export하는
것만으로는 호스트가 관리하는 러너에 도달하지 않습니다. 커스텀 `acp:` 에이전트는 자체 전달 변수를
선언할 수 있습니다.

</details>

#### 🐙 Polly 및 🟠🔵 Debby

저장소에는 두 가지 예제 에이전트가 기본 포함되어 있으며 첫 세션으로 좋습니다:

```bash
omnigent run examples/polly/
omnigent run examples/debby/
omnigent run examples/deep-research/

# ...또는 다른 하네스로 실행(하위 에이전트는 각자 자신의 하네스를 유지):
omnigent run examples/polly/ --harness <harness>
omnigent run examples/debby/ --harness <harness>
```

헤드리스(headless)로 실행하려면 `-p "your prompt"`를 추가하세요. CLI는 첫 번째 턴 복구나
추가 비동기 턴을 위해 최대 30분까지 기다립니다. 이 대기 예산을 변경하려면 해당 호출에서
`OMNIGENT_HEADLESS_TIMEOUT_S`를 양의 유한한 초 단위로 설정하세요. 별도의 프로세스나 작업 기한은
여전히 적용됩니다.

**🐙 Polly**는 코드를 직접 작성하지 않는 멀티 에이전트 코딩 오케스트레이터입니다.
그녀는 테크 리드입니다: 계획을 세우고, 병렬 git 워크트리에서 코딩 하위 에이전트
(Claude Code, Codex, 또는 Pi)에게 작업을 위임한 뒤, 각 diff를 작성한 벤더와 다른
벤더의 리뷰어에게 라우팅합니다. 사용자가 병합(merge)합니다.

**🟠🔵 Debby**는 Claude 하나와 GPT 하나, 두 개의 머리를 가진 브레인스토밍 파트너입니다.
사용자가 묻는 모든 질문이 두 머리 모두에게 전달되며, 두 답변을 나란히 배치해 보여 줍니다.
`/debate`를 입력하면 두 머리가 몇 라운드 동안 서로를 비평한 뒤 하나로 수렴합니다.
(Claude 및 OpenAI 자격 증명이 모두 필요합니다. 3단계를 참고하세요.)

**🔎 Deep Research**는 인용되고 교차 검증된 보고서로 질문에 답하는 단일 에이전트입니다.
하위 쿼리를 계획하고, MCP 검색 서버를 통해 실시간 웹을 검색하여 전체 페이지를 읽으며,
독립적인 출처 간에 각 주장을 검증합니다. 하위 에이전트 없이 에이전트 하나와
`tools/mcp/*.yaml` 서버 하나만으로 구성되어 있어 복사해 사용하기 가장 간단한 예제이기도 합니다.

**브라우저를 선호하시나요?** 명령어 하나로 로컬 서버를 시작하고 이 머신을 호스트로 등록합니다:

```bash
omnigent start   # 로컬 서버를 시작하고 이 머신을 호스트로 등록합니다
```

출력된 서버 URL을 열고 **New Chat**을 누른 뒤 머신을 선택해 시작하세요.
`omnigent server status`로 상태를 확인하고 `omnigent stop`으로 모든 것을 중지합니다.

외부 통합에서는 `/?prompt=Explain%20this%20code`를 사용해 이미 텍스트가 채워진 상태로
새 채팅 작성기를 열 수 있습니다. 줄바꿈, 유니코드 및 `&`, `+` 같은 문자를 보존하려면
`URLSearchParams`로 링크를 생성하세요. `/tools/omnigent` 아래에 배포된 경우에는
`/tools/omnigent/?prompt=Explain%20this%20code`를 사용하세요.

텍스트는 편집 가능한 초안입니다: 사용자가 호스트와 에이전트를 선택하고 Send를 눌러
세션을 시작합니다. 로드된 후에는 현재 URL에서 `prompt` 매개변수가 제거되며,
다른 쿼리 매개변수와 프래그먼트(fragment)는 유지됩니다.

자동으로 브라우저 탭이 열리는 것을 막으려면 `omni host --no-open`을 사용하거나 셸에서
`OMNIGENT_HOST_NO_OPEN=1`을 설정하세요. 둘 다 `omni host --background`와 `omni start`에도
적용됩니다. 로그인 시에는 여전히 브라우저가 열릴 수 있으므로, 스크립트에서 로그인이 필요할 때
실패하게 하려면 `--non-interactive`를 사용하세요.

대신 Omnigent 데스크톱 앱에서 열려면 `--open-in-desktop`을 사용하거나
`OMNIGENT_HOST_OPEN_IN_DESKTOP=1`을 설정하세요. 앱이 설치되어 있지 않거나, 요청을 수락하기에
너무 오래된 버전이거나, 5초 이내에 응답하지 않으면 브라우저로 폴백됩니다.
기본 경로(base path)나 쿼리/프래그먼트 선택자가 있는 URL은 대상을 보존하기 위해 브라우저에서 열립니다.

세션이 스스로 시작될 수도 있습니다: **Automations** 페이지는 반복 일정에 따라 에이전트를 실행합니다.
일정 형식, REST API 및 현재 제한 사항은
[자동화 가이드](https://github.com/omnigent-ai/omnigent/blob/main/docs/AUTOMATIONS.md)를 참고하세요.

<details>
<summary>자동 세션 제목 사용자 지정하기</summary>

격리된 제목 생성기에 추가 자연어 요구 사항을 설정합니다:

```bash
omnigent config set --global \
  'session_title_instructions=Prefix titles with the current date as lowercase mon-dd. Use PR-number-short-name for pull requests, issue-number-short-description for issues, and a short snake_case activity otherwise.'
```

제목 생성기는 현재 날짜를 `YYYY-MM-DD` 형식으로 받은 뒤 첫 번째 사용자 메시지에
이 요구 사항을 적용합니다. 이 설정은 서버가 소유하며 에이전트의 이식 가능한 지침을 변경하지 않습니다.
기본 생성 제목은 100자로 제한되며, 사용자 지정 제목 요구 사항은 최대 200자까지 사용할 수 있습니다.
100자를 초과하는 기본 제목은 거부되어 첫 메시지 폴백 제목이 유지됩니다. 200자를 초과하는
사용자 지정 제목은 끝에 줄임표(`...`)를 붙여 잘립니다. 수동으로 지정한 제목도 200자로 제한됩니다.
이 설정은 로컬 Omnigent 서버가 재시작된 후 새 세션과 이후 `sys_session_rename`을 통한
에이전트 주도 이름 변경 모두에 적용됩니다. 에이전트 제안은 동일한 제목 요구 사항을 사용하여
포맷되며, 포맷에 실패하면 기존 제목이 보존됩니다. 수동 이름 변경은 변경되지 않은 채로 유지됩니다.
더 긴 지침을 사용하려면 `~/.omnigent/config.yaml`을 직접 편집하고 YAML 블록 스칼라를 사용하세요:

```yaml
session_title_instructions: |
  Prefix every title with the current date as lowercase mon-dd.
  For pull requests use mon-dd-PR-number-short-name.
  For issues use mon-dd-issue-number-short-description.
  For other work use mon-dd-short_snake_case_activity.
```

서버 운영자는 `omnigent server --config`에 전달하는 YAML에 동일한 키를 설정할 수 있습니다.

각 사용자는 웹 UI의 Settings → General → **Title instructions** 아래에 최대 4,000자까지
개인 요구 사항을 추가할 수도 있습니다. 서버는 이를 사용자별로 저장하고 해당 사용자의 세션 제목을
지정할 때 서버의 `session_title_instructions` 뒤에 추가합니다. 둘이 충돌하는 경우 개인 요구 사항이
우선합니다. 서버 설정이나 기본 프롬프트만 사용하려면 필드를 비워 두세요. 이 서버보다 구버전인 러너는
최대 4,000자까지만 수락하므로, 이러한 러너에 대해서는 서버가 더 긴 안내를 단축합니다: 언어 규칙을 먼저
제외하고, 그다음 서버의 지침을 제외하며, 개인 지침은 유지합니다.

Claude Code 세션은 `haiku` 모델 별칭으로 제목을 생성합니다. 해당 모델이 제목을 반환하는 대신
메시지에 답변해 버리는 경우, 세션을 실행하는 `omnigent` 또는 `omnigent host` 프로세스의 환경에서
`OMNIGENT_BACKGROUND_TITLE_CLAUDE_MODEL`을 `sonnet`과 같은 다른 Claude 모델 별칭으로 설정하세요.

</details>

<details>
<summary>실행된 에이전트가 로드하는 MCP 서버 제한하기</summary>

기본적으로 Omnigent가 실행하는 Claude Code 및 Codex 세션은 CLI를 단독으로 실행할 때와 동일한
MCP 서버를 로드합니다. 파일로 구성된 상속 서버를 Omnigent 자체 도구와 지정한 서버로만 제한하려면
(아래 제한 사항 내에서) `~/.omnigent/config.yaml`에 다음을 추가하세요:

```yaml
mcp:
  inherit: false
  allow: [github] # 선택 사항; Omnigent 자체 `omnigent` 서버는 항상 유지됩니다
harness:
  codex-native:
    mcp:
      inherit: true # 선택적 하네스별 재정의
```

이는 이 머신에서 시작된 `omnigent claude`, `omnigent codex` 및 Claude/Codex SDK 세션
(새 세션 및 콜드 재개(cold resume) 포함)에 적용됩니다.
Claude는 `allowedMcpServers` 설정과 함께 사용자, 프로젝트, 로컬 및 관리(managed) Claude 설정의
`allowedMcpServers` 목록에 있는 다른 각 항목에 대한 `deniedMcpServers` 항목을 받습니다
(프로젝트 및 로컬 파일은 실행 디렉터리, 그 Git 루트, 그리고 연결된 워크트리의 경우 메인 체크아웃에서
읽습니다); 그렇지 않으면 Claude가 해당 목록들을 Omnigent의 목록과 결합하기 때문입니다.
`managed-mcp.json`에서 허용된 서버 외의 서버는 Claude가 해당 서버들에 허용 목록을 적용하지 않으므로
이름으로 거부됩니다. 이는 관리 설정과 그 드롭인(drop-in) 파일의 `managedMcpServers`도 포함합니다.
허용된 서버가 HTTP 또는 SSE를 사용하는 경우 URL 패턴이 다르더라도 `serverUrl` 항목이 있으면
실행이 중지됩니다: Claude는 그때 URL만으로 원격 서버를 허용하고 이름을 무시하기 때문입니다.
`serverCommand` 항목도 실행을 중지시킵니다: Claude가 명령어만으로 stdio 서버를 허용하여
이름을 우회하거나 Omnigent의 릴레이를 거부하게 되기 때문입니다. Codex는 시스템, 사용자, 신뢰할 수 있는
프로젝트, 명령줄 및 관리 구성 계층에서 로드할 다른 모든 서버에 대해
`-c mcp_servers.<name>.enabled=false`를 받습니다. 다른 서버에 대해 관리 계층의 `enabled = true`가
설정되어 있으면 해당 계층이 재정의보다 우선하므로 실행이 중지됩니다. 호스트가 실행한 네이티브
Claude 세션의 경우, 구성된 `env -C` 또는 `CLAUDE_CONFIG_DIR` 래퍼를 포함하여 실행된 CLI의
작업 디렉터리와 환경에 대해 Claude 설정을 읽습니다.
엄격 모드(strict mode)는 실행 환경을 확인할 수 없는 `env` 래퍼 형식을 거부합니다.
임의의 Claude 런처 스크립트는 해당 컨텍스트를 변경하거나 주입된 설정을 폐기할 수 있으며,
엄격 탐색은 이를 검사하지 않습니다. 허용 목록에 의존할 때는 Claude를 직접 사용하거나 지원되는
`env` 래퍼를 사용하세요.
파일로 관리되는 `allowManagedMcpServersOnly: true` 역시 Claude가 호출 허용 목록을 무시할 수
있으므로 엄격 실행을 중지시킵니다. 이 검사는 관리 설정 파일과 그 드롭인을 검사합니다.
Claude 원격, MDM 및 Windows 레지스트리 관리 정책 소스는 검사하지 않습니다.
이러한 Claude 설정 또는 Codex 구성 파일 중 하나가 존재하지만 읽거나 파싱할 수 없거나,
`-c mcp_servers` 재정의가 TOML 테이블이 아닌 경우, 해당 파일/항목을 명시한 오류와 함께 실행이 중지됩니다.
잘못된 형식의 `inherit` 또는 `allow` 값은 경고와 함께 무시되므로, 유효하지 않은 `allow`와 함께
`inherit: false`를 지정하면 `omnigent`만 허용됩니다. 읽을 수 없는 `config.yaml`은 모든 항목을
상속합니다. 사용자 본인의 Claude 및 Codex 구성 파일은 수정되지 않으며, 프로젝트의
`.omnigent/config.yaml` 파일은 이 설정을 변경할 수 없습니다. 하네스별 키는
`claude-native`, `claude-sdk`(또는 `claude`), `codex-native`, `codex`입니다.
Claude 플러그인 MCP 서버는 이름으로 허용 목록에 추가할 수 없으므로 엄격 모드가 이를 차단합니다.
Codex 플러그인 MCP 서버는 탐색되지 않으므로 엄격 모드가 이를 비활성화하지 않습니다.

</details>

### 3. 모델 선택 및 전환

```bash
omnigent setup
```

자격 증명을 추가하거나 기본값을 설정하거나 제거하며, 에이전트별로 그룹화되어 있습니다.
Omnigent는 네 가지 종류의 자격 증명을 지원합니다:

| | 종류 | 설명 |
|---|---|---|
| 🔑 | **API key** | Anthropic, OpenAI 및 유사 제공업체의 퍼스트 파티 벤더 키 |
| 🎟️ | **Subscription** | 공식 `claude` / `codex` CLI를 통한 Claude Pro/Max 또는 ChatGPT 플랜 |
| 🌐 | **Gateway** | OpenAI 또는 Anthropic 호환 `base_url`과 키 (OpenRouter, LiteLLM, Ollama, vLLM, Azure) |
| 🧱 | **Databricks** | Databricks 워크스페이스 프로필 (`databricks` 엑스트라 필요) |

기본값은 에이전트별로 관리되므로 Claude 기본값과 Codex 기본값이 공존합니다.
세션 도중에도 `/model` 명령으로 모델을 전환할 수 있습니다.

<details>
<summary>게이트웨이 기본 URL (OpenRouter, Ollama)</summary>

**Gateway** 자격 증명을 추가하면 `omnigent setup`이 기본 URL과 키를 묻습니다.
기본 URL은 가리키는 에이전트에 따라 달라집니다:

| 제공자 | 대상 | 기본 URL | 키 |
|---|---|---|---|
| **OpenRouter** | Claude Code | `https://openrouter.ai/api` | OpenRouter 키 (`sk-or-…`) |
| **OpenRouter** | Codex / OpenAI 에이전트 | `https://openrouter.ai/api/v1` | OpenRouter 키 (`sk-or-…`) |
| **Ollama** (로컬) | Codex / OpenAI 에이전트 | `http://localhost:11434/v1` | 임의의 값 (Ollama가 무시함) |

Claude Code의 경우 OpenRouter의 Anthropic 호환 엔드포인트(`…/api/v1`이 **아니라** `…/api`)를
가리키세요. Codex와 OpenAI-agents 하네스에는 OpenAI 호환 `…/api/v1`을 사용하세요.

</details>

### 4. 서버 배포 (그리고 휴대폰📱에서 사용하기)

안정적인 URL을 가진 서버에서 Omnigent를 실행하면
(전체 가이드는 [`deploy/README.md`](https://github.com/omnigent-ai/omnigent/blob/main/deploy/README.md) 참조)
휴대폰을 포함해 어디서나 세션에 접근할 수 있습니다. 웹 UI는 모바일용으로 구축되어
노트북과 동기화된 동일한 채팅, 하위 에이전트, 터미널 및 파일을 사용할 수 있습니다.

`docker compose up` 한 번으로 보유한 어떤 호스트(VPS, 홈 서버)에서든 서버를 실행할 수 있습니다.
**Render**와 **Railway**는 원클릭으로 배포되며, **Fly.io**, **Hugging Face Spaces**,
**Modal**, **Cloudflare**(서버리스, scale-to-zero), 및 **Databricks Apps**
(Lakebase Postgres와 Unity Catalog Volumes 기반)도 지원합니다 — 그리고
**Cloudflare quick tunnel**(공개)이나 **Tailscale**(비공개)을 사용하면 별도 배포 없이
내 노트북에서 실행 중인 서버에 연결할 수 있습니다. 서버가 세션별로 클라우드 샌드박스를
프로비저닝(*관리형 호스트*)할 수도 있으므로 노트북을 계속 켜 둘 필요가 없습니다.
전체 대상 목록, 데이터베이스 옵션, 샌드박스 설정 및
[브랜딩/화이트 라벨링](https://github.com/omnigent-ai/omnigent/blob/main/deploy/README.md#branding-white-labeling)은
[`deploy/README.md`](https://github.com/omnigent-ai/omnigent/blob/main/deploy/README.md)에 있습니다.

서버가 실행되면 로그인하고 노트북을 호스트로 등록하세요:

```bash
omnigent login https://your-host    # 한 번만 로그인하면 run / attach / host가 토큰을 재사용합니다
omnigent host  https://your-host    # 이제 새 세션을 이 머신에서 실행할 수 있습니다
```

> [!TIP]
> 자체 네트워크 안에서는 배포가 필요 없습니다. 휴대폰에서 머신의 LAN 주소를 여세요 (예: `http://192.168.x.x:6767`).

### 5. 팀과 협업하기

Omnigent는 하나의 환경 변수로 제어되는 **다중 사용자 계정**을 지원합니다:

```bash
OMNIGENT_AUTH_ENABLED=1 omnigent server --background
```

**[4단계](#4-deploy-a-server-and-use-it-from-your-phone)의 Docker 배포에서는 이를 자동으로 켜 줍니다** (거기서는 `OMNIGENT_AUTH_ENABLED`의 기본값이 `1`입니다).

#### 팀원 초대하기

웹 UI(로컬에서는 `http://localhost:6767`, 또는 호스트 URL)를 열고 `admin`으로 로그인하세요.
첫 실행 시 비밀번호가 출력되며 로컬에 저장됩니다. 그런 다음 **Admin → Members → Invite**를
열어 일회용 초대 링크를 생성하세요 — 이메일 서버가 필요 없습니다. 링크를 보내면 팀원이 링크를 열고
비밀번호를 설정해 바로 참여할 수 있습니다. 회원가입은 초대 전용입니다.

<!-- TODO: screenshot of Admin → Members → Invite. -->

> [!NOTE]
> 팀원들이 서버에 연결할 수 있어야 합니다. 로컬 서버는 같은 네트워크 내에서만 접근할 수 있으며, 네트워크 외부의 사용자를 위해서는 상시 가동 호스트를 배포하세요 ([4단계](#4-deploy-a-server-and-use-it-from-your-phone) 참조).

#### 함께 코딩하기

- **실시간 세션 공유.** 웹 UI에서 **Share**를 누르고 링크를 보내세요.
  팀원들이 에이전트가 작업하는 모습을 보고 실시간으로 대화할 수 있습니다.
- **로그인할 수 있는 모든 사용자와 공유.** 관리자는 **Settings > Sharing > Maximum public permission**에서
  공개 Edit 권한을 허용할 수 있습니다. 그러면 소유자가 **Share > General access > Edit**을 선택할 수 있습니다.
  기본값은 Read로 유지됩니다.
- **공유된 세션 나가기.** 누군가 공유해 준 세션을 다 봤나요?
  사이드바 행 메뉴에서 **Leave session**을 선택해 사이드바에서 제거하세요.
  아무것도 삭제되지 않으며 — 소유자는 세션을 그대로 유지하고 다시 공유할 수 있습니다.
- **공동 조작(Co-drive).** 팀원이 실행 중인 내 세션에 함께 연결(co-attach)합니다.
  팀원의 메시지는 **내** 머신에서 실행됩니다. 페어 프로그래밍이나 조사 도중 도메인 전문가에게
  키보드를 넘길 때 유용합니다.

  ```bash
  omnigent attach <session_id>
  ```

- **포크(Fork).** 대화를 내 머신으로 복제하여 분기 지점부터 독립적으로 계속 진행합니다.

  ```bash
  omnigent run --fork <session_id>
  ```

> [!TIP]
> 팀이 기존에 사용하던 로그인(**Google, GitHub, Okta, Microsoft**)으로 로그인하게 하고 싶으신가요? 배포된 서버에 `OMNIGENT_OIDC_ISSUER`와 클라이언트 ID 및 시크릿을 설정하고 재시작하세요. 전체 안내, 도메인 허용 목록 및 프록시 전용 `header` 인증 모드는 [`deploy/README.md#auth`](https://github.com/omnigent-ai/omnigent/blob/main/deploy/README.md#auth)에서 다룹니다.

### 6. 정책(Policies)으로 에이전트 거버넌스하기

**정책(Policies)**은 에이전트가 무엇을 할 수 있는지(셸 명령 실행, 파일 편집, 토큰 사용 등)를 결정합니다.
정책은 모든 작업을 검사하여 허용하거나, 차단하거나, 먼저 사용자에게 묻기 위해 일시 중지합니다.

- **웹 UI에서**: 세션의 정보 패널을 열어 사용 가능한 정책을 둘러보고 켜거나 끄세요.
- **채팅에서**: 요청하세요. *"셸 명령을 실행하기 전에 나에게 묻는 정책을 추가해 줘."*
  에이전트가 대신 설정해 줍니다.

모든 사용자나 특정 에이전트에 적용되는 기본값을 원하시나요? 서버 구성이나 에이전트의 YAML에 정의하세요:

```yaml
policies:
  approve_shell:
    type: function
    handler: omnigent.policies.builtins.safety.ask_on_os_tools   # 셸 / 파일 쓰기 전에 묻기
  cap_calls:
    type: function
    handler: omnigent.policies.builtins.safety.max_tool_calls_per_session
    factory_params:
      limit: 50                    # 한 세션이 호출할 수 있는 도구 수 상한
  budget:
    type: function
    handler: omnigent.policies.builtins.cost.cost_budget
    factory_params:
      max_cost_usd: 5.00           # 엄격한 비용 상한...
      ask_thresholds_usd: [3.00]   # ...도달 전 소프트 경고 포함
```

정책은 **서버 전역**(관리자), **에이전트별**(개발자), **세션별**(사용자)의 세 수준에 걸쳐
중첩되며, 더 엄격한 세션 규칙이 먼저 검사됩니다. 비용 상한과 접근 제한이 기본 내장(builtin)으로 제공됩니다.

전체 카탈로그와 신뢰 모델은 [정책 가이드](https://github.com/omnigent-ai/omnigent/blob/main/docs/POLICIES.md)를 참고하세요.

---

## 나만의 에이전트 작성하기

중앙에서 관리되는 원격 도구, 재사용 가능한 계정 연결, 그리고 내장 또는 외부 백엔드를 감싸는
세션 정책이 적용된 게이트웨이를 보려면
[MCP 레지스트리 및 게이트웨이 프로토타입](examples/mcp-registry/README.md)을 참고하세요.
직접 MCP 요청은 호출자의 연결된 계정을 사용합니다. 공유 세션의 러너는 인증된 계정(보통 소유자)을
사용하는 반면, 정책은 턴을 시작한 사용자를 평가합니다. Databricks 연결은 OAuth 전에
워크스페이스 URL을 묻습니다. KMS는 직렬화된 부여(grant)를 4096바이트로 제한하므로, 더 큰 부여에는 Vault를 사용하세요.

에이전트는 짧은 YAML 파일입니다: 프롬프트와 도구(로컬 Python 함수, MCP 서버 및 감독자가
위임할 수 있는 하위 에이전트)로 구성됩니다. 손으로 직접 작성할 필요가 없습니다: 에이전트가 에이전트를
만들 수 있으므로, 어떤 Omnigent 채팅에서든 원하는 에이전트를 설명하면 파일 작성을 대신 해 줍니다.

```yaml
name: my_agent
prompt: You are a helpful data analyst.

executor:
  harness: claude-sdk          # 또는: claude-native, codex, codex-native, cursor,
                               # cursor-native, opencode-native, goose,
                               # goose-native, kiro-native, antigravity,
                               # antigravity-native, copilot, devin-native,
                               # qwen, qwen-native, kimi, kimi-native, hermes,
                               # hermes-native, pi, pi-native, grok, jcode,
                               # openai-agents, open-responses, acp:<slug>

tools:
  # 로컬 Python 함수 (시그니처에서 스키마 자동 생성)
  word_count:
    type: function
    callable: mypackage.mymodule.word_count

  # MCP 서버의 도구 (로컬 명령 또는 원격 URL)
  docs:
    type: mcp
    url: https://example.com/mcp

  # 감독자가 위임할 수 있는 하위 에이전트
  researcher:
    type: agent
    prompt: Search for relevant information and summarize it.
    tools:
      word_count: inherit
```

다음으로 실행하세요:

```bash
omnigent run path/to/my_agent.yaml
```

같은 파일에 하위 에이전트와 리뷰어를 선언할 수 있습니다. 더 완전한 예제는
[`examples/polly/`](https://github.com/omnigent-ai/omnigent/tree/main/examples/polly/)의 Polly를 참고하고,
전체 스키마는 [에이전트 YAML 명세](https://github.com/omnigent-ai/omnigent/blob/main/docs/AGENT_YAML_SPEC.md)를 확인하세요.

---

## 텔레메트리(Telemetry)

Omnigent는 기본적으로 익명화된 사용 데이터(텔레메트리)를 수집합니다. 이 데이터에는
민감한 정보나 개인 식별 정보가 포함되지 않습니다. 관리형 서비스나 배포판을 통해 Omnigent를
사용하고 있다면, 서비스 이용에 영향을 미칠 수 있는 데이터 수집 여부를 확인하기 위해 해당 관리형
서비스 계약을 참고하세요. 수집을 거부(opt out)하려면
[사용량 텔레메트리](https://omnigent.ai/docs/deploy/telemetry)의 안내를 따르세요.

---

## 기여하기

기여를 환영합니다. 환경 설정, 검사 실행 및 풀 리퀘스트를 여는 방법은
[CONTRIBUTING.md](https://github.com/omnigent-ai/omnigent/blob/main/CONTRIBUTING.md)를 참고하세요.

하네스(Claude, Codex, Cursor, OpenCode, Hermes, Pi 등)에 대한 지원을 추가하거나 변경하고 계신가요?
관찰된 동작과 기능 매트릭스를 대조 확인하려면
[하네스 테스트 벤치](https://github.com/omnigent-ai/omnigent/tree/main/tests/harness_bench)를 실행하세요.


### 기여자

멋진 기여자분들 모두에게 감사드립니다!

<a href="https://github.com/omnigent-ai/omnigent/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=omnigent-ai/omnigent" />
</a>
