# Phase 17-M 전문가 A·B·C 교차 검증 — 다른 LLM을 위한 인수인계·반복 워크플로

- 날짜: 2026-12-26
- 상태: **완료(문서·도구 전용, 로컬 검증)**
- 기준: 사용자 요청 "아까 같은 구현방식으로 다른 LLM이 알 수 있게 구현해라" → 직전 Phase 17-L의
  OpenSpec·Ouroboros Path B 인터뷰·A/B/C 교차 검증·검증/아카이브/커밋 방식을 한 번 더 적용
- 인터뷰 기록: `docs/interviews/2026-12-26-llm-handoff.md`
- OpenSpec: `add-llm-handoff-workflow` (`skip_specs: true`, 델타 스펙 없음) →
  `openspec/changes/archive/2026-12-26-add-llm-handoff-workflow/`
- 불변: `app/`, `fixtures/`, `tools/generate_dataset.py`, `app/evaluate.py`, `app/version.py`, 평가 기준선,
  기존 `review-gate`·`document-upload` 스펙은 변경하지 않았다. push·원격 CI·Render 재검증은 하지 않았다.

## 판정 요약

| 관점 | 초기 판정 | 최종 판정 | 근거 |
|---|---|---|---|
| A. 지식 전수·온보딩 | 조건부 통과 | 통과(반영) | 단일 진입점 `docs/LLM_HANDOFF.md`, 우선순위·읽기 순서·갱신 체크리스트, 저장소 로컬 스킬, `config.yaml` 하드코딩 제거, 정확한 문서 동기화 문자열 안내 |
| B. 보안·신뢰성·정직성 | 조건부 통과 | 통과(반영) | `.openspec-tmp/` gitignore·삭제, 새 문서 누출 가드(절대 경로·비밀 패턴), 직전 인터뷰 절대 경로 2곳 정리, 원격 기록의 날짜·커밋 범위 명시, no-push/읽기 전용/승인 꾸미기 금지 명문화 |
| C. QA·평가·프로세스 | 조건부 통과 | 통과(반영) | `skip_specs: true` 적법성 확인, 테스트 함수 정확히 1개 추가(211→212), 기존 가드 3곳 확장, 리뷰 목록·seed 상태·`read_first` 동기화, 역사적 211 보존 |

전문가 검토는 독립 서브에이전트 3개 세션으로 병렬 수행했고 모두 읽기 전용이었다. 지적은 구현·문서에 바로
반영했으며, 채택하지 않은 제안은 아래에 이유와 함께 남긴다.

## 채택한 지적과 조치

