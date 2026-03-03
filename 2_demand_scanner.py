"""
Script 2: Demand Scanner
========================
For each combo in universe.csv, pulls:
  - Google Autosuggest depth (how many suggestions exist = proxy for search volume)
  - Related query count
  - Estimated CPC tier from known benchmarks

Uses only free signals (no paid API required).
Outputs: data/universe.csv (updated with demand columns)

Run: python 2_demand_scanner.py [--limit N] [--country US|CA]

Options:
  --limit N      Only process first N rows (for testing)
  --country      Filter to US or CA only
  --resume       Skip rows already scanned (demand_score not empty)
"""

import csv
import json
import time
import random
import argparse
import os
import sys
from urllib.parse import quote_plus
from datetime import datetime

try:
    import requests
except ImportError:
    print("Installing requests...")
    os.system("pip install requests --break-system-packages -q")
    import requests

try:
    from rich.console import Console
    from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn
    from rich.table import Table
except ImportError:
    os.system("pip install rich --break-system-packages -q")
    from rich.console import Console
    from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn
    from rich.table import Table

console = Console()


# ─────────────────────────────────────────────
# CPC BENCHMARKS
# Known approximate CPCs by niche (USD)
# Used when we can't pull live data
# ─────────────────────────────────────────────
CPC_BENCHMARKS = {
    "roofing": 35,
    "foundation repair": 42,
    "siding replacement": 22,
    "window replacement": 18,
    "concrete coatings": 14,
    "deck building": 16,
    "water damage restoration": 55,
    "mold remediation": 38,
    "fire damage restoration": 48,
    "sewage cleanup": 30,
    "hvac installation": 45,
    "furnace replacement": 38,
    "electrical panel upgrade": 28,
    "plumbing repiping": 32,
    "tree removal": 18,
    "junk removal": 12,
    "pest control": 22,
    "irrigation installation": 15,
    "moving company": 20,
    "solar installation": 65,
}

# Canada multiplier (generally lower CPC due to lower competition)
CA_CPC_MULTIPLIER = 0.72


# ─────────────────────────────────────────────
# AUTOSUGGEST FETCHER
# ─────────────────────────────────────────────

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

def get_autosuggest(query: str, country: str = "US") -> list[str]:
    """
    Fetch Google autosuggest results for a query.
    Returns list of suggestion strings.
    """
    gl = "us" if country == "US" else "ca"
    hl = "en"
    encoded = quote_plus(query)
    url = f"https://suggestqueries.google.com/complete/search?client=firefox&q={encoded}&gl={gl}&hl={hl}"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=8)
        if resp.status_code == 200:
            data = json.loads(resp.text)
            suggestions = data[1] if len(data) > 1 else []
            return suggestions
        return []
    except Exception:
        return []


def get_extended_autosuggest(base_query: str, country: str = "US") -> dict:
    """
    Pull suggestions for:
    1. base query
    2. base query + modifier seeds

    Returns aggregated signal data.
    """
    # Seed modifiers that signal intent
    intent_modifiers = ["near me", "cost", "price", "free estimate", "emergency", "same day", "company"]
    question_seeds = ["how much", "best", "cheapest", "who does"]

    all_suggestions = []
    intent_hits = 0
    near_me_present = False

    # Base query
    base_suggestions = get_autosuggest(base_query, country)
    all_suggestions.extend(base_suggestions)

    # Quick intent modifier check
    for mod in intent_modifiers[:3]:  # limit requests
        time.sleep(random.uniform(0.15, 0.3))
        suggestions = get_autosuggest(f"{base_query} {mod}", country)
        all_suggestions.extend(suggestions)
        if suggestions:
            intent_hits += 1

    # Check for "near me" signal
    near_me_query = get_autosuggest(f"{base_query} near", country)
    if any("near me" in s.lower() for s in near_me_query):
        near_me_present = True

    unique_suggestions = list(set(all_suggestions))

    return {
        "autosuggest_depth": len(unique_suggestions),
        "base_suggestion_count": len(base_suggestions),
        "intent_modifier_hits": intent_hits,
        "near_me_signal": near_me_present,
        "sample_suggestions": unique_suggestions[:5],
    }


