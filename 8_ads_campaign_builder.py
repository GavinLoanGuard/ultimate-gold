"""
Script 8: Google Ads Campaign Builder
======================================
For each winning opportunity, generates a complete Google Ads campaign structure:
  - Campaign settings (budget, bidding, geo targeting)
  - Ad groups organized by intent cluster
  - Headlines + descriptions for RSAs (Responsive Search Ads)
  - Negative keyword lists
  - Ad extensions (callouts, sitelinks, call, location)
  - Conversion tracking recommendations

Outputs:
  data/ads/{combo_id}_campaign.txt    (human-readable brief)
  data/ads/{combo_id}_campaign.csv    (structured for Google Ads Editor import)
  data/ads/master_campaigns.csv       (all campaigns summary)

Run: python 8_ads_campaign_builder.py [--top N] [--combo COMBO_ID]
"""

import csv
import os
import sys
import argparse
from datetime import datetime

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
# AD COPY TEMPLATES
# ─────────────────────────────────────────────

# Headlines by intent (max 30 chars each for Google Ads)
HEADLINE_TEMPLATES = {
    "brand_trust": [
        "{niche_short} {city}",
        "Licensed & Insured {city}",
        "Local {niche_short} Experts",
        "Trusted {city} {niche_short}",
        "{city}'s Top {niche_short}",
        "Rated 5★ in {city}",
        "Family Owned {city}",
        "Local Experts Near You",
    ],
    "offer": [
        "Free Estimate Today",
        "Free Same-Day Quote",
        "No Obligation Quote",
        "Get Your Free Quote",
        "Free On-Site Estimate",
        "Call for Free Quote",
        "100% Free Estimates",
        "Financing Available",
    ],
    "urgency": [
        "24/7 Emergency Service",
        "Same-Day Service Available",
        "Call Now — Fast Response",
        "We Answer Every Call",
        "Available This Week",
        "Fast Response Guaranteed",
        "Emergency? Call Now",
        "Book Online Instantly",
    ],
    "value": [
        "Competitive Rates {city}",
        "Best Price Guarantee",
        "Affordable & Quality",
        "Fair & Upfront Pricing",
        "No Hidden Fees Ever",
        "Price Match Available",
        "Save on {niche_short}",
        "{year} Special Pricing",
    ],
    "social_proof": [
        "500+ Happy Customers",
        "4.9★ Google Reviews",
        "A+ BBB Rated Company",
        "100+ 5-Star Reviews",
        "Top Rated Near You",
        "Trusted by {city}",
        "Certified Professionals",
        "{years}+ Years Experience",
    ],
}

# Descriptions (max 90 chars each)
DESCRIPTION_TEMPLATES = {
    "homepage": [
        "Expert {niche} in {city}. Licensed, insured & local. Free estimate — call or book online today!",
        "Serving {city} homeowners since {founded}. Professional {niche} with upfront pricing. Free quotes!",
        "{city}'s trusted {niche} company. Fast response, quality work, guaranteed satisfaction. Call now!",
        "Get a free {niche} estimate in {city}. No obligation, competitive pricing, local experts you trust.",
    ],
    "emergency": [
        "Emergency {niche} in {city}. We respond in 60 minutes or less — 24/7, 365 days a year. Call now!",
        "{city} emergency {niche} available 24/7. Fast response, insurance approved, certified technicians.",
        "Don't wait — emergency {niche} in {city} available now. Free assessment, same-day response. Call!",
    ],
    "cost": [
        "Wondering what {niche} costs in {city}? Get a detailed, no-surprise quote from local experts today.",
        "Transparent {niche} pricing in {city}. See real costs upfront — no hidden fees. Free estimate today!",
        "Compare {niche} quotes in {city}. We offer competitive pricing & flexible financing. Free estimate.",
    ],
}

# Negative keywords (universal)
UNIVERSAL_NEGATIVES = [
    "diy", "how to", "tutorial", "youtube", "video", "training",
    "school", "course", "certification", "license exam", "become a",
    "salary", "jobs", "career", "hire me", "employment",
    "wholesale", "supplier", "distributor", "bulk",
    "free", "volunteer",
    "history of", "wikipedia",
]

