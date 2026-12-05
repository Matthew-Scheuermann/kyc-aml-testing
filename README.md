# KYC and AML Chatbot – Testing with Generative AI

I played the Test Manager at TechSpark Solutions. The job: use GenAI to write requirements, make fake KYC and AML data, turn test scenarios into test cases, run them with Pytest, and map the results back to the requirements.

## Run it

```
pip install pytest
pytest
```

About a second later you get 37 passing tests and a fresh `rtm.md` (the traceability matrix).

## What's in the folder

| File | What it is |
|---|---|
| `requirements.csv` | 18 requirements: chatbot, NLP, KYC, AML, integration, scalability, performance |
| `kyc_customers.csv` | 12 made-up customers, including edge cases (turns 18 today, ID expires today, bad email, sanctioned name) |
| `aml_transactions.csv` | 13 made-up transactions over 7 accounts (structuring, large cash, high-risk country, a normal account) |
| `test_system.py` | 15 test cases, each tagged with the requirement it checks |
| `system.py` | A tiny stand-in for the real system so the tests have something to run against |
| `conftest.py` | Writes `rtm.md` after each run |
| `rtm.md` | The requirements traceability matrix (generated) |

## How GenAI helped

- **Requirements:** I asked for requirements one area at a time. The first drafts were vague ("respond quickly"), so I rewrote them into things you can test ("under 50 ms on average").
- **Data:** GenAI drafted the customers and transactions. I added the tricky boundary cases myself: exactly 10,000, exactly 18 today, an ID expiring today.
- **Test cases:** Each scenario ("structuring", "age eligibility") became one test case with a plain-English description.
- **Checking the checkers:** The expected answers are written by hand in the CSVs, not worked out by the code, so a test can't pass just because the code agrees with itself.

## Results

- **37 tests (15 test cases) pass.** The matrix shows 15 of 18 requirements tested and passing.
- **Not automated (3):** collecting KYC details in chat, retrying the core banking system, and 200 concurrent chats. These need the real chatbot and bank systems, so the matrix says so rather than pretending.
- **Understanding customers:** 14 of 15 sample messages classified correctly (93%, target 90%). The miss was "I'd like to become a customer", which I left in on purpose.
- **Speed:** 0.075 ms per message (limit 50 ms); 10,000 transactions analysed in 0.004 s (limit 5 s).
- **Do the tests catch bugs?** I broke the code six ways (cash `>` to `>=`, an off-by-one on age, expiry-day handling, structuring needing only 2 deposits, ignoring name order, escalating after 3 misses). The tests failed every time.

## How the work was planned

Epics, stories and points (Fibonacci). This part is an illustrative scenario for the assignment, not real team data.

| Epic | Stories (points) |
|---|---|
| Requirements and data | Measurable requirements (3), KYC data (3), AML data (3) |
| KYC tests | Rules and boundaries (5) |
| AML tests | Large cash, structuring, high-risk country (5) |
| Chatbot and NLP tests | Intents, typos, escalation (5) |
| Reporting | Auto-generated matrix (3), speed tests (2) |
| Left in backlog | Integration and load tests on the real system (5) |

GenAI suggested the first point estimates and the team adjusted them (AML data went from 3 to 5 once the boundary cases were counted). **Plan:** Sprint 1 data and requirements (9 points), Sprint 2 KYC, AML and chatbot tests (15), Sprint 3 reporting and speed (5, plus the integration story).

**What changed:** after Sprint 1 a tester left, cutting capacity. Sprint 2 was cut to KYC and chatbot tests (10 points), the AML tests moved to Sprint 3, and the integration story went to the backlog, since it needs the real system anyway. Delivered: 9, 10, then 10 points, 29 in total.

## Problems and fixes

- **Vague GenAI output:** fixed with a rule that every requirement needs a number or a clear yes/no test.
- **Date-based rules:** "is this person 18?" changes every day, so the code uses a fixed date (5 Dec 2026).
- **Things I can't test yet:** marked in the matrix instead of faked.

## Honest limits

- The "system" is about 90 lines I wrote for this assignment. The tests are the real deliverable; against a real chatbot they would find more.
- The chatbot is keyword-based. It scores 93% on 15 messages I wrote myself, and it misreads "United States" as a status question.
- Sanctions matching ignores case and word order but not spelling variations, and the watchlist is fictional.
- The data is tiny. It proves the rules work, not how many false alarms real traffic would cause.
- Always have a compliance person confirm thresholds like 10,000 and 72 hours.
