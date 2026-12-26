# LLM Handoff — DocumentOps Review Gateway

> 다음 LLM 세션용 단일 진입점. 이 파일과 `AGENTS.md`만 먼저 읽으면 상태·불변 계약·검증·다음 절차를 알 수 있게 유지한다.
> 최신화: 2026-12-26 · Phase 17-M(`phase-17m-llm-handoff`) · 직전 Phase 17-L 커밋 `dd43aba`
> 기준일 스냅샷이다. 시작 전에 `git branch --show-current && git log --oneline -3 && git status --short`로 실제 상태를 확인한다.
> 우선순위: 살아 있는 `git` 상태·코드·테스트 > `openspec/specs/` > `AGENTS.md` > 이 파일 > `HANDOFF.md` > `README.md`. 날짜 있는 문서는 스냅샷이다.

## 0. 30초 요약

- **무엇:** 합성 한국어 업무 문서를 `원문 근거 검증 → 규칙 판정 → 사람 승인 → append-only 감사 → 고정 평가`로 처리하는 FastAPI + SQLite + Jinja2 검토 게이트.
- **핵심 주장:** "AI가 답한다"가 아니라 **근거 없는 값은 승인 불가, blocking 오류는 HOLD, 판정은 사람만, 이력은 append-only**.
- **스택/실행:** Python 3.12, FastAPI, SQLite, Jinja2 서버 렌더링. 서버는 `uvicorn app.asgi:app` (`app.main:app` 아님).
- **현재 로컬 검증(2026-12-26):** `212 passed`, ruff format/check 통과, 데이터셋 파일 151개 일치, 두 레이아웃 모두 문서 EM 36/36·HOLD 19/19·오보류 0/17·규칙 36/36·근거 410/412.
- **원격 검증:** 이번 Phase 17-L/17-M은 push·원격 CI·Render 재배포를 실행하지 않았다. 마지막으로 관측된 원격 기록은 CI run `45897296626`(Phase 17-I)과 Render commit `4341fb0`(2026-11-27)이며 현재 HEAD의 검증이 아니다.
- **실행 원칙:** 모든 문서는 합성 데이터, 기본 경로는 외부 LLM/네트워크 없음, `fixtures/evaluation*`는 생성기로만 변경.
- **OpenSpec CLI:** PATH에 없을 수 있다. 공식 CLI를 설치하거나 공식 릴리스 바이너리를 gitignore된 임시 폴더(`.openspec-tmp/`)에 받아 실행하고 커밋 전에 제거한다. 임시 바이너리를 커밋하지 않는다. `.agents/skills/openspec*`는 도구가 관리하는 벤더 스킬이므로 손으로 고치지 않는다.
- **반복 절차:** `.agents/skills/abc-spec-change/SKILL.md` — OpenSpec 변경(문서·도구 전용은 `skip_specs: true`) → Ouroboros Path B 인터뷰 기록 → 읽기 전용 A/B/C 병렬 검증 → 반영·테스트/문서 동기화 → 전체 검증 → archive → commit(요청 전 push 금지).

## 1. 읽기 순서 (토큰 절약)

1. 이 파일 → `AGENTS.md`(불변 계약, 검증 명령, 동기화 규칙)
2. `HANDOFF.md` — 전체 인수인계. 처음에는 0~2절, 3.2 검증, 5절(계약 변경 절차), 7~8절(함정·재개 체크리스트)을 본다
3. `openspec/config.yaml`, `openspec/specs/review-gate/spec.md`, `openspec/specs/document-upload/spec.md`
4. `docs/schema.md`, `docs/rules.md`, `docs/security.md`, `docs/evaluation.md` (계약 변경 시에만)
5. `docs/reviews/phase-17l.md`(최신 코드 변경), `docs/reviews/phase-17m.md`(이 인수인계·워크플로 변경), `docs/interviews/`
6. Gate·다음 작업을 정할 때만: `docs/ROADMAP_PHASES.md`, `docs/NEXT_PHASES_HANDOFF.md`, `docs/decisions/pending.md`
7. 변경 방법을 바로 시작할 때: `.agents/skills/abc-spec-change/SKILL.md`