# Negative keywords by niche
NICHE_NEGATIVES = {
    "roofing": ["shingles buy", "diy roof", "roofing materials", "roofing supplies", "tin roof barn"],
    "foundation repair": ["foundation makeup", "foundation concealer", "foundation primer", "liquid foundation"],
    "water damage restoration": ["water damage movie", "water damage phone", "screen repair", "data recovery"],
    "mold remediation": ["mold recipe", "mold cheese", "mold bread", "cast mold", "injection mold"],
    "pest control": ["pest control game", "digital pest", "software pest"],
    "tree removal": ["tree removal minecraft", "tree removal game", "remove tree python"],
    "solar installation": ["solar system kids", "solar panels cost calculator only", "diy solar kit"],
    "concrete coatings": ["concrete mix", "concrete calculator", "concrete blocks buy"],
    "moving company": ["moving company simulator", "moving company tycoon", "moving abroad guide"],
    "hvac installation": ["hvac school", "hvac certification", "hvac book", "hvac training"],
    "junk removal": ["junk removal app", "junk email", "junk food removal diet"],
}

# Sitelink extensions
SITELINK_TEMPLATES = [
    {"text": "Free Estimate",      "desc1": "No obligation quote",         "desc2": "Call or book online"},
    {"text": "Our Services",       "desc1": "Full service {niche}",         "desc2": "See what we offer"},
    {"text": "About Us",           "desc1": "Local, licensed & insured",   "desc2": "{years}+ years in {city}"},
    {"text": "Reviews",            "desc1": "See what customers say",      "desc2": "4.9★ average rating"},
    {"text": "Emergency Service",  "desc1": "Available 24/7",              "desc2": "Call now for help"},
    {"text": "Pricing",            "desc1": "Transparent, fair pricing",   "desc2": "No hidden fees"},
]

# Callout extensions
CALLOUT_TEMPLATES = [
    "Licensed & Insured",
    "Free Estimates",
    "Same-Day Service",
    "24/7 Availability",
    "Local Experts",
    "100% Satisfaction Guarantee",
    "Financing Available",
    "No Hidden Fees",
    "5-Star Rated",
    "Family Owned",
]

# Structured snippet headers
STRUCTURED_SNIPPETS = {
    "roofing":                {"header": "Services", "values": ["Roof Replacement", "Roof Repair", "Metal Roofing", "Leak Repair", "Shingle Roofing"]},
    "foundation repair":      {"header": "Services", "values": ["Foundation Repair", "Waterproofing", "Crack Repair", "Underpinning", "Crawl Space"]},
    "water damage restoration":{"header": "Services", "values": ["Water Extraction", "Flood Cleanup", "Drying & Dehumidification", "Mold Prevention", "Insurance Claims"]},
    "mold remediation":       {"header": "Services", "values": ["Mold Testing", "Mold Removal", "Air Quality Testing", "Attic Mold", "Black Mold Removal"]},
    "fire damage restoration":{"header": "Services", "values": ["Fire Cleanup", "Smoke Damage", "Soot Removal", "Odor Removal", "Structural Repair"]},
    "hvac installation":      {"header": "Services", "values": ["AC Installation", "Furnace Install", "Heat Pumps", "Ductwork", "Mini-Splits"]},
    "tree removal":           {"header": "Services", "values": ["Tree Removal", "Tree Trimming", "Stump Grinding", "Emergency Removal", "Land Clearing"]},
    "pest control":           {"header": "Services", "values": ["Termite Control", "Rodent Control", "Ant Treatment", "Bed Bugs", "Cockroach Control"]},
    "solar installation":     {"header": "Services", "values": ["Solar Panels", "Battery Storage", "Roof Solar", "Ground Mount", "EV Charging"]},
    "concrete coatings":      {"header": "Services", "values": ["Epoxy Floors", "Garage Coatings", "Patio Coatings", "Flake Flooring", "Metallic Epoxy"]},
}