def score_demand(autosuggest_data: dict, cpc_usd: float) -> float:
    """
    Convert raw autosuggest signals into a demand score (0-10).
    """
    depth = autosuggest_data["autosuggest_depth"]
    base_count = autosuggest_data["base_suggestion_count"]
    intent_hits = autosuggest_data["intent_modifier_hits"]
    near_me = autosuggest_data["near_me_signal"]

    # Autosuggest depth score (0-4)
    depth_score = min(4, depth / 8)

    # Base suggestions score (0-2)
    base_score = min(2, base_count / 4)

    # Intent modifier score (0-2)
    intent_score = min(2, intent_hits * 0.67)

    # Near me bonus (0-1)
    near_me_bonus = 1.0 if near_me else 0.0

    # CPC signal (0-1): high CPC = more competition = real demand
    cpc_score = min(1, cpc_usd / 50)

    total = depth_score + base_score + intent_score + near_me_bonus + cpc_score
    return round(min(10, total), 2)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--country", choices=["US", "CA"], default=None)
    parser.add_argument("--resume", action="store_true", default=True)
    args = parser.parse_args()

    input_path = "data/universe.csv"
    if not os.path.exists(input_path):
        console.print("[red]Error: data/universe.csv not found. Run script 1 first.[/red]")
        sys.exit(1)

    # Load all rows
    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames

    # Filter
    to_process = rows
    if args.country:
        to_process = [r for r in rows if r["country"] == args.country]
    if args.resume:
        to_process = [r for r in to_process if not r.get("demand_score")]
    if args.limit:
        to_process = to_process[:args.limit]

    console.print(f"\n[bold cyan]🔍 Demand Scanner[/bold cyan]")
    console.print(f"   Processing: [yellow]{len(to_process):,}[/yellow] combos")
    console.print(f"   Resume mode: [green]{'ON' if args.resume else 'OFF'}[/green]\n")

    if not to_process:
        console.print("[green]All combos already scanned. Use --resume=False to rescan.[/green]")
        return

    # Build lookup for fast update
    row_lookup = {r["combo_id"]: r for r in rows}

    scanned = 0
    errors = 0
    start_time = datetime.now()

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TextColumn("•"),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Scanning demand...", total=len(to_process))

        for row in to_process:
            combo_id = row["combo_id"]
            niche = row["niche"]
            city = row["city"]
            country = row["country"]

            # CPC estimate
            base_cpc = CPC_BENCHMARKS.get(niche, 20)
            if country == "CA":
                cpc = round(base_cpc * CA_CPC_MULTIPLIER, 2)
            else:
                cpc = base_cpc

            # Build query
            query = f"{niche} {city}"

            try:
                autosuggest_data = get_extended_autosuggest(query, country)
                demand_score = score_demand(autosuggest_data, cpc)

                # Update row
                target = row_lookup[combo_id]
                target["autosuggest_depth"] = autosuggest_data["autosuggest_depth"]
                target["related_query_count"] = autosuggest_data["intent_modifier_hits"]
                target["cpc_estimate"] = cpc
                target["demand_score"] = demand_score

                scanned += 1

            except Exception as e:
                errors += 1
                target = row_lookup[combo_id]
                target["autosuggest_depth"] = 0
                target["related_query_count"] = 0
                target["cpc_estimate"] = CPC_BENCHMARKS.get(niche, 20)
                target["demand_score"] = 3.0  # neutral fallback

            progress.advance(task)

            # Polite delay — avoid rate limiting
            time.sleep(random.uniform(0.4, 0.9))

            # Save checkpoint every 50 rows
            if scanned % 50 == 0 and scanned > 0:
                _save(rows, input_path, list(rows[0].keys()))
                elapsed = (datetime.now() - start_time).seconds
                rate = scanned / max(elapsed, 1) * 60
                progress.print(f"  [dim]Checkpoint saved — {scanned} scanned ({rate:.0f}/min)[/dim]")

    # Final save
    _save(rows, input_path, list(rows[0].keys()))

    # Summary table
    console.print(f"\n[bold green]✅ Demand scan complete[/bold green]")
    console.print(f"   Scanned: {scanned:,} | Errors: {errors}")

    # Show top demand signals
    scored = [r for r in rows if r.get("demand_score")]
    top = sorted(scored, key=lambda x: float(x["demand_score"]), reverse=True)[:10]

    table = Table(title="\nTop Demand Signals", show_header=True)
    table.add_column("Niche + City", style="cyan", width=45)
    table.add_column("Demand", justify="right")
    table.add_column("CPC", justify="right")
    table.add_column("Autosuggest", justify="right")

    for r in top:
        table.add_row(
            f"{r['niche']} — {r['geo_label']}",
            str(r["demand_score"]),
            f"${r['cpc_estimate']}",
            str(r["autosuggest_depth"])
        )

    console.print(table)
    console.print(f"\n→ Next step: run  [bold]python 3_serp_analyzer.py[/bold]")


def _save(rows, path, fieldnames):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
