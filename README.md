# 🏆 Arbitrage Stack — Complete US + Canada Lead Gen System

Research 2,500 geo×niche opportunities, find winners, build sites, run ads, route leads, get paid.

---

## The 10-Script Pipeline

| Script | What it does | Time |
|--------|-------------|------|
| `1_geo_niche_universe.py` | Builds 2,500 geo×niche combos (125 markets × 20 niches) | Instant |
| `2_demand_scanner.py` | Scores demand via Google Autosuggest + CPC benchmarks | ~8-12 hrs |
| `3_serp_analyzer.py` | Scores SERP weakness (directory ratio, brand presence) | ~24 hrs |
| `4_opportunity_scorer.py` | Combines signals → BUILD_NOW / SEO_PLAY / SKIP buckets | Instant |
| `5_keyword_builder.py` | Builds full keyword clusters for winners (60-70 kw/site) | Fast |
| `6_site_brief_generator.py` | Complete SEO briefs: titles, H1s, FAQs, CTAs, schema | Fast |
| `7_partner_finder.py` | Finds & scores local businesses to buy your leads | ~1-2 hrs |
| `8_ads_campaign_builder.py` | Google Ads campaigns: ad groups, RSAs, negatives, extensions | Instant |
| `9_landing_page_generator.py` | Production-ready HTML landing pages with lead forms | Fast |
| `10_lead_router.py` | Flask server: validates leads, SMS/email partners, billing | Instant |

---

## Quick Start

```bash
# Install dependencies
pip install requests rich beautifulsoup4 lxml flask twilio sendgrid

# Run in order
python 1_geo_niche_universe.py
python 2_demand_scanner.py --country CA    # Canada first (500 combos, faster)
python 2_demand_scanner.py --country US    # Then US overnight
python 3_serp_analyzer.py --country CA
python 3_serp_analyzer.py --country US
python 4_opportunity_scorer.py             # Get ranked list
python 5_keyword_builder.py --top 50
python 6_site_brief_generator.py --top 20
python 7_partner_finder.py --top 30
python 8_ads_campaign_builder.py --top 20
python 9_landing_page_generator.py --top 20
python 10_lead_router.py
```

All scripts support `--resume` (on by default) — safe to stop and restart.

---

## Markets Covered

**125 total:** 100 US cities (Tier 1-4) + 25 Canadian cities across all provinces

---

## 20 Niches

High-ticket services sorted by lead value:

| Niche | Avg Job | Lead $ | Monetizability |
|-------|---------|--------|----------------|
| Solar installation | $25K | $100-400 | 8/10 |
| Fire damage restoration | $25K | $200-500 | 9/10 |
| Roofing | $12K | $80-250 | 9/10 |
| HVAC installation | $8K | $75-200 | 9/10 |
| Foundation repair | $8K | $100-300 | 9/10 |
| Water damage restoration | $6K | $150-400 | 10/10 |
| Mold remediation | $5K | $100-275 | 9/10 |
| + 13 more... | | | |

---

## Opportunity Score Formula

```
Score = (demand×0.30 + serp_weakness×0.30 + lead_value×0.20 + monetizability×0.15 + tier×0.05)
        × cpc_risk_multiplier
```

- **BUILD_NOW** (≥7.0) — Build site + run ads immediately
- **SEO_PLAY** (4.5-7.0) — Organic only, no paid
- **SKIP** (<4.5) — Not worth it

---

## Output Files

```
data/
├── universe.csv                    # All 2,500 combos
├── ranked_opportunities.csv        # Ranked BUILD_NOW + SEO_PLAY
├── keyword_clusters/               # 60-70 keywords per winning site
├── briefs/                         # Complete SEO brief per site
├── partners/                       # Scored partner lists per market
├── ads/                            # Google Ads campaign files
├── pages/                          # HTML landing pages ready to deploy
└── server/                         # Flask lead routing server
    ├── config_template.py          # Fill in your API keys
    ├── lead_router_server.py       # Deploy to Railway/Render/VPS
    ├── lead_manager.py             # CLI: leads, partners, billing
    └── DEPLOY.md                   # Step-by-step deployment
```

---

## Lead Router Flow (Script 10)

```
Visitor fills form
       ↓
Server validates lead (phone, spam check)
       ↓
Lead logged to SQLite
       ↓
Partner gets SMS + email instantly
       ↓
Lead gets confirmation SMS ("We'll call in 5 min")
       ↓
Partner replies: CONFIRM [ID] or DISPUTE [ID]
       ↓
Monthly billing report auto-generated
```

**To deploy:** See `data/server/DEPLOY.md` (Railway free tier works great)

---

## Tips

1. **Start Canada first** — 500 combos, faster to validate the full pipeline
2. **Scripts 2 & 3 are the slow ones** — run overnight, use `--resume` freely
3. **Lock a partner before building** — don't spend $500/mo on ads without a buyer
4. **Proven niches to start:** water damage, foundation repair, roofing, HVAC
5. **Tier 4 US markets often have the best arbitrage** — less competition than Tier 1

---

## Managing Leads

```bash
cd data/server
cp config_template.py config.py
# Edit config.py

python lead_manager.py stats
python lead_manager.py leads
python lead_manager.py leads confirmed
python lead_manager.py add-partner
python lead_manager.py billing 2026-03
```
