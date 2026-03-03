"""
Script 5: Keyword Builder
==========================
For each top opportunity (BUILD_NOW tier), generates a complete
keyword cluster organized by page/intent type.

Outputs: data/keyword_clusters/{combo_id}.csv
         data/keyword_clusters_summary.csv

Run: python 5_keyword_builder.py [--top N] [--bucket BUILD_NOW|SEO_PLAY]
"""

import csv
import os
import sys
import itertools
import argparse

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
# KEYWORD TEMPLATES
# ─────────────────────────────────────────────

# Intent modifiers by page type
PAGE_TEMPLATES = {
    "homepage": {
        "intent": "navigational_commercial",
        "modifiers": [
            "{niche} {city}",
            "{niche} {city} {state}",
            "{niche} company {city}",
            "{niche} services {city}",
            "best {niche} {city}",
            "top {niche} {city}",
            "{niche} near me",
            "local {niche} {city}",
            "{niche} {city} area",
            "professional {niche} {city}",
        ]
    },
    "emergency": {
        "intent": "urgent_commercial",
        "modifiers": [
            "emergency {niche} {city}",
            "24 hour {niche} {city}",
            "24/7 {niche} {city}",
            "urgent {niche} {city}",
            "same day {niche} {city}",
            "{niche} emergency near me",
            "after hours {niche} {city}",
        ]
    },
    "cost_pricing": {
        "intent": "informational_commercial",
        "modifiers": [
            "{niche} cost {city}",
            "{niche} price {city}",
            "how much does {niche} cost {city}",
            "{niche} cost estimate {city}",
            "average {niche} cost {city}",
            "{niche} pricing {city}",
            "cheap {niche} {city}",
            "affordable {niche} {city}",
            "{niche} free estimate {city}",
        ]
    },
    "hiring": {
        "intent": "transactional",
        "modifiers": [
            "hire {niche} {city}",
            "{niche} contractor {city}",
            "{niche} companies {city}",
            "find {niche} {city}",
            "book {niche} {city}",
            "{niche} quotes {city}",
            "{niche} estimate {city}",
            "licensed {niche} {city}",
            "insured {niche} {city}",
        ]
    },
    "reviews": {
        "intent": "research",
        "modifiers": [
            "best {niche} {city} reviews",
            "{niche} reviews {city}",
            "rated {niche} {city}",
            "top rated {niche} {city}",
            "{niche} recommendations {city}",
        ]
    },
}

# Sub-service variants by niche
NICHE_SUB_SERVICES = {
    "roofing": [
        "roof replacement", "roof repair", "shingle roof", "metal roof",
        "flat roof", "roof inspection", "leak repair", "roof installation",
    ],
    "foundation repair": [
        "basement waterproofing", "foundation crack repair", "crawl space repair",
        "foundation underpinning", "concrete leveling", "sinking foundation",
        "bowed walls repair",
    ],
    "water damage restoration": [
        "flood cleanup", "water extraction", "basement flooding",
        "burst pipe cleanup", "sewage backup cleanup", "moisture damage",
        "water damage repair",
    ],
    "mold remediation": [
        "black mold removal", "mold testing", "mold inspection",
        "mold treatment", "mold cleanup", "attic mold removal",
    ],
    "fire damage restoration": [
        "smoke damage cleanup", "fire cleanup", "soot removal",
        "fire damage repair", "smoke odor removal", "fire restoration",
    ],
    "hvac installation": [
        "air conditioner installation", "furnace installation", "heat pump installation",
        "central air installation", "ductwork installation", "mini split installation",
        "ac replacement",
    ],
    "furnace replacement": [
        "furnace installation", "furnace repair", "heating system replacement",
        "boiler replacement", "forced air furnace", "gas furnace installation",
    ],
    "tree removal": [
        "tree trimming", "tree cutting", "stump removal", "stump grinding",
        "large tree removal", "dead tree removal", "emergency tree removal",
    ],
    "pest control": [
        "termite control", "ant exterminator", "rodent control", "bed bug treatment",
        "wasp nest removal", "cockroach exterminator", "spider control",
    ],
    "solar installation": [
        "solar panels", "residential solar", "solar panel installation",
        "home solar system", "solar energy installation", "rooftop solar",
    ],
    "concrete coatings": [
        "epoxy garage floor", "garage floor coating", "concrete resurfacing",
        "polyurea floor coating", "decorative concrete", "driveway coating",
    ],
    "window replacement": [
        "window installation", "double pane windows", "energy efficient windows",
        "vinyl windows", "bay window installation", "window upgrade",
    ],
    "siding replacement": [
        "vinyl siding", "fiber cement siding", "siding installation",
        "siding repair", "exterior siding", "hardie board siding",
    ],
    "junk removal": [
        "furniture removal", "appliance removal", "debris removal",
        "estate cleanout", "hoarding cleanup", "construction debris",
        "dumpster rental",
    ],
    "moving company": [
        "local movers", "long distance movers", "residential movers",
        "apartment movers", "piano movers", "storage and moving",
    ],
    "plumbing repiping": [
        "pipe replacement", "repiping", "copper repiping", "pex repiping",
        "whole house repipe", "galvanized pipe replacement",
    ],
    "electrical panel upgrade": [
        "panel replacement", "electrical upgrade", "breaker box replacement",
        "200 amp upgrade", "electrical panel installation", "fuse box replacement",
    ],
    "deck building": [
        "deck installation", "composite deck", "deck contractor",
        "patio deck", "wood deck", "deck replacement", "deck builder",
    ],
    "sewage cleanup": [
        "sewage backup cleanup", "sewer line repair", "drain cleaning",
        "sewage damage restoration", "raw sewage cleanup",
    ],
    "irrigation installation": [
        "sprinkler system installation", "lawn irrigation", "drip irrigation",
        "sprinkler repair", "irrigation system repair", "in-ground sprinklers",
    ],
}


