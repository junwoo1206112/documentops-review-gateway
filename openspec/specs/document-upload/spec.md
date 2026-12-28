# document-upload Specification

## Purpose

합성 텍스트 문서 업로드에서 파일 크기 한도와 HTTP 요청 본문 한도를 분리해, 한도 이내 파일이 멀티파트 오버헤드 때문에 거부되지 않으면서 과대 요청은 조기에 차단되게 한다.

## Requirements

### Requirement: File size limit applies to file bytes

시스템은 설정된 최대 업로드 크기를 파일의 실제 바이트 수에 적용해야 하며(SHALL), 멀티파트 헤더·경계 등 요청 본문 오버헤드 때문에 한도 이내의 파일을 거부해서는 안 된다(MUST NOT). 요청 본문 자체는 최대 업로드 크기에 유한한 오버헤드 여유를 더한 상한을 넘을 수 없다(MUST).

#### Scenario: File at the limit is accepted

- **WHEN** 최대 업로드 크기와 정확히 같은 바이트 수의 유효한 `.txt` 파일을 업로드하면
- **THEN** 시스템은 413 없이 문서를 접수하고 검증 결과를 반환한다.

#### Scenario: File over the limit is rejected

- **WHEN** 최대 업로드 크기보다 1바이트 이상 큰 파일을 업로드하면
- **THEN** 시스템은 413 `E_BODY_TOO_LARGE`로 거부하고 문서를 저장하지 않는다.

#### Scenario: Oversized request body is rejected early

- **WHEN** 요청 본문이 최대 업로드 크기와 오버헤드 여유를 합친 상한을 넘으면
- **THEN** 시스템은 본문을 끝까지 읽지 않고 413 `E_BODY_TOO_LARGE`를 반환한다.
