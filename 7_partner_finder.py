"""
Script 7: Partner Finder
=========================
For each winning combo, finds and scores potential lead-buying partners:
  - Google Maps / Places search for local businesses in each niche×city
  - Scores each business on: reviews, age signals, website quality, size
  - Classifies: IDEAL (independent, busy, no lead gen) vs SKIP (franchise, DIY)
  - Outputs outreach-ready contact list with business intel

Outputs:
  data/partners/{combo_id}_partners.csv
  data/partners_master.csv  (all partners across all combos)

Run: python 7_partner_finder.py [--top N] [--combo COMBO_ID]

Notes:
  - Uses Google Maps scraping (no API key required)
  - Respects rate limits with randomized delays
  - Flags businesses likely to pay for leads based on signals
"""

import csv
import json
import time
import random
import argparse
import os
import sys
import re
from urllib.parse import quote_plus, urlparse
from datetime import datetime

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    os.system("pip install requests beautifulsoup4 lxml --break-system-packages -q")
    import requests
    from bs4 import BeautifulSoup

try:
    from rich.console import Console
    from rich.table import Table
    from rich import box
    from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn
except ImportError:
    os.system("pip install rich --break-system-packages -q")
    from rich.console import Console
    from rich.table import Table
    from rich import box
    from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn

console = Console()


# ─────────────────────────────────────────────
# PARTNER SCORING CONFIG
# ─────────────────────────────────────────────

# Franchise / national chain signals — skip these, they don't buy leads
FRANCHISE_SIGNALS = [
    "servpro", "servicemaster", "belfor", "restoration1", "911restoration",
    "terminix", "orkin", "rentokil", "pestco",
    "sunrun", "vivint", "sunnova", "tesla energy",
    "1-800-got-junk", "college hunks", "two men and a truck",
    "mayflower", "united van lines", "allied van lines",
    "davey tree", "bartlett tree",
    "home depot", "lowes", "menards",
    "carrier", "lennox", "trane",
    "owens corning", "gaf certified",
]

# Signals that a business is IDEAL for lead buying
IDEAL_SIGNALS = [
    "free estimate", "free quote", "call today", "call now",
    "licensed", "insured", "bonded", "locally owned",
    "family owned", "owner operated", "serving", "years of experience",
    "no job too small", "same day", "emergency",
]

# Lead networks that already operate in each niche
# (helps you understand the existing monetization ecosystem)
LEAD_NETWORKS_BY_NICHE = {
    "roofing": ["HomeAdvisor", "Angi", "Modernize", "Thumbtack", "EagleView"],
    "foundation repair": ["HomeAdvisor", "Angi", "BobVila", "Thumbtack"],
    "water damage restoration": ["HomeAdvisor", "Angi", "911Restoration network", "Thumbtack"],
    "mold remediation": ["HomeAdvisor", "Angi", "Thumbtack"],
    "fire damage restoration": ["HomeAdvisor", "Angi", "Thumbtack"],
    "hvac installation": ["HomeAdvisor", "Angi", "Modernize", "Thumbtack"],
    "furnace replacement": ["HomeAdvisor", "Angi", "Thumbtack"],
    "tree removal": ["HomeAdvisor", "Angi", "Thumbtack", "Bark"],
    "pest control": ["HomeAdvisor", "Angi", "Thumbtack", "Terminix leads"],
    "solar installation": ["EnergySage", "SolarReviews", "Modernize", "Sunrun partner"],
    "concrete coatings": ["HomeAdvisor", "Angi", "Thumbtack"],
    "window replacement": ["HomeAdvisor", "Angi", "Modernize", "Renewal by Andersen"],
    "siding replacement": ["HomeAdvisor", "Angi", "Modernize"],
    "junk removal": ["Thumbtack", "Angi", "TaskRabbit"],
    "moving company": ["HireAHelper", "Moving.com", "Thumbtack"],
    "plumbing repiping": ["HomeAdvisor", "Angi", "Thumbtack"],
    "electrical panel upgrade": ["HomeAdvisor", "Angi", "Thumbtack"],
    "deck building": ["HomeAdvisor", "Angi", "Thumbtack"],
    "sewage cleanup": ["HomeAdvisor", "Angi", "Thumbtack"],
    "irrigation installation": ["HomeAdvisor", "Angi", "Thumbtack"],
}

