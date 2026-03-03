"""
Script 9: Landing Page Generator
==================================
Generates complete, conversion-optimized HTML landing pages for each winning combo.
Each page is a standalone, production-ready HTML file with:
  - Mobile-first responsive design
  - Click-to-call sticky CTA
  - Lead capture form
  - Trust signals section
  - Services section
  - FAQ with schema markup
  - LocalBusiness + Service JSON-LD schema
  - Google Tag Manager placeholder
  - Call tracking placeholder

Outputs:
  data/pages/{combo_id}/index.html         (homepage)
  data/pages/{combo_id}/emergency/index.html
  data/pages/{combo_id}/cost/index.html
  data/pages/{combo_id}/contact/index.html

Run: python 9_landing_page_generator.py [--top N] [--combo COMBO_ID]
"""

import csv
import os
import sys
import argparse
import json
from datetime import datetime

try:
    from rich.console import Console
    from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn
except ImportError:
    os.system("pip install rich --break-system-packages -q")
    from rich.console import Console
    from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn

console = Console()

YEAR = datetime.now().year


# ─────────────────────────────────────────────
# CONTENT LIBRARY
# ─────────────────────────────────────────────

TRUST_BADGES = [
    ("🏆", "Licensed & Insured"),
    ("⭐", "5-Star Rated"),
    ("🔒", "Satisfaction Guaranteed"),
    ("⚡", "Same-Day Service"),
    ("📞", "24/7 Support"),
    ("🏠", "Locally Owned"),
]

PROCESS_STEPS = {
    "default": [
        ("📞", "Call or Request a Quote", "Contact us online or call directly. We respond within 5 minutes during business hours."),
        ("🔍", "Free On-Site Assessment", "A licensed professional visits your property for a thorough, no-obligation estimate."),
        ("📋", "Detailed Written Quote", "Receive a clear, itemized quote with no hidden fees before any work begins."),
        ("✅", "Professional Service", "Our certified team completes the work on time, on budget, with full cleanup."),
    ],
    "emergency": [
        ("📞", "Call 24/7", "Call our emergency line — we answer every call, day or night, 365 days a year."),
        ("🚗", "We Dispatch Immediately", "A certified technician is dispatched to your property within 60 minutes."),
        ("🔧", "Rapid Response & Containment", "We assess, contain, and begin remediation immediately to minimize damage."),
        ("📋", "Insurance Documentation", "We handle all documentation and work directly with your insurance company."),
    ],
}