| ID | 출처 | 문제 | 조치 | 확인 |
|---|---|---|---|---|
| P17M-1 | A, B, C | 임시 OpenSpec 도구 폴더가 gitignore되지 않아 실수로 대용량 바이너리가 커밋될 수 있음 | `.gitignore`에 `.openspec-tmp/` 추가, 기존 gitignore 가드에 검사 추가, 커밋 전 폴더 삭제 | `test_artifacts_and_db_are_not_tracked_candidates` |
| P17M-2 | A, B | 다음 LLM 진입점이 여러 문서에 흩어져 있고 `HANDOFF.md` 재개 순서에 `AGENTS.md`·OpenSpec 스펙·인터뷰·스킬이 없음 | `docs/LLM_HANDOFF.md` 추가, `AGENTS.md`·`README.md`·`HANDOFF.md`·seed `resume.read_first` 연결, 문서 우선순위 명시 | `test_llm_handoff_and_workflow_skill_stay_current`, README 링크 가드 |
| P17M-3 | A | `openspec/config.yaml`의 시나리오 매핑 규칙이 `docs/reviews/phase-17l.md`로 하드코딩 | 활성 변경의 `docs/reviews/phase-<current>.md`로 일반화 | `openspec validate --all --strict` |
| P17M-4 | A, B | 반복 가능한 저장소 로컬 워크플로 스킬 부재, 벤더 스킬과 구분 필요 | `.agents/skills/abc-spec-change/SKILL.md` 추가: 읽기 → 기준선 → 인터뷰 → OpenSpec → 읽기 전용 A/B/C → 동기화 → 검증 → 아카이브 → 무 push 커밋. `.agents/skills/openspec*`는 편집 금지로 명시 | 스킬 가드 + 문서 링크 |
| P17M-5 | B | 직전 17-L 인터뷰 기록에 저장소 밖 절대 경로 2곳이 남아 있고 새 문서에도 모방될 위험 | 해당 2곳을 방법론 서술로 정리, 새 문서 4개(핸드오프·스킬·인터뷰·본 리뷰)에 절대 경로·홈 경로·로컬 파일 URL·대표 비밀키 패턴 거부 정규식 가드 추가 | 같은 가드 테스트 |
| P17M-6 | B | 원격 CI/Render 기록이 현재 HEAD 검증처럼 읽힐 수 있음 | `LLM_HANDOFF.md`·`ROADMAP_PHASES.md`에 마지막 관측(Phase 17-I CI, 2026-11-27 Render `4341fb0`)을 역사 기록으로 명시하고 17-L/17-M 미검증을 분명히 함 | 문서 토큰 가드·본 리뷰 |
| P17M-7 | B | no-push·읽기 전용 서브에이전트·승인 꾸미기 금지가 상위 문서에 없음 | `AGENTS.md`, 스킬 가드레일, `LLM_HANDOFF.md`, seed `do_not`에 명시 | 스킬 토큰 가드 |
| P17M-8 | A, C | 테스트 수 동기화의 정확한 문자열·파일 목록·seed 상태·`read_first` 가드가 문서화되지 않음 | `LLM_HANDOFF.md` 5절에 정확한 형태와 목록을 적고, `test_packaging.py`의 개수 가드에 `AGENTS.md`·`docs/LLM_HANDOFF.md` 추가, 리뷰 목록에 `phase-17m.md`, seed 상태 `phase-17m-llm-handoff`, `read_first[0]` 갱신 | `pytest` 212 passed |
| P17M-9 | C | 문서 전용 변경에 스펙 델타를 만들면 가짜 요구가 생김 | open change를 `skip_specs: true`로 두고 proposal/design/tasks만 작성·검증·아카이브 | `openspec validate --all --strict` 3 passed → 아카이브 후 2 specs passed |
| P17M-10 | C | 커밋 해시를 가드에 고정하면 다음 커밋에서 즉시 깨짐 | 가드는 seed의 `status`·`tests_passed`와 존재하는 포인터만 검사하고 커밋 해시는 고정하지 않음 | 가드 테스트 |
| P17M-11 | C | 211을 일괄 치환하면 역사 기록이 훼손됨 | 현재 상태 수치만 212로 갱신. `phase-17l.md`의 211, HANDOFF 17-L 행, seed의 과거 `155 passed`는 유지 | `test_documented_test_counts_match_collected_suite` |

## 채택하지 않았거나 남긴 제안

- **기존 `docs/reference/`·`tools/record_demo.py`의 오래된 로컬 경로 예시 정리(B 제안)**: 이번 문서·도구 변경의
  핵심 산출물이 아니고 역사 로그·데모 도구 주석이라 레거시로 남겼다. 대신 `LLM_HANDOFF.md`에 레거시 경로를
  새 문서에 모방하지 말라고 적고, 새 문서 4개에는 누출 가드를 적용했다.
- **CI에 `openspec validate --all --strict` 추가(C 제안)**: OpenSpec CLI 설치가 필요한 CI 워크플로 변경은
  이번 문서·도구 범위를 넘으므로 하지 않았다. OpenSpec 검증은 로컬 증거로만 기록했다.
- **`resume.read_first[0]`을 `HANDOFF.md`로 유지(C 제안)**: A 검토의 "진입점 분산" 지적을 반영해 새 진입점
  `docs/LLM_HANDOFF.md`를 첫 항목으로 바꾸고 테스트 기대값을 함께 갱신했다.
- **가드에서 커밋 해시·전체 문장 비교**: 유지보수성 때문에 토큰 기반 검사만 사용했다.
- **앱 동작·fixture·평가·버전 변경**: 사용자 요청 범위 밖이며 기존 기준선 유지를 위해 하지 않았다.

## 산출물