# Estimated lead prices by niche (what partners typically pay)
LEAD_PRICE_ESTIMATES = {
    "roofing":                {"low": 80,  "mid": 150, "high": 250, "exclusive_mult": 2.5},
    "foundation repair":      {"low": 100, "mid": 175, "high": 300, "exclusive_mult": 2.5},
    "water damage restoration":{"low": 150, "mid": 250, "high": 400, "exclusive_mult": 2.0},
    "mold remediation":       {"low": 100, "mid": 175, "high": 275, "exclusive_mult": 2.0},
    "fire damage restoration":{"low": 200, "mid": 350, "high": 500, "exclusive_mult": 2.0},
    "sewage cleanup":         {"low": 100, "mid": 175, "high": 275, "exclusive_mult": 2.0},
    "hvac installation":      {"low": 75,  "mid": 125, "high": 200, "exclusive_mult": 2.5},
    "furnace replacement":    {"low": 60,  "mid": 100, "high": 175, "exclusive_mult": 2.5},
    "electrical panel upgrade":{"low": 60, "mid": 100, "high": 175, "exclusive_mult": 2.5},
    "plumbing repiping":      {"low": 75,  "mid": 125, "high": 200, "exclusive_mult": 2.5},
    "tree removal":           {"low": 30,  "mid": 60,  "high": 100, "exclusive_mult": 3.0},
    "junk removal":           {"low": 20,  "mid": 40,  "high": 75,  "exclusive_mult": 3.0},
    "pest control":           {"low": 30,  "mid": 55,  "high": 90,  "exclusive_mult": 3.0},
    "irrigation installation":{"low": 50,  "mid": 85,  "high": 140, "exclusive_mult": 2.5},
    "moving company":         {"low": 40,  "mid": 70,  "high": 120, "exclusive_mult": 3.0},
    "solar installation":     {"low": 100, "mid": 200, "high": 400, "exclusive_mult": 2.0},
    "concrete coatings":      {"low": 50,  "mid": 90,  "high": 150, "exclusive_mult": 3.0},
    "window replacement":     {"low": 50,  "mid": 90,  "high": 150, "exclusive_mult": 2.5},
    "siding replacement":     {"low": 60,  "mid": 100, "high": 175, "exclusive_mult": 2.5},
    "deck building":          {"low": 60,  "mid": 100, "high": 175, "exclusive_mult": 2.5},
}


# ─────────────────────────────────────────────
# GOOGLE MAPS SCRAPER
# ─────────────────────────────────────────────

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def search_google_maps(query: str, country: str = "US") -> list[dict]:
    """
    Search Google Maps for businesses matching query.
    Returns list of business dicts.
    """
    encoded = quote_plus(query)
    # Use Google search with maps intent
    url = f"https://www.google.com/search?q={encoded}&tbm=lcl&num=20"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        businesses = []

        # Parse local results
        for div in soup.select("div.VkpGBb, div.cXedhc, div[data-hveid]")[:15]:
            name_tag = div.find(["h3", "span"], class_=re.compile("OSrXXb|dbg0pd|qBF1Pd"))
            rating_tag = div.find("span", class_=re.compile("yi40Hd|Aq14fc"))
            reviews_tag = div.find("span", class_=re.compile("RDApEe|NHThnb"))
            address_tag = div.find("span", class_=re.compile("rllt__details|LrzXr"))
            phone_tag = div.find("span", {"data-dtype": "d3ph"})

            if not name_tag:
                continue

            name = name_tag.get_text(strip=True)
            if not name or len(name) < 3:
                continue

            rating = 0.0
            if rating_tag:
                try:
                    rating = float(rating_tag.get_text(strip=True).replace(",", "."))
                except Exception:
                    pass

            review_count = 0
            if reviews_tag:
                nums = re.findall(r"\d+", reviews_tag.get_text())
                if nums:
                    review_count = int(nums[0])

            address = address_tag.get_text(strip=True) if address_tag else ""
            phone = phone_tag.get_text(strip=True) if phone_tag else ""

            businesses.append({
                "name": name,
                "rating": rating,
                "review_count": review_count,
                "address": address,
                "phone": phone,
                "website": "",  # Would need additional lookup
            })

        return businesses

    except Exception:
        return []


def search_google_organic(query: str) -> list[dict]:
    """
    Fallback: search Google organically for local businesses.
    """
    encoded = quote_plus(query)
    url = f"https://www.google.com/search?q={encoded}&num=15"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        businesses = []

        for g in soup.select("div.g")[:15]:
            link = g.find("a", href=True)
            title = g.find("h3")
            if not link or not title:
                continue

            href = link.get("href", "")
            if not href.startswith("http"):
                continue

            domain = urlparse(href).netloc.replace("www.", "")

            # Skip directories and national brands
            skip_domains = {"yelp.com", "angi.com", "homeadvisor.com", "thumbtack.com",
                          "houzz.com", "bbb.org", "facebook.com", "yellowpages.com"}
            if any(skip in domain for skip in skip_domains):
                continue

            businesses.append({
                "name": title.get_text(strip=True),
                "rating": 0.0,
                "review_count": 0,
                "address": "",
                "phone": "",
                "website": href,
                "domain": domain,
            })

        return businesses[:10]

    except Exception:
        return []


