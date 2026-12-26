# Proposal: 다른 LLM을 위한 인수인계와 재사용 워크플로

## Why

Phase 17-L 작업은 OpenSpec·Ouroboros 인터뷰·A/B/C 교차 검증·테스트·감사 기록까지 남겼지만, 다음 LLM 세션이 대화 이력 없이 시작할 때 무엇을 먼저 읽고 어떤 순서로 검증·기록·커밋해야 하는지는 여러 문서에 흩어져 있다. 다음 LLM이 같은 품질 기준으로 안전하게 이어서 작업할 수 있도록 짧은 진입점과 반복 가능한 저장소 로컬 스킬이 필요하다.

## What Changes

- `docs/LLM_HANDOFF.md`를 추가해 다음 LLM이 한 파일에서 현재 상태, 읽기 순서, 최근 변경, 검증 명령과 기대값, 불변 계약, 닫힌 Gate, 알려진 한계, 진실 원천 파일, 갱신 체크리스트를 파악하게 한다.
- `.agents/skills/abc-spec-change/SKILL.md`를 추가해 OpenSpec 제안·Ouroboros Path B 인터뷰·A/B/C 병렬 교차 검증·테스트/문서 동기화·검증·아카이브·커밋 순서를 재사용 가능한 절차로 고정한다.
- `AGENTS.md`와 `README.md` 문서 표에서 새 진입점과 스킬을 연결한다.
- OpenSpec 변경 `add-llm-handoff-workflow`를 문서·도구 전용 변경으로 만들고 `skip_specs: true`로 동작 스펙을 억제한 뒤 검증·아카이브한다.
- `docs/interviews/2026-12-26-llm-handoff.md`와 `docs/reviews/phase-17m.md`에 이번 라운드의 인터뷰·A/B/C 검토·증거를 기록한다.
- `tests/test_packaging.py`에 LLM 인수인계 문서·스킬 드리프트 가드를 추가하고, 테스트 수·리뷰 목록·seed 상태를 동기화한다.

## Capabilities

### New Capabilities

없음. 애플리케이션이나 스펙의 외부 동작 변경이 없는 문서·도구 변경이므로 `.openspec.yaml`에 `skip_specs: true`를 선언한다.

### Modified Capabilities

없음. 기존 `review-gate`, `document-upload` 계약과 평가 기준선은 바꾸지 않는다.

## Impact

- 문서·도구: `docs/LLM_HANDOFF.md`, `.agents/skills/abc-spec-change/SKILL.md`, `AGENTS.md`, `README.md`, `HANDOFF.md`, `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md`, `docs/NEXT_PHASES_HANDOFF.md`, `docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`, `docs/interviews/2026-12-26-llm-handoff.md`, `docs/reviews/phase-17m.md`, `openspec/`
- 테스트: `tests/test_packaging.py` 가드 추가 및 기대값 동기화
- 비영향: `app/`, `fixtures/`, `tools/generate_dataset.py`, `app/evaluate.py`, `app/version.py`, 평가 기준선, 외부 의존성·네트워크·인증·OCR·LLM·세율 범위
