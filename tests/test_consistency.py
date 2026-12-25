"""Phase 17-L: 수정 일관성, 낙관적 동시성, 이력 가시성, 업로드/요청 한도 회귀 테스트."""

from __future__ import annotations

import asyncio
import json
import sqlite3
import threading
from dataclasses import replace
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from starlette.requests import Request

import app.services.review as review_module
from app.config import Settings
from app.db import Database
from app.errors import ConflictError
from app.main import (
    UPLOAD_OVERHEAD_BYTES,
    BodySizeLimitMiddleware,
    RateLimitMiddleware,
    create_app,
)

BASE = """[거래명세서]
거래처: {vendor}
문서번호: {docno}
작성일자: {date}

품목명                수량        단가          금액
{row}

공급가액: {supply}
부가세: {vat}
총액: {total}
"""

DEFAULT_ROW = "테스트 볼트            10        1,000       10,000"


def make_document(
    *,
    vendor: str = "가온상사",
    docno: str = "TX-2026-5001",
    date: str = "2026-06-01",
    row: str = DEFAULT_ROW,
    supply: str = "10,000",
    vat: str = "1,000",
    total: str = "11,000",
    extra: str = "",
) -> str:
    return (
        BASE.format(
            vendor=vendor,
            docno=docno,
            date=date,
            row=row,
            supply=supply,
            vat=vat,
            total=total,
        )
        + extra
    )


def upload(client: TestClient, text: str, name: str = "doc.txt") -> dict[str, Any]:
    response = client.post(
        "/api/documents", files={"file": (name, text.encode("utf-8"), "text/plain")}
    )
    assert response.status_code == 201, response.text
    return response.json()


def correct(client: TestClient, document_id: str, **payload: Any):
    body: dict[str, Any] = {
        "path": "vendor",
        "value": "가온상사",
        "excerpt": "가온상사",
        "reviewer_alias": "reviewer-a",
        "reason": "원문 표기 대조",
    }
    body.update(payload)
    return client.post(f"/api/documents/{document_id}/corrections", json=body)


def padded_document(limit: int) -> bytes:
    base = make_document().encode("utf-8")
    remaining = limit - len(base)
    prefix = "\n※ ".encode()
    assert remaining > len(prefix) + 2
    padding = prefix + b"x" * (remaining - len(prefix) - 1) + b"\n"
    data = base + padding
    assert len(data) == limit
    return data


# ------------------------------------------------------------------ effective values


def test_corrected_vendor_and_total_are_effective_in_list(client: TestClient) -> None:
    extra = "※ 정정 전 표기 11,000\n"
    created = upload(client, make_document(vendor="가온상사(주)", total="11,100", extra=extra))
    document_id = created["document"]["id"]
    assert created["document"]["status"] == "HOLD"

    vendor = correct(client, document_id)
    assert vendor.status_code == 201, vendor.text
    total = correct(
        client,
        document_id,
        path="total",
        value="11,000",
        excerpt="11,000",
        reason="정정 전 표기와 대조",
    )
    assert total.status_code == 201, total.text
    body = total.json()
    assert body["document"]["status"] == "PENDING_REVIEW"
    assert body["document"]["revision"] == 2

    original = next(field for field in body["fields"] if field["path"] == "vendor")
    effective = next(field for field in body["effective_fields"] if field["path"] == "vendor")
    assert original["value"] == "가온상사(주)"
    assert original["corrected"] is False
    assert effective["value"] == "가온상사"
    assert effective["corrected"] is True

    listed = client.get("/api/documents").json()["items"][0]
    assert listed["vendor"] == "가온상사"
    assert listed["total"] == "11,000"
    assert listed["doc_no"] == "TX-2026-5001"
    assert listed["status"] == "PENDING_REVIEW"

    html = client.get("/").text
    assert "가온상사(주)" not in html
    assert "11,100" not in html
    assert "가온상사" in html
    assert "11,000" in html


