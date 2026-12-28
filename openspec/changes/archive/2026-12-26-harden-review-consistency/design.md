# Design

## Context

현재 사람 수정은 `field_corrections`에 append-only로 쌓이지만, `documents`에는 `status`와 `duplicate_of`만 갱신된다. 목록 조회는 `extracted_fields`의 `vendor`/`total`과 `documents.doc_no`를 읽고, 중복 판정은 `existing_documents()`의 `documents.doc_no`를 읽으므로 수정 후 유효 값과 어긋난다. 상세 화면은 `effective_fields`/`effective_items`를 쓰지만 수정 이력 표는 `can_correct` 블록 안에 있어 종료 상태와 읽기 전용 모드에서 사라진다. 요청 본문 미들웨어는 `max_upload_bytes`를 멀티파트 전체 본문에 적용해 한도 이내 파일도 413이 된다. 문서 쓰기는 상태 조건부 UPDATE만 사용해, 상태가 그대로인 동시 수정·재검증에서 오래된 계산 결과가 나중에 덮어쓸 수 있다.

## Goals / Non-Goals

**Goals:**

- 검토 화면·API·중복 판정이 같은 유효 값을 본다.
- 오래된 상태를 읽은 쓰기는 409로 거부되고 부분 변경을 남기지 않는다.
- 수정 이력은 상태와 무관하게 읽을 수 있고, 쓰기 폼은 허용된 상태에서만 보인다.
- 파일 크기 한도는 파일 바이트에 적용되고 요청 본문 상한은 유한하게 유지된다.
- 코드·문서·OpenSpec 명세·테스트가 같은 계약을 가리킨다.

**Non-Goals:**

- 인증·권한·CSRF(P-006), Postgres(P-004), OCR(P-001), 실제 LLM(P-002), 세율 확장(P-005)
- 수정 이력 필터/내보내기(Phase 14-II), 새 문서 레이아웃(Phase 15-II)
- 평가 fixture·생성기·기준선 수치 변경
- 프론트엔드 프레임워크·JS 도입(ADR 0002 유지)

## Decisions

### D1. 유효 값은 읽기 경계에서 최신 수정으로 계산하고 `doc_no` 저장 컬럼은 동기화한다

- `field_corrections`의 path별 최신 행을 Python에서 읽어 목록의 `vendor`·`total`·`doc_no`, 중복 판정용 `existing_documents().doc_no`를 덮어쓴다. 기존 DB에 이미 쌓인 수정도 즉시 반영된다.
- `record_correction`·`revalidate` 트랜잭션에서 `documents.doc_no`도 재계산 결과로 함께 갱신해 저장 컬럼을 신선하게 유지한다.
- `vendor`/`total`은 표시용 목록 필드이며 중복 키가 아니다. 중복 판정은 기존 계약대로 유효 `doc_no`와 `sha256`만 사용한다.
- 기각 대안: SQLite 뷰/트리거로 effective 값 유지(마이그레이션·디버깅 복잡), `json_extract` SQL 의존(JSON1 가정 회피), `fields` 덮어쓰기(원본 보존 계약 위반).

### D2. `documents.revision` 낙관적 동시성 제어

- `documents`에 `revision INTEGER NOT NULL DEFAULT 0`을 추가하고 `initialize()`에서 컬럼 부재 시 `ALTER TABLE`로 멱등 마이그레이션한다.
- 모든 문서 쓰기(`record_correction`, `revalidate`, `decide`)는 `_require_document`에서 읽은 `status`와 `revision`을 조건으로 `UPDATE documents SET ..., revision = revision + 1 WHERE id = ? AND status = ? AND revision = ?`를 실행한다. `rowcount != 1`이면 트랜잭션 전체를 롤백하고 409 `E_CONFLICT`를 낸다.
- 요청 스키마/폼은 선택적 `expected_revision`을 받는다. 값이 있으면 읽은 revision과 즉시 비교해 다르면 409, 같으면 UPDATE의 CAS가 최종 방어선이다. 생략한 기존 클라이언트는 계속 동작하되 요청 처리 중 경합은 CAS가 막는다.
- 상세 응답 `document.revision`은 추가 필드다. HTML 쓰기 폼은 hidden `expected_revision`으로 오래된 화면 제출을 409로 돌려보낸다.
- 기각 대안: 전역/프로세스 락(모든 쓰기 직렬화, 다중 워커에서 무효), 상태 조건만 유지(동일 상태 동시 쓰기 경합 미해결).

### D3. 수정 이력은 상태와 분리해 렌더링하고 품목 원본을 함께 표시한다

