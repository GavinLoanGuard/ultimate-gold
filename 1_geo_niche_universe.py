"""
Script 1: Geo × Niche Universe Builder
=======================================
Builds the master list of all geo × niche combinations to evaluate.
Outputs: data/universe.csv

Run: python 1_geo_niche_universe.py
"""

import csv
import itertools
import os

# ─────────────────────────────────────────────
# NICHES
# High-ticket home/commercial services with strong lead monetization
# ─────────────────────────────────────────────
NICHES = [
    # Exterior / Structure
    {"niche": "roofing",              "category": "exterior",   "avg_job_value_usd": 12000, "monetizability": 9},
    {"niche": "foundation repair",    "category": "structural", "avg_job_value_usd": 8000,  "monetizability": 9},
    {"niche": "siding replacement",   "category": "exterior",   "avg_job_value_usd": 9000,  "monetizability": 7},
    {"niche": "window replacement",   "category": "exterior",   "avg_job_value_usd": 7000,  "monetizability": 7},
    {"niche": "concrete coatings",    "category": "exterior",   "avg_job_value_usd": 4000,  "monetizability": 7},
    {"niche": "deck building",        "category": "exterior",   "avg_job_value_usd": 15000, "monetizability": 6},

    # Emergency / Damage
    {"niche": "water damage restoration", "category": "emergency", "avg_job_value_usd": 6000, "monetizability": 10},
    {"niche": "mold remediation",         "category": "emergency", "avg_job_value_usd": 5000, "monetizability": 9},
    {"niche": "fire damage restoration",  "category": "emergency", "avg_job_value_usd": 25000,"monetizability": 9},
    {"niche": "sewage cleanup",           "category": "emergency", "avg_job_value_usd": 4000, "monetizability": 8},

    # Mechanical / Systems
    {"niche": "hvac installation",    "category": "mechanical", "avg_job_value_usd": 8000,  "monetizability": 9},
    {"niche": "furnace replacement",  "category": "mechanical", "avg_job_value_usd": 5000,  "monetizability": 8},
    {"niche": "electrical panel upgrade", "category": "mechanical", "avg_job_value_usd": 4000, "monetizability": 7},
    {"niche": "plumbing repiping",    "category": "mechanical", "avg_job_value_usd": 6000,  "monetizability": 7},

    # Outdoor / Grounds
    {"niche": "tree removal",         "category": "outdoor",    "avg_job_value_usd": 2500,  "monetizability": 8},
    {"niche": "junk removal",         "category": "outdoor",    "avg_job_value_usd": 600,   "monetizability": 7},
    {"niche": "pest control",         "category": "outdoor",    "avg_job_value_usd": 1200,  "monetizability": 8},
    {"niche": "irrigation installation", "category": "outdoor", "avg_job_value_usd": 4000,  "monetizability": 6},

    # Moving / Logistics
    {"niche": "moving company",       "category": "logistics",  "avg_job_value_usd": 2000,  "monetizability": 7},

    # Professional Services
    {"niche": "solar installation",   "category": "energy",     "avg_job_value_usd": 25000, "monetizability": 8},
]


