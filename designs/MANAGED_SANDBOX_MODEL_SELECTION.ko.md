# 관리형 샌드박스의 모델 및 프로바이더 선택

운영자는 각 하네스를 명명된 프로바이더에 바인딩하고 두 세션 컴포저 모두에 짧은 모델 목록을 노출할 수 있습니다. 예를 들어 Claude Code는 Databricks Unity Gateway를 사용하고 Codex와 Pi는 계속 Bifrost를 사용하도록 구성할 수 있습니다. 이 구성은 `kubernetes` 및 `agent_sandbox` 프로바이더에서 공유됩니다.

프로바이더 및 모델 정책 수정 사항은 **새 세션**에 적용됩니다. 기존 세션은 모델 변경, 러너 재시작, 샌드박스 절전 해제(wake)/교체 및 서버 재시작 전반에 걸쳐 수락된 구성을 그대로 유지합니다. 자격 증명은 저장된 참조를 통해 갱신되며, 토큰은 스냅샷에 절대 포함되지 않습니다.

이는 샌드박스 대상별 선택(opt-in) 기능으로, 비어 있지 않은 `sandbox.host_config.inference.harnesses` 매핑이 있을 때 활성화됩니다. 일반 호스트와 바인딩이 없는 샌드박스 대상은 기존의 인증, 프로바이더 기본값 및 모델 선택 동작을 유지합니다. `/v1/info`는 구성된 대상에 대해서만 `inference_models`를 알립니다. 바인딩되지 않은 대상은 아래의 기본 모델 옵션을 선택적으로 활성화할 수 있습니다. 새로운 자격 증명 참조 제한은 저장된 추론 프로필 및 명시적으로 구성된 디스커버리 자격 증명에 적용되며, 레거시 호스트 구성에는 적용되지 않습니다.

### 기본 모델 옵션

바인딩이 없는 대상은 호스트별 카탈로그를 사용할 수 없을 때 기본 카탈로그를 제공할 수 있습니다. `/v1/info`는 이 기능을 `default_models`로 알립니다. `ManagedSandboxConfig.default_model_options`는 선택된 하네스와 인증된 사용자에 대해 요청 범위의 선택지를 제공합니다. "Default"는 이러한 선택지의 출처를 설명할 뿐이며, 기본 모델을 선택하거나 추론 프로필을 바인딩하지는 않습니다. 이 카탈로그는 권고(advisory) 성격이므로 목록이 비어 있거나 조회에 실패해도 "Default"는 여전히 실행 가능합니다. 하네스를 제공할 수 있는 모델이 전혀 없다고 확신하는 프로바이더는 `NoReachableModels`를 발생시킵니다. 그러면 미리보기(preview)는 프로바이더의 사유와 함께 `unsupported`를 보고하며, 선택기(picker)는 해당 하네스의 실행을 차단하고 미리보기가 확인되면 해당 하네스 행을 비활성화합니다(선택기는 표시하는 하네스 행을 미리 가져옵니다). 에이전트 행은 절대 비활성화되지 않지만, 모델이 없는 행을 선택하면 실행이 차단됩니다. 요청이 실패하거나 시간 초과된 경우에는 절대 차단하지 않으며, 오직 성공한 `unsupported` 응답일 때만 차단합니다. 선택기 미리보기는 5분간 유효(fresh)하며 선택된 에이전트는 15초마다 폴링하므로, 방문 도중에 관리자가 접근 권한을 제거한 하네스는 다음 폴링 전까지 제출될 수 있고, 접근 권한이 복구된 하네스는 오래된 데이터로 인해 선택기를 다시 열 때까지 비활성화된 상태로 남아 있을 수 있습니다.