- `detail.html`에서 수정 이력 표를 `can_correct` 블록 밖의 독립 섹션으로 옮긴다. 수정 폼은 기존처럼 `can_correct`에서만 렌더링한다.
- 품목 표의 수정된 셀에는 `item.original[key]`를 함께 표시한다. 기존 `effective_items[].original`은 최초 추출값을 유지한다(같은 셀 재수정 포함).
- Jinja 자동 이스케이프를 유지하고 `|safe`를 쓰지 않는다.

### D4. 파일 한도와 요청 본문 한도 분리

- `UPLOAD_OVERHEAD_BYTES = 64 * 1024` 고정 여유를 두고 미들웨어 상한을 `max_upload_bytes + UPLOAD_OVERHEAD_BYTES`로 한다. `Content-Length` 사전 검사와 스트림 카운터는 같은 상한을 쓴다. 음수/비정상 `Content-Length`는 신뢰하지 않고 스트림 검사로 넘긴다.
- 업로드 라우트/페이지는 기존처럼 `max_upload_bytes + 1`만 읽고 `ingest_bytes`가 파일 바이트를 정확히 검사한다. 413 코드/메시지는 기존 `E_BODY_TOO_LARGE`를 유지한다.
- 수정 요청의 `path`(≤64자)·`value` 문자열(≤256자)·`excerpt`/`row_anchor`(≤16,384자) 길이를 제한해 JSON 이스케이프로 본문이 비정상적으로 커지는 것을 막는다.
- 기각 대안: 오버헤드를 클라이언트 헤더에서 유도(조작 가능), 업로드 라우트별 개별 상한(미들웨어가 이미 본문을 읽음).

### D5. HTML 쓰기 경로 rate limit과 서버 경로 비노출

- `RateLimitMiddleware`를 `/api`뿐 아니라 상태 변경 메서드(`GET/HEAD/OPTIONS` 외)에도 적용한다. `limit_per_minute <= 0`이면 기존처럼 비활성이다. `TRUST_PROXY_HEADERS=true`일 때는 체인의 마지막 홉(프록시가 추가한 값)을 신뢰한다.
- `/evaluation`의 리포트 경로 힌트는 절대 서버 경로 대신 상대 표시명만 노출한다.
- 413/429 응답에도 보안 헤더를 붙인다.

### D6. 문서 드리프트 수정과 가드

- `docs/rules.md`·ADR 0003의 "품목 수정 범위 밖" 서술을 Phase 14-I 현실에 맞게 고친다.
- `docs/security.md`의 CSP·health 설명을 실제 코드(`default-src 'none'`, `documents` 조회 readiness)에 맞춘다.
- `docs/schema.md`에 `revision`, 목록 유효 값, 수정 요청 상한, 409 `expected_revision` 의미를 추가한다.
- `tests/test_contracts.py`에 `revision` 컬럼·문서 서술 드리프트 가드를 추가하고, `tests/test_packaging.py`의 테스트 수·리뷰 목록·seed 상태 가드를 갱신한다.

## Risks / Trade-offs

- [기존 DB 마이그레이션] → `initialize()`가 컬럼 부재만 확인해 추가하며 기본값 0이라 기존 행 손실이 없다. 마이그레이션 테스트로 고정한다.
- [409로 거부된 사용자 요청] → HTML은 오류를 상세 화면에 `role="alert"`로 다시 렌더링하고, 클라이언트는 새로고침 후 재시도해야 한다. 이는 조용한 덮어쓰기보다 안전한 실패다.
- [오버헤드 여유 64 KiB] → 정상 멀티파트 요청에는 충분하고 본문 상한은 유한하게 유지된다. 더 큰 헤더는 413으로 거부된다.
- [페이지 rate limit 강화] → 반복 폼 제출이 429가 될 수 있다. 로컬 데모는 `RATE_LIMIT_PER_MINUTE=0`으로 끌 수 있다.
- [동시성은 단일 SQLite 프로세스 전제] → 다중 인스턴스·Postgres는 여전히 P-004 Gate다. revision은 같은 DB 안의 경합만 막는다.

## Migration Plan

1. 배포 시 `Database.initialize()`가 `documents.revision`을 추가하고 기존 문서는 0을 갖는다.
2. 기존 `field_corrections`는 그대로 남고, 읽기 경계 계산으로 소급 반영된다.
3. 롤백 시 이전 코드는 추가 컬럼을 무시하므로 스키마 되돌림 없이 동작한다. 다만 새 코드가 만든 감사 기록은 기존 규칙대로 감사 대상이다.

## Open Questions

없음. Gate가 열린 항목(인증·Postgres·OCR·LLM·세율)은 이번 변경의 범위가 아니다.
