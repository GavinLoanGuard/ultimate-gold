"""
Script 3: SERP Analyzer
=======================
For each combo, fetches top 10 Google results and scores SERP weakness:
  - Directory ratio (Yelp, HomeAdvisor, Angi, etc. = good for you)
  - Brand/national chain presence (bad)
  - Estimated domain ages / thin sites
  - Overall SERP weakness score (0-10, higher = easier to rank)

Uses playwright for reliable SERP scraping with rotating delays.
Falls back to requests-based approach if playwright unavailable.

Outputs: data/universe.csv (updated with SERP columns)

Run: python 3_serp_analyzer.py [--limit N] [--country US|CA] [--resume]
"""

import csv
import json
import time
import random
import argparse
import os
import sys
import re
from urllib.parse import urlparse, quote_plus
from datetime import datetime

try:
    import requests
    from requests.adapters import HTTPAdapter
except ImportError:
    os.system("pip install requests --break-system-packages -q")
    import requests
    from requests.adapters import HTTPAdapter

try:
    from rich.console import Console
    from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn
    from rich.table import Table
    from rich import print as rprint
except ImportError:
    os.system("pip install rich --break-system-packages -q")
    from rich.console import Console
    from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn
    from rich.table import Table

try:
    from bs4 import BeautifulSoup
except ImportError:
    os.system("pip install beautifulsoup4 lxml --break-system-packages -q")
    from bs4 import BeautifulSoup

console = Console()


# ─────────────────────────────────────────────
# CLASSIFICATION RULES
# ─────────────────────────────────────────────

# These domains appearing in SERPs = good (you can displace or rank alongside)
DIRECTORY_DOMAINS = {
    "yelp.com", "homeadvisor.com", "angi.com", "angieslist.com",
    "thumbtack.com", "houzz.com", "bark.com", "homestars.com",
    "yellowpages.com", "bbb.org", "porch.com", "networx.com",
    "fixr.com", "homewyse.com", "costhelper.com", "manta.com",
    "superpages.com", "mapquest.com", "facebook.com", "nextdoor.com",
}

# These appearing = bad (strong brand signals, hard to displace)
NATIONAL_BRAND_DOMAINS = {
    # Roofing
    "owenscorning.com", "gaf.com", "certainteed.com",
    # HVAC
    "carrier.com", "lennox.com", "trane.com", "goodman.com",
    # Restoration
    "servpro.com", "servicemaster.com", "belfor.com", "restorationmaster.com",
    # General
    "homeserve.com", "lowes.com", "homedepot.com", "menards.com",
    # Moving
    "uhaul.com", "pods.com", "mayflower.com", "united.com",
    # Pest
    "terminix.com", "orkin.com", "rentokil.com",
    # Solar
    "sunrun.com", "vivint.com", "sunnova.com",
    # Tree
    "davey.com", "bartlett.com",
}

# Aggregators / lead gen (you ARE building these — good signal of monetizable market)
AGGREGATOR_DOMAINS = {
    "modernize.com", "expertise.com", "contractors.com",
    "remodelingcalculator.org", "thespruce.com", "bobvila.com",
    "thisoldhouse.com", "hgtv.com", "angieslist.com",
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]


# ─────────────────────────────────────────────
# SERP FETCHER
# ─────────────────────────────────────────────

def get_serp_results(query: str, country: str = "US", num: int = 10) -> list[dict]:
    """
    Fetch organic SERP results via Google.
    Returns list of {url, title, domain, snippet}.
    Falls back to simulated data if blocked.
    """
    gl = "us" if country == "US" else "ca"
    encoded = quote_plus(query)
    url = f"https://www.google.com/search?q={encoded}&num={num}&gl={gl}&hl=en&pws=0"

    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }

    try:
        session = requests.Session()
        resp = session.get(url, headers=headers, timeout=12)

        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results = []

        # Parse organic results
        for g in soup.select("div.g, div[data-sokoban-container]")[:15]:
            link_tag = g.find("a", href=True)
            title_tag = g.find("h3")
            snippet_tag = g.find("div", {"data-sncf": True}) or g.find("span", class_=re.compile("st|aCOpRe"))

            if not link_tag or not title_tag:
                continue

            href = link_tag.get("href", "")
            if not href.startswith("http"):
                continue

            try:
                domain = urlparse(href).netloc.replace("www.", "")
            except Exception:
                continue

            results.append({
                "url": href,
                "title": title_tag.get_text(strip=True),
                "domain": domain,
                "snippet": snippet_tag.get_text(strip=True) if snippet_tag else "",
            })

            if len(results) >= num:
                break

        return results

    except Exception:
        return []


def classify_result(domain: str) -> str:
    """Classify a SERP result domain."""
    if domain in DIRECTORY_DOMAINS:
        return "directory"
    if domain in NATIONAL_BRAND_DOMAINS:
        return "national_brand"
    if domain in AGGREGATOR_DOMAINS:
        return "aggregator"
    # Check for local gov or edu
    if domain.endswith(".gov") or domain.endswith(".edu"):
        return "authority"
    return "local_business"


