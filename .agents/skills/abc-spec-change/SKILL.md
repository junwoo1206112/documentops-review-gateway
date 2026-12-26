---
name: abc-spec-change
description: Use in the DocumentOps Review Gateway repository when the user asks for a change to be implemented the repository's usual way - OpenSpec proposal/spec/tasks, an Ouroboros-style Socratic interview record, and A/B/C expert cross-validation before and during implementation. Also use when continuing a phase, hardening a contract, or handing work to another LLM with specs, tests, review records, and synced handoff docs.
---

# ABC Spec Change — OpenSpec + Interview + A/B/C Cross-Validation

이 저장소에서 변경을 "같은 방식"으로 수행하는 저장소 로컬 절차다. 대화가 새로 시작된 LLM도 이 스킬과
`docs/LLM_HANDOFF.md`, `AGENTS.md`만 읽고 이어서 일할 수 있게 만드는 것이 목표다.

## 언제 쓰나

- 저장소의 동작·계약·문서를 바꾸는 요청, 다음 페이즈 구현, 하드닝, 다른 LLM으로의 인수인계.
- 단순 질문·오타 수정·이미 명확한 한 줄 수정에는 과하다. 그 경우에도 불변 계약과 검증 명령은 지킨다.
- Gate가 닫힌 항목(P-006 인증, P-004 Postgres, P-005 세율, P-001 OCR, P-002 실제 LLM 후속, 수정 이력 export, 세 번째 레이아웃)은 사용자 결정 없이 열지 않는다.

## 불변 계약과 가드레일

- `AGENTS.md`와 `docs/LLM_HANDOFF.md`를 먼저 읽는다.
- 자동 승인 금지, `HOLD → APPROVED` 금지, blocking 1건 이상이면 `HOLD`, `verified` 근거 span 필수,
  `audit_events`/`field_corrections` append-only(트리거 유지), `fields`/`items` 원본 불변.
- 합성 데이터만 사용하고 실제 개인정보·실제 고객 문서·외부 LLM API·네트워크 호출을 기본 경로에 넣지 않는다.
- `fixtures/evaluation*`는 손으로 고치지 않는다. 기준선 수치(36/36, 19/19, 0/17, 36/36, 410/412)를
  바꾸는 작업은 별도 Gate·버전 상승 없이는 하지 않는다.
- 다른 LLM/서브에이전트에게 검토를 맡길 때는 **읽기 전용**으로 지시한다.
- 사용자 답변을 꾸며 내지 않는다. 사용자 위임이 있으면 "전문가 패널 가정"이라고 표시해 기록한다.
- 검증하지 않은 원격 CI·Render·배포·성능을 주장하지 않는다. 로컬 증거와 미확인을 구분한다.
- 사용자가 명시적으로 요청하지 않는 한 `git push`하지 않는다. 기존 사용자 변경을 덮지 않는다.
- 임시로 받은 도구·바이너리·클론은 커밋 전에 저장소에서 제거한다. 비밀값·로컬 절대 경로를 추적 문서에 쓰지 않는다.

## 1단계 — 컨텍스트 복원과 기준선

1. `docs/LLM_HANDOFF.md` → `AGENTS.md` → `HANDOFF.md` 요약 → `openspec/config.yaml`과
   `openspec/specs/` → 관련 `docs/schema.md`/`rules.md`/`security.md`/`evaluation.md`를 읽는다.
2. `git status -sb`로 브랜치와 미커밋 변경을 확인한다. 사용자 변경이 있으면 건드리지 않는다.
3. 깨끗하면 새 작업 브랜치를 만든다(예: `feat/phase17n-<slug>`).
4. 아래 기준선을 실행하고 실패 없이 통과하는지 확인한다. 실패를 숨긴 채 기능을 시작하지 않는다.

