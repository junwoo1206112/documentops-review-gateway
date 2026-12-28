## ADDED Requirements

### Requirement: Effective values stay consistent across review views

시스템은 수정된 문서의 목록, 상세 문서 요약, 중복 판정에서 항상 최신 유효 값(거래처·문서번호·총액 등)을 사용해야 한다(SHALL). 수정 전 추출값을 목록이나 중복 판정의 기준으로 사용해서는 안 된다(MUST NOT).

#### Scenario: Corrected vendor appears in document list

- **WHEN** 거래처 수정이 성공하면
- **THEN** `GET /api/documents`의 해당 문서 `vendor`와 목록 화면 표시는 수정된 유효 값을 보여 준다.

#### Scenario: Corrected document number blocks duplicate upload

- **WHEN** 문서번호를 원문 재인용으로 새 유효 번호로 수정한 뒤 같은 번호의 문서가 업로드되면
- **THEN** 나중 문서는 `DUPLICATE_DOCUMENT`로 `HOLD`가 된다.

#### Scenario: Document detail reports effective doc number

- **WHEN** 문서번호 수정이 성공하면
- **THEN** 문서 상세 응답의 `document.doc_no`와 목록의 `doc_no`는 수정된 유효 문서번호를 반환한다.

### Requirement: Stale review writes are rejected

시스템은 문서 revision이 바뀐 뒤 도착한 수정·재검증·판정 쓰기를 409 `E_CONFLICT`로 거부해야 하며(SHALL), 거부된 요청은 수정 이력·이슈·감사 이벤트를 남겨서는 안 된다(MUST NOT). 성공한 쓰기는 문서의 `revision`을 증가시켜야 한다(SHALL).

#### Scenario: Concurrent decisions on the same revision

- **WHEN** 두 판정 요청이 같은 문서 revision을 읽고 동시에 쓰기를 시도하면
- **THEN** 정확히 하나만 성공하고 다른 하나는 409 `E_CONFLICT`를 받는다.

#### Scenario: Stale correction write

- **WHEN** 수정 요청이 처리되는 사이 다른 쓰기가 문서 revision을 올리면
- **THEN** 오래된 수정 요청은 409로 거부되고 수정 이력·이슈·감사 이벤트를 추가하지 않는다.

#### Scenario: Existing database without revision column

- **WHEN** `revision` 컬럼이 없는 기존 SQLite 데이터베이스로 앱을 시작하면
- **THEN** 시스템은 데이터를 보존한 채 `revision` 컬럼을 기본값 0으로 추가한다.

### Requirement: Correction history remains visible in every review state

시스템은 상세 화면에서 해당 문서의 수정 이력을 `HOLD`·`PENDING_REVIEW`·종료 상태(`APPROVED`·`REJECTED`)와 공개 읽기 전용 모드에서 모두 보여 줘야 한다(SHALL). 수정·판정 폼은 쓰기가 허용된 비종료 상태에서만 보여야 한다(MUST).

#### Scenario: History survives approval

- **WHEN** 수정된 문서가 승인된 뒤 상세 화면을 열면
- **THEN** 수정 전·후 값, 근거 span, 검토자, 사유가 계속 표시되고 수정 폼은 보이지 않는다.

#### Scenario: Read-only demo hides forms but keeps history

- **WHEN** 공개 읽기 전용 모드에서 수정 이력이 있는 문서 상세를 열면
- **THEN** 수정 이력은 표시되고 수정·판정 폼은 표시되지 않는다.

### Requirement: Corrected item cells show original and effective values

시스템은 같은 품목 셀이 여러 번 수정되어도 `effective_items`의 `original`에 최초 추출값을 유지해야 하며(SHALL), 상세 화면은 수정된 품목 셀의 원본 값을 함께 표시해야 한다(MUST).

#### Scenario: Same item cell corrected twice

- **WHEN** 같은 품목 셀을 서로 다른 유효 값으로 두 번 수정하면
- **THEN** `effective_items[].original`은 최초 추출값을 유지하고 현재 값은 마지막 수정값이며 화면에 원본 값이 표시된다.
