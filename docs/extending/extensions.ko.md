# 확장(Extensions)

Omnigent 확장은 검증된 애플리케이션 메타데이터를 제공하는 운영자 설치형(operator-installed) Python 배포판(distribution)입니다. V1에서는 네임스페이스가 지정된 브라우저 페이지와 기본 사이드바(primary sidebar)의 링크를 지원합니다.

## 신뢰 모델(Trust model)

Python 배포판을 설치하는 것은 전체 코드 신뢰(full-code-trust)가 요구되는 작업입니다. 매니페스트(manifest)가 로드될 때 Python 엔트리 포인트(entry point)가 Omnigent 서버 프로세스 내에서 실행됩니다. 관리자만 확장 패키지를 설치해야 합니다.

브라우저 UI는 별도의 경계(boundary)를 적용받습니다. 불투명 출처(opaque-origin)로 샌드박스 처리된 `iframe` 내에서 실행되며, 상위 React 트리, 쿠키, 인증된 전송 계층(authenticated transport) 또는 네이티브 브리지에 접근할 수 없고, 네트워크 이그레스(egress)도 허용되지 않습니다. 권한이 필요한 작업은 버전 관리되고 권한 검사를 거치는 브라우저 SDK를 사용합니다.

```text
trusted Python package -> validated manifest -> server catalog
                                                |
                                      sandboxed browser page
                                                |
                                      checked MessageChannel API
```

## V1 기여 지점(V1 contribution points)

- `pages`: `/extensions/{extension_id}/{route}` 하위의 단일 세그먼트 라우트입니다.
- `primary_navigation`: Inbox와 Usage 사이의 확장 전용 슬롯에 렌더링되는 링크입니다. `order`는 해당 슬롯 내부에서만 정렬됩니다.

명령 메타데이터, 활성화 이벤트(activation events), `when` 표현식은 검증 및 예약(reserved)만 되며 V1에서는 실행되거나 평가되지 않습니다. 임의의 React 컴포넌트, DOM 선택자, FastAPI 라우터, runner 도구, 사용자 설치형 마켓플레이스 패키지는 지원되지 않습니다.

## 설치 및 진단(Installation and diagnostics)

`omnigent.extensions` 엔트리 포인트를 선언하고, 서버의 Python 환경에 wheel을 설치한 다음 서버를 재시작합니다. V1에서는 설치가 곧 활성화(enablement)를 의미하며, 별도의 활성화 스위치는 없습니다.

```bash
omni extensions list
omni extensions doctor publisher.extension
```

오류가 있는 확장이 있더라도 정상적인 확장이나 서버의 동작이 중단되지는 않습니다. 공개 카탈로그 항목에서는 거부된 확장이 제외됩니다. 관리자는 `doctor` 또는 `/v1/extensions/diagnostics`를 통해 간결한 로드 및 에셋 오류를 확인할 수 있습니다.

![Hello Page 참조 확장](../demo/extensions-hello-page.png)

[Extension manifest](extension_manifest.md), [Browser extensions](browser_extensions.md), [Hello Page 예제](../../examples/extensions/hello-page/README.md)를 참고하십시오.