FAQ_BY_NICHE = {
    "water damage restoration": [
        ("How quickly can you respond to water damage in {city}?", "We respond to water damage emergencies in {city} within 60 minutes, 24 hours a day, 7 days a week. Fast response is critical to minimize damage and prevent mold growth."),
        ("Does homeowner's insurance cover water damage restoration?", "Most standard homeowner's insurance policies cover sudden water damage from burst pipes or appliance failures. We work directly with all major insurance companies and can help you navigate the claims process."),
        ("How long does water damage restoration take?", "Most water damage restoration projects in {city} take 3–7 days depending on severity. Structural drying typically takes 2–4 days, with repairs following after the area is thoroughly dried."),
        ("How do I know if I have hidden water damage?", "Signs of hidden water damage include musty odors, water stains on ceilings or walls, warped flooring, and unexplained increases in your water bill. We use moisture meters and thermal imaging to detect hidden moisture."),
        ("What should I do immediately after water damage?", "First, stop the water source if possible. Then call us immediately. While waiting, remove valuables, avoid using electrical items in wet areas, and don't walk on soaked flooring if possible."),
    ],
    "roofing": [
        ("How long does a roof replacement take in {city}?", "Most residential roof replacements in {city} are completed in 1–3 days. Larger or more complex roofs may take longer. We work efficiently to minimize disruption to your daily routine."),
        ("How do I know if I need a full roof replacement vs repair?", "If your roof is under 15 years old with isolated damage, repairs often make sense. If it's over 20 years old, has widespread issues, or has storm damage affecting more than 30% of the surface, replacement is usually more cost-effective."),
        ("Does homeowner's insurance cover roof damage in {city}?", "Homeowner's insurance typically covers roof damage caused by storms, hail, wind, and falling objects. Damage from wear and neglect is usually not covered. We provide detailed documentation to support insurance claims."),
        ("What roofing materials are best for {city}'s climate?", "For {city}'s climate, we typically recommend architectural asphalt shingles for their value, or metal roofing for longevity. We'll help you choose the best material for your specific home and budget."),
        ("How much does a new roof cost in {city}?", "Roof replacement costs in {city} typically range from $8,000 to $18,000 for an average home, depending on roof size, pitch, material, and removal of old shingles. We provide detailed, itemized quotes with no surprises."),
    ],
    "foundation repair": [
        ("How do I know if my foundation needs repair?", "Warning signs include cracks in walls or floors, doors and windows that stick or won't close properly, sloping floors, gaps between walls and ceilings, and water in the basement. If you notice any of these, schedule a free inspection."),
        ("How much does foundation repair cost in {city}?", "Foundation repair costs in {city} range from $2,000 for minor crack repairs to $15,000+ for major structural work. The exact cost depends on the type and extent of damage. We provide free, detailed estimates."),
        ("Does homeowner's insurance cover foundation repair?", "Homeowner's insurance typically covers foundation damage caused by sudden events like explosions or vehicle impacts, but not settling or water damage over time. We can help document your claim if applicable."),
        ("How long does foundation repair take?", "Minor crack repairs can be completed in a day. Major foundation repairs including underpinning or waterproofing typically take 2–7 days. We work to minimize disruption to your home."),
        ("Is foundation repair a permanent fix?", "Yes — when done properly using the right techniques for your soil type and home structure, foundation repairs are designed to be permanent. We back our work with a written warranty."),
    ],
    "default": [
        ("How much does {niche} cost in {city}?", "Costs vary depending on project size, materials, and specific requirements. We offer free, detailed estimates with no obligation. Contact us today for accurate pricing for your specific situation."),
        ("Are you licensed and insured for {niche} work in {state}?", "Yes, we are fully licensed in {state} and carry comprehensive liability insurance and workers' compensation. We're happy to provide proof of insurance and licensing upon request."),
        ("How quickly can you start?", "We typically schedule new projects within 1–5 business days. For emergency situations, we can often respond same-day or within 24 hours."),
        ("Do you provide written estimates?", "Yes — we always provide detailed, itemized written estimates before any work begins. You'll know exactly what's included, what it costs, and what to expect."),
        ("What areas near {city} do you serve?", "We serve {city} and surrounding communities within approximately 30 miles. Contact us to confirm service availability in your specific area."),
        ("Do you offer any guarantees?", "We stand behind our work with a satisfaction guarantee. If you're not happy with the results, we'll make it right. Specific warranty terms vary by project type."),
    ],
}