| 파일 | 역할 |
|---|---|
| `docs/LLM_HANDOFF.md` | 다음 LLM 단일 진입점: 30초 요약, 읽기 순서, 최근 변경, 불변, 검증 명령·기대값, 진실 원천, 닫힌 Gate, 한계, 다음 절차, 갱신 체크리스트 |
| `.agents/skills/abc-spec-change/SKILL.md` | 저장소 로컬 반복 워크플로 스킬(OpenSpec + Ouroboros Path B + 읽기 전용 A/B/C + 검증/아카이브/무 push 커밋) |
| `docs/interviews/2026-12-26-llm-handoff.md` | 이번 라운드 Path B 인터뷰 기록(사실·위임·전문가 판단 구분) |
| `docs/reviews/phase-17m.md` | 본 A/B/C 검토·조치·증거 기록 |
| `openspec/changes/archive/2026-12-26-add-llm-handoff-workflow/` | 문서·도구 전용 OpenSpec 변경(`skip_specs: true`) |
| `tests/test_packaging.py` | 인수인계·스킬·누출 가드 1개 추가(테스트 212개 유지), 기존 가드 3곳 확장 |
| `AGENTS.md`, `README.md`, `HANDOFF.md`, `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md`, `docs/NEXT_PHASES_HANDOFF.md`, `docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`, `docs/LLM_HANDOFF.md` | 상태·수치·링크·리뷰 목록·seed 동기화 |
| `.gitignore`, `openspec/config.yaml`, `docs/interviews/2026-12-26-review-consistency.md` | 임시 도구 무시, 시나리오 규칙 일반화, 직전 인터뷰 절대 경로 정리 |

## 문서·수치 동기화 (현재 상태 211 → 212, 역사 211 유지)

- 현재 수치 212: `README.md`, `HANDOFF.md`(3곳), `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md`,
  `docs/NEXT_PHASES_HANDOFF.md`, `docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`, `AGENTS.md`,
  `docs/LLM_HANDOFF.md`.
- 리뷰 목록: `tests/test_packaging.py`에 `phase-17m.md` 추가, `HANDOFF.md` DoD·변경 이력·페이즈 표 갱신.
- seed: `status: phase-17m-llm-handoff`, `verified.tests_passed: 212`, `resume.read_first` 첫 항목
  `docs/LLM_HANDOFF.md`, `resume.llm_handoff`, `resume.workflow_skill`, `do_not` 2개 추가, `R-010` 완료 기록.
- 역사 수치: `docs/reviews/phase-17l.md`의 211 passed, `HANDOFF.md` 17-L 행의 211, seed R-003의 155 passed는 그대로 둔다.

## 실행 증거 (로컬, 2026-12-26, Windows 11, Python 3.12.10)

| 검사 | 결과 |
|---|---|
| `python -m pytest -q` | **212 passed** |
| `ruff format --check .` | 통과(임시 OpenSpec 도구 폴더 제거 후 모든 Python 파일 포맷됨) |
| `ruff check .` | `All checks passed!` |
| `python tools/generate_dataset.py --check` | `synth-2026-11-26.3`, evaluation 36, layout2 36, demo 4, `files=151` |
| `python -m app.evaluate --dataset fixtures/evaluation --report artifacts/evaluation_report.json` | `document_em=1.0`, `hold_recall=1.0 (19/19)`, `false_hold_rate=0.0 (0/17)`, `rule_match=1.0`, `evidence_validity=0.995`, exit 0 |
| `python -m app.evaluate --dataset fixtures/evaluation_layout2 --report artifacts/evaluation_report_evaluation_layout2.json` | 동일 기준선, `dataset_name=evaluation_layout2`, exit 0 |
| `openspec validate --all --strict` (아카이브 전) | change + spec 2개 = 3 passed, 0 failed (skip_specs info 포함) |
| `openspec archive add-llm-handoff-workflow --yes` | `2026-12-26-add-llm-handoff-workflow`로 아카이브, 스펙 변경 없음 |
| `openspec validate --all --strict` (아카이브 후) | `spec/document-upload`·`spec/review-gate` 2 passed, 0 failed |
| `git diff --check` | 종료 코드 0 |
| 평가 자산 변경 여부 | `app/`, `fixtures/`, `tools/generate_dataset.py`, `app/evaluate.py`, `app/version.py` 변경 없음 |
| 원격 검증 | 수행하지 않음(push·CI·Render 없음). 로컬 증거만 주장 |

## 남은 위험

- `LLM_HANDOFF.md`와 스킬 가드는 토큰·존재·현재 수치만 확인한다. 절차의 의미가 바뀌는 편집은 리뷰가 잡아야 한다.
- OpenSpec 검증은 CI가 아니라 로컬에서만 실행된다. 다음 변경도 로컬에서 `openspec validate --all --strict`를 실행해야 한다.
- 기존 `docs/reference/`·`tools/record_demo.py`의 오래된 로컬 경로는 레거시로 남아 있다. 새 문서에 복사하지 않는다.
- 원격 CI·Render는 Phase 17-L/17-M에 대해 미검증이다. push 후 실제 실행을 관찰하기 전에는 성공을 주장하지 않는다.
- 다음 변경은 여전히 사용자 요청과 열린 Gate 결정이 필요하다. 지금 즉시 승인된 기능 작업은 없다.
