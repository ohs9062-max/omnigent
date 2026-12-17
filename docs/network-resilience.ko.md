# 네트워크 복원력(Network resilience)

Omnigent의 구성 요소 간 네트워크가 끊겼을 때 사용자에게 무엇이 보여야 하는지, 그리고 현재 어떤 시나리오가 그 기준을 충족하는지를 정리한 문서입니다. 모든 행은 [resilience lab](../tests/e2e/resilience/README.md)을 대상으로 실행되는 `tests/e2e/resilience/scenarios/`의 스크립트에서 도출되었습니다. 이 랩(lab)은 실제 서버, 호스트 데몬, runner 및 하네스(모의 스크립트 모델에 연결된 실제 Claude Code 및 Codex CLI)로 구성되며, 각 네트워크 링크 뒤에 장애 프록시(fault proxy)가 배치되어 있습니다. 모든 시나리오는 `claude-native`와 `codex-native` 모두에 대해 실행됩니다. Codex 세션은 "Ask for approval" 모드로 시작되므로, 에스컬레이션된 명령은 Codex의 자동 리뷰어가 아닌 사용자에게 전달됩니다.

## 계약(Contract)

| 장애(Outage) | 사용자에게 보이는 화면 | 절대 발생해서는 안 되는 일 |
| --- | --- | --- |
| 약 5 s 미만의 일시적 끊김(Blip) | 아무 변화 없음, 또는 잠시 "Reconnecting…" 표시 | 턴 실패, 승인 거부 또는 유실, 작업 유실 또는 중복, 잘못된 상태 |
| 재연결 유예 기간(`RUNNER_DISCONNECT_GRACE_S`, 90 s) 이내 | "Reconnecting…" 표시, 그리고 호스트에서 턴이 계속 실행 중일 때는 실행 중으로 유지 | 호스트에서 아직 실행 중인 턴 위에 빨간색 오류 표시 |
| 유예 기간 초과 | "Host offline since …" 표시 후, 연결 가능해지면 실제 상태와 이를 해결할 수 있는 단일 액션 표시 | 영원히 도는 스피너, 하네스와 일치하지 않는 상태, 해결 액션 없는 오류 |
| 하네스가 모델 연결을 잃음 | 재시도 중 상태가 명확히 표시된 후 성공 또는 재시도 가능한 오류 표시 | 아무 표시 없는 멈춤(silent stall), 또는 Retry 버튼 없는 치명적(terminal) 오류 |
| 장애 중에 사용자가 액션을 수행함 | 연결 가능해졌을 때 액션이 정확히 한 번 적용되거나, 입력을 유지한 채 즉시 거부됨 | 조용히 누락되거나 두 번 적용됨 |

커밋된 트랜스크립트, 세션 상태, 승인 내역, 그리고 각 사용자 액션의 효과는 중단 없는 실행과 동일하게 끝나야 합니다. 장애 중의 실시간 미리보기 텍스트는 최선 노력(best-effort)으로 제공됩니다.

## 시나리오

| ID | 실제 원인 | 랩에서의 장애 재현 방식 | 스크립트 |
| --- | --- | --- | --- |
| S1 | 인그레스(Ingress) 연결 재활용, 프런트도어(front-door) 요청 상한 | 브라우저 링크를 8 s마다 재활용, 호스트 링크는 유예 기간 이후 재활용, 15 s 동안 보류된 요청에 504 반환 | [`test_s1_ingress_recycle.py`](../tests/e2e/resilience/scenarios/test_s1_ingress_recycle.py) |
| S2 | 서버 배포 또는 재시작 | 서버 중지(SIGTERM), 프런트에서 502 반환 | [`test_s2_server_restart.py`](../tests/e2e/resilience/scenarios/test_s2_server_restart.py) |
| S3 | 호스트 네트워크 변경(Wi-Fi, VPN, 불안정한 링크) | 호스트 및 모델 링크를 반개방(`blackhole`), 재설정 및 거부(`reset`), 또는 15 s마다 2 s씩 끊김(`flap`) 처리 | [`test_s3_host_network_change.py`](../tests/e2e/resilience/scenarios/test_s3_host_network_change.py) |
| S4 | 호스트 절전(sleep) | 호스트 프로세스를 SIGSTOP으로 중지하고 호스트 링크를 blackhole 처리; 재개(thaw) 후 2 s 뒤 네트워크 복구 | [`test_s4_host_sleep.py`](../tests/e2e/resilience/scenarios/test_s4_host_sleep.py) |
| S5 | 사용자가 다른 곳에 있는 동안 호스트 오프라인 | 호스트 및 모델 링크 거부; 사용자가 전송(send), 승인(approve) 또는 중지(stop) 수행 | [`test_s5_host_offline_user_acts.py`](../tests/e2e/resilience/scenarios/test_s5_host_offline_user_acts.py) |
| S6 | 클라이언트 오프라인 | 실제 페이지가 열려 있는 동안 브라우저 링크를 반개방 또는 거부 처리 | [`test_s6_client_offline.py`](../tests/e2e/resilience/scenarios/test_s6_client_offline.py) |
| S7 | 모델 또는 게이트웨이 장애 | 첫 번째 모델 호출 전 또는 스트림 도중에 모델 링크 거부 | [`test_s7_model_loss.py`](../tests/e2e/resilience/scenarios/test_s7_model_loss.py) |
| S8 | 장애 중 자격 증명 만료 | 아직 없음: 인증된 랩 모드 필요 | — |

