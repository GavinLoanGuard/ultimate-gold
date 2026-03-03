"""
Script 6: Site Brief Generator
================================
For each keyword cluster, generates a complete site build brief:
  - Per-page SEO specs (title, meta, H1, H2 outline)
  - FAQ schema questions
  - Internal link plan
  - CTA copy suggestions
  - Schema markup type recommendations
  - Trust signal checklist

Outputs: data/briefs/{combo_id}_brief.txt  (human readable)
         data/briefs/{combo_id}_brief.csv  (structured, for automation)

Run: python 6_site_brief_generator.py [--combo COMBO_ID] [--top N]
"""

import csv
import os
import sys
import argparse
from datetime import datetime

try:
    from rich.console import Console
except ImportError:
    os.system("pip install rich --break-system-packages -q")
    from rich.console import Console

console = Console()


# ─────────────────────────────────────────────
# TITLE / META TEMPLATES
# ─────────────────────────────────────────────

PAGE_SEO_TEMPLATES = {
    "homepage": {
        "title": "{niche_title} {city} | Free Estimates | Licensed & Insured",
        "meta": "Looking for trusted {niche} in {city}? {company_placeholder} offers professional {niche} services. Free estimates, licensed & insured. Call now!",
        "h1": "{niche_title} in {city}, {state}",
        "h2_outline": [
            "Why {city} Homeowners Trust Us",
            "Our {niche_title} Services",
            "What to Expect From Our Process",
            "Service Areas in {city} & Surrounding Communities",
            "Our Credentials & Certifications",
            "Frequently Asked Questions About {niche_title} in {city}",
            "Get Your Free {city} {niche_title} Estimate Today",
        ]
    },
    "emergency": {
        "title": "Emergency {niche_title} {city} | 24/7 Same-Day Response",
        "meta": "Emergency {niche} in {city}? We respond within 60 minutes, 24/7. Licensed restoration experts. Call now for immediate help!",
        "h1": "Emergency {niche_title} in {city} — Available 24/7",
        "h2_outline": [
            "We Respond to {city} Emergencies in Under 60 Minutes",
            "What Qualifies as a {niche_title} Emergency?",
            "Our Emergency {niche_title} Process",
            "Why Fast Response Matters",
            "What to Do While You Wait for Help",
            "Emergency Service Areas Near {city}",
            "Insurance Claims & Documentation",
            "Call Now for Immediate {city} Emergency Response",
        ]
    },
    "cost_pricing": {
        "title": "{niche_title} Cost in {city} | {year} Pricing Guide",
        "meta": "How much does {niche} cost in {city}? Average prices range from $X to $Y. Get a free, no-obligation estimate from local experts today.",
        "h1": "How Much Does {niche_title} Cost in {city}? [{year} Guide]",
        "h2_outline": [
            "Average {niche_title} Cost in {city}",
            "Factors That Affect {niche_title} Pricing",
            "Cost Breakdown by Project Type",
            "Signs You're Getting a Fair Price",
            "Red Flags in {niche_title} Quotes",
            "What's Included in Our {city} Estimates",
            "Financing Options for {city} Homeowners",
            "Get Your Accurate {city} {niche_title} Estimate",
        ]
    },
    "sub_service": {
        "title": "{sub_service_title} {city} | Expert Service | Free Quote",
        "meta": "Professional {sub_service} in {city}. Local experts, competitive pricing, satisfaction guaranteed. Get a free quote today.",
        "h1": "{sub_service_title} in {city}, {state}",
        "h2_outline": [
            "What Is {sub_service_title} and When Do You Need It?",
            "Our {sub_service_title} Process in {city}",
            "Signs You Need {sub_service_title}",
            "How Much Does {sub_service_title} Cost in {city}?",
            "Why Choose Us for {sub_service_title} in {city}?",
            "Frequently Asked Questions",
            "Get a Free {sub_service_title} Quote in {city}",
        ]
    },
    "reviews": {
        "title": "Best {niche_title} in {city} | Reviews & Ratings",
        "meta": "Read verified reviews of {city}'s top {niche} companies. Find licensed, insured contractors with proven track records.",
        "h1": "Top-Rated {niche_title} in {city}",
        "h2_outline": [
            "What Our {city} Customers Say",
            "Our Review Score & Credentials",
            "How We Vet Every Job",
            "Compare Top {niche_title} Companies in {city}",
            "Our Satisfaction Guarantee",
            "Request a Callback From Our Team",
        ]
    },
}

