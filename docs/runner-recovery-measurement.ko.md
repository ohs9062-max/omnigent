# Runner 복구 측정 가이드(Runner Recovery Measurement Guide)

이 문서는 릴레이 복구 계약(relay recovery contract)을 위한 읽기 전용 운영자 가이드입니다. 고정된 KPI3 쿼리를 대체하지 않으며, 복구된 스트림을 완료된 턴으로 간주하지도 않습니다.

## 계약 및 매개변수

동일한 서버에서 더 새로운 터널이 기존 터널을 대체할 때, 이전 연결에 대한 지연 정리(delayed cleanup)는 자체 리소스만 해제합니다. 최신 터널이 이미 연결이 끊긴 상태라 하더라도 최신 장애(outage)의 타이머와 종료(close) 증거는 반드시 보존해야 합니다. 오래된 유휴 종료 확인(idle-close attestation)이 새로 활성화된 작업을 종결시킬 수는 없습니다.

모든 쿼리는 다음과 같은 이름 있는 매개변수를 받습니다:

| 매개변수 | 의미 |
| --- | --- |
| `:debug_logs_table` | 승인된 테이블 식별자이며 `IDENTIFIER(:debug_logs_table)`로만 사용됩니다. |
| `:workspace_id` | 측정할 정확한 워크스페이스 코호트입니다. |
| `:start_time` / `:end_time` | 시작 포함(inclusive)/종료 제외(exclusive) UTC `TIMESTAMP` 구간; `report_end = :end_time`. |

저장된 `client_time`은 Databricks `TIMESTAMP`입니다. 에포크 마이크로초(Epoch microseconds)는 ZeroBus JSON 와이어 표현에만 적용됩니다. 고정 컬럼은 `log_id`, `client_time`, `event_name`, `session_id`, `turn_id`, `source`, `app_version`, `hostname`, `workspace_id`, 그리고 `attributes MAP<STRING,STRING>`입니다. 싱크(sink)는 불리언(`True`/`False`)을 포함한 맵 값을 문자열로 직렬화합니다.

롤아웃 마커는 `attributes['telemetry_schema'] = 'runner_stream_recovery.v1'`입니다.

릴레이 복구 텔레메트리를 위해서는 서버 변경 사항을 배포하고, 호스트 프레임 진단을 위해서는 호스트 데몬을 업데이트하십시오. 이 둘은 별개의 롤아웃 대상(rollout populations)입니다. Connected/ready 마커는 서버 적용을 증명하지만, 호스트 실패가 없다고 해서 호스트에 새 계측이 적용되었음을 증명하지는 않습니다.

| 이벤트 | 계약 |
| --- | --- |
| `runner_stream_connected` | HTTP 스트림이 수락됨. 단순 마커이며 준비(readiness)나 복구를 의미하지 않음. |
| `runner_stream_ready` | 이 시도가 첫 번째 `session.heartbeat`를 소비함. 초기 준비는 복구가 아님. |
| `runner_stream_transport_lost` | 장애(outage)를 시작함. 속성에 `outage_id`, 손실 시점의 `runner_id`, `stream_ready`, `intentional_stop`, `grace_s`, 그리고 마커가 포함됨. |
| `runner_stream_recovered` | 장애당 최대 하나의 행으로, 재시도가 첫 번째 하트비트를 소비한 후에만 기록됨. 속성에 동일한 `outage_id`/`runner_id`, `recovery_attempt`, `outage_s`, `recovery_evidence = 'stream_heartbeat'`, 그리고 마커가 포함됨. |
| `runner_stream_disconnected` | 동일한 장애에 대한 포기(give-up) 행으로, `decision`, `grace_s`, `outage_s`, `retries`, 그리고 마커가 포함됨. |

정확한 체인 키(chain key)는 다음과 같습니다:

```text
workspace_id + source + session_id + attributes['runner_id'] + attributes['outage_id']
```

`turn_id`, `hostname`, 손실 시점의 `app_version`은 귀속(attribution) 필드로 유지하되, 이 필드들만으로 조인하지 마십시오. `connection_id`를 추론하거나, 시간 인접성으로 조인하거나, 누락된 행을 성공으로 간주하지 마십시오. 하트비트에 도달하지 못한 재시도는 이전 장애를 복구하지 못하며, 이후의 손실에는 새 ID가 부여됩니다.

## 1. 적용 현황 및 식별자 커버리지(Adoption and identity coverage)