## 매트릭스

**pass** 행은 모든 검사를 통과한 경우입니다. **gap** 행은 현재 검사에 실패하는 경우입니다. 각 gap은 엄격한 예상 실패(`xfail(strict=True)` 또는 단일 검사에 대한 `known_gap`)로 고정되어 있으므로, 이를 통과하게 만드는 수정이 이루어지면 마커도 함께 제거해야 합니다. 유일한 예외는 R8입니다. R8은 레이스 컨디션이므로 실행이 우연히 통과하더라도 마커가 만료(stale) 상태로 바뀌지 않습니다. 짧은 기본 시간을 초과하는 장애는 `OMNIGENT_E2E_RESILIENCE_FULL=1`일 때만 실행되며, S4의 응답 없는 모델 호출은 예외입니다. 이는 Claude Code의 요청 타임아웃보다 길게 유지되어야 하므로 항상 120 s로 실행됩니다.

| 시나리오 | 단계 / 액션 | 장애 시간 | claude-native | codex-native |
| --- | --- | --- | --- | --- |
| S1 | 도구 실행 중, 승인 대기 중 | 40 s / 180 s 구간 | pass | pass |
| S2 | 유휴(idle); 도구 실행 중; 장애 중 도구 종료 | 5 s / 60 s / 120 s | pass | pass |
| S2 | 승인 대기 중 | 5 s | pass | pass |
| S2 | 승인 대기 중 | 60 s | gap: [R1](#r1-approval-card-missing-after-the-link-returns) | gap: [R1](#r1-approval-card-missing-after-the-link-returns) |
| S2 | 승인 대기 중 | 120 s | gap: [R1](#r1-approval-card-missing-after-the-link-returns) | gap: [R1](#r1-approval-card-missing-after-the-link-returns) |
| S3 blackhole | 유휴, 도구 실행 중, 승인 대기 중 | 10 s / 45 s / 120 s | pass | pass, [R8](#r8-codex-status-sticks-on-running-after-a-reconnect) 간헐적 발생 |
| S3 reset | 유휴, 도구 실행 중 | 10 s / 45 s / 120 s | pass | pass, R8 간헐적 발생 |
| S3 reset | 승인 대기 중 | 10 s | pass | pass, R8 간헐적 발생 |
| S3 reset | 승인 대기 중 | 45 s / 120 s | gap: [R1](#r1-approval-card-missing-after-the-link-returns); 재시도: [R2](#r2-hooks-wait-through-a-server-outage) | pass, R8 간헐적 발생 |
| S3 flap (전체 모드 전용) | 유휴; 도구 실행 중, 승인 대기 중 | 40 s | pass | pass, R8 간헐적 발생 |
| S3 flap (전체 모드 전용) | 유휴 | 120 s | pass | pass, R8 간헐적 발생 |
| S3 flap (전체 모드 전용) | 도구 실행 중, 승인 대기 중 | 120 s | gap: [R6](#r6-repeated-blips-add-up-to-a-disconnect-failure) | gap: R6 |
| S4 | 유휴, 도구 실행 중, 승인 대기 중 | 10 s / 60 s / 300 s | pass | pass |
| S4 | 모델 호출 응답 없음 | 120 s | pass | 미포함(not covered) |
| S5 | 승인(approve) | 20 s | pass | pass |
| S5 | 승인(approve) | 150 s | 재시도: [R2](#r2-hooks-wait-through-a-server-outage); 전체 랩 재확인 대기 중 | pass |
| S5 | 전송(send) | 20 s / 150 s | pass | pass |
| S5 | 중지(stop) | 20 s / 150 s | pass | pass |
| S6 | 장애 중 도구 종료, 승인 대기 중 (반개방 및 거부) | 20 s / 120 s | gap: [R5](#r5-the-page-never-says-it-is-offline) | gap: R5 |
| S7 | 첫 번째 호출 전, 스트림 도중 | 10 s / 60 s | pass | pass |
| S7 | 첫 번째 호출 전 | 180 s | pass | pass |
| S7 | 스트림 도중 | 180 s | gap: [R7](#r7-a-turn-that-lost-the-model-has-no-retry) | pass |

네이티브 Claude 터미널은 `RetryPolicy`의 요청당 120 s 타임아웃 내에 응답 헤더를 받지 못한 모델 요청을 재시도합니다. 느린 게이트웨이에 더 많은 시간을 허용하려면 Claude Code의 `settings.json` 내 `env` 또는 runner 환경에 `API_TIMEOUT_MS`를 설정하십시오. 호스트가 시작한 runner는 `OMNIGENT_RUNNER_ENV_PASSTHROUGH`에 `API_TIMEOUT_MS`가 나열된 경우에만 이를 전달받습니다.

## 발견 사항(Findings)

### R1: 연결 복구 후 승인 카드 누락

두 하네스 모두 최대 30 s로 제한된 백오프(backoff)를 적용하여 보류 중인 승인을 다시 POST합니다. Claude는 `omnigent/harnesses/claude_native/hook.py`의 `_post_hook_with_reattach`에서 이를 수행합니다. Codex는 `omnigent/harnesses/codex_native/forwarder.py`의 `_post_codex_elicitation_request`에서 이를 수행합니다. 서버는 대기 중인 승인을 메모리에 보관하므로, 서버 재시작이나 호스트 링크 거부가 발생하면 하네스가 다음 시도를 할 때까지(링크가 복구된 후 최대 30 s 소요) 카드가 유실됩니다. 랩에서는 서버가 복구된 후 28–30 s 뒤에 카드가 돌아왔습니다. 그 공백 동안 오래된 카드에서 보낸 승인은 `202`로 수락되었지만 효과가 없었으며, 사용자가 새로 돌아온 카드에 응답할 때까지 턴은 계속 차단된 상태로 남았습니다. Codex는 최대 하루 동안 재시도를 계속하므로, Codex의 경우 120 s 장애에서도 결과는 동일합니다.

### R2: 훅이 서버 장애 동안 대기함

정책 검사(Policy check)는 연속 장애 발생 시 약 3분 동안 일시적 오류를 재시도한 다음, 훅 이벤트에 따라 사람에게 묻거나 차단합니다. Claude 권한 요청은 하루 길이의 사용자 응답 대기 창 내에서 백오프를 적용해 재시도를 계속합니다. `OMNIGENT_HOOK_MAX_RETRIES`는 더 이상 해당 대기 시간을 제한하지 않습니다. 프록시에 의해 끊긴 정상적인 보류 중 폴링(healthy held poll)은 동일한 승인 ID로 즉시 재연결(reattach)됩니다. 훅은 서버 결정 없이 절대 승인하지 않습니다.

### R4: 호스트에 연결할 수 없는 동안 Stop이 성공을 보고함

**해결됨(Resolved).** 호스트에 연결할 수 없고 runner 종료를 확인할 수 없을 때 Stop은 즉시 `503`을 반환합니다. 사용자는 재연결 후 다시 시도할 수 있습니다. 거부된 Stop은 기존 턴을 그대로 유지하므로 호스트가 복구되면 턴이 완료됩니다.

20 s 및 150 s 링크 거부 장애 모두에서 Claude 및 Codex로 검증되었습니다. 네 가지 경우 모두 정확히 하나의 사용자 메시지, 최종 응답, 도구 결과를 보존하고, 유휴(idle) 상태로 정착하며, 재연결 후 다음 턴을 수락합니다. 또한 20 s 사례에서는 재연결 유예 기간 내에 실패 상태가 나타나지 않습니다.

### R5: 페이지가 오프라인 상태임을 전혀 알리지 않음

브라우저의 링크가 20 s 동안 반개방 또는 거부된 상태에서도 페이지에는 연결 끊김을 나타내는 어떤 표시도 나타나지 않았습니다. 이미 응답된 승인에 대해 "Blocked on: permission prompt"와 같이 마지막으로 수신한 상태를 계속 표시했습니다. 링크가 복구되면 페이지는 새로고침 없이도 상태를 따라잡습니다. 응답을 한 번 표시하고, 승인 카드에도 여전히 응답할 수 있으며, 다음 메시지도 정상 동작합니다.

### R6: 반복되는 일시적 끊김(blip)이 누적되어 연결 끊김 실패로 이어짐

두 하네스 모두에 해당하며, 이는 서버 동작입니다. 호스트 링크가 15 s마다 2 s씩 끊길 때 매번 몇 초 내에 재연결되었습니다. 첫 번째 끊김 후 약 100 s가 지나자 세션은 실행 중인 턴 위에 `failed`(`runner_disconnected`)를 게시한 다음, 4 s 뒤에 복구되었습니다. 릴레이 슈퍼바이저(`omnigent/server/routes/_sessions/orchestration.py`의 `_relay_runner_stream`)는 유예 기간보다 오래 스트리밍된 시도가 끝난 후에만 새로운 유예 기간을 시작합니다. 그보다 짧은 정상 구간들은 첫 번째 끊김의 90 s 기한에 계속 합산됩니다.

### R7: 모델 연결을 잃은 턴에 Retry가 없음

Claude 전용입니다. Claude Code가 연결할 수 없는 모델을 대상으로 재시도를 모두 소진했을 때(약 150 s), "API Error: Connection refused — a firewall or proxy may be blocking it (ECONNREFUSED)"로 턴을 종료했습니다. `classify_native_turn_error`는 이를 `native_turn_error`로 분류하며, 웹 UI는 이에 대해 Retry를 제공하지 않습니다. 최대 60 s까지의 짧은 모델 장애는 재시도되어 완료되었습니다. Claude가 재시도하는 동안에는 세션 어디에도 그 사실이 표시되지 않습니다.

Claude의 단독 "API Error: The response stopped arriving. The response above may be incomplete." 실패는 `transient_upstream_error`를 사용하며 기존의 사용자 트리거 Retry를 제공합니다. 턴은 실패 상태로 유지되며 부분 출력과 원본 오류 세부 정보는 계속 사용할 수 있습니다. 분류(classification)는 요청을 재전송하거나 업스트림 스트림 손실을 복구하지 않습니다. 오류 코드별로 집계된 지표는 기저 실패의 감소 없이도 변동될 수 있습니다.

### R8: 재연결 후 Codex 상태가 running에 고착됨

Codex 전용이며 간헐적입니다. 호스트의 링크가 끊겼다가 복구된 후, 다음 턴의 상태 전이(status edges)가 `running`, `idle`, `running` 순서로 도착하며 마지막 상태로 고착됩니다. 응답이 이미 커밋되었는데도 세션은 무기한 "working"으로 표시됩니다. 랩 로그에서 Codex 포워더는 정확히 하나의 `running`과 하나의 `idle`만 POST합니다. 추가적인 `running`은 서버의 릴레이가 runner의 세션 스트림에 재연결하는 바로 그 시점에 도착합니다. 유력한 원인은 릴레이가 장애 중에 runner가 버퍼링한 이벤트를 수신하기 때문입니다. 스트림에 커서가 없으므로 이벤트가 뒤늦게 순서가 어긋나(out of order) 재전송됩니다. 이 레이스 컨디션은 짧은 S3 Codex 실행 30회 중 4회에서 발생했으며, 120 s의 blackhole 및 flap 유휴 행에서도 발생했습니다.

### 기타 관찰 사항

- 서버가 다운된 동안 발생한 각 Codex 도구 호출은 진행하기 전에 evaluate-policy 훅의 30 s 재시도 예산을 기다립니다. 따라서 장애 중 연쇄적인 도구 호출 턴은 느려지지만 완료되기는 합니다.
- "Approve for me" Codex 모드에서 에스컬레이션된 명령은 Codex의 자동 리뷰어로 전달되며, 자동 리뷰어는 자체 모델 호출을 수행합니다. 해당 호출이 사용할 수 없는 판정(unusable verdict)을 반환했을 때 Codex는 사용자에게 묻지 않고 명령을 거부했습니다. 그 시점에 모델 장애가 발생해도 동일하게 동작할 가능성이 높습니다. 이는 아직 시나리오 행으로 다루어지지 않았습니다.

## 실행 및 결과 읽기

화면 상단에 각 장애를 자막으로 표시하면서 모든 실행의 사용자 화면을 녹화하려면 `OMNIGENT_RESILIENCE_VIDEO=both`를 설정하십시오
([방법](../tests/e2e/resilience/README.md#recording-what-the-user-sees)).

```sh
uv run --no-sync pytest tests/e2e/resilience/scenarios -v              # short outages
OMNIGENT_E2E_RESILIENCE_FULL=1 uv run --no-sync pytest tests/e2e/resilience/scenarios -n 2
uv run --no-sync python -m tests.e2e.resilience.lab.report              # matrix of saved runs
```

각 실행은 모든 검사 항목과 세션의 상태 타임라인이 담긴 JSON 및 Markdown 보고서를 `.omnigent/resilience/`에 기록합니다. 다른 위치에 기록하려면 `OMNIGENT_RESILIENCE_REPORT_DIR`을 설정하십시오. 실패한 실행뿐 아니라 통과한 랩 루트(lab roots)도 보존하려면 `OMNIGENT_RESILIENCE_KEEP=1`을 설정하십시오.
