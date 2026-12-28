# Ouroboros 인터뷰 기록 — Phase 17-M 다른 LLM을 위한 인수인계·반복 워크플로

- 날짜: 2026-12-26
- 주제: 다음 LLM 세션이 대화 이력 없이도 이 저장소의 상태·불변 계약·검증·변경 절차를 알 수 있게 하는 문서·도구 변경
- 모드: **Path B (MCP 없음)**. 외부 Ouroboros `interview` 스킬의 Path B 방식(사전 스캔, 소크라테스 질문, 모호성 원장,
  Seed-ready Acceptance Guard, Restate gate)을 방법론으로 참고했다. 저장소 밖 경로는 기록하지 않는다.
- 응답 출처 표기:
  - `[from-code]`: 저장소 파일에서 직접 확인한 사실.
  - `[from-user]`(위임): 사용자의 이번 요청 "아까 같은 구현방식으로 다른 LLM이 알 수 있게 구현해라"가
    부여한 범위. 이 세션에서 사람과의 추가 대화로 얻은 답변이 아니라 위임 자체를 근거로 한다.
  - `[from-expert]`: 위임 범위 안에서 A/B/C 전문가 패널과 메인 세션이 정한 설계 판단. 사람의 실시간
    발언으로 표기하지 않는다.
- 권한 경계: 사용자 위임은 이번 저장소의 문서·도구 변경과 OpenSpec 아카이브·로컬 커밋까지다.
  원격 push, 배포, 닫힌 Gate 개방, 애플리케이션 동작 변경은 포함하지 않는다.

## 초기 컨텍스트

사용자 요청: "아까 같은 구현방식으로 다른 LLM이 알 수 있게 구현해라."

해석: 직전 Phase 17-L에서 사용한 방식(OpenSpec 기준선·변경 명세, Ouroboros 인터뷰 기록, 읽기 전용 A/B/C
병렬 교차 검증, 실시간 반영, 전체 검증, 아카이브, 로컬 커밋)을 한 번 더 적용해, 다음 LLM이 이 저장소를
이어받을 때 필요한 진입점과 반복 가능한 절차·가드를 만든다. 애플리케이션 동작은 바꾸지 않는다.

## 사전 스캔 — `[from-code]` 사실

| # | 확인한 사실 | 근거 |
|---|---|---|
| F1 | 다음 세션용 진입점이 `AGENTS.md`, `HANDOFF.md`, `README.md`, `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md`에 흩어져 있고, `HANDOFF.md` 재개 체크리스트는 `AGENTS.md`·OpenSpec 스펙·인터뷰·스킬을 읽기 순서에 넣지 않는다. | `HANDOFF.md` 8절 |
| F2 | `handoff.seed.yaml`의 `resume.read_first`는 `HANDOFF.md`로 시작하고 테스트가 그 첫 항목을 고정한다. | `handoff.seed.yaml`, `tests/test_packaging.py` |
| F3 | `.agents/skills/`에는 OpenSpec CLI가 설치한 벤더 스킬만 있고, 이 저장소의 OpenSpec+인터뷰+A/B/C 절차를 담은 저장소 로컬 스킬은 없다. | `.agents/skills/` |
| F4 | `openspec/config.yaml`의 specs 규칙이 시나리오 매핑 위치를 `docs/reviews/phase-17l.md`로 하드코딩해 다음 변경에 맞지 않는다. | `openspec/config.yaml` |
| F5 | 테스트 수·리뷰 파일 목록·seed 상태는 `tests/test_packaging.py`가 정확한 위치·문자열로 검사한다. 테스트 수 211은 6개 문서와 seed에 동기화되어 있다. | `tests/test_packaging.py`, `docs/reviews/phase-17l.md` |
| F6 | 마지막 원격 증거는 CI run `45897296626`(Phase 17-I)과 Render `4341fb0`(2026-11-27)이며, Phase 17-L/17-M은 push·원격 CI·Render 재검증을 하지 않았다. `ROADMAP_PHASES.md` 상단 문구는 이를 모호하게 적고 있었다. | `HANDOFF.md`, `handoff.seed.yaml`, `docs/ROADMAP_PHASES.md` |
| F7 | 직전 인터뷰 기록에 저장소 밖 절대 경로 2곳이 남아 있었고, `.openspec-tmp/` 임시 OpenSpec 도구 폴더가 gitignore되지 않았다. | `docs/interviews/2026-12-26-review-consistency.md`, `.gitignore` |
| F8 | 문서 전용 변경은 OpenSpec `skip_specs: true`로 델타 스펙 없이 검증·아카이브할 수 있다. 실제로 이번 변경이 strict 검증을 통과했다. | OpenSpec CLI 2.4.2 실행 결과 |