이 쿼리는 측정된 코호트에 명시적 워크스페이스 필터를 적용합니다. 또한 필터가 식별자 문제를 숨기지 않도록 동일 시간대의 누락된/다른 워크스페이스 행도 함께 보고합니다. 원시 행은 공백 `log_id`를 임의로 제외하지 않고 의도적으로 집계되며, 복구 쿼리는 완전한 장애 키에 대해 동일한 누락을 보고합니다.

```sql
WITH raw_window AS (
  SELECT
    log_id,
    client_time,
    event_name,
    session_id,
    turn_id,
    source,
    app_version,
    hostname,
    workspace_id,
    attributes,
    COALESCE(NULLIF(TRIM(attributes['frame_kind']), ''), '<none>') AS frame_kind
  FROM IDENTIFIER(:debug_logs_table)
  WHERE client_time >= CAST(:start_time AS TIMESTAMP)
    AND client_time < CAST(:end_time AS TIMESTAMP)
    AND event_name IN (
      'runner_stream_connected', 'runner_stream_ready',
      'runner_stream_transport_lost', 'runner_stream_recovered',
      'runner_stream_disconnected', 'host_frame_handler_failed'
    )
), scoped AS (
  SELECT *
  FROM raw_window
  WHERE TRIM(CAST(workspace_id AS STRING)) = TRIM(CAST(:workspace_id AS STRING))
), coverage AS (
  SELECT
    source, app_version, event_name, frame_kind,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT NULLIF(TRIM(CAST(log_id AS STRING)), '')) AS distinct_log_ids,
    SUM(CASE WHEN NULLIF(TRIM(CAST(log_id AS STRING)), '') IS NULL THEN 1 ELSE 0 END)
      AS missing_log_id_rows,
    SUM(CASE WHEN NULLIF(TRIM(session_id), '') IS NULL THEN 1 ELSE 0 END)
      AS missing_session_id_rows,
    SUM(CASE WHEN NULLIF(TRIM(source), '') IS NULL THEN 1 ELSE 0 END)
      AS missing_source_rows,
    SUM(CASE WHEN attributes['telemetry_schema'] = 'runner_stream_recovery.v1'
             THEN 1 ELSE 0 END) AS schema_v1_rows,
    SUM(CASE WHEN event_name IN (
               'runner_stream_transport_lost', 'runner_stream_recovered',
               'runner_stream_disconnected'
             ) AND NULLIF(TRIM(attributes['outage_id']), '') IS NULL
             THEN 1 ELSE 0 END) AS missing_outage_id_rows,
    SUM(CASE WHEN NULLIF(TRIM(attributes['runner_id']), '') IS NULL
             THEN 1 ELSE 0 END) AS missing_runner_id_rows,
    SUM(CASE WHEN NULLIF(TRIM(attributes['request_id']), '') IS NOT NULL
             THEN 1 ELSE 0 END) AS request_id_rows,
    SUM(CASE WHEN NULLIF(TRIM(attributes['host_id']), '') IS NOT NULL
             THEN 1 ELSE 0 END) AS host_id_rows,
    SUM(CASE WHEN NULLIF(TRIM(attributes['error_type']), '') IS NOT NULL
             THEN 1 ELSE 0 END) AS error_type_rows,
    SUM(CASE WHEN TRY_CAST(attributes['elapsed_ms'] AS DOUBLE) IS NOT NULL
             THEN 1 ELSE 0 END) AS elapsed_ms_rows
  FROM scoped
  GROUP BY source, app_version, event_name, frame_kind
), identity_gaps AS (
  SELECT
    SUM(CASE WHEN workspace_id IS NULL
                  OR TRIM(CAST(workspace_id AS STRING)) = ''
             THEN 1 ELSE 0 END) AS missing_workspace_rows,
    SUM(CASE WHEN workspace_id IS NOT NULL
                  AND TRIM(CAST(workspace_id AS STRING)) <> TRIM(CAST(:workspace_id AS STRING))
             THEN 1 ELSE 0 END) AS other_workspace_rows
  FROM raw_window
)
SELECT coverage.*, identity_gaps.missing_workspace_rows,
       identity_gaps.other_workspace_rows
FROM identity_gaps LEFT JOIN coverage ON TRUE
ORDER BY source, app_version, event_name, frame_kind;
```

`host_frame_handler_failed`의 경우 `frame_kind`별로 그룹화하십시오. 호스트 전체 요청에는 자연스럽게 세션 ID나 턴 ID가 없을 수 있습니다. 채택된 귀속 키는 `request_id`, `frame_kind`, `host_id`, 선택적 `runner_id`/`session_id`, `error_type`, 그리고 `elapsed_ms`입니다. 추측에 기반한 `handler`나 `error_code` 키로 대체하지 마십시오.