# ─────────────────────────────────────────────
# KEYWORD GENERATOR
# ─────────────────────────────────────────────

def generate_keyword_cluster(niche: str, city: str, state: str, country: str) -> list[dict]:
    """Generate full keyword cluster for a niche × city combo."""
    keywords = []

    # 1. Page-level keywords
    for page_type, config in PAGE_TEMPLATES.items():
        for template in config["modifiers"]:
            kw = template.format(
                niche=niche,
                city=city,
                state=state,
            ).strip()

            keywords.append({
                "keyword": kw,
                "page_type": page_type,
                "intent": config["intent"],
                "source": "page_template",
                "sub_service": "",
                "priority": "primary" if page_type in ("homepage", "hiring") else "secondary",
            })

    # 2. Sub-service keywords
    sub_services = NICHE_SUB_SERVICES.get(niche, [])
    for sub in sub_services:
        # Primary sub-service terms
        keywords.append({
            "keyword": f"{sub} {city}",
            "page_type": "sub_service",
            "intent": "transactional",
            "source": "sub_service",
            "sub_service": sub,
            "priority": "primary",
        })
        keywords.append({
            "keyword": f"{sub} {city} {state}",
            "page_type": "sub_service",
            "intent": "transactional",
            "source": "sub_service",
            "sub_service": sub,
            "priority": "secondary",
        })
        keywords.append({
            "keyword": f"{sub} near me",
            "page_type": "sub_service",
            "intent": "transactional",
            "source": "sub_service",
            "sub_service": sub,
            "priority": "secondary",
        })

    # 3. Neighborhood / area variants (for major markets)
    location_variants = get_area_variants(city, country)
    for variant in location_variants:
        keywords.append({
            "keyword": f"{niche} {variant}",
            "page_type": "geo_variant",
            "intent": "transactional",
            "source": "geo_variant",
            "sub_service": "",
            "priority": "tertiary",
        })

    # Dedupe
    seen = set()
    unique_keywords = []
    for kw in keywords:
        key = kw["keyword"].lower().strip()
        if key not in seen:
            seen.add(key)
            unique_keywords.append(kw)

    return unique_keywords


def get_area_variants(city: str, country: str) -> list[str]:
    """Return neighborhood/area variants for a city."""
    # Common area suffixes
    variants = [f"{city} area", f"greater {city}", f"{city} suburbs"]

    # Known city → neighborhoods map (expand as needed)
    NEIGHBORHOOD_MAP = {
        "Calgary": ["NW Calgary", "SW Calgary", "NE Calgary", "SE Calgary", "Beltline", "Kensington"],
        "Toronto": ["North York", "Scarborough", "Etobicoke", "Mississauga", "Brampton", "Markham"],
        "Vancouver": ["Burnaby", "Richmond", "Surrey", "Coquitlam", "North Vancouver"],
        "Edmonton": ["Sherwood Park", "St. Albert", "Leduc", "Spruce Grove"],
        "Houston": ["Sugar Land", "Katy", "The Woodlands", "Pearland", "Pasadena"],
        "Dallas": ["Plano", "Frisco", "McKinney", "Irving", "Garland"],
        "Chicago": ["Naperville", "Aurora", "Joliet", "Evanston", "Schaumburg"],
        "Los Angeles": ["Pasadena", "Glendale", "Burbank", "Long Beach", "Santa Monica"],
        "Phoenix": ["Scottsdale", "Tempe", "Mesa", "Chandler", "Gilbert"],
        "Denver": ["Aurora", "Lakewood", "Arvada", "Westminster", "Thornton"],
        "Seattle": ["Bellevue", "Kirkland", "Redmond", "Renton", "Tacoma"],
        "Atlanta": ["Alpharetta", "Marietta", "Decatur", "Sandy Springs", "Roswell"],
    }

    if city in NEIGHBORHOOD_MAP:
        variants.extend(NEIGHBORHOOD_MAP[city])

    return variants


