# Tasks

## 1. OpenSpec 기준선과 인터뷰 기록

- [x] 1.1 `openspec/specs/review-gate/spec.md` 기준선과 변경 델타(`review-gate`, `document-upload`)를 작성하고 `openspec validate --all --strict`가 통과하는지 확인한다.
- [x] 1.2 Ouroboros 인터뷰 기록(`docs/interviews/2026-12-26-review-consistency.md`)에 사전 스캔·결정·모호성 원장·Acceptance Guard·재진술을 남기고, `docs/reviews/phase-17l.md`에 A/B/C 교차 검증과 조치·증거를 기록한다.

## 2. 유효 값 일관성 (D1)

- [x] 2.1 `app/services/review.py` 목록 응답의 `vendor`·`total`·`doc_no`를 최신 `field_corrections` 기준 유효 값으로 계산하고, `tests/test_consistency.py`에서 수정 후 목록/필터 표시를 검증한다.
- [x] 2.2 `record_correction`·`revalidate`가 `documents.doc_no`를 유효 문서번호로 갱신하고 `_effective_document_payload`가 유효 문서번호를 반환하도록 한 뒤, 상세 응답·문서번호 수정 후 중복 업로드가 `HOLD`가 되는 테스트를 통과시킨다.
- [x] 2.3 `Database.existing_documents()`가 최신 `doc_no` 수정을 반영하도록 고치고, 기존 DB 수정 이력·문서번호 충돌·재검증 해소 테스트로 검증한다.

## 3. 낙관적 동시성 (D2)

- [x] 3.1 `app/db.py`에 `documents.revision` 컬럼과 멱등 마이그레이션을 추가하고, revision 없는 기존 DB가 데이터 보존 후 기본값 0으로 마이그레이션되는 테스트를 통과시킨다.
- [x] 3.2 `ReviewService`의 수정·재검증·판정 UPDATE를 `status`+`revision` CAS와 `revision = revision + 1`로 바꾸고, 오래된 revision(요청 `expected_revision` 포함)이 409 `E_CONFLICT`로 거부되며 수정 이력·이슈·감사가 추가되지 않는 테스트를 통과시킨다.
- [x] 3.3 두 동시 판정 스레드 중 정확히 하나만 성공하고 다른 하나가 409를 받는 동시성 테스트와 응답 `document.revision` 증가 테스트를 통과시킨다.
- [x] 3.4 `app/api/schemas.py`·`routes.py`·`pages.py`·`detail.html` 폼에 선택적 `expected_revision`을 연결하고, 오래된 HTML 폼 제출이 409로 재렌더링되는 UI 테스트를 통과시킨다.

## 4. 수정 이력 가시성 (D3)

- [x] 4.1 `app/templates/detail.html`의 수정 이력 표를 `can_correct` 블록 밖으로 옮기고, 종료 상태(승인/반려)와 공개 읽기 전용 모드에서 이력이 보이며 쓰기 폼은 숨겨지는 테스트를 통과시킨다.
- [x] 4.2 품목 표에 수정 셀 원본 값을 표시하고, 같은 품목 셀을 두 번 수정해도 `effective_items[].original`이 최초 추출값을 유지하며 화면에 원본이 보이는 테스트를 통과시킨다.

## 5. 업로드·요청 본문 한도 (D4)와 rate limit·경로 비노출 (D5)

- [x] 5.1 `app/main.py`의 본문 미들웨어 상한을 `max_upload_bytes + UPLOAD_OVERHEAD_BYTES`로 분리하고, 한도와 같은 파일은 201/303으로 접수되고 한도 초과 파일·과대 요청 본문은 413으로 거부되는 테스트를 통과시킨다.
- [x] 5.2 `app/api/schemas.py`에 수정 요청 문자열 길이 상한을 두고, 상한 초과 요청이 422 `E_VALIDATION`으로 거부되는 테스트를 통과시킨다.
- [x] 5.3 `RateLimitMiddleware`를 상태 변경 HTML 경로에도 적용하고, 페이지 POST가 제한 초과 시 429와 `Retry-After`를 반환하는 테스트를 통과시킨다. 413/429 응답 보안 헤더를 확인한다.
- [x] 5.4 `/evaluation`이 서버 절대 경로를 노출하지 않도록 표시 경로를 바꾸고 페이지 테스트로 확인한다.

## 6. 문서·계약 동기화 (D6)

- [x] 6.1 `docs/schema.md`·`docs/security.md`·`docs/rules.md`·`docs/adr/0003-human-correction.md`의 유효 값·revision·문서 한도·CSP·health·품목 수정 서술을 코드에 맞추고 `tests/test_contracts.py` 드리프트 가드를 통과시킨다.
- [x] 6.2 `README.md`·`HANDOFF.md`·`handoff.seed.yaml`·`docs/ROADMAP_PHASES.md`·`docs/NEXT_PHASES_HANDOFF.md`·`docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`의 상태·테스트 수·리뷰 목록을 갱신하고 `tests/test_packaging.py` 가드를 통과시킨다.
- [x] 6.3 `AGENTS.md`에 OpenSpec·검증·불변 계약 안내를 추가하고 README 문서 표에서 링크한다.

## 7. 최종 검증

- [x] 7.1 `ruff format --check .`, `ruff check .`, `python -m pytest -q`를 통과시킨다.
- [x] 7.2 `python tools/generate_dataset.py --check`와 두 레이아웃 `python -m app.evaluate`가 기준선(36/36, 19/19, 0/17, 36/36, 410/412)을 재현하는지 확인한다.
- [x] 7.3 `openspec validate --all --strict`와 OpenSpec verify 체크리스트로 모든 요구·시나리오·태스크가 구현·테스트됐는지 확인하고, 완료 후 변경을 아카이브한다.

## Workflow follow-up

- Archive the change after all checks pass so `openspec/specs/` reflects the finalized `review-gate` and `document-upload` contracts.
- Do not push or claim CI/Render verification for this local change unless a remote run is actually observed.