# ─────────────────────────────────────────────
# CAMPAIGN BUILDER
# ─────────────────────────────────────────────

def build_campaign(row: dict) -> dict:
    """Build complete campaign structure for a combo."""
    niche = row["niche"]
    city = row["city"]
    state = row["state_province"]
    country = row["country"]
    cpc = float(row.get("cpc_estimate") or 25)
    combo_id = row["combo_id"]
    year = datetime.now().year

    # Niche short name (for headlines)
    niche_words = niche.split()
    niche_short = " ".join(niche_words[:2]).title() if len(niche_words) > 2 else niche.title()
    # Enforce 30 char limit for headlines
    if len(niche_short) > 20:
        niche_short = niche_words[0].title()

    # Budget recommendation
    # Target: 30-50 clicks/day at estimated CPC
    # Start conservative: 20 clicks/day
    daily_budget_usd = round(cpc * 20)
    daily_budget_usd = max(30, min(200, daily_budget_usd))  # floor $30, cap $200

    # Bidding strategy
    if cpc < 20:
        bidding = "Maximize Clicks (start) → Target CPA after 50 conversions"
    elif cpc < 50:
        bidding = "Manual CPC (start at ${:.0f}) → Target CPA after 30 conversions".format(cpc * 0.8)
    else:
        bidding = "Manual CPC (start at ${:.0f}) → Target CPA after 20 conversions".format(cpc * 0.7)

    # Ad groups
    ad_groups = build_ad_groups(niche, niche_short, city, state, year)

    # Negative keywords
    negatives = UNIVERSAL_NEGATIVES + NICHE_NEGATIVES.get(niche, [])

    # Extensions
    sitelinks = []
    for sl in SITELINK_TEMPLATES[:4]:
        sitelinks.append({
            "text": sl["text"],
            "desc1": sl["desc1"].format(niche=niche, niche_short=niche_short, years="10", city=city),
            "desc2": sl["desc2"].format(niche=niche, years="10", city=city),
        })

    callouts = CALLOUT_TEMPLATES[:8]

    snippet = STRUCTURED_SNIPPETS.get(niche, {"header": "Services", "values": [niche.title()]})

    # Geo targeting
    if country == "US":
        geo_target = f"{city}, {state}, United States"
        geo_radius = "25 miles"
    else:
        geo_target = f"{city}, {state}, Canada"
        geo_radius = "40 km"

    return {
        "combo_id": combo_id,
        "niche": niche,
        "city": city,
        "state": state,
        "country": country,
        "campaign_name": f"{niche.title()} | {city} | {country}",
        "daily_budget_usd": daily_budget_usd,
        "bidding_strategy": bidding,
        "geo_target": geo_target,
        "geo_radius": geo_radius,
        "ad_groups": ad_groups,
        "negative_keywords": negatives,
        "sitelinks": sitelinks,
        "callouts": callouts,
        "structured_snippet": snippet,
        "call_extension": True,
        "location_extension": True,
        "year": year,
        "niche_short": niche_short,
    }