# ─────────────────────────────────────────────
# US MARKETS
# Top ~100 metros by population + search volume potential
# ─────────────────────────────────────────────
US_MARKETS = [
    # Tier 1 (Pop 1M+)
    {"city": "New York",        "state": "NY", "country": "US", "tier": 1, "pop_rank": 1},
    {"city": "Los Angeles",     "state": "CA", "country": "US", "tier": 1, "pop_rank": 2},
    {"city": "Chicago",         "state": "IL", "country": "US", "tier": 1, "pop_rank": 3},
    {"city": "Houston",         "state": "TX", "country": "US", "tier": 1, "pop_rank": 4},
    {"city": "Phoenix",         "state": "AZ", "country": "US", "tier": 1, "pop_rank": 5},
    {"city": "Philadelphia",    "state": "PA", "country": "US", "tier": 1, "pop_rank": 6},
    {"city": "San Antonio",     "state": "TX", "country": "US", "tier": 1, "pop_rank": 7},
    {"city": "San Diego",       "state": "CA", "country": "US", "tier": 1, "pop_rank": 8},
    {"city": "Dallas",          "state": "TX", "country": "US", "tier": 1, "pop_rank": 9},
    {"city": "San Jose",        "state": "CA", "country": "US", "tier": 1, "pop_rank": 10},
    {"city": "Austin",          "state": "TX", "country": "US", "tier": 1, "pop_rank": 11},
    {"city": "Jacksonville",    "state": "FL", "country": "US", "tier": 1, "pop_rank": 12},
    {"city": "Fort Worth",      "state": "TX", "country": "US", "tier": 1, "pop_rank": 13},
    {"city": "Columbus",        "state": "OH", "country": "US", "tier": 1, "pop_rank": 14},
    {"city": "Charlotte",       "state": "NC", "country": "US", "tier": 1, "pop_rank": 15},
    {"city": "Indianapolis",    "state": "IN", "country": "US", "tier": 1, "pop_rank": 16},
    {"city": "San Francisco",   "state": "CA", "country": "US", "tier": 1, "pop_rank": 17},
    {"city": "Seattle",         "state": "WA", "country": "US", "tier": 1, "pop_rank": 18},
    {"city": "Denver",          "state": "CO", "country": "US", "tier": 1, "pop_rank": 19},
    {"city": "Nashville",       "state": "TN", "country": "US", "tier": 1, "pop_rank": 20},

    # Tier 2 (500K–1M)
    {"city": "Oklahoma City",   "state": "OK", "country": "US", "tier": 2, "pop_rank": 21},
    {"city": "El Paso",         "state": "TX", "country": "US", "tier": 2, "pop_rank": 22},
    {"city": "Washington",      "state": "DC", "country": "US", "tier": 2, "pop_rank": 23},
    {"city": "Las Vegas",       "state": "NV", "country": "US", "tier": 2, "pop_rank": 24},
    {"city": "Louisville",      "state": "KY", "country": "US", "tier": 2, "pop_rank": 25},
    {"city": "Memphis",         "state": "TN", "country": "US", "tier": 2, "pop_rank": 26},
    {"city": "Portland",        "state": "OR", "country": "US", "tier": 2, "pop_rank": 27},
    {"city": "Baltimore",       "state": "MD", "country": "US", "tier": 2, "pop_rank": 28},
    {"city": "Milwaukee",       "state": "WI", "country": "US", "tier": 2, "pop_rank": 29},
    {"city": "Albuquerque",     "state": "NM", "country": "US", "tier": 2, "pop_rank": 30},
    {"city": "Tucson",          "state": "AZ", "country": "US", "tier": 2, "pop_rank": 31},
    {"city": "Fresno",          "state": "CA", "country": "US", "tier": 2, "pop_rank": 32},
    {"city": "Sacramento",      "state": "CA", "country": "US", "tier": 2, "pop_rank": 33},
    {"city": "Mesa",            "state": "AZ", "country": "US", "tier": 2, "pop_rank": 34},
    {"city": "Kansas City",     "state": "MO", "country": "US", "tier": 2, "pop_rank": 35},
    {"city": "Atlanta",         "state": "GA", "country": "US", "tier": 2, "pop_rank": 36},
    {"city": "Omaha",           "state": "NE", "country": "US", "tier": 2, "pop_rank": 37},
    {"city": "Colorado Springs","state": "CO", "country": "US", "tier": 2, "pop_rank": 38},
    {"city": "Raleigh",         "state": "NC", "country": "US", "tier": 2, "pop_rank": 39},
    {"city": "Long Beach",      "state": "CA", "country": "US", "tier": 2, "pop_rank": 40},
    {"city": "Virginia Beach",  "state": "VA", "country": "US", "tier": 2, "pop_rank": 41},
    {"city": "Minneapolis",     "state": "MN", "country": "US", "tier": 2, "pop_rank": 42},
    {"city": "Tampa",           "state": "FL", "country": "US", "tier": 2, "pop_rank": 43},
    {"city": "New Orleans",     "state": "LA", "country": "US", "tier": 2, "pop_rank": 44},
    {"city": "Arlington",       "state": "TX", "country": "US", "tier": 2, "pop_rank": 45},
    {"city": "Bakersfield",     "state": "CA", "country": "US", "tier": 2, "pop_rank": 46},
    {"city": "Honolulu",        "state": "HI", "country": "US", "tier": 2, "pop_rank": 47},
    {"city": "Anaheim",         "state": "CA", "country": "US", "tier": 2, "pop_rank": 48},
    {"city": "Aurora",          "state": "CO", "country": "US", "tier": 2, "pop_rank": 49},
    {"city": "Santa Ana",       "state": "CA", "country": "US", "tier": 2, "pop_rank": 50},

    # Tier 3 (250K–500K) — High-value regional markets
    {"city": "Corpus Christi",  "state": "TX", "country": "US", "tier": 3, "pop_rank": 51},
    {"city": "Riverside",       "state": "CA", "country": "US", "tier": 3, "pop_rank": 52},
    {"city": "Lexington",       "state": "KY", "country": "US", "tier": 3, "pop_rank": 53},
    {"city": "St. Louis",       "state": "MO", "country": "US", "tier": 3, "pop_rank": 54},
    {"city": "Pittsburgh",      "state": "PA", "country": "US", "tier": 3, "pop_rank": 55},
    {"city": "Anchorage",       "state": "AK", "country": "US", "tier": 3, "pop_rank": 56},
    {"city": "Stockton",        "state": "CA", "country": "US", "tier": 3, "pop_rank": 57},
    {"city": "Cincinnati",      "state": "OH", "country": "US", "tier": 3, "pop_rank": 58},
    {"city": "St. Paul",        "state": "MN", "country": "US", "tier": 3, "pop_rank": 59},
    {"city": "Toledo",          "state": "OH", "country": "US", "tier": 3, "pop_rank": 60},
    {"city": "Greensboro",      "state": "NC", "country": "US", "tier": 3, "pop_rank": 61},
    {"city": "Newark",          "state": "NJ", "country": "US", "tier": 3, "pop_rank": 62},
    {"city": "Plano",           "state": "TX", "country": "US", "tier": 3, "pop_rank": 63},
    {"city": "Henderson",       "state": "NV", "country": "US", "tier": 3, "pop_rank": 64},
    {"city": "Lincoln",         "state": "NE", "country": "US", "tier": 3, "pop_rank": 65},
    {"city": "Buffalo",         "state": "NY", "country": "US", "tier": 3, "pop_rank": 66},
    {"city": "Fort Wayne",      "state": "IN", "country": "US", "tier": 3, "pop_rank": 67},
    {"city": "Jersey City",     "state": "NJ", "country": "US", "tier": 3, "pop_rank": 68},
    {"city": "Chula Vista",     "state": "CA", "country": "US", "tier": 3, "pop_rank": 69},
    {"city": "Orlando",         "state": "FL", "country": "US", "tier": 3, "pop_rank": 70},
    {"city": "St. Petersburg",  "state": "FL", "country": "US", "tier": 3, "pop_rank": 71},
    {"city": "Laredo",          "state": "TX", "country": "US", "tier": 3, "pop_rank": 72},
    {"city": "Norfolk",         "state": "VA", "country": "US", "tier": 3, "pop_rank": 73},
    {"city": "Madison",         "state": "WI", "country": "US", "tier": 3, "pop_rank": 74},
    {"city": "Durham",          "state": "NC", "country": "US", "tier": 3, "pop_rank": 75},
    {"city": "Lubbock",         "state": "TX", "country": "US", "tier": 3, "pop_rank": 76},
    {"city": "Winston-Salem",   "state": "NC", "country": "US", "tier": 3, "pop_rank": 77},
    {"city": "Garland",         "state": "TX", "country": "US", "tier": 3, "pop_rank": 78},
    {"city": "Baton Rouge",     "state": "LA", "country": "US", "tier": 3, "pop_rank": 79},
    {"city": "Chandler",        "state": "AZ", "country": "US", "tier": 3, "pop_rank": 80},

    # Tier 4 — Underserved mid-size markets (often best arbitrage)
    {"city": "Spokane",         "state": "WA", "country": "US", "tier": 4, "pop_rank": 81},
    {"city": "Boise",           "state": "ID", "country": "US", "tier": 4, "pop_rank": 82},
    {"city": "Des Moines",      "state": "IA", "country": "US", "tier": 4, "pop_rank": 83},
    {"city": "Salt Lake City",  "state": "UT", "country": "US", "tier": 4, "pop_rank": 84},
    {"city": "Tacoma",          "state": "WA", "country": "US", "tier": 4, "pop_rank": 85},
    {"city": "Little Rock",     "state": "AR", "country": "US", "tier": 4, "pop_rank": 86},
    {"city": "Knoxville",       "state": "TN", "country": "US", "tier": 4, "pop_rank": 87},
    {"city": "Akron",           "state": "OH", "country": "US", "tier": 4, "pop_rank": 88},
    {"city": "Shreveport",      "state": "LA", "country": "US", "tier": 4, "pop_rank": 89},
    {"city": "Providence",      "state": "RI", "country": "US", "tier": 4, "pop_rank": 90},
    {"city": "Richmond",        "state": "VA", "country": "US", "tier": 4, "pop_rank": 91},
    {"city": "Jackson",         "state": "MS", "country": "US", "tier": 4, "pop_rank": 92},
    {"city": "Huntsville",      "state": "AL", "country": "US", "tier": 4, "pop_rank": 93},
    {"city": "Fayetteville",    "state": "NC", "country": "US", "tier": 4, "pop_rank": 94},
    {"city": "Moreno Valley",   "state": "CA", "country": "US", "tier": 4, "pop_rank": 95},
    {"city": "Glendale",        "state": "AZ", "country": "US", "tier": 4, "pop_rank": 96},
    {"city": "Augusta",         "state": "GA", "country": "US", "tier": 4, "pop_rank": 97},
    {"city": "Grand Rapids",    "state": "MI", "country": "US", "tier": 4, "pop_rank": 98},
    {"city": "Birmingham",      "state": "AL", "country": "US", "tier": 4, "pop_rank": 99},
    {"city": "Rochester",       "state": "NY", "country": "US", "tier": 4, "pop_rank": 100},
]