def suggest_site_architecture(niche: str, city: str, keywords: list[dict]) -> list[dict]:
    """
    Given a keyword cluster, suggest optimal site page structure.
    """
    pages = []

    # Homepage
    pages.append({
        "page": "Homepage",
        "url_slug": "/",
        "page_type": "homepage",
        "purpose": f"Main landing page for {niche} in {city}",
        "keyword_count": len([k for k in keywords if k["page_type"] == "homepage"]),
    })

    # Sub-service pages
    sub_services_present = list(set(k["sub_service"] for k in keywords if k["sub_service"]))
    for sub in sub_services_present[:6]:  # Top 6 sub-services
        slug = sub.lower().replace(" ", "-")
        pages.append({
            "page": sub.title(),
            "url_slug": f"/{slug}/",
            "page_type": "sub_service",
            "purpose": f"Dedicated page for {sub} in {city}",
            "keyword_count": len([k for k in keywords if k["sub_service"] == sub]),
        })

    # Cost/Pricing page
    pages.append({
        "page": "Cost & Pricing",
        "url_slug": f"/{niche.replace(' ', '-')}-cost-{city.lower().replace(' ', '-')}/",
        "page_type": "cost_pricing",
        "purpose": "Converts research-phase visitors with transparent pricing",
        "keyword_count": len([k for k in keywords if k["page_type"] == "cost_pricing"]),
    })

    # Emergency page (for relevant niches)
    emergency_niches = ["water damage restoration", "mold remediation", "fire damage restoration",
                        "sewage cleanup", "hvac installation", "furnace replacement",
                        "plumbing repiping", "roofing", "electrical panel upgrade"]
    if niche in emergency_niches:
        pages.append({
            "page": "Emergency Service",
            "url_slug": f"/emergency-{niche.replace(' ', '-')}-{city.lower().replace(' ', '-')}/",
            "page_type": "emergency",
            "purpose": "24/7 urgent service page — highest intent, highest conversion",
            "keyword_count": len([k for k in keywords if k["page_type"] == "emergency"]),
        })

    # Reviews/About page
    pages.append({
        "page": "Reviews & Credentials",
        "url_slug": "/reviews/",
        "page_type": "reviews",
        "purpose": "Social proof + trust building for fence-sitters",
        "keyword_count": len([k for k in keywords if k["page_type"] == "reviews"]),
    })

    # Contact
    pages.append({
        "page": "Contact / Free Quote",
        "url_slug": "/contact/",
        "page_type": "conversion",
        "purpose": "Primary conversion page — form + phone",
        "keyword_count": 0,
    })

    return pages


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top", type=int, default=50, help="Process top N opportunities")
    parser.add_argument("--bucket", default="BUILD_NOW", help="BUILD_NOW or SEO_PLAY")
    args = parser.parse_args()

    input_path = "data/ranked_opportunities.csv"
    if not os.path.exists(input_path):
        console.print("[red]Error: data/ranked_opportunities.csv not found. Run script 4 first.[/red]")
        sys.exit(1)

    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    # Filter and limit
    filtered = [r for r in rows if r["bucket"] == args.bucket or args.bucket == "ALL"]
    filtered = filtered[:args.top]

    console.print(f"\n[bold cyan]🔑 Keyword Builder[/bold cyan]")
    console.print(f"   Building clusters for top [yellow]{len(filtered)}[/yellow] {args.bucket} opportunities\n")

    os.makedirs("data/keyword_clusters", exist_ok=True)

    summary_rows = []
    total_keywords = 0

    for row in filtered:
        niche = row["niche"]
        city = row["city"]
        state = row["state_province"]
        country = row["country"]
        combo_id = row["combo_id"]

        keywords = generate_keyword_cluster(niche, city, state, country)
        pages = suggest_site_architecture(niche, city, keywords)

        # Save keyword cluster
        kw_path = f"data/keyword_clusters/{combo_id}.csv"
        with open(kw_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["keyword", "page_type", "intent", "source", "sub_service", "priority"])
            writer.writeheader()
            writer.writerows(keywords)

        # Save page architecture
        arch_path = f"data/keyword_clusters/{combo_id}_pages.csv"
        with open(arch_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["page", "url_slug", "page_type", "purpose", "keyword_count"])
            writer.writeheader()
            writer.writerows(pages)

        total_keywords += len(keywords)

        summary_rows.append({
            "combo_id": combo_id,
            "niche": niche,
            "city": city,
            "country": country,
            "score": row["final_opportunity_score"],
            "bucket": row["bucket"],
            "total_keywords": len(keywords),
            "page_count": len(pages),
            "primary_keywords": len([k for k in keywords if k["priority"] == "primary"]),
            "kw_file": kw_path,
            "page_file": arch_path,
        })

        console.print(f"  ✓ {niche} — {city} ({len(keywords)} keywords, {len(pages)} pages)")

    # Save summary
    summary_path = "data/keyword_clusters_summary.csv"
    if summary_rows:
        with open(summary_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
            writer.writeheader()
            writer.writerows(summary_rows)

    console.print(f"\n[bold green]✅ Keyword clusters built[/bold green]")
    console.print(f"   {len(filtered)} clusters | {total_keywords:,} total keywords")
    console.print(f"   Saved to: data/keyword_clusters/")
    console.print(f"\n→ Next step: run  [bold]python 6_site_brief_generator.py[/bold]")


if __name__ == "__main__":
    main()