```bash
python -m pytest -q
python tools/generate_dataset.py --check
python -m app.evaluate --dataset fixtures/evaluation --report artifacts/evaluation_report.json
python -m app.evaluate --dataset fixtures/evaluation_layout2 --report artifacts/evaluation_report_evaluation_layout2.json
```

## 2단계 — Ouroboros Path B 인터뷰 기록

MCP `ouroboros_interview`가 실제로 호출 가능하면 Path A를 쓴다. 없으면 아래 Path B를 따르고,
기록을 `docs/interviews/YYYY-MM-DD-<slug>.md`에 남긴다.

1. **사전 스캔(`[from-code]`):** 요청과 관련된 코드·문서를 읽고, 실제로 확인한 사실을 파일 경로와 함께
   표로 적는다. 확인하지 않은 추측은 `[from-code]`로 적지 않는다.
2. **소크라테스 질문:** 가장 큰 모호성부터 하나씩 질문을 만들고, 사용자가 위임했다면 전문가 패널이
   결정한 값과 근거를 적는다. 사용자에게 물어야 할 사람 판단(범위·수용 기준·Gate 결정)을 임의로
   사용자 의견처럼 쓰지 않는다.
3. **모호성 원장(Ambiguity ledger):** 최소한 `범위`, `제약`, `결과물`, `검증`, `비범위/위험` 트랙을
   유지한다. 각 트랙의 초기 모호성 → 결정 후 상태 → 남은 위험을 표로 남긴다.
4. **Refine gate:** 결정을 `Decision / Reasoning / Constraints / Out of scope / Codebase context`로
   구조화한다. 자유 서술 답변이 없으면 위임 사실과 전문가 가정을 구분해 적는다.
5. **Seed-ready Acceptance Guard:** `closer`, `contrarian`, `gap_hunter`를 각각 A(제품·검토 운영),
   B(보안·신뢰성·정직성), C(QA·평가·프로세스) 전문가 검토로 매핑한다. High 지적은 구현·기록에 반영하거나
   기각 이유를 남긴다.
6. **Restate gate:** 한 문장 `goal:`로 목표를 다시 쓰고, 패널이 범위·수용 기준과 일치하는지 확인한다.
   사용자 위임이 없으면 여기서 멈추고 사용자 승인을 기다린다.

## 3단계 — OpenSpec 제안

1. `openspec list --specs`와 `openspec list`로 기존 기준선·활성 변경을 확인한다.
2. `openspec new change <kebab-name>`으로 변경을 만들고 `openspec status --change <name> --json`과
   `openspec instructions <artifact> --change <name> --json`을 따른다.
3. 외부 동작이 바뀌면 `proposal.md`, `specs/<capability>/spec.md`(ADDED/MODIFIED), `design.md`,
   `tasks.md`를 작성한다. 요구는 SHALL/MUST, 시나리오는 `#### Scenario:` + WHEN/THEN, 요구 설명은 500자 이하.
   각 시나리오는 리뷰 문서에서 실제 pytest 테스트 이름과 매핑한다.
4. 순수 문서·도구·인수인계 변경처럼 동작 계약이 안 바뀌면 `.openspec.yaml`에 `skip_specs: true`를 두고
   가짜 요구사항을 만들지 않는다. proposal/design/tasks는 그대로 남긴다.
5. `openspec validate --all --strict`를 통과시킨다.

## 4단계 — A/B/C 읽기 전용 병렬 교차 검증

세 전문가를 가능하면 병렬 서브에이전트로 실행한다. 각 브리프에 저장소 경로, 실제 확인한 코드 사실,
계획 범위, 산출물을 적고 "파일을 수정하지 말 것"을 명시한다.

- **A. 제품·검토 운영/온보딩:** 사용자·검토자·다음 LLM이 실제로 겪는 혼란, 누락된 흐름, 과한 범위.
- **B. 보안·신뢰성·정직성:** 권한·입력 한도·동시성·정보 노출·불변 계약 약화·과장 주장·비밀/경로 노출.
- **C. QA·평가·프로세스:** 마이그레이션·회귀 테스트·평가 격리·문서/수치 가드·동기화 체크리스트·OpenSpec 규칙.

