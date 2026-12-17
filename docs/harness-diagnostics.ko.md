# 네이티브 하네스 진단(Native harness diagnostics)

`OMNIGENT_HARNESS_STDERR_ENABLED=1`은 여기에 설명된 추가 네이티브 진단 텍스트 내보내기(exports)를 활성화합니다. 이 플래그의 기본값은 비활성화(off)입니다. `true`, `yes`, `on`도 이를 활성화하며, 설정되지 않았거나 `0` 또는 그 외의 값은 비활성화합니다. 호스트나 CLI를 실행하는 환경에 이 변수를 설정하면 호스트가 runner로 이를 전달합니다. 기존 프로세스는 실행 당시의 환경을 유지하므로, 값을 변경한 뒤에는 새로운 호스트와 세션을 시작하십시오.

이 플래그는 추가 진단 소비자(consumers)의 버퍼 읽기 및 텍스트 내보내기, 시작 오류 발췌문(startup-error excerpts), 그리고 Codex에 주입되는 app-server 로깅 필터를 제어합니다. 인메모리 종료 이력 캡처나 기존에 등록된 Codex 종료 화면 텔레메트리(exit-screen telemetry)는 비활성화하지 않습니다.

| 하네스 | 진단 소스 | 내보내기 시점 |
| --- | --- | --- |
| Codex native | App-server stderr 파이프; 시작 종료(startup exit) 시 제한된 터미널 출력 | App-server 수명 주기 동안 stderr를 연속으로 내보냄; 시작 정리(startup cleanup) 전 터미널 증거 내보냄 |
| Claude native | Omnigent가 소유한 Claude `--debug-file` | 트랜스크립트 포워더가 실행되는 동안 연속으로 내보내며, 종료 또는 실행 실패 시 제한된 최종 드레인(drain) 수행 |
| OpenCode native | `--print-logs`가 추가된 `opencode serve` stderr | 서버 수명 주기 동안 연속으로 내보냄; 마지막 줄들이 시작 오류에 인용됨 |

이 플래그는 여러 하네스와 수명 주기 단계에 걸쳐 공유됩니다. Codex는 시작 및 런타임 진단을 포함하여 app-server의 stderr를 캡처합니다. 네이티브 로깅이 초기화되기 전에 인자 파싱이 실패할 수 있으므로, 별도의 시작-종료 경로가 TUI의 최근 터미널 출력을 캡처합니다. 두 경로 모두 Codex의 비공개 로그 파일은 읽지 않습니다. Claude의 디버그 채널은 임의의 자식 프로세스 stderr, 터미널 화면 내용, 또는 Claude가 로거를 초기화하기 전에 발생한 오류를 캡처하지 않습니다. 터미널의 파일 디스크립터는 변경되지 않은 상태로 유지됩니다.

## 내용 및 대상(Content and destinations)

캡처가 활성화되면 트레이스백(tracebacks)과 요청 또는 응답 컨텍스트를 포함한 진단 텍스트를 보존합니다. 명시적인 자격 증명 레이블, URL userinfo, `Cookie`/`Set-Cookie` 값을 포함하여 알려진 자격 증명 패턴은 마스킹(redact)합니다. 또한 캐리지 리턴을 개행으로 정규화하고 기타 터미널 제어 코드를 제거합니다. 내용에 따라 프롬프트나 페이로드를 필터링하지는 않으므로, 이 텍스트가 배포 환경의 로그 저장소 및 열람자에게 적합한 경우에만 캡처를 구성하십시오.

마스킹은 패턴 기반이며, 산문 속에 포함된 비밀 값을 범용적으로 탐지하지는 않습니다. 예를 들어 `password hunter2`는 마스킹되지만, `The password is hunter2`는 `The password [REDACTED] hunter2`가 되어 실제 값이 그대로 남습니다. 마스킹 후에도 내보낸 진단은 잠재적으로 민감한 정보로 취급하십시오.

캡처된 텍스트는 `~/.omnigent/logs/runner/` 아래의 runner 로그를 포함한 소유 프로세스의 일반 로컬 로그와 구조화된 이벤트 속성에 나타납니다. 또한 구성된 모든 디버그 로그 또는 OpenTelemetry 익스포터로 전달됩니다. 이 플래그 자체는 익스포터를 활성화하거나 대상을 선택하지 않습니다. Codex 캡처가 활성화되면 로깅 핸들러가 파이프 리더(pipe reader)를 차단하지 않도록 줄 단위 DEBUG stderr 경로 대신 배치 처리된 INFO 진단 경로를 사용합니다. 캡처가 비활성화된 경우 기존 DEBUG 경로는 변경되지 않습니다. 이전의 준비 상태 오류(readiness-error) 보고 역시 변경되지 않습니다.

공유 자격 증명 패턴 개선 사항은 캡처가 비활성화된 일반 로그에도 영향을 미칩니다. 할당 레이블에 공백이 포함될 수 있으며, 할당된 값에 `Bearer` 접두사가 포함될 수 있습니다. 예를 들어 콜론이 할당을 나타내므로 이제 `api key: is missing`은 `api key: [REDACTED] missing`이 됩니다. `:` 또는 `=` 없이 공백으로 구분된 레이블/값 매칭, URL-userinfo 마스킹, 쿠키 값 마스킹은 진단 정제(diagnostic sanitization)에만 적용됩니다.

## Codex 연속 진단(Codex continuous diagnostics)

캡처가 활성화되면 app-server의 `RUST_LOG` 필터도 구성됩니다. 명시적 필터가 없으면 Codex는 유용한 진단을 네이티브 로컬 저장소에 기록하면서 stderr에는 리스너 배너(listener banner)만 출력할 수 있습니다. Omnigent는 경고(warnings)와 함께 대상 HTTP, 엔진 클라이언트, MCP, 도구 타이밍 진단을 선택합니다:

```text
warn,codex_core::client=info,codex_core::tools::parallel=debug,codex_core::mcp=info,codex_http_client=debug,codex_client::default_client=debug,codex_rmcp_client::stdio_server_launcher=info,codex_code_mode::timing=debug
```

서브프로세스의 명시적 `RUST_LOG`가 최우선으로 적용되며, 그다음으로는 빈 필터나 `off`를 포함한 runner/CLI 환경 값이 적용됩니다. 호스트가 관리하는 세션의 경우, 사용자 지정 호스트 필터를 runner로 전달하려면 `OMNIGENT_RUNNER_ENV_PASSTHROUGH`에 `RUST_LOG`를 추가하십시오. 캡처가 비활성화된 경우 필터를 주입하거나 변경하지 않습니다. 실행 환경을 변경한 뒤에는 새로운 호스트/세션을 시작하십시오.

기본값은 프롬프트, 도구 페이로드 및 대량의 스팬(span) 활동을 포함할 수 있는 광범위한 core/protocol DEBUG 필터를 피합니다. 이것이 콘텐츠 보안 경계(content-security boundary)는 아닙니다. 경고 및 요청 컨텍스트에도 여전히 민감한 데이터가 포함될 수 있으며 마스킹은 여전히 패턴 기반입니다. 모듈 이름과 사용 가능한 세부 정보는 설치된 Codex 버전에 따라 달라집니다. 사용자가 선택한 필터는 로그 양을 늘리거나 유용한 진단을 억제할 수 있습니다.