## 2. 지금 상태 (2026-12-26)

- **Phase 17-L 완료(`dd43aba`):** 수정 후 목록·상세 문서번호·중복 판정의 유효 값 일관성, `documents.revision` 낙관적 동시성(409 `E_CONFLICT`), 종료·읽기 전용 상태에서도 수정 이력 표시, 품목 원본·`row_anchor`·명시 span UI, 업로드 파일 한도와 요청 본문 한도 분리(`+64 KiB`), 수정 요청 길이 상한, HTML 쓰기 경로 rate limit·XFF 마지막 홉·413/429 보안 헤더, `/evaluation` 절대 경로 제거, 문서 드리프트 수정.
- **Phase 17-M 완료:** `docs/LLM_HANDOFF.md`(이 파일), `.agents/skills/abc-spec-change/SKILL.md`(반복 워크플로 스킬), OpenSpec 문서·도구 변경 아카이브 `openspec/changes/archive/2026-12-26-add-llm-handoff-workflow/`(동작 스펙 델타 없음, `skip_specs: true`, 제안서 `openspec/changes/archive/2026-12-26-add-llm-handoff-workflow/proposal.md`), `docs/interviews/2026-12-26-llm-handoff.md`, `docs/reviews/phase-17m.md`, `tests/test_packaging.py` 인수인계 가드.
- **OpenSpec 기준선:** `openspec/specs/review-gate/spec.md`(11 요구), `openspec/specs/document-upload/spec.md`(1 요구). 활성 변경은 없으며 완료 변경은 `openspec/changes/archive/`에 있다.
- **아직 하지 않은 것:** 원격 push 후 CI 확인, Render 재배포 확인, Phase 18~20 및 P-001/P-002/14-II/15-II Gate.

## 3. 절대 지켜야 할 불변 계약

정본은 `AGENTS.md`와 `openspec/specs/`, `tests/`다. 다음은 빠른 확인용 요약이다.

- 자동 승인 경로를 만들지 않는다. `APPROVED`는 사람 별칭·사유가 있는 판정으로만 도달한다.
- `HOLD → APPROVED` 직접 전이를 금지한다(`app/domain/statuses.py`).
- blocking 이슈가 1건 이상이면 `HOLD`, 0건이면 `PENDING_REVIEW`다.
- `verified` 근거 span이 없는 값은 `MISSING_EVIDENCE`(blocking)다. 파생 총액 2건이 `410/412`인 것은 의도된 결과다.
- `audit_events`·`field_corrections`는 append-only이며 SQLite 트리거가 UPDATE/DELETE를 막는다. 트리거를 약화하지 않는다.
- `fields`/`items`는 추출 원본이라 덮어쓰지 않는다. 검증·화면·중복 판정은 `effective_fields`/`effective_items`와 최신 수정을 우선한다.
- 문서 쓰기(수정·재검증·판정)는 `WHERE id, status, revision` CAS + `revision = revision + 1`로 실행한다. 실패 시 409 `E_CONFLICT`와 롤백으로 수정 이력·이슈·판정·감사 행을 남기지 않는다.
- 실제 개인정보·실제 고객 문서를 넣지 않는다. 테스트·평가·기본 앱 경로에 외부 LLM/네트워크 호출을 넣지 않는다.
- `fixtures/evaluation`·`fixtures/evaluation_layout2`는 손으로 고치지 않는다. 기준선 수치를 바꾸려면 별도 Gate·버전 상승·평가 테스트 갱신이 필요하다.
- `reviewer_alias`는 인증이 아니고 `revision`은 CSRF/권한 제어가 아니다. 인증·권한은 Phase 18(P-006) Gate다.

## 4. 검증 기준선 (변경 전후 반드시 실행)

