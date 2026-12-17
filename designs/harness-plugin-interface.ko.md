# 하네스 플러그인 인터페이스

이제 Omnigent는 Python 엔트리포인트(entry points)를 통해 선택적 하네스 지원을 탐색합니다. 코어 `omnigent`는 빌트인 하네스 기여분(contribution)을 제공합니다. 예를 들어 `omnigent-kimi`와 같은 별도 패키지는 해당 하네스를 기본 설치에 추가하지 않고도 하네스 ID, 별칭(aliases), 러너 모듈, 설치 메타데이터, 모델 환경 배관, 선택기(picker) 레이블을 추가할 수 있습니다.

목표는 다음과 같습니다:

- `pip install omnigent`는 코어 하네스만 제공합니다.
- `pip install omnigent-kimi`는 동일한 `omni` CLI 및 서버 프로세스에 Kimi 지원을 추가합니다.
- 코어는 여전히 알려진 선택적 하네스 ID에 대해 대상 지정 오류 메시지를 생성할 수 있습니다: `omnigent-kimi`를 설치하십시오.

## 패키지 계약

선택적 하네스 패키지는 `omnigent.community.harness` 그룹에 엔트리포인트를 선언합니다. 커뮤니티 하네스 구현 모듈 또한 `omnigent.community.harness.*` 네임스페이스 아래에 위치해야 합니다. 코어는 플랫 패키지를 등록하거나 빌트인 하네스 이름을 덮어쓰려는 플러그인을 거부합니다.

```toml
[project]
name = "omnigent-foo"
dependencies = [
  "omnigent==0.3.0.dev0",
]

[project.entry-points."omnigent.community.harness"]
foo = "omnigent.community.harness.foo.plugin:get_contribution"
```

로컬 형제 체크아웃(sibling checkouts)의 경우, 패키지 의존성은 일반 상태로 유지하고 uv가 로컬 코어 체크아웃을 가리키도록 하십시오:

```toml
[tool.uv.sources]
omnigent = { path = "../omnigent-oss-2", editable = true }
```

플러그인이 코어 저장소 내부에 있다면 상대 경로가 저장소 루트를 다시 가리켜야 합니다. 형제 저장소로 이동하면 경로를 업데이트하십시오. 잘못된 경로가 바로 uv가 `omnigent @ file:///Users/<user>` 빌드를 시도하게 되는 원인입니다.

## 레지스트리 타입

공개 인터페이스는 `omnigent.harness_plugins`에 있습니다:

```python
from omnigent.harness_plugins import HarnessContribution
from omnigent.harness_install_spec import HarnessInstallSpec
```

`HarnessInstallSpec`은 엔트리포인트 탐색 중에 플러그인이 임포트되더라도 provider/onboarding 스택을 끌어들이고 임포트 순환(import cycles)을 만들지 않도록 의도적으로 `omnigent.onboarding` 외부에 위치합니다.

### `HarnessContribution`

각 플러그인은 `HarnessContribution`을 반환하는 `get_contribution()` 함수를 내보냅니다.

```python
def get_contribution() -> HarnessContribution:
    return HarnessContribution(
        name="omnigent-foo",
        valid_harnesses=frozenset({"foo"}),
        harness_modules={
            "foo": "omnigent.community.harness.foo.inner.foo_harness",
        },
        aliases={
            "foo-code": "foo",
        },
        install_specs={
            "foo": HarnessInstallSpec(
                "Foo",
                "foo",
                package=None,
                install_hint="curl -fsSL https://foo.example/install.sh | bash",
                login_args=("login",),
                logout_args=("logout",),
            ),
        },
        harness_install_keys={
            "foo": "foo",
            "foo-code": "foo",
        },
        missing_install_package={
            "foo": "omnigent-foo",
            "foo-code": "omnigent-foo",
        },
        harness_labels={"foo": "Foo"},
    )
```

## 필드 의미

`valid_harnesses`
: 플러그인이 설치된 후 스펙 검증에서 수락되는 정본(canonical) 하네스 ID들.

`harness_modules`
: 각 정본 하네스 ID를 하네스 앱을 생성하는 서브프로세스 모듈에 매핑합니다. `omnigent.runtime.harnesses`가 이를 `_HARNESS_MODULES`에 병합합니다.

`aliases`
: `omnigent.harness_aliases`에 의해 정본화되는 사용자 대면 표기법(예: `foo-code -> foo`).

`install_specs`
: 설치 키로 색인된 플러그인 제공 CLI 설치/인증 메타데이터. `omnigent.harness_install_spec`의 `HarnessInstallSpec`을 사용하십시오.

`harness_install_keys`
: 하네스 ID 및 별칭을 `install_specs` 키에 매핑합니다. 준비 상태(readiness) 및 사전 점검(preflight)은 이를 사용해 하네스에 어떤 CLI 바이너리가 필요한지 결정합니다.

`model_env_keys`
: 하네스 ID를 모델 오버라이드 배관을 위해 런처/스펙 생성에서 사용하는 환경 변수 이름에 매핑합니다.

`spawn_env_builders`
: 헤드리스(headless) 하네스 ID를 호출 가능한 임포트 경로에 매핑합니다. 러너는 에이전트 스펙으로부터 프로세스 생성별(per-spawn) 환경 변수를 구성하기 위해 이를 호출합니다.

`missing_install_package`
: 알려진 선택적 하네스 표기법을 이를 제공하는 패키지에 매핑합니다. 코어는 플러그인이 설치되지 않았을 때도 이를 사용하여 검증 및 프로세스 관리자 오류에서 `pip install omnigent-foo`라고 안내할 수 있습니다.