## 소크라테스 질문과 결정 (Refine gate)

| # | 질문 | 경로 | 결정 | 근거 |
|---|---|---|---|---|
| Q1 | "다른 LLM이 알 수 있게"의 산출물은 무엇인가? | `[from-user]` 위임 + `[from-expert]` | 한 파일 진입점 `docs/LLM_HANDOFF.md` + 저장소 로컬 스킬 `.agents/skills/abc-spec-change/SKILL.md` + 드리프트 가드 | F1~F3 |
| Q2 | 앱 동작·API·DB를 바꾸는가? | `[from-user]` 위임 + `[from-code]` | 아니다. 문서·도구 전용이며 `app/`, `fixtures/`, 평가 기준선, 버전 상수는 건드리지 않는다. | 사용자 요청은 인수인계·방법론 재현이 목적 |
| Q3 | 문서 간 우선순위는 무엇인가? | `[from-expert]` | 살아 있는 git/코드/테스트 > `openspec/specs/` > `AGENTS.md` > `LLM_HANDOFF.md` > `HANDOFF.md` > `README.md`. 날짜 문서는 스냅샷으로 표시 | A 검토 |
| Q4 | 반복 절차는 어디에 두는가? | `[from-expert]` | `.agents/skills/abc-spec-change/SKILL.md`에 두고, `.agents/skills/openspec*` 벤더 파일은 편집하지 않는다. | F3, A·C 검토 |
| Q5 | OpenSpec 변경은 스펙 델타가 필요한가? | `[from-code]` | 외부 동작 변경이 없으므로 `skip_specs: true` 문서·도구 변경으로 처리하고 proposal/design/tasks만 둔다. | F8, C 검토 |
| Q6 | 원격 CI/Render·push를 이번에 수행하는가? | `[from-user]` 위임 경계 | 아니다. 로컬 검증만 주장하고, 마지막 원격 기록은 날짜·커밋 범위의 역사 기록으로만 표시한다. push·배포는 하지 않는다. | F6, B 검토 |
| Q7 | 임시 도구와 로컬 경로·비밀값은 어떻게 막는가? | `[from-expert]` | `.openspec-tmp/`를 `.gitignore`에 추가하고 커밋 전 삭제한다. 새 문서에서는 절대 경로·비밀 패턴을 가드 테스트로 거부하고, 직전 인터뷰 기록의 절대 경로 2곳을 정리한다. | F7, B 검토 |
| Q8 | 가드는 얼마나 강하게 두는가? | `[from-expert]` | 존재·현재 테스트 수·핵심 명령·필수 포인터·불변 키워드만 토큰으로 검사한다. 커밋 해시·전체 문장은 고정하지 않고, 정확히 테스트 함수 1개만 추가해 212개를 유지한다. | C 검토 |
| Q9 | 테스트 수 211을 전부 212로 바꾸는가? | `[from-code]` | 아니다. 현재 상태 수치만 갱신하고 `docs/reviews/phase-17l.md`·HANDOFF의 17-L 역사 행·seed의 과거 `155 passed`는 유지한다. | F5, C 검토 |
| Q10 | 시드 `resume.read_first`의 첫 항목은? | `[from-expert]` | 새 진입점에 맞춰 `docs/LLM_HANDOFF.md`를 첫 항목으로 두고 테스트 기대값도 함께 갱신한다. | A·B 검토 |

## 모호성 원장 (Ambiguity ledger)

