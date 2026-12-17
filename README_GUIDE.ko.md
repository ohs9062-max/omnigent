# Omnigent 한글 안내서 (`README_GUIDE.ko.md`)

이 문서는 **Omnigent**의 사용법, 전체 아키텍처, 핵심 기능, 설정, 진단·복구 및 하네스 확장 방법을 빠르게 파악하고 필요한 한글 기술 문서(`.ko.md`)로 바로 이동할 수 있도록 정리한 종합 인덱스입니다.

> **참고:** 영문 원본 문서(`.md`)는 모두 수정 없이 보존되어 있으며, 번역본은 동일 경로에 `.ko.md` 형식으로 배치되어 있습니다.

---

## 1. Omnigent 시작 및 사용 방법

Omnigent는 Claude Code, Codex, Cursor, OpenCode, Goose, Antigravity, GitHub Copilot, Devin, Kiro, Pi 및 커스텀 YAML 에이전트를 하나의 공통 오케스트레이션 계층으로 통합하는 오픈소스 **메타 하네스(meta-harness)**입니다.

### 설치

```bash
# 권장 부트스트랩 설치 (Python 3.12+ / uv / git 기반)
curl -fsSL https://raw.githubusercontent.com/omnigent-ai/omnigent/main/scripts/install_oss.sh | sh

# 수동 설치 (uv 또는 pip)
uv tool install omnigent
# 예: 선택적 엑스트라 포함
uv tool install "omnigent[databricks,modal]"
```

### 기본 실행 및 주요 CLI 명령

```bash
omnigent                        # 대화형 시작 (모델 선택 + 터미널 세션 + 로컬 웹 UI http://localhost:6767)
omnigent claude                 # 네이티브 Claude Code 하네스 래퍼 실행
omnigent codex                  # 네이티브 Codex 하네스 래퍼 실행
omnigent run path/to/agent.yaml -p "요청 내용"  # 커스텀 agent.yaml 에이전트 실행
omnigent server                 # Omnigent 서버 실행
omni upgrade                    # 설치 방식 자동 감지 후 로컬 서버 드레인 및 업그레이드
omni upgrade --check            # 새 릴리스 여부 확인
omnigent uninstall              # CLI/프로필 정리 미리 보기 (--yes, --purge 옵션 지원)
```

### 개발 환경 부트스트랩 (소스 체크아웃 기준)

```bash
just ensure                     # 필수 도구 및 pre-commit 훅 설치
just dev                        # 로컬 개발 서버 + 호스트 + UI 기동
just lint                       # 스테이징된 파일 기준 pre-commit 린트/포맷 검사
```

자세한 설치·실행·CLI 규약은 [README.ko.md](README.ko.md), [designs/CLI_CONTRACT.ko.md](designs/CLI_CONTRACT.ko.md), [docs/omni-upgrade-design.ko.md](docs/omni-upgrade-design.ko.md)를 참고하세요.

---

## 2. 핵심 디렉터리별 역할

### 저장소 최상위 디렉터리

| 디렉터리 | 역할 |
|---|---|
| `omnigent/` | 핵심 Python 패키지 (런타임, 서버, 호스트, 러너, 하네스, 정책, LLM 클라이언트, 스펙, 확장) |
| `docs/` | 사용자·운영자·개발자용 기술 명세, 정책, 세션, 진단·복구, 확장 가이드 |
| `designs/` | 아키텍처 설계 문서, 기능 플래그, 관측성, CLI 계약, 하네스 플러그인·레지스트리 제안서 |
| `feature-map/` | 사용자 관점의 핵심 기능 동작 지도 (세션 오케스트레이션 등) |
| `tests/` | 단위·통합·E2E·복원력 테스트 및 하네스 적합성 벤치마크(`tests/harness_bench/`) |
| `examples/` | 에이전트(`agent.yaml`), 스킬, 확장, MCP 레지스트리 등 참고 예제 |
| `scripts/` / `dev/` | 설치·업그레이드·개발 보조 스크립트 및 개발자 도구 |
| `deploy/` / `web/` / `sdks/` | 원격 배포 매니페스트, 웹/모바일/Electron 클라이언트, SDK (핵심 하네스 번역 범위 외) |