`sandbox.model_discovery` 및 `sandbox.host_config.providers`를 통해 구성된 바인딩되지 않은 게이트웨이 역시 이 기능을 활성화합니다. 미리보기 엔드포인트는 해당 게이트웨이의 하네스 호환 모델 목록을 `configured: false`와 함께 반환합니다. 스냅샷이나 리비전은 저장되지 않고, 어떤 행도 기본값으로 표시되지 않으며, "Default"는 선택 가능한 상태로 유지되고, 디스커버리 실패 시 `unavailable`을 보고하면서도 기본 실행은 계속 사용할 수 있도록 둡니다. 샌드박스는 자체 추론 자격 증명을 계속 해석하고, 서버는 디스커버리 자격 증명만 사용합니다. 여러 개의 디스커버리 가능한 게이트웨이가 있는 경우 해당 하네스 계열의 `default`로 표시된 프로바이더가 우선하며, 그렇지 않으면 처음 구성된 프로바이더가 선택됩니다. 명시적인 선택은 카탈로그 검증 없이 `model_override` 및 `reasoning_effort`로 전달되므로 하네스가 실행 시점에 이를 여전히 검증하며, reasoning 노력 수준(effort)은 목록 자체가 reasoning 메타데이터를 보고할 때만 표시됩니다.

## 구성

기존 `sandbox.host_config`에 프로바이더와 하네스 바인딩을 추가합니다. 게이트웨이의 경우 바인딩된 각 하네스에 명시적 `model_allowlist`가 있으면 `sandbox.model_discovery`는 선택 사항입니다. 이 모드는 운영자의 목록을 신뢰하며 서버 카탈로그 키나 인벤토리 요청이 필요하지 않습니다. 디스커버리가 활성화된 경우 카탈로그 자격 증명은 Pod의 추론 자격 증명과 동일한 모델 권한(entitlement)을 나타내야 하며, 서버와 Pod 모두 각자의 URL에 도달할 수 있어야 합니다.

아래의 모델 이름은 게이트웨이가 반환하는 정확한 ID에 대한 자리 표시자입니다. 서버와 동일한 추론 프로필 지원을 포함하는 샌드박스 이미지를 사용하십시오.

```yaml
sandbox:
  provider: agent_sandbox # or kubernetes
  server_url: https://omnigent.example.com
  kubernetes:
    secret_name: harness-credentials

  # Optional with a curated allowlist; resolved only on the server.
  model_discovery:
    bifrost:
      base_url: https://bifrost.example.com/v1
      api_key_ref: env:BIFROST_CATALOG_KEY
      # auth_command is an alternative to api_key_ref.

  host_config:
    providers:
      bifrost:
        kind: gateway
        anthropic:
          base_url: https://bifrost.example.com/anthropic
          api_key_ref: env:BIFROST_INFERENCE_KEY
        openai:
          base_url: https://bifrost.example.com/v1
          api_key_ref: env:BIFROST_INFERENCE_KEY
          wire_api: responses
      unity:
        kind: databricks
        connection: databricks

    inference:
      harnesses:
        claude-native:
          provider: unity
          default_model: workspace-claude-primary
          model_allowlist: [workspace-claude-primary, workspace-claude-fast]
        claude-sdk:
          provider: bifrost
          default_model: claude-primary
          model_allowlist: [claude-primary, claude-fast]
        codex-native:
          provider: bifrost
          default_model: gpt-primary
          model_allowlist: [gpt-primary, gpt-fast]
        pi-native:
          provider: bifrost
          default_model: gpt-primary
          model_allowlist: [gpt-primary, gpt-fast, claude-primary]
```

`BIFROST_CATALOG_KEY`는 서버 환경에 속합니다. `BIFROST_INFERENCE_KEY`는 Pod에 프로젝션되는 Kubernetes Secret에 속합니다. 자격 증명을 가져오는 `api_key_ref`(`env:VAR`, `$VAR`, `${VAR}`, 또는 `keychain:name`) 또는 `auth_command`를 사용하십시오. `api_key`나 `api_key_ref`에 리터럴 키를 입력하면 스냅샷이 생성되기 전에 거부됩니다. 엔드포인트는 수락된 엔드포인트를 안정적으로 저장할 수 있도록 내장 자격 증명, 쿼리 문자열, 프래그먼트 또는 환경 변수 치환이 없는 리터럴 HTTP(S) URL이어야 합니다.

`connection: databricks`는 세션 소유자의 기존 Databricks 연결 및 자격 증명 브로커를 사용합니다. 이는 기존의 로컬 `profile:` 선택자와 상호 배타적입니다. Unity 하네스를 선택하기 전에 계정을 연결하십시오. 워크스페이스 ID는 고정(pinned)됩니다. 연결을 끊거나 다른 워크스페이스에 다시 연결하면 원래 접근 권한이 복구될 때까지 이전 세션을 사용할 수 없게 됩니다. 다른 하네스의 Bifrost 경로는 Databricks 연결 없이도 계속 작동합니다.

