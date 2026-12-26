# Ouroboros 인터뷰 기록 — Phase 17-L 검토 일관성 하드닝

- 날짜: 2026-12-26
- 주제: DocumentOps Review Gateway의 수정 이후 검토 일관성·감사 가시성·동시성·업로드 한도 하드닝
- 모드: **Path B (MCP 없음)**. 외부 Ouroboros `interview` 스킬의 Path B 절차와
  `socratic-interviewer` 역할을 방법론으로 참고했다(저장소 밖 경로는 기록하지 않는다). `ouroboros_interview` MCP 도구는 이 환경에 없었다.
- 응답 주체: 사용자는 "전문가 A·B·C 교차 검증으로 권장 구현을 진행"하도록 위임했다.
  아래 결정은 사람의 실시간 답변을 꾸며 낸 것이 아니라, 코드에서 확인한 사실(`[from-code]`)과
  위임 범위 안의 전문가 패널 판단을 구분해 기록한 것이다.

## 초기 컨텍스트

사용자 요청: `llm-evidence-answer-lab`의 OpenSpec 설계 방식과 `Q00/ouroboros`,
`Fission-AI/OpenSpec`을 참고해 현재 저장소의 품질을 높이고, 전문가 A·B·C 교차 검증에서
발견한 문제·개선점을 실시간으로 반영해 권장 구현을 진행한다.

범위는 현재 저장소 `documentops-review-gateway`이며, `llm-evidence-answer-lab`의 별도 제품
기능(자유형 문의 답변 초안)은 가져오지 않는다. 그 저장소의 "구현·평가 증거 없는 주장 금지,
OpenSpec으로 계약을 먼저 고정" 원칙만 방법론으로 참고했다.

## 사전 스캔 — `[from-code]` 사실

| # | 확인한 사실 | 근거 |
|---|---|---|
| F1 | 목록 API는 `extracted_fields`의 `vendor`/`total`과 `documents.doc_no`를 읽어 수정 후에도 이전 값을 보여 준다. | `app/services/review.py` `list_documents`, 실측 |
| F2 | `record_correction`·`revalidate`는 `documents.status`/`duplicate_of`만 갱신하고 `doc_no` 컬럼은 갱신하지 않는다. `existing_documents()`도 저장 컬럼을 읽어 수정된 문서번호 기반 중복 판정이 빗나간다. | `app/services/review.py`, `app/db.py` |
| F3 | 상세 화면 수정 이력 표는 `{% if can_correct %}` 안에 있어 승인/반려 후와 공개 읽기 전용 모드에서 사라진다. | `app/templates/detail.html`, 실측 |
| F4 | 요청 본문 미들웨어가 `max_upload_bytes`를 멀티파트 전체 본문에 적용해, 파일 한도 이내(예: 한도 512B에서 400B 파일)도 413이 된다. | `app/main.py`, 실측 |
| F5 | 동일 상태를 유지하는 동시 수정·재검증은 `WHERE id AND status`만으로 둘 다 통과할 수 있어, 나중 쓰기가 다른 쓰기의 검증 이슈를 덮을 수 있다. | `app/services/review.py` |
| F6 | `docs/rules.md`·ADR 0003은 품목 수정이 범위 밖이라고 쓰지만 Phase 14-I에서 이미 구현됐다. `docs/security.md`의 CSP(`script-src 'self'`)와 health(`SELECT 1`) 서술도 코드와 다르다. | 문서 대조 |
| F7 | HTML 수정 폼에는 `char_start`/`char_end` 입력이 없어, 여러 번 등장하는 인용구는 UI에서 수정할 수 없다. 품목 수정 테스트는 10→10 no-op이라 값 변경·재검증을 증명하지 못한다. | `detail.html`, `tests/test_corrections.py` |
| F8 | HTML 쓰기 경로는 rate limit 대상이 아니고, `/evaluation`은 서버 절대 경로(`artifacts_dir`)를 렌더링한다. | `app/main.py`, `app/api/pages.py` |

## 소크라테스 질문과 결정 (Refine gate)

