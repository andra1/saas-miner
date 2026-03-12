import yaml
import click
from dotenv import load_dotenv
from src.db import get_connection, init_db
from src.seeds import run_seed_stage
from src.reviews import run_collect_stage
from src.extraction import run_extract_stage
from src.scoring import run_score_stage
from src.report import generate_console_report, generate_markdown_report

load_dotenv()


def load_config(path="config.yaml"):
    with open(path) as f:
        return yaml.safe_load(f)


@click.group()
def cli():
    """SaaS Idea Miner — find profitable SaaS opportunities from negative reviews."""
    pass


@cli.command()
@click.option("--vertical", default=None, help="Vertical name to seed (default: all)")
@click.option("--limit", default=50, help="Max apps per category")
def seed(vertical, limit):
    """Stage 1: Discover apps from App Store and Reddit."""
    config = load_config()
    with get_connection() as conn:
        init_db(conn)
        count = run_seed_stage(conn, config, vertical_name=vertical)
        click.echo(f"Seeded {count} apps.")


@cli.command()
@click.option("--app-id", default=None, type=int, help="Specific app ID to collect")
@click.option("--all", "collect_all", is_flag=True, help="Collect for all apps")
def collect(app_id, collect_all):
    """Stage 2: Collect negative reviews."""
    config = load_config()
    with get_connection() as conn:
        init_db(conn)
        count = run_collect_stage(conn, config, app_id=app_id)
        click.echo(f"Collected {count} reviews.")


@cli.command()
@click.option("--app-id", default=None, type=int, help="Specific app ID to extract")
@click.option("--all", "extract_all", is_flag=True, help="Extract for all apps")
def extract(app_id, extract_all):
    """Stage 3: Extract pain points using Claude API."""
    config = load_config()
    with get_connection() as conn:
        init_db(conn)
        count = run_extract_stage(conn, config, app_id=app_id)
        click.echo(f"Extracted pain points for {count} apps.")


@cli.command()
def score():
    """Stage 4: Score and rank opportunities."""
    config = load_config()
    with get_connection() as conn:
        init_db(conn)
        run_score_stage(conn, config)
        click.echo("Scoring complete.")


@cli.command()
@click.option("--top", default=20, help="Number of top opportunities")
@click.option("--format", "fmt", default="table", type=click.Choice(["table", "md"]), help="Output format")
def report(top, fmt):
    """Stage 5: Generate opportunity report."""
    config = load_config()
    with get_connection() as conn:
        init_db(conn)
        if fmt == "md":
            generate_markdown_report(conn, top=top)
        else:
            generate_console_report(conn, top=top)


@cli.command()
@click.option("--vertical", default=None, help="Vertical name (default: all)")
@click.option("--top", default=20, help="Number of top opportunities in report")
def run(vertical, top):
    """Run the full pipeline: seed -> collect -> extract -> score -> report."""
    config = load_config()
    with get_connection() as conn:
        init_db(conn)
        seed_count = run_seed_stage(conn, config, vertical_name=vertical)
        click.echo(f"Seeded {seed_count} apps.")

        review_count = run_collect_stage(conn, config)
        click.echo(f"Collected {review_count} reviews.")

        extract_count = run_extract_stage(conn, config)
        click.echo(f"Extracted pain points for {extract_count} apps.")

        run_score_stage(conn, config)
        click.echo("Scoring complete.")

        generate_console_report(conn, top=top)