def test_corrected_doc_no_drives_detail_list_and_duplicate_detection(client: TestClient) -> None:
    text = make_document(docno="BAD", extra="참조번호 TX-2026-7001\n")
    created = upload(client, text, "first.txt")
    document_id = created["document"]["id"]
    assert created["document"]["status"] == "HOLD"
    assert [issue["rule_id"] for issue in created["issues"]] == ["INVALID_DOC_NO"]
    assert created["document"]["doc_no"] is None

    fixed = correct(
        client, document_id, path="doc_no", value="TX-2026-7001", excerpt="TX-2026-7001"
    )
    assert fixed.status_code == 201, fixed.text
    body = fixed.json()
    assert body["document"]["status"] == "PENDING_REVIEW"
    assert body["document"]["doc_no"] == "TX-2026-7001"
    assert body["document"]["revision"] == 1

    listed = next(
        item for item in client.get("/api/documents").json()["items"] if item["id"] == document_id
    )
    assert listed["doc_no"] == "TX-2026-7001"
    assert "TX-2026-7001" in client.get("/").text

    duplicate = upload(client, make_document(docno="TX-2026-7001"), "second.txt")
    assert duplicate["document"]["status"] == "HOLD"
    assert [issue["rule_id"] for issue in duplicate["issues"]] == ["DUPLICATE_DOCUMENT"]
    assert duplicate["document"]["duplicate_of"] == document_id


def test_corrected_doc_no_collision_is_hold_until_original_is_rejected(client: TestClient) -> None:
    first = upload(client, make_document(docno="TX-2026-5001"), "one.txt")
    second = upload(
        client,
        make_document(docno="TX-2026-5002", extra="참조번호 TX-2026-5001\n"),
        "two.txt",
    )
    second_id = second["document"]["id"]
    assert second["document"]["status"] == "PENDING_REVIEW"

    collided = correct(
        client, second_id, path="doc_no", value="TX-2026-5001", excerpt="TX-2026-5001"
    )
    assert collided.status_code == 201, collided.text
    body = collided.json()
    assert body["document"]["status"] == "HOLD"
    assert body["document"]["duplicate_of"] == first["document"]["id"]
    assert [issue["rule_id"] for issue in body["issues"]] == ["DUPLICATE_DOCUMENT"]

    rejected = client.post(
        f"/api/documents/{first['document']['id']}/decision",
        json={"decision": "REJECT", "reviewer_alias": "reviewer-a", "reason": "중복 원본 정리"},
    )
    assert rejected.status_code == 200

    revalidated = client.post(f"/api/documents/{second_id}/revalidate")
    assert revalidated.status_code == 200
    assert revalidated.json()["document"]["status"] == "PENDING_REVIEW"
    assert revalidated.json()["document"]["duplicate_of"] is None


