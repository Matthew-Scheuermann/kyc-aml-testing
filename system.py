"""Tiny reference system under test: KYC checks, AML rules and a keyword chatbot.

It exists only so the Pytest suite has something real to run against.
"""
import csv
import re
from datetime import date, datetime, timedelta
from difflib import get_close_matches

TODAY = date(2026, 12, 5)            # fixed so boundary tests never depend on the real date
HIGH_RISK = {"IR", "KP", "SY", "MM"}
SANCTIONED = {("blocklistov", "viktor"), ("amara", "denylist")}   # fictional, sorted name tokens


# ---------- KYC ----------
def validate_customer(c):
    issues = set()
    name = c.get("name", "").strip()
    if not name:
        issues.add("MISSING_NAME")
    if tuple(sorted(re.findall(r"[a-z]+", name.lower()))) in SANCTIONED:
        issues.add("SANCTIONS_MATCH")
    dob = datetime.strptime(c["dob"], "%Y-%m-%d").date()
    age = TODAY.year - dob.year - ((TODAY.month, TODAY.day) < (dob.month, dob.day))
    if age < 18:
        issues.add("UNDERAGE")
    if datetime.strptime(c["id_expiry"], "%Y-%m-%d").date() < TODAY:
        issues.add("ID_EXPIRED")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", c.get("email", "")):
        issues.add("BAD_EMAIL")
    return issues


# ---------- AML ----------
def load_transactions(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["timestamp"] = datetime.fromisoformat(r["timestamp"])
        r["amount"] = float(r["amount"])
    return rows


def aml_alerts(txns):
    """Return {account: set of alert codes}."""
    by_account = {}
    for t in txns:
        by_account.setdefault(t["account"], []).append(t)
    result = {}
    for account, items in by_account.items():
        items.sort(key=lambda t: t["timestamp"])
        codes = set()
        if any(t["type"] == "cash_deposit" and t["amount"] > 10000 for t in items):
            codes.add("LARGE_CASH")
        if any(t["country"] in HIGH_RISK for t in items):
            codes.add("HIGH_RISK_COUNTRY")
        near = [t for t in items if t["type"] == "cash_deposit" and 8000 <= t["amount"] < 10000]
        for i, first in enumerate(near):
            window = [t for t in near[i:] if t["timestamp"] - first["timestamp"] <= timedelta(hours=72)]
            if len(window) >= 3 and sum(t["amount"] for t in window) > 10000:
                codes.add("STRUCTURING")
                break
        result[account] = codes
    return result


# ---------- Chatbot ----------
INTENTS = {                          # order = priority
    "human_agent": ["agent", "human", "representative", "person"],
    "report_fraud": ["fraud", "scam", "suspicious"],
    "check_status": ["status", "application"],
    "open_account": ["account", "verify", "kyc", "register"],
}


def classify_intent(text):
    words = re.findall(r"[a-z]+", text.lower())
    for intent, keywords in INTENTS.items():
        if any(get_close_matches(w, keywords, n=1, cutoff=0.8) for w in words):
            return intent
    return "unknown"


class Chat:
    def __init__(self):
        self.misses = 0

    def reply(self, text):
        intent = classify_intent(text)
        if intent == "human_agent":
            return "escalate"
        if intent == "unknown":
            self.misses += 1
            return "escalate" if self.misses >= 2 else "fallback"
        self.misses = 0
        return intent
