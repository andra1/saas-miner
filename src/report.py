import os
from datetime import datetime
from pathlib import Path
from tabulate import tabulate
from src.db import get_top_opportunities, get_pain_points_for_app


def generate_console_report(db, top=20):
    opportunities = get_top_opportunities(db, limit=top)
    if not opportunities:
        print("No opportunities found. Run the pipeline first.")
        return

    rows = []
    for i, opp in enumerate(opportunities, 1):
        pain_points = get_pain_points_for_app(db, opp["app_id"])
        top_complaint = pain_points[0]["complaint"] if pain_points else "N/A"
        rows.append([
            i,
            opp["name"],
            opp["category"],
            f"{opp['opportunity_score']:.2f}",
            top_complaint[:50],
            opp["build_complexity_estimate"],
            (opp["summary"] or "")[:60],
        ])

    headers = ["Rank", "App Name", "Category", "Score", "Top Complaint", "Complexity", "Pitch"]
    print(tabulate(rows, headers=headers, tablefmt="grid"))


def generate_markdown_report(db, top=20, output_path=None):
    opportunities = get_top_opportunities(db, limit=top)
    if not opportunities:
        print("No opportunities found.")
        return

    if output_path is None:
        Path("output").mkdir(exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"output/report_{timestamp}.md"

    lines = [f"# SaaS Opportunity Report", ""]
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"Top {len(opportunities)} opportunities ranked by score.")
    lines.append("")

    for i, opp in enumerate(opportunities, 1):
        pain_points = get_pain_points_for_app(db, opp["app_id"])
        lines.append(f"## {i}. {opp['name']}")
        lines.append("")
        lines.append(f"**Category:** {opp['category']}")
        lines.append(f"**Score:** {opp['opportunity_score']:.2f}")
        lines.append(f"**Reviews analyzed:** {opp['review_volume']}")
        lines.append(f"**Avg severity:** {opp['avg_severity']:.2f}")
        lines.append(f"**WTP signal:** {opp['willingness_to_pay_signal']:.2f}")
        lines.append(f"**Build complexity:** {opp['build_complexity_estimate']}")
        lines.append(f"**Pitch:** {opp['summary']}")
        lines.append("")

        if pain_points:
            lines.append("### Pain Points")
            lines.append("")
            for pp in pain_points:
                blocker = " [WORKFLOW BLOCKER]" if pp["is_workflow_blocker"] else ""
                lines.append(f"- **{pp['complaint']}**{blocker}")
                lines.append(f"  - Frequency: {pp['frequency_score']:.1f} | Severity: {pp['severity_score']:.1f}")
                lines.append(f'  - > "{pp["user_quote"]}"')
            lines.append("")

        lines.append("---")
        lines.append("")

    with open(output_path, "w") as f:
        f.write("\n".join(lines))
    print(f"Report saved to {output_path}")