# FAQ questions by page type
FAQ_TEMPLATES = {
    "homepage": [
        "How much does {niche} typically cost in {city}?",
        "How do I choose a reputable {niche} company in {city}?",
        "Are you licensed and insured to do {niche} work in {state}?",
        "How long does {niche} typically take in {city}?",
        "Do you offer free estimates for {niche} in {city}?",
        "What areas near {city} do you serve?",
        "Do you work with insurance companies for {niche} claims?",
        "What payment methods do you accept for {niche} services?",
        "How soon can you start a {niche} project in {city}?",
        "What's the best time of year to schedule {niche} in {city}?",
    ],
    "cost_pricing": [
        "What is the average cost of {niche} in {city}?",
        "Why do {niche} prices vary so much between companies in {city}?",
        "Does homeowner's insurance cover {niche} in {city}?",
        "Are there financing options for {niche} in {city}?",
        "How can I get an accurate {niche} estimate in {city}?",
        "What's included in a typical {niche} quote in {city}?",
        "Are there seasonal price fluctuations for {niche} in {city}?",
        "How do I know if I'm being overcharged for {niche} in {city}?",
    ],
    "emergency": [
        "What counts as a {niche} emergency in {city}?",
        "How quickly can you respond to a {niche} emergency in {city}?",
        "What should I do immediately after a {niche} emergency?",
        "Do you respond to {niche} emergencies on weekends and holidays?",
        "How does the insurance claim process work for emergency {niche}?",
        "What areas do you cover for emergency {niche} near {city}?",
        "Is emergency {niche} service more expensive than regular service?",
    ],
}

# CTA copy by page type
CTA_TEMPLATES = {
    "homepage": {
        "primary": "Get My Free {city} Estimate",
        "secondary": "Call Now — We Answer 24/7",
        "urgency": "⚡ Same-Day Availability in {city}",
    },
    "emergency": {
        "primary": "Call Now for Emergency Help",
        "secondary": "We're Available 24/7 in {city}",
        "urgency": "🚨 Emergency Response in 60 Minutes",
    },
    "cost_pricing": {
        "primary": "Get My Exact {city} Price",
        "secondary": "Free, No-Obligation Estimate",
        "urgency": "💰 See What Your Project Actually Costs",
    },
    "sub_service": {
        "primary": "Get a Free Quote Today",
        "secondary": "Talk to a {city} Expert",
        "urgency": "✓ Licensed, Insured, & Local",
    },
}

# Schema types by page
SCHEMA_BY_PAGE = {
    "homepage": ["LocalBusiness", "Service", "FAQPage", "Review"],
    "emergency": ["LocalBusiness", "Service", "FAQPage"],
    "cost_pricing": ["FAQPage", "HowTo"],
    "sub_service": ["Service", "FAQPage"],
    "reviews": ["LocalBusiness", "Review", "AggregateRating"],
}

# Trust signals checklist
TRUST_SIGNALS = [
    "License number visible",
    "Insurance certificate link",
    "BBB / HomeStars / Angi accreditation badge",
    "Google review embed or count",
    "Years in business prominently displayed",
    "Physical address (even if service area business)",
    "Professional headshot of owner/team",
    "Before/after photo gallery (local jobs preferred)",
    "Response time promise (e.g. 'We respond within 5 minutes')",
    "Satisfaction guarantee / warranty statement",
    "Payment methods accepted",
    "Financing available badge (if applicable)",
]


# ─────────────────────────────────────────────
# BRIEF GENERATOR
# ─────────────────────────────────────────────

