# Phase 17-L 전문가 A·B·C 교차 검증 — 검토 일관성·감사 가시성·동시성 하드닝

- 날짜: 2026-12-26
- 상태: **완료(로컬 검증)**
- 기준: OpenSpec 변경 `harden-review-consistency`, Ouroboros Path B 인터뷰 기록
  (`docs/interviews/2026-12-26-review-consistency.md`)
- 원칙: 새 Gate를 열지 않는다. 인증·Postgres·OCR·LLM·세율·수정 이력 export는 범위 밖이며,
  기존 불변 계약(자동 승인 없음, `HOLD → APPROVED` 금지, blocking→HOLD, 근거 span 필수,
  append-only 감사)과 평가 기준선은 그대로 둔다.

## 판정 요약

| 관점 | 초기 판정 | 최종 판정 | 근거 |
|---|---|---|---|
| A. 제품·검토 운영 | 조건부 통과 | 통과(반영) | 수정 후 목록·중복 판정 일관성, 승인 후 수정 이력·원본·anchor 표시, UI span 입력, 실제 값 변경 회귀 테스트 반영 |
| B. 보안·신뢰성 | 조건부 통과 | 통과(반영) | 고정 64 KiB 오버헤드, 스키마 길이 상한, 페이지 쓰기 rate limit, XFF 마지막 홉, 413/429 보안 헤더, 절대 경로 제거 |
| C. QA·평가 | 조건부 통과 | 통과(반영) | revision CAS·마이그레이션·stale `doc_no` 보정, 문서 가드, 수치·리뷰 목록·seed 상태 동기화, 평가 기준선 불변 |

전문가 검토는 독립 서브에이전트 세션으로 병렬 수행했고, 각 세션은 저장소를 수정하지 않고
코드·문서·테스트를 읽고 일부 읽기 전용 명령만 실행했다. 지적은 아래 "실제로 잡힌 결함"과
"채택하지 않은 제안"에 반영했다.

## 실제로 잡힌 결함과 조치