이 필터는 사용자가 구성한 서버를 포함하여 세션이 실행하는 모든 stdio MCP 서버의 stderr도 전달합니다. 일부 서버는 그곳에 토큰이나 URL을 출력하므로, CI와 같이 로그가 비공개로 유지되는 곳에서만 캡처를 활성화하십시오.

호스트 및 runner가 시작한 Codex 세션의 경우, 캡처가 활성화되면 공유 브리지 임포트(shared bridge imports) 전부터 시작하여 타임스탬프가 포함되고 페이로드가 없는 MCP 브리지 단계(phases)도 `<data-dir>/logs/mcp-bridge/bridge-<pid>-<timestamp>.log` 및 stderr에 기록합니다. 초기화 및 도구 목록 조회는 로컬 파일을 읽으므로, 첫 번째 릴레이 연결은 도구 호출이 이를 생성할 때 기록됩니다. 독립 실행형 `omnigent codex` 세션은 이 브리지 시작 추적(bridge startup trace)을 생성하지 않습니다.

HTTP 대상은 구형 `codex_client::default_client`와 신형 `codex_http_client` 구현을 모두 포함하며, 전송 수준 본문(body) 추적은 활성화하지 않습니다. 네이티브 바이너리 회귀 테스트는 Codex 0.139.0 및 0.152.1에서 검증되었습니다.