## 2. 관측된 장애 복구 집계(Aggregate observed outage recovery)

이 쿼리는 정확한 장애 키별로 윈도우 처리된 손실 타임스탬프와 그룹화된 `MAX`/`MIN(CASE ...)`를 사용합니다. 손실 시점의 빌드를 보존하며 식별자 누락을 보고합니다. 복구는 하트비트 증거, 음이 아닌 `outage_s`, 그리고 손실 시점과 같거나 그 이후의 타임스탬프가 있는 경우에만 유효합니다. 하나의 장애에 대해 복구와 포기가 모두 존재하는 경우는 충돌/알 수 없는 결과(conflict/unknown outcome)이지, 절대 자동 성공이 아닙니다. 다른 스키마 마커가 있거나 마커가 누락된 행은 `unknown_schema_rows`로 계속 표시되지만, v1 장애 분류에서는 제외됩니다.

```sql
WITH raw_window AS (
  SELECT
    log_id, client_time, event_name, session_id, turn_id, source, app_version,
    hostname, workspace_id, attributes,
    NULLIF(TRIM(attributes['runner_id']), '') AS runner_id,
    NULLIF(TRIM(attributes['outage_id']), '') AS outage_id
  FROM IDENTIFIER(:debug_logs_table)
  WHERE client_time >= CAST(:start_time AS TIMESTAMP)
    AND client_time < CAST(:end_time AS TIMESTAMP)
    AND TRIM(CAST(workspace_id AS STRING)) = TRIM(CAST(:workspace_id AS STRING))
    AND event_name IN (
      'runner_stream_transport_lost', 'runner_stream_recovered',
      'runner_stream_disconnected'
    )
), identity_gaps AS (
  SELECT
    SUM(CASE WHEN NULLIF(TRIM(source), '') IS NULL
                  OR NULLIF(TRIM(session_id), '') IS NULL
                  OR runner_id IS NULL OR outage_id IS NULL
             THEN 1 ELSE 0 END) AS incomplete_identity_rows,
    SUM(CASE WHEN NULLIF(TRIM(CAST(log_id AS STRING)), '') IS NULL
             THEN 1 ELSE 0 END) AS missing_log_id_rows
  FROM raw_window
), schema_gaps AS (
  SELECT
    SUM(CASE WHEN attributes['telemetry_schema'] = 'runner_stream_recovery.v1'
             THEN 0 ELSE 1 END) AS unknown_schema_rows
  FROM raw_window
), ranked AS (
  SELECT
    raw_window.*,
    NULLIF(TRIM(CAST(log_id AS STRING)), '') AS log_id_key,
    ROW_NUMBER() OVER (
      PARTITION BY NULLIF(TRIM(CAST(log_id AS STRING)), '')
      ORDER BY CASE WHEN attributes['telemetry_schema'] = 'runner_stream_recovery.v1'
                    THEN 0 ELSE 1 END,
               client_time DESC
    ) AS log_rn
  FROM raw_window
), deduped AS (
  SELECT *
  FROM ranked
  WHERE log_id_key IS NULL OR log_rn = 1
), keyed AS (
  SELECT
    deduped.*,
    MIN(CASE WHEN event_name = 'runner_stream_transport_lost'
             THEN client_time END) OVER (
      PARTITION BY workspace_id, source, session_id, runner_id, outage_id
    ) AS loss_time
  FROM deduped
  WHERE NULLIF(TRIM(source), '') IS NOT NULL
    AND NULLIF(TRIM(session_id), '') IS NOT NULL
    AND runner_id IS NOT NULL
    AND outage_id IS NOT NULL
    AND attributes['telemetry_schema'] = 'runner_stream_recovery.v1'
), per_outage AS (
  SELECT
    workspace_id, source, session_id, runner_id, outage_id,
    MAX(CASE WHEN event_name = 'runner_stream_transport_lost' THEN turn_id END)
      AS loss_turn_id,
    MAX(CASE WHEN event_name = 'runner_stream_transport_lost'
             THEN NULLIF(TRIM(app_version), '') END) AS loss_app_version_value,
    COUNT(DISTINCT CASE WHEN event_name = 'runner_stream_transport_lost'
                        THEN NULLIF(TRIM(app_version), '') END) AS loss_build_count,
    MAX(CASE WHEN event_name = 'runner_stream_transport_lost'
             THEN NULLIF(TRIM(hostname), '') END) AS loss_hostname_value,
    COUNT(DISTINCT CASE WHEN event_name = 'runner_stream_transport_lost'
                        THEN NULLIF(TRIM(hostname), '') END) AS loss_hostname_count,
    MIN(loss_time) AS loss_time,
    MIN(CASE WHEN event_name = 'runner_stream_recovered'
                  AND COALESCE(attributes['recovery_evidence'] = 'stream_heartbeat', FALSE)
                  AND COALESCE(TRY_CAST(attributes['outage_s'] AS DOUBLE) >= 0, FALSE)
                  AND client_time >= loss_time
             THEN client_time END) AS recovery_time,
    MIN(CASE WHEN event_name = 'runner_stream_recovered'
                  AND COALESCE(attributes['recovery_evidence'] = 'stream_heartbeat', FALSE)
                  AND COALESCE(TRY_CAST(attributes['outage_s'] AS DOUBLE) >= 0, FALSE)
                  AND client_time >= loss_time
             THEN TRY_CAST(attributes['outage_s'] AS DOUBLE) END)
      AS recovery_outage_s,
    SUM(CASE WHEN event_name = 'runner_stream_recovered' THEN 1 ELSE 0 END)
      AS recovery_candidate_rows,
    SUM(CASE WHEN event_name = 'runner_stream_recovered'
                  AND COALESCE(attributes['recovery_evidence'] = 'stream_heartbeat', FALSE)
                  AND COALESCE(TRY_CAST(attributes['outage_s'] AS DOUBLE) >= 0, FALSE)
                  AND client_time >= loss_time
             THEN 1 ELSE 0 END) AS valid_recovery_rows,
    SUM(CASE WHEN event_name = 'runner_stream_recovered'
                  AND NOT (
                    COALESCE(attributes['recovery_evidence'] = 'stream_heartbeat', FALSE)
                    AND COALESCE(TRY_CAST(attributes['outage_s'] AS DOUBLE) >= 0, FALSE)
                    AND client_time >= loss_time
                  )
             THEN 1 ELSE 0 END) AS invalid_recovery_rows,
    MIN(CASE WHEN event_name = 'runner_stream_disconnected'
                  AND client_time >= loss_time
             THEN client_time END) AS giveup_time,
    MAX(CASE WHEN event_name = 'runner_stream_disconnected'
                  AND client_time >= loss_time
             THEN attributes['decision'] END) AS giveup_decision,
    COUNT(DISTINCT CASE WHEN event_name = 'runner_stream_disconnected'
                             AND client_time >= loss_time
                        THEN attributes['decision'] END) AS giveup_decision_count,
    SUM(CASE WHEN log_id_key IS NULL
             THEN 1 ELSE 0 END) AS missing_log_id_rows
  FROM keyed
  GROUP BY workspace_id, source, session_id, runner_id, outage_id
), classified AS (
  SELECT per_outage.*,
    CASE WHEN loss_build_count = 1 THEN loss_app_version_value
         ELSE '<unknown_or_conflict>' END AS loss_app_version,
    CASE
      WHEN loss_build_count <> 1 OR loss_hostname_count <> 1
        OR (giveup_time IS NOT NULL AND giveup_decision_count <> 1)
        OR valid_recovery_rows > 1
        THEN 'conflict_identity_or_event'
      WHEN recovery_time IS NOT NULL AND giveup_time IS NOT NULL
        THEN 'conflict_recovery_and_giveup'
      WHEN recovery_time IS NOT NULL THEN 'recovered_stream'
      WHEN giveup_time IS NOT NULL THEN 'terminal_no_recovery'
      ELSE 'unresolved_observed_loss'
    END AS outcome
  FROM per_outage
  WHERE loss_time IS NOT NULL
), summary AS (
  SELECT
    source, workspace_id, loss_app_version,
    COUNT(*) AS observed_loss_keys,
    SUM(CASE WHEN loss_build_count <> 1 THEN 1 ELSE 0 END)
      AS loss_build_unknown_or_conflict_keys,
    SUM(CASE WHEN loss_hostname_count <> 1 THEN 1 ELSE 0 END)
      AS loss_hostname_unknown_or_conflict_keys,
    SUM(missing_log_id_rows) AS missing_log_id_rows_in_complete_keys,
    SUM(invalid_recovery_rows) AS invalid_recovery_rows,
    SUM(CASE WHEN valid_recovery_rows > 1 THEN 1 ELSE 0 END)
      AS multiple_valid_recovery_keys,
    SUM(CASE WHEN outcome = 'recovered_stream' THEN 1 ELSE 0 END)
      AS clean_recovery_keys,
    SUM(CASE WHEN outcome IN (
                    'conflict_identity_or_event', 'conflict_recovery_and_giveup'
                  ) THEN 1 ELSE 0 END)
      AS conflict_keys,
    SUM(CASE WHEN outcome = 'terminal_no_recovery' THEN 1 ELSE 0 END)
      AS terminal_no_recovery_keys,
    SUM(CASE WHEN outcome = 'unresolved_observed_loss' THEN 1 ELSE 0 END)
      AS unresolved_observed_loss_keys,
    CAST(SUM(CASE WHEN outcome = 'recovered_stream' THEN 1 ELSE 0 END) AS DOUBLE)
      / NULLIF(COUNT(*), 0) AS recovery_lower_bound,
    CAST(SUM(CASE WHEN outcome IN (
                    'recovered_stream', 'conflict_identity_or_event',
                    'conflict_recovery_and_giveup', 'unresolved_observed_loss'
                  ) THEN 1 ELSE 0 END) AS DOUBLE)
      / NULLIF(COUNT(*), 0) AS recovery_upper_bound,
    CAST(SUM(CASE WHEN outcome IN (
                    'conflict_identity_or_event', 'conflict_recovery_and_giveup',
                    'unresolved_observed_loss'
                  ) THEN 1 ELSE 0 END) AS DOUBLE)
      / NULLIF(COUNT(*), 0) AS unresolved_or_conflict_share,
    percentile_approx(CASE WHEN outcome = 'recovered_stream'
                           THEN recovery_outage_s END, 0.50)
      AS recovery_latency_p50_s,
    percentile_approx(CASE WHEN outcome = 'recovered_stream'
                           THEN recovery_outage_s END, 0.95)
      AS recovery_latency_p95_s
  FROM classified
  GROUP BY source, workspace_id, loss_app_version
)
SELECT summary.*, identity_gaps.incomplete_identity_rows,
       identity_gaps.missing_log_id_rows AS missing_log_id_rows_all_events,
       schema_gaps.unknown_schema_rows
FROM identity_gaps CROSS JOIN schema_gaps LEFT JOIN summary ON TRUE
ORDER BY source, workspace_id, loss_app_version;
```

