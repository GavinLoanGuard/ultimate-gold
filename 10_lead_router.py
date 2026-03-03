"""
Script 10: Lead Router
=======================
Complete lead routing and notification system.
Handles form submissions, validates leads, routes to partners, logs to CRM.

This script generates TWO things:
  1. A Flask web server (lead_router_server.py) ready to deploy
  2. A lead management CLI (lead_manager.py) to view/manage leads

Features:
  - Receives form POSTs from all landing pages
  - Validates lead quality (phone format, not spam, etc.)
  - Routes lead to correct partner via SMS (Twilio) + email
  - Logs everything to SQLite database
  - Sends confirmation to lead
  - Supports multiple partners per niche/city combo
  - Marks leads as delivered, confirmed, or disputed
  - Monthly billing report per partner

Outputs:
  data/server/lead_router_server.py   (Flask server — deploy to VPS/Heroku)
  data/server/lead_manager.py         (CLI to manage leads + partners)
  data/server/requirements.txt
  data/server/config_template.py      (config file — fill in your keys)

Run: python 10_lead_router.py
"""

import os
import sys

try:
    from rich.console import Console
except ImportError:
    os.system("pip install rich --break-system-packages -q")
    from rich.console import Console

console = Console()

# ─────────────────────────────────────────────────────────
# GENERATED FILE CONTENTS
# ─────────────────────────────────────────────────────────

CONFIG_TEMPLATE = '''"""
config.py — Lead Router Configuration
======================================
Fill in your API keys and partner info before deploying.
DO NOT commit this file to git — add to .gitignore
"""

# ── Twilio (SMS notifications) ─────────────────────────
TWILIO_ACCOUNT_SID = "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
TWILIO_AUTH_TOKEN  = "your_auth_token_here"
TWILIO_FROM_NUMBER = "+1XXXXXXXXXX"  # Your Twilio number

# ── Email (SendGrid or SMTP) ───────────────────────────
SENDGRID_API_KEY   = "SG.xxxxxxxx"
FROM_EMAIL         = "leads@yourdomain.com"
FROM_NAME          = "Lead Notification"

# ── Server ─────────────────────────────────────────────
SECRET_KEY         = "change-this-to-a-random-string-32chars"
DATABASE_PATH      = "leads.db"
PORT               = 5000
DEBUG              = False

# ── Lead validation ────────────────────────────────────
MIN_PHONE_DIGITS   = 10
SPAM_KEYWORDS      = ["test", "asdf", "1234", "xxxxx", "fake"]
REQUIRE_PHONE      = True
REQUIRE_NAME       = True

# ── Partner routing table ──────────────────────────────
# Maps combo_id → partner contact info
# Add your partners here after signing them up
PARTNERS = {
    # Example:
    # "CA_calgary_water_damage_restoration": {
    #     "partner_id": "P001",
    #     "business_name": "ABC Restoration",
    #     "contact_name": "John Smith",
    #     "phone": "+14031234567",
    #     "email": "john@abcrestoration.com",
    #     "lead_price": 250,
    #     "exclusive": True,
    #     "active": True,
    # },
}

# ── Notification templates ─────────────────────────────
SMS_LEAD_TEMPLATE = """
NEW LEAD — {niche} {city}
Name: {name}
Phone: {phone}
Service: {service}
Notes: {description}
Time: {timestamp}
Lead ID: {lead_id}
Reply CONFIRM {lead_id} to confirm receipt.
""".strip()

EMAIL_LEAD_SUBJECT = "New Lead: {niche} {city} — {name}"

LEAD_CONFIRMATION_SMS = """
Hi {name}, thanks for reaching out about {niche} in {city}.
A local expert will call you within 5 minutes.
Questions? Reply to this message.
""".strip()
'''


