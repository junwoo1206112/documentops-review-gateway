"""패키징·CI·Docker 계약이 실제로 존재하고 최소 요건을 갖췄는지 확인한다."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (PROJECT_ROOT / path).read_text(encoding="utf-8")


def test_pyproject_declares_runtime_and_dev_dependencies() -> None:
    data = tomllib.loads(read("pyproject.toml"))
    project = data["project"]
    assert project["requires-python"] == ">=3.12"
    runtime = " ".join(project["dependencies"])
    for package in ("fastapi", "uvicorn", "jinja2", "pydantic", "python-multipart"):
        assert package in runtime
    dev = " ".join(project["optional-dependencies"]["dev"])
    for package in ("pytest", "httpx", "ruff"):
        assert package in dev
    assert data["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"]


def test_package_data_includes_templates_and_static() -> None:
    data = tomllib.loads(read("pyproject.toml"))
    package_data = data["tool"]["setuptools"]["package-data"]["app"]
    assert any("templates" in pattern for pattern in package_data)
    assert any("static" in pattern for pattern in package_data)


def test_dockerfile_is_non_root_and_healthchecked() -> None:
    dockerfile = read("Dockerfile")
    assert "python:3.12-slim" in dockerfile
    assert "USER appuser" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert "app.asgi:app" in dockerfile
    assert "0.0.0.0" in dockerfile
    assert "fixtures/evaluation_layout2" in dockerfile
    assert "evaluation_report_evaluation_layout2.json" in dockerfile


def test_compose_uses_volume_and_healthcheck() -> None:
    compose = read("docker-compose.yml")
    assert "build: ." in compose
    assert "documentops-data:/app/data" in compose
    assert "healthcheck:" in compose
    assert "8000:8000" in compose


def test_ci_runs_tests_dataset_and_evaluation_without_secrets() -> None:
    workflow = read(".github/workflows/ci.yml")
    assert "python -m pytest" in workflow
    assert "tools/generate_dataset.py --check" in workflow
    assert "app.evaluate" in workflow
    assert "fixtures/evaluation_layout2" in workflow
    assert "artifacts/evaluation_report*.json" in workflow
    assert "upload-artifact" in workflow
    lowered = workflow.lower()
    for forbidden in ("api_key", "secrets.", "openai", "anthropic"):
        assert forbidden not in lowered


def test_env_example_has_no_real_looking_secret() -> None:
    example = read(".env.example")
    assert "sk-" not in example
    assert "API_KEY" not in example


def test_security_policy_states_synthetic_data_and_limits() -> None:
    security = read("docs/security.md")
    assert "합성" in security
    assert "append-only" in security
    assert "자동 승인" in security
    assert "비목표" in security


def test_decision_log_lists_deferred_scope() -> None:
    pending = read("docs/decisions/pending.md")
    for item in ("P-001", "P-002", "P-003", "P-004", "P-005", "P-006"):
        assert item in pending
    assert "OCR" in pending


def test_p001_ocr_gate_packet_keeps_required_decisions_explicit() -> None:
    packet = read("docs/decisions/p001-ocr-gate.md")
    for token in (
        "허용 입력 형식",
        "OCR 엔진·라이선스",
        "실행 위치·전송",
        "최소 품질 임계값",
        "원본 보존·삭제",
        "미결정",
        "자동 `HOLD`",
    ):
        assert token in packet
    assert "현재 릴리스 미도입" in packet


def test_p001_text_only_decision_is_consistent_across_handoff_docs() -> None:
    for path in (
        "docs/adr/0004-text-only-current-release.md",
        "docs/decisions/pending.md",
        "docs/ROADMAP_PHASES.md",
        "HANDOFF.md",
    ):
        assert "텍스트 전용" in read(path), path


def test_security_docs_match_actual_csp_and_readiness_query() -> None:
    security = read("docs/security.md")
    assert "default-src 'none'" in security
    assert "script-src 'self'" not in security
    assert "SELECT id, status FROM documents LIMIT 1" in security
    assert "`SELECT 1`" not in security
    assert "documents" in read("HANDOFF.md")
    assert "SELECT 1" not in read("HANDOFF.md")


def test_correction_scope_docs_match_item_cell_support() -> None:
    rules = read("docs/rules.md")
    adr = read("docs/adr/0003-human-correction.md")
    pending = read("docs/decisions/pending.md")
    assert "품목(`items[]`) 수정은 범위 밖" not in rules
    assert "기존 품목 행의 단일 셀" in rules
    assert "`row_anchor`" in rules
    assert "스칼라 필드 6개만 지원한다" not in adr
    assert "기존 품목 행의 단일 셀" in adr
    assert "행 추가·삭제·재정렬" in adr
    assert "기존 품목 행 단일 셀" in pending


def test_readme_documents_runbook_and_limits() -> None:
    readme = read("README.md")
    for command in (
        "pip install -e",
        "pytest",
        "uvicorn app.asgi:app",
        "python -m app.evaluate",
        "docker compose up --build",
    ):
        assert command in readme
    assert "합성" in readme
    assert "자동 승인" in readme
    assert "DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md" in readme


def test_portfolio_case_study_links_only_to_supported_evidence() -> None:
    study = read("docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md")
    for token in (
        "원문 근거",
        "append-only",
        "36/36",
        "HOLD 재현 19/19",
        "합성 데이터",
        "OCR·이미지/PDF 입력은 현재 릴리스에서 채택하지 않았다",
        "실제 LLM 호출",
        "https://documentops-review-gateway-demo.onrender.com",
        "documentops-demo.webm",
    ):
        assert token in study


def test_phase13_runner_uses_an_isolated_database() -> None:
    runner = read("scripts/run_phase13_screenreader.cmd")
    assert "DOCUMENTS_DB_PATH" in runner
    assert "phase13-" in runner
    assert "--port 8001" in runner


def test_phase13_human_review_is_recorded_as_complete() -> None:
    review = read("docs/reviews/phase-13.md")
    assert "상태: **완료" in review
    assert "사용자 보고 — “전부 들렸고 문제 없음”" in review


def test_artifacts_and_db_are_not_tracked_candidates() -> None:
    gitignore = read(".gitignore")
    assert "artifacts/" in gitignore
    assert "data/*.db" in gitignore
    assert ".env" in gitignore
    assert ".openspec-tmp/" in gitignore


def test_documented_test_counts_match_collected_suite() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-p", "no:warnings"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    assert result.returncode == 0, result.stderr
    match = re.search(r"(\d+) tests? collected", result.stdout)
    assert match is not None, result.stdout[-500:]
    count = int(match.group(1))

    import yaml

    seed = yaml.safe_load(read("handoff.seed.yaml"))
    assert seed["verified"]["tests_passed"] == count
    assert f"**{count} passed**" in read("HANDOFF.md")
    assert f"# {count} passed" in read("README.md")
    assert f"{count} tests" in read("docs/ROADMAP_PHASES.md")
    assert f"`{count} passed`" in read("docs/NEXT_PHASES_HANDOFF.md")
    assert f"{count}개 테스트" in read("docs/reference/DOCUMENTOPS_PORTFOLIO_CASE_STUDY.md")
    assert f"{count} tests" in read("AGENTS.md")
    assert f"{count} passed" in read("docs/LLM_HANDOFF.md")


def test_layout2_report_filename_is_consistent() -> None:
    filename = "evaluation_report_evaluation_layout2.json"
    for path in (
        ".github/workflows/ci.yml",
        "Dockerfile",
        "handoff.seed.yaml",
        "README.md",
        "HANDOFF.md",
        "docs/NEXT_PHASES_HANDOFF.md",
        "docs/evaluation.md",
    ):
        assert filename in read(path), f"{path}에 {filename} 경로가 없습니다"


def test_phase_reviews_exist_for_every_phase() -> None:
    import re

    def phase_key(path: Path) -> tuple[int, str]:
        match = re.fullmatch(r"phase-(\d+)(.*)\.md", path.name)
        assert match is not None
        return int(match.group(1)), match.group(2)

    reviews = sorted(
        (PROJECT_ROOT / "docs" / "reviews").glob("phase-*.md"),
        key=phase_key,
    )
    assert [path.name for path in reviews] == [
        "phase-0.md",
        "phase-1.md",
        "phase-2.md",
        "phase-3.md",
        "phase-4.md",
        "phase-5.md",
        "phase-6.md",
        "phase-7.md",
        "phase-8.md",
        "phase-9.md",
        "phase-10.md",
        "phase-11.md",
        "phase-12.md",
        "phase-13.md",
        "phase-14.md",
        "phase-15.md",
        "phase-17.md",
        "phase-17i.md",
        "phase-17j.md",
        "phase-17k.md",
        "phase-17l.md",
        "phase-17m.md",
    ]


def test_llm_handoff_and_workflow_skill_stay_current() -> None:
    import yaml

    seed = yaml.safe_load(read("handoff.seed.yaml"))
    status = seed["status"]
    tests_passed = seed["verified"]["tests_passed"]
    handoff = read("docs/LLM_HANDOFF.md")
    skill_path = ".agents/skills/abc-spec-change/SKILL.md"
    skill = read(skill_path)

    assert (PROJECT_ROOT / skill_path).is_file()
    assert status in handoff
    assert f"{tests_passed} passed" in handoff
    assert "git log" in handoff
    assert "기준일 스냅샷" in handoff

    commands = (
        "python -m pytest -q",
        "python tools/generate_dataset.py --check",
        "python -m app.evaluate --dataset fixtures/evaluation --report artifacts/evaluation_report.json",
        "python -m app.evaluate --dataset fixtures/evaluation_layout2 --report artifacts/evaluation_report_evaluation_layout2.json",
        "ruff format --check .",
        "ruff check .",
        "openspec validate --all --strict",
    )
    for command in commands:
        assert command in handoff, f"LLM_HANDOFF.md missing command: {command}"
        assert command in skill, f"workflow skill missing command: {command}"

    for token in (
        "자동 승인",
        "HOLD",
        "APPROVED",
        "MISSING_EVIDENCE",
        "append-only",
        "effective_fields",
        "effective_items",
        "fixtures/evaluation_layout2",
        "합성",
        "P-001",
        "P-002",
        "P-004",
        "P-005",
        "P-006",
        "OCR",
        "Postgres",
        "로컬 검증",
        "원격",
        "Render",
        "push",
    ):
        assert token in handoff, f"LLM_HANDOFF.md missing token: {token}"

    pointers = (
        "HANDOFF.md",
        "AGENTS.md",
        "README.md",
        "docs/ROADMAP_PHASES.md",
        "docs/NEXT_PHASES_HANDOFF.md",
        "docs/schema.md",
        "docs/rules.md",
        "docs/evaluation.md",
        "docs/decisions/pending.md",
        "docs/interviews/2026-12-26-llm-handoff.md",
        "docs/reviews/phase-17m.md",
        "handoff.seed.yaml",
        "openspec/config.yaml",
        "openspec/specs/review-gate/spec.md",
        "openspec/specs/document-upload/spec.md",
        "openspec/changes/archive/2026-12-26-add-llm-handoff-workflow/proposal.md",
        ".agents/skills/openspec/SKILL.md",
        skill_path,
    )
    for pointer in pointers:
        assert pointer in handoff, f"LLM_HANDOFF.md missing pointer: {pointer}"
        assert (PROJECT_ROOT / pointer).exists(), f"missing pointer target: {pointer}"

    assert skill.startswith("---\n")
    assert "name: abc-spec-change" in skill
    assert "description:" in skill
    for token in (
        "OpenSpec",
        "skip_specs",
        "Ouroboros",
        "Path B",
        "모호성",
        "Acceptance Guard",
        "A/B/C",
        "읽기 전용",
        "사용자 결정",
        "합성",
        "P-006",
        "docs/reviews/",
        "openspec archive",
        "push",
    ):
        assert token in skill, f"workflow skill missing token: {token}"

    agents = read("AGENTS.md")
    assert "docs/LLM_HANDOFF.md" in agents
    assert skill_path in agents

    new_docs = (
        handoff,
        skill,
        read("docs/interviews/2026-12-26-llm-handoff.md"),
        read("docs/reviews/phase-17m.md"),
    )
    for content in new_docs:
        assert not re.search(r"(?<![A-Za-z])[A-Za-z]:[\\/]", content)
        for leaked in ("/Users/", "/home/", "file://"):
            assert leaked not in content
        assert not re.search(r"sk-[A-Za-z0-9]{16,}", content)
        assert not re.search(r"ghp_[A-Za-z0-9]{20,}", content)
        assert "github_pat_" not in content
        assert not re.search(r"AKIA[0-9A-Z]{16}", content)
        assert "-----BEGIN" not in content or "PRIVATE KEY" not in content


def test_handoff_document_covers_resume_and_backlog() -> None:
    handoff = read("HANDOFF.md")
    for token in (
        "30초 요약",
        "절대 바뀌면 안 되는 계약",
        "실행·검증 런북",
        "남은 작업 백로그",
        "알려진 함정",
        "재개 체크리스트",
        "Definition of Done",
        "R-001",
        "R-002",
    ):
        assert token in handoff, f"HANDOFF.md에 '{token}'이 없습니다"
    assert "docs/ROADMAP_PHASES.md" in handoff


def test_next_phases_handoff_covers_each_remaining_gate() -> None:
    handoff = read("docs/NEXT_PHASES_HANDOFF.md")
    for token in (
        "Phase 16",
        "Phase 17 후속",
        "Phase 18",
        "Phase 19",
        "Phase 20",
        "Phase 14-II",
        "Phase 15-II",
        "단일 재개 매트릭스",
        "Gate 결정 기록 템플릿",
        "한 번에 Gate 하나만 연다",
    ):
        assert token in handoff


def test_phase_roadmap_preserves_decision_gates() -> None:
    roadmap = read("docs/ROADMAP_PHASES.md")
    for token in (
        "Phase 13",
        "Gate A",
        "P-001",
        "P-002",
        "P-003",
        "P-004",
        "P-005",
        "P-006",
        "Gate D",
        "Phase 14-I",
        "자동 승인 없음",
    ):
        assert token in roadmap


def test_handoff_seed_is_valid_and_tracks_state() -> None:
    import yaml

    data = yaml.safe_load(read("handoff.seed.yaml"))
    assert data["schema"] == "handoff-seed-1"
    assert data["status"] == "phase-17m-llm-handoff"
    skill_path = ".agents/skills/abc-spec-change/SKILL.md"
    assert data["versions"]["dataset"] == "synth-2026-11-26.3"
    assert data["verified"]["tests_passed"] >= 174
    assert data["verified"]["evaluation_reports"]["files"]["evaluation_layout2"].endswith(
        "evaluation_report_evaluation_layout2.json"
    )
    assert data["verified"]["public_demo"]["status"] == "deployed_verified"
    assert data["verified"]["corrections"]["model"] == "original_quote_only"
    assert data["verified"]["tests_collected_after_phase_6"] == 133
    assert data["verified"]["evaluation_exit_code"] == 0
    assert data["verified"]["ci_remote"]["status"] == "success"
    assert data["verified"]["ci_remote"]["run_url"].endswith("/45897296626")

    task_ids = {task["id"] for task in data["remaining"]}
    assert {"R-001", "R-002", "R-003", "R-004", "R-005", "R-008", "R-010"} <= task_ids
    assert data["do_not"]
    assert data["resume"]["read_first"][0] == "docs/LLM_HANDOFF.md"
    assert data["resume"]["llm_handoff"] == "docs/LLM_HANDOFF.md"
    assert data["resume"]["workflow_skill"] == skill_path
    assert data["resume"]["phase_plan"] == "docs/ROADMAP_PHASES.md"
