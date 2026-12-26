# HANDOFF — DocumentOps Review Gateway

- 작성일: 2026-11-27
- 대상: 다음 인수자(사람)와 다음 LLM 세션
- 현재 스냅샷(2026-12-26): Phase 0~17-M 완료(17-L·17-M은 로컬 검증만, push·원격 CI·Render 재검증 없음). Render 데모 2026-11-27 health 200 확인 기록은 역사 스냅샷이며 현재 HEAD 검증이 아니다. OCR은 현 릴리스 미도입(텍스트 전용 유지), 실제 LLM·운영화 Gate 대기
- 다음 LLM 진입점: **[docs/LLM_HANDOFF.md](docs/LLM_HANDOFF.md)** → `AGENTS.md` → 이 문서. 반복 절차는 `.agents/skills/abc-spec-change/SKILL.md`.
- OpenSpec: `openspec/specs/review-gate/spec.md`·`openspec/specs/document-upload/spec.md` 기준선과 아카이브 변경 `openspec/changes/archive/2026-12-26-harden-review-consistency/`, `openspec/changes/archive/2026-12-26-add-llm-handoff-workflow/`가 있으며, Ouroboros 인터뷰·A/B/C 검토는 `docs/interviews/`, `docs/reviews/phase-17l.md`, `docs/reviews/phase-17m.md`에 있다.
- 최신 커밋: `git log --oneline`으로 확인한다. 커밋 해시는 이동하므로 이 문서에 고정하지 않는다.

이 문서 하나로 **무엇을 만들었고, 무엇이 검증됐고, 무엇이 남았고, 어떻게 이어서 하는지**를
알 수 있게 하는 것이 목적이다. README는 외부 독자용, 이 문서는 인수자용이다.

---

## 0. 30초 요약

