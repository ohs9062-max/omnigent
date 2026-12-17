# Omnigent CLI 출력 계약

이 문서는 전체 CLI가 하나의 일관된 브랜딩 제품으로 읽히도록, 모든 `omnigent` 명령어가 터미널에 출력할 때 따르는 계약입니다. 런타임은 두 개의 작은 모듈에 구현되어 있습니다.

- **`omnigent/inner/ui.py`** — 스타일링 계층: 공유 콘솔, 브랜드 팔레트/테마, 상태 및 구조 헬퍼를 제공합니다. 명령어 코드에서는 이 모듈을 임포트해야 합니다.
- **`omnigent/inner/wordmark.py`** — 브랜드 아트워크: Otto + "omnigent" 워드마크 록업과 간결한 한 줄 브랜드마크를 제공합니다. `ui`가 이 모듈을 임포트합니다.

대화형 REPL 헤더는 자체 빌더(`omnigent/inner/banner.py`)를 유지합니다. 이는 라이브 세션 박스이며, 이 비대화형 계약의 일부가 아닙니다.

## 단 하나의 규칙: stdout은 데이터, stderr는 장식

나머지 모든 규칙은 이 원칙에서 비롯됩니다.

- **stdout**은 기계가 읽을 수 있는 출력 — ID, 경로, 설정 덤프, `version` 문자열, 스크립트가 파싱할 수 있는 모든 것을 전달합니다. 이를 위해 `ui.console`(또는 `click.echo`)을 사용합니다.
- **stderr**는 장식과 진단 정보 — 경고, 오류, 브랜드 배너, 스피너, 진행 표시를 전달합니다. 이를 위해 `ui.err_console` / `ui.warn` / `ui.error` / 배너 헬퍼를 사용합니다.

따라서 `omnigent version | cat`, `omnigent config list | jq` 및 파이프로 연결된 일회성 출력은 바이트 단위로 깨끗하게 유지되면서도, 터미널 앞의 사용자는 여전히 stderr에서 색상과 브랜딩을 볼 수 있습니다.

새 코드에서 raw ANSI 이스케이프 시퀀스를 직접 작성하거나 `click.secho(fg=...)`를 호출하는 일은 **절대** 없어야 합니다. stdout에 배너나 상태 장식을 출력하는 일도 **절대** 없어야 합니다.

## 팔레트

하나의 브랜드 강조색을 사용하며, 의미론적 색상은 관례를 따릅니다. `ui.py`에 `rich.theme.Theme`으로 정의되어 있습니다.

| 토큰 | 색상 | 용도 |
| -------------- | ------------------ | ------------------------------------ |
| `omni.accent` | `#F43BA6` magenta | 브랜드 — 워드마크, 헤더, `==>`, 스피너 |
| `omni.success` | green | 성공 / 완료 |
| `omni.warning` | yellow | 경고 (stderr) |
| `omni.error` | red | 오류 (stderr) |
| `omni.info` | cyan | 정보 안내 |
| `omni.muted` | dim | 메타데이터, 보조 텍스트 |

`#F43BA6`은 Otto의 마젠타 색상이며, 단일 출처는 `omnigent.inner.mascots.MASCOT_ART_COLOR`이고 `ui.ACCENT`로 다시 내보내집니다. `scripts/install_oss.sh` 설치 스크립트도 설치 프로그램과 도구가 일치하도록 동일한 강조색(`\033[38;2;244;59;166m`)을 미러링합니다.

## 헬퍼 API (`omnigent.inner.ui`)

상태 줄 — 일관된 글리프 + 색상, 올바른 스트림 사용:

```python
ui.step("Installing Omnigent")     # ==>  accent   (stdout)
ui.success("Verified omnigent")    #  ✓   green    (stdout)
ui.info("Using ~/.omnigent")       #  ·   dim      (stdout)
ui.warn("tmux not found")          #  !   yellow   (stderr)
ui.error("uv is required")         #  ✗   red      (stderr)
```