| # | 질문 | 경로 | 결정 | 근거 |
|---|---|---|---|---|
| Q1 | 이번 변경의 범위는 새 기능인가, 기존 검토 흐름의 정합성 하드닝인가? | `[from-user]` 위임 | 기존 계약을 넓히지 않는 하드닝. OCR·LLM·인증·Postgres·세율 Gate는 닫아 둔다. | 사용자 위임 + `docs/NEXT_PHASES_HANDOFF.md`의 Gate 원칙 |
| Q2 | 수정 후 어떤 값을 화면·목록·중복 판정의 기준으로 삼는가? | `[from-code]`+`[from-user]` | `fields`/`items` 원본은 보존하고, `effective_fields`/`effective_items`와 최신 수정 기반 유효 값을 쓴다. | ADR 0003, `docs/schema.md` |
| Q3 | 중복 판정 키에 거래처·총액도 포함하는가? | `[from-code]` | 아니다. 중복 키는 유효 `doc_no`와 `sha256`뿐이다. | `validation.find_duplicate`의 기존 계약 |
| Q4 | 동시성은 어떻게 막는가? | `[from-user]` 위임 | `documents.revision` 낙관적 동시성(CAS)을 추가한다. `expected_revision`은 선택 입력으로 두되 서버 UPDATE는 항상 revision을 조건으로 건다. | B·C 검토, 기존 클라이언트 호환 |
| Q5 | 품목 수정의 인용 범위를 원래 셀 span으로 제한하는가? | `[from-user]` 위임 | 제한하지 않는다. Gate D의 근거 단위인 "대상 셀을 포함한 행 `row_anchor`"를 유지한다. 대신 UI에서 명시 span과 원본 값을 보여 주고, 실제 값 변경 테스트를 추가한다. | A 검토 제안 중 기각, 아래 참조 |
| Q6 | 수정 이력은 어디까지 보여 주는가? | `[from-user]` 위임 | 종료 상태·읽기 전용 모드에서도 항상 표시한다. 쓰기 폼만 `can_correct`에 둔다. 품목 원본·`row_anchor`도 표시한다. | A·B 검토 |
| Q7 | 업로드 한도와 요청 본문 한도는 같은가? | `[from-code]` | 분리한다. 파일 바이트는 `MAX_UPLOAD_BYTES`, 요청 본문은 `+ 64 KiB` 고정 여유. 수정 JSON은 스키마 길이 상한으로 폭주를 막는다. | B 검토 |
| Q8 | HTML 쓰기 rate limit·경로 비노출까지 이번에 고치는가? | `[from-user]` 위임 | 포함한다. 페이지 쓰기 경로 rate limit, XFF 마지막 홉, 413/429 보안 헤더, `/evaluation` 절대 경로 제거. | B 검토 |
| Q9 | 검증은 무엇으로 끝내는가? | `[from-code]` | `pytest` 전체, 데이터셋 `--check`, 두 레이아웃 평가, ruff format/check, `openspec validate --all --strict`. 기준선 수치는 불변. | 저장소 기존 Gate |

## 모호성 원장 (Ambiguity ledger)

| 트랙 | 초기 모호성 | 결정 후 상태 | 남은 위험 |
|---|---|---|---|
| 범위 | "품질 개선"이 새 기능인지 하드닝인지 불명확 | 하드닝으로 고정. Gate 항목 비범위 | 없음 |
| 정합성 | 목록·상세·중복 판정이 서로 다른 값을 볼 수 있음 | 최신 `field_corrections` 기반 유효 값으로 통일 | 기존 DB의 `doc_no` 컬럼이 오래돼도 읽기 계산으로 보정 |
| 동시성 | `expected_revision` 필수 여부 | 선택 입력 + 서버 CAS 필수 | 409 시 클라이언트가 새로고침 후 재시도해야 함 |
| 감사 가시성 | 종료 후 이력이 사라지는 것이 의도인지 | 버그로 판정, 모든 상태에서 표시 | 감사 테이블 metadata 전체 펼침은 범위 밖 |
| 입력 한도 | 파일 한도와 본문 한도 혼용 | 분리 + 64 KiB 여유 + 스키마 길이 상한 | 과대 본문은 HTML 경로에서도 JSON 413으로 조기 종료 |
| 증거 단위 | 품목 인용을 원래 셀 span으로 좁힐지 | 행 anchor 단위 유지, 사람이 문맥 판단 | 교차 셀 인용은 사람 승인 책임 |
| 검증 | 원격 CI/Render 재검증 가능 여부 | 로컬 검증만 주장. 원격은 이번 변경에서 미확인 | 원격 CI는 push 후 별도 확인 필요 |

## Refine된 결정 요약