여러 샌드박스 프로바이더를 사용하는 경우 공유 구성과 프로바이더별 재정의는 기존 `sandbox.providers` 병합 동작을 따릅니다. 선택된 각 프로바이더는 고유한 대상 ID와 구성 리비전을 가집니다.

## 모델 정책 및 전송(Transport)

게이트웨이 카탈로그에는 세 가지 모드가 있습니다:

| Allowlist | Discovery | 컴포저 선택지 |
| --- | --- | --- |
| 있음 | 없음 | 운영자가 큐레이션한 ID 목록(순서 유지) |
| 있음 | 있음 | Allowlist와 호환되는 라이브 카탈로그의 교집합 |
| 없음 | 있음 | 호환되는 전체 라이브 카탈로그 |

디스커버리가 없으면 Omnigent는 저장된 allowlist를 강제 적용하지만 가용성이나 모델 기능을 사전에 확인할 수는 없으며, 하네스가 모델을 사용할 때 오류가 드러납니다. 두 설정이 모두 없는 게이트웨이는 거부됩니다. 연결된 Unity는 `model_discovery`와 무관하게 항상 소유자의 라이브 카탈로그를 사용합니다. 디스커버리가 있으면 표시되는 카탈로그는 게이트웨이 가용성, 지원되는 프로토콜/기능 및 allowlist(있는 경우)의 교집합이 됩니다.

- 생략된 allowlist는 제한을 추가하지 않습니다. 빈 목록은 어떠한 모델도 허용하지 않습니다. 단일 항목 목록은 제한된 상태를 유지하며 그대로 표시됩니다.
- 명시적 목록은 운영자가 지정한 순서를 보존합니다. 해당 목록의 기본값은 선택된 카탈로그에 속해야 합니다. 디스커버리가 활성화된 경우 사용할 수 없는 기본값은 다른 모델을 조용히 선택하는 대신 생성 또는 전환을 차단합니다.
- 프로바이더 티어 별칭(alias)은 순환 감지(cycle detection)와 함께 정확한 ID로 해석됩니다. 게이트웨이 ID의 리터럴 슬래시(`/`)와 점(`.`)은 그대로 유지됩니다. Pi와 ACP는 구성된 두 계열(family) 모두에서 별칭을 해석하며, 서로 다른 ID를 가리키는 별칭은 모호한 것으로 간주되어 거부됩니다. 모호성을 없애려면 정확한 ID를 사용하십시오.
- 디스커버리 실패와 성공적인 빈 교집합은 서로 다른 오류 상태를 가집니다. 어느 쪽도 공개 모델이나 서버의 주변(ambient) 프로바이더로 폴백하지 않습니다.
- 명시적 바인딩은 권위를 가집니다. 충돌하는 에이전트 인증이나 레거시 실행기 Databricks 프로필은 거부됩니다. Smart Routing은 바인딩된 프로바이더를 대체할 수 없습니다.
- 구성되지 않은 대상과 하네스는 기존 동작을 유지합니다. 이 설정은 Omnigent 모델 선택을 제어할 뿐이며, 샌드박스 내에서 실행되는 임의의 코드에 대한 네트워크 경계는 아닙니다.

| 하네스 | 게이트웨이 전송(Gateway transport) |
| --- | --- |
| Claude native / SDK | Anthropic Messages |
| Codex native / SDK | OpenAI Responses |
| Pi native / SDK | 구성된 Anthropic 또는 OpenAI 전송 |
| OpenAI Agents SDK | 구성된 OpenAI 전송 |
| Qwen, OpenCode native, Jcode | OpenAI Chat Completions |
| `acp` 또는 `acp:<slug>` | 카탈로그 정책; 설치된 ACP CLI가 자체 인증과 전송을 소유함 |