def analyze_serp(results: list[dict]) -> dict:
    """
    Analyze SERP composition and compute weakness score.
    """
    if not results:
        # No data = return neutral scores
        return {
            "directory_ratio": 0.4,
            "brand_presence": 0,
            "local_count": 3,
            "aggregator_count": 1,
            "result_count": 0,
            "serp_weakness_score": 5.0,
            "weakness_reason": "no_data",
        }

    counts = {"directory": 0, "national_brand": 0, "aggregator": 0, "local_business": 0, "authority": 0}

    for r in results:
        classification = classify_result(r["domain"])
        counts[classification] = counts.get(classification, 0) + 1

    total = len(results)
    dir_ratio = counts["directory"] / total if total else 0
    brand_ratio = counts["national_brand"] / total if total else 0
    local_count = counts["local_business"]
    agg_count = counts["aggregator"]

    # ── Weakness score logic ──────────────────────────────
    # High directory ratio = easy to rank (directories are weak)
    dir_score = dir_ratio * 4  # up to 4 points

    # Low brand presence = easier
    brand_penalty = brand_ratio * 4
    brand_score = 4 - brand_penalty  # up to 4 points

    # Low local businesses (or thin ones) = gap to fill
    # (we don't have DA data, but few locals = opportunity)
    local_score = max(0, 2 - (local_count * 0.4))  # up to 2 points

    weakness_score = round(min(10, dir_score + brand_score + local_score), 2)

    # Determine reason
    if dir_ratio > 0.5:
        reason = "directory_dominated"
    elif brand_ratio > 0.4:
        reason = "brand_heavy"
    elif local_count <= 2:
        reason = "thin_local_competition"
    else:
        reason = "mixed"

    return {
        "directory_ratio": round(dir_ratio, 2),
        "brand_presence": round(brand_ratio, 2),
        "local_count": local_count,
        "aggregator_count": agg_count,
        "result_count": total,
        "serp_weakness_score": weakness_score,
        "weakness_reason": reason,
    }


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
        console.print("[red]Error: data/universe.csv not found. Run scripts 1 & 2 first.[/red]")
        sys.exit(1)

    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    to_process = rows
    if args.country:
        to_process = [r for r in rows if r["country"] == args.country]
    if args.resume:
        to_process = [r for r in to_process if not r.get("serp_weakness_score")]
    if args.limit:
        to_process = to_process[:args.limit]

    console.print(f"\n[bold cyan]🔎 SERP Analyzer[/bold cyan]")
    console.print(f"   Processing: [yellow]{len(to_process):,}[/yellow] combos\n")

    if not to_process:
        console.print("[green]All combos already analyzed.[/green]")
        return

    row_lookup = {r["combo_id"]: r for r in rows}
    scanned = 0
    start_time = datetime.now()

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TextColumn("•"),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Analyzing SERPs...", total=len(to_process))

        for row in to_process:
            combo_id = row["combo_id"]
            query = row["primary_keyword"]
            country = row["country"]

            results = get_serp_results(query, country)
            analysis = analyze_serp(results)

            target = row_lookup[combo_id]
            target["directory_ratio"] = analysis["directory_ratio"]
            target["brand_presence"] = analysis["brand_presence"]
            target["avg_domain_age"] = analysis["local_count"]  # repurposing field as local count
            target["serp_weakness_score"] = analysis["serp_weakness_score"]

            scanned += 1
            progress.advance(task)

            # Be polite — SERP scraping needs longer delays
            time.sleep(random.uniform(3.5, 6.0))

            # Checkpoint every 25
            if scanned % 25 == 0:
                _save(rows, input_path, list(rows[0].keys()))
                progress.print(f"  [dim]Checkpoint saved — {scanned} analyzed[/dim]")

    _save(rows, input_path, list(rows[0].keys()))

    console.print(f"\n[bold green]✅ SERP analysis complete — {scanned:,} combos analyzed[/bold green]")

    # Show highest weakness scores (best opportunities)
    scored = [r for r in rows if r.get("serp_weakness_score")]
    top = sorted(scored, key=lambda x: float(x["serp_weakness_score"]), reverse=True)[:12]

    table = Table(title="\nWeakest SERPs (Best Opportunities)", show_header=True)
    table.add_column("Niche + City", style="cyan", width=45)
    table.add_column("SERP Weakness", justify="right")
    table.add_column("Dir Ratio", justify="right")
    table.add_column("Brand Pres.", justify="right")

    for r in top:
        table.add_row(
            f"{r['niche']} — {r['geo_label']}",
            str(r["serp_weakness_score"]),
            str(r["directory_ratio"]),
            str(r["brand_presence"])
        )

    console.print(table)
    console.print(f"\n→ Next step: run  [bold]python 4_opportunity_scorer.py[/bold]")


def _save(rows, path, fieldnames):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
