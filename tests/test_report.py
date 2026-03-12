import os
import pytest
from src.report import generate_console_report, generate_markdown_report
from src.db import insert_app, insert_pain_point, insert_opportunity


@pytest.fixture
def populated_db(db):
    for i, (name, score, complexity) in enumerate([("TopApp", 0.85, "low"), ("MidApp", 0.45, "high")]):
        app_id = insert_app(db, name=name, source="appstore", source_id=f"com.{name.lower()}", category="Business", price_model="subscription", url=f"https://{name.lower()}.com")
        insert_pain_point(db, app_id=app_id, complaint=f"{name} crashes", frequency_score=0.7, severity_score=0.8, is_workflow_blocker=True, user_quote="It crashes")
        insert_opportunity(db, app_id=app_id, opportunity_score=score, review_volume=100, avg_severity=0.8, willingness_to_pay_signal=1.0, build_complexity_estimate=complexity, summary=f"Build a better {name}")
    return db


def test_generate_console_report(populated_db, capsys):
    generate_console_report(populated_db, top=10)
    captured = capsys.readouterr()
    assert "TopApp" in captured.out
    assert "MidApp" in captured.out
    assert captured.out.index("TopApp") < captured.out.index("MidApp")


def test_generate_markdown_report(populated_db, tmp_path):
    output_path = str(tmp_path / "test_report.md")
    generate_markdown_report(populated_db, top=10, output_path=output_path)
    assert os.path.exists(output_path)
    with open(output_path) as f:
        content = f.read()
    assert "TopApp" in content
    assert "MidApp" in content
    assert "## 1. TopApp" in content
    assert "Build a better TopApp" in content


def test_console_report_empty_db(db, capsys):
    generate_console_report(db, top=10)
    captured = capsys.readouterr()
    assert "No opportunities" in captured.out
