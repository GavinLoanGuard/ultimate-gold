"""
Script 4: Opportunity Scorer
=============================
Combines demand + SERP signals into a final opportunity score.
Buckets every combo into: BUILD_NOW / SEO_PLAY / SKIP
Outputs: data/ranked_opportunities.csv

Formula:
  Final Score = (
      (demand_score × 0.30) +
      (serp_weakness_score × 0.30) +
      (lead_value_score × 0.20) +
      (monetizability × 0.15 / 10 × 10) +
      (tier_weight × 0.05 × 10)
  ) × cpc_risk_multiplier

Run: python 4_opportunity_scorer.py
"""

import csv
import os
import sys

try:
    from rich.console import Console
    from rich.table import Table
    from rich import box
except ImportError:
    os.system("pip install rich --break-system-packages -q")
    from rich.console import Console
    from rich.table import Table
    from rich import box

console = Console()


# ─────────────────────────────────────────────
# SCORING CONFIG
# ─────────────────────────────────────────────

WEIGHTS = {
    "demand":        0.30,
    "serp_weakness": 0.30,
    "lead_value":    0.20,
    "monetizability":0.15,
    "tier":          0.05,
}

# CPC risk multiplier — very high CPC = harder to compete on paid side
# But also signals strong market. We slightly discount extreme CPCs.
def cpc_multiplier(cpc: float) -> float:
    if cpc <= 0:
        return 1.0
    if cpc < 20:
        return 0.90   # Low CPC = low value market
    if cpc < 40:
        return 1.00   # Sweet spot
    if cpc < 60:
        return 0.95   # High but manageable
    return 0.85       # Very high — paid competition is fierce

# Bucket thresholds
BUCKET_THRESHOLDS = {
    "BUILD_NOW":   7.0,
    "SEO_PLAY":    4.5,
    # Below 4.5 = SKIP
}


def score_row(row: dict) -> dict:
    """Compute final opportunity score for a row."""

    # Pull values with fallbacks
    demand = float(row.get("demand_score") or 5.0)
    serp = float(row.get("serp_weakness_score") or 5.0)
    lead_value = float(row.get("lead_value_score") or 3.0)
    monetizability = float(row.get("monetizability") or 7.0)
    tier_weight = float(row.get("tier_weight") or 0.7)
    cpc = float(row.get("cpc_estimate") or 25.0)

    # Normalize monetizability to 0-10 scale (it already is)
    # Normalize tier_weight to 0-10 scale
    tier_score = tier_weight * 10

    raw_score = (
        demand        * WEIGHTS["demand"] +
        serp          * WEIGHTS["serp_weakness"] +
        lead_value    * WEIGHTS["lead_value"] +
        monetizability* WEIGHTS["monetizability"] +
        tier_score    * WEIGHTS["tier"]
    )

    final = round(raw_score * cpc_multiplier(cpc), 2)
    final = min(10.0, final)

    # Bucket assignment
    if final >= BUCKET_THRESHOLDS["BUILD_NOW"]:
        bucket = "BUILD_NOW"
    elif final >= BUCKET_THRESHOLDS["SEO_PLAY"]:
        bucket = "SEO_PLAY"
    else:
        bucket = "SKIP"

    return {"final_opportunity_score": final, "bucket": bucket}


def main():
    input_path = "data/universe.csv"
    output_path = "data/ranked_opportunities.csv"

    if not os.path.exists(input_path):
        console.print("[red]Error: data/universe.csv not found.[/red]")
        sys.exit(1)

    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames

    console.print(f"\n[bold cyan]📊 Opportunity Scorer[/bold cyan]")
    console.print(f"   Scoring {len(rows):,} combos...\n")

    # Score all rows
    for row in rows:
        scores = score_row(row)
        row["final_opportunity_score"] = scores["final_opportunity_score"]
        row["bucket"] = scores["bucket"]

    # Save back to universe.csv with scores
    with open(input_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # Build ranked output — only BUILD_NOW and SEO_PLAY
    ranked = [r for r in rows if r["bucket"] != "SKIP"]
    ranked.sort(key=lambda x: float(x["final_opportunity_score"]), reverse=True)

    # Add rank
    for i, r in enumerate(ranked, 1):
        r["rank"] = i

    # Save ranked output
    ranked_fields = [
        "rank", "bucket", "final_opportunity_score", "country", "city",
        "state_province", "geo_label", "market_tier", "niche", "category",
        "avg_job_value_usd", "monetizability", "primary_keyword",
        "demand_score", "autosuggest_depth", "cpc_estimate",
        "serp_weakness_score", "directory_ratio", "brand_presence",
        "lead_value_score", "tier_weight", "combo_id",
    ]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=ranked_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(ranked)

    # ── Stats ──────────────────────────────────────────
    build_now = [r for r in rows if r["bucket"] == "BUILD_NOW"]
    seo_play  = [r for r in rows if r["bucket"] == "SEO_PLAY"]
    skip      = [r for r in rows if r["bucket"] == "SKIP"]

    console.print(f"[bold green]✅ Scoring complete[/bold green]\n")
    console.print(f"  🏗️  BUILD NOW:   [bold green]{len(build_now):>5,}[/bold green] combos")
    console.print(f"  📝 SEO PLAY:    [bold yellow]{len(seo_play):>5,}[/bold yellow] combos")
    console.print(f"  ❌ SKIP:        [bold red]{len(skip):>5,}[/bold red] combos")
    console.print()

    # Top 20 opportunities
    top20 = ranked[:20]

    table = Table(
        title="🏆 Top 20 Opportunities",
        show_header=True,
        box=box.ROUNDED,
        title_style="bold",
    )
    table.add_column("#", justify="right", style="dim", width=4)
    table.add_column("Bucket", width=10)
    table.add_column("Niche", style="cyan", width=28)
    table.add_column("City", width=20)
    table.add_column("Country", width=8)
    table.add_column("Score", justify="right", width=7)
    table.add_column("CPC", justify="right", width=7)
    table.add_column("Demand", justify="right", width=8)
    table.add_column("SERP Weak", justify="right", width=10)

    bucket_colors = {"BUILD_NOW": "green", "SEO_PLAY": "yellow"}

    for r in top20:
        bucket = r["bucket"]
        color = bucket_colors.get(bucket, "red")
        table.add_row(
            str(r["rank"]),
            f"[{color}]{bucket}[/{color}]",
            r["niche"],
            r["city"],
            r["country"],
            str(r["final_opportunity_score"]),
            f"${r['cpc_estimate']}",
            str(r["demand_score"]),
            str(r["serp_weakness_score"]),
        )

    console.print(table)

    # By niche breakdown
    niche_counts = {}
    for r in build_now:
        niche_counts[r["niche"]] = niche_counts.get(r["niche"], 0) + 1

    if niche_counts:
        console.print(f"\n[bold]BUILD NOW breakdown by niche:[/bold]")
        for niche, count in sorted(niche_counts.items(), key=lambda x: -x[1]):
            bar = "█" * min(40, count)
            console.print(f"  {niche:<30} {count:>4}  {bar}")

    console.print(f"\n📁 Full ranked list saved: [bold]{output_path}[/bold]")
    console.print(f"\n→ Next step: run  [bold]python 5_keyword_builder.py[/bold]")


if __name__ == "__main__":
    main()