### `omnigent/` 내부 핵심 모듈

| 모듈 경로 | 역할 | 관련 한글 문서 |
|---|---|---|
| `omnigent/spec/` | 이식 가능한 에이전트 이미지·`agent.yaml` 스펙 정의 | [omnigent/spec/AGENTSPEC.ko.md](omnigent/spec/AGENTSPEC.ko.md), [docs/AGENT_YAML_SPEC.ko.md](docs/AGENT_YAML_SPEC.ko.md) |
| `omnigent/runtime/` | 에이전트 추론 루프, 도구 호출, 스킬 실행 엔진 라이브러리 | [README.ko.md](README.ko.md), [AGENTS.ko.md](AGENTS.ko.md) |
| `omnigent/harnesses/` | 네이티브·SDK·서브프로세스 하네스 어댑터 및 브리지 구현 | [designs/harness-plugin-interface.ko.md](designs/harness-plugin-interface.ko.md), [designs/harness-modular-registry-proposal.ko.md](designs/harness-modular-registry-proposal.ko.md) |
| `omnigent/llms/` | OpenAI Responses API 기반 멀티 프로바이더 LLM 클라이언트 SDK | [omnigent/llms/LLMCLIENT.ko.md](omnigent/llms/LLMCLIENT.ko.md) |
| `omnigent/policies/` | 도구 승인·비용 제한·접근 통제를 담당하는 정책 엔진 | [docs/POLICIES.ko.md](docs/POLICIES.ko.md) |
| `omnigent/server/` | 다중 세션·대화·아티팩트·API를 제공하는 HTTP/WS/SSE 서버 | [omnigent/server/DBSPEC.ko.md](omnigent/server/DBSPEC.ko.md), [docs/EVENT_LOOP_BEST_PRACTICES.ko.md](docs/EVENT_LOOP_BEST_PRACTICES.ko.md) |
| `omnigent/host/` & `omnigent/runner/` | 로컬/원격 실행 호스트, 데몬 수명 주기, 러너 릴레이 및 복구 | [docs/runner-recovery-measurement.ko.md](docs/runner-recovery-measurement.ko.md), [docs/DATA_DIR_LAYOUT.ko.md](docs/DATA_DIR_LAYOUT.ko.md) |
| `omnigent/stores/` & `omnigent/db/` | 영속 저장소, SQLite/OLTP DB 세션 및 마이그레이션 | [omnigent/server/DBSPEC.ko.md](omnigent/server/DBSPEC.ko.md) |
| `omnigent/telemetry/` | 구조화 로깅, 메트릭, 트레이스 전파 및 관측성 | [designs/OBSERVABILITY.ko.md](designs/OBSERVABILITY.ko.md) |
| `omnigent/extensions/` | `omnigent.extensions` Python entry-point 기반 확장 로더 | [docs/extending/extensions.ko.md](docs/extending/extensions.ko.md), [docs/extending/extension_manifest.ko.md](docs/extending/extension_manifest.ko.md) |

---

## 3. 주요 설정 파일 위치

### 런타임 및 사용자 설정 (기본 루트: `~/.omnigent`, 환경변수 `OMNIGENT_DATA_DIR`로 변경 가능)