| 명령 | 기대 결과 |
|---|---|
| `python -m pytest -q` | `212 passed` (2026-12-26) |
| `ruff format --check .` | 모든 Python 파일 포맷됨 |
| `ruff check .` | `All checks passed!` |
| `python tools/generate_dataset.py --check` | `synth-2026-11-26.3`, evaluation 36, layout2 36, demo 4, `files=151` |
| `python -m app.evaluate --dataset fixtures/evaluation --report artifacts/evaluation_report.json` | `document_em=1.0`, `hold_recall=1.0 (19/19)`, `false_hold_rate=0.0 (0/17)`, `rule_match=1.0`, `evidence_validity=0.995`, exit 0 |
| `python -m app.evaluate --dataset fixtures/evaluation_layout2 --report artifacts/evaluation_report_evaluation_layout2.json` | 동일 기준선, `dataset_name=evaluation_layout2`, exit 0 |
| `openspec validate --all --strict` | 활성 변경·기준선 스펙 모두 pass (현재 스펙 2개) |
| `git diff --check` | 종료 코드 0 |

- `openspec` CLI가 PATH에 없으면 공식 CLI를 설치·실행한 뒤 검증한다. 검증 생략을 정당화하지 않는다.
- Windows PowerShell에서 한글이 깨지면 `$env:PYTHONIOENCODING='utf-8'`, `$env:PYTHONUTF8='1'`을 설정한다.
- 원격 CI 성공이나 Render 배포를 이번 로컬 변경의 증거로 주장하지 않는다.

## 5. 진실 원천과 함께 갱신할 파일

| 관심사 | 단일 출처 / 구현 | 함께 갱신 |
|---|---|---|
| 상태·전이 | `app/domain/statuses.py` | `docs/schema.md`, `tests/test_contracts.py`, UI·테스트 |
| 필드 계약 | `app/domain/fields.py` | `docs/schema.md`, fixture/expected, EM 분모, API/UI |
| 규칙·심각도 | `app/domain/rules.py` | `docs/rules.md`, 정답 `expected_rule_ids`, 평가 기준선, README 표 |
| 버전 | `app/version.py` | 문서·평가 리포트·감사 메타데이터 |
| 수정·재검증·판정·revision | `app/services/review.py`, `app/db.py` | `docs/schema.md`, `docs/rules.md`, `docs/adr/0003-human-correction.md`, `tests/test_consistency.py`, `tests/test_corrections.py` |
| 본문 한도·rate limit·보안 헤더 | `app/main.py` | `docs/security.md`, `docs/schema.md`, `tests/test_consistency.py`, `tests/test_api.py` |
| HTML 화면·폼 | `app/api/pages.py`, `app/templates/*.html` | `tests/test_ui.py`, `tests/test_consistency.py` |
| 평가 | `app/evaluate.py`, `fixtures/evaluation*`, `tools/generate_dataset.py` | `docs/evaluation.md`, `tests/test_evaluation.py`, `tests/test_dataset_manifest.py` |
| 테스트 수·리뷰 목록·seed 상태 | `tests/test_packaging.py` | `README.md`, `HANDOFF.md`(3곳 + DoD), `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md`, `docs/NEXT_PHASES_HANDOFF.md`, `docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`, `docs/LLM_HANDOFF.md` |
| OpenSpec 계약 | `openspec/specs/*/spec.md`, `openspec/config.yaml` | `openspec/changes/`(완료 후 archive), 리뷰 문서 시나리오↔테스트 매핑 |
| LLM 인수인계 | 이 파일, `AGENTS.md`, `.agents/skills/abc-spec-change/SKILL.md` | `tests/test_packaging.py` 가드 |