def generate_page_spec(page: dict, niche: str, city: str, state: str, year: int) -> dict:
    """Generate full SEO spec for a single page."""
    page_type = page["page_type"]
    sub_service = page.get("page", "").lower() if page_type == "sub_service" else ""
    niche_title = niche.title()
    sub_service_title = sub_service.title() if sub_service else ""

    template = PAGE_SEO_TEMPLATES.get(page_type, PAGE_SEO_TEMPLATES["sub_service"])

    def fmt(s):
        return s.format(
            niche=niche,
            niche_title=niche_title,
            city=city,
            state=state,
            year=year,
            sub_service=sub_service or niche,
            sub_service_title=sub_service_title or niche_title,
            company_placeholder="[Company Name]",
        )

    title = fmt(template["title"])[:65]
    meta = fmt(template["meta"])[:155]
    h1 = fmt(template["h1"])
    h2s = [fmt(h) for h in template["h2_outline"]]

    faqs = FAQ_TEMPLATES.get(page_type, FAQ_TEMPLATES["homepage"])
    faqs_formatted = [fmt(q) if "{" in q else q for q in faqs[:8]]

    cta_config = CTA_TEMPLATES.get(page_type, CTA_TEMPLATES["homepage"])
    ctas = {k: fmt(v) for k, v in cta_config.items()}

    schemas = SCHEMA_BY_PAGE.get(page_type, ["LocalBusiness", "FAQPage"])

    return {
        "page_name": page["page"],
        "url_slug": page["url_slug"],
        "page_type": page_type,
        "purpose": page["purpose"],
        "title_tag": title,
        "meta_description": meta,
        "h1": h1,
        "h2_outline": h2s,
        "faq_questions": faqs_formatted,
        "cta_primary": ctas.get("primary", ""),
        "cta_secondary": ctas.get("secondary", ""),
        "cta_urgency": ctas.get("urgency", ""),
        "schema_types": schemas,
        "priority": "HIGH" if page_type in ("homepage", "emergency") else "MEDIUM",
    }


def write_brief_txt(spec_list: list[dict], niche: str, city: str, state: str,
                    country: str, score: float, output_path: str):
    """Write human-readable brief."""
    year = datetime.now().year

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("=" * 70 + "\n")
        f.write(f"SITE BUILD BRIEF\n")
        f.write(f"{niche.upper()} — {city}, {state}, {country}\n")
        f.write(f"Opportunity Score: {score} | Generated: {datetime.now().strftime('%Y-%m-%d')}\n")
        f.write("=" * 70 + "\n\n")

        f.write("TRUST SIGNALS CHECKLIST\n")
        f.write("-" * 40 + "\n")
        for signal in TRUST_SIGNALS:
            f.write(f"  [ ] {signal}\n")
        f.write("\n")

        f.write("PAGE ARCHITECTURE\n")
        f.write("-" * 40 + "\n")
        for i, spec in enumerate(spec_list, 1):
            f.write(f"\n{'─' * 60}\n")
            f.write(f"PAGE {i}: {spec['page_name'].upper()}  [{spec['priority']}]\n")
            f.write(f"{'─' * 60}\n")
            f.write(f"URL:         {spec['url_slug']}\n")
            f.write(f"Purpose:     {spec['purpose']}\n")
            f.write(f"Schema:      {', '.join(spec['schema_types'])}\n\n")

            f.write(f"TITLE TAG ({len(spec['title_tag'])} chars):\n")
            f.write(f"  {spec['title_tag']}\n\n")

            f.write(f"META DESCRIPTION ({len(spec['meta_description'])} chars):\n")
            f.write(f"  {spec['meta_description']}\n\n")

            f.write(f"H1:\n  {spec['h1']}\n\n")

            f.write("H2 OUTLINE:\n")
            for j, h2 in enumerate(spec["h2_outline"], 1):
                f.write(f"  {j}. {h2}\n")
            f.write("\n")

            f.write("FAQ QUESTIONS (for schema):\n")
            for j, q in enumerate(spec["faq_questions"], 1):
                f.write(f"  Q{j}: {q}\n")
            f.write("\n")

            f.write("CTA COPY:\n")
            f.write(f"  Primary:   {spec['cta_primary']}\n")
            f.write(f"  Secondary: {spec['cta_secondary']}\n")
            f.write(f"  Urgency:   {spec['cta_urgency']}\n")

        f.write(f"\n{'=' * 70}\n")
        f.write("END OF BRIEF\n")
        f.write(f"{'=' * 70}\n")


