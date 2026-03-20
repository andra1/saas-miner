import logging

import click
from tabulate import tabulate

from .miner import mine, SEARCH_QUERIES


@click.group()
@click.option("--verbose", is_flag=True, help="Enable debug logging")
def cli(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )


@cli.command()
@click.option("--limit", default=500, show_default=True, help="Posts to fetch per search query")
@click.option("--top", default=30, show_default=True, help="Number of results to display")
@click.option(
    "--format", "fmt",
    default="table",
    type=click.Choice(["table", "md"]),
    show_default=True,
    help="Output format",
)
def run(limit: int, top: int, fmt: str) -> None:
    """Mine r/smallbusiness for apps people want alternatives to."""
    click.echo(f"Mining r/smallbusiness ({len(SEARCH_QUERIES)} queries, limit={limit} each)…")
    results = mine(limit=limit)[:top]

    if not results:
        click.echo("No results found.")
        return

    if fmt == "table":
        rows = []
        for i, r in enumerate(results, 1):
            top_post = max(r["posts"], key=lambda p: p["score"]) if r["posts"] else {}
            rows.append([
                i,
                r["app"],
                r["mentions"],
                top_post.get("title", "")[:60],
                top_post.get("url", ""),
            ])
        click.echo(tabulate(rows, headers=["#", "App", "Mentions", "Top Post", "URL"], tablefmt="grid"))
    else:
        lines = ["# r/smallbusiness — Apps People Want Alternatives To", ""]
        for i, r in enumerate(results, 1):
            lines.append(f"## {i}. {r['app']} ({r['mentions']} mentions)")
            lines.append("")
            top_posts = sorted(r["posts"], key=lambda p: p["score"], reverse=True)[:3]
            for post in top_posts:
                lines.append(f"- [{post['title']}]({post['url']}) (↑{post['score']})")
            lines.append("")
        click.echo("\n".join(lines))