- 테스트 수를 바꾸면 위 6개 문서와 `handoff.seed.yaml`, 이 파일을 같은 커밋에서 동기화한다. `test_packaging.py`는 정확한 문자열 형태도 검사한다: `HANDOFF.md`의 `**212 passed**`, `README.md`의 `# 212 passed`, `docs/ROADMAP_PHASES.md`의 `212 tests`, `docs/NEXT_PHASES_HANDOFF.md`의 `` `212 passed` ``, 사례 연구의 `212개 테스트`, seed의 `verified.tests_passed: 212`.
- 새 `docs/reviews/phase-*.md`를 추가하면 `tests/test_packaging.py`의 정확한 파일 목록(순서 포함)과 `HANDOFF.md` DoD, seed `status`·가드, 이 파일을 갱신한다.
- `handoff.seed.yaml`의 `resume.read_first`, `status`, `as_of`, `verified.date`는 스냅샷이며 `test_handoff_seed_is_valid_and_tracks_state`가 일부를 검사한다. `phase-17m-llm-handoff` 상태를 바꾸면 테스트도 같은 커밋에서 바꾼다.
- Phase 18~20 번호는 예약되어 있다. 하드닝·문서 Phase는 다음 17-계열 접미사(17-L, 17-M, …)를 쓴다.
- `.agents/skills/openspec*`와 `.agents/skills/.openspec-target`은 OpenSpec CLI가 관리하는 벤더 파일이다. 직접 편집하지 않는다(예: `.agents/skills/openspec/SKILL.md`). 저장소 전용 절차는 `.agents/skills/abc-spec-change/SKILL.md`에 둔다.
- `.openspec-tmp/`는 임시 CLI 바이너리용이며 `.gitignore` 대상이다. 커밋 전에 삭제하고, 절대 저장소에 커밋하지 않는다.

## 6. 닫힌 Gate (사용자 결정 없이 열지 않는다)

| Gate | 상태 | 열기 전에 사용자가 정할 것 | 참고 |
|---|---|---|---|
| P-001 / Phase 16 OCR | 미도입 | 입력 형식, OCR 엔진/라이선스, 실행·전송 위치, 품질 임계값, 보존 정책 | `docs/decisions/p001-ocr-gate.md`, ADR 0004 |
| P-002 / Phase 17 후속 실제 LLM | 계약 하네스만 완료 | 모델·계정·비용, 전송/보존/DPA, 키 관리, fallback, 독립 평가셋 | `docs/reviews/phase-17.md` |
| P-006 / Phase 18 인증·권한 | 보류 | 역할표, 위임, 세션 수명, 감사 subject ID | `docs/decisions/pending.md` |
| P-004 / Phase 19 Postgres | 보류 | 동시 검토자 2명 이상·다중 인스턴스·감사 외부화 요구, 백업/RTO | `docs/ROADMAP_PHASES.md` |
| P-005 / Phase 20 세율 | 보류 | 관할, 세율표·적용일, 면세/영세율, 반올림, 기존 결과 분리 | `docs/ROADMAP_PHASES.md` |
| Phase 14-II 수정 이력 export | 후보 | 대상 역할, 필터, CSV/JSON 형식, 보존·개인정보 정책 | `docs/NEXT_PHASES_HANDOFF.md` |
| Phase 15-II 세 번째 레이아웃 | 후보 | 실제 샘플·고정 표식·허용/거부 경계 | `docs/NEXT_PHASES_HANDOFF.md` |

## 7. 알려진 한계 — 과장하지 말 것

- SQLite 단일 파일·단일 프로세스 전제다. `revision` CAS는 같은 DB 안의 기존 문서 쓰기 경합만 막는다.
- 동시에 같은 파일을 새로 업로드하는 경합은 접수 시점 스냅샷 기준이라 중복 둘 다 통과할 수 있다.
- rate limit은 프로세스 메모리 기반이며, `TRUST_PROXY_HEADERS=true`일 때 마지막 `X-Forwarded-For` 홉을 신뢰한다.
- `reviewer_alias`는 인증이 아니다. `revision`은 CSRF·권한 방어가 아니다.
- 본문 상한 초과는 미들웨어가 JSON 413으로 조기 차단한다. 파일 한도 초과는 라우트에서 HTML 업로드 화면에 오류를 표시한다.
- 평가는 합성 36건×2 레이아웃이며 실제 고객 문서·OCR·LLM 품질을 대표하지 않는다. p50/p95는 환경 의존이라 성과 수치로 쓰지 않는다.
- 원격 CI·Render는 이 로컬 변경에 대해 확인되지 않았다.
- 기존 `docs/reference/`·`tools/record_demo.py`에 남은 로컬 경로 예시는 역사 기록·데모 도구의 레거시다. 새 문서에 모방하지 않는다.