| 트랙 | 초기 모호성 | 결정 후 상태 | 남은 위험 |
|---|---|---|---|
| 산출물 | "다른 LLM이 알 수 있게"가 문서인지 스킬인지 가드인지 불명확 | 세 가지 모두: 진입점 문서 + 반복 스킬 + 드리프트 가드 | 문서는 스냅샷이므로 다음 변경마다 갱신 필요 |
| 범위 | 앱 동작 변경 포함 여부 | 문서·도구만, `skip_specs: true`, 앱·fixture·버전 불변 | 가드가 토큰 검사라 의미 변화까지는 못 잡음 |
| 진실성 | 원격 검증을 현재 HEAD 증거로 오해할 가능성 | 로컬 검증만 주장, 원격은 날짜·커밋 한정 역사 기록, "미확인" 명시 | 다음 LLM이 push 후 실제 관찰 전에는 성공을 주장하지 않아야 함 |
| 보안 | 임시 바이너리·로컬 경로·비밀값 유입 | `.openspec-tmp/` gitignore + 삭제, 새 문서 누출 가드, 직전 인터뷰 경로 정리 | 기존 `docs/reference/`·`tools/record_demo.py`의 오래된 로컬 경로는 레거시로 남음 |
| 동기화 | 211→212 수치·목록·seed 상태 변경 범위 | 현재 수치만 212로, 역사 수치는 유지. 리뷰 목록·seed 상태·테스트 가드 동시 갱신 | 새 문서 추가 시 가드 목록·DoD 갱신 필요 |
| 권한 | 아카이브·커밋·push 허용 범위 | 같은 구현방식 범위에서 archive + 로컬 커밋까지. push·배포·Gate 개방 없음 | 사용자가 명시적으로 push를 요청하기 전 원격 상태는 불변 |
| 프로세스 | OpenSpec CLI가 PATH에 없음 | 임시 공식 바이너리(2.4.2, 체크섬 확인)로 검증 후 제거. 스킬·문서에 CLI 안내 | CI는 OpenSpec 검증을 실행하지 않음(로컬 가드만) |

## Refine된 결정 요약

- **Decision:** 다음 LLM용 진입점 `docs/LLM_HANDOFF.md`, 반복 워크플로 스킬 `.agents/skills/abc-spec-change/SKILL.md`,
  드리프트 가드 1개(총 212 테스트), 문서·도구 전용 OpenSpec 변경(`skip_specs: true`) 아카이브, 관련 문서 동기화를 수행한다.
- **Reasoning:** 직전 Phase 17-L의 방법을 다음 세션이 대화 없이 재현하려면 진입점·절차·검증·동기화 지점이 한곳에서 보여야 한다.
- **Constraints (user-stated/delegated):** 같은 구현방식(OpenSpec + 인터뷰 + A/B/C 검증 + 검증/아카이브/커밋)을 따른다. 합성 데이터만, 외부 LLM/네트워크 없음, 자동 승인 금지, `HOLD → APPROVED` 금지, append-only 감사, fixture 수동 수정 금지, push 금지.
- **Out of scope:** `app/` 동작 변경, `fixtures/`, 평가 기준선, 버전 상수, CI 워크플로 변경(OpenSpec 검증 CI 추가 포함), 원격 CI/Render 재검증, Phase 18~20 Gate, 레거시 `docs/reference/` 기록 정리.
- **Codebase context (main session verified):** F1~F8.

## Seed-ready Acceptance Guard

`closer`·`contrarian`·`gap_hunter` 관점을 A(지식 전수·온보딩), B(보안·신뢰성·정직성),
C(QA·평가·프로세스) 전문가의 읽기 전용 병렬 검토로 매핑했다.