| ID | 문제 | 영향 | 조치 | 회귀 방지 |
|---|---|---|---|---|
| P17L-1 | 목록이 `extracted_fields`의 거래처·총액과 `documents.doc_no`를 읽어 수정 후에도 이전 값을 표시 | 감사자가 목록과 상세의 유효 값이 다른 화면을 봄 | 목록 응답에서 최신 `field_corrections`를 우선 적용. `total`은 기존 표시 형식(천 단위 쉼표 문자열) 유지 | `test_corrected_vendor_and_total_are_effective_in_list` |
| P17L-2 | `record_correction`·`revalidate`가 `documents.doc_no`를 갱신하지 않고, `existing_documents()`도 저장 컬럼을 읽음 | 수정된 문서번호로 중복 업로드가 잡히지 않고, 이전 번호 업로드가 오탐 중복이 될 수 있음 | 쓰기 시 `doc_no` 동기화 + 읽기·중복 판정에서 최신 `doc_no` 수정 우선(기존 DB 소급 보정) | `test_corrected_doc_no_drives_detail_list_and_duplicate_detection`, `test_superseded_doc_no_is_not_duplicate_after_correction`, `test_legacy_stale_doc_no_column_is_overridden_by_correction_history` |
| P17L-3 | 같은 상태를 유지하는 동시 수정·재검증·판정이 둘 다 `WHERE id AND status`를 통과해 오래된 계산 결과가 이슈를 덮음 | 동시 검토 시 이력·이슈·상태가 불일치 | `documents.revision` 추가 + 멱등 마이그레이션, 모든 쓰기 `UPDATE ... WHERE id/status/revision` + `revision+1`, 실패 시 트랜잭션 롤백 409. 선택 `expected_revision`으로 오래된 화면 제출도 조기 거부 | `test_stale_expected_revision_is_rejected_without_side_effects`, `test_concurrent_decisions_only_one_wins`, `test_concurrent_corrections_only_one_wins`, `test_revalidate_with_same_status_still_increments_revision`, `test_existing_db_without_revision_column_migrates_preserving_rows` |
| P17L-4 | 수정 이력 표가 `{% if can_correct %}` 안에 있어 승인·반려 후와 공개 읽기 전용 모드에서 사라짐 | 감사 이력이 가장 중요한 종료 상태에서 화면에서 사라짐 | 이력 섹션을 `can_correct` 밖으로 분리. 폼만 상태에 따라 숨김. `row_anchor`도 표시 | `test_correction_history_survives_approval_and_hides_forms`, `test_read_only_demo_shows_history_but_not_forms` |
| P17L-5 | 품목 표가 수정 배지·원본 값을 보여 주지 않고, 품목 수정 테스트가 10→10 no-op | 수정된 품목의 감사 추적과 실제 값 변경 검증 부재 | 수정 셀에 `원본` 표시, `row_anchor` 상세 표시, 실제 qty 10→20→30 변경·재검증·원본 유지 테스트 추가 | `test_item_cell_correction_revalidates_and_keeps_first_extracted_original` |
| P17L-6 | HTML 수정 폼에 문자 span 입력이 없어 반복 등장 인용을 UI에서 수정 불가 | 정상적인 수정 흐름이 API 전용이 됨 | 폼에 선택 `char_start`/`char_end` 추가, 페이지 파서는 정수·음수 검증 후 422 재렌더 | `test_correction_form_disambiguates_repeated_quote_with_span` |
| P17L-7 | 요청 본문 미들웨어가 `max_upload_bytes`를 멀티파트 전체 본문에 적용 | 한도 이내 파일(예: 512B 한도에 400B)이 413으로 거부됨 | 본문 상한을 `max_upload_bytes + 64 KiB` 고정 여유로 분리. 파일 바이트는 라우트·`ingest_bytes`에서 계속 정확히 검사. 잘못된 `Content-Length`는 스트림 검사로 통과 | `test_file_at_upload_limit_is_accepted_on_api_and_html`, `test_file_over_upload_limit_is_rejected_without_creating_document`, `test_grossly_oversized_request_body_is_rejected_with_security_headers`, `test_invalid_content_length_does_not_bypass_stream_limit`, `test_json_writes_are_not_bounded_by_upload_file_limit` |
| P17L-8 | 수정 요청의 `path`·`value`·`excerpt`·`row_anchor` 길이 무제한 | JSON 이스케이프로 본문이 커져 여유 상한을 압박 | 스키마 길이 상한(64 / 256 / 16,384자)과 `expected_revision >= 0` 검증 | `test_correction_request_field_lengths_are_bounded` |
| P17L-9 | HTML 쓰기 경로 rate limit 누락, XFF 왼쪽 홉 신뢰, 413/429 보안 헤더 누락, `/evaluation` 절대 경로 노출 | 폼 기반 자원 소모·헤더 스푸핑·정보 노출 | 상태 변경 HTML 경로까지 rate limit, XFF 마지막 홉 사용, 413/429에 보안 헤더, `/evaluation`은 `ARTIFACTS_DIR` 안내만 표시 | `test_html_write_routes_are_rate_limited_and_keep_security_headers`, `test_trusted_proxy_uses_rightmost_forwarded_hop`, `test_evaluation_page_does_not_expose_server_artifacts_path` |
| P17L-10 | 문서 드리프트: `rules.md`·ADR 0003·pending·phase-14가 품목 수정 범위 밖이라 서술, `security.md`·`phase-17k.md`·`HANDOFF.md`가 CSP·health 쿼리를 잘못 서술, `schema.md`에 revision·`effective_items`·`row_anchor` 누락 | 문서와 코드가 다른 계약을 가리킴 | 모든 문서를 실제 구현에 맞게 수정. `tests/test_packaging.py`·`test_contracts.py`에 드리프트 가드 추가 | `test_security_docs_match_actual_csp_and_readiness_query`, `test_correction_scope_docs_match_item_cell_support`, `test_schema_documents_revision_and_effective_item_contracts` |
| P17L-11 | OpenSpec 기준선·변경 명세와 Ouroboros 인터뷰/교차 검증 기록 부재 | 다음 에이전트가 계약과 근거를 추적하기 어려움 | `openspec/` 기준선·변경 명세·config, `.agents/skills/` OpenSpec 스킬, 인터뷰 기록·본 리뷰 작성 | `openspec validate --all --strict` 통과 |