각 전문가에게 `verdict(PASS/CONDITIONAL/FAIL)`, High/Medium/Low 지적(파일:줄 근거), 수용 기준을 요구한다.
결과는 실시간으로 스펙·설계·태스크·코드에 반영하고, 채택·기각 이유를 `docs/reviews/phase-XX.md`에 남긴다.
번호는 기존 `phase-*.md`와 겹치지 않게 다음 접미사(17-L 다음 17-M 등)를 쓰고 18~20은 피한다.

## 5단계 — 적용과 문서 동기화

1. `tasks.md`를 위에서 아래로 구현하고, 각 태스크는 지정된 테스트·명령·관찰 결과로 검증한 뒤에만 `[x]`로 바꾼다.
2. 새 동작에는 회귀 테스트를 같은 변경에 추가한다(예: `tests/test_consistency.py`). 기존 계약 가드
   (`tests/test_contracts.py`, `tests/test_packaging.py`)도 약화하지 않는다.
3. 계약이 바뀌면 `docs/schema.md`, `docs/rules.md`, `docs/security.md`, 관련 ADR·결정 문서를 코드에 맞춘다.
4. 테스트 수가 바뀌면 `README.md`, `HANDOFF.md`(3곳), `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md`,
   `docs/NEXT_PHASES_HANDOFF.md`, `docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md`,
   `docs/LLM_HANDOFF.md`를 동기화한다.
5. 새 페이즈 리뷰를 추가하면 `tests/test_packaging.py`의 정확한 리뷰 목록, `HANDOFF.md` DoD,
   seed 상태와 가드, `docs/LLM_HANDOFF.md`를 함께 갱신한다.
6. OpenSpec 변경이 완료되면 `openspec archive <name> --yes`로 아카이브하고, 문서의 변경 경로를
   `openspec/changes/archive/...`로 갱신한 뒤 `openspec validate --all --strict`를 다시 실행한다.
   활성 변경이 없으면 `openspec/specs/` 기준선만 남는다.

## 6단계 — 최종 검증

```bash
ruff format --check .
ruff check .
python -m pytest -q
python tools/generate_dataset.py --check
python -m app.evaluate --dataset fixtures/evaluation --report artifacts/evaluation_report.json
python -m app.evaluate --dataset fixtures/evaluation_layout2 --report artifacts/evaluation_report_evaluation_layout2.json
openspec validate --all --strict
git diff --check
```

- 기대값: 테스트 수는 문서·seed와 일치, 두 평가 모두 `document_em=1.0`, `hold_recall=1.0 (19/19)`,
  `false_hold_rate=0.0 (0/17)`, `rule_match=1.0`, `evidence_validity=0.995`, 회귀 0.
- `git status --short -- fixtures tools/generate_dataset.py app/evaluate.py app/version.py`로 평가 자산을
  건드리지 않았음을 확인한다.
- `git diff`를 검토해 임시 폴더·로컬 절대 경로·비밀값·실제 데이터·불필요한 생성물이 없는지 확인한다.

## 7단계 — 커밋과 인수

- 의도한 파일만 `git add`하고 `feat(phaseXX): ...` 또는 `docs(phaseXX): ...`로 로컬 커밋한다.
- `git status -sb`가 깨끗한지 확인한다. **사용자가 요청하지 않으면 push하지 않는다.**
- 최종 보고에는 바뀐 것, A/B/C 발견과 채택·기각, 실행한 검증과 실제 결과, 커밋/브랜치,
  원격 미검증 같은 한계를 적는다.
- 인터뷰 스킬의 상태 표시가 필요하면 마지막 줄을 `◆ <current state> → next: <recommended action>`로 쓴다.