`harness_labels`
: 정본 하네스 ID를 `GET /v1/harnesses`가 반환하고 웹 선택기(picker) 표면에 병합되는 표시 레이블에 매핑합니다.

## 런타임 흐름

1. Python이 `omnigent.community.harness`에 설치된 엔트리포인트를 로드합니다.
2. `omnigent.harness_plugins.plugin_state()`가 빌트인 기여분과 각 플러그인 기여분을 병합합니다.
3. 스펙 검증은 `accepted_harnesses()`를 확인하고, 알려진 선택적 하네스 힌트를 위해 `missing_install_package()`를 사용합니다.
4. `omnigent.runtime.harnesses`가 `harness_modules()`를 등록합니다.
5. 러너 실행 경로는 기여된 헤드리스 하네스에 대해 `spawn_env_builders()`를 참조합니다.
6. 호스트 준비 상태 점검은 `harness_install_keys()`와 `install_specs()`를 사용하여 CLI 기반 기여 하네스를 해당 바이너리 유무로 게이팅합니다.
7. 서버는 `harness_catalog()`로부터 `GET /v1/harnesses`를 노출합니다.
8. 웹 UI는 `/v1/harnesses`를 하네스 선택기 표면에 병합합니다.

## 최소 헤드리스 하네스 체크리스트

비네이티브(non-native) 하네스의 경우:

- 별도 패키지(예: `omnigent-foo`)를 생성합니다.
- `omnigent.community.harness` 엔트리포인트를 추가합니다.
- `get_contribution()`을 구현합니다.
- `valid_harnesses`, `harness_modules`, `aliases`를 채웁니다.
- 하네스에 CLI가 필요하면 `install_specs`와 `harness_install_keys`를 추가합니다.
- 하네스에 스펙 기반 환경 변수가 필요하면 `spawn_env_builders`를 추가합니다.
- 플러그인 설치 전에 하네스 ID가 대상 지정 설치 힌트를 생성해야 한다면 코어에 `missing_install_package` 항목을 추가합니다.
- 하네스 구현 모듈을 플러그인 패키지로 이동합니다.
- 빌트인 기여분에서 해당 하네스 ID와 모듈을 제거합니다.

## 네이티브 TUI 하네스

이 인터페이스에서는 아직 커뮤니티 네이티브 터미널 하네스가 지원되지 않습니다. 코어 네이티브 하네스는 여전히 내부 레지스트리 메타데이터를 사용하지만, 러너, 채팅 재개(chat-resume), CLI 명령, 중단/중지(interrupt/stop), 빌트인 에이전트 시딩 경로는 플러그형이 아닙니다. `native_harnesses` 또는 `native_agents`를 설정하는 커뮤니티 플러그인은 해당 수명 주기 훅이 종단 간으로 연결될 때까지 로드 시점에 거부됩니다.

## 임포트 규칙

엔트리포인트 로딩은 이른 시점에 발생하며 다른 코어 모듈이 아직 초기화되는 동안 발생할 수 있습니다. 플러그인의 `plugin.py`는 최상위(top-level) 임포트를 가볍게 유지해야 합니다:

- 안전함: `omnigent.harness_plugins`, `omnigent.harness_install_spec`, 상수, 표준 라이브러리(stdlib);
- 위험함: `omnigent.onboarding.*`, `omnigent.cli`, 서버 모듈, 러너 모듈, 또는 `omnigent.harness_aliases`를 임포트하는 모든 것.

무거운 임포트는 이를 필요로 하는 콜러블(callable) 내부에 두십시오. 예를 들어, spawn-env 빌더는 `build_spawn_env()` 내부에서 provider/runtime 헬퍼를 임포트할 수 있지만, `get_contribution()`은 onboarding을 필요로 해서는 안 됩니다.

## 로컬 데모 명령

형제 체크아웃 데모:

```bash
cd /path/to/omnigent-oss-2
uv pip install -e .
uv pip install -e ../omnigent-foo

uv run python -c "from omnigent.harness_plugins import valid_harnesses; print('foo' in valid_harnesses())"
uv run python -c "from omnigent.runtime.harnesses import _HARNESS_MODULES; print(_HARNESS_MODULES['foo'])"
```

플러그인 의존성이 여전히 배포된 `omnigent` 또는 잘못된 로컬 `omnigent`를 가리킨다면, 플러그인 `pyproject.toml`에서 형제 소스 오버라이드를 사용하십시오:

```toml
[tool.uv.sources]
omnigent = { path = "../omnigent-oss-2", editable = true }
```

배포용 패키지의 경우 로컬 소스 오버라이드를 제거하고 호환되는 버전으로 두 배포판을 모두 게시하십시오.

## 분리된 각 하네스에 추가해야 할 테스트

- 코어 레지스트리는 기본적으로 선택적 하네스를 제외합니다.
- 코어 검증/오류 메시지는 선택적 패키지를 제안합니다.
- 엔트리포인트를 설치하거나 모의(fake)로 등록하면 `valid_harnesses`, 별칭, 설치 스펙, 하네스 모듈이 추가됩니다.
- 준비 상태/설정 테스트는 개발 환경에 선택적 패키지가 설치되어 있을 때 엔트리포인트 탐색을 스텁(stub) 처리하여 코어 전용 동작을 격리합니다.
- 두 개의 커뮤니티 플러그인이 동일한 하네스 표기법, 별칭 또는 설치 키를 주장할 수 없습니다.