def build_ad_groups(niche: str, niche_short: str, city: str, state: str, year: int) -> list[dict]:
    """Build ad groups with keywords and RSA copy."""
    ad_groups = []

    # ── Ad Group 1: Broad Intent (homepage) ──────────────
    ag1_keywords = [
        f"{niche} {city}",
        f"{niche} {city} {state}",
        f"{niche} company {city}",
        f"best {niche} {city}",
        f"local {niche} {city}",
        f"{niche} near me",
        f"{niche} contractor {city}",
        f"hire {niche} {city}",
    ]
    ag1_headlines = _pick_headlines(niche_short, city, year, ["brand_trust", "offer", "social_proof"])
    ag1_descs = [
        _fmt_desc(DESCRIPTION_TEMPLATES["homepage"][0], niche, niche_short, city, year),
        _fmt_desc(DESCRIPTION_TEMPLATES["homepage"][2], niche, niche_short, city, year),
    ]
    ad_groups.append({
        "ad_group": f"{niche_short} {city} — General",
        "keywords": ag1_keywords,
        "match_types": ["Phrase", "Phrase", "Phrase", "Broad", "Broad", "Exact", "Phrase", "Phrase"],
        "headlines": ag1_headlines,
        "descriptions": ag1_descs,
        "final_url": "/",
    })

    # ── Ad Group 2: Emergency Intent ──────────────────────
    ag2_keywords = [
        f"emergency {niche} {city}",
        f"24 hour {niche} {city}",
        f"24/7 {niche} {city}",
        f"urgent {niche} {city}",
        f"same day {niche} {city}",
        f"{niche} emergency near me",
        f"emergency {niche} near me",
    ]
    ag2_headlines = _pick_headlines(niche_short, city, year, ["urgency", "brand_trust", "offer"])
    ag2_descs = [
        _fmt_desc(DESCRIPTION_TEMPLATES["emergency"][0], niche, niche_short, city, year),
        _fmt_desc(DESCRIPTION_TEMPLATES["emergency"][1], niche, niche_short, city, year),
    ]
    ad_groups.append({
        "ad_group": f"{niche_short} {city} — Emergency",
        "keywords": ag2_keywords,
        "match_types": ["Exact", "Phrase", "Phrase", "Phrase", "Phrase", "Exact", "Exact"],
        "headlines": ag2_headlines,
        "descriptions": ag2_descs,
        "final_url": "/emergency/",
    })

    # ── Ad Group 3: Cost / Pricing Intent ─────────────────
    ag3_keywords = [
        f"{niche} cost {city}",
        f"{niche} price {city}",
        f"how much does {niche} cost",
        f"{niche} pricing {city}",
        f"affordable {niche} {city}",
        f"cheap {niche} {city}",
        f"{niche} free estimate {city}",
        f"{niche} quotes {city}",
    ]
    ag3_headlines = _pick_headlines(niche_short, city, year, ["value", "offer", "brand_trust"])
    ag3_descs = [
        _fmt_desc(DESCRIPTION_TEMPLATES["cost"][0], niche, niche_short, city, year),
        _fmt_desc(DESCRIPTION_TEMPLATES["cost"][2], niche, niche_short, city, year),
    ]
    ad_groups.append({
        "ad_group": f"{niche_short} {city} — Cost/Pricing",
        "keywords": ag3_keywords,
        "match_types": ["Phrase", "Phrase", "Broad", "Phrase", "Phrase", "Phrase", "Exact", "Phrase"],
        "headlines": ag3_headlines,
        "descriptions": ag3_descs,
        "final_url": "/cost/",
    })

    # ── Ad Group 4: Trust / Reviews Intent ───────────────
    ag4_keywords = [
        f"best {niche} company {city}",
        f"top rated {niche} {city}",
        f"licensed {niche} {city}",
        f"insured {niche} {city}",
        f"reputable {niche} {city}",
        f"{niche} reviews {city}",
    ]
    ag4_headlines = _pick_headlines(niche_short, city, year, ["social_proof", "brand_trust", "offer"])
    ad_groups.append({
        "ad_group": f"{niche_short} {city} — Trust/Reviews",
        "keywords": ag4_keywords,
        "match_types": ["Phrase"] * 6,
        "headlines": ag4_headlines,
        "descriptions": ag3_descs,
        "final_url": "/reviews/",
    })

    return ad_groups


def _pick_headlines(niche_short: str, city: str, year: int, categories: list) -> list[str]:
    """Pick 10-15 headlines across intent categories."""
    headlines = []
    for cat in categories:
        pool = HEADLINE_TEMPLATES.get(cat, [])
        for h in pool[:4]:
            formatted = h.format(
                niche_short=niche_short,
                city=city,
                year=year,
                years="10",
            )[:30]  # Hard 30 char limit
            headlines.append(formatted)
    return headlines[:15]


def _fmt_desc(template: str, niche: str, niche_short: str, city: str, year: int) -> str:
    return template.format(
        niche=niche,
        niche_short=niche_short,
        city=city,
        year=year,
        founded=str(year - 10),
    )[:90]