## 8. 다음 변경을 하는 방법 (같은 구현 방식)

- 읽기 전용 A/B/C 검토 서브에이전트는 파일을 만들거나 수정·커밋하지 않는다. 메인 세션만 결과를 반영한다.
- 사용자·Gate 승인을 꾸며 내지 않는다. 위임이 있으면 `[from-code]`·`[from-user] 위임`·`[from-expert]`를 구분해 기록한다.
- 닫힌 Gate(P-001/P-002/P-004/P-005/P-006 등)는 사용자 결정 없이 열지 않는다. 현재 즉시 승인된 기능 작업은 없다.
- 사용자 요청 없이 push·태그·릴리스·배포하지 않는다. 로컬 커밋까지만 수행한다.
- 합성 데이터만 사용하고 비밀값·로컬 절대 경로·실제 고객 정보를 추적 문서에 쓰지 않는다.

1. `.agents/skills/abc-spec-change/SKILL.md`를 읽고 그 순서를 따른다. 핵심은 **OpenSpec 제안·검증 → Ouroboros Path B 인터뷰 기록 → A/B/C 읽기 전용 병렬 교차 검증 → 실시간 반영 → 전체 검증 → OpenSpec 아카이브 → 로컬 커밋(무 push)**.
2. 작업 전 `git status -sb`를 확인하고 기존 사용자 변경을 덮지 않는다. 새 작업은 `feat/phaseXX-<slug>` 같은 작업 브랜치에서 시작한다.
3. 인터뷰 기록은 `docs/interviews/YYYY-MM-DD-<slug>.md`에 사전 스캔 사실, 질문/결정, 모호성 원장, A/B/C Acceptance Guard, 재진술을 남긴다. 사용자 위임이 없으면 사람 답변을 꾸며 내지 않는다.
4. 외부 동작이 바뀌면 OpenSpec 델타 스펙을, 순수 문서·도구 변경이면 `skip_specs: true`를 사용한다. 요구를 채우려고 가짜 스펙을 만들지 않는다.
5. A/B/C 검토 결과와 채택·기각 이유는 `docs/reviews/phase-XX.md`에 남기고, 시나리오는 pytest 테스트 이름과 매핑한다.
6. 완료 후 `openspec archive <change> --yes`, 아카이브 경로로 문서 링크 갱신, `openspec validate --all --strict` 재실행.
7. 커밋은 `feat(phaseXX): ...` 또는 `docs(phaseXX): ...`로 로컬에만 만든다. 사용자가 명시적으로 요청하지 않는 한 push하지 않는다.

## 9. 이 파일 갱신 체크리스트

- [ ] Phase/날짜/커밋/현재 테스트 수가 `HANDOFF.md`, `handoff.seed.yaml`, `tests/test_packaging.py`와 일치한다.
- [ ] 새 문서·스킬·스펙·리뷰·인터뷰 경로가 실제로 존재하고 상대 경로 링크가 맞다.
- [ ] 검증 명령·기대값·기준선 수치가 바뀌면 이 파일과 가드 테스트를 함께 고친다.
- [ ] 불변 계약·닫힌 Gate·알려진 한계에 새 사실이 생기면 추가하고, 원격 검증하지 않은 내용은 "미확인"으로 쓴다.
- [ ] 이 파일에 비밀값·실제 개인정보·로컬 절대 경로를 쓰지 않는다.
- [ ] 마지막에 `python -m pytest -q tests/test_packaging.py`를 실행한다.
