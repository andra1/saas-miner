import pytest
from unittest.mock import patch, MagicMock
from click.testing import CliRunner
from src.cli import cli


@pytest.fixture
def runner():
    return CliRunner()


def test_cli_help(runner):
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "saas-miner" in result.output.lower() or "Usage" in result.output


def test_seed_command(runner):
    with patch("src.cli.run_seed_stage", return_value=10) as mock_seed, \
         patch("src.cli.get_connection") as mock_conn, \
         patch("src.cli.load_config") as mock_cfg:
        mock_cfg.return_value = {"verticals": []}
        mock_db = MagicMock()
        mock_conn.return_value.__enter__ = MagicMock(return_value=mock_db)
        mock_conn.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["seed"])
        assert result.exit_code == 0


def test_score_command(runner):
    with patch("src.cli.run_score_stage") as mock_score, \
         patch("src.cli.get_connection") as mock_conn, \
         patch("src.cli.load_config") as mock_cfg:
        mock_cfg.return_value = {"scoring_weights": {}}
        mock_db = MagicMock()
        mock_conn.return_value.__enter__ = MagicMock(return_value=mock_db)
        mock_conn.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["score"])
        assert result.exit_code == 0


def test_report_command(runner):
    with patch("src.cli.generate_console_report") as mock_report, \
         patch("src.cli.get_connection") as mock_conn, \
         patch("src.cli.load_config"):
        mock_db = MagicMock()
        mock_conn.return_value.__enter__ = MagicMock(return_value=mock_db)
        mock_conn.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["report"])
        assert result.exit_code == 0
        mock_report.assert_called_once()


def test_report_markdown_flag(runner):
    with patch("src.cli.generate_markdown_report") as mock_md, \
         patch("src.cli.get_connection") as mock_conn, \
         patch("src.cli.load_config"):
        mock_db = MagicMock()
        mock_conn.return_value.__enter__ = MagicMock(return_value=mock_db)
        mock_conn.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["report", "--format", "md"])
        assert result.exit_code == 0
        mock_md.assert_called_once()


def test_run_command_chains_stages(runner):
    with patch("src.cli.run_seed_stage", return_value=5) as mock_seed, \
         patch("src.cli.run_collect_stage", return_value=50) as mock_collect, \
         patch("src.cli.run_extract_stage", return_value=3) as mock_extract, \
         patch("src.cli.run_score_stage") as mock_score, \
         patch("src.cli.generate_console_report") as mock_report, \
         patch("src.cli.get_connection") as mock_conn, \
         patch("src.cli.load_config") as mock_cfg:
        mock_cfg.return_value = {"verticals": [], "scoring_weights": {}, "min_reviews_threshold": 10}
        mock_db = MagicMock()
        mock_conn.return_value.__enter__ = MagicMock(return_value=mock_db)
        mock_conn.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["run"])
        assert result.exit_code == 0
        mock_seed.assert_called_once()
        mock_collect.assert_called_once()
        mock_extract.assert_called_once()
        mock_score.assert_called_once()
        mock_report.assert_called_once()