# ─────────────────────────────────────────────
# OUTPUT WRITERS
# ─────────────────────────────────────────────

def write_campaign_txt(campaign: dict, output_path: str):
    """Write human-readable campaign brief."""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("=" * 70 + "\n")
        f.write(f"GOOGLE ADS CAMPAIGN BRIEF\n")
        f.write(f"{campaign['niche'].upper()} — {campaign['city']}, {campaign['state']}, {campaign['country']}\n")
        f.write("=" * 70 + "\n\n")

        f.write("CAMPAIGN SETTINGS\n")
        f.write("-" * 40 + "\n")
        f.write(f"  Campaign Name:    {campaign['campaign_name']}\n")
        f.write(f"  Daily Budget:     ${campaign['daily_budget_usd']}/day\n")
        f.write(f"  Bidding:          {campaign['bidding_strategy']}\n")
        f.write(f"  Geo Target:       {campaign['geo_target']}\n")
        f.write(f"  Radius:           {campaign['geo_radius']}\n")
        f.write(f"  Network:          Search only (no Display)\n")
        f.write(f"  Device:           All (mobile bid adj: +20%)\n")
        f.write(f"  Schedule:         All hours (consider +15% Mon-Fri 7am-7pm)\n\n")

        f.write("AD EXTENSIONS\n")
        f.write("-" * 40 + "\n")
        f.write(f"  Call Extension:     YES — Show phone number\n")
        f.write(f"  Location Extension: YES — Link Google Business Profile\n")
        f.write(f"  Callouts:\n")
        for c in campaign["callouts"]:
            f.write(f"    • {c}\n")
        f.write(f"  Sitelinks:\n")
        for sl in campaign["sitelinks"]:
            f.write(f"    • {sl['text']}: {sl['desc1']} | {sl['desc2']}\n")
        snippet = campaign["structured_snippet"]
        f.write(f"  Structured Snippet: {snippet['header']} — {', '.join(snippet['values'])}\n\n")

        f.write("NEGATIVE KEYWORDS\n")
        f.write("-" * 40 + "\n")
        neg_chunks = [campaign["negative_keywords"][i:i+8] for i in range(0, len(campaign["negative_keywords"]), 8)]
        for chunk in neg_chunks:
            f.write(f"  {', '.join(chunk)}\n")
        f.write("\n")

        for ag in campaign["ad_groups"]:
            f.write(f"\n{'─' * 60}\n")
            f.write(f"AD GROUP: {ag['ad_group'].upper()}\n")
            f.write(f"{'─' * 60}\n")
            f.write(f"Final URL: {ag['final_url']}\n\n")

            f.write("Keywords:\n")
            for kw, mt in zip(ag["keywords"], ag.get("match_types", ["Phrase"] * 20)):
                mt_format = {"Exact": "[{}]", "Phrase": '"{}"', "Broad": "{}"}.get(mt, '"{}"')
                f.write(f"  {mt_format.format(kw)}\n")

            f.write("\nResponsive Search Ad (RSA):\n")
            f.write("  Headlines (add ALL to RSA):\n")
            for i, h in enumerate(ag["headlines"], 1):
                f.write(f"    H{i:02d}: {h}  ({len(h)}/30 chars)\n")
            f.write("  Descriptions:\n")
            for i, d in enumerate(ag["descriptions"], 1):
                f.write(f"    D{i:02d}: {d}  ({len(d)}/90 chars)\n")

        f.write(f"\n{'=' * 70}\n")
        f.write("CONVERSION TRACKING SETUP\n")
        f.write("-" * 40 + "\n")
        f.write("  1. Phone call clicks (Google forwarding number)\n")
        f.write("  2. Form submissions (thank you page URL or Google Tag)\n")
        f.write("  3. Call duration > 60 seconds = qualified lead\n")
        f.write("  4. Import offline conversions after partner confirms lead quality\n")
        f.write(f"\n{'=' * 70}\n")
        f.write("END OF CAMPAIGN BRIEF\n")


