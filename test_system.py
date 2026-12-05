import csv
import random
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from system import Chat, aml_alerts, classify_intent, load_transactions, validate_customer

HERE = Path(__file__).parent


def kyc_rows(*cases):
    rows = list(csv.DictReader(open(HERE / "kyc_customers.csv", encoding="utf-8")))
    return [r for r in rows if r["case"] in cases]


def expected(text):
    return {x for x in text.split("|") if x}


TXNS = load_transactions(HERE / "aml_transactions.csv")
EXPECTED_ALERTS = {t["account"]: expected(t["expected_alerts"]) for t in TXNS}


def check_account(account):
    mine = [t for t in TXNS if t["account"] == account]
    assert aml_alerts(mine)[account] == EXPECTED_ALERTS[account]


# ---------- KYC test cases ----------
@pytest.mark.tc("TC-KYC-01", "REQ-KYC-01")
@pytest.mark.parametrize("row", kyc_rows("valid", "missing_name"), ids=lambda r: r["case"] + "-" + r["email"])
def test_missing_name(row):
    """Scenario: incomplete application. A blank name is rejected; complete records pass."""
    assert validate_customer(row) == expected(row["expected_issues"])


@pytest.mark.tc("TC-KYC-02", "REQ-KYC-02")
@pytest.mark.parametrize("row", kyc_rows("underage", "age_17", "age_18_today"), ids=lambda r: r["case"])
def test_age_rule(row):
    """Scenario: age eligibility. Under 18 rejected; turning 18 today accepted."""
    assert validate_customer(row) == expected(row["expected_issues"])


@pytest.mark.tc("TC-KYC-03", "REQ-KYC-03")
@pytest.mark.parametrize("row", kyc_rows("expired", "expiry_today"), ids=lambda r: r["case"])
def test_id_expiry(row):
    """Scenario: ID validity. Expired ID rejected; ID expiring today accepted."""
    assert validate_customer(row) == expected(row["expected_issues"])


@pytest.mark.tc("TC-KYC-04", "REQ-KYC-04")
@pytest.mark.parametrize("row", kyc_rows("sanctioned", "sanctioned_reordered", "valid"), ids=lambda r: r["email"])
def test_sanctions(row):
    """Scenario: sanctions screening. Watchlist names match in any order; normal names do not."""
    assert validate_customer(row) == expected(row["expected_issues"])


@pytest.mark.tc("TC-KYC-05", "REQ-KYC-05")
@pytest.mark.parametrize("row", kyc_rows("bad_email", "valid"), ids=lambda r: r["email"])
def test_email_format(row):
    """Scenario: data quality. A malformed email is rejected."""
    assert validate_customer(row) == expected(row["expected_issues"])


# ---------- AML test cases ----------
@pytest.mark.tc("TC-AML-01", "REQ-AML-01")
@pytest.mark.parametrize("account", ["A03", "A04", "A07"])
def test_large_cash(account):
    """Scenario: cash reporting. 12500 and 10000.01 flagged; exactly 10000 is not."""
    check_account(account)


@pytest.mark.tc("TC-AML-02", "REQ-AML-02")
@pytest.mark.parametrize("account", ["A01", "A02"])
def test_structuring(account):
    """Scenario: structuring. Three near-limit deposits in 72h flagged; only two is not."""
    check_account(account)


@pytest.mark.tc("TC-AML-03", "REQ-AML-03")
def test_high_risk_country():
    """Scenario: jurisdiction risk. A wire to a high-risk country is flagged."""
    check_account("A05")


@pytest.mark.tc("TC-AML-04", "REQ-AML-04")
def test_clean_account():
    """Scenario: normal customer. Everyday activity raises no alerts."""
    check_account("A06")


# ---------- Chatbot / NLP test cases ----------
UTTERANCES = [
    ("I want to open an account", "open_account"), ("Please verify my identity", "open_account"),
    ("Start KYC", "open_account"), ("What is my application status?", "check_status"),
    ("Where is my application?", "check_status"), ("I think this is a scam", "report_fraud"),
    ("Report fraud please", "report_fraud"), ("Suspicious charge on my card", "report_fraud"),
    ("I want to talk to a human", "human_agent"), ("Connect me to an agent", "human_agent"),
    ("Can I speak to a person?", "human_agent"), ("What's the weather like?", "unknown"),
    ("Tell me a joke", "unknown"), ("asdfghjkl", "unknown"), ("I'd like to become a customer", "open_account"),
]


@pytest.mark.tc("TC-NLP-01", "REQ-NLP-01")
def test_intent_accuracy():
    """Scenario: understanding customers. At least 90% of labelled messages get the right intent."""
    right = sum(classify_intent(text) == label for text, label in UTTERANCES)
    print(f"intent accuracy: {right}/{len(UTTERANCES)}")
    assert right / len(UTTERANCES) >= 0.90


@pytest.mark.tc("TC-NLP-02", "REQ-NLP-02")
@pytest.mark.parametrize("text,intent", [("OPEN AN ACCOUNT!!!", "open_account"), ("verfy my identity", "open_account"),
                                         ("whats my aplication status", "check_status"), ("  report   fraud  ", "report_fraud")])
def test_typos_and_case(text, intent):
    """Scenario: messy typing. Typos, capitals and extra spaces still give the right intent."""
    assert classify_intent(text) == intent


@pytest.mark.tc("TC-NLP-03", "REQ-NLP-03")
@pytest.mark.parametrize("text", ["What's the weather like?", "asdfghjkl", "", "   "])
def test_out_of_scope(text):
    """Scenario: off-topic input. Unrelated or empty messages give 'unknown'."""
    assert classify_intent(text) == "unknown"


@pytest.mark.tc("TC-CHAT-01", "REQ-CHAT-01")
def test_escalation():
    """Scenario: customer is stuck. Asking for a human, or 2 misses in a row, escalates."""
    assert Chat().reply("I want a human") == "escalate"
    c = Chat()
    assert c.reply("blah") == "fallback" and c.reply("blah") == "escalate"
    c = Chat()
    c.reply("blah")
    c.reply("open an account")           # a recognised message resets the counter
    assert c.reply("blah") == "fallback"


# ---------- Performance test cases ----------
@pytest.mark.tc("TC-PERF-01", "REQ-PERF-01")
def test_classification_speed():
    """Scenario: responsiveness. 1000 messages classified in under 50 ms each on average."""
    start = time.perf_counter()
    for _ in range(1000):
        classify_intent("verfy my identity please")
    assert (time.perf_counter() - start) / 1000 < 0.05


@pytest.mark.tc("TC-PERF-02", "REQ-PERF-02")
def test_aml_batch_speed():
    """Scenario: nightly batch. 10000 low-value transactions analysed in under 5 seconds, no alerts."""
    rng = random.Random(1)
    base = datetime(2026, 11, 1)
    txns = [{"account": f"P{i % 500}", "timestamp": base + timedelta(minutes=rng.randint(0, 40000)),
             "type": "card_payment", "amount": float(rng.randint(10, 2000)), "country": "US"} for i in range(10000)]
    start = time.perf_counter()
    alerts = aml_alerts(txns)
    assert time.perf_counter() - start < 5
    assert all(not codes for codes in alerts.values())