메시지는 있는 그대로 출력되므로(rich 마크업으로 다시 파싱되지 않음) `[...]`를 포함한 메시지도 안전합니다.

구조화 출력:

```python
ui.header("Configured credentials")     # bold accent section header
ui.kv("Session", "New session")         # aligned label / value row
ui.rule("Setup")                        # horizontal accent rule
tbl = ui.table(title="Hosts"); ...; ui.console.print(tbl)   # branded Table
ui.console.print(ui.panel(body, title="Note"))              # branded Panel
```

필요한 경우 raw 스트림을 직접 사용할 수 있습니다: `ui.console` (stdout), `ui.err_console` (stderr).

## 배너 표시 시점

배너 출력은 stderr에 그려지며 `ui.show_banner()`에 의해 TTY 여부가 게이팅됩니다(TTY가 아니거나 `OMNIGENT_NO_BANNER`가 설정된 경우 no-op):

- **전체 록업** — `ui.print_landing(...)` — Otto + 워드마크, 선택적 그라데이션 / 태그라인 / 에필로그. 소수의 랜딩 화면에만 예약된 히어로 영역입니다:
  - `omnigent --help` (최상위 그룹, `_OmnigentCLI.format_help` 경유)
  - `omnigent setup` (첫 실행 경험)
  - 설치 프로그램 배너
- **없음** — 그 외 모든 명령어. 일반 명령어(`version`, `upgrade`, `server status`, `config list`, …)는 CLI가 조용하고 스크립트 친화적으로 유지되도록 브랜딩 없이 출력을 인쇄합니다. 개별 명령어마다 브랜드마크를 흩뿌리지 않는 것은 의도적인 결정입니다.

간결한 한 줄 브랜드마크 헬퍼(`ui.print_brandmark(subtitle=...)`, `✦ omnigent`)가 선택적(opt-in) 사용을 위해 존재하지만, 현재는 의도적으로 어떤 명령어에도 연결되어 **있지 않습니다** — 특정 화면이 가벼운 브랜딩을 명확히 원하는 경우에만 추가하십시오.

TTY에서 인자 없이 `omnigent`를 호출하면(자체 브랜딩 헤더를 가진) REPL이 실행되며, 비대화형 환경일 때만 `--help`로 폴백하므로 랜딩 배너가 그 자리에서 자연스럽게 나타납니다.

## 게이팅 및 환경

| 조건 | 효과 |
| ---------------------------- | ------------------------------------------ |
| stdout/stderr가 TTY가 아님 | 배너 없음; rich가 색상을 출력하지 않음 (데이터가 깨끗함) |
| `NO_COLOR` 설정됨 | rich가 흑백으로 렌더링함 (아트워크는 여전히 표시됨) |
| `OMNIGENT_NO_BANNER` 참값 | TTY에서도 배너/브랜드마크 없음 |
| `OMNIGENT_NO_SPINNER` 참값 | 시작 스피너 없음 (기존 동작) |

## 새 명령어 추가 — 체크리스트

1. `from omnigent.inner import ui` (모듈의 임포트 비용이 민감한 경우 명령어 본문 내부에서 지연 임포트).
2. `ui.console.print` / `click.echo`를 통해 **데이터**를 stdout으로 출력합니다.
3. `ui.step/success/info`를 통해 **상태**를 출력하고, `ui.warn/error`를 통해 **문제**를 출력합니다(이들은 자동으로 stderr로 전달됩니다).
4. `ui.table()` / `ui.panel()`로 표와 패널을 구성합니다.
5. 명령어가 랜딩/첫 실행 화면(`print_landing`)이거나 읽기 전용 브랜딩 명령어(`print_brandmark`)인 경우에만 배너를 추가합니다. 스크립트용/데이터 명령어에는 추가하지 않습니다.
6. raw ANSI 사용 금지, `click.secho(fg=...)` 사용 금지, stdout에 장식 출력 금지.