이는 Codex의 비공개 `logs_2.sqlite` 스키마용 리더가 아니라 네이티브 stderr 로깅을 위해 [Codex가 지원하는 `RUST_LOG` 제어](https://learn.chatgpt.com/docs/config-file/environment-variables#diagnostics)를 사용합니다. `log_dir` 재정의나 평문 TUI 파일은 필요하지 않으며, 원격 TUI의 로깅 구성은 변경되지 않은 상태로 유지됩니다.

CLI와 호스트 관리 실행 모두 전체 프로세스 수명 동안 app-server stderr를 드레인합니다. 캡처가 활성화되면 완료된 레코드는 백그라운드 스레드로 전달되어 스레드 발견, 프롬프트 전달 또는 트랜스크립트 포워딩과 독립적으로 약 250 ms마다 정제(sanitize) 후 INFO 수준으로 내보내집니다. 이벤트는 `event_name=harness_diagnostic_output`, `harness=codex-native`, `source_kind=codex_app_server_stderr`를 사용합니다.

각 이벤트는 브리지 상태의 현재 세션 ID를 사용하며, 브리지 상태가 존재하기 전에는 소유 실행(owning launch) 세션으로 폴백(fallback)합니다. 따라서 자식 시작 진단은 부모와 runner를 공유할 때도 자식의 식별자를 유지합니다. 식별자는 배치가 내보내질 때 결정되므로, `/clear`와 같은 세션 전환 직전에 버퍼링된 출력은 대체 세션에 귀속될 수 있습니다. 세션 전환을 가로질러 동일한 프로세스를 추적하려면 `launch_id`, PID, 바이트 오프셋을 사용하십시오.

| 속성 | 의미 |
| --- | --- |
| `launch_id`, `app_server_pid` | 고유 캡처 식별자 및 app-server PID |
| `offset` | 누락된 바이트를 포함하여 제출된 레코드까지 소비된 원시 stderr 바이트 |
| `text` | 최근 마스킹된 레코드, 이벤트당 최대 65,536 UTF-8 바이트 |
| `truncated` | 레코드 또는 바이트가 누락되었는지 여부 |
| `lines_omitted`, `bytes_omitted` | 입력/큐 제한으로 인해 통째로 버려진 소스 레코드 수, 그리고 마스킹된 내보내기 버퍼에서의 누락량 |
| `tail_byte_limit` | 최대 내보내기 텍스트 크기(65,536 바이트); 메타데이터와 포맷된 메시지가 이벤트 크기에 추가됨 |

파이프 리더는 내보내기 I/O나 정제를 수행하지 않습니다. 핸드오프 큐(handoff queue)는 최대 1 MiB 및 256개의 완료된 레코드를 보관하며, 압박이 가해지면 가장 오래된 레코드를 버립니다. 워커(worker) 또한 전달하는 동안 하나의 배치를 보관할 수 있습니다. 개행이 있을 때 이를 포함하여 1 MiB를 초과하는 소스 레코드는 통째로 누락되며, 다음 개행에서 캡처가 재개됩니다. 알려진 자격 증명 마스킹은 내보내기 잘라내기(export clipping) 전에 완전히 조립된 레코드에서 실행됩니다. 부분 레코드는 개행이나 리더 종료 시점까지 버퍼링되며, EOF 또는 취소 시 마지막 조각을 제출합니다.

종료(Shutdown) 시에는 리더를 취소하기 전에 버퍼링된 파이프 출력이 EOF에 도달할 때까지 최대 1초를 기다리고, 이어서 워커의 마지막 배치를 위해 최대 1초를 기다립니다. 이러한 대기는 이벤트 루프에 제어권을 양보합니다. 차단된 핸들러가 서브프로세스 파이프를 붙잡아 두거나 app-server 종료가 무한정 대기하게 만들 수 없습니다. 캡처는 최선 노력(best effort) 방식입니다. 로거 실패 시 해당 배치는 폐기되며, 종료 내내 멈춰 있는 익스포터는 최종 진단을 유실할 수 있습니다. 캡처가 비활성화되면 수집기 스레드나 큐가 생성되지 않습니다. 기존 app-server stderr 버퍼는 어느 모드에서든 완료된 레코드를 계속 보관하며, 시작 진단 수집기는 플래그가 활성화된 경우에만 해당 텍스트를 읽고 내보냅니다. 플래그가 비활성화되어도 기존 DEBUG 로깅 및 준비 상태 오류 보고에는 여전히 stderr가 포함될 수 있습니다.

캡처 초기화가 실패하면, 리더는 줄 단위 DEBUG 로깅으로 폴백하지 않고 계속 드레인하며 시작 스냅샷을 유지합니다. 대신 예외 클래스, 세션 ID, PID만 포함하는 백그라운드 `harness_diagnostic_capture_failed` 경고를 한 번 시도합니다. 보고 스레드를 시작할 수 없는 경우에도 예외 클래스는 시작 실패 스냅샷의 `stderr_capture_error_type`으로 계속 확인할 수 있습니다. 경고 전달은 최선 노력 방식입니다.

## Codex 터미널 실행 및 종료(Codex terminal launch and exit)

runner가 소유한 모든 Codex TUI 실행은 호스트의 `harness.codex-native.args`가 병합된 후 실행된 `command`, 프로빙된 `codex_cli_version`, 실행이 `resume`인지 여부, 그리고 결정된 `args`를 담아 하나의 `codex_terminal_launch` 이벤트를 기록합니다. 값은 로깅 전에 마스킹됩니다. `NAME=value` 환경 변수 할당과 권한 및 모델 키를 제외한 모든 `-c` 재정의 값은 마스킹되며, URL에서는 userinfo와 쿼리 문자열이 제거됩니다.

`harness.codex-native.command`가 구성된 경우, resume은 app-server의 바이너리 대신 `<command> <args> --version`을 프로빙합니다. 래퍼(wrapper)는 `codex-cli X.Y.Z`를 출력하도록 `--version`을 Codex로 전달할 수 있습니다. 버전을 식별할 수 없는 경우 runner는 이전의 app-server 기반 결정을 유지합니다. 프로빙할 수 없는 래퍼는 여전히 해당 바이너리와 다를 수 있으며, 이 레거시 모호성은 해결되지 않은 상태로 남아 있습니다.

Codex 0.154+에서는 래퍼가 `codex --` 뒤에 권한 설정을 전달할 수 있습니다. Omnigent는 저장된 스레드를 로드할 때 해당 설정을 적용하고 터미널의 원격 resume 명령에서는 이를 생략합니다. `codex --`까지의 인자와 이 마커가 없는 래퍼 인자는 그대로 전달됩니다.

TUI의 비공개 tmux 서버는 프로세스가 종료된 후에도 해당 패인(pane)을 유지하므로(`keep_alive_after_exit`), 일단 터미널이 시작되고 나면 그 종료는 단순한 "no server running" 프로브 실패로 뭉개지지 않고 워처(watcher)의 pane-dead 경로에 의해 캡처됩니다. 그러면 Codex 터미널의 `terminal_exit_observed` 이벤트는 내부 종료 상태(`terminal_exit_status`)와 패인의 마지막 화면에서 추출한 제한되고 마스킹된 발췌문(`terminal_last_output`, 터미널 제어 시퀀스 및 알려진 자격 증명 패턴 제거)을 기록합니다. 이 발췌문은 Codex 터미널에만 국한되며, 다른 터미널은 수명 주기 이벤트 속성에 패인 내용을 포함하지 않는다는 보장을 유지합니다(`terminal-lifecycle-diagnostics.md` 참조). Codex의 종료는 보조적(auxiliary)이므로 그 `last_output`은 절대 터미널 실패 표시 화면에 도달하지 않으며(해당 경로는 필수 터미널 전용임), 이벤트 발췌문이 그 영구 기록이 됩니다.

활성 상태 프로브(Liveness probes)는 패인을 중지 상태로 표시하기 전에 종료 상태와 출력을 보존하므로 종료 워처를 침묵시킬 수 없습니다. tmux가 wait status 없이 죽은 패인을 보고하면, 제한된 새로고침(bounded refresh)이 비공개 서버에 신호를 보내 자식 프로세스를 회수(reap)하도록 유도합니다. 시그널 전용이거나 사용할 수 없는 상태는 알 수 없음(unknown)으로 남습니다. 등록 전에 종료된 터미널 역시 `before_observation=True`와 함께 `terminal_exit_observed`를 내보냅니다. 이러한 조기 기록에는 사용 가능한 종료 메타데이터가 항상 포함되며, 옵트인된 Codex 실행에만 정제된 최근 출력 말미(tail)가 포함됩니다. 관측된 적이 없는 리소스에 대해서는 수명 주기 변경을 게시하지 않습니다. 표준 Codex 시작 오류 역시 첫 번째 활성 상태 프로브가 스레드 발견 시작 전에 종료를 감지한 경우에도 사용 가능한 종료 상태와(캡처가 활성화된 경우) 정제된 발췌문을 보고합니다.

종료 시 터미널 추상화 계층은 플래그와 무관하게 최대 100행의 최근 스크롤백과 표시 화면을 메모리에 보존하려고 시도합니다. 이를 통해 사용법(usage) 텍스트가 오류를 화면 밖으로 밀어낸 뒤에도 인자 파서의 첫 번째 오류 줄을 보존할 수 있습니다. 새로운 시작 진단은 플래그가 활성화된 경우에만 이 이력을 읽습니다. 이력이 접두사(prefix)를 잃었을 가능성이 있는 경우 불완전할 수 있는 첫 번째 결합 레코드는 폐기되며, 알 수 없는 캡처 메타데이터가 있으면 새 말미를 억제합니다. 내보내기 시에는 캡처된 텍스트를 정제한 후 마지막 40줄과 4,000자(및 누락 안내문)로 자릅니다. 키가 큰 터미널에서 오류를 밀어내지 않도록 tmux의 마지막 `Pane is dead (` 푸터(footer) 바로 앞의 빈 화면 패딩은 이 새 발췌문에서 제거됩니다. 푸터와 원시 스냅샷은 보존됩니다. 기존에 등록된 Codex `terminal_exit_observed` 레코드는 이 플래그와 독립적으로 기존 화면 전용 발췌문을 유지하며, 이 플래그는 일반 수명 주기 로그의 마스터 콘텐츠 스위치가 아닙니다. 다른 터미널은 여전히 이러한 이벤트 속성에 패인 텍스트를 내보내지 않습니다.

## 네이티브 시작 실패 컨텍스트(Native startup failure context)

네이티브 터미널 시작 실패는 기존 runner 상태 이벤트와 terminal-ensure 오류 응답에 제한된 `failure_context` 메타데이터를 실어 보냅니다. 업데이트된 서버는 runner의 로컬 로그를 사용할 수 없는 경우를 포함하여 두 전달 경로 모두에 대해 기존 `session_turn_failed` 레코드에 이를 보존합니다.

`failure_id`는 runner의 `native_terminal_start_failed` `error_id`와 일치하며, `failure_source`는 `native_terminal_start`입니다. `exception_type`, `exception_cause_type`, `exception_context_type`은 사용 가능한 예외 클래스를 명시합니다. `native_launch_os_errno`, `native_launch_os_errno_name`, `native_launch_winerror`는 제한된 원인 체인(cause chain)에서 사용 가능한 OS 사실을 보존합니다. 필드가 누락되었다면 증거를 사용할 수 없음을 의미합니다. 이러한 필드에는 원시 예외 메시지, 경로, 인자 또는 패인 출력이 포함되지 않습니다.

`native_launch_code_origin`은 예외 트레이스백에서 마지막으로 사용 가능한 Omnigent 모듈, 함수 및 줄을 식별하며, 프레임워크 프레임이 없으면 사용 가능한 말단(leaf) 프레임으로 폴백합니다. 이는 파일시스템 경로를 내보내지 않고 실행 연산을 명시하며, 트레이스백이 없는 예외에서는 생략됩니다.

구형 runner는 이 컨텍스트를 생략할 수 있으며, 잘못된 형식이나 알 수 없는 필드는 무시됩니다. 이 컨텍스트는 오류 코드, 표시 텍스트, 상태 처리 또는 재시도 정책을 변경하지 않으며 실패 레코드를 추가하지도 않습니다.

## Codex 시작 실패 스냅샷(Codex startup failure snapshot)

새로운 네이티브 Codex 세션의 TUI가 종료되거나, 스레드 발견이 타임아웃되거나, 첫 번째 스레드가 도착하기 전에 이벤트 스트림이 종료되면 runner는 `event_name=codex_thread_start_failed`를 내보냅니다. 스레드 발견은 무한 대기인 로그인 대기 중을 포함하여 정확히 실행된 해당 터미널의 종료와 경합(race)하며, 타임아웃을 기다리거나 대체 터미널을 따라가지 않습니다. 이 레코드는 부모의 runner를 공유하는 자식을 포함하여 실제 세션 ID를 사용합니다.

스냅샷은 정리가 app-server를 닫기 전에 촬영됩니다. DEBUG 로깅을 활성화하지 않고도 ERROR 수준에서 사용할 수 있습니다. 프로세스 및 리더 상태는 항상 포함되며, 플래그가 비활성화된 경우 이벤트에서 stderr 텍스트와 말미 메타데이터가 생략됩니다.

### 속성(Attributes)

| 필드 | 의미 |
| --- | --- |
| `harness`, `phase` | `codex-native`, `thread_discovery` |
| `reason` | `terminal_exited`, `timeout`, 또는 `event_stream_ended` |
| `terminal_instance_id`, `terminal_exit_status` | 터미널 종료로 발견이 끝난 경우 정확히 실행된 터미널과 종료 상태 |
| `terminal_last_output` | 캡처가 활성화되고 종료로 발견이 끝난 경우 제한되고 정제된 최근 터미널 출력 |
| `timeout_s`, `elapsed_ms` | 구성된 대기 예산 및 관측된 발견 소요 시간; 무한 로그인 대기의 경우 예산은 없음 |
| `login_required` | 시작이 대화형 로그인을 기다리고 있었는지 여부 |
| `app_server_state` | `unavailable`, `not_started`, `running`, 또는 `exited` |
| `app_server_pid`, `app_server_returncode` | 알려진 경우 프로세스 식별자 및 관측된 종료 상태 |
| `codex_version` | 알려진 경우 이전에 프로빙된 app-server CLI 버전 |
| `stderr_reader_state` | `unavailable`, `not_started`, `running`, `cancelled`, `failed`, 또는 `completed` |
| `stderr_reader_error_type`, `stderr_reader_cause_type` | 리더가 실패한 경우 예외 및 직접 원인/컨텍스트 클래스; 예외 페이로드 없음 |
| `stderr_capture_enabled` | stderr 텍스트 캡처가 명시적으로 활성화되었는지 여부 |
| `stderr_capture_error_type` | 연속 캡처 초기화가 실패한 경우 예외 클래스; 예외 페이로드 없음 |
| `stderr_tail_available` | 캡처가 활성화된 경우 인메모리 stderr 버퍼가 존재하는지 여부 |
| `stderr_tail` | 캡처가 활성화된 경우 최대 65,536 UTF-8 바이트의 최근 stderr |
| `stderr_tail_truncated` | 크기 제한으로 인해 캡처된 텍스트가 단축되었는지 여부 |
| `stderr_lines_omitted`, `stderr_bytes_omitted` | 크기 제한으로 인해 통째로 누락된 캡처 항목 수 및 마스킹된 버퍼에서 누락된 바이트 수 |
| `diagnostics_error_type` | 스냅샷 수집 실패; 원래의 시작 실패 및 정리는 계속 진행됨 |

디버그 로그 싱크는 null이 아닌 속성 값을 문자열로 직렬화합니다. 불리언은 `True` 또는 `False`로 나타납니다. 종료 상태가 누락된 것은 알 수 없음(unknown)을 의미하며 프로세스가 정상 종료했음을 의미하지 않습니다. 실패한 stderr 리더는 차단된 app-server를 설명할 수 있지만, 리더 예외만으로 파이프 역압(backpressure)이 증명되지는 않습니다.

수집기는 이미 메모리에 보존된 완료된 stderr 줄을 사용합니다. 말미가 비어 있다고 해서 프로세스가 stderr를 쓰지 않았다는 뜻은 아니며, 개행으로 끝나지 않은 줄이 아직 리더에 남아 있을 수 있습니다. 수집기는 개행 구분자를 포함하여 64 KiB 이내에서 연속된 완료 항목들의 말미를 보존합니다. 가장 최신 항목 하나만으로 이 예산을 초과하면 유효한 UTF-8 경계에서 해당 항목의 끝부분을 보존합니다. 마스킹은 모든 잘라내기보다 먼저 실행됩니다. 누락 카운터는 이 스냅샷만 다루며 stderr 리더에 의한 이전 버퍼 축출(eviction)이나 잘라내기는 제외합니다. 수집기는 파일시스템 읽기, 서브프로세스 프로빙 또는 네트워크 호출을 수행하지 않습니다.

동일한 터미널 종료 원인과 옵트인된 발췌문은 채팅 실행을 위한 브리지의 시작 오류 마커에도 보존됩니다. 늦은 실패가 대체 실행의 마커를 덮어쓰거나 그 app-server를 닫을 수는 없습니다. 성공적인 발견과 취소는 이 실패 이벤트를 내보내지 않으며, 발견된 스레드는 보조 TUI가 동시에 종료되더라도 해당 app-server를 통해 계속 사용할 수 있습니다. 종료를 확정하기 전에 스레드 발견은 이미 준비된 알림 소비자에게 완료할 수 있는 한 번의 스케줄링 턴을 부여합니다. 이는 이후의 app-server 알림이나 정리 후 스레드 조정을 위한 유예 기간이 아닙니다.

이 이벤트는 새 스레드 발견(fresh-thread discovery)을 다룹니다. 등록 전에 죽은 터미널은 아직 발견 태스크가 존재하지 않으므로 위에서 설명한 `terminal_exit_observed` 경로를 사용하며, 그 원인은 브리지 시작 오류 마커 대신 세션의 `native_terminal_start_failed` 오류에 도달합니다. app-server 프로세스 스폰 실패, resume 실패, 그리고 스레드 시작 후의 오류는 기존 로깅을 유지합니다. 스폰된 app-server가 전혀 준비 상태가 되지 못하는 경우는 아래의 준비 실패 스냅샷에서 다룹니다.

## Codex app-server 준비 실패 스냅샷(Codex app-server readiness failure snapshot)

스폰된 네이티브 Codex app-server가 `CodexNativeAppServer.start()`가 반환되기 전에 조기 종료되거나, 예산 내에 준비 상태 프로브를 수락하지 않거나, 시작 RPC에 실패하면, 이를 실행한 runner 또는 CLI 프로세스는 정리가 자식 프로세스를 종료하기 전에 WARNING 수준으로 `event_name=codex_app_server_start_failed`를 내보냅니다. 이 레코드는 `phase=app_server_startup` 및 `exception_type`(시작 예외의 메시지 본문이 아닌 클래스)과 함께 위에 나열된 프로세스, 리더, stderr 속성을 포함하며, 스레드 발견이나 터미널 필드는 갖지 않습니다. 예외는 여전히 호출자의 기존 오류 보고로 전파되므로, 이 행은 세션의 `native_terminal_start_failed` 오류나 CLI의 시작 오류보다 먼저 기록됩니다. 취소 시에는 이벤트를 내보내지 않습니다. 수집기가 실패하면 이 행은 스냅샷 대신 `diagnostics_error_type`을 포함하며, 로깅 실패가 시작 오류를 대체하거나 정리(teardown)를 건너뛰게 할 수는 없습니다.

스폰된 프로세스가 여전히 살아 있고 프로브를 한 번도 수락하지 않은 상태에서 준비 예산이 만료되면, `start()`는 대신 WARNING 수준으로 `event_name=codex_app_server_silent_start_respawn`을 내보내고 해당 프로세스를 종료한 뒤 동일한 트랜스포트(transport)에서 새로운 준비 예산으로 대체 프로세스를 한 번 스폰합니다. 따라서 복구는 첫 번째 시도에서 끝나는 대신 두 번의 전체 예산과 정리 시간을 합친 만큼 걸릴 수 있습니다. 이 행은 침묵 프로세스에 대한 동일한 스냅샷 속성과 함께 보유된 stderr 말미 크기인 `recent_stderr_bytes`, 그리고 마지막으로 실패한 준비 프로브의 클래스인 `last_error_type`(예: `ConnectionRefusedError`)을 포함합니다. stderr 텍스트 자체는 메시지가 아니라 옵트인된 마스킹 `stderr_tail` 속성에만 나타납니다. 대체 프로세스마저 실패하면 `codex_app_server_start_failed` 행이 대체 프로세스를 설명하므로, respawn 행이 원래의 침묵 프로세스에 대한 유일한 기록이 됩니다.

## 네이티브 턴 실패 증거(Native turn failure evidence)

실패한 `external_session_status` 이벤트는 선택적 `failure_context` 메타데이터를 수락합니다. 서버는 상태, 오류 코드, 표시 텍스트 또는 실패 분류를 변경하지 않고 이를 기존 `session_turn_failed` 로그에 추가합니다. 알 수 없는 키와 잘못된 형식의 값은 무시되며, 문자열은 길이가 제한되고 자격 증명이 마스킹됩니다. 원본 오류 범주는 사용자에게 표시되는 텍스트와 독립적입니다.

예를 들어 `error=server_error` 및 `last_assistant_message="I am waiting for a background task."`를 포함하는 Claude `StopFailure`는 이제 `native_error_category=server_error`와 `detail_source=hook_last_assistant_message`를 보존합니다. 어시스턴트 텍스트만으로는 원인의 증거가 되지 않습니다. 서버가 저장된 어시스턴트 출력에서 누락된 세부 정보를 채우면 `detail_source=assistant_output_fallback`을 기록하고, 출력을 찾지 못하면 `detail_source=missing`을 기록합니다.

Claude 훅 증거 수집에서 예외가 발생하더라도, 실패한 상태는 여전히 훅 식별자, 존재하는 경우의 범주, 그리고 runner 버전을 전달합니다. 이때 `failure_context_error_phase`와 `failure_context_error_type`은 네이티브 턴의 원인이 아니라 진단 실패를 설명하며, 예외 텍스트는 추가되지 않습니다.

| 속성 | 소스 및 의미 |
| --- | --- |
| `failure_source`, `detail_source` | Claude 훅, 명시적 트랜스크립트 API 오류, 포워더 전달 실패, 레거시 외부 상태 데이터를 구분 |
| `failure_id` | 포워딩 재시도 전반에 걸쳐 유지되는 안정적 관측 식별자; 이 ID로 관측 중복 제거 |
| `native_error_category` | 마지막 어시스턴트 텍스트가 함께 존재하더라도 유지되는 원본 훅 범주 |
| `transcript_error_context_state` | 실패한 상위 훅이 보존된 트랜스크립트 API 오류를 재사용하거나 거부한 이유; `hook_details_present`는 훅이 자체 세부 정보를 제공하여 조회가 실행되지 않았음을 의미 |
| `native_error_message` | 표시 재작성(display rewriting) 전, 명시적 API 오류 레코드 또는 포맷된 API 오류 페이로드에서 추출한 제한되고 마스킹된 텍스트 |
| `native_session_id`, `native_agent_id`, `native_agent_role` | 기존 훅 억제 규칙에 의해 제공되거나 확립된 경우의 네이티브 행위자 식별자 |
| `native_hook_event`, `native_hook_cursor`, `native_hook_offset`, `native_hook_recorded_at` | 원본 훅 위치 및 타임스탬프; 재시도 시점이 아님 |
| `runner_version`, `native_cli_version`, `native_model` | Runner 패키지 버전과, 네이티브 레코드에 제공된 경우 CLI 버전 및 모델 |
| `native_api_error_message` | 원본 `isApiErrorMessage` 불리언; 일반 어시스턴트 산문에서 추론하지 않음 |
| `http_status`, `provider_error_type`, `provider_error_code`, `provider_error_param` | 구조화된 오류 필드 또는 명시적으로 포맷된 API 오류 페이로드; `inference_detail_source`가 어느 쪽인지 식별 |
| `native_request_id`, `native_error_request_id` | 각각 Claude의 `requestId` 및 한정되지 않은 오류 본문 `request_id`; 어느 쪽도 프로바이더 ID로 가정하지 않음 |
| `gateway_request_id`, `provider_request_id` | 소스가 해당 소유권을 명시적으로 지정한 경우에만 채워짐 |
| `failure_context_missing_fields` | ID, 버전, 추론 세부 정보를 포함하여 사용할 수 없는 소스 필드의 쉼표로 구분된 목록 |

서버는 또한 메시지에 또 다른 JSON 오류가 포함된 게이트웨이 JSON을 비롯하여 명시적인 실패 상태의 `output` 또는 `failure_detail`에서 타입이 지정된 프로바이더 필드를 보존합니다. 파싱은 16,384자 및 세 개의 엔벨로프(envelopes)로 제한되며, 잘못된 형식이거나 표시되지 않은 텍스트에서는 추론된 사실을 추가하지 않습니다. 저장된 어시스턴트 산문과 유휴 또는 취소된 상태 전이는 프로바이더 사실을 얻기 위해 파싱되지 않습니다.

범주만 있는(category-only) Claude 훅의 경우 `transcript_error_context_state`는 `matched`, `forward_state_unavailable`, `native_session_unavailable`, `response_mismatch`, `no_api_error_context`, `unmarked_error_context`, `native_session_mismatch`, `subagent_context`, `error_text_unavailable`을 구분합니다. 사용할 수 없는 포워더 체크포인트는 누락되었거나 읽을 수 없거나 형식이 잘못되었을 수 있으며, 이것이 트랜스크립트 파일이 누락되었음을 증명하지는 않습니다. 보존된 API 오류 컨텍스트가 없다는 것은 관측된 적이 없거나 이후 출력에 의해 지워졌음을 의미할 수 있습니다. 이러한 상태는 트랜스크립트나 진단 파일을 다시 읽거나, 파일 경로를 내보내거나, 프로바이더 원인을 추론하지 않고도 기존 조회 결정을 설명합니다. runner와 서버 모두 업데이트된 failure-context 정규화기(normalizer)가 필요하며, 구형 서버는 이 필드를 버립니다.

`provider_error_type`, `provider_error_code`, `provider_error_param`, 사용 가능한 HTTP 상태, 그리고 명시적으로 명명된 요청 ID는 `inference_detail_source=provider_error_json`과 함께 기존 실패 레코드에 도달합니다. 한정되지 않은 오류 본문 `request_id`는 세션 이벤트의 전송 요청 ID와 분리되어 유지됩니다. 기존의 구조화된 증거가 우선합니다. 값은 공유 길이 제한 및 자격 증명 마스킹을 사용하며, 원시 메시지, 관련 없는 필드 및 요청 본문은 이 메타데이터에 복사되지 않습니다. 상태 정책과 표시 텍스트는 동일하게 유지됩니다.

Claude 포워딩 실패는 거부된 전달의 `http_status`와, 인식된 경우 `forwarder_rejection_reason`을 보존합니다. 이 사유는 알려진 터널 거부 메시지 및 오류 코드로 제한되며, 임의의 응답 텍스트 및 검증 본문은 트랜스크립트 내용을 반향(echo)할 수 있으므로 생략됩니다. 이 상태는 runner-터널 확인 응답에서 합성될 수 있으므로, 해당하는 HTTP 요청이 서버에 도달했음을 증명하지는 않습니다.

`isApiErrorMessage`로 표시된 Claude 트랜스크립트 항목은 Omnigent 세션/응답 ID 및 네이티브 레코드 ID로 상호 연관된 INFO 수준의 `native_failure_observed` 이벤트도 생성합니다. 이러한 관측은 추가적인 실패 상태를 게시하지 않습니다. 트랜스크립트 관측은 전달 전에 로깅되므로 업로드가 거부되더라도 증거가 남습니다. 각 텍스트 블록에는 고유한 `failure_id`가 있으므로, 동일 블록의 재시도를 중복 제거하려면 고유 ID 수를 집계하십시오. 트랜스크립트 레코드 수를 구하려면 가능한 경우 세션 ID와 `native_record_id`로 그룹화하고, 영향받은 세션 수를 구하려면 고유 세션 ID 수를 집계하십시오. 훅 관측과 트랜스크립트 관측은 별도의 소스 식별자를 가지므로, 두 수를 합산해 실패한 턴으로 계산하거나 인접한 요청 ID를 훅 실패에 복사하지 마십시오. 일반 로그 엔벨로프의 `request_id`는 Omnigent 이벤트 POST를 가리킬 수 있으며 추론 요청 ID가 아닙니다.

기존 부모 상태 가드(parent-status guard)에 의해 억제된 서브에이전트 훅 실패는 `failure_decision=suppressed`, `suppression_reason`, 그리고 사용 가능한 네이티브 자식/부모 식별자와 함께 동일한 INFO 이벤트를 생성합니다. 부모는 자신의 상태를 유지합니다. 일반 트랜스크립트 증거는 `failure_decision=observed`를 가집니다.

Claude 훅 실패에는 가장 최근에 완료된 진단 폴링의 메타데이터가 포함됩니다: `diagnostic_capture_enabled`, `diagnostic_capture_state`, 마커/파일 존재 여부, 마지막 성공 읽기 시간/오프셋, 읽기 오류 클래스, 그리고 해당 실행의 누적 잘림/누락 횟수입니다. 상태는 `disabled`, `not_polled`, `missing_marker`, `invalid_marker`, `missing_file`, `read_error`, `ready`를 구분합니다. 잘못된 형식의 마커 JSON은 `diagnostic_read_error_kind=JSONDecodeError`와 함께 `read_error`가 되며, `invalid_marker`는 검증에 실패한 디코딩된 메타데이터나 크기 제한을 초과한 마커를 다룹니다. `diagnostic_launch_id`는 기존 제한된 `harness_diagnostic_output` 이벤트의 `launch_id`와 일치하며, `diagnostic_read_offset`이 소비된 위치를 나타냅니다. 이는 수집기의 현재 실행을 의미할 뿐, 버퍼링된 훅이 해당 실행에서 비롯되었음을 증명하지는 않습니다. 스냅샷은 새로 기록된 진단보다 한 번의 폴링만큼 뒤처질 수 있으며, 추가 파일 읽기를 강제하지는 않습니다. 존재 여부와 캡처 메타데이터는 하나의 폴링 내에서 별개의 관측입니다. 동시 마커 교체는 다음 폴링까지 일시적으로 상태를 왜곡시킬 수 있습니다. 비활성화된 캡처는 팔로워(follower)를 생성하지 않으며 진단 파일이나 마커를 읽지 않습니다. 부재한 CLI 버전과 ID는 누락 필드 목록에 명시적으로 남으며, 이 텔레메트리는 이를 알아내기 위해 추가 CLI 프로세스를 절대 실행하지 않습니다.

모델 호출 없이 검증하려면 다음을 실행하십시오:

```sh
uv run --no-sync pytest -q tests/harnesses/claude_native/forwarder/test_failure_telemetry.py tests/server/routes/test_native_failure_output.py
```

합성 재생(synthetic replay)은 일반 어시스턴트 산문과 함께 범주 보존, 실패한 POST 이후의 안정적 식별자, 명시적 API 오류 메타데이터, 저장된 출력 출처(provenance)를 검사합니다. runner와 서버를 모두 배포한 후 새로운 Claude 네이티브 실패의 `session_turn_failed` 속성에서 범주, 세부 정보 소스, 캡처 상태를 확인하십시오. 구형 runner도 업데이트된 서버로부터 폴백 출처를 받지만 새로운 네이티브 필드는 제공할 수 없습니다.

## Claude 연속 진단(Claude continuous diagnostics)

CLI와 호스트 관리 네이티브 실행 모두 세션 브리지 디렉터리 내부의 새로운 소유자 전용 파일을 가리키는 `--debug-file`을 추가합니다. 사용자가 명시적으로 제공한 `--debug-file`은 보존되며 해당 파일은 수집되지 않습니다. 비활성화된 경우 이 수집기는 파일을 생성하지 않으며 진단이나 마커 메타데이터를 읽지 않습니다.

별도의 태스크가 트랜스크립트 발견이나 HTTP 포워딩이 지연된 동안에도 소유된 파일을 추적합니다. 파일 읽기, 마스킹, 최종 드레인은 진단 작업이 포워딩 이벤트 루프를 차단하지 않도록 워커 스레드에서 실행됩니다. 완료된 레코드는 `event_name=harness_diagnostic_output`, `harness=claude-native`, `source_kind=claude_debug_log`인 INFO 이벤트를 내보냅니다. 각 이벤트는 세션 전환 후를 포함하여 현재 활성 세션 ID를 사용합니다. 진단 텍스트에는 프롬프트 훅 프롬프트, 스크립트, 요청/응답 컨텍스트 및 응답 조각이 포함될 수 있습니다. 소스 파일에는 Claude의 원본 출력이 들어 있으며, 마스킹은 내보낸 레코드에 적용됩니다.

| 속성 | 의미 |
| --- | --- |
| `launch_id` | 소유된 진단 파일의 고유 식별자 |
| `offset` | 현재 파일에서 소비된 바이트 오프셋 |
| `text` | 최근 마스킹된 레코드, 이벤트당 최대 65,536 UTF-8 바이트 |
| `truncated` | 레코드 또는 바이트가 누락되었는지 여부 |
| `lines_omitted`, `bytes_omitted` | 이 이벤트에 대해 알려진 누락 레코드 및 바이트 수; 읽지 않은 백로그는 완전한 줄 수 없이 바이트 수만 가짐 |
| `tail_byte_limit` | 최대 내보내기 텍스트 크기(65,536 바이트); 메타데이터와 포맷된 로그 메시지가 전체 이벤트 크기에 추가됨 |

각 폴링은 최대 64 KiB를 읽습니다. 부분 레코드는 개행까지 버퍼링되며, 1 MiB를 초과하는 레코드는 횟수와 함께 누락 처리된 뒤 다음 개행에서 수집이 재개됩니다. 알려진 자격 증명 마스킹은 내보내기 잘라내기 전에 조립된 레코드에서 실행됩니다. 로테이션(rotation) 시에는 대체 파일을 추적하기 전에 이전 아이노드(inode)를 먼저 드레인합니다. Claude는 일반적으로 파일 이름을 바꾸는 방식으로 로테이션합니다. 잘림(Truncation)은 관측된 파일 크기가 읽기 오프셋보다 작아졌을 때만 감지되며, 이 경우 오프셋을 재설정하고 버퍼링된 부분 레코드를 폐기합니다. 동일한 아이노드가 폴링 사이에 잘렸다가 다시 오프셋 이상으로 커지면 잘림이 감지되지 않으므로, 오프셋 이전의 새 바이트가 건너뛰어질 수 있고 버퍼링된 이전 부분 레코드가 새 출력과 결합될 수 있습니다.

포워더를 다시 연결(reattach)하면 소유된 파일을 처음부터 읽기 시작하므로 이전 진단이 반복될 수 있습니다. 연결 시 로테이션된 이전 파일이 이미 존재하면, 이를 재생하지 않고 그 크기를 누락 바이트로 보고합니다. Claude가 이미 삭제한 파일은 횟수로 재구성할 수 없습니다.

종료, 취소 및 터미널 실행 실패 시에는 최대 256 KiB를 드레인합니다. 종료 시에는 파일을 닫고 드레인하기 전에 진행 중인 폴링이 완료되도록 허용합니다. 종료 시에는 이미 로테이션된 대체 파일을 우선 처리하고 건너뛴 백로그를 보고합니다. 최종 부분 레코드는 관측된 파일의 끝에서만 내보내지며, 남아 있는 읽지 않은 바이트는 누락으로 집계됩니다. 파일 또는 로거 실패는 원래의 세션 오류를 대체하지 않습니다.

터미널 실행 실패는 최종 진단 드레인 전에 로깅됩니다. 해당 드레인 중에 호출자가 취소하더라도 취소는 계속 전파되고 워커는 드레인을 마칠 수 있지만, 원래의 실행 실패는 이미 로그에 기록된 상태입니다.

디스크 로테이션은 Claude가 소유합니다. Claude 2.1.277에서 사용자 지정 디버그 파일은 약 10 MiB 부근에서 `<filename>.1`로 로테이션되며 이전 파일 하나를 유지합니다(추가 쓰기 초과분을 포함해 총 약 20 MiB). 이는 CLI 버전에 따른 동작이지 Omnigent의 디스크 할당량이 아닙니다. 동일한 브리지 디렉터리에서 다음 활성화된 실행이 시작되면 이전 소유 파일과 그 로테이션된 이전 파일을 제거합니다. 다른 사용자 디버그 파일은 절대 읽거나 삭제하지 않습니다.

## OpenCode 연속 진단(OpenCode continuous diagnostics)

`opencode serve`는 로그를 자체 파일인 `<bridge_dir>/xdg-data/opencode/log/opencode.log`에 기록하고 stderr는 비워 둡니다. 캡처가 활성화되면 해당 로그 줄이 stderr에 도달하도록 서버 인자에 `--print-logs`를 추가하며, 사용자가 제공한 `--print-logs`는 그대로 유지합니다. Omnigent는 파이프를 드레인하고 마스킹된 줄을 Codex와 동일한 배치 INFO 경로를 통해 `harness=opencode-native` 및 `source_kind=opencode_serve_stderr`인 `harness_diagnostic_output` 이벤트로 내보냅니다. 서버가 종료되거나 준비 상태가 되지 않으면 시작 오류가 마지막 줄들의 마스킹된 발췌문을 인용합니다.

비활성화된 경우 서버의 stderr는 `/dev/null`로 이동하며 Omnigent는 아무것도 읽지 않습니다. OpenCode의 자체 로그 파일은 어느 쪽이든 기록되지만 Omnigent는 이를 절대 읽지 않습니다.
## Codex 브리지 가용성(Codex bridge availability)

브리지 상태를 사용할 수 없어 입력을 전달할 수 없을 때, 실행기(executor)는 기존 시작 대기 후 하나의 INFO `codex_bridge_state_unavailable` 레코드를 내보냅니다. 폴링은 이 레코드를 내보내지 않습니다. `bridge_state_status`는 `missing`, `not_file`, `unreadable`, `invalid_encoding`, `invalid_json`, `invalid_state`를 구분하며, `bridge_state_errno`는 사용 가능한 경우 관측된 OS 오류 번호를 보존합니다. 유효하지 않은 UTF-8은 디코딩 예외로 빠져나가는 대신 잘못된 JSON과 마찬가지로 사용할 수 없는 상태로 처리됩니다.

`wait_sleep_ms`는 누적된 폴링 대기(sleep) 시간이며, `wait_budget_ms`는 현재 공칭(nominal) 예산입니다. `startup_wait_extended`는 구성된 명령이 연장된 허용 시간을 받았는지 여부를 기록합니다. `startup_error_present`는 runner가 보고한 시작 실패를 구분하며, `startup_failure_coded`는 마커 내용을 내보내지 않고 시맨틱 실패 코드 여부를 나타냅니다. 이 레코드는 전달을 중지시킨 동일한 상태 읽기를 사용하며, 사용 가능한 경우 기존 입력 상관 ID(correlation IDs)를 포함합니다. 파일 경로, 상태 바이트, 시작 오류 텍스트 또는 사용자 입력은 포함하지 않습니다. 오류 문구, 대기 예산 및 미전달 입력 처리는 변경되지 않습니다.

## 하네스 IPC 디렉터리 복구(Harness IPC directory recovery)

프로세스 관리자는 소켓 경로명이 사라진 라이브 하네스를 교체할 때를 포함하여 하네스를 스폰하기 전에 비공개 임시 루트와 인스턴스별 디렉터리를 다시 생성합니다. 고아(orphan) 정리 작업이 해당 디렉터리를 활성 상태로 인식하도록 현재 프로세스의 네임스페이스 한정 `AP_PID` 소유자 클레임(owner claim)을 복원합니다. 다시 생성된 디렉터리는 모드 `0700`을 사용하고, 바인딩된 소켓은 `0600`을 사용합니다. 이 복구는 진단 캡처가 비활성화된 상태에서도 실행됩니다.

그렇지 않고 소켓 부모 디렉터리가 누락되면 uvicorn의 `create_unix_server`가 `FileNotFoundError`를 발생시키고, 이어 runner에서 exited-during-spawn 오류가 발생합니다. 시작 중 지속적인 삭제, 권한 오류 및 파일시스템 실패는 여전히 바인딩을 방해할 수 있으므로, 이러한 사례를 구분하려면 하네스 트레이스백을 보존하십시오.

## 검증(Verification)

```sh
uv run --no-sync pytest -q tests/harnesses/codex_native/test_codex_native_diagnostics.py tests/runner/test_codex_startup_telemetry.py tests/host/test_connect.py -k 'codex or harness_stderr'
uv run --no-sync pytest -q tests/harnesses/codex_native/test_codex_native_continuous_diagnostics.py tests/harnesses/codex_native/test_codex_native_app_server_stderr.py
uv run --no-sync pytest -q tests/harnesses/codex_native/app_server/test_startup.py
uv run --no-sync pytest -q tests/harnesses/codex_native/test_codex_native_logging_env.py tests/test_harness_diagnostics.py
uv run --no-sync pytest -q tests/inner/test_terminal.py tests/runner/test_terminal_startup_exit.py
uv run --no-sync pytest -q tests/e2e/test_codex_continuous_diagnostics_e2e.py
uv run --no-sync pytest -q tests/e2e/test_codex_native_runtime_diagnostics_e2e.py
uv run --no-sync pytest -q tests/e2e_ui/chat/test_codex_early_tui_startup_error.py
uv run --no-sync pytest -q tests/harnesses/claude_native/test_claude_native_diagnostics.py tests/harnesses/claude_native/test_claude_native_diagnostics_integration.py
uv run --no-sync pytest -q tests/test_opencode_native_app_server.py -k stderr
```

이 테스트들은 시작 타임아웃과 종료된 이벤트 스트림을 주입하고, 직렬화된 디버그 로그 행을 검사하며, 프로세스 스냅샷이 정리(teardown)보다 먼저 실행되는지 확인합니다. 또한 비활성화된 캡처, 호스트에서 runner로의 환경 전달, 로컬 로그 출력, 자식 귀속, 자격 증명 마스킹, UTF-8 바이트 제한, 변경되지 않은 성공/취소 동작을 확인합니다.

연속 Codex 테스트는 EOF 이전의 시작 및 런타임 전달, 세션 전환, 최종 조각, 레코드 및 큐 제한, 로거 실패 후 복구를 검사합니다. 실제 서브프로세스가 익스포터가 차단된 상태에서 stderr를 대량으로 출력하여 파이프 드레인과 종료가 응답성을 유지하는지 확인합니다. 자격 증명이 필요 없는 e2e 테스트는 격리된 runner와 합성 Codex 서브프로세스를 사용하여 실제 로컬 로그 및 구조화 로그 핸들러로의 전달을 검증합니다. 네이티브 런타임 e2e 테스트는 추가로 설치된 Codex CLI(또는 `OMNIGENT_CODEX_PATH`)를 사용합니다. 즉, 실제 셸 명령을 실행하고, 모델 요청을 연결할 수 없는 루프백 엔드포인트로 보내며, 종료 전에 엔진 HTTP 진단이 구조화 싱크에 도달하는지 확인합니다. 자격 증명이나 외부 모델 서비스가 필요하지 않으며 비활성화 제어도 함께 검사합니다. 또 다른 루프백 프로바이더는 HTTP 400과 합성 응답 쿠키를 반환하여, 실제 Codex HTTP 레코드가 상태, 요청 ID 및 엔드포인트 컨텍스트를 유지하면서도 내보내기 전에 URL 자격 증명과 쿠키 값을 제거하는지 검증합니다. 강제 runner 타임아웃 사례는 네이티브 서브프로세스가 테스트 정리 이후까지 살아남지 않음을 검증합니다.

Claude 테스트는 두 실행 경로 모두, 명시적 debug-file 보존, 파일 접근 없는 옵트아웃, 로테이션, 부분 레코드, 제한된 종료, 세션 귀속, 포워딩이 차단된 동안의 지속적 수집을 검증합니다.

업데이트된 런타임을 설치한 후 `OMNIGENT_HARNESS_STDERR_ENABLED=1`을 설정하여 새로운 호스트와 Claude 네이티브 세션을 시작하십시오. 일반 프롬프트를 실행하고 정확한 세션 ID와 `event_name = 'harness_diagnostic_output'`으로 로컬 로그 또는 구성된 디버그 로그 싱크를 필터링하십시오. `harness = 'claude-native'`, `source_kind = 'claude_debug_log'`, 그리고 진단 텍스트를 확인하십시오. 플래그를 `0`으로 설정한 새 세션은 주입된 debug-file 인자나 이러한 이벤트를 받지 않아야 합니다.

플래그가 활성화된 새 Codex 네이티브 세션의 경우 동일한 이벤트 필터를 사용하여 `harness = 'codex-native'` 및 `source_kind = 'codex_app_server_stderr'`를 확인하십시오. 시작 타임아웃을 기다릴 필요 없이 세션이 열려 있는 동안 런타임 stderr가 나타나야 합니다. 조용한 stderr 파이프는 이벤트를 생성하지 않습니다. 플래그를 `0`으로 설정하면 이러한 INFO 이벤트가 비활성화됩니다.

조기 실패를 확인하려면 `omnigent codex --omni-telemetry-invalid-flag`로 새 옵트인 세션을 시작하십시오. 해당 세션의 `codex_thread_start_failed` 또는 `terminal_exit_observed` 레코드를 검사하여 종료 상태 `2`와 `terminal_last_output`의 `unexpected argument`를 확인하십시오. 발견 실패에는 `timeout`이 아닌 `reason=terminal_exited`가 있어야 합니다. 캡처를 비활성화한 상태에서 반복하면, 발견 스냅샷과 관측 전 종료 레코드는 메타데이터는 유지하되 터미널 텍스트는 생략합니다. 채팅 시작 오류 역시 터미널 발췌문을 생략해야 합니다. 등록된 Codex 종료 레코드는 어느 모드에서든 기존의 화면 전용 발췌문을 계속 포함합니다. CLI의 별도 터미널 준비 상태 대기는 변경되지 않습니다.

runner를 배포한 후 인시던트 시간 구간, 정확한 세션 ID, 그리고 `event_name = 'codex_thread_start_failed'`(또는 한 번도 준비 상태가 되지 않은 app-server의 경우 `event_name = 'codex_app_server_start_failed'`)로 디버그 로그 테이블을 필터링하십시오. 옵트인된 runner의 경우 `stderr_capture_enabled = 'True'`를 확인하고 프로세스 및 리더 상태를 해당 말미(tail)와 비교하십시오. 플래그가 설정되지 않았거나 `0`인 경우 `stderr_capture_enabled = 'False'`이고 `stderr_tail` 속성이 없음을 확인하십시오. `stderr_reader_state = 'failed'` 및 `stderr_reader_error_type = 'ValueError'`가 있는 행은 실패한 드레인을 그 외에 시작이 정체된 정상 리더와 구분해 줍니다. 반환 코드 및 인접한 수명 주기 이벤트를 함께 사용하여 해석하십시오.


실패한 상태 이벤트의 경우 `session_turn_failed`는 수신된 error, code, message, output, detail, context 및 response-ID 필드 가용성도 `failure_wire_*` 아래에 기록합니다. 이러한 관측은 서버 세부 정보 보강(enrichment)보다 선행하며 이벤트 텍스트를 포함하지 않습니다. 기존의 정규화된 네이티브 훅 메타데이터는 동일한 행에 유지됩니다. `active_response_id_at_failure`는 사용 가능한 경우 서버의 캐시된 응답 이름을 지정합니다. 이는 관측 사실일 뿐, 단순 상태(bare status)가 해당 응답에 속한다는 증거는 아닙니다.

`failure_connection_source=relay_stream`은 스트림 응답이 보유한 연결을 알린 버전, 연결 ID 및 세대(generation)와 함께 식별합니다. 대체 터널은 해당 스냅샷을 변경하지 않습니다. 외부 상태 POST의 경우 `bound_runner_at_intake`는 현재 바인딩된 로컬 runner를 설명하며, 해당 runner가 이벤트를 보냈다고 주장하지는 않습니다. 로컬 연결이 없는 경우는 명시적으로 사용할 수 없음(unavailable)으로 표시되며, 다른 서버 레플리카가 이를 소유하고 있을 수 있습니다. 서버로부터 버전을 추론하지는 않습니다.