## 채택하지 않은 제안과 이유

- **품목 수정의 인용 span을 "원래 대상 셀 span 안"으로 제한(A 제안)**: Gate D의 근거 단위는 대상 셀을 포함하는
  행 `row_anchor`다. 예를 들어 품목명에 적힌 "20세트" 표기를 근거로 수량 셀을 20으로 교정하는 것은
  원문에 있는 값을 사람이 행 문맥에서 재해석하는 정당한 흐름이다. 셀 span 제한은 이런 교정을 막고 Phase 14-I
  계약을 조용히 바꾸므로 채택하지 않았다. 대신 UI에서 명시 span을 받고, 행 anchor·원본·실제 값 변경을
  화면과 테스트로 드러내 사람이 문맥을 판단하게 했다.
- **`expected_revision` 필수화(A 제안)**: 서버의 UPDATE는 `expected_revision` 생략 여부와 무관하게 항상
  `status`+`revision` CAS를 수행하므로 동시성 안전은 약해지지 않는다. 기존 API 호출부·테스트·외부 클라이언트
  호환을 위해 선택 입력으로 두고, HTML 폼은 항상 hidden 값으로 보낸다.
- **감사 테이블에 metadata 전체 펼침(A 제안)**: 수정 전후·근거·검토자·사유는 별도 "필드 수정 이력" 표와
  `/api/documents/{id}/audit`에 이미 있다. 감사 표의 가독성을 해치지 않도록 이번 범위에서는 제외했다.
- **동시 신규 업로드 중복 경합 처리(A 지적)**: `ingest`의 중복 판정은 접수 시점 스냅샷 기준이라 같은 파일의
  동시 신규 업로드는 둘 다 통과할 수 있다. 이번 revision 제어는 기존 문서의 수정·재검증·판정만 보호하므로
  README "알려진 한계"에 명시했다.
- **과대 본문 HTML 413을 HTML 페이지로 렌더링(A 지적)**: 본문 상한 초과는 미들웨어가 본문을 읽기 전에
  JSON 413으로 조기 종료한다. 파일 한도 초과는 라우트에서 처리되어 HTML 업로드 화면에 오류를 표시한다.
  조기 차단의 성격을 문서에 반영했다.
- **실제 LLM·OCR·인증·Postgres·세율**: 모두 별도 Gate 사항으로 유지했다.

## 요구·시나리오 → 회귀 테스트 매핑

| 스펙 | 시나리오 | 테스트 |
|---|---|---|
| review-gate | Corrected vendor appears in document list | `tests/test_consistency.py::test_corrected_vendor_and_total_are_effective_in_list` |
| review-gate | Corrected document number blocks duplicate upload | `tests/test_consistency.py::test_corrected_doc_no_drives_detail_list_and_duplicate_detection` |
| review-gate | Document detail reports effective doc number | `tests/test_consistency.py::test_corrected_doc_no_drives_detail_list_and_duplicate_detection`, `test_legacy_stale_doc_no_column_is_overridden_by_correction_history` |
| review-gate | Concurrent decisions on the same revision | `tests/test_consistency.py::test_concurrent_decisions_only_one_wins` |
| review-gate | Stale correction write | `tests/test_consistency.py::test_stale_expected_revision_is_rejected_without_side_effects`, `test_concurrent_corrections_only_one_wins` |
| review-gate | Existing database without revision column | `tests/test_consistency.py::test_existing_db_without_revision_column_migrates_preserving_rows` |
| review-gate | History survives approval | `tests/test_consistency.py::test_correction_history_survives_approval_and_hides_forms` |
| review-gate | Read-only demo hides forms but keeps history | `tests/test_consistency.py::test_read_only_demo_shows_history_but_not_forms` |
| review-gate | Same item cell corrected twice | `tests/test_consistency.py::test_item_cell_correction_revalidates_and_keeps_first_extracted_original` |
| document-upload | File at the limit is accepted | `tests/test_consistency.py::test_file_at_upload_limit_is_accepted_on_api_and_html` |
| document-upload | File over the limit is rejected | `tests/test_consistency.py::test_file_over_upload_limit_is_rejected_without_creating_document` |
| document-upload | Oversized request body is rejected early | `tests/test_consistency.py::test_grossly_oversized_request_body_is_rejected_with_security_headers`, `test_invalid_content_length_does_not_bypass_stream_limit` |