| 파일 / 경로 | 용도 |
|---|---|
| `~/.omnigent/config.yaml` | 사용자 수준 설정(하네스 인증 참조, 환경 설정). `OMNIGENT_CONFIG_HOME`으로 위치 재정의 가능 |
| `~/.omnigent/chat.db` | 메인 SQLite 런타임 데이터베이스 (대화, 세션, 메시지; 로컬 개발 시 공유 기본값) |
| `~/.omnigent/auth_tokens.json` | 서버 URL별 OIDC/세션 인증 토큰 저장소 |
| `~/.omnigent/logs/` | 역할별 프로세스 로그 (`cli/`, `host/`, `runner/`, `server/`) |
| `~/.omnigent/artifacts/`, `attachments/` | 저장된 아티팩트 및 네이티브 하네스 첨부 파일 캐시 |
| `~/.omnigent/agents/` | 사용자 수준 전역 에이전트 디렉터리 |
| `~/.omnigent/claude-native/`, `codex-native/`, `opencode-native/`, `pi-native/`, `antigravity-native/` | 네이티브 TUI 하네스 재개 상태 (`launch.json` 등) |

상세 경로 및 예외 사항은 [docs/DATA_DIR_LAYOUT.ko.md](docs/DATA_DIR_LAYOUT.ko.md)를 참고하세요.

### 에이전트·정책·기능 플래그 및 프로젝트 설정

| 설정 대상 | 위치 / 제어 방식 | 관련 한글 문서 |
|---|---|---|
| 에이전트 정의 | `agent.yaml` (에이전트 디렉터리 루트) + 선택적 `AGENTS.md`, `skills/` | [docs/AGENT_YAML_SPEC.ko.md](docs/AGENT_YAML_SPEC.ko.md), [omnigent/spec/AGENTSPEC.ko.md](omnigent/spec/AGENTSPEC.ko.md) |
| 실행 정책 | 서버/에이전트/세션 정책 YAML 및 정책 API | [docs/POLICIES.ko.md](docs/POLICIES.ko.md) |
| 기능 활성화·비활성화 | 서버 환경변수 `OMNIGENT_FEATURES` (예: `-workflows`로 비활성화) | [designs/FEATURE_FLAGS.ko.md](designs/FEATURE_FLAGS.ko.md) |
| 진단 로그 활성화 | 환경변수 `OMNIGENT_HARNESS_STDERR_ENABLED=1` | [docs/harness-diagnostics.ko.md](docs/harness-diagnostics.ko.md) |
| 모델·프로바이더 구성 | 운영자 프로바이더/모델 바인딩 및 `agent.yaml` 모델 필드 | [designs/MANAGED_SANDBOX_MODEL_SELECTION.ko.md](designs/MANAGED_SANDBOX_MODEL_SELECTION.ko.md), [omnigent/llms/LLMCLIENT.ko.md](omnigent/llms/LLMCLIENT.ko.md) |
| 저장소 개발·빌드 설정 | `pyproject.toml`, `justfile`, `.pre-commit-config.yaml`, `AGENTS.md` | [AGENTS.ko.md](AGENTS.ko.md), [CONTRIBUTING.ko.md](CONTRIBUTING.ko.md) |

---

## 4. 기능 추가 및 확장에 필요한 문서

목적에 따라 아래 문서를 바로 열람하세요.

- **새 하네스 플러그인·어댑터 개발 / 하네스 레지스트리 구조 이해**
  - [designs/harness-plugin-interface.ko.md](designs/harness-plugin-interface.ko.md) — 외부/플러그인 하네스가 구현해야 하는 인터페이스 계약
  - [designs/harness-modular-registry-proposal.ko.md](designs/harness-modular-registry-proposal.ko.md) — 모듈형 하네스 레지스트리 아키텍처 제안 및 진행 상태
  - [designs/harness-capabilities-bench-seam.ko.md](designs/harness-capabilities-bench-seam.ko.md) — 하네스 기능(capability) 모델과 벤치마크 경계
- **하네스 적합성 검증 및 평가 벤치마크 실행·확장**
  - [docs/harness-bench-design.ko.md](docs/harness-bench-design.ko.md) — 하네스 적합성 벤치마크 설계 및 드리프트 탐지
  - [tests/harness_bench/README.ko.md](tests/harness_bench/README.ko.md) — 벤치마크 실행 방법, 프로브 추가 및 판정 체계