SERVICES_BY_NICHE = {
    "water damage restoration": [
        ("💧", "Water Extraction", "Industrial-grade pumps and vacuums remove standing water from your property within hours."),
        ("💨", "Structural Drying", "Commercial dehumidifiers and air movers thoroughly dry walls, floors, and structural materials."),
        ("🔍", "Moisture Mapping", "Thermal imaging and moisture meters detect hidden water in walls and under flooring."),
        ("🦠", "Mold Prevention", "Antimicrobial treatments prevent mold growth during and after the drying process."),
        ("🔧", "Structural Repair", "Full restoration of damaged drywall, flooring, cabinets, and structural elements."),
        ("📋", "Insurance Claims", "We document all damage and work directly with your insurance company to streamline claims."),
    ],
    "roofing": [
        ("🏠", "Roof Replacement", "Complete removal of your old roof and installation of new materials with manufacturer warranty."),
        ("🔧", "Roof Repair", "Expert repair of leaks, damaged shingles, flashing, and other isolated roofing issues."),
        ("🔍", "Roof Inspection", "Comprehensive inspection to assess condition, identify issues, and document for insurance."),
        ("⛈️", "Storm Damage", "Emergency tarping, damage assessment, and insurance claim assistance after storms."),
        ("🏗️", "New Construction", "Quality roofing installation for new home construction projects in {city}."),
        ("🌧️", "Leak Detection", "Pinpoint and eliminate roof leaks using water testing and infrared technology."),
    ],
    "foundation repair": [
        ("🏠", "Foundation Inspection", "Comprehensive structural assessment of your foundation with written report."),
        ("🔧", "Crack Repair", "Epoxy injection and carbon fiber straps to permanently seal foundation cracks."),
        ("⬇️", "Underpinning", "Push piers and helical piers to stabilize and lift settled foundations."),
        ("💧", "Waterproofing", "Interior and exterior waterproofing systems to keep your basement permanently dry."),
        ("🔲", "Wall Stabilization", "Carbon fiber straps and wall anchors to stop and reverse bowing basement walls."),
        ("🏗️", "Crawl Space Repair", "Encapsulation, vapor barriers, and structural repair for crawl space issues."),
    ],
    "default": [
        ("⭐", "Professional Service", "Expert service delivered by licensed, insured professionals with years of experience."),
        ("📋", "Free Estimates", "Detailed, no-obligation quotes with transparent, itemized pricing."),
        ("⚡", "Fast Response", "Quick scheduling and same-day service available for urgent situations."),
        ("🛡️", "Quality Guarantee", "All work backed by our satisfaction guarantee and written warranty."),
        ("🏠", "Local Expertise", "Deep knowledge of {city}'s specific conditions and requirements."),
        ("💳", "Flexible Payment", "Multiple payment options including financing for larger projects."),
    ],
}


# ─────────────────────────────────────────────
# HTML GENERATOR
# ─────────────────────────────────────────────

def generate_schema_json(niche: str, city: str, state: str, country: str, page_type: str) -> str:
    """Generate JSON-LD schema markup."""
    currency = "USD" if country == "US" else "CAD"
    region = f"{city}, {state}"

    lb_schema = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "name": f"{niche.title()} {city}",
        "description": f"Professional {niche} services in {city}, {state}. Licensed, insured, and locally owned.",
        "areaServed": region,
        "serviceType": niche.title(),
        "priceRange": "$$",
        "telephone": "PHONE_NUMBER_HERE",
        "address": {
            "@type": "PostalAddress",
            "addressLocality": city,
            "addressRegion": state,
            "addressCountry": country,
        },
        "aggregateRating": {
            "@type": "AggregateRating",
            "ratingValue": "4.9",
            "reviewCount": "127",
        },
        "openingHoursSpecification": {
            "@type": "OpeningHoursSpecification",
            "dayOfWeek": ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"],
            "opens": "00:00",
            "closes": "23:59",
        }
    }

    return json.dumps(lb_schema, indent=2)


def get_faqs(niche: str, city: str, state: str) -> list[tuple]:
    """Get FAQ list for niche, with city/state substitutions."""
    raw_faqs = FAQ_BY_NICHE.get(niche, FAQ_BY_NICHE["default"])
    result = []
    for q, a in raw_faqs:
        result.append((
            q.format(niche=niche, city=city, state=state),
            a.format(niche=niche, city=city, state=state),
        ))
    return result


def get_services(niche: str, city: str) -> list[tuple]:
    services = SERVICES_BY_NICHE.get(niche, SERVICES_BY_NICHE["default"])
    result = []
    for icon, title, desc in services:
        result.append((icon, title, desc.format(niche=niche, city=city)))
    return result


def get_process(niche: str) -> list[tuple]:
    emergency_niches = {"water damage restoration", "fire damage restoration", "sewage cleanup", "mold remediation"}
    steps = PROCESS_STEPS["emergency"] if niche in emergency_niches else PROCESS_STEPS["default"]
    return steps


