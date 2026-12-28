# AGENTS.md — DocumentOps Review Gateway 작업 안내

이 저장소는 합성 한국어 업무 문서를 **원문 근거 검증 → 규칙 판정 → 사람 승인 → append-only 감사 → 고정 평가**로
처리하는 검토 게이트다. 작업 전에 `docs/LLM_HANDOFF.md`, `AGENTS.md`, `HANDOFF.md`, `docs/ROADMAP_PHASES.md`,
`docs/schema.md`, `docs/rules.md`, `openspec/config.yaml`을 읽는다. 다음 변경은 저장소 로컬 스킬
`.agents/skills/abc-spec-change/SKILL.md`의 순서(OpenSpec 제안 → Ouroboros Path B 인터뷰 → 읽기 전용 A/B/C 검증 →
적용·동기화 → 검증 → 아카이브 → 로컬 커밋)를 따른다.

## 절대 불변 계약

- 자동 승인 경로를 만들지 않는다. `APPROVED`는 사람 별칭·사유가 있는 판정으로만 도달한다.
- `HOLD → APPROVED` 직접 전이를 금지한다(`app/domain/statuses.py`).
- blocking 이슈가 1건 이상이면 `HOLD`다(`app/services/validation.py`).
- `verified` 근거 span이 없는 값은 `MISSING_EVIDENCE`(blocking)다(`app/services/evidence.py`).
- `audit_events`·`field_corrections`는 append-only다. DB 트리거를 약화하지 않는다.
- `fields`/`items`(추출 원본)는 수정으로 덮어쓰지 않는다. 검증·화면은 `effective_fields`/`effective_items`와 최신 수정을 따른다.
- 실제 개인정보·실제 고객 문서·외부 LLM API·네트워크 호출을 기본 경로에 넣지 않는다.
- `fixtures/evaluation`·`fixtures/evaluation_layout2`는 생성기(`tools/generate_dataset.py`)로만 바꾼다.

## OpenSpec 워크플로

이 저장소는 OpenSpec(`schema: spec-driven`)을 사용한다. 스킬은 `.agents/skills/openspec*`에 있다.

```bash
openspec list --specs
openspec list
openspec validate --all --strict
```

- 새 동작·계약 변경은 `openspec/changes/<kebab-case>/`에 proposal·specs·design·tasks를 두고,
  완료 후 아카이브해 `openspec/specs/`에 반영한다.
- 작은 버그 수정·문서 동기화도 기존 스펙과 어긋나면 스펙/리뷰 기록을 함께 갱신한다.
- 각 시나리오는 `docs/reviews/phase-*.md`의 매핑 표를 통해 pytest 테스트와 연결한다.
- Gate가 닫힌 항목(인증 P-006, Postgres P-004, 세율 P-005, OCR P-001, 실제 LLM P-002 후속)을
  사용자 결정 없이 열지 않는다.
- A/B/C 교차 검증 서브에이전트는 읽기 전용으로만 실행하고, 사용자·Gate 승인을 꾸며 내지 않는다.
- `git push`·배포·원격 CI/Render 성공 주장은 사용자가 요청하거나 실제 실행을 관찰했을 때만 한다.
- 임시 도구 폴더(`.openspec-tmp/`)는 `.gitignore` 대상이며 커밋 전에 삭제한다. 추적 문서에는
  비밀값·로컬 절대 경로·실제 데이터를 쓰지 않는다.

## 검증 명령

```bash
python -m pytest -q
python tools/generate_dataset.py --check
python -m app.evaluate --dataset fixtures/evaluation --report artifacts/evaluation_report.json
python -m app.evaluate --dataset fixtures/evaluation_layout2 --report artifacts/evaluation_report_evaluation_layout2.json
ruff format --check .
ruff check .
```

- 기준선: 212 tests, 두 레이아웃 모두 문서 EM 36/36, HOLD 19/19, 오보류 0/17, 규칙 36/36, 근거 410/412, 회귀 0.
- 테스트 수를 바꾸면 `README.md`, `HANDOFF.md`, `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md`,
  `docs/NEXT_PHASES_HANDOFF.md`, `docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`를 같은 변경에서 동기화한다
  (`tests/test_packaging.py`가 검사한다).
- 새 페이즈 리뷰를 추가하면 `tests/test_packaging.py`의 리뷰 파일 목록과 `HANDOFF.md` DoD 목록도 갱신한다.

## 구조 메모

```text
app/services/review.py   업로드·수정·재검증·판정, revision CAS, 유효 값 계산
app/db.py                SQLite 스키마·마이그레이션·append-only 트리거
app/main.py              보안 헤더·본문 한도·rate limit·공개 읽기 전용 미들웨어
app/api/pages.py         Jinja2 SSR 화면과 폼 처리 (JS 없음)
app/templates/detail.html 유효 필드·품목·수정 이력·판정·감사 화면
docs/reviews/phase-*.md  A/B/C 교차 검증과 실행 증거
docs/interviews/         Ouroboros 인터뷰 기록
docs/LLM_HANDOFF.md      다음 LLM 세션용 단일 진입점(상태·검증·갱신 체크리스트)
.agents/skills/abc-spec-change/SKILL.md  OpenSpec + 인터뷰 + A/B/C 반복 워크플로 스킬
.agents/skills/openspec* OpenSpec CLI가 관리하는 벤더 스킬(직접 편집하지 않음)
openspec/                기준선 스펙과 아카이브된 변경 명세
```

파일 쓰기는 UTF-8을 유지하고 `.gitattributes`의 LF 규칙을 깨지 않는다. PowerShell에서 한글 출력이 깨지면
`$env:PYTHONIOENCODING='utf-8'`, `$env:PYTHONUTF8='1'`을 설정한다.