- **커스텀 에이전트(`agent.yaml`) 및 모델 프로바이더 확장**
  - [docs/AGENT_YAML_SPEC.ko.md](docs/AGENT_YAML_SPEC.ko.md) — `agent.yaml` 전체 스키마 및 설정 옵션
  - [omnigent/spec/AGENTSPEC.ko.md](omnigent/spec/AGENTSPEC.ko.md) — 이식 가능한 에이전트 이미지 명세
  - [omnigent/llms/LLMCLIENT.ko.md](omnigent/llms/LLMCLIENT.ko.md) — LLM 프로바이더 어댑터 구조
- **Omnigent 확장 패키지(`omnigent.extensions`) 제작**
  - [docs/extending/extensions.ko.md](docs/extending/extensions.ko.md) — 확장 아키텍처 개요
  - [docs/extending/extension_manifest.ko.md](docs/extending/extension_manifest.ko.md) — Python entry-point 매니페스트 작성법
- **새 기능에 기능 플래그, 정책, 테스트, 관측성 추가**
  - [designs/FEATURE_FLAGS.ko.md](designs/FEATURE_FLAGS.ko.md) — 안전한 롤아웃/롤백과 기능 게이트 규칙
  - [docs/POLICIES.ko.md](docs/POLICIES.ko.md) — 정책 규칙 및 승인 통제 통합
  - [designs/OBSERVABILITY.ko.md](designs/OBSERVABILITY.ko.md) — 트레이스·메트릭·로그 계측
  - [AGENTS.ko.md](AGENTS.ko.md), [CONTRIBUTING.ko.md](CONTRIBUTING.ko.md), [tests/README.ko.md](tests/README.ko.md) — 코드 규칙, 테스트 배치 및 PR 워크플로

---

## 5. 권장 문서 열람 순서

처음 Omnigent를 접하고 하네스 개발·유지보수로 넘어가려는 경우 다음 순서로 읽는 것을 권장합니다.

1. **개요 및 실행 이해**
   1. [README.ko.md](README.ko.md)
   2. [designs/CLI_CONTRACT.ko.md](designs/CLI_CONTRACT.ko.md)
   3. [docs/DATA_DIR_LAYOUT.ko.md](docs/DATA_DIR_LAYOUT.ko.md)
2. **에이전트 설정·모델·실행 통제**
   4. [docs/AGENT_YAML_SPEC.ko.md](docs/AGENT_YAML_SPEC.ko.md)
   5. [omnigent/spec/AGENTSPEC.ko.md](omnigent/spec/AGENTSPEC.ko.md)
   6. [omnigent/llms/LLMCLIENT.ko.md](omnigent/llms/LLMCLIENT.ko.md)
   7. [docs/POLICIES.ko.md](docs/POLICIES.ko.md)
   8. [docs/QUEUE_STEER_DESIGN.ko.md](docs/QUEUE_STEER_DESIGN.ko.md)
3. **오케스트레이션·세션·상태·컨텍스트 관리**
   9. [feature-map/session-orchestration.ko.md](feature-map/session-orchestration.ko.md)
   10. [docs/session-messaging-tool-boundary.ko.md](docs/session-messaging-tool-boundary.ko.md)
   11. [docs/session-journal.ko.md](docs/session-journal.ko.md)
   12. [docs/MEMORY.ko.md](docs/MEMORY.ko.md)
   13. [docs/session-compaction.ko.md](docs/session-compaction.ko.md)
   14. [omnigent/server/DBSPEC.ko.md](omnigent/server/DBSPEC.ko.md)
4. **운영·관측·오류 감지 및 복구**
   15. [designs/FEATURE_FLAGS.ko.md](designs/FEATURE_FLAGS.ko.md)
   16. [designs/OBSERVABILITY.ko.md](designs/OBSERVABILITY.ko.md)
   17. [docs/harness-diagnostics.ko.md](docs/harness-diagnostics.ko.md)
   18. [docs/runner-recovery-measurement.ko.md](docs/runner-recovery-measurement.ko.md)
   19. [docs/network-resilience.ko.md](docs/network-resilience.ko.md)