def test_existing_db_without_revision_column_migrates_preserving_rows(tmp_path: Path) -> None:
    path = tmp_path / "legacy.db"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE documents (
            id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            raw_text TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            source_kind TEXT NOT NULL DEFAULT 'text',
            status TEXT NOT NULL,
            doc_no TEXT,
            duplicate_of TEXT,
            extractor_version TEXT NOT NULL,
            ruleset_version TEXT NOT NULL,
            received_at TEXT NOT NULL
        );
        INSERT INTO documents VALUES (
            'legacy-1', 'a.txt', 'sha', 'raw', 3, 'text', 'PENDING_REVIEW', NULL,
            NULL, 'deterministic-1.1.0', 'rules-1.0.0', '2026-01-01T00:00:00+00:00'
        );
        """
    )
    connection.commit()
    connection.close()

    db = Database(path)
    db.initialize()
    db.initialize()

    with db.read() as connection:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(documents)")}
        row = connection.execute("SELECT id, revision FROM documents").fetchone()
    assert "revision" in columns
    assert row["id"] == "legacy-1"
    assert row["revision"] == 0


def test_revalidate_with_same_status_still_increments_revision(client: TestClient) -> None:
    created = upload(client, make_document())
    document_id = created["document"]["id"]
    assert created["document"]["revision"] == 0

    first = client.post(f"/api/documents/{document_id}/revalidate")
    assert first.status_code == 200
    assert first.json()["document"]["status"] == "PENDING_REVIEW"
    assert first.json()["document"]["revision"] == 1

    second = client.post(f"/api/documents/{document_id}/revalidate")
    assert second.status_code == 200
    assert second.json()["document"]["revision"] == 2


def test_json_writes_are_not_bounded_by_upload_file_limit(settings: Settings) -> None:
    writer = create_app(settings)
    with TestClient(writer) as client:
        created = upload(client, make_document(vendor="가온상사(주)"), "json-write.txt")
        document_id = created["document"]["id"]

    tight = replace(settings, max_upload_bytes=64)
    reader = create_app(tight)
    with TestClient(reader) as client:
        corrected = correct(client, document_id, expected_revision=0)
        assert corrected.status_code == 201, corrected.text
        approved = client.post(
            f"/api/documents/{document_id}/decision",
            json={
                "decision": "APPROVE",
                "reviewer_alias": "reviewer-a",
                "reason": "파일 한도보다 큰 JSON 쓰기도 허용된다",
                "expected_revision": 1,
            },
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["document"]["status"] == "APPROVED"


# ------------------------------------------------------------------ concurrency / revision


def test_stale_expected_revision_is_rejected_without_side_effects(
    client: TestClient, settings: Settings
) -> None:
    created = upload(client, make_document(vendor="가온상사(주)"))
    document_id = created["document"]["id"]
    assert created["document"]["revision"] == 0

    first = correct(client, document_id, expected_revision=0)
    assert first.status_code == 201, first.text
    assert first.json()["document"]["revision"] == 1
    audit_before = len(first.json()["audit"])

    stale_correction = correct(
        client,
        document_id,
        path="total",
        value="11,000",
        excerpt="11,000",
        expected_revision=0,
    )
    assert stale_correction.status_code == 409
    assert stale_correction.json()["error"]["code"] == "E_CONFLICT"

    stale_revalidate = client.post(
        f"/api/documents/{document_id}/revalidate", json={"expected_revision": 0}
    )
    assert stale_revalidate.status_code == 409

    stale_decision = client.post(
        f"/api/documents/{document_id}/decision",
        json={
            "decision": "APPROVE",
            "reviewer_alias": "reviewer-a",
            "reason": "승인",
            "expected_revision": 0,
        },
    )
    assert stale_decision.status_code == 409
    assert stale_decision.json()["error"]["code"] == "E_CONFLICT"

    detail = client.get(f"/api/documents/{document_id}").json()
    assert detail["document"]["status"] == "PENDING_REVIEW"
    assert detail["document"]["revision"] == 1
    assert len(detail["corrections"]) == 1
    assert detail["decisions"] == []
    assert len(detail["audit"]) == audit_before

    approved = client.post(
        f"/api/documents/{document_id}/decision",
        json={
            "decision": "APPROVE",
            "reviewer_alias": "reviewer-a",
            "reason": "승인",
            "expected_revision": 1,
        },
    )
    assert approved.status_code == 200
    assert approved.json()["document"]["revision"] == 2

    db = Database(settings.db_path)
    with db.read() as connection:
        correction_count = connection.execute(
            "SELECT COUNT(*) FROM field_corrections WHERE document_id = ?", (document_id,)
        ).fetchone()[0]
        decision_count = connection.execute(
            "SELECT COUNT(*) FROM review_decisions WHERE document_id = ?", (document_id,)
        ).fetchone()[0]
    assert correction_count == 1
    assert decision_count == 1


def test_concurrent_decisions_only_one_wins(
    client: TestClient, app, monkeypatch, demo_bytes
) -> None:
    created = upload(client, demo_bytes("DEMO-0001.txt").decode("utf-8"), "DEMO-0001.txt")
    document_id = created["document"]["id"]
    service = app.state.service

    barrier = threading.Barrier(2)
    real_assert_transition = review_module.assert_transition

    def synced_assert_transition(source: str, target: str) -> None:
        if source == "PENDING_REVIEW":
            barrier.wait(timeout=5)
        real_assert_transition(source, target)

    monkeypatch.setattr(review_module, "assert_transition", synced_assert_transition)

    outcomes: list[str] = []
    lock = threading.Lock()

    def run(decision: str) -> None:
        try:
            service.decide(
                document_id,
                decision=decision,
                reviewer_alias=f"reviewer-{decision.lower()}",
                reason="동시 판정 테스트",
            )
            outcome = "ok"
        except ConflictError:
            outcome = "conflict"
        with lock:
            outcomes.append(outcome)

    threads = [threading.Thread(target=run, args=(decision,)) for decision in ("APPROVE", "REJECT")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert sorted(outcomes) == ["conflict", "ok"]
    detail = client.get(f"/api/documents/{document_id}").json()
    assert detail["document"]["status"] in {"APPROVED", "REJECTED"}
    assert detail["document"]["revision"] == 1
    assert len(detail["decisions"]) == 1
    assert [event["event_type"] for event in detail["audit"]].count("DECISION_RECORDED") == 1


def test_concurrent_corrections_only_one_wins(
    client: TestClient, app, monkeypatch, demo_bytes, settings: Settings
) -> None:
    text = make_document(vendor="가온상사(주)", docno="TX-2026-5009", extra="정정 전 11,000\n")
    created = upload(client, text, "concurrent.txt")
    document_id = created["document"]["id"]
    assert created["document"]["status"] == "HOLD"
    service = app.state.service

    barrier = threading.Barrier(2)
    real_process = service._process

    def synced_process(*args, **kwargs):
        barrier.wait(timeout=5)
        return real_process(*args, **kwargs)

    monkeypatch.setattr(service, "_process", synced_process)

    outcomes: list[str] = []
    lock = threading.Lock()

    def run(payload: dict[str, Any]) -> None:
        try:
            service.record_correction(document_id, **payload)
            outcome = "ok"
        except ConflictError:
            outcome = "conflict"
        with lock:
            outcomes.append(outcome)

    raw = created["raw_text"]
    total_excerpt_pos = raw.rindex("11,000")
    payloads = [
        {
            "path": "vendor",
            "value": "가온상사",
            "excerpt": "가온상사",
            "reviewer_alias": "reviewer-a",
            "reason": "거래처 대조",
        },
        {
            "path": "total",
            "value": 11000,
            "excerpt": "11,000",
            "char_start": total_excerpt_pos,
            "char_end": total_excerpt_pos + len("11,000"),
            "reviewer_alias": "reviewer-b",
            "reason": "총액 대조",
        },
    ]
    threads = [threading.Thread(target=run, args=(payload,)) for payload in payloads]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert sorted(outcomes) == ["conflict", "ok"]
    db = Database(settings.db_path)
    with db.read() as connection:
        corrections = connection.execute(
            "SELECT COUNT(*) FROM field_corrections WHERE document_id = ?", (document_id,)
        ).fetchone()[0]
    assert corrections == 1
    detail = client.get(f"/api/documents/{document_id}").json()
    assert detail["document"]["revision"] == 1
    assert len(detail["corrections"]) == 1
    assert [event["event_type"] for event in detail["audit"]].count("CORRECTION_RECORDED") == 1


# ------------------------------------------------------------------ history visibility / UI


def test_correction_history_survives_approval_and_hides_forms(client: TestClient) -> None:
    created = upload(client, make_document(vendor="가온상사(주)"))
    document_id = created["document"]["id"]
    fixed = correct(client, document_id)
    assert fixed.status_code == 201

    before = client.get(f"/documents/{document_id}").text
    assert "필드 수정 이력" in before
    assert "수정하고 재검증" in before

    approved = client.post(
        f"/api/documents/{document_id}/decision",
        json={"decision": "APPROVE", "reviewer_alias": "reviewer-a", "reason": "승인"},
    )
    assert approved.status_code == 200
    html = client.get(f"/documents/{document_id}").text
    assert "필드 수정 이력" in html
    assert "가온상사(주) → 가온상사" in html
    assert "원문 표기 대조" in html
    assert "수정하고 재검증" not in html
    assert f'action="/documents/{document_id}/corrections"' not in html
    assert f'action="/documents/{document_id}/decision"' not in html


def test_read_only_demo_shows_history_but_not_forms(settings: Settings) -> None:
    writer = create_app(settings)
    with TestClient(writer) as client:
        created = upload(client, make_document(vendor="가온상사(주)"), "corrected.txt")
        document_id = created["document"]["id"]
        assert correct(client, document_id).status_code == 201

    reader = create_app(replace(settings, public_demo_read_only=True))
    with TestClient(reader) as client:
        html = client.get(f"/documents/{document_id}").text
        assert "필드 수정 이력" in html
        assert "가온상사(주) → 가온상사" in html
        assert "공개 데모에서는 판정할 수 없습니다" in html
        assert f'action="/documents/{document_id}/corrections"' not in html
        assert f'action="/documents/{document_id}/decision"' not in html


def test_correction_form_disambiguates_repeated_quote_with_span(client: TestClient) -> None:
    text = make_document(vat="900", extra="※ 정정 부가세 1,000\n")
    created = upload(client, text)
    document_id = created["document"]["id"]
    assert [issue["rule_id"] for issue in created["issues"]] == ["LINE_TOTAL_MISMATCH"]
    raw = created["raw_text"]
    start = raw.rindex("1,000")
    end = start + len("1,000")

    ambiguous = correct(
        client,
        document_id,
        path="vat",
        value="1,000",
        excerpt="1,000",
        reason="부가세 정정",
    )
    assert ambiguous.status_code == 422
    assert "여러 번" in ambiguous.json()["error"]["message"]

    response = client.post(
        f"/documents/{document_id}/corrections",
        data={
            "path": "vat",
            "value": "1,000",
            "excerpt": "1,000",
            "char_start": str(start),
            "char_end": str(end),
            "reviewer_alias": "reviewer-a",
            "reason": "주석의 정정 부가세 인용",
            "expected_revision": "0",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    detail = client.get(f"/api/documents/{document_id}").json()
    assert detail["document"]["status"] == "PENDING_REVIEW"
    vat = next(field for field in detail["effective_fields"] if field["path"] == "vat")
    assert vat["value"] == 1000
    assert detail["raw_text"][vat["char_start"] : vat["char_end"]] == "1,000"


def test_stale_html_form_submission_returns_409(client: TestClient) -> None:
    created = upload(client, make_document())
    document_id = created["document"]["id"]
    assert created["document"]["revision"] == 0

    changed = correct(client, document_id, path="vendor", value="가온상사", excerpt="가온상사")
    assert changed.status_code == 201
    assert changed.json()["document"]["revision"] == 1

    response = client.post(
        f"/documents/{document_id}/decision",
        data={
            "decision": "APPROVE",
            "reviewer_alias": "reviewer-a",
            "reason": "오래된 화면에서 승인",
            "expected_revision": "0",
        },
    )
    assert response.status_code == 409
    assert "문서가 변경되었습니다" in response.text
    assert 'name="expected_revision" value="1"' in response.text
    detail = client.get(f"/api/documents/{document_id}").json()
    assert detail["document"]["status"] == "PENDING_REVIEW"
    assert detail["decisions"] == []


def test_superseded_doc_no_is_not_duplicate_after_correction(client: TestClient) -> None:
    created = upload(
        client,
        make_document(docno="TX-2026-5001", extra="개정번호 TX-2026-5002\n"),
        "original.txt",
    )
    document_id = created["document"]["id"]
    fixed = correct(
        client, document_id, path="doc_no", value="TX-2026-5002", excerpt="TX-2026-5002"
    )
    assert fixed.status_code == 201, fixed.text
    assert fixed.json()["document"]["doc_no"] == "TX-2026-5002"

    superseded = upload(client, make_document(docno="TX-2026-5001"), "old-number.txt")
    assert superseded["document"]["status"] == "PENDING_REVIEW"
    assert superseded["issues"] == []

    duplicate = upload(client, make_document(docno="TX-2026-5002"), "new-number.txt")
    assert duplicate["document"]["status"] == "HOLD"
    assert duplicate["document"]["duplicate_of"] == document_id
    assert [issue["rule_id"] for issue in duplicate["issues"]] == ["DUPLICATE_DOCUMENT"]


def test_legacy_stale_doc_no_column_is_overridden_by_correction_history(
    client: TestClient, settings: Settings
) -> None:
    created = upload(
        client,
        make_document(docno="TX-2026-5001", extra="개정번호 TX-2026-5002\n"),
        "legacy.txt",
    )
    document_id = created["document"]["id"]
    raw = created["raw_text"]
    start = raw.index("TX-2026-5002")
    db = Database(settings.db_path)
    with db.transaction() as connection:
        connection.execute(
            """
            INSERT INTO field_corrections (
                document_id, path, from_value_json, to_value_json, evidence_excerpt,
                page, char_start, char_end, row_anchor, reviewer_alias, reason, created_at
            ) VALUES (?, 'doc_no', ?, ?, 'TX-2026-5002', 1, ?, ?, NULL, 'reviewer-a',
                      '레거시 수정 이력', '2026-01-01T00:00:00+00:00')
            """,
            (
                document_id,
                json.dumps("TX-2026-5001"),
                json.dumps("TX-2026-5002"),
                start,
                start + len("TX-2026-5002"),
            ),
        )

    detail = client.get(f"/api/documents/{document_id}").json()
    assert detail["document"]["doc_no"] == "TX-2026-5002"
    listed = next(
        item for item in client.get("/api/documents").json()["items"] if item["id"] == document_id
    )
    assert listed["doc_no"] == "TX-2026-5002"

    old_number = upload(client, make_document(docno="TX-2026-5001"), "old.txt")
    assert old_number["document"]["status"] == "PENDING_REVIEW"
    duplicate = upload(client, make_document(docno="TX-2026-5002"), "new.txt")
    assert duplicate["document"]["status"] == "HOLD"
    assert duplicate["document"]["duplicate_of"] == document_id


def test_item_cell_correction_revalidates_and_keeps_first_extracted_original(
    client: TestClient,
) -> None:
    row = "테스트 볼트 20 30          10        1,000       20,000"
    created = upload(client, make_document(row=row, supply="20,000", vat="2,000", total="22,000"))
    document_id = created["document"]["id"]
    assert created["document"]["status"] == "HOLD"
    assert [issue["rule_id"] for issue in created["issues"]] == ["LINE_TOTAL_MISMATCH"]

    raw = created["raw_text"]
    row_start = raw.index(row)
    row_anchor = row
    pos_20 = raw.index("20", row_start)
    pos_30 = raw.index("30", row_start)

    first = correct(
        client,
        document_id,
        path="items[0].qty",
        value=20,
        excerpt=None,
        char_start=pos_20,
        char_end=pos_20 + 2,
        row_anchor=row_anchor,
        reason="품목명의 세트 수량 인용",
    )
    assert first.status_code == 201, first.text
    first_item = first.json()["effective_items"][0]
    assert first_item["qty"] == 20
    assert first_item["original"]["qty"] == 10
    assert first_item["corrected_fields"] == ["qty"]
    assert first.json()["document"]["status"] == "PENDING_REVIEW"

    second = correct(
        client,
        document_id,
        path="items[0].qty",
        value=30,
        excerpt=None,
        char_start=pos_30,
        char_end=pos_30 + 2,
        row_anchor=row_anchor,
        reason="품목명의 최종 세트 수량 인용",
        expected_revision=1,
    )
    assert second.status_code == 201, second.text
    body = second.json()
    assert body["document"]["status"] == "HOLD"
    assert [issue["rule_id"] for issue in body["issues"]] == ["LINE_TOTAL_MISMATCH"]
    assert body["effective_items"][0]["qty"] == 30
    assert body["effective_items"][0]["original"]["qty"] == 10
    assert len(body["corrections"]) == 2

    html = client.get(f"/documents/{document_id}").text
    assert "원본 10" in html
    assert "행 anchor" in html
    assert "테스트 볼트 20 30" in html


# ------------------------------------------------------------------ upload / body limits


def test_file_at_upload_limit_is_accepted_on_api_and_html(
    settings: Settings, tmp_path: Path
) -> None:
    tiny = replace(settings, db_path=tmp_path / "limit.db", max_upload_bytes=512)
    app = create_app(tiny)
    data = padded_document(512)
    with TestClient(app) as client:
        api = client.post("/api/documents", files={"file": ("limit.txt", data, "text/plain")})
        assert api.status_code == 201, api.text
        assert api.json()["document"]["status"] == "PENDING_REVIEW"

        page = client.post(
            "/upload",
            files={"file": ("limit.txt", data, "text/plain")},
            follow_redirects=False,
        )
        assert page.status_code == 303
        assert client.get("/api/documents").json()["total"] == 2


def test_file_over_upload_limit_is_rejected_without_creating_document(
    settings: Settings, tmp_path: Path
) -> None:
    tiny = replace(settings, db_path=tmp_path / "over.db", max_upload_bytes=512)
    app = create_app(tiny)
    with TestClient(app) as client:
        too_big = padded_document(513)
        api = client.post("/api/documents", files={"file": ("big.txt", too_big, "text/plain")})
        assert api.status_code == 413
        assert api.json()["error"]["code"] == "E_BODY_TOO_LARGE"
        assert "512" in api.json()["error"]["message"]

        page = client.post("/upload", files={"file": ("big.txt", too_big, "text/plain")})
        assert page.status_code == 413
        assert "512" in page.text
        assert client.get("/api/documents").json()["total"] == 0


def test_grossly_oversized_request_body_is_rejected_with_security_headers(
    settings: Settings, tmp_path: Path
) -> None:
    tiny = replace(settings, db_path=tmp_path / "huge.db", max_upload_bytes=512)
    app = create_app(tiny)
    with TestClient(app) as client:
        response = client.post(
            "/api/documents",
            files={
                "file": ("huge.txt", b"A" * (512 + UPLOAD_OVERHEAD_BYTES + 1_000), "text/plain")
            },
        )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "E_BODY_TOO_LARGE"
    assert response.headers["Content-Security-Policy"].startswith("default-src 'none'")
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_invalid_content_length_does_not_bypass_stream_limit() -> None:
    received: list[bytes] = []

    async def downstream(scope, receive, send):
        message = await receive()
        received.append(message.get("body", b""))
        if message.get("more_body"):
            message = await receive()
            received.append(message.get("body", b""))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = BodySizeLimitMiddleware(downstream, max_bytes=10)
    chunks = iter(
        [
            {"type": "http.request", "body": b"x" * 8, "more_body": True},
            {"type": "http.request", "body": b"y" * 8, "more_body": False},
        ]
    )
    sent: list[dict[str, Any]] = []

    async def receive():
        return next(chunks)

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "headers": [(b"content-length", b"-1")],
    }
    asyncio.run(middleware(scope, receive, send))
    assert sent[0]["type"] == "http.response.start"
    assert sent[0]["status"] == 413
    assert json.loads(sent[1]["body"].decode("utf-8"))["error"]["code"] == "E_BODY_TOO_LARGE"
    assert received == [b"xxxxxxxx"]


def test_correction_request_field_lengths_are_bounded(client: TestClient) -> None:
    created = upload(client, make_document(vendor="가온상사(주)"))
    document_id = created["document"]["id"]

    long_excerpt = correct(client, document_id, excerpt="가" * 16_385)
    assert long_excerpt.status_code == 422
    assert long_excerpt.json()["error"]["code"] == "E_VALIDATION"

    long_path = correct(client, document_id, path="x" * 65)
    assert long_path.status_code == 422

    long_value = correct(client, document_id, value="가" * 257)
    assert long_value.status_code == 422

    negative_revision = correct(client, document_id, expected_revision=-1)
    assert negative_revision.status_code == 422


# ------------------------------------------------------------------ rate limit / path exposure


def test_html_write_routes_are_rate_limited_and_keep_security_headers(
    settings: Settings, tmp_path: Path, demo_bytes
) -> None:
    limited = replace(settings, db_path=tmp_path / "limited.db", rate_limit_per_minute=1)
    app = create_app(limited)
    with TestClient(app) as client:
        created = client.post(
            "/api/documents",
            files={"file": ("DEMO-0001.txt", demo_bytes("DEMO-0001.txt"), "text/plain")},
        ).json()
        document_id = created["document"]["id"]
        # 첫 요청은 이미 rate limit 버킷을 1회 사용했다.
        response = client.post(f"/documents/{document_id}/revalidate")
        assert response.status_code == 429
        assert response.headers["Retry-After"].isdigit()
        assert response.headers["Content-Security-Policy"].startswith("default-src 'none'")
        assert response.json()["error"]["code"] == "E_RATE_LIMITED"
        assert client.get("/").status_code == 200


def test_trusted_proxy_uses_rightmost_forwarded_hop() -> None:
    middleware = RateLimitMiddleware(
        app=lambda scope, receive, send: None, limit_per_minute=1, trust_proxy_headers=True
    )

    def forwarded(raw: bytes) -> Request:
        return Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/api/health",
                "headers": [(b"x-forwarded-for", raw)],
                "client": ("10.0.0.1", 1234),
            }
        )

    assert middleware._client_key(forwarded(b"198.51.100.1, 203.0.113.9")) == "203.0.113.9"
    assert middleware._client_key(forwarded(b"203.0.113.9")) == "203.0.113.9"


def test_evaluation_page_does_not_expose_server_artifacts_path(
    client: TestClient, settings: Settings
) -> None:
    html = client.get("/evaluation").text
    assert "아직 리포트가 없습니다" in html
    assert "ARTIFACTS_DIR" in html
    assert str(settings.artifacts_dir) not in html