# ─────────────────────────────────────────────
# CANADIAN MARKETS
# ─────────────────────────────────────────────
CA_MARKETS = [
    # Tier 1
    {"city": "Toronto",         "province": "ON", "country": "CA", "tier": 1, "pop_rank": 1},
    {"city": "Montreal",        "province": "QC", "country": "CA", "tier": 1, "pop_rank": 2},
    {"city": "Vancouver",       "province": "BC", "country": "CA", "tier": 1, "pop_rank": 3},
    {"city": "Calgary",         "province": "AB", "country": "CA", "tier": 1, "pop_rank": 4},
    {"city": "Edmonton",        "province": "AB", "country": "CA", "tier": 1, "pop_rank": 5},

    # Tier 2
    {"city": "Ottawa",          "province": "ON", "country": "CA", "tier": 2, "pop_rank": 6},
    {"city": "Winnipeg",        "province": "MB", "country": "CA", "tier": 2, "pop_rank": 7},
    {"city": "Quebec City",     "province": "QC", "country": "CA", "tier": 2, "pop_rank": 8},
    {"city": "Hamilton",        "province": "ON", "country": "CA", "tier": 2, "pop_rank": 9},
    {"city": "Kitchener",       "province": "ON", "country": "CA", "tier": 2, "pop_rank": 10},
    {"city": "London",          "province": "ON", "country": "CA", "tier": 2, "pop_rank": 11},
    {"city": "Halifax",         "province": "NS", "country": "CA", "tier": 2, "pop_rank": 12},
    {"city": "Victoria",        "province": "BC", "country": "CA", "tier": 2, "pop_rank": 13},
    {"city": "Oshawa",          "province": "ON", "country": "CA", "tier": 2, "pop_rank": 14},
    {"city": "Windsor",         "province": "ON", "country": "CA", "tier": 2, "pop_rank": 15},

    # Tier 3
    {"city": "Saskatoon",       "province": "SK", "country": "CA", "tier": 3, "pop_rank": 16},
    {"city": "Regina",          "province": "SK", "country": "CA", "tier": 3, "pop_rank": 17},
    {"city": "Burnaby",         "province": "BC", "country": "CA", "tier": 3, "pop_rank": 18},
    {"city": "Barrie",          "province": "ON", "country": "CA", "tier": 3, "pop_rank": 19},
    {"city": "Abbotsford",      "province": "BC", "country": "CA", "tier": 3, "pop_rank": 20},
    {"city": "Kelowna",         "province": "BC", "country": "CA", "tier": 3, "pop_rank": 21},
    {"city": "Sudbury",         "province": "ON", "country": "CA", "tier": 3, "pop_rank": 22},
    {"city": "Lethbridge",      "province": "AB", "country": "CA", "tier": 3, "pop_rank": 23},
    {"city": "Kamloops",        "province": "BC", "country": "CA", "tier": 3, "pop_rank": 24},
    {"city": "Red Deer",        "province": "AB", "country": "CA", "tier": 3, "pop_rank": 25},
]