| 항목 | 내용 |
|---|---|
| 제품 | 합성 한국어 거래 문서를 추출→근거→규칙→사람 승인→감사→평가로 처리하는 검토 게이트 |
| 핵심 주장 | "AI가 답한다"가 아니라 **근거 없는 값은 승인 불가, blocking 오류는 HOLD, 판정은 사람만** |
| 스택 | Python 3.12, FastAPI, SQLite, Jinja2 서버 렌더링, pytest, Docker, GitHub Actions |
| 실행 | `uvicorn app.asgi:app` (주의: `app.main:app` 아님) |
| 테스트 | **212 passed** (2026-12-26, Python 3.12.10, Windows 11) |
| 평가 | 공백 표·파이프 표 독립 36건씩: 문서 EM 36/36, HOLD 재현 19/19, 오보류 0/17, 규칙 일치 36/36, 근거 410/412 |
| Docker | `docker compose up --build` → `healthy`, 데모 4건 처리, 컨테이너 내 평가 동일 |
| 원격 CI | `main`의 첫 `ci` 성공. README 배지는 실제 실행으로 연결됨 |
| 공개 데모 | [Render 읽기 전용 데모](https://documentops-review-gateway-demo.onrender.com) — 2026-11-27 최신 commit `4341fb0` 수동 배포 후 health `200`·문서 4건·POST `403`·평가 리포트 2건·`/evaluation` 두 레이아웃 표시 확인 |
| 남은 일 | 실제 LLM·운영화 Gate 중 실제 요구 하나 선택. OCR은 실제 스캔 요구가 생길 때만 재개 → [페이즈별 실행 안내](docs/NEXT_PHASES_HANDOFF.md) |

3개 명령으로 상태를 확인할 수 있다.

```bash
python -m pytest -q
python tools/generate_dataset.py --check
python -m app.evaluate --dataset fixtures/evaluation
```

---

## 1. 절대 바뀌면 안 되는 계약 (invariants)

아래 5가지는 이 프로젝트의 정체성이다. 바꾸려면 ADR + 사용자 결정이 먼저다.

1. **자동 승인 없음.** `APPROVED`는 `POST /decision`에서 사람 별칭+사유가 있을 때만 된다.
2. **`HOLD → APPROVED` 직접 전이 금지.** `app/domain/statuses.py`의 `TRANSITIONS`와
   `FORBIDDEN_TRANSITIONS`가 단일 출처다.
3. **blocking 이슈 1건 이상이면 `HOLD`.** `severity`는 `blocking`만 판정에 센다.
4. **모든 추출 값은 원문 span을 가진다.** `verified`가 아니면 `MISSING_EVIDENCE`(blocking).
   파생값은 `derived`, 위치 없음은 `missing`.
5. **감사는 append-only.** 애플리케이션에 UPDATE/DELETE 경로가 없고, SQLite 트리거가 막는다.
   (`app/db.py`의 `audit_events_no_update`, `audit_events_no_delete`)

추가로 지켜야 하는 것:

- 문서 쓰기(수정·재검증·판정)는 `status`+`revision` 조건부 UPDATE로 실행한다. 오래된 revision이면 409 `E_CONFLICT`이고 어떤 변경도 남기지 않는다.
- 목록·상세 문서번호·중복 판정의 유효 값은 최신 `field_corrections`를 우선한다. `fields`/`items`는 추출 원본이라 덮어쓰지 않는다.
- 실제 개인정보·실제 고객 문서를 넣지 않는다. 데이터는 `tools/generate_dataset.py`만 만든다.
- 기본 경로는 외부 LLM API 키 없이, 네트워크 없이 재현되어야 한다.
- OCR은 MVP 범위가 아니다(`docs/adr/0001-text-first.md`, `P-001`).
- `fixtures/evaluation`은 테스트·평가 중 수정하지 않는다.

---

## 2. 완료된 범위와 증거

| Phase | 한 일 | 커밋 제목 | 증거 |
|---|---|---|---|
| 0 | 상태·필드·규칙·평가 계약, 단일 출처 모듈, 문서↔코드 드리프트 테스트 | `feat(phase0): …` | `tests/test_contracts.py` 14개 |
| 1 | 합성 36건 + 정답 36 + manifest SHA-256 + 재생성 검사 + PII 패턴 검사 | `feat(phase1): …` | `python tools/generate_dataset.py --check` → 78 files 일치 |
| 2 | 결정론적 파서, span 검증, 8개 규칙, `app.inspect` CLI | `feat(phase2): …` | 평가셋 36건 규칙·상태 100% 일치 |
| 3 | SQLite 스키마, ReviewService, API 8개, JS 없는 검토 UI, 감사 트리거 | `feat(phase3): …` | 승인 422/409, 감사 변조 차단, 브라우저 확인 |
| 4 | 평가 엔진·리포트·CLI·실패 사례 3건·회귀 게이트 | `feat(phase4): …` | `artifacts/evaluation_report.json`, `tests/test_evaluation.py` 9개 |
| 5 | Dockerfile/Compose, CI 워크플로, 패키징 검사, 최종 README·스크린샷 | `feat(phase5): …` | 이미지 207MB, healthy, 컨테이너 평가 동일 |
| 6 | rate-limit 버킷 만료 정리, subprocess UTF-8 고정, 전체 회귀 재검증 | `feat(phase6): …` | 133 passed, exit 0 |
| 7 | 평가 리포트 버전 유도, 접근성(랜드마크·skip link·표·알림), 인수 문서 정합화 | `feat(phase7): …` | 140 passed, 키보드 Tab 확인 |
| 8 | DocumentOps 전용 데모 촬영 대본·격리 DB·서버 409 증거 준비 | `docs(phase8): …` | `docs/reference/DOCUMENTOPS_DEMO_RECORDING.md` |
| 9 | GitHub 원격 `main` push, 첫 `ci` 성공, README 배지 | `docs(phase9): …` | [run #1](https://github.com/junwoo1206112/documentops-review-gateway/actions/runs/45697512065) |
| 10 | 실제 UI 자동 녹화, 56.8초 영상·핵심 장면 검수 | `feat(phase10): …` | `artifacts/documentops-demo.webm` (git 미추적) |
| 11 | 자동 대비 감사, 768/1024px 실제 화면 캡처 | `feat(phase11): …` | `artifacts/accessibility_audit.json` |
| 12 | GitHub Release 공개, 데모 영상 asset 확인, README·인수 상태 갱신 | `docs(phase12): …` | [v0.1.0-demo](https://github.com/junwoo1206112/documentops-review-gateway/releases/tag/v0.1.0-demo) |
| 13 | Windows Narrator·Chrome로 HOLD 안내·승인·감사 이력 사람 검증 | `docs(phase13): …` | `docs/reviews/phase-13.md` |
| 14 | Gate A 결정, 원문 재인용 필드 수정·재검증·append-only 감사·UI | `feat(phase14): …` | 155 passed, `test_corrections.py` 15개 |
| 14-I | Gate D 결정, 품목 셀 재인용·행 anchor·effective items·재검증 | `feat(phase14i): …` | 156 passed |
| 15 | 두 번째 파이프 텍스트 양식, 독립 36건 평가, 혼합 양식 422 | `feat(phase15): …` | 두 레이아웃 36/36 |
| 17 | opt-in 오프라인 LLM provider 계약, evidence HOLD, 명시적 provider 실패 | `feat(phase17): …` | 170 passed, 외부 API 없음 |
| 17-I | 레이아웃별 리포트 분리, CI·Docker 두 레이아웃 평가, 공개 시드 부분 복구 | `feat(phase17i): …` | 175 passed, [CI run 45897296626](https://github.com/junwoo1206112/documentops-review-gateway/actions/runs/45897296626) 두 평가 성공 |
| 17-J | 인수 문서 수치·리포트 경로 자동 가드, 데모 검증 시점 통일 | `test(phase17j): …` | 181 passed, 가드 2개 |
| 17-K | health가 SQLite 읽기까지 확인, DB 실패 503, 내부 정보 비노출 | `fix(phase17k): …` | 182 passed, health 200/503 |
| 17-L | 수정 후 유효 값 일관성, revision 동시성, 수정 이력 상시 표시, 업로드/본문 한도 분리, 문서 드리프트·OpenSpec | `feat(phase17l): …` | 211 passed, `tests/test_consistency.py` 24개, OpenSpec strict 통과 |
| 17-M | 다음 LLM용 `docs/LLM_HANDOFF.md`, 반복 워크플로 스킬, 문서 가드, 문서 전용 OpenSpec 아카이브 | `docs(phase17m): …` | 212 passed, `docs/reviews/phase-17m.md`, 링크·드리프트 가드 |

### 기준선 수치 (재현 가능)

`dataset_version=synth-2026-11-26.3`, `ruleset=rules-1.0.0`, `extractor=deterministic-1.1.0`

| 지표 | matched / total | 값 |
|---|---|---|
| 문서 완전 일치 | 36 / 36 | 1.000 |
| HOLD 재현율 | 19 / 19 | 1.000 |
| 오보류율 | 0 / 17 | 0.000 |
| 규칙 일치 | 36 / 36 | 1.000 |
| 근거 유효율 | 410 / 412 | 0.995 |
| 규칙 회귀 | 0건 | — |

- 필드 EM은 10개 필드 모두 1.000 (품목 셀 51/51 포함).
- 410/412의 부족 2건은 **의도된 파생 총액**(값은 맞지만 span 없음 → HOLD)이다. 버그가 아니다.
- p50/p95는 환경 의존이므로 성과 수치로 쓰지 않는다. 리포트의 `measurement`에만 둔다.
- 수치를 바꾸려면 데이터셋/규칙/파서 버전을 올리고 `tests/test_evaluation.py`의 기대값,
  README 표, 이 문서를 함께 갱신한다.

### Docker 검증 기록 (2026-11-26)

| 항목 | 결과 |
|---|---|
| `docker build` | 성공, 208MB, 종료 코드 0 |
| 실행 사용자 | `appuser` uid 10001 (비루트) |
| 헬스체크 | `/api/health` → `healthy` (`documents` 테이블 읽기 준비도 확인) |
| `docker compose up -d --build` | `gateway Up (healthy)` |
| `scripts/seed_demo.py` → 8000 | 2건 `PENDING_REVIEW`, 2건 `HOLD`(`LINE_TOTAL_MISMATCH`, `DUPLICATE_DOCUMENT`) |
| `docker compose exec -T gateway python -m app.evaluate …` | 위 기준선과 동일 |
| 이미지 내 평가 리포트 | 두 레이아웃 리포트를 빌드 시 생성해 `/evaluation`에서 바로 확인 가능 |
| 데이터 | named volume `documentops-data`에 유지 |

---

## 3. 실행·검증 런북

### 3.1 클린 환경에서 처음 실행

```bash
git clone <repo-url> documentops-review-gateway
cd documentops-review-gateway
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -e ".[dev]"
python -m pytest -q
```

기대 결과: `212 passed`.

> `uv`와 Node.js는 필요 없다. UI는 Jinja2 서버 렌더링이다(ADR 0002).
> Python은 3.12 이상이어야 한다.

### 3.2 계약·데이터·평가 검증

```bash
python tools/generate_dataset.py --check
# 기대: "데이터셋 일치: dataset_version=synth-2026-11-26.3 … evaluation_docs=36 evaluation_layout2_docs=36 demo_docs=4"

python -m app.evaluate --dataset fixtures/evaluation --report artifacts/evaluation_report.json
# 기대: document_em=1.0, hold_recall=1.0 (19/19), false_hold_rate=0.0 (0/17),
#       rule_match=1.0, evidence_validity=0.995, exit code 0

python -m app.evaluate --dataset fixtures/evaluation_layout2 --report artifacts/evaluation_report_evaluation_layout2.json
# 기대: 위와 동일한 기준선, dataset_name=evaluation_layout2
# 파이프 품목 표 36건도 위와 같은 기준선을 재현
```

### 3.3 화면·API 데모

```bash
uvicorn app.asgi:app --reload          # http://127.0.0.1:8000
python scripts/seed_demo.py            # 별도 터미널, 데모 4건 순서 접수
```

확인할 것:

1. 목록에 4건, 검토 대기 2 / 보류 2.
2. `DEMO-0002` 상세: `LINE_TOTAL_MISMATCH`, 원문 노란 하이라이트, 승인 버튼 비활성.
3. `DEMO-0004` 상세: `DUPLICATE_DOCUMENT`, `duplicate_of` 표시.
4. `DEMO-0001`에서 별칭+사유 승인 → `APPROVED`, 감사 이벤트 3건.
5. 사유 없이 승인 → 422, `HOLD` 직접 승인 → 409.

### 3.4 Docker

전제: Docker Desktop 또는 Docker Engine이 실행 중이어야 한다. (Windows에서 Docker Desktop이
꺼져 있으면 `docker build`가 `npipe:////./pipe/dockerDesktopLinuxEngine` 오류로 실패한다.)

```bash
docker compose up -d --build
docker compose ps                          # healthy 확인
python scripts/seed_demo.py
docker compose exec -T gateway python -m app.evaluate --dataset fixtures/evaluation
docker compose down                        # 볼륨 유지. 초기화는 down -v
```

> Compose의 `./artifacts:/app/artifacts` 바인드 마운트는 이미지에 포함된 평가 리포트를 가린다.
> 로컬 Compose의 `/evaluation`에서 두 리포트를 보려면 위 두 `docker compose exec ... app.evaluate`
> 명령을 먼저 실행한다. Render에는 이 마운트가 없으므로 영향을 받지 않는다.

---

## 4. 코드 지도

```text
app/
├─ config.py                 Settings(환경 변수), 기본 경로
├─ version.py                APP/EXTRACTOR/RULESET/DATASET/VENDOR 버전
├─ errors.py                 AppError → {"error":{code,message,details}}
├─ db.py                     SQLite 스키마, 감사 append-only 트리거, 기존 문서 조회
├─ main.py                   create_app(): 미들웨어(보안 헤더·본문 크기·rate limit), 핸들러
├─ asgi.py                   uvicorn 진입점 (app = create_app())
├─ inspect.py                DB 없이 문서 1건 검사 CLI
├─ evaluate.py               고정 데이터셋 평가 + 리포트 + CLI
├─ domain/
│  ├─ statuses.py            상태·전이·금지 전이·라벨 (단일 출처)
│  ├─ fields.py              필드 키·필수 여부·라벨·비교 순서
│  ├─ rules.py               규칙 8개 카탈로그(심각도·메시지 템플릿)
│  └─ models.py              ExistingDocument (중복 판정 입력)
├─ services/
│  ├─ ingestion.py           확장자(.txt)·크기·UTF-8·NUL 검사, SHA-256
│  ├─ textnorm.py            돈/날짜/거래처/문서번호 정규화, 부가세 half-up
│  ├─ extraction/base.py     ExtractedField/Item/ExtractionResult/Provider 계약
│  ├─ extraction/deterministic.py  고정 레이아웃 파서, span 계산, 파생 총액
│  ├─ evidence.py            span 재검증(verified/derived/missing)
│  ├─ validation.py          연쇄 억제 포함 규칙 엔진, 중복 판정
│  ├─ pipeline.py            parse → evidence → validate → status, elapsed_ms
│  ├─ vendors.py             거래처 JSON 로더
│  └─ review.py              ingest/revalidate/decide/list/get/audit + 감사 기록
├─ api/
│  ├─ routes.py              /api/* 8개
│  ├─ schemas.py             DecisionRequest (별칭·사유 필수, 공백 금지)
│  └─ pages.py               HTML 6경로, 원문 하이라이트(escape 후 mark)
├─ templates/                base/index/detail/evaluation.html
├─ static/style.css          다크 테마, 상태 배지, 반응형
tests/                       15개 파일, 212 tests (test_consistency.py 포함)
docs/LLM_HANDOFF.md          다음 LLM 세션용 단일 진입점(상태·검증·갱신 체크리스트)
.agents/skills/abc-spec-change/SKILL.md  OpenSpec + 인터뷰 + A/B/C 반복 워크플로 스킬
openspec/                    기준선 스펙 2개 + 아카이브된 변경 명세 2개
tools/generate_dataset.py    합성 데이터·정답·manifest·vendors 생성기 (--check)
scripts/seed_demo.py         데모 4건 HTTP 업로드
fixtures/                    vendors.json, demo 4건, evaluation 36건+정답+manifest
docs/                        schema/rules/evaluation/security/adr/decisions/reviews/reference
```

핵심 호출 흐름:

```text
POST /api/documents
  → ReviewService.ingest → ingest_bytes → process_document
      → parse_document → apply_evidence → validate → status_for_issues
  → SQLite 저장 + 감사 2건(INGESTED, VALIDATION_COMPLETED)
POST /api/documents/{id}/decision
  → 상태 전이 검사 → 조건부 UPDATE(rowcount) → 판정 저장 → 감사 1건
POST /api/documents/{id}/revalidate
  → 기존 open 이슈 resolved → 재검증 → 상태 전이(허용 시) → 감사 1건
```

---

## 5. 계약을 바꾸는 절차 (중요)

이 프로젝트는 **문서가 계약**이다. 코드만 고치면 테스트가 막는다.

1. 단일 출처 모듈을 먼저 고친다: `statuses.py`, `fields.py`, `rules.py`, `version.py` 중 해당.
2. 같은 표를 문서에 반영한다: `docs/schema.md`, `docs/rules.md`, `docs/evaluation.md`.
3. `python -m pytest tests/test_contracts.py`를 돌려 드리프트가 없는지 확인한다.
4. 버전을 올린다.
   - 파서 동작 변경 → `EXTRACTOR_VERSION`
   - 규칙·판정 변경 → `RULESET_VERSION`
   - 데이터셋 파일 변경 → `DATASET_VERSION`
5. 데이터셋 변경은 **손으로 파일을 고치지 않는다.** `tools/generate_dataset.py`를 고치고
   `python tools/generate_dataset.py`로 전체 재생성 후, `--check`와 테스트를 통과시킨다.
6. 기대 수치가 바뀌면 README 표, `HANDOFF.md` 2절, `tests/test_evaluation.py`를 함께 고친다.
7. 새 페이즈/의미 있는 변경은 `docs/reviews/phase-N.md`에 A·B·C 검토를 남긴다.

버전별 영향:

| 변경 | 함께 바뀌는 것 |
|---|---|
| 규칙 추가/수정 | `docs/rules.md`, 정답 데이터의 `expected_rule_ids`, 평가 기준선, README |
| 필드 추가 | `docs/schema.md`, 정답 JSON, EM 분모, API 응답, UI 표 |
| 레이아웃 변경 | 파서, 생성기, span 정답, 모든 fixture 해시 |
| 상태/전이 변경 | `statuses.py`, `docs/schema.md` 전이표, `test_contracts`, 리뷰 UI 버튼 |
| 수정 모델 변경 | `field_corrections`, `effective_fields`, 감사 이벤트, ADR 0003, 수정 UI |

---

## 6. 남은 작업 백로그

우선순위는 P0(바로), P1(다음), P2(결정 후)다. 각 항목은 **수용 기준**을 만족할 때만 완료다.

### R-001 — GitHub 원격 CI 실행 확인 + 배지 (완료, 2026-11-26)

- 결과: `main`을 원격에 push했고, [첫 `ci` 실행](https://github.com/junwoo1206112/documentops-review-gateway/actions/runs/45697512065)이 성공했다.
  `verify` job의 install, format, lint, dataset, tests, evaluation, artifact upload 단계가 모두 성공했다.
- 조치: README 상단에 `ci.yml`의 `main` 배지를 추가하고, 클릭 시 첫 성공 실행으로 연결했다.
- 주의: `render.yaml`·공개 URL은 만들지 않았다. 배포 주장도 하지 않는다.

### R-002 — 45~60초 데모 영상 (공개 완료, 장면 보완 필요)

- 왜: 포트폴리오에서 가장 중요한 증거. README의 60초 시나리오가 그대로 스토리보드다.
- 의도한 장면: ① 정상 업로드(근거 표시) ② 금액 불일치 HOLD ③ 중복 HOLD ④ 사유 있는 승인
  ⑤ 사유 없음 422 / HOLD 승인 409 ⑥ 감사 이력.
- 완료: `artifacts/documentops-demo.webm`을 실제 UI로 자동 녹화했다(1280×720, 56.8초).
  2026-12-14 2초 간격 프레임 검수 결과, 합성/mock 고지, 정상 `PENDING_REVIEW`, 금액 불일치 `HOLD`,
  중복 `HOLD`, 사유 없음 422, `HOLD` 승인 409를 확인했다.
- **미확인**: 성공 승인(`APPROVED`)과 감사 타임라인 장면은 영상에 나오지 않는다. 따라서 이 영상을
  "승인·감사 흐름 포함"으로 표기하지 않는다. 두 장면을 추가한 재촬영이 필요하다.
- 공개 완료: 2026-11-26, [GitHub Release v0.1.0-demo](https://github.com/junwoo1206112/documentops-review-gateway/releases/tag/v0.1.0-demo)에
  `documentops-demo.webm`(5.58MB)을 첨부했다. README에 asset URL·Release URL·날짜를 기록했다.
- 준비 완료: [DocumentOps 전용 촬영 가이드](docs/reference/DOCUMENTOPS_DEMO_RECORDING.md)에
  55초 대본·격리 DB 실행법·409 서버 차단 장면·공개 전 체크리스트를 기록했다.
- 주의: `docs/reference/PORTFOLIO_DEMO_AND_SITE_COPY.md`는 **다른 두 프로젝트** 원고이며,
  이 프로젝트 촬영에는 사용하지 않는다.

### R-003 — 보류 해소용 필드 단위 사람 수정 (완료, 2026-11-26)

- 결정: Gate A에서 **원문 재인용만**, **항상 재검증**, **영구 감사**, **alias 유지**로 확정.
- 구현: `POST /api/documents/{id}/corrections`, `field_corrections`(append-only),
  상세 화면 수정 폼·이력, `fields`(추출 원본)와 `effective_fields`(수정 반영) 분리.
- 제약: 원문에 없는 `MISSING_REQUIRED` 값은 만들 수 없다(재업로드). 품목 셀 수정은 Phase 14-I에서 완료했고, 행 추가·삭제·재정렬은 범위 밖이다.
- 근거: [ADR 0003](docs/adr/0003-human-correction.md), [Phase 14 리뷰](docs/reviews/phase-14.md).

### R-008 — 품목(`items[]`) 수정 (완료, Phase 14-I)

- 결정·구현: 원본 `ordinal`과 행 anchor를 고정하고 기존 행의 단일 셀만 원문 재인용으로 수정한다.
  `effective_items`를 원본 `items`와 분리하고, 수정 뒤 전체 규칙·중복·산술을 재검증하며 이력은 append-only다.
- 비범위: 행 추가·삭제·재정렬, 원문에 없는 품목, 자동 금액 보정. 이 경우는 재업로드한다.
- 증거: [Phase 14-I](docs/ROADMAP_PHASES.md#phase-14-i--품목-수정-완료) 및 회귀 테스트.

### R-004 — OCR 확장 (P2, 현재 릴리스 미도입)

- 왜: 이미지 문서는 현재 415/422로 끝난다.
- 결정: 현재 릴리스에서 채택하지 않는다. 실제 스캔 요구가 생기면 [P-001 OCR Gate 결정 패킷](docs/decisions/p001-ocr-gate.md)의
  남은 입력을 확정한 새 Gate로 재개한다. 그 전에는 scan 스키마·가짜 OCR 경로·이미지/PDF 업로드를 추가하지 않는다.
- 조건: `source_kind=scan` 전용 데이터셋(별도 36건), 별도 지표표, 낮은 신뢰도·span 미확보 시
  자동 HOLD, 텍스트 평가와 혼합 금지.
- 수용 기준: 텍스트 기준선이 변하지 않고, OCR 표가 분리 보고되며, CI에 외부 바이너리 의존을
  넣지 않거나 전용 job으로 격리.

### R-005 — LLM 추출 어댑터 계약 하네스 (완료, Phase 17)

- 구현: `EXTRACTION_PROVIDER=llm-contract-stub`은 외부 API 없이 provider 선택·결과 계약을
  검증한다. 기본값은 `deterministic`이며, 새 provider도 항상 `apply_evidence`와 기존 8개 규칙을
  통과한다.
- 검증: span 누락은 `MISSING_EVIDENCE → HOLD`, provider 실패·형식 오류는 조용한 fallback 없이
  명시적 422, 선택된 provider 버전은 문서·감사에 기록된다.
- 비범위: 실제 LLM, 키, 네트워크 호출, 고객 데이터 전송, 자동 승인. 실제 연결은 모델·데이터·키·
  fallback·독립 평가가 결정된 뒤의 새 Gate다.

### R-006 — 두 번째 문서 레이아웃 (완료, Phase 15)

- 파이프 품목 표를 별도 레이아웃으로 지원한다. `작성일:`과 정확한 표 헤더가 표식이며,
  혼합·누락·모호한 입력은 422다. 두 36건 평가셋을 분리해 각각 기준선을 확인한다.

### R-007 — 접근성·반응형 세부 점검 (완료)

- 완료: skip link, 랜드마크, 표 `scope`/`caption`, 필터 `aria-current`, 오류 `role="alert"`,
  `:focus-visible`. 키보드 첫 Tab으로 본문 건너뛰기를 확인했고 테스트로 고정했다.
- 완료: 주요 6개 색 조합이 WCAG AA 일반 텍스트 대비를 통과했고, 실제 768px·1024px
  화면 캡처에서 반응형 레이아웃을 확인했다(`artifacts/accessibility_audit.json`).
- 완료: Windows Narrator로 독립 DB에서 HOLD→정상 승인→감사 이력까지 키보드 전용 흐름을 사람이 청취했다.
- 증거: [Phase 13 기록](docs/reviews/phase-13.md).

### 명시적 비목표 (요구가 생기기 전에는 시작하지 않는다)

- 로그인·권한·멀티테넌시(P-006), Postgres(P-004), 부가세율 가변(P-005),
  실제 메일·결제·ERP 실행, 자동 승인, 실제 고객 데이터.

---

## 7. 알려진 함정

| 함정 | 증상 | 해결 |
|---|---|---|
| `uvicorn app.main:app` | `AttributeError: module 'app.main' has no attribute 'app'` | `uvicorn app.asgi:app` 사용 |
| Windows 콘솔 한글 깨짐 | 테스트 로그·CLI 출력이 `?`로 보임 | `$env:PYTHONIOENCODING='utf-8'` (PowerShell) |
| CRLF 변환 | fixture SHA-256 불일치 | `.gitattributes`의 `* text=auto eol=lf` 유지. autocrlf로 우회하지 않는다 |
| fixture 직접 수정 | `manifest` 해시/정답 불일치, `--check` 실패 | 생성기를 고치고 전체 재생성 |
| 이전 데모 DB | 업로드가 예상과 다르게 `DUPLICATE_DOCUMENT` | `data/documentops.db` 삭제 또는 `docker compose down -v` |
| Docker Desktop 꺼짐 | `npipe://…dockerDesktopLinuxEngine` 오류 | Docker Desktop 시작 후 재시도 |
| 8000 포트 점유 | compose 기동 실패 | 기존 프로세스 종료 또는 compose 포트 변경 |
| rate limit | 반복 데모에서 429 | `RATE_LIMIT_PER_MINUTE=0`으로 재기동 |
| 평가 수치 비교 | p50/p95가 실행마다 다름 | 시간은 비교하지 않는다. `metrics`/`failures`만 결정론 |
| `app.evaluate` 종료 코드 | 1이면 회귀, 2면 데이터셋 없음 | 리포트의 `regressions` 확인 |
| 수정 인용문이 여러 번 등장 | 422 "여러 번 나타납니다" | API에서 `char_start`/`char_end`로 위치 지정 |
| 수정 후에도 원본 값이 보임 | `fields`는 추출 원본, `effective_fields`가 수정 반영 | 화면·검증은 `effective_fields` 사용 |

---

## 8. 다음 LLM 세션 재개 체크리스트

1. `docs/LLM_HANDOFF.md`와 `AGENTS.md`, 이 파일, `README.md`, `docs/ROADMAP_PHASES.md`, `docs/schema.md`, `docs/rules.md`, `docs/evaluation.md`, `openspec/specs/`를 읽는다. 다음 변경은 `.agents/skills/abc-spec-change/SKILL.md` 순서를 따른다.
2. 3절의 검증 블록을 그대로 실행한다. **하나라도 실패하면 기능 추가를 시작하지 않는다.**
3. `git status`가 깨끗한지 확인한다. 사용자 변경이 있으면 덮어쓰지 않는다.
4. `docs/decisions/pending.md`를 읽고, 요청이 보류 결정을 건드리는지 확인한다.
5. [Phase 로드맵](docs/ROADMAP_PHASES.md)의 Gate를 확인한다. P2 항목은 사용자 결정 없이 시작하지 않는다.
6. 계약을 바꾸면 5절 절차를 지키고, `docs/reviews/phase-N.md`에 A·B·C 검토를 남긴다(검토 서브에이전트는 읽기 전용, 사용자·Gate 승인을 꾸며 내지 않는다). Phase 6의 운영 개선과 환경 제한은 `docs/reviews/phase-6.md`에 있다.
7. 완료 시 `docs/LLM_HANDOFF.md`, `handoff.seed.yaml`, `AGENTS.md`, 테스트 수 가드 6개 문서, README 상태/수치, 이 문서의 스냅샷을 갱신한다.
8. 커밋 단위는 페이즈/의미 단위로 유지한다: `feat(phaseN): …`, `docs(phase17m): …`. 사용자가 요청하지 않으면 push하지 않고, 원격 CI/Render 검증을 주장하지 않는다.

### 인수 완료 판정 (Definition of Done)

- [ ] 클린 클론에서 `pip install -e ".[dev]"` + `pytest` 통과
- [ ] `tools/generate_dataset.py --check` 통과
- [ ] `app.evaluate` exit 0, 기준선 수치 재현
- [ ] `uvicorn app.asgi:app` + `scripts/seed_demo.py`로 5장면 재현
- [ ] `docker compose up --build` 후 healthy
- [ ] `phase-0.md`~`phase-15.md`, `phase-17.md`, `phase-17i.md`, `phase-17j.md`, `phase-17k.md`, `phase-17l.md`, `phase-17m.md` 리뷰 존재(phase-16은 Gate 대기)
- [ ] 실제 개인정보·실제 문서가 저장소에 없음
- [ ] README의 주장이 테스트/실행 증거보다 강하지 않음

---

## 9. 변경 이력 (요약)

| 커밋 | 내용 |
|---|---|
| `feat(phase0)` | 계약 문서·단일 출처·드리프트 테스트 |
| `feat(phase1)` | 합성 36건·정답·manifest·무결성 테스트 |
| `feat(phase2)` | 파서·근거·8규칙·inspect CLI |
| `feat(phase3)` | SQLite·감사 트리거·API·검토 UI |
| `feat(phase4)` | 평가 엔진·리포트·사례 3건·회귀 게이트 |
| `feat(phase5)` | Docker·CI·패키징·README·스크린샷 |
| `feat(phase6)` | rate-limit 만료 정리, subprocess UTF-8, 전체 pytest 재검증 |
| `feat(phase7)` | 평가 리포트 버전 유도, 접근성, 문서 증거 정합화 |
| `docs(phase8)` | DocumentOps 전용 영상 촬영 대본·증거 체크리스트 |
| `docs(phase9)` | 원격 CI 첫 성공 확인과 README 배지 |
| `feat(phase10)` | 실제 UI 자동 녹화와 영상 검수 |
| `feat(phase11)` | 자동 대비 감사와 태블릿 폭 화면 검수 |
| `docs(phase12)` | GitHub Release 공개와 README·인수 상태 갱신 |
| `feat(phase14)` | Gate A 결정, 원문 재인용 수정·재검증·append-only 감사·UI |
| `feat(phase14i)` | 품목 셀 재인용과 effective items |
| `feat(phase15)` | 두 번째 파이프 레이아웃과 독립 평가셋 |
| `feat(phase17)` | 오프라인 LLM provider 계약 하네스 |
| `feat(phase17i)` | 레이아웃별 평가 리포트·CI·Docker·공개 시드 복구 |
| `test(phase17j)` | 인수 문서 수치·리포트 파일명 자동 가드 |
| `fix(phase17k)` | health DB readiness와 503 계약 |
| `feat(phase17l)` | 유효 값 일관성, revision 동시성, 이력 상시 표시, 업로드 한도 분리, OpenSpec 도입 |
| `docs(phase17m)` | LLM 인수인계·반복 워크플로 스킬·문서 가드, 문서 전용 OpenSpec 아카이브 |
| `docs(handoff)` | 인수인계 문서와 `handoff.seed.yaml` |

각 페이즈의 발견·수정 이유는 `docs/reviews/`의 해당 `phase-*.md`에 있다.
Phase 13은 사람 청취 검증 기록이며, Phase 16은 실제 스캔 요구가 생겨 P-001 Gate를 다시 열기 전까지 만들지 않는다.





