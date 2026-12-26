# Tasks

## 1. 다음 LLM 진입점

- [x] 1.1 `docs/LLM_HANDOFF.md`에 현재 상태(Phase 17-M), 읽기 순서, Phase 17-L 변경 요약, 검증 명령·기대값(212 passed), 불변 계약, 닫힌 Gate, 알려진 한계, 진실 원천, 갱신 체크리스트를 작성하고 A/B/C 검토 지적을 반영한다.
- [x] 1.2 `AGENTS.md`와 `README.md` 문서 표에서 `docs/LLM_HANDOFF.md`와 새 스킬로 연결하고 링크 존재를 테스트로 확인한다.

## 2. 재사용 워크플로 스킬

- [x] 2.1 `.agents/skills/abc-spec-change/SKILL.md`에 인터뷰(Path A/B)·모호성 원장·Acceptance Guard·재진술, OpenSpec propose/validate/apply/archive, 읽기 전용 A/B/C 병렬 검토, 문서·수치 동기화, 검증 명령, 커밋(무 push) 가드레일을 작성한다.
- [x] 2.2 스킬·인수인계 문서를 A/B/C가 읽기 전용으로 검토하고, 채택·기각 지적을 `docs/reviews/phase-17m.md`에 반영한다.

## 3. OpenSpec·인터뷰·리뷰 기록

- [x] 3.1 `openspec/changes/add-llm-handoff-workflow/`에 proposal·design·tasks를 작성하고 `.openspec.yaml`의 `skip_specs: true`와 `openspec validate --all --strict` 통과를 확인한다.
- [x] 3.2 `docs/interviews/2026-12-26-llm-handoff.md`(Ouroboros Path B: 사전 스캔·질문/결정·모호성 원장·Acceptance Guard·재진술)와 `docs/reviews/phase-17m.md`를 작성한다.
- [x] 3.3 모든 태스크 완료 후 `openspec archive add-llm-handoff-workflow --yes`로 아카이브하고, 아카이브 후 `openspec validate --all --strict`와 문서 링크 갱신을 확인한다.

## 4. 가드와 인수 문서 동기화

- [x] 4.1 `tests/test_packaging.py`에 `docs/LLM_HANDOFF.md`·스킬 존재와 핵심 토큰(현재 테스트 수, 검증 명령, 불변 계약, 원격 검증 한계, 스킬 포인터)을 확인하는 가드를 추가하고, 리뷰 목록에 `phase-17m.md`, seed 상태를 `phase-17m-llm-handoff`로 갱신한다.
- [x] 4.2 테스트 수 211 → 212를 `README.md`, `HANDOFF.md`, `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md`, `docs/NEXT_PHASES_HANDOFF.md`, `docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`에 동기화하고 `HANDOFF.md`의 DoD·변경 이력에 Phase 17-M을 추가한다.

## 5. 최종 검증과 커밋

- [x] 5.1 `ruff format --check .`, `ruff check .`, `python -m pytest -q`를 통과시킨다.
- [x] 5.2 `python tools/generate_dataset.py --check`, 두 레이아웃 `python -m app.evaluate`가 기준선(36/36, 19/19, 0/17, 36/36, 410/412)을 재현하는지 확인하고 `git diff --check`를 통과시킨다.
- [x] 5.3 임시 OpenSpec 도구 폴더를 제거하고 의도한 파일만 커밋한다(`docs(phase17m): ...`). push·원격 CI/Render 검증 주장은 하지 않는다.

## Workflow follow-up

- Archive the docs-only change with `skip_specs: true`; no main spec delta is expected.
- Keep `docs/LLM_HANDOFF.md`, `AGENTS.md`, `HANDOFF.md`, and `handoff.seed.yaml` consistent when the next phase lands.