- **Decision:** 기존 검토 게이트의 계약을 넓히지 않고, 유효 값 일관성·수정 이력 가시성·업로드 한도·낙관적 동시성·문서 드리프트를 한 번에 고친다.
- **Reasoning:** 포트폴리오의 핵심 주장이 "근거와 감사 이력을 일관되게 보여 준다"인데, 수정 후 목록/중복 판정과 승인 후 이력이 그 주장과 어긋났다.
- **Constraints:** 합성 데이터만 사용, 외부 LLM/네트워크 없음, 자동 승인·`HOLD → APPROVED` 금지·append-only 감사 불변, 평가 fixture/기준선 불변.
- **Out of scope:** 인증·CSRF, Postgres, OCR, 실제 LLM, 세율 확장, 수정 이력 내보내기, 세 번째 레이아웃.
- **Codebase context (main session verified):** F1~F8.

## Seed-ready Acceptance Guard

`closer`·`contrarian`·`gap_hunter` 관점을 전문가 A(제품·검토 운영), B(보안·신뢰성),
C(QA·평가)로 매핑해 병렬 검토했다.

| 관점 | 초기 판정 | 핵심 지적 | 반영 |
|---|---|---|---|
| A. 제품·검토 운영 | 조건부 통과 | 목록/중복 일관성 확인. 수정 이력이 승인 후 사라지고 품목 원본·anchor가 안 보임. UI에 span 입력 없음. 품목 수정 테스트가 no-op. 중복 원본 링크 없음. | 이력 상시 표시, 품목 원본·anchor 표시, span 입력 추가, 실제 값 변경 테스트, 중복 원본 링크, 표 제목을 "유효 필드"로 정정 |
| B. 보안·신뢰성 | 조건부 통과 | 오버헤드 여유는 고정 상한이어야 함. 수정 JSON 길이 무제한. HTML 쓰기 경로 rate limit 누락, XFF 왼쪽 홉 신뢰, 413/429 보안 헤더 누락, `/evaluation` 절대 경로 노출. | 64 KiB 고정 여유, 스키마 길이 상한, 페이지 쓰기 rate limit, XFF 마지막 홉, 보안 헤더 추가, 절대 경로 제거 |
| C. QA·평가 | 조건부 통과 | 동시성 계약·마이그레이션 명세 필요. 기존 DB의 stale `doc_no` 보정 필요. 평가 격리 확인. 문서 드리프트 범위 확대(rules/ADR/phase-14/pending/security/phase-17k). 테스트 수·리뷰 목록·seed 상태 가드 동기화. | revision CAS+마이그레이션, 읽기 경계 보정, 문서 드리프트 전부 수정, 문서 가드 테스트 추가, 모든 수치·목록 동기화 |

- **closer:** 조건부 `seed_ready` → 위 High 항목을 반영한 뒤 통과 판정.
- **contrarian:** "revision을 필수로 해야 하지 않나?" → 서버 CAS가 항상 강제되므로 `expected_revision`은
  기존 API 호환을 위해 선택으로 유지. "품목 인용을 셀 span으로 좁혀야 하지 않나?" → Gate D의 행 anchor
  계약과 실제 교정 시나리오(행 안의 다른 표기 인용)를 보존하기 위해 기각하고 UI·테스트로 보완.
- **gap_hunter:** 기존 DB stale `doc_no`, JSON 쓰기와 파일 한도 분리, HTML span 입력, 페이지 rate limit,
  문서 가드 누락을 추가로 찾아 범위에 포함.

## Restate gate

> **goal:** 수정 이후의 DocumentOps Review Gateway가 목록·상세·중복 판정에서 같은 유효 값을 보여 주고,
> 오래된 동시 쓰기는 409로 거부하며, 수정 이력은 모든 상태에서 보이고, 한도 이내 업로드는 멀티파트
> 오버헤드 때문에 거부되지 않으며, 코드·문서·OpenSpec·테스트가 같은 계약을 가리키게 한다.

전문가 패널은 이 문장이 구현 범위와 완료 기준을 벗어나지 않는다고 확인했다. 사용자의 "권장 구현을
진행" 위임을 Seed 생성·적용 승인으로 간주했다.

## Seed 요약 (OpenSpec과 연결)

- OpenSpec 변경(아카이브): `openspec/changes/archive/2026-12-26-harden-review-consistency/`
- 기준선 스펙: `openspec/specs/review-gate/spec.md`, `openspec/specs/document-upload/spec.md`
- 델타 스펙(아카이브): `specs/review-gate/spec.md`, `specs/document-upload/spec.md`
- 수용 기준: `tests/test_consistency.py` 24개 회귀 테스트 + 기존 가드 테스트, 두 레이아웃 평가 기준선 불변,
  `openspec validate --all --strict` 통과, A/B/C 검토 기록 `docs/reviews/phase-17l.md`.

◆ seed-ready → next: OpenSpec apply로 태스크를 구현하고 검증 후 아카이브