## 동기화한 문서·가드

- 테스트 수 184 → 211: `README.md`, `HANDOFF.md`(3곳), `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md`,
  `docs/NEXT_PHASES_HANDOFF.md`, `docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`를 함께 수정.
- `tests/test_packaging.py`: 리뷰 목록에 `phase-17l.md` 추가, seed 상태 `phase-17l-review-consistency`,
  보안 문서·품목 수정 범위 드리프트 가드 2개 추가.
- `tests/test_contracts.py`: `revision`·`expected_revision`·`effective_items`·`row_anchor`·`E_CONFLICT`·
  업로드 한도 계약 토큰 가드 1개 추가.
- `tests/test_ui.py`: 표 제목 변경("추출 필드" → "유효 필드")에 맞춰 캡션 기대값 갱신.
- 테스트 파일 수 14 → 15(`tests/test_consistency.py` 24개 테스트).
- 평가 fixture·생성기·평가 코드·버전 상수(`DATASET_VERSION`, `RULESET_VERSION`, `EXTRACTOR_VERSION`)는
  수정하지 않았다.

## 실행 증거 (로컬, 2026-12-26, Windows 11, Python 3.12.10)

| 검사 | 결과 |
|---|---|
| `python -m pytest -q` | **211 passed** |
| `python -m ruff format --check .` | 통과(임시 OpenSpec 도구 폴더 제거 후 실행, 모든 Python 파일 포맷됨) |
| `python -m ruff check .` | `All checks passed!` |
| `python tools/generate_dataset.py --check` | `synth-2026-11-26.3`, `evaluation_docs=36`, `evaluation_layout2_docs=36`, `demo_docs=4`, `files=151` |
| `python -m app.evaluate --dataset fixtures/evaluation --report artifacts/evaluation_report.json` | `document_em=1.0`, `hold_recall=1.0 (19/19)`, `false_hold_rate=0.0 (0/17)`, `rule_match=1.0`, `evidence_validity=0.995`, exit 0 |
| `python -m app.evaluate --dataset fixtures/evaluation_layout2 --report artifacts/evaluation_report_evaluation_layout2.json` | 동일 기준선, `dataset_name=evaluation_layout2`, exit 0 |
| `openspec validate --all --strict` (CLI 2.4.2) | 아카이브 전 `change/harden-review-consistency`·`spec/review-gate` 2 passed, 0 failed |
| `openspec archive harden-review-consistency --yes` | 변경을 `openspec/changes/archive/2026-12-26-harden-review-consistency/`로 이동, `review-gate` +4 요구·`document-upload` 신규 1 요구 반영 |
| `openspec validate --all --strict` (아카이브 후) | `spec/document-upload`·`spec/review-gate` 2 passed, 0 failed |

## 남은 위험

- 낙관적 동시성은 단일 SQLite DB 안의 경합만 막는다. 다중 인스턴스·Postgres는 여전히 P-004 Gate다.
- `expected_revision`을 생략한 API 호출은 서버 CAS로 경합은 막지만, 사용자가 오래된 화면을 보고 있다는 사실은
  응답의 409가 오기 전까지 알 수 없다. HTML 폼과 권장 API 예시는 revision을 보낸다.
- 동시 신규 업로드 중복 판정 경합은 남아 있다(위 "채택하지 않은 제안").
- rate limit은 프로세스 메모리 기반 단일 인스턴스 전제다.
- 이번 변경은 원격 CI·Render 재배포를 실행하지 않았다. 로컬 증거만 주장한다.
