# Proposal

## Why

A/B/C 교차 검토에서 수정 이후 검토 화면과 문서번호 중복 판정이 오래된 추출값을 사용하고, 승인 후에는 수정 이력이 화면에서 사라지며, 한도 이내 파일이 멀티파트 오버헤드 때문에 413으로 거부되는 결함이 확인됐다. 포트폴리오의 핵심 주장이 "근거와 감사 이력을 일관되게 보여 준다"이므로, 새 기능을 늘리기 전에 현재 검토 흐름의 정합성을 먼저 고정한다.

## What Changes

- 수정된 문서의 목록(거래처·총액·문서번호), 상세 문서번호, 문서번호 기반 중복 판정이 최신 유효 값(`effective`)을 사용하도록 맞춘다.
- 문서 쓰기 경로(수정·재검증·판정)에 `revision` 기반 낙관적 동시성 제어를 추가해, 오래된 상태를 읽은 요청을 409 `E_CONFLICT`로 거부한다. 요청/폼은 선택적 `expected_revision`으로 오래된 화면 제출을 조기에 거부할 수 있다.
- 상세 화면의 수정 이력을 `can_correct` 블록 밖으로 옮겨 종료 상태·공개 읽기 전용 모드에서도 보이게 하고, 품목 셀의 원본 값을 함께 표시한다.
- 요청 본문 상한을 파일 크기 한도에 고정된 멀티파트 오버헤드 여유를 더한 값으로 분리해, 최대 업로드 크기와 같은 파일이 멀티파트 오버헤드로 거부되지 않게 한다. 수정 요청의 문자열 길이도 상한을 둔다.
- HTML 쓰기 경로도 rate limit을 적용하고, 평가 화면에 서버 절대 경로를 노출하지 않는다.
- `docs/rules.md`, `docs/adr/0003-human-correction.md`, `docs/security.md`, `docs/schema.md`의 코드와 다른 서술을 실제 구현에 맞춘다.
- OpenSpec 기준선과 변경 명세를 저장소에 두고, Ouroboros 인터뷰·A/B/C 교차 검증 기록을 `docs/`에 남긴다.

## Capabilities

### New Capabilities

- `document-upload`: 텍스트 문서 업로드에서 파일 바이트 한도와 요청 본문 상한을 분리해 검증하는 능력.

### Modified Capabilities

- `review-gate`: 유효 값 일관성, stale 쓰기 거부, 모든 상태에서의 수정 이력 가시성, 품목 원본 보존 요구를 추가한다.

## Impact

- 코드: `app/db.py`, `app/services/review.py`, `app/main.py`, `app/api/routes.py`, `app/api/pages.py`, `app/api/schemas.py`, `app/templates/detail.html`, `app/templates/evaluation.html`
- 테스트: `tests/test_consistency.py` 신규, `tests/test_corrections.py`, `tests/test_ui.py`, `tests/test_api.py`, `tests/test_public_demo.py`, `tests/test_packaging.py`, `tests/test_contracts.py` 보강
- 문서: `README.md`, `HANDOFF.md`, `handoff.seed.yaml`, `docs/schema.md`, `docs/rules.md`, `docs/security.md`, `docs/adr/0003-human-correction.md`, `docs/ROADMAP_PHASES.md`, `docs/NEXT_PHASES_HANDOFF.md`, `docs/reviews/phase-17l.md`, `docs/interviews/2026-12-26-review-consistency.md`, `docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`, `AGENTS.md`
- 비영향: `fixtures/evaluation*`, `tools/generate_dataset.py`, 평가 기준선 수치, 외부 의존성, 네트워크 호출, 인증·OCR·LLM·세율 범위