5. **하네스 확장·평가·개발 기여**
   20. [designs/harness-plugin-interface.ko.md](designs/harness-plugin-interface.ko.md)
   21. [designs/harness-modular-registry-proposal.ko.md](designs/harness-modular-registry-proposal.ko.md)
   22. [designs/harness-capabilities-bench-seam.ko.md](designs/harness-capabilities-bench-seam.ko.md)
   23. [docs/harness-bench-design.ko.md](docs/harness-bench-design.ko.md) & [tests/harness_bench/README.ko.md](tests/harness_bench/README.ko.md)
   24. [AGENTS.ko.md](AGENTS.ko.md), [CONTRIBUTING.ko.md](CONTRIBUTING.ko.md), [docs/EVENT_LOOP_BEST_PRACTICES.ko.md](docs/EVENT_LOOP_BEST_PRACTICES.ko.md), [tests/README.ko.md](tests/README.ko.md)

---

## 6. 전체 한글 번역 문서 링크 (총 32편)

### 설치, 실행, CLI 사용법 및 런타임 경로
- [README.ko.md](README.ko.md) — Omnigent 프로젝트 전체 개요, 설치, 빠른 시작, 주요 기능
- [designs/CLI_CONTRACT.ko.md](designs/CLI_CONTRACT.ko.md) — CLI 인터페이스 계약, 명령 동작 및 종료 코드 규칙
- [docs/DATA_DIR_LAYOUT.ko.md](docs/DATA_DIR_LAYOUT.ko.md) — `~/.omnigent` 런타임 데이터 디렉터리 및 파일 레이아웃
- [docs/omni-upgrade-design.ko.md](docs/omni-upgrade-design.ko.md) — `omni upgrade` 자가 업그레이드 CLI 설계

### 개발 규칙 및 테스트
- [AGENTS.ko.md](AGENTS.ko.md) — AI 에이전트·개발자 작업 지침, 테스트·기능 플래그·커밋·PR 규칙 (`CLAUDE.md`는 `AGENTS.md` 심볼릭 링크)
- [CONTRIBUTING.ko.md](CONTRIBUTING.ko.md) — 개발 환경 설정, 기여 절차, 린트·테스트·릴리스 워크플로
- [docs/EVENT_LOOP_BEST_PRACTICES.ko.md](docs/EVENT_LOOP_BEST_PRACTICES.ko.md) — asyncio 서버 이벤트 루프 비차단 개발 원칙
- [tests/README.ko.md](tests/README.ko.md) — 테스트 디렉터리 배치 및 픽스처 상속 가이드

### 전체 아키텍처 및 모듈 구조
- [omnigent/spec/AGENTSPEC.ko.md](omnigent/spec/AGENTSPEC.ko.md) — 이식 가능한 에이전트 이미지(Agent Image) 명세
- [omnigent/llms/LLMCLIENT.ko.md](omnigent/llms/LLMCLIENT.ko.md) — Responses API 기반 멀티 프로바이더 LLM 클라이언트 설계
- [omnigent/server/DBSPEC.ko.md](omnigent/server/DBSPEC.ko.md) — 서버 데이터베이스 핵심 테이블 스키마 설계

### 에이전트 설정 및 모델 선택
- [docs/AGENT_YAML_SPEC.ko.md](docs/AGENT_YAML_SPEC.ko.md) — `agent.yaml` 전체 명세 (모델, 도구, 스킬, 서브에이전트, 샌드박스, 정책)
- [designs/MANAGED_SANDBOX_MODEL_SELECTION.ko.md](designs/MANAGED_SANDBOX_MODEL_SELECTION.ko.md) — 관리형 샌드박스 프로바이더·모델 선택 구성 설계

### 코디네이터와 워커 관리
- [feature-map/session-orchestration.ko.md](feature-map/session-orchestration.ko.md) — 세션 오케스트레이션 (부모-자식 작업 위임, 형제 워커 세션 관리)
- [docs/session-messaging-tool-boundary.ko.md](docs/session-messaging-tool-boundary.ko.md) — 자식 작업 전달(`sys_session_send`)과 피어 메시징(`sys_session_message`) 도구 경계 결정