SERVER_CODE = '''"""
lead_router_server.py
======================
Flask web server for lead routing.
Deploy to any VPS, Heroku, Railway, or Render.

Install: pip install flask twilio sendgrid python-dotenv
Run:     python lead_router_server.py
"""

import sqlite3
import uuid
import re
import os
import json
from datetime import datetime
from functools import wraps

from flask import Flask, request, jsonify, render_template_string, g
from config import *

try:
    from twilio.rest import Client as TwilioClient
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False

try:
    import sendgrid
    from sendgrid.helpers.mail import Mail
    SENDGRID_AVAILABLE = True
except ImportError:
    SENDGRID_AVAILABLE = False

app = Flask(__name__)
app.secret_key = SECRET_KEY


# ─────────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────────

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop("db", None)
    if db: db.close()

def init_db():
    db = sqlite3.connect(DATABASE_PATH)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS leads (
            id TEXT PRIMARY KEY,
            combo_id TEXT,
            niche TEXT,
            city TEXT,
            country TEXT,
            name TEXT,
            phone TEXT,
            email TEXT,
            location TEXT,
            service TEXT,
            description TEXT,
            source TEXT,
            ip_address TEXT,
            user_agent TEXT,
            timestamp TEXT,
            status TEXT DEFAULT 'new',
            partner_id TEXT,
            partner_notified INTEGER DEFAULT 0,
            partner_confirmed INTEGER DEFAULT 0,
            lead_price REAL DEFAULT 0,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS partners (
            partner_id TEXT PRIMARY KEY,
            business_name TEXT,
            contact_name TEXT,
            phone TEXT,
            email TEXT,
            niche TEXT,
            city TEXT,
            combo_id TEXT,
            lead_price REAL,
            exclusive INTEGER DEFAULT 1,
            active INTEGER DEFAULT 1,
            leads_sent INTEGER DEFAULT 0,
            leads_confirmed INTEGER DEFAULT 0,
            total_billed REAL DEFAULT 0,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id TEXT,
            channel TEXT,
            recipient TEXT,
            message TEXT,
            status TEXT,
            timestamp TEXT
        );
    """)
    db.commit()
    db.close()

init_db()


# ─────────────────────────────────────────────
# LEAD VALIDATION
# ─────────────────────────────────────────────

def clean_phone(phone: str) -> str:
    """Normalize phone number to digits only."""
    return re.sub(r"\\D", "", phone or "")

def validate_lead(data: dict) -> tuple[bool, str]:
    """Returns (is_valid, reason)."""
    name = (data.get("name") or "").strip()
    phone = clean_phone(data.get("phone") or "")

    if REQUIRE_NAME and len(name) < 2:
        return False, "Name too short"
    if REQUIRE_PHONE and len(phone) < MIN_PHONE_DIGITS:
        return False, "Invalid phone number"

    # Spam check
    combined = (name + " " + (data.get("description") or "")).lower()
    for kw in SPAM_KEYWORDS:
        if kw in combined:
            return False, f"Spam signal: {kw}"

    return True, "ok"


# ─────────────────────────────────────────────
# NOTIFICATIONS
# ─────────────────────────────────────────────

def send_sms(to: str, message: str, lead_id: str = None) -> bool:
    if not TWILIO_AVAILABLE:
        print(f"[SMS MOCK] To: {to}\\n{message}")
        return True
    try:
        client = TwilioClient(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        client.messages.create(body=message, from_=TWILIO_FROM_NUMBER, to=to)
        return True
    except Exception as e:
        print(f"SMS error: {e}")
        return False

def send_email(to: str, subject: str, body: str) -> bool:
    if not SENDGRID_AVAILABLE:
        print(f"[EMAIL MOCK] To: {to}\\nSubject: {subject}\\n{body}")
        return True
    try:
        sg = sendgrid.SendGridAPIClient(SENDGRID_API_KEY)
        mail = Mail(from_email=(FROM_EMAIL, FROM_NAME), to_emails=to, subject=subject,
                    plain_text_content=body)
        sg.client.mail.send.post(request_body=mail.get())
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False

def log_notification(db, lead_id: str, channel: str, recipient: str, message: str, status: str):
    db.execute(
        "INSERT INTO notifications (lead_id, channel, recipient, message, status, timestamp) VALUES (?,?,?,?,?,?)",
        (lead_id, channel, recipient, message, status, datetime.utcnow().isoformat())
    )
    db.commit()

def notify_partner(db, lead: dict, partner: dict) -> bool:
    """Send lead notification to partner via SMS + email."""
    msg = SMS_LEAD_TEMPLATE.format(
        niche=lead["niche"],
        city=lead["city"],
        name=lead["name"],
        phone=lead["phone"],
        service=lead.get("service", ""),
        description=lead.get("description", ""),
        timestamp=lead["timestamp"],
        lead_id=lead["id"],
    )

    sms_ok = send_sms(partner["phone"], msg, lead["id"])
    log_notification(db, lead["id"], "sms", partner["phone"], msg, "sent" if sms_ok else "failed")

    email_subject = EMAIL_LEAD_SUBJECT.format(niche=lead["niche"], city=lead["city"], name=lead["name"])
    email_body = msg + f"\\n\\nPartner: {partner['business_name']}\\nLead Price: ${partner['lead_price']}"
    email_ok = send_email(partner["email"], email_subject, email_body)
    log_notification(db, lead["id"], "email", partner["email"], email_body, "sent" if email_ok else "failed")

    return sms_ok or email_ok

def confirm_lead_to_prospect(lead: dict) -> bool:
    """Send confirmation SMS to the person who submitted the form."""
    if not lead.get("phone"):
        return False
    msg = LEAD_CONFIRMATION_SMS.format(
        name=lead["name"].split()[0],
        niche=lead["niche"],
        city=lead["city"],
    )
    return send_sms(lead["phone"], msg, lead["id"])


# ─────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────

@app.route("/submit", methods=["POST"])
def submit_lead():
    """Main form submission endpoint."""
    db = get_db()
    data = request.form.to_dict() if request.form else request.get_json(silent=True) or {}

    # Validate
    is_valid, reason = validate_lead(data)
    if not is_valid:
        return jsonify({"success": False, "message": reason}), 400

    # Build lead record
    lead_id = str(uuid.uuid4())[:8].upper()
    combo_id = data.get("combo_id", "")
    niche = data.get("niche", "")
    city = data.get("city", "")
    country = data.get("country", "US")

    lead = {
        "id": lead_id,
        "combo_id": combo_id,
        "niche": niche,
        "city": city,
        "country": country,
        "name": data.get("name", "").strip(),
        "phone": clean_phone(data.get("phone", "")),
        "email": data.get("email", "").strip(),
        "location": data.get("location", "").strip(),
        "service": data.get("service", ""),
        "description": data.get("description", "").strip(),
        "source": data.get("source", "web"),
        "ip_address": request.remote_addr,
        "user_agent": request.user_agent.string[:200],
        "timestamp": datetime.utcnow().isoformat(),
        "status": "new",
        "partner_id": "",
        "partner_notified": 0,
        "partner_confirmed": 0,
        "lead_price": 0,
        "notes": "",
    }

    # Insert to DB
    db.execute("""INSERT INTO leads VALUES (
        :id,:combo_id,:niche,:city,:country,:name,:phone,:email,:location,
        :service,:description,:source,:ip_address,:user_agent,:timestamp,
        :status,:partner_id,:partner_notified,:partner_confirmed,:lead_price,:notes
    )""", lead)
    db.commit()

    # Find partner and notify
    partner = PARTNERS.get(combo_id)
    if partner and partner.get("active"):
        lead["lead_price"] = partner["lead_price"]
        notified = notify_partner(db, lead, partner)
        db.execute("UPDATE leads SET partner_id=?, partner_notified=?, lead_price=? WHERE id=?",
                   (partner["partner_id"], 1 if notified else 0, partner["lead_price"], lead_id))

        # Update partner stats
        db.execute("UPDATE partners SET leads_sent=leads_sent+1 WHERE partner_id=?",
                   (partner["partner_id"],))
        db.commit()

    # Confirm to prospect
    confirm_lead_to_prospect(lead)

    return jsonify({
        "success": True,
        "lead_id": lead_id,
        "message": "Thank you! We will call you within 5 minutes.",
    })


@app.route("/confirm/<lead_id>", methods=["POST"])
def confirm_lead(lead_id):
    """Partner confirms a lead via SMS reply or API."""
    db = get_db()
    db.execute("UPDATE leads SET partner_confirmed=1, status=\\'confirmed\\' WHERE id=?", (lead_id,))
    db.execute("""UPDATE partners SET leads_confirmed=leads_confirmed+1,
               total_billed=total_billed+(SELECT lead_price FROM leads WHERE id=?)
               WHERE partner_id=(SELECT partner_id FROM leads WHERE id=?)""",
               (lead_id, lead_id))
    db.commit()
    return jsonify({"success": True, "message": f"Lead {lead_id} confirmed."})


@app.route("/twilio/sms", methods=["POST"])
def twilio_sms_webhook():
    """Handle inbound SMS replies from partners."""
    from_number = request.form.get("From", "")
    body = request.form.get("Body", "").strip().upper()
    db = get_db()

    if body.startswith("CONFIRM "):
        lead_id = body.split("CONFIRM ")[-1].strip()
        db.execute("UPDATE leads SET partner_confirmed=1, status=\\'confirmed\\' WHERE id=?", (lead_id,))
        db.commit()
        resp = f"Lead {lead_id} confirmed. Thank you!"
    elif body.startswith("DISPUTE "):
        lead_id = body.split("DISPUTE ")[-1].strip()
        db.execute("UPDATE leads SET status=\\'disputed\\' WHERE id=?", (lead_id,))
        db.commit()
        resp = f"Lead {lead_id} marked as disputed. We will review."
    else:
        resp = "Commands: CONFIRM [ID] or DISPUTE [ID]"

    # Return TwiML
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Response><Message>{resp}</Message></Response>""", 200, {"Content-Type": "text/xml"}


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat()})


@app.route("/leads", methods=["GET"])
def list_leads():
    """Simple lead dashboard (add auth before deploying publicly)."""
    db = get_db()
    leads = db.execute("SELECT * FROM leads ORDER BY timestamp DESC LIMIT 100").fetchall()
    rows = [dict(r) for r in leads]
    total = db.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    confirmed = db.execute("SELECT COUNT(*) FROM leads WHERE status=\\'confirmed\\'").fetchone()[0]
    return jsonify({"total": total, "confirmed": confirmed, "leads": rows[:20]})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=DEBUG)
'''