native 하네스와 SDK 하네스는 별도로 구성하십시오. 정확한 `acp:<slug>` 바인딩은 명시적으로 구성된 일반 `acp` 바인딩보다 우선합니다. 프로바이더 바인딩은 임의의 ACP 프로그램에 대한 인증을 구성하지 않으므로, 해당 프로그램의 기존 로그인/구성을 유지하십시오. 모델 ID의 네임스페이스가 다른 프로바이더를 선택하지는 않습니다.

연결된 Unity 프로바이더는 Anthropic 및 Responses 엔드포인트를 구체화(materialize)합니다. 따라서 Qwen, OpenCode, Jcode는 이 연결 단축 표기 대신 별도의 명명된 Chat 호환 게이트웨이 항목이 필요합니다. OpenCode와 Jcode는 프로세스 실행 시 인증 명령을 해석하며, 재시작/재개 시 새 토큰을 얻습니다. 이 기능으로 인해 지속적인 자격 증명 갱신을 얻지는 않습니다. Pi SDK는 두 계열에서 하나의 자격 증명을 사용하므로, 두 게이트웨이 엔드포인트 모두 동일한 자격 증명을 수락하도록 구성하십시오. 두 계열이 모두 구성된 경우 Pi는 모델 ID의 `claude`로 Anthropic 모델을 식별합니다. 불투명한(opaque) Anthropic ID는 게이트웨이가 해당 와이어 프로토콜을 알리더라도 제외될 수 있습니다.

## 구성 수명(Configuration lifetime)

```mermaid
flowchart TD
  YAML[Static sandbox profile] --> Resolve[Provider and model resolution]
  Future[Future Harnesses settings API] -.-> Resolve
  Resolve --> Preview[Prelaunch model choices and revision]
  Preview --> Create[Create and revalidate revision]
  Create --> Saved[Immutable session snapshot]
  Saved --> Catalog[Existing-session model choices]
  Saved --> Launch[Host configuration and private runner file]
  Launch --> Runtime[Harness-specific provider adapter]
```

`GET /v1/sandbox-providers/{provider}/harnesses/{harness}/model-options`는 Pod를 프로비저닝하지 않고 카탈로그를 미리 봅니다. 선택적 `agent_id`는 접근 검사 후 에이전트 컨텍스트를 제공합니다. 응답에는 모델 행, 프로바이더 레이블, 기본값, 상태 및 구성 리비전이 포함되며, 자격 증명 값이나 인증 명령은 포함되지 않습니다.

새 세션 컴포저는 선택한 모델과 함께 `inference_configuration_revision`을 제출합니다. 변경된 리비전은 세션 행이나 번들 아티팩트가 생성되기 전에 HTTP 409를 반환합니다. 컴포저는 선택지를 새로 고치고 초안을 유지하며, 사용자에게 다시 제출하도록 요구합니다.

생성 시 실제 하네스 ID, 대상/리비전, 프로바이더 설정, 모델 정책, 자격 증명 참조 및 워크스페이스 ID가 Omnigent의 대화 메타데이터에 압축된 JSON으로 저장됩니다. 서버 전용 디스커버리 설정도 여기에 저장됩니다. nullable인 `inference_snapshot` 컬럼은 MySQL에서 `BLOB`을 사용하며, 압축 프레이밍을 포함해 65,535바이트 제한이 있습니다. 읽기 시에는 레거시 비압축 JSON도 허용합니다. 압축된 제한을 초과하는 새 스냅샷은 세션 행이 생성되기 전에 거부되므로, 크기에 맞도록 구성된 모델 카탈로그나 allowlist를 줄이십시오. 컴팩트한 AP 소유 세션 재정의(session-overrides) 필드는 변경되지 않습니다. 자식(child)은 전체 구성을 상속받아 자체 하네스 바인딩을 해석하며, 포크(fork)는 모델 설정을 재설정할 때도 이를 유지합니다. 구성된 세션은 에이전트를 전환하거나 다른 하네스 또는 다른 소유자의 자격 증명 범위로 포크할 수 없으며, 이러한 변경을 위해서는 새 세션을 생성해야 합니다. 동일 하네스 포크는 쓰기 전에 저장된 정책에 대해 모델을 검증합니다. 저장된 샌드박스 프로필이 있는 세션은 포크되거나 재시작될 때를 포함해 서버 관리형 샌드박스 호스트에서만 실행될 수 있습니다. 일반 호스트는 자체 프로바이더 구성을 유지하므로 일반 호스트를 사용하려면 새 세션을 시작하십시오. 허용(admission) 검사에서는 실제 대상 호스트를 확인하므로 포크는 여전히 원래의 관리형 샌드박스를 재사용할 수 있습니다.

