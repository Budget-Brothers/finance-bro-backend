"""Runs through the main API flow against a running server and prints what comes back.

Start the server first, then:  .venv/bin/python scripts/walkthrough.py
To test the deployed server:   SERVER_URL=https://your-app.onrender.com .venv/bin/python scripts/walkthrough.py
"""

import json
import os
import time
import webbrowser
from datetime import date, timedelta

import httpx

SERVER_URL = os.environ.get("SERVER_URL", "http://localhost:8000")
client = httpx.Client(base_url=SERVER_URL, timeout=90)  # a sleeping free server can take ~1 min to wake up


def show(step, response):
    print(f"\n=== {step} ===")
    print(f"{response.request.method} {response.request.url.path} -> {response.status_code}")
    if response.content:
        print(json.dumps(response.json(), indent=2))
    input("\n(press Enter to continue)")


# 1. make a user (the extension does this once on install)
resp = client.post("/v1/users")
show("Create user", resp)
client.headers["Authorization"] = f"Bearer {resp.json()['api_token']}"

# 2. $250/week and $900/month budgets (nudges use the weekly one when both are set)
show("Set budget", client.put("/v1/settings", json={"weekly_budget_cents": 25000, "monthly_budget_cents": 90000}))

# 3. gmail, optional (needs the google keys in .env)
if input("\nConnect Gmail? [y/N] ").strip().lower() == "y":
    connect = client.get("/v1/gmail/connect")
    if connect.status_code != 200:
        show("Connect Gmail (didn't work)", connect)
    else:
        webbrowser.open(connect.json()["auth_url"])
        print("Finish signing in on the browser tab that just opened...")
        while not client.get("/v1/gmail/status").json()["connected"]:
            time.sleep(2)
        print("Connected. Importing receipts (this can take a minute)...")
        status = client.get("/v1/gmail/status").json()
        while not status["last_synced_at"] and not status["last_error"]:
            time.sleep(3)
            status = client.get("/v1/gmail/status").json()
        show("Gmail status", client.get("/v1/gmail/status"))

        # the purchases that came from gmail receipts, to show the import worked
        purchases = client.get("/v1/purchases", params={"limit": 20}).json()
        from_gmail = [p for p in purchases if p["source"] == "gmail"]
        print(f"\n=== Amazon purchases found in Gmail ({len(from_gmail)}) ===")
        for p in from_gmail:
            items = ", ".join(item["name"] for item in p["items"]) or "(no item names)"
            print(f"{p['purchased_on']}  ${p['total_cents'] / 100:,.2f}  {items}")
        if not from_gmail:
            print("None found. Check last_error above, or there may be no Amazon order emails from the last 60 days.")
        input("\n(press Enter to continue)")

# 4. headphones bought 20 days ago, so step 8 has something to match
twenty_days_ago = (date.today() - timedelta(days=20)).isoformat()
show("Add purchase", client.post("/v1/purchases", json={
    "merchant": "Amazon",
    "total_cents": 22999,
    "purchased_on": twenty_days_ago,
    "items": [{"name": "Sony WH-1000XM5 Wireless Headphones", "unit_price_cents": 22999}],
}))

# 5. a couple of small purchases so the chart isn't empty
two_days_ago = (date.today() - timedelta(days=2)).isoformat()
client.post("/v1/purchases", json={"merchant": "Chipotle", "total_cents": 1450, "purchased_on": two_days_ago,
                                       "category": "food"})
client.post("/v1/purchases", json={"merchant": "Target", "total_cents": 3200, "purchased_on": two_days_ago,
                                       "category": "home"})

# 6. budget so far this week
show("Budget summary", client.get("/v1/budget/summary"))

# 7. daily spending for the chart
show("Daily spending", client.get("/v1/spending/daily", params={"days": 7}))

# 8. look at almost the same headphones on a product page. should flag the repeat
show("Product page pop-up", client.post("/v1/nudges/product", json={
    "site": "www.amazon.com",
    "product_name": "Sony WH-1000XM4 Wireless Headphones",
    "price_cents": 19999,
}))

# 9. go to checkout with them
nudge = client.post("/v1/nudges", json={
    "stage": "checkout",
    "site": "www.amazon.com",
    "cart_total_cents": 19999,
    "cart_items": [{"name": "Sony WH-1000XM4 Wireless Headphones", "price_cents": 19999}],
})
show("Checkout nudge", nudge)

# 10. they hit "You're right, I don't want this"
nudge_id = nudge.json()["nudge_id"]
show("Declined", client.post(f"/v1/nudges/{nudge_id}/outcome", json={"outcome": "declined"}))

# 11. they reply to the nudge. the extension sends every message after the nudge, oldest first
messages = [{"role": "user", "content": "But they're on sale, should I just get them?"}]
reply = client.post(f"/v1/nudges/{nudge_id}/chat", json={"messages": messages})
show("Chat about the nudge", reply)

# keep chatting if you want. an empty line moves on
while reply.status_code == 200:
    text = input("\nYou (Enter to stop): ").strip()
    if not text:
        break
    messages.append({"role": "assistant", "content": reply.json()["reply"]})
    messages.append({"role": "user", "content": text})
    reply = client.post(f"/v1/nudges/{nudge_id}/chat", json={"messages": messages})
    print("Finance Bro:", reply.json().get("reply") if reply.status_code == 200 else reply.text)

# 12. nudge history
show("Past nudges", client.get("/v1/nudges"))

# 13. how much the nudges saved
show("Nudge summary", client.get("/v1/nudges/summary"))

# 14. weekly check-in
show("Weekly check-in", client.get("/v1/checkins/weekly"))

# 15. clean up the test user (deletes their data too)
show("Delete user", client.delete("/v1/users/me"))