# ─────────────────────────────────────────────
# PARTNER SCORER
# ─────────────────────────────────────────────

def score_partner(business: dict, niche: str) -> dict:
    """
    Score a business as a potential lead partner.
    Returns enriched dict with scores and classification.
    """
    name = business.get("name", "").lower()
    website = business.get("website", "").lower()
    rating = float(business.get("rating", 0))
    review_count = int(business.get("review_count", 0))

    # ── Franchise check ──────────────────────────────────
    is_franchise = any(signal in name or signal in website for signal in FRANCHISE_SIGNALS)

    # ── Review signal ────────────────────────────────────
    # Ideal: 20-500 reviews (busy but not massive corp)
    # Too few = new/unreliable, too many = probably franchise
    if review_count == 0:
        review_score = 2  # unknown
    elif review_count < 10:
        review_score = 3  # new, risky
    elif review_count < 50:
        review_score = 7  # good indie
    elif review_count < 200:
        review_score = 9  # great sweet spot
    elif review_count < 500:
        review_score = 8  # solid business
    else:
        review_score = 4  # probably too big / franchise

    # ── Rating signal ────────────────────────────────────
    if rating == 0:
        rating_score = 5
    elif rating >= 4.5:
        rating_score = 10
    elif rating >= 4.0:
        rating_score = 8
    elif rating >= 3.5:
        rating_score = 5
    else:
        rating_score = 2

    # ── Ideal signals in name ────────────────────────────
    ideal_signal_count = sum(1 for s in IDEAL_SIGNALS if s in name)
    ideal_score = min(10, ideal_signal_count * 3 + 4)

    # ── Overall partner score ────────────────────────────
    if is_franchise:
        partner_score = 0
        classification = "SKIP_FRANCHISE"
    else:
        partner_score = round((review_score * 0.40 + rating_score * 0.35 + ideal_score * 0.25), 1)
        if partner_score >= 7:
            classification = "IDEAL"
        elif partner_score >= 5:
            classification = "PROSPECT"
        else:
            classification = "LOW_PRIORITY"

    # ── Lead price estimate ──────────────────────────────
    lead_prices = LEAD_PRICE_ESTIMATES.get(niche, {"low": 50, "mid": 100, "high": 175, "exclusive_mult": 2.5})

    return {
        **business,
        "is_franchise": is_franchise,
        "review_score": review_score,
        "rating_score": rating_score,
        "partner_score": partner_score,
        "classification": classification,
        "est_lead_price_low": lead_prices["low"],
        "est_lead_price_mid": lead_prices["mid"],
        "est_lead_price_high": lead_prices["high"],
        "est_exclusive_price": round(lead_prices["mid"] * lead_prices["exclusive_mult"]),
        "lead_networks": ", ".join(LEAD_NETWORKS_BY_NICHE.get(niche, [])),
    }


