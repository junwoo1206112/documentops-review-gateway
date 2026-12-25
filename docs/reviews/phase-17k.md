# Phase 17-K 전문가 A·B·C 교차 검증 — Health readiness

대상: `GET /api/health`, Docker/Render 헬스체크, 운영 문서
기준: DB가 응답하지 않으면 플랫폼이 unhealthy를 감지해야 한다.

## 판정 요약

| 관점 | 판정 | 근거 |
|---|---|---|
| A. 제품·운영 | 개선 반영 | 공개 데모/Docker의 health가 프로세스 생존만 확인하고 SQLite 읽기 가능 여부를 보지 않았다. |
| B. 신뢰성 | 개선 반영 | DB 파일 손상·권한 문제가 나도 health 200이면 플랫폼이 재시작하지 않고, 사용자는 500을 보게 된다. |
| C. QA | 개선 반영 | 정상 200 + DB 실패 503, 내부 경로 비노출을 테스트로 고정했다. |

## 실제로 잡힌 결함

| ID | 문제 | 영향 | 조치 | 회귀 방지 |
|---|---|---|---|---|
| P17K-1 | `/api/health`가 정적 JSON만 반환했다. | SQLite가 읽히지 않아도 Render/Docker가 healthy로 판단한다. 장애 복구가 늦어진다. | `Database.ping()`으로 `documents` 테이블의 `id, status`를 읽고, 실패 시 503 `{status:error, database:unavailable}`. | `test_health_reports_503_when_database_is_unavailable` |
| P17K-2 | 실패 응답에 예외 메시지를 넣으면 경로·내부 정보가 노출될 수 있었다. | 보안 문서의 "오류에 내부 정보 없음" 원칙과 충돌. | 503 본문에 `version`·`name`만 포함하고 예외 문자열은 버린다. | 같은 테스트에서 `"secret" not in response.text` |
| P17K-3 | 상태 계약 문서에 health의 DB 필드·503 의미가 없었다. | 운영자가 health 응답을 오해한다. | `docs/schema.md`·`docs/security.md`·README·HANDOFF에 의미를 명시. | 문서 링크·수치 가드 |

## 구현

```text
GET /api/health
  → db.ping() (SELECT id, status FROM documents LIMIT 1)
  → 성공: 200 {"status":"ok","version":"0.1.0","name":"...","database":"ok"}
  → 실패: 503 {"status":"error","database":"unavailable","version":"0.1.0","name":"..."}
```

- Dockerfile의 `HEALTHCHECK`와 Render의 `healthCheckPath`는 HTTP 상태를 보므로, DB 장애 시 자동으로 unhealthy가 된다.
- 공개 읽기 전용 데모도 같은 경로를 쓰므로 DB 초기화 실패가 조기에 드러난다.
- 인증·Postgres·OCR·LLM은 이 변경과 무관하며 Gate는 그대로 닫혀 있다.

## 실행 증거

| 명령/검사 | 결과 |
|---|---|
| `python -m pytest -q` | **182 passed** |
| 정상 health | 200, `database=ok` |
| DB connect 실패 | 503, `database=unavailable`, 예외 문자열 비노출 |
| 두 레이아웃 평가 | 기준선 불변 (36/36, 19/19, 0/17, 410/412) |

## 남은 위험

- readiness 쿼리는 파일 전체 무결성(`PRAGMA integrity_check`)을 검사하지 않는다. 비용 때문에 readiness에는
  최소 쿼리만 사용하고, 정밀 검사는 별도 운영 절차로 남긴다.
- DB 쓰기 가능 여부는 확인하지 않는다. health는 읽기 준비도만 본다.
- Render 무료 인스턴스의 슬립/중단은 health로 막을 수 없다.

