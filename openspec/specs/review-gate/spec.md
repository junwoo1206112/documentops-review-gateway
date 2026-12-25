# review-gate Specification

## Purpose

DocumentOps Review Gateway가 합성 한국어 업무 문서를 근거 검증·규칙 판정·사람 승인·append-only 감사 이력으로 처리하는 현재 계약을 정의한다. 자동 승인과 근거 없는 승인은 어떤 경로에서도 허용되지 않는다.

## Requirements

### Requirement: Evidence-backed field extraction

시스템은 모든 추출 필드에 원문 위치(`page`, `char_start`, `char_end`)와 발췌문을 제공해야 하며(SHALL), `verified`가 아닌 값은 `MISSING_EVIDENCE`(blocking)로 `HOLD` 처리해야 한다(MUST).

#### Scenario: Derived total without source span

- **WHEN** 총액이 원문 span 없이 공급가액과 부가세의 합으로 파생되면
- **THEN** 시스템은 `MISSING_EVIDENCE`를 기록하고 문서를 `HOLD`로 둔다.

#### Scenario: Missing required value

- **WHEN** 필수 필드가 원문에 없거나 공백뿐이면
- **THEN** 시스템은 `MISSING_REQUIRED`를 기록하고 문서를 `HOLD`로 둔다.

### Requirement: Blocking issues hold the document

시스템은 blocking 심각도의 검증 이슈가 1건 이상이면 문서를 `HOLD`로, 0건이면 `PENDING_REVIEW`로 처리해야 한다(SHALL).

#### Scenario: Duplicate document number

- **WHEN** 반려되지 않은 기존 문서와 같은 정규화 문서번호가 접수되면
- **THEN** 시스템은 `DUPLICATE_DOCUMENT`를 기록하고 `HOLD`로 둔다.

### Requirement: Human verdict only

시스템은 `PENDING_REVIEW` 문서에만 승인·반려를 허용해야 하며(SHALL), 검토자 별칭과 사유가 모두 있어야 한다(MUST). 시스템은 `HOLD`에서 `APPROVED`로의 직접 전이를 거부해야 한다(MUST).

#### Scenario: HOLD approval attempt

- **WHEN** 검토자가 `HOLD` 문서를 승인하려 하면
- **THEN** 시스템은 409 `E_CONFLICT`로 거부하고 상태를 바꾸지 않는다.

#### Scenario: Missing reason

- **WHEN** 별칭이나 사유가 비어 있는 판정 요청이 오면
- **THEN** 시스템은 422로 거부한다.

### Requirement: Quote-backed correction with revalidation

시스템은 원문에 실제로 존재하는 인용과 일치하는 값만 사람 수정으로 허용해야 하며(SHALL), 수정 후 전체 규칙 검증을 다시 실행해야 한다(MUST). 시스템은 수정을 자동 승인으로 이어지게 해서는 안 된다(MUST NOT).

#### Scenario: Unsupported correction value

- **WHEN** 인용 문구와 정규화한 수정값이 다르면
- **THEN** 시스템은 422로 거부하고 원본과 상태를 바꾸지 않는다.

#### Scenario: Correction resolves HOLD

- **WHEN** 유효한 원문 재인용 수정으로 blocking 이슈가 모두 해소되면
- **THEN** 문서는 `PENDING_REVIEW`가 되고 사람의 별도 승인 없이는 `APPROVED`가 되지 않는다.

### Requirement: Original extraction and effective values are separated

시스템은 추출 원본(`fields`, `items`)을 수정으로 덮어쓰지 않고 보존해야 하며(SHALL), 수정을 반영한 유효 값(`effective_fields`, `effective_items`)을 별도로 제공해야 한다(MUST).

#### Scenario: Corrected field keeps original value

- **WHEN** 거래처를 원문 재인용으로 수정하면
- **THEN** `fields`에는 추출 당시 값과 `corrected=false`가 남고 `effective_fields`에는 수정값·근거 span·`corrected=true`가 표시된다.

### Requirement: Append-only audit and correction history

시스템은 감사 이벤트와 사람 수정 이력을 append-only로 저장해야 하며(SHALL), UPDATE와 DELETE를 DB 수준에서 차단해야 한다(MUST). 시스템은 상태 변경과 수정의 행위자·사유·시점을 기록해야 한다(MUST).

#### Scenario: Attempt to alter audit history

- **WHEN** 누군가 `audit_events` 또는 `field_corrections` 행을 UPDATE 또는 DELETE 하려 하면
- **THEN** SQLite 트리거가 작업을 중단한다.

### Requirement: Offline locked evaluation baseline

시스템은 기본 fixture 경로에서 외부 API나 네트워크 없이 평가되어야 하며(SHALL), 레이아웃별 평가 리포트를 서로 덮어쓰지 않고 기준선과 회귀를 함께 보고해야 한다(MUST).

#### Scenario: Evaluation detects regression

- **WHEN** 기대 상태·규칙·필드와 실제 결과가 다른 문서가 하나라도 있으면
- **THEN** 평가 리포트의 `regressions`에 해당 문서가 포함되고 CLI가 비영점으로 종료한다.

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