def generate_outreach_note(business: dict, niche: str, city: str) -> str:
    """Generate a personalized outreach note for each partner."""
    name = business.get("name", "the company")
    rating = business.get("rating", 0)
    reviews = business.get("review_count", 0)
    mid_price = business.get("est_lead_price_mid", 100)

    note = f"Hi, I run a lead gen site for {niche} in {city}. "

    if reviews > 30 and rating >= 4.0:
        note += f"Came across your business — {reviews} reviews at {rating}★ is impressive. "
        note += f"We generate exclusive {niche} leads in {city} and are looking for one quality partner. "
    else:
        note += f"We generate exclusive {niche} leads in {city}. "

    note += f"Leads are phone-verified, exclusive to you, and priced at ${mid_price}/lead. "
    note += f"I can send 2-3 test leads at no charge. Interested?"

    return note


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top", type=int, default=30, help="Process top N combos")
    parser.add_argument("--combo", type=str, default=None)
    parser.add_argument("--resume", action="store_true", default=True)
    args = parser.parse_args()

    ranked_path = "data/ranked_opportunities.csv"
    if not os.path.exists(ranked_path):
        console.print("[red]Error: Run scripts 1-4 first.[/red]")
        sys.exit(1)

    with open(ranked_path, "r", encoding="utf-8") as f:
        ranked = list(csv.DictReader(f))

    if args.combo:
        to_process = [r for r in ranked if r["combo_id"] == args.combo]
    else:
        to_process = [r for r in ranked if r["bucket"] in ("BUILD_NOW", "SEO_PLAY")][:args.top]

    console.print(f"\n[bold cyan]🤝 Partner Finder[/bold cyan]")
    console.print(f"   Finding partners for [yellow]{len(to_process)}[/yellow] markets\n")

    os.makedirs("data/partners", exist_ok=True)

    master_partners = []
    already_done = set()

    # Check resume
    master_path = "data/partners_master.csv"
    if args.resume and os.path.exists(master_path):
        with open(master_path, "r", encoding="utf-8") as f:
            existing = list(csv.DictReader(f))
            already_done = {r["combo_id"] for r in existing}
            master_partners = existing
        console.print(f"   Resuming — {len(already_done)} combos already done\n")

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TextColumn("•"),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Finding partners...", total=len(to_process))

        for row in to_process:
            combo_id = row["combo_id"]
            niche = row["niche"]
            city = row["city"]
            country = row["country"]

            if combo_id in already_done:
                progress.advance(task)
                continue

            query = f"{niche} company {city}"

            # Try Maps first, fall back to organic
            businesses = search_google_maps(query, country)
            if not businesses:
                time.sleep(random.uniform(1, 2))
                businesses = search_google_organic(query)

            # Score each
            scored = []
            for biz in businesses[:12]:
                scored_biz = score_partner(biz, niche)
                scored_biz["combo_id"] = combo_id
                scored_biz["niche"] = niche
                scored_biz["city"] = city
                scored_biz["country"] = country
                scored_biz["opportunity_score"] = row["final_opportunity_score"]
                scored_biz["outreach_note"] = generate_outreach_note(scored_biz, niche, city)
                scored.append(scored_biz)

            # Sort by partner score
            scored.sort(key=lambda x: x["partner_score"], reverse=True)

            # Save per-combo file
            if scored:
                combo_path = f"data/partners/{combo_id}_partners.csv"
                fields = ["name", "phone", "website", "address", "rating", "review_count",
                         "partner_score", "classification", "is_franchise",
                         "est_lead_price_low", "est_lead_price_mid", "est_lead_price_high",
                         "est_exclusive_price", "lead_networks", "outreach_note",
                         "niche", "city", "country", "combo_id", "opportunity_score"]

                with open(combo_path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
                    writer.writeheader()
                    writer.writerows(scored)

                master_partners.extend(scored)

            progress.advance(task)
            time.sleep(random.uniform(2.0, 4.0))

            # Save master checkpoint every 10
            if len(master_partners) % 50 == 0 and master_partners:
                _save_master(master_partners, master_path)

    _save_master(master_partners, master_path)

    # Summary
    ideal = [p for p in master_partners if p.get("classification") == "IDEAL"]
    prospects = [p for p in master_partners if p.get("classification") == "PROSPECT"]

    console.print(f"\n[bold green]✅ Partner search complete[/bold green]")
    console.print(f"   IDEAL partners:    [green]{len(ideal):,}[/green]")
    console.print(f"   PROSPECT partners: [yellow]{len(prospects):,}[/yellow]")
    console.print(f"   Total found:       {len(master_partners):,}")

    # Top partners table
    top_partners = sorted(ideal + prospects, key=lambda x: float(x.get("partner_score", 0)), reverse=True)[:15]

    if top_partners:
        table = Table(title="\nTop Partners to Contact", box=box.ROUNDED)
        table.add_column("Business", style="cyan", width=30)
        table.add_column("Niche", width=22)
        table.add_column("City", width=15)
        table.add_column("Rating", justify="right", width=7)
        table.add_column("Reviews", justify="right", width=8)
        table.add_column("Score", justify="right", width=7)
        table.add_column("Lead $", justify="right", width=8)
        table.add_column("Class", width=12)

        for p in top_partners:
            cls = p.get("classification", "")
            color = "green" if cls == "IDEAL" else "yellow"
            table.add_row(
                p.get("name", "")[:29],
                p.get("niche", "")[:21],
                p.get("city", ""),
                str(p.get("rating", "")),
                str(p.get("review_count", "")),
                str(p.get("partner_score", "")),
                f"${p.get('est_lead_price_mid', '')}",
                f"[{color}]{cls}[/{color}]",
            )

        console.print(table)

    console.print(f"\n📁 Master list: [bold]data/partners_master.csv[/bold]")
    console.print(f"\n→ Next step: run  [bold]python 8_ads_campaign_builder.py[/bold]")


def _save_master(partners: list, path: str):
    if not partners:
        return
    fields = list(partners[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(partners)


if __name__ == "__main__":
    main()
