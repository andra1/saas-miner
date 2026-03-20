"""Tests for src/cli.py."""
from unittest.mock import patch
from click.testing import CliRunner
from src.cli import cli


def runner():
    return CliRunner()


def _fake_results():
    return [
        {
            "app": "quickbooks",
            "mentions": 5,
            "posts": [
                {"title": "Need QuickBooks alternative", "url": "https://reddit.com/r/sb/1", "score": 42},
                {"title": "Switching from QuickBooks", "url": "https://reddit.com/r/sb/2", "score": 10},
            ],
        },
        {
            "app": "stripe",
            "mentions": 3,
            "posts": [
                {"title": "Stripe alternatives?", "url": "https://reddit.com/r/sb/3", "score": 20},
            ],
        },
    ]


def test_help():
    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0


def test_run_help():
    result = CliRunner().invoke(cli, ["run", "--help"])
    assert result.exit_code == 0
    assert "--limit" in result.output
    assert "--top" in result.output
    assert "--format" in result.output


def test_run_table_output():
    with patch("src.cli.mine", return_value=_fake_results()):
        result = CliRunner().invoke(cli, ["run", "--limit", "10", "--top", "5"])
    assert result.exit_code == 0
    assert "quickbooks" in result.output
    assert "stripe" in result.output


def test_run_markdown_output():
    with patch("src.cli.mine", return_value=_fake_results()):
        result = CliRunner().invoke(cli, ["run", "--format", "md"])
    assert result.exit_code == 0
    assert "# r/smallbusiness" in result.output
    assert "quickbooks" in result.output


def test_run_no_results():
    with patch("src.cli.mine", return_value=[]):
        result = CliRunner().invoke(cli, ["run"])
    assert result.exit_code == 0
    assert "No results found" in result.output


def test_run_respects_top_limit():
    with patch("src.cli.mine", return_value=_fake_results()):
        result = CliRunner().invoke(cli, ["run", "--top", "1"])
    assert result.exit_code == 0
    # Only quickbooks (rank 1) should appear; stripe (rank 2) should not
    assert "quickbooks" in result.output
    assert "stripe" not in result.output