def write_campaign_csv(campaign: dict, output_path: str):
    """Write structured CSV for Google Ads Editor import."""
    rows = []
    campaign_name = campaign["campaign_name"]

    for ag in campaign["ad_groups"]:
        # Keyword rows
        for kw, mt in zip(ag["keywords"], ag.get("match_types", ["Phrase"] * 20)):
            rows.append({
                "Type": "Keyword",
                "Campaign": campaign_name,
                "Ad Group": ag["ad_group"],
                "Keyword": kw,
                "Match Type": mt,
                "Max CPC": "",
                "Final URL": "",
                "Headline 1": "",
                "Headline 2": "",
                "Description 1": "",
            })

        # Ad row
        headlines = ag["headlines"]
        descs = ag["descriptions"]
        rows.append({
            "Type": "Responsive Search Ad",
            "Campaign": campaign_name,
            "Ad Group": ag["ad_group"],
            "Keyword": "",
            "Match Type": "",
            "Max CPC": "",
            "Final URL": ag["final_url"],
            "Headline 1": headlines[0] if len(headlines) > 0 else "",
            "Headline 2": headlines[1] if len(headlines) > 1 else "",
            "Description 1": descs[0] if len(descs) > 0 else "",
        })

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--combo", type=str, default=None)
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
        to_process = ranked[:args.top]

    console.print(f"\n[bold cyan]📣 Google Ads Campaign Builder[/bold cyan]")
    console.print(f"   Building campaigns for [yellow]{len(to_process)}[/yellow] opportunities\n")

    os.makedirs("data/ads", exist_ok=True)

    master_rows = []
    built = 0

    for row in to_process:
        campaign = build_campaign(row)

        txt_path = f"data/ads/{row['combo_id']}_campaign.txt"
        csv_path = f"data/ads/{row['combo_id']}_campaign.csv"

        write_campaign_txt(campaign, txt_path)
        write_campaign_csv(campaign, csv_path)

        master_rows.append({
            "combo_id": row["combo_id"],
            "campaign_name": campaign["campaign_name"],
            "niche": campaign["niche"],
            "city": campaign["city"],
            "country": campaign["country"],
            "daily_budget_usd": campaign["daily_budget_usd"],
            "ad_group_count": len(campaign["ad_groups"]),
            "keyword_count": sum(len(ag["keywords"]) for ag in campaign["ad_groups"]),
            "bidding": campaign["bidding_strategy"][:50],
            "txt_file": txt_path,
            "csv_file": csv_path,
        })

        built += 1
        console.print(f"  ✓ [cyan]{campaign['niche']}[/cyan] — {campaign['city']}  "
                      f"(${campaign['daily_budget_usd']}/day, {len(campaign['ad_groups'])} ad groups)")

    # Save master summary
    master_path = "data/ads/master_campaigns.csv"
    if master_rows:
        with open(master_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(master_rows[0].keys()))
            writer.writeheader()
            writer.writerows(master_rows)

    console.print(f"\n[bold green]✅ {built} campaigns built[/bold green]")
    console.print(f"   Total ad groups:  {sum(r['ad_group_count'] for r in master_rows)}")
    console.print(f"   Total keywords:   {sum(r['keyword_count'] for r in master_rows):,}")

    # Show sample
    table = Table(title="\nCampaign Budget Summary", box=box.ROUNDED)
    table.add_column("Niche", style="cyan", width=28)
    table.add_column("City", width=15)
    table.add_column("Daily Budget", justify="right", width=13)
    table.add_column("Ad Groups", justify="right", width=10)
    table.add_column("Keywords", justify="right", width=10)

    for r in master_rows[:10]:
        table.add_row(
            r["niche"],
            r["city"],
            f"${r['daily_budget_usd']}/day",
            str(r["ad_group_count"]),
            str(r["keyword_count"]),
        )

    console.print(table)
    console.print(f"\n📁 Campaign files: [bold]data/ads/[/bold]")
    console.print(f"\n→ Next step: run  [bold]python 9_landing_page_generator.py[/bold]")


if __name__ == "__main__":
    main()