# ─────────────────────────────────────────────
# BUILD UNIVERSE
# ─────────────────────────────────────────────

def build_universe():
    rows = []

    for market in US_MARKETS + CA_MARKETS:
        for niche in NICHES:
            country = market["country"]
            city = market["city"]
            state_prov = market.get("state") or market.get("province")

            # Build primary keyword
            if country == "US":
                primary_kw = f"{niche['niche']} {city} {state_prov}"
                geo_label = f"{city}, {state_prov}"
            else:
                primary_kw = f"{niche['niche']} {city} {state_prov}"
                geo_label = f"{city}, {state_prov}"

            # Compute base opportunity score inputs
            # Tier weight: Tier 1=1.0, 2=0.85, 3=0.7, 4=0.55
            tier_weight = {1: 1.0, 2: 0.85, 3: 0.70, 4: 0.55}.get(market["tier"], 0.5)

            # Estimated lead value
            lead_value_score = min(10, niche["avg_job_value_usd"] / 3000)

            # Pre-score before demand/SERP data
            pre_score = round(
                (lead_value_score * niche["monetizability"] * tier_weight) / 10,
                2
            )

            row = {
                "combo_id": f"{country}_{city.lower().replace(' ', '_')}_{niche['niche'].replace(' ', '_')}",
                "country": country,
                "city": city,
                "state_province": state_prov,
                "geo_label": geo_label,
                "market_tier": market["tier"],
                "pop_rank": market["pop_rank"],
                "niche": niche["niche"],
                "category": niche["category"],
                "avg_job_value_usd": niche["avg_job_value_usd"],
                "monetizability": niche["monetizability"],
                "primary_keyword": primary_kw,
                "tier_weight": tier_weight,
                "lead_value_score": round(lead_value_score, 2),
                "pre_score": pre_score,
                # These get filled by subsequent scripts
                "autosuggest_depth": "",
                "related_query_count": "",
                "cpc_estimate": "",
                "demand_score": "",
                "directory_ratio": "",
                "brand_presence": "",
                "avg_domain_age": "",
                "serp_weakness_score": "",
                "final_opportunity_score": "",
                "bucket": "",
            }
            rows.append(row)

    return rows


def main():
    os.makedirs("data", exist_ok=True)
    rows = build_universe()

    output_path = "data/universe.csv"
    fieldnames = list(rows[0].keys())

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # Summary stats
    us_count = sum(1 for r in rows if r["country"] == "US")
    ca_count = sum(1 for r in rows if r["country"] == "CA")

    print(f"\n✅ Universe built: {len(rows):,} combinations")
    print(f"   US:     {us_count:,} combos ({len(US_MARKETS)} cities × {len(NICHES)} niches)")
    print(f"   Canada: {ca_count:,} combos ({len(CA_MARKETS)} cities × {len(NICHES)} niches)")
    print(f"\n📁 Saved to: {output_path}")
    print(f"\nTop pre-scored opportunities:")
    print(f"{'Combo':<55} {'Pre-Score':>10}")
    print("-" * 67)

    top = sorted(rows, key=lambda x: x["pre_score"], reverse=True)[:15]
    for r in top:
        label = f"{r['niche']} — {r['geo_label']}"
        print(f"  {label:<53} {r['pre_score']:>10}")

    print(f"\n→ Next step: run  python 2_demand_scanner.py")


if __name__ == "__main__":
    main()