def write_brief_csv(spec_list: list[dict], output_path: str):
    """Write structured CSV brief for automation."""
    rows = []
    for spec in spec_list:
        rows.append({
            "page_name": spec["page_name"],
            "url_slug": spec["url_slug"],
            "page_type": spec["page_type"],
            "priority": spec["priority"],
            "title_tag": spec["title_tag"],
            "meta_description": spec["meta_description"],
            "h1": spec["h1"],
            "h2_1": spec["h2_outline"][0] if len(spec["h2_outline"]) > 0 else "",
            "h2_2": spec["h2_outline"][1] if len(spec["h2_outline"]) > 1 else "",
            "h2_3": spec["h2_outline"][2] if len(spec["h2_outline"]) > 2 else "",
            "h2_4": spec["h2_outline"][3] if len(spec["h2_outline"]) > 3 else "",
            "h2_5": spec["h2_outline"][4] if len(spec["h2_outline"]) > 4 else "",
            "faq_1": spec["faq_questions"][0] if len(spec["faq_questions"]) > 0 else "",
            "faq_2": spec["faq_questions"][1] if len(spec["faq_questions"]) > 1 else "",
            "faq_3": spec["faq_questions"][2] if len(spec["faq_questions"]) > 2 else "",
            "faq_4": spec["faq_questions"][3] if len(spec["faq_questions"]) > 3 else "",
            "cta_primary": spec["cta_primary"],
            "cta_secondary": spec["cta_secondary"],
            "schema_types": ", ".join(spec["schema_types"]),
        })

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def _default_pages(niche: str, city: str) -> list[dict]:
    """Fallback page list if keyword cluster files aren't present."""
    pages = [
        {"page": "Homepage", "url_slug": "/", "page_type": "homepage", "purpose": f"{niche} in {city}", "keyword_count": 0},
        {"page": "Cost & Pricing", "url_slug": "/cost/", "page_type": "cost_pricing", "purpose": "Pricing page", "keyword_count": 0},
        {"page": "Reviews", "url_slug": "/reviews/", "page_type": "reviews", "purpose": "Social proof", "keyword_count": 0},
        {"page": "Contact", "url_slug": "/contact/", "page_type": "sub_service", "purpose": "Lead capture", "keyword_count": 0},
    ]
    return pages


def main():



    parser = argparse.ArgumentParser()
    parser.add_argument("--combo", type=str, default=None, help="Single combo_id to process")
    parser.add_argument("--top", type=int, default=20, help="Process top N combos")
    args = parser.parse_args()

    ranked_path = "data/ranked_opportunities.csv"
    clusters_path = "data/keyword_clusters"

    if not os.path.exists(ranked_path):
        console.print("[red]Error: Run scripts 1-5 first.[/red]")
        sys.exit(1)

    with open(ranked_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        ranked = list(reader)

    # Filter
    if args.combo:
        to_process = [r for r in ranked if r["combo_id"] == args.combo]
    else:
        to_process = [r for r in ranked if r["bucket"] == "BUILD_NOW"][:args.top]

    # Fallback: if no BUILD_NOW yet (data not fully scanned), use top SEO_PLAY
    if not to_process:
        to_process = ranked[:args.top]

    console.print(f"\n[bold cyan]📋 Site Brief Generator[/bold cyan]")
    console.print(f"   Generating briefs for [yellow]{len(to_process)}[/yellow] sites\n")

    os.makedirs("data/briefs", exist_ok=True)

    year = datetime.now().year
    generated = 0

    for row in to_process:
        combo_id = row["combo_id"]
        niche = row["niche"]
        city = row["city"]
        state = row["state_province"]
        country = row["country"]
        score = row["final_opportunity_score"]

        # Load page architecture if it exists
        page_file = f"{clusters_path}/{combo_id}_pages.csv"

        if os.path.exists(page_file):
            with open(page_file, "r", encoding="utf-8") as f:
                pages = list(csv.DictReader(f))
        else:
            # Generate default architecture on the fly using inline fallback
            pages = _default_pages(niche, city)

        # Generate specs for each page
        spec_list = []
        for page in pages:
            spec = generate_page_spec(page, niche, city, state, year)
            spec_list.append(spec)

        # Write briefs
        txt_path = f"data/briefs/{combo_id}_brief.txt"
        csv_path = f"data/briefs/{combo_id}_brief.csv"

        write_brief_txt(spec_list, niche, city, state, country, score, txt_path)
        write_brief_csv(spec_list, csv_path)

        generated += 1
        console.print(f"  ✓ [cyan]{niche}[/cyan] — {city} ({len(spec_list)} pages)")

    console.print(f"\n[bold green]✅ {generated} site briefs generated[/bold green]")
    console.print(f"   Saved to: data/briefs/")
    console.print(f"\n[bold]Each brief contains:[/bold]")
    console.print(f"  • Title tags + meta descriptions (character-counted)")
    console.print(f"  • H1 + full H2 outline per page")
    console.print(f"  • FAQ schema questions (8-10 per page)")
    console.print(f"  • CTA copy (primary, secondary, urgency)")
    console.print(f"  • Schema markup types")
    console.print(f"  • Trust signal checklist")
    console.print(f"\n[bold green]Stack complete. You're ready to build.[/bold green]")


if __name__ == "__main__":
    main()
