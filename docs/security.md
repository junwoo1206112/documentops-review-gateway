# 보안·데이터 정책

## 1. 데이터 정책

- 저장소·테스트·데모에 **실제 고객 문서를 넣지 않는다.** 모든 문서는 `tools/generate_dataset.py`가 만든 합성 문서다.
- 거래처명·문서번호·금액·날짜는 모두 생성기가 만든 가상 값이다. 실존 회사·개인과 일치해도 우연이다.
- 주민등록번호·계좌번호·전화번호·이메일 필드는 스키마에 존재하지 않는다.
- `.env`·DB 파일·업로드 원문은 커밋하지 않는다(`.gitignore`).
- 외부 LLM API 키를 요구하지 않는다. CI에 비밀키를 넣지 않는다.

## 2. 위협 모델 (MVP 범위)

| 위협 | 대응 |
|---|---|
| 악성 파일 업로드 | `.txt`만 허용, UTF-8 디코딩 실패 시 415, 파일 바이트는 `MAX_UPLOAD_BYTES`로 제한. HTTP 본문은 `MAX_UPLOAD_BYTES + 64 KiB` 상한으로 Content-Length와 스트림 카운트를 모두 검사하고, 파일 크기는 라우트·`ingest_bytes`에서 다시 검사한다 |
| 저장형 XSS | Jinja2 자동 이스케이프, 원문을 HTML로 렌더링하지 않음, CSP `default-src 'none'`(스크립트 허용 안 함) |
| 감사 이력 변조 | 애플리케이션에 UPDATE/DELETE 경로 없음 + SQLite 트리거가 UPDATE/DELETE를 차단(append-only) |
| 동시 수정 덮어쓰기 | 문서 쓰기(수정·재검증·판정)는 `status`+`revision` 조건부 UPDATE로 실행하고, 오래된 요청은 409 `E_CONFLICT`로 롤백한다 |
| 자동 승인 오용 | 승인·반려 API가 사람 별칭·사유를 요구, 상태 전이표로 `HOLD → APPROVED` 차단 |
| 요청 폭주 | `/api`와 상태 변경 HTML 경로에 분당 요청 제한(기본 120), 초과 시 429 + `Retry-After`. `TRUST_PROXY_HEADERS=true`는 체인의 마지막 `X-Forwarded-For` 홉을 사용한다 |
| 인증 없는 폼·API의 무단 호출/CSRF | `PUBLIC_DEMO_READ_ONLY=true` 공개 모드는 모든 상태 변경 HTTP 메서드를 403으로 차단한다. 상호작용형 공개 배포는 세션+CSRF/권한(P-006) 후에만 허용한다 |
| 비밀정보 노출 | 오류 응답에 스택·경로를 넣지 않음, 500은 일반 메시지만 |

## 3. 명시적 비목표

- 로그인·권한·멀티테넌시. `reviewer_alias`는 자유 입력 별칭이며 인증 수단이 아니다.
- 실제 이메일·결제·ERP 전송. 승인은 DB 상태 변경까지만 수행한다.
- 개인정보 처리, 실제 문서 보관, 감사 로그의 외부 보관(immutable storage).
- 악성 파일 정적 분석, 바이러스 스캔.

## 4. 데모 공개 시 고지

- 화면과 README에 **합성 데이터**임을 표시한다.
- SQLite는 재시작 시 초기화될 수 있다고 명시한다.
- 별칭 기반 판정은 인증된 승인이 아님을 명시한다.

## 5. 배포·검증

- 컨테이너는 `appuser`(uid 10001) 비루트 사용자로 실행하고, `/app/data`만 쓰기 가능하게 둔다.
- `HEALTHCHECK`가 `/api/health`를 호출한다. 이 엔드포인트는 SQLite에 `SELECT id, status FROM documents LIMIT 1`을 실행하므로
  DB 파일 손상·권한·스키마 문제가 있으면 503을 반환하고, `docker compose ps`에서 unhealthy로 보인다.
  실패 본문에는 내부 경로·예외 문자열을 넣지 않는다.
- `.dockerignore`가 `.env`, `docs/`, `tests/`, 로컬 DB·아티팩트를 이미지에서 제외한다.
- 외부 LLM API·비밀키·실제 문서는 이미지와 CI 어디에도 넣지 않는다.
- Render Blueprint는 `render.yaml`에 고정한다. SQLite 지속성이 필요하면 유료 persistent disk 또는 Postgres 전환을 별도 결정한다. 읽기 전용 공개 데모는 DB 초기화돼도 보안 계약이 유지된다.