이 상하한 범위(bounds)는 선택한 워크스페이스/시간 구간 내의 **관측된 손실 코호트(observed loss cohort)**에만 적용됩니다. `unresolved_observed_loss`가 반드시 우측 중도절단(right censoring)을 의미하는 것은 아닙니다. 취소, 프로세스 종료, 익스포터(exporter) 손실 모두 후속 행을 누락시킬 수 있습니다. 또한 텔레메트리가 누락될 수 있으므로 이 쿼리로 모든 프로덕션 장애를 추정할 수는 없습니다. 충돌 및 미해결 행은 알 수 없는 가능성으로만 상한에 포함되며, 절대 성공으로 분류되지 않습니다.

## 결과 해석(Reading the result)

- **적용(Adoption):** 전후 비교(pre/post claim)를 하기 전에 빌드/소스별 마커 및 식별자 커버리지를 요구하십시오. `report_end`, 필터, 정확한 쿼리 리비전을 유지하십시오.
- **복구(Recovery):** 깨끗한(clean) `runner_stream_recovered` 행과 `recovery_evidence = 'stream_heartbeat'`만 사용하십시오. `outage_s`는 턴 지연 시간이 아니라 전송 복구 지연 시간입니다.
- **KPI3:** 변경되지 않은 고정 KPI3 정의는 활성 세션 분모, 제외 항목, 하네스 필터, 절대 `report_end`를 사용하여 별도로 계산하십시오. 복구 행은 진단 정보이지 KPI 분자(numerator)가 아닙니다.
- **귀속(Attribution):** 장애 ID는 손실/재시도/포기 체인을 증명할 뿐, 호스트 종료, 프록시 만료, 서버 정체 또는 초기 원인을 증명하지 않습니다. 시간 인접성만으로 원인을 추론하지 마십시오. 소스/워크스페이스/빌드 코호트를 정확히 일치시키십시오.
- **호스트 프레임(Host frames):** `host_frame_handler_failed`는 `frame_kind`별로 그룹화하십시오. 호스트 전체 요청에는 정상적으로 세션 ID나 턴 ID가 없을 수 있습니다. 채택된 키인 `request_id`, `frame_kind`, `host_id`, 선택적 `runner_id`/`session_id`, `error_type`, `elapsed_ms`를 사용하십시오.

라이브 웨어하우스 실행은 수행되지 않았습니다. 프로덕션 결과를 사용하기 전에 승인된 Databricks SQL 워크시트에서 이름 있는 매개변수를 사용하여 두 독립 쿼리를 모두 검증하십시오.