압축 마이그레이션은 데이터베이스 읽기/쓰기 프로세스가 중지된 상태에서 온라인으로 실행됩니다. 이 마이그레이션은 최대 100개 메타데이터 행 단위의 배치로 백필(backfill)을 커밋합니다. 중단된 복사는 원본 컬럼에서 재시작되며, 완료된 컬럼 교체(swap)는 재시도 시 감지됩니다. 둘러싸는 트랜잭션 없이 일반 마이그레이션 러너를 통해 실행하십시오. 여전히 제한을 초과하는 스냅샷만 지웁니다(clear). 지워진 스냅샷은 저장된 프로바이더 바인딩, 모델 정책 및 카탈로그를 잃게 되지만, 세션은 다른 메타데이터를 유지하고 스냅샷이 없는 세션에 대한 레거시 동작을 따릅니다. 트래픽을 재개하기 전에 업데이트된 코드를 배포하십시오. 다운그레이드는 유지된 스냅샷을 텍스트로 다시 압축 해제하며 지워진 스냅샷은 복구할 수 없습니다. 65,535바이트 상한, 초과 크기의 값에 대한 비가역적 제거, 그리고 조율된 스키마/애플리케이션 전환은 선호도(preferences) 변환과 일치하는 이 기존 컬럼 변환의 의도된 요구 사항입니다. 이는 새 컬럼에 대한 더 작은 제한 및 단계적 롤아웃 지침을 다루는 데이터베이스 가이드와는 다릅니다.

실행 및 절전 해제 시 저장된 프로바이더와 바인딩을 현재 샌드박스 수명 주기 설정 위에 오버레이합니다. 프로필이 활성화된 대상의 바인딩되지 않은 하네스는 해당 바인딩되지 않은 기준선(baseline)을 저장합니다. 스냅샷이 없는 레거시 세션은 복원 시 새로 추가된 추론 바인딩을 획득하지 않으며, 기존의 프로바이더 기본 동작은 변경되지 않습니다. 호스트는 `OMNIGENT_INFERENCE_CONFIG`를 통해 선택된 비공개 러너 구성 파일로 런타임 설정만 전송합니다. 서버 디스커버리 설정은 절대 전송하지 않습니다. 러너 초기화 시 프로세스 구성이 세션과 일치하는지 검증하며, 다른 프로필의 러너에 세션을 할당하는 것은 거부됩니다.

기존 세션 카탈로그는 이 스냅샷과 디스커버리가 활성화된 경우 현재 게이트웨이 가용성을 기준으로 해석됩니다. 생성(Create), 모델 PATCH 및 프롬프트 디스패치 모두 동일한 정책을 검증합니다. 모델 재설정은 저장된 기본값을 선택합니다. 거부된 네이티브 모델 변경은 이전에 저장된 선택을 복원합니다. 네이티브 어댑터는 실제 하네스 ID를 유지하고 자체 프레임워크 프로바이더 접두사만 변환합니다.

공유 코드는 `omnigent/inference_config.py`에 있으며, 서버 디스커버리와 구체화(materialization)는 `omnigent/server/inference_catalog.py`에 있습니다. 라우트 경계는 `omnigent/server/routes/sandbox_inference.py`입니다.

## 향후 Harnesses 페이지

계획된 페이지는 기존 호스트나 샌드박스 프로바이더의 향후 호스트 프로필(future-host profile)을 선택한 다음, 하네스의 톱니바퀴 아이콘을 열어 프로바이더/기본값/모델 정책을 편집할 수 있습니다. 샌드박스의 경우 이는 Pod가 존재하기 전에 호스트 템플릿을 편집합니다. 매 편집마다 이미지에 자격 증명을 굽거나 이미지를 다시 빌드할 필요가 없습니다.

