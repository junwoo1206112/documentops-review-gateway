# Design

## Context

Phase 17-L(`dd43aba`)에서 OpenSpec 기준선(`review-gate`, `document-upload`), 아카이브된 변경, Ouroboros Path B 인터뷰 기록, A/B/C 교차 검증 리뷰, `AGENTS.md`, `handoff.seed.yaml`이 생겼다. 그러나 다음 LLM은 어떤 파일을 어떤 순서로 읽고, 어떤 명령을 어떤 기대값으로 실행하며, 변경 후 어떤 문서·가드를 동기화해야 하는지 여러 문서를 오가며 추론해야 한다. 이번 변경은 애플리케이션 동작을 바꾸지 않고, 다음 LLM의 진입 비용과 누락 위험을 줄이는 데 집중한다.

## Goals / Non-Goals

**Goals:**

- 한 파일(`docs/LLM_HANDOFF.md`)에서 현재 상태·검증 기준선·불변 계약·닫힌 Gate·진실 원천·갱신 체크리스트를 얻는다.
- 저장소 로컬 스킬(`.agents/skills/abc-spec-change/SKILL.md`)로 Phase 17-L에서 사용한 절차를 다음 변경에도 반복할 수 있다.
- 문서·스킬의 드리프트를 `tests/test_packaging.py` 가드로 막는다.
- 이번 라운드도 OpenSpec 변경(문서·도구 전용, `skip_specs: true`)·인터뷰 기록·A/B/C 검토·검증·아카이브·커밋 순서로 남긴다.

**Non-Goals:**

- 애플리케이션 코드·API·DB·템플릿 동작 변경
- 기존 `review-gate`·`document-upload` 스펙 변경 또는 평가 fixture/기준선 변경
- Phase 18~20(인증·Postgres·세율), OCR, 실제 LLM, Phase 14-II/15-II Gate 열기
- 원격 CI·Render 재배포 또는 push

## Decisions

### D1. 별도 `docs/LLM_HANDOFF.md`를 단일 진입점으로 둔다

- `AGENTS.md`는 불변 계약과 명령을, `HANDOFF.md`는 전체 인수인계를, `docs/LLM_HANDOFF.md`는 다음 LLM을 위한 짧은 요약·라우팅·갱신 체크리스트를 맡는다.
- `docs/LLM_HANDOFF.md`는 중복을 최소화하고, 상세는 원문 문서 링크로 보낸다. 절대 로컬 경로·비밀값·실제 데이터는 쓰지 않는다.
- 기각 대안: `HANDOFF.md`만 확장(이미 400줄 이상, LLM 진입점으로 김), 별도 파일 없이 README만 고침(검증 명령·갱신 체크리스트가 흩어짐).

### D2. 반복 절차는 `.agents/skills/abc-spec-change/SKILL.md`에 둔다

- `.agents/skills/`는 OpenSpec 초기화 때 생성된 스킬과 같은 위치로, OpenCode 계열 런타임이 프로젝트 스킬로 발견한다.
- 스킬은 "읽기 → 인터뷰 → OpenSpec 제안 → A/B/C 병렬 검토 → 적용·동기화 → 검증 → 아카이브 → 커밋"을 순서대로 적고, 각 단계의 금지 사항과 완료 증거를 명시한다.
- 기각 대안: 외부 Ouroboros 스킬 원문 복사(버전·라이선스 결합, 저장소 맥락 부족), `AGENTS.md`에 절차 전체 삽입(상시 컨텍스트 과다).

### D3. 문서·도구 전용 OpenSpec 변경은 `skip_specs: true`로 처리한다

- 외부 동작이 변하지 않으므로 새 요구사항을 억제한다. OpenSpec 스키마는 프로젝트 동작이 아닌 문서·워크플로 변경도 proposal/design/tasks로 추적하고, `skip_specs: true`로 델타 스펙 부재를 허용한다.
- Phase 번호는 예약된 18~20을 피하고 다음 17-계열 접미사 `17-M`을 사용한다.

### D4. 가드는 "존재·현재 값·핵심 불변"만 확인한다

- `tests/test_packaging.py`는 `docs/LLM_HANDOFF.md`와 스킬 파일 존재, 현재 검증 테스트 수, 핵심 명령, 불변 계약 키워드, 주요 문서 포인터가 들어 있는지 확인한다.
- 문서 전체 문장을 복사해 비교하지 않는다. 드리프트를 잡을 만큼만 단단하게 하고, 정당한 편집은 막지 않는다.
- 기존 가드(테스트 수 6개 문서 동기화, 리뷰 파일 목록 정확 일치, seed 상태)를 그대로 유지하고 새 항목에 맞춰 동기화한다.

### D5. A/B/C 검토는 문서·스킬에도 적용한다

- A(새 LLM 온보딩), B(보안·신뢰성·정직성), C(QA·프로세스)가 읽기 전용으로 계획과 산출물을 검토한다.
- 지적은 실시간 반영하고, 기각한 제안은 이유와 함께 `docs/reviews/phase-17m.md`에 남긴다.

## Risks / Trade-offs

- [문서 중복으로 인한 드리프트] → `docs/LLM_HANDOFF.md`는 요약과 링크 중심으로 유지하고, 테스트 수·상태·명령은 가드 테스트로 동기화한다.
- [가드가 너무 엄격해 문서 편집을 막음] → 특정 테스트 이름·commit 해시를 하드코딩하지 않고 현재 수·핵심 키워드·경로만 확인한다. (테스트 수는 기존 가드와 같은 단일 출처)
- [스킬이 외부 Ouroboros/OpenSpec과 어긋남] → 스킬은 도구 중립적인 절차와 저장소 규칙만 적고, OpenSpec 명령은 설치된 CLI를 쓴다고 명시한다.
- [다음 LLM이 원격 CI/Render 검증을 과장] → "로컬 검증만 주장, 원격은 push 후 확인"을 LLM_HANDOFF와 스킬 가드레일 양쪽에 명시한다.

## Migration Plan

- 애플리케이션·DB·fixture 마이그레이션 없음. 기존 문서에 새 진입점 링크와 Phase 17-M 기록만 추가한다.
- 롤백 시 새 문서·스킬·가드를 제거하면 되고 기존 동작에 영향이 없다.

## Open Questions

없음.
