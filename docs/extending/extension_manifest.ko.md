# 확장 매니페스트(Extension manifest)

확장은 `omnigent.extensions` Python 엔트리 포인트 그룹 아래에 경량 팩토리(factory)를 등록합니다:

```toml
[project.entry-points."omnigent.extensions"]
review = "acme_review.plugin:get_manifest"
```

팩토리는 `omnigent.extensions`의 불변(immutable) 값을 반환하며, 런타임 또는 UI 구현 모듈을 임포트(import)해서는 안 됩니다.

```python
from omnigent.extensions import (
    EXTENSION_API_VERSION,
    ExtensionEntrypoints,
    ExtensionManifest,
    ExtensionPermission,
    PageContribution,
    PrimaryNavigationContribution,
)


def get_manifest() -> ExtensionManifest:
    return ExtensionManifest(
        id="acme.review",
        display_name="Acme Review",
        distribution="omnigent-acme-review",
        version="1.0.0",
        requires_omnigent=">=0.11,<1",
        extension_api=EXTENSION_API_VERSION,
        entrypoints=ExtensionEntrypoints(
            browser="dist/extension.js",
            browser_css="dist/extension.css",
        ),
        permissions=frozenset({ExtensionPermission.NAVIGATION}),
        pages=(
            PageContribution(
                id="acme.review.dashboard",
                title="Reviews",
                route="reviews",
                view="dashboard",
            ),
        ),
        primary_navigation=(
            PrimaryNavigationContribution(
                id="acme.review.primary-nav",
                label="Reviews",
                page="acme.review.dashboard",
                icon="search",
                order=500,
            ),
        ),
    )
```

## 규칙

- ID는 소문자이며 게시자 접두사(publisher-qualified)를 포함하고 불변이며 전역 충돌 검사를 거칩니다. 기여(contribution) ID는 소유한 확장 ID로 시작합니다.
- 페이지 라우트는 정확히 하나의 안전한 세그먼트만 포함하며 항상 네임스페이스가 지정됩니다.
- 매니페스트의 distribution/version은 설치된 패키지 메타데이터와 일치해야 합니다.
- `requires_omnigent`는 PEP 440 릴리스 라인 범위입니다.
- 브라우저 경로는 엔트리 포인트의 검증된 임포트 패키지 내부의 `dist/extension.js`와 선택적 `dist/extension.css`로 고정됩니다.
- 내장(built-in) 항목은 예약되어 있습니다. 충돌에 연루된 모든 커뮤니티 확장은 결정론적으로 비활성화됩니다.
- 단 하나의 유효하지 않은 필드만 있어도 해당 확장 전체가 거부됩니다. 거부된 확장이 하나 있더라도 다른 확장의 로드는 방해받지 않습니다.

## 호환성

확장 API의 메이저 버전은 Omnigent 패키지 버전과 독립적입니다. V1 변경 사항은 추가적(additive)이므로 작성자는 알 수 없는 카탈로그 필드를 무시해야 합니다. 호환성이 깨지는 변경(breaking change)에는 새로운 확장 API 메이저 버전이 필요합니다. 지원 중단(deprecation) 공지에는 제거가 계획된 Omnigent 릴리스 버전이 명시되며, 명시된 기간 동안 계속 지원됩니다.

확장 패키지는 서버를 시작하지 않고도 자체 집중 테스트(focused tests)에서 동일한 매니페스트 및 번들 검사를 실행할 수 있습니다:

```python
from pathlib import Path
from omnigent.extensions import check_extension_package

check_extension_package(
    get_manifest(),
    project_root=Path(__file__).parents[2],
    package_root=Path(__file__).parent,
)
```

`activation_events`, `when`, 명령(command) 레코드는 V1에서 예약된 메타데이터일 뿐입니다. 이후 API에서 실행 방식이 명시적으로 문서화되기 전까지는 이에 의존하지 마십시오.