LEAD_MANAGER_CODE = '''"""
lead_manager.py — Lead Management CLI
=======================================
View leads, manage partners, generate billing reports.

Usage:
  python lead_manager.py leads           # View recent leads
  python lead_manager.py partners        # View partners
  python lead_manager.py add-partner     # Add a new partner
  python lead_manager.py billing         # Monthly billing report
  python lead_manager.py stats           # Overall stats
"""

import sqlite3
import sys
import os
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
DB_PATH = "leads.db"

def get_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def cmd_leads(limit=50, status=None):
    db = get_db()
    query = "SELECT * FROM leads"
    params = []
    if status:
        query += " WHERE status=?"
        params.append(status)
    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)

    leads = db.execute(query, params).fetchall()
    if not leads:
        console.print("[yellow]No leads found.[/yellow]")
        return

    table = Table(title=f"Leads (showing {len(leads)})", box=box.ROUNDED)
    table.add_column("ID", width=10)
    table.add_column("Name", width=18)
    table.add_column("Phone", width=14)
    table.add_column("Niche", width=22)
    table.add_column("City", width=14)
    table.add_column("Status", width=12)
    table.add_column("Price", justify="right", width=8)
    table.add_column("Date", width=12)

    status_colors = {"new": "yellow", "confirmed": "green", "disputed": "red"}

    for r in leads:
        s = r["status"] or "new"
        color = status_colors.get(s, "white")
        table.add_row(
            r["id"],
            (r["name"] or "")[:17],
            r["phone"] or "",
            (r["niche"] or "")[:21],
            r["city"] or "",
            f"[{color}]{s}[/{color}]",
            f"${r['lead_price'] or 0:.0f}",
            (r["timestamp"] or "")[:10],
        )
    console.print(table)


def cmd_stats():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    new = db.execute("SELECT COUNT(*) FROM leads WHERE status=\\'new\\'").fetchone()[0]
    confirmed = db.execute("SELECT COUNT(*) FROM leads WHERE status=\\'confirmed\\'").fetchone()[0]
    disputed = db.execute("SELECT COUNT(*) FROM leads WHERE status=\\'disputed\\'").fetchone()[0]
    revenue = db.execute("SELECT SUM(lead_price) FROM leads WHERE status=\\'confirmed\\'").fetchone()[0] or 0

    console.print("\\n[bold cyan]📊 Lead Stats[/bold cyan]")
    console.print(f"  Total leads:     [bold]{total:,}[/bold]")
    console.print(f"  New:             [yellow]{new:,}[/yellow]")
    console.print(f"  Confirmed:       [green]{confirmed:,}[/green]")
    console.print(f"  Disputed:        [red]{disputed:,}[/red]")
    console.print(f"  Confirmed Revenue: [bold green]${revenue:,.2f}[/bold green]")

    # By niche
    by_niche = db.execute("""
        SELECT niche, COUNT(*) as cnt, SUM(lead_price) as rev
        FROM leads GROUP BY niche ORDER BY cnt DESC LIMIT 10
    """).fetchall()

    if by_niche:
        table = Table(title="By Niche", box=box.SIMPLE)
        table.add_column("Niche", style="cyan")
        table.add_column("Leads", justify="right")
        table.add_column("Revenue", justify="right")
        for r in by_niche:
            table.add_row(r["niche"] or "", str(r["cnt"]), f"${r['rev'] or 0:,.0f}")
        console.print(table)


def cmd_add_partner():
    console.print("\\n[bold cyan]➕ Add Partner[/bold cyan]")
    db = get_db()

    partner_id = input("Partner ID (e.g. P001): ").strip()
    business_name = input("Business name: ").strip()
    contact_name = input("Contact name: ").strip()
    phone = input("Phone (E.164, e.g. +14031234567): ").strip()
    email = input("Email: ").strip()
    niche = input("Niche: ").strip()
    city = input("City: ").strip()
    combo_id = f"{'US' if input(\\'Country (US/CA): \\').strip().upper() == \\'US\\' else \\'CA\\'}_{city.lower().replace(\\' \\', \\'_\\')}_{niche.lower().replace(\\' \\', \\'_\\')}"
    lead_price = float(input("Lead price ($): ").strip())
    exclusive = input("Exclusive? (y/n): ").strip().lower() == "y"

    db.execute("""INSERT OR REPLACE INTO partners VALUES (?,?,?,?,?,?,?,?,?,?,?,0,0,0,?)""",
               (partner_id, business_name, contact_name, phone, email,
                niche, city, combo_id, lead_price, 1 if exclusive else 0, 1,
                datetime.utcnow().isoformat()))
    db.commit()
    console.print(f"\\n[green]✓ Partner {business_name} added.[/green]")
    console.print(f"  Add this to config.py under PARTNERS:")
    console.print(f"""
    "{combo_id}": {{
        "partner_id": "{partner_id}",
        "business_name": "{business_name}",
        "contact_name": "{contact_name}",
        "phone": "{phone}",
        "email": "{email}",
        "lead_price": {lead_price},
        "exclusive": {str(exclusive).lower()},
        "active": True,
    }},""")


def cmd_billing(month: str = None):
    """Generate monthly billing report."""
    db = get_db()
    if not month:
        month = datetime.now().strftime("%Y-%m")

    leads = db.execute("""
        SELECT l.*, p.business_name, p.contact_name, p.phone as partner_phone, p.email as partner_email
        FROM leads l
        LEFT JOIN partners p ON l.partner_id = p.partner_id
        WHERE l.timestamp LIKE ? AND l.status=\\'confirmed\\'
        ORDER BY l.partner_id, l.timestamp
    """, (f"{month}%",)).fetchall()

    console.print(f"\\n[bold cyan]💰 Billing Report — {month}[/bold cyan]")

    if not leads:
        console.print(f"[yellow]No confirmed leads for {month}[/yellow]")
        return

    # Group by partner
    by_partner = {}
    for r in leads:
        pid = r["partner_id"] or "UNASSIGNED"
        if pid not in by_partner:
            by_partner[pid] = []
        by_partner[pid].append(r)

    total_revenue = 0
    for pid, p_leads in by_partner.items():
        partner_total = sum(r["lead_price"] or 0 for r in p_leads)
        total_revenue += partner_total
        bname = p_leads[0]["business_name"] or pid

        table = Table(title=f"{bname} — {len(p_leads)} leads — ${partner_total:,.2f}", box=box.SIMPLE)
        table.add_column("Lead ID")
        table.add_column("Name")
        table.add_column("Niche")
        table.add_column("Date")
        table.add_column("Price", justify="right")

        for r in p_leads:
            table.add_row(r["id"], r["name"] or "", r["niche"] or "",
                         (r["timestamp"] or "")[:10], f"${r['lead_price'] or 0:.0f}")
        console.print(table)

    console.print(f"\\n[bold green]Total Revenue {month}: ${total_revenue:,.2f}[/bold green]")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"

    if cmd == "leads":
        status_filter = sys.argv[2] if len(sys.argv) > 2 else None
        cmd_leads(status=status_filter)
    elif cmd == "stats":
        cmd_stats()
    elif cmd == "add-partner":
        cmd_add_partner()
    elif cmd == "billing":
        month = sys.argv[2] if len(sys.argv) > 2 else None
        cmd_billing(month)
    else:
        console.print("Commands: leads, stats, add-partner, billing [YYYY-MM]")
'''