향후 설정 API는 검증, 모델 디스커버리, 프로바이더 해석 및 세션 스냅샷을 재사용하면서 정적 구성 로더를 영구 저장 소스로 대체할 수 있습니다. 저장(Save) 옆에 “Applies to new sessions”를 표시하십시오. 안정적인 대상 ID와 리비전 검사를 유지하고, 운영자가 UI 관리를 명시적으로 활성화할 때까지 YAML로 관리되는 대상은 읽기 전용으로 유지하십시오. 이 페이지와 동적 영속성은 이 구현의 범위를 벗어납니다. 기존 호스트 UI 구성에는 해당 생성 경로에 동일한 스냅샷/구체화 계약을 추가해야 합니다.

## Pi 및 ACP 변경 사항과의 관계

순서는 **Pi #7713 → ACP #7716 → 이 기능**입니다. 두 선행 작업은 이 브랜치의 베이스에 병합되어 있습니다. 이들은 각각 원래의 커뮤니티 제안 #6184 및 #6693을 대체합니다.

Pi는 큐레이션된 네이티브 설정, 활성화된 모델, 별칭 처리 및 자격 증명 격리를 제공합니다. ACP는 일반 세션 선택기, 카탈로그/기본값 처리 및 모델 전환 배관(plumbing)을 제공합니다. 이 기능은 이러한 경로를 관리형 샌드박스 디스커버리, 명시적 하네스별 바인딩, 가용성 교집합, 두 컴포저 모두, 그리고 영구적인 구성 수명과 조합합니다. 원래의 두 커뮤니티 PR에서 변경이나 추가 병합을 필요로 하지 않습니다.

## 검증

자동화된 테스트 범위에는 구성 검증, 전송 호환성, 소유자/워크스페이스 격리, 두 가지 생성 형태(both create shapes), 쓰기 전 오래된 리비전 거부, 모델 전환 거부/재설정, 자식/포크, 영속성/재오픈, 러너-프로필 불일치 및 UI 새로 고침/오류 동작이 포함됩니다. 유지 관리되는 선택적(opt-in) Kubernetes e2e 테스트는 두 개의 합성 게이트웨이에 대해 실제 네이티브 하네스를 사용합니다: `tests/e2e/integrations/deploy/kubernetes/test_inference_profiles.py`.

구성된 OSS 배포에서 검증하려면:

1. Pod Secret에 추론 키를 넣고 서버 환경에 카탈로그 키를 넣습니다. 실제 엔드포인트/모델 ID로 위 YAML을 추가한 다음 서버를 재시작합니다. 일치하는 서버 및 샌드박스 이미지 버전을 사용하십시오.
2. New Session에서 Kubernetes 또는 Agent Sandbox를 선택합니다. 구성된 각 하네스를 선택하고 프로바이더 레이블과 짧은 모델 목록을 확인합니다. 선택지를 보는 것만으로는 Pod가 생성되지 않아야 합니다.
3. 기본값이 아닌 모델을 선택하고 세션을 시작합니다. 짧은 프롬프트를 보내고, 게이트웨이의 요청 로그를 검사하여 정확한 프로바이더와 모델을 확인합니다. 세션 컴포저에서 허용된 다른 모델로 전환하고 반복합니다.
4. 한 하네스의 프로바이더/기본값/목록을 변경하고 서버를 재시작합니다. 이전 세션은 기존 선택을 유지해야 하며, 새 세션은 편집된 목록을 사용해야 합니다. 이전 샌드박스를 중지/절전 해제하거나 교체하고 원래 경로가 유지되는지 확인합니다.
5. 디스커버리가 활성화된 상태에서 게이트웨이 인벤토리에서 허용된 모델을 제거하거나 접근 권한을 해지합니다. 컴포저는 가용성 오류를 표시해야 하며, 새 프롬프트를 보내면 재라우팅 없이 실패해야 합니다.

합성 게이트웨이는 라우팅 및 수명 주기 동작을 검증합니다. 이 PR에 대한 추가 라이브 검증은 세 가지 카탈로그 모드 전반에 걸쳐 Agent Sandbox 랩에서 Claude native용 Unity OAuth와 Pi 및 OpenCode용 OpenRouter를 사용했습니다. 운영자의 배포 환경에서는 고객별 Bifrost 권한과 임의의 ACP CLI 인증을 검증하십시오.