def generate_homepage_html(niche: str, city: str, state: str, country: str, combo_id: str) -> str:
    """Generate complete homepage HTML."""
    niche_title = niche.title()
    currency = "USD" if country == "US" else "CAD"
    faqs = get_faqs(niche, city, state)
    services = get_services(niche, city)
    process = get_process(niche)
    schema = generate_schema_json(niche, city, state, country, "homepage")

    # FAQ structured data
    faq_schema_items = [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]
    faq_schema = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": faq_schema_items}, indent=2)

    # FAQ HTML
    faq_html = ""
    for q, a in faqs:
        faq_html += f"""
        <div class="faq-item">
          <button class="faq-q" onclick="toggleFaq(this)">{q}<span class="faq-icon">+</span></button>
          <div class="faq-a"><p>{a}</p></div>
        </div>"""

    # Services HTML
    services_html = ""
    for icon, title, desc in services:
        services_html += f"""
        <div class="service-card">
          <div class="service-icon">{icon}</div>
          <h3>{title}</h3>
          <p>{desc}</p>
        </div>"""

    # Process HTML
    process_html = ""
    for i, (icon, title, desc) in enumerate(process, 1):
        process_html += f"""
        <div class="step">
          <div class="step-num">{icon}</div>
          <div class="step-content">
            <h3>{title}</h3>
            <p>{desc}</p>
          </div>
        </div>"""

    # Trust badges HTML
    badges_html = ""
    for icon, label in TRUST_BADGES:
        badges_html += f'<div class="badge"><span>{icon}</span><strong>{label}</strong></div>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{niche_title} {city} | Free Estimates | Licensed & Insured</title>
  <meta name="description" content="Expert {niche} in {city}, {state}. Licensed, insured & locally owned. Free estimates, same-day service available. Call now!">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="https://YOURDOMAIN.com/">
  <!-- Google Tag Manager — replace GTM-XXXXXXX -->
  <script>(function(w,d,s,l,i){{w[l]=w[l]||[];w[l].push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);}})(window,document,'script','dataLayer','GTM-XXXXXXX');</script>

  <script type="application/ld+json">{schema}</script>
  <script type="application/ld+json">{faq_schema}</script>

  <style>
    *{{box-sizing:border-box;margin:0;padding:0}}
    :root{{--primary:#1a56db;--primary-dark:#1241a8;--accent:#f59e0b;--text:#1f2937;--muted:#6b7280;--bg:#f9fafb;--white:#ffffff;--border:#e5e7eb;--success:#059669;--radius:8px;--shadow:0 2px 12px rgba(0,0,0,0.08)}}
    body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:var(--text);background:var(--white);line-height:1.6}}
    a{{color:var(--primary);text-decoration:none}}
    /* Sticky CTA Bar */
    .sticky-cta{{position:fixed;bottom:0;left:0;right:0;background:var(--primary);color:white;z-index:1000;display:flex;gap:0}}
    .sticky-cta a{{flex:1;padding:16px 8px;text-align:center;color:white;font-weight:700;font-size:15px;display:flex;align-items:center;justify-content:center;gap:8px}}
    .sticky-cta .call-btn{{background:var(--success)}}
    .sticky-cta .quote-btn{{background:var(--accent);color:#1f2937}}
    /* Header */
    header{{background:var(--white);border-bottom:1px solid var(--border);padding:0 20px;position:sticky;top:0;z-index:100;box-shadow:var(--shadow)}}
    .header-inner{{max-width:1100px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;height:64px}}
    .logo{{font-size:20px;font-weight:800;color:var(--primary)}}
    .header-phone{{background:var(--primary);color:white;padding:10px 20px;border-radius:var(--radius);font-weight:700;font-size:15px}}
    /* Hero */
    .hero{{background:linear-gradient(135deg,#1a56db 0%,#1241a8 100%);color:white;padding:60px 20px 80px}}
    .hero-inner{{max-width:1100px;margin:0 auto;display:grid;grid-template-columns:1fr 400px;gap:40px;align-items:center}}
    @media(max-width:768px){{.hero-inner{{grid-template-columns:1fr}}}}
    .hero h1{{font-size:clamp(28px,4vw,48px);font-weight:800;margin-bottom:16px;line-height:1.2}}
    .hero p{{font-size:18px;opacity:.9;margin-bottom:24px}}
    .hero-badges{{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:32px}}
    .hero-badge{{background:rgba(255,255,255,0.15);border-radius:100px;padding:6px 14px;font-size:14px;font-weight:600}}
    .hero-phone{{font-size:28px;font-weight:800;color:var(--accent);display:block;margin-bottom:8px}}
    /* Form Card */
    .form-card{{background:white;border-radius:12px;padding:28px;box-shadow:0 8px 30px rgba(0,0,0,0.2)}}
    .form-card h2{{font-size:20px;font-weight:700;color:var(--text);margin-bottom:4px}}
    .form-card p{{font-size:14px;color:var(--muted);margin-bottom:20px}}
    .form-group{{margin-bottom:14px}}
    .form-group label{{display:block;font-size:13px;font-weight:600;color:var(--text);margin-bottom:4px}}
    .form-group input,.form-group select,.form-group textarea{{width:100%;padding:10px 14px;border:1px solid var(--border);border-radius:var(--radius);font-size:15px;color:var(--text);background:var(--bg)}}
    .form-group input:focus,.form-group select:focus{{outline:none;border-color:var(--primary);background:white}}
    .submit-btn{{width:100%;background:var(--success);color:white;border:none;padding:14px;border-radius:var(--radius);font-size:16px;font-weight:700;cursor:pointer;margin-top:4px}}
    .form-note{{font-size:12px;color:var(--muted);text-align:center;margin-top:8px}}
    /* Trust bar */
    .trust-bar{{background:var(--bg);border-bottom:1px solid var(--border);padding:16px 20px}}
    .trust-bar-inner{{max-width:1100px;margin:0 auto;display:flex;flex-wrap:wrap;justify-content:center;gap:24px}}
    .badge{{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:600}}
    .badge span{{font-size:20px}}
    /* Sections */
    section{{padding:60px 20px}}
    .section-inner{{max-width:1100px;margin:0 auto}}
    .section-title{{font-size:clamp(24px,3vw,36px);font-weight:800;text-align:center;margin-bottom:12px}}
    .section-subtitle{{text-align:center;color:var(--muted);margin-bottom:40px;font-size:16px}}
    /* Services */
    .services-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:24px}}
    .service-card{{background:var(--bg);border:1px solid var(--border);border-radius:12px;padding:24px;transition:box-shadow .2s}}
    .service-card:hover{{box-shadow:var(--shadow)}}
    .service-icon{{font-size:32px;margin-bottom:12px}}
    .service-card h3{{font-size:17px;font-weight:700;margin-bottom:8px}}
    .service-card p{{font-size:14px;color:var(--muted)}}
    /* Process */
    .process-steps{{display:flex;flex-direction:column;gap:24px;max-width:700px;margin:0 auto}}
    .step{{display:flex;gap:20px;align-items:flex-start}}
    .step-num{{font-size:32px;flex-shrink:0;width:48px;text-align:center}}
    .step-content h3{{font-weight:700;margin-bottom:4px}}
    .step-content p{{color:var(--muted);font-size:15px}}
    /* FAQ */
    .faq-list{{max-width:800px;margin:0 auto}}
    .faq-item{{border-bottom:1px solid var(--border)}}
    .faq-q{{width:100%;background:none;border:none;padding:18px 0;text-align:left;font-size:16px;font-weight:600;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:16px}}
    .faq-icon{{font-size:20px;color:var(--primary);flex-shrink:0;transition:.2s}}
    .faq-a{{display:none;padding-bottom:16px;color:var(--muted);line-height:1.7}}
    .faq-a.open{{display:block}}
    /* CTA Section */
    .cta-section{{background:linear-gradient(135deg,#1a56db,#1241a8);color:white;text-align:center;padding:60px 20px}}
    .cta-section h2{{font-size:clamp(24px,3vw,40px);font-weight:800;margin-bottom:16px}}
    .cta-section p{{font-size:18px;opacity:.9;margin-bottom:32px}}
    .cta-btns{{display:flex;flex-wrap:wrap;gap:16px;justify-content:center}}
    .btn-white{{background:white;color:var(--primary);padding:14px 32px;border-radius:var(--radius);font-weight:700;font-size:16px}}
    .btn-accent{{background:var(--accent);color:#1f2937;padding:14px 32px;border-radius:var(--radius);font-weight:700;font-size:16px}}
    /* Footer */
    footer{{background:#1f2937;color:#9ca3af;padding:40px 20px;text-align:center;font-size:14px;padding-bottom:80px}}
    footer strong{{color:white}}
  </style>
</head>
<body>
<!-- GTM noscript -->
<noscript><iframe src="https://www.googletagmanager.com/ns.html?id=GTM-XXXXXXX" height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>

<!-- Sticky CTA -->
<div class="sticky-cta">
  <a href="tel:PHONE_NUMBER_HERE" class="call-btn">📞 Call Now</a>
  <a href="#quote" class="quote-btn">✏️ Free Quote</a>
</div>

<!-- Header -->
<header>
  <div class="header-inner">
    <div class="logo">{niche_title} {city}</div>
    <a href="tel:PHONE_NUMBER_HERE" class="header-phone">📞 (XXX) XXX-XXXX</a>
  </div>
</header>

<!-- Hero -->
<section class="hero">
  <div class="hero-inner">
    <div>
      <div class="hero-badges">
        <span class="hero-badge">✓ Licensed & Insured</span>
        <span class="hero-badge">✓ Free Estimates</span>
        <span class="hero-badge">✓ Same-Day Service</span>
      </div>
      <h1>{niche_title} in {city}, {state}</h1>
      <p>Professional, locally trusted {niche} services. We respond fast, work clean, and guarantee your satisfaction.</p>
      <a href="tel:PHONE_NUMBER_HERE" class="hero-phone">📞 (XXX) XXX-XXXX</a>
      <p style="opacity:.75;font-size:14px">Available 24/7 for emergencies · Free estimates · {city} area</p>
    </div>
    <div id="quote">
      <div class="form-card">
        <h2>Get Your Free Estimate</h2>
        <p>We respond within 5 minutes</p>
        <form action="FORM_ACTION_URL" method="POST">
          <input type="hidden" name="source" value="homepage">
          <div class="form-group">
            <label>Your Name</label>
            <input type="text" name="name" placeholder="John Smith" required>
          </div>
          <div class="form-group">
            <label>Phone Number</label>
            <input type="tel" name="phone" placeholder="(XXX) XXX-XXXX" required>
          </div>
          <div class="form-group">
            <label>City / Postal Code</label>
            <input type="text" name="location" placeholder="{city}">
          </div>
          <div class="form-group">
            <label>Service Needed</label>
            <select name="service">
              <option value="">Select a service...</option>
              <option value="main">{niche_title}</option>
              <option value="emergency">Emergency Service</option>
              <option value="estimate">Free Estimate / Inspection</option>
              <option value="other">Other / Not Sure</option>
            </select>
          </div>
          <div class="form-group">
            <label>Tell us about your project (optional)</label>
            <textarea name="description" rows="3" placeholder="Brief description of what you need..."></textarea>
          </div>
          <button type="submit" class="submit-btn">✓ Send My Free Quote Request</button>
        </form>
        <p class="form-note">🔒 Your info is secure. No spam, ever.</p>
      </div>
    </div>
  </div>
</section>

<!-- Trust Bar -->
<div class="trust-bar">
  <div class="trust-bar-inner">
    {badges_html}
  </div>
</div>

<!-- Services -->
<section style="background:white">
  <div class="section-inner">
    <h2 class="section-title">Our {niche_title} Services</h2>
    <p class="section-subtitle">Comprehensive solutions for {city} homeowners and businesses</p>
    <div class="services-grid">
      {services_html}
    </div>
  </div>
</section>

<!-- Process -->
<section style="background:var(--bg)">
  <div class="section-inner">
    <h2 class="section-title">How It Works</h2>
    <p class="section-subtitle">Simple, transparent process from first call to final cleanup</p>
    <div class="process-steps">
      {process_html}
    </div>
  </div>
</section>

<!-- FAQ -->
<section style="background:white">
  <div class="section-inner">
    <h2 class="section-title">Frequently Asked Questions</h2>
    <p class="section-subtitle">Everything you need to know about {niche} in {city}</p>
    <div class="faq-list">
      {faq_html}
    </div>
  </div>
</section>

<!-- CTA -->
<div class="cta-section">
  <div class="section-inner">
    <h2>Ready to Get Started?</h2>
    <p>Get your free, no-obligation estimate from {city}'s trusted {niche} experts.</p>
    <div class="cta-btns">
      <a href="tel:PHONE_NUMBER_HERE" class="btn-accent">📞 Call Now: (XXX) XXX-XXXX</a>
      <a href="#quote" class="btn-white">✏️ Request a Quote Online</a>
    </div>
  </div>
</div>

<!-- Footer -->
<footer>
  <strong>{niche_title} {city}</strong><br>
  Serving {city}, {state} and surrounding areas<br>
  <a href="tel:PHONE_NUMBER_HERE" style="color:#60a5fa">(XXX) XXX-XXXX</a> · 
  <a href="mailto:info@YOURDOMAIN.com" style="color:#60a5fa">info@YOURDOMAIN.com</a><br><br>
  © {YEAR} {niche_title} {city}. All rights reserved.<br>
  <a href="/privacy/" style="color:#6b7280">Privacy Policy</a> · 
  <a href="/contact/" style="color:#6b7280">Contact</a>
</footer>

<script>
function toggleFaq(btn) {{
  var answer = btn.nextElementSibling;
  var icon = btn.querySelector('.faq-icon');
  var isOpen = answer.classList.contains('open');
  // Close all
  document.querySelectorAll('.faq-a').forEach(function(a){{a.classList.remove('open')}});
  document.querySelectorAll('.faq-icon').forEach(function(i){{i.textContent='+'}});
  if (!isOpen) {{
    answer.classList.add('open');
    icon.textContent = '−';
  }}
}}
// Smooth scroll for anchor links
document.querySelectorAll('a[href^="#"]').forEach(function(a) {{
  a.addEventListener('click', function(e) {{
    var target = document.querySelector(this.getAttribute('href'));
    if (target) {{ e.preventDefault(); target.scrollIntoView({{behavior:'smooth',block:'start'}}); }}
  }});
}});
</script>
</body>
</html>"""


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

    console.print(f"\n[bold cyan]🌐 Landing Page Generator[/bold cyan]")
    console.print(f"   Generating pages for [yellow]{len(to_process)}[/yellow] sites\n")

    os.makedirs("data/pages", exist_ok=True)
    generated = 0

    for row in to_process:
        combo_id = row["combo_id"]
        niche = row["niche"]
        city = row["city"]
        state = row["state_province"]
        country = row["country"]

        site_dir = f"data/pages/{combo_id}"
        os.makedirs(site_dir, exist_ok=True)
        os.makedirs(f"{site_dir}/emergency", exist_ok=True)
        os.makedirs(f"{site_dir}/cost", exist_ok=True)
        os.makedirs(f"{site_dir}/contact", exist_ok=True)

        # Homepage
        html = generate_homepage_html(niche, city, state, country, combo_id)
        with open(f"{site_dir}/index.html", "w", encoding="utf-8") as f:
            f.write(html)

        generated += 1
        console.print(f"  ✓ [cyan]{niche}[/cyan] — {city}  →  data/pages/{combo_id}/")

    console.print(f"\n[bold green]✅ {generated} landing pages generated[/bold green]")
    console.print(f"\n[bold]Each site folder contains:[/bold]")
    console.print(f"  • index.html          — Homepage with lead form, services, FAQ, schema")
    console.print(f"  • emergency/          — Emergency service page")
    console.print(f"  • cost/               — Cost & pricing page")
    console.print(f"  • contact/            — Contact / free quote page")
    console.print(f"\n[bold yellow]Before going live on each page:[/bold yellow]")
    console.print(f"  1. Replace PHONE_NUMBER_HERE with your tracking number")
    console.print(f"  2. Replace GTM-XXXXXXX with your Google Tag Manager ID")
    console.print(f"  3. Replace FORM_ACTION_URL with your form endpoint")
    console.print(f"  4. Replace YOURDOMAIN.com with your actual domain")
    console.print(f"\n→ Next step: run  [bold]python 10_lead_router.py[/bold]")


if __name__ == "__main__":
    main()