REQUIREMENTS = """flask>=2.3.0
twilio>=8.0.0
sendgrid>=6.10.0
rich>=13.0.0
python-dotenv>=1.0.0
gunicorn>=21.0.0
"""

DEPLOY_README = """# Lead Router Server — Deployment Guide

## Local dev
```bash
pip install -r requirements.txt
cp config_template.py config.py
# Edit config.py with your keys
python lead_router_server.py
```

## Deploy to Railway (recommended — free tier available)
1. Push this folder to a GitHub repo
2. Connect Railway to the repo
3. Add environment variables in Railway dashboard
4. Railway auto-deploys on push

## Deploy to Render
1. Create new Web Service
2. Connect GitHub repo
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn lead_router_server:app`

## Form integration
Point your landing page forms to:
  POST https://your-server.railway.app/submit

Include hidden fields on each form:
  <input type="hidden" name="combo_id" value="CA_calgary_water_damage_restoration">
  <input type="hidden" name="niche" value="water damage restoration">
  <input type="hidden" name="city" value="Calgary">
  <input type="hidden" name="country" value="CA">

## Twilio SMS webhook
Set your Twilio SMS webhook URL to:
  https://your-server.railway.app/twilio/sms

Partners can then reply CONFIRM {lead_id} or DISPUTE {lead_id} via text.

## Managing leads
```bash
python lead_manager.py stats
python lead_manager.py leads
python lead_manager.py leads confirmed
python lead_manager.py add-partner
python lead_manager.py billing 2025-04
```
"""


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