| 관점 | 초기 판정 | 핵심 지적 | 반영 |
|---|---|---|---|
| A. 지식 전수·온보딩 | 조건부 통과 | `.openspec-tmp/` 바이너리 방치, OpenSpec CLI 부재, `config.yaml`의 `phase-17l.md` 하드코딩, 문서 동기화 정확한 문자열·목록 누락, 진입점 분산, `skip_specs` 안내 부재, 벤더 스킬 편집 위험 | `.openspec-tmp/` gitignore·삭제, CLI 안내, `config.yaml` 일반화, LLM_HANDOFF에 우선순위·정확한 동기화 문자열·CLI·벤더 스킬 주의, `resume.read_first` 갱신, `skip_specs` 절차 명시 |
| B. 보안·신뢰성·정직성 | 조건부 통과 | 직전 인터뷰의 절대 경로 2곳, 새 문서 로컬 경로·비밀 패턴 가드 부재, 원격 검증 문구 모호, no-push/승인 꾸미기 금지의 상위 문서 누락, `.openspec-tmp/` 미차단, 211→212에서 역사 수치 보존 필요 | 인터뷰 경로 정리, 새 문서 누출 정규식 가드, ROADMAP·LLM_HANDOFF 원격 역사 범위 명시, AGENTS·스킬·LLM_HANDOFF에 no-push/읽기 전용/승인 꾸미기 금지, `.gitignore`·가드 추가, 현재 수치만 갱신 |
| C. QA·평가·프로세스 | 조건부 통과 | `skip_specs: true`와 델타 스펙 부재의 정당성 확인, 아카이브 경로 `2026-12-26-add-llm-handoff-workflow`, 정확히 테스트 함수 1개 추가(212), 리뷰 목록·seed 상태·`read_first` 가드 동기화, 커밋 해시 고정 금지, 역사적 211 보존 | open change를 그대로 아카이브, 가드 1개만 추가, 기존 가드 3곳 확장, 해시 비고정 토큰 검사, 역사 수치 유지, `skill_path`·리뷰 목록·seed 상태 동시 갱신 |

- **closer:** 조건부 `seed_ready` → A/B/C High 지적을 모두 반영한 뒤 통과 판정.
- **contrarian:** "`resume.read_first` 첫 항목을 기존 가드 때문에 `HANDOFF.md`로 유지할 것인가?" → 새 진입점 정책에 맞춰
  `docs/LLM_HANDOFF.md`로 바꾸고 테스트를 함께 갱신하는 쪽을 택했다. "기존 `docs/reference/`·`tools/record_demo.py`의
  로컬 경로도 모두 지울 것인가?" → 역사 기록·도구 예시라 이번 범위에서는 레거시로 남기고 LLM_HANDOFF에 모방 금지를 적는다.
- **gap_hunter:** `.openspec-tmp/` 가드, AGENTS.md 테스트 수 가드 추가, `config.yaml` 시나리오 규칙 일반화,
  LLM_HANDOFF/스킬 누출 가드, ROADMAP 원격 문구 명확화를 추가했다.

## Restate gate

> **goal:** 다음 LLM이 대화 이력 없이 `docs/LLM_HANDOFF.md`와 `AGENTS.md`만 읽고 현재 상태·불변 계약·검증 명령을
> 파악하며, `.agents/skills/abc-spec-change/SKILL.md`의 순서(OpenSpec + 인터뷰 + 읽기 전용 A/B/C 검증 + 검증/아카이브/로컬 커밋)로
> 안전하게 다음 변경을 수행할 수 있게 하고, 그 문서·스킬·수치·가드가 서로 어긋나지 않게 유지한다.

A/B/C 패널은 이 문장이 계획·가드·문서 동기화와 일치한다고 확인했다. 사용자 요청 "같은 구현방식으로"에 따라
OpenSpec 아카이브와 로컬 커밋을 수행했다. push·배포·추가 승인은 하지 않았다.

## Seed 요약 (OpenSpec과 연결)

- OpenSpec 변경: `add-llm-handoff-workflow` (문서·도구 전용, `skip_specs: true`, 델타 스펙 없음)
  → 아카이브 `openspec/changes/archive/2026-12-26-add-llm-handoff-workflow/`
- 기준선 스펙: 변경 없음 (`openspec/specs/review-gate/spec.md`, `openspec/specs/document-upload/spec.md` 유지)
- 산출물: `docs/LLM_HANDOFF.md`, `.agents/skills/abc-spec-change/SKILL.md`,
  `docs/reviews/phase-17m.md`, `tests/test_packaging.py` 가드 1개 추가(212 tests), 관련 문서 동기화.

◆ seed-ready → next: 같은 워크플로 스킬로 다음 사용자 요청을 OpenSpec 변경으로 계획·검증·아카이브