### 정책 엔진 및 실행 통제
- [docs/POLICIES.ko.md](docs/POLICIES.ko.md) — 정책 엔진, 내장 정책, 승인 규칙, 첨부 파일 제어 및 관리자 API
- [docs/QUEUE_STEER_DESIGN.ko.md](docs/QUEUE_STEER_DESIGN.ko.md) — 실행 중 메시지 큐잉 및 스티어링(steering) 제어 설계

### 세션, 상태, 이벤트 및 컨텍스트·비용 관리
- [docs/session-journal.ko.md](docs/session-journal.ko.md) — 세션 저널 및 워크플로 상태·이벤트 관리
- [docs/MEMORY.ko.md](docs/MEMORY.ko.md) — 세션·하네스·모델 간 장기 메모리 구조 및 백엔드
- [docs/session-compaction.ko.md](docs/session-compaction.ko.md) — 세션 컨텍스트 압축(compaction) 및 가져온 히스토리 처리
- [designs/OBSERVABILITY.ko.md](designs/OBSERVABILITY.ko.md) — 관측성 설계 (트레이스 전파, 메트릭, 구조화 로그, 토큰·지연 추적)

### 오류 감지 및 복구
- [docs/harness-diagnostics.ko.md](docs/harness-diagnostics.ko.md) — 네이티브 하네스 진단, stderr 내보내기 및 오류 추적
- [docs/runner-recovery-measurement.ko.md](docs/runner-recovery-measurement.ko.md) — 러너/릴레이 복구 계약 및 KPI 측정 운영 가이드
- [docs/network-resilience.ko.md](docs/network-resilience.ko.md) — 네트워크 단절 감지 및 복구 시나리오 매트릭스

### 기능 활성화·비활성화
- [designs/FEATURE_FLAGS.ko.md](designs/FEATURE_FLAGS.ko.md) — 릴리스 기능 플래그(`OMNIGENT_FEATURES`) 카탈로그 및 운영 원칙

### 기능 확장, 플러그인 및 하네스 평가
- [designs/harness-plugin-interface.ko.md](designs/harness-plugin-interface.ko.md) — 하네스 플러그인 인터페이스 명세
- [designs/harness-modular-registry-proposal.ko.md](designs/harness-modular-registry-proposal.ko.md) — 하네스 모듈형 레지스트리 아키텍처 제안
- [designs/harness-capabilities-bench-seam.ko.md](designs/harness-capabilities-bench-seam.ko.md) — 하네스 기능 모델과 벤치마크 경계 설계
- [docs/harness-bench-design.ko.md](docs/harness-bench-design.ko.md) — 하네스 적합성 테스트 벤치 설계
- [tests/harness_bench/README.ko.md](tests/harness_bench/README.ko.md) — 하네스 테스트 벤치 실행 및 프로브 확장 가이드
- [docs/extending/extensions.ko.md](docs/extending/extensions.ko.md) — Omnigent 확장(Extensions) 개요
- [docs/extending/extension_manifest.ko.md](docs/extending/extension_manifest.ko.md) — 확장 매니페스트 및 엔트리포인트 등록 규격

### 참고: 저장소에 이미 한글로 작성된 기존 문서 (번역 제외)
- [design/analysis/harness-engine.md](design/analysis/harness-engine.md) — Omnigent 엔진과 의존성 분석
- [design/analysis/harness-contracts.md](design/analysis/harness-contracts.md) — 기존 계약 추적표
- [design/analysis/harness-legacy.md](design/analysis/harness-legacy.md) — 기존 Team Harness 기능 및 실행 감사
- [design/analysis/harness재정의.md](design/analysis/harness재정의.md) / [design/analysis/요구사항.md](design/analysis/요구사항.md) — 하네스 재정의 및 요구사항 문서