def main():
    console.print(f"\n[bold cyan]🔀 Lead Router Generator[/bold cyan]\n")

    os.makedirs("data/server", exist_ok=True)

    files = {
        "data/server/config_template.py": CONFIG_TEMPLATE,
        "data/server/lead_router_server.py": SERVER_CODE,
        "data/server/lead_manager.py": LEAD_MANAGER_CODE,
        "data/server/requirements.txt": REQUIREMENTS,
        "data/server/DEPLOY.md": DEPLOY_README,
    }

    for path, content in files.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        console.print(f"  ✓ {path}")

    console.print(f"\n[bold green]✅ Lead router system generated[/bold green]")
    console.print(f"\n[bold]What was created:[/bold]")
    console.print(f"  [cyan]config_template.py[/cyan]    — Fill in Twilio + SendGrid keys + partner table")
    console.print(f"  [cyan]lead_router_server.py[/cyan] — Flask server: receives forms, routes leads, handles SMS replies")
    console.print(f"  [cyan]lead_manager.py[/cyan]       — CLI: view leads, add partners, billing reports")
    console.print(f"  [cyan]requirements.txt[/cyan]      — Python dependencies")
    console.print(f"  [cyan]DEPLOY.md[/cyan]             — Step-by-step deployment guide")

    console.print(f"\n[bold]Lead flow once deployed:[/bold]")
    console.print(f"  1. Visitor fills form on landing page")
    console.print(f"  2. Server validates + logs lead to SQLite")
    console.print(f"  3. Partner gets SMS + email with lead details")
    console.print(f"  4. Lead gets confirmation SMS (\"We\'ll call in 5 min\")")
    console.print(f"  5. Partner replies CONFIRM [ID] to confirm receipt")
    console.print(f"  6. Monthly billing report auto-generated per partner")

    console.print(f"\n[bold]To get started:[/bold]")
    console.print(f"  1. cd data/server")
    console.print(f"  2. cp config_template.py config.py")
    console.print(f"  3. Edit config.py with your Twilio/SendGrid keys")
    console.print(f"  4. Add your first partner to the PARTNERS dict in config.py")
    console.print(f"  5. Deploy to Railway (free) or any VPS")
    console.print(f"  6. Point your landing page forms to your server URL")

    console.print(f"\n[bold green]🎉 Full stack complete![/bold green]")
    console.print(f"\n[bold]The complete 10-script pipeline:[/bold]")
    scripts = [
        ("1_geo_niche_universe.py",   "Build 2,500 geo×niche combos"),
        ("2_demand_scanner.py",       "Score demand via autosuggest"),
        ("3_serp_analyzer.py",        "Score SERP weakness"),
        ("4_opportunity_scorer.py",   "Rank all opportunities"),
        ("5_keyword_builder.py",      "Build keyword clusters for winners"),
        ("6_site_brief_generator.py", "Generate SEO build briefs"),
        ("7_partner_finder.py",       "Find monetizable partners"),
        ("8_ads_campaign_builder.py", "Build Google Ads campaigns"),
        ("9_landing_page_generator.py","Generate landing page HTML"),
        ("10_lead_router.py",         "Deploy lead routing server"),
    ]
    for script, desc in scripts:
        console.print(f"  [cyan]{script:<32}[/cyan] {desc}")


if __name__ == "__main__":
    main()
