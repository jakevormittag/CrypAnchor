"""Landed cost reconciliation demo for CrypAnchor (test data only).

Use case: an AI agent at an import wholesale distributor checks the charges
for one ocean container against contract rates, accepts charges within a 5%
tolerance, and disputes charges above it. Vendors submit invoices and
responses; a cost analyst approves disputed charges.

Two layers, as in the white paper design:
  * OFF-CHAIN: the invoices themselves (amounts, rates) stay in each
    company's own systems. Here they are a simple Python dict.
  * DECISION LOG: each decision record holds only IDs, the invoice
    fingerprint (SHA-256), the action, the result, the rule, who acted and
    when. No dollar amounts. CrypAnchor combines all records into one run
    root, the single code the ledger members would hold.

Steps: build the log, verify it (passes), change one decision afterwards
(fails), and change one off-chain invoice amount (fingerprint mismatch).
All names, numbers and IDs are made up.
"""
import copy
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from crypanchor import AccountabilityBlackbox, verify  # noqa: E402

CONTAINER = "TEST1234567"
PO = "PO-1001"
TOLERANCE = 0.05
RULE = "Freight tolerance 5% v1"
AGENT = "LC-AGENT-01"
ANALYST = "ANALYST-01"

# --- Off-chain documents (stay in each company's own system) -------------
CONTRACT = {  # agreed amount per charge type, held in the importer's ERP
    "Product (commercial invoice)": 48000.00,
    "Ocean freight": 2400.00,
    "Duty and brokerage": 3150.00,
    "Port trucking": 650.00,
    "Chassis fee": 120.00,
}
INVOICES = {
    "SUP-5001": {"vendor": "Demo Supplier Ltd.", "charge": "Product (commercial invoice)", "amount": 48000.00},
    "FWD-1042": {"vendor": "Demo Freight Co.", "charge": "Ocean freight", "amount": 3000.00},
    "BRK-2210": {"vendor": "Demo Customs Brokers", "charge": "Duty and brokerage", "amount": 3200.00},
    "TRK-3307": {"vendor": "Demo Drayage", "charge": "Port trucking", "amount": 650.00},
    "TRK-3308": {"vendor": "Demo Drayage", "charge": "Chassis fee", "amount": 120.00},
}
CORRECTED = {"FWD-1042-R1": {"vendor": "Demo Freight Co.", "charge": "Ocean freight", "amount": 2400.00}}


def fingerprint(doc):
    """SHA-256 of the invoice document (the only part that is shared)."""
    return hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()


def check(invoice_id, doc):
    """Agent's 5% rule: within tolerance -> ACCEPTED, otherwise DISPUTED."""
    agreed = CONTRACT[doc["charge"]]
    within = abs(doc["amount"] - agreed) <= TOLERANCE * agreed
    return ("ACCEPTED", "within tolerance") if within else ("DISPUTED", "rate above contract")


# --- Build the decision log ----------------------------------------------
bb = AccountabilityBlackbox(commit_every=0, run_id=f"{CONTAINER}-demo")
t = 0
clock = ["2026-03-02 09:00", "2026-03-02 09:05", "2026-03-02 09:20", "2026-03-02 09:21",
         "2026-03-02 10:10", "2026-03-02 10:11", "2026-03-02 11:30", "2026-03-02 11:31",
         "2026-03-02 11:40", "2026-03-02 11:41", "2026-03-04 14:00", "2026-03-04 14:02",
         "2026-03-04 16:45"]


def log(actor, action, invoice_id, doc, result="", approver=""):
    global t
    bb.record(t, actor,
              {"container": CONTAINER, "po": PO, "invoice_id": invoice_id,
               "charge": doc["charge"], "invoice_fingerprint": fingerprint(doc)},
              action,
              {"rule": RULE if actor == AGENT or approver else "", "result": result,
               "approver": approver, "time": clock[t]})
    t += 1


for inv_id, doc in INVOICES.items():
    log(doc["vendor"], "SUBMITTED", inv_id, doc)
    action, result = check(inv_id, doc)
    log(AGENT, action, inv_id, doc, result)

# Dispute chain for the ocean freight invoice
fix_id, fix_doc = next(iter(CORRECTED.items()))
log(fix_doc["vendor"], "RESPONDED", fix_id, fix_doc, "corrected invoice")
log(AGENT, "ROUTED_FOR_APPROVAL", fix_id, fix_doc, "within tolerance, was disputed")
log(ANALYST, "APPROVED", fix_id, fix_doc, "final amount approved", approver=ANALYST)

run_root = bb.finalize(t - 1)
records = bb.records

# --- Show the log -------------------------------------------------------
print(f"Container {CONTAINER}: {len(records)} decision records, {len(bb.anchors)} batch")
print(f"{'#':>2}  {'Actor':<21}{'Action':<21}{'Invoice':<13}{'Charge':<29}{'Fingerprint':<13}Result")
for r in records:
    s, c = r["state_summary"], r["context"]
    print(f"{r['t']:>2}  {r['agent_id']:<21}{r['intent']:<21}{s['invoice_id']:<13}"
          f"{s['charge']:<29}{s['invoice_fingerprint'][:10]}…  {c['result']}")
print(f"\nRun root (the code held by ledger members): {run_root.hex()}")
print("No amounts or contract rates are in the log; they stay off-chain.\n")

# --- Test 1: honest log ---------------------------------------------------
print("TEST 1  Honest log verified against run root     :",
      verify(records, bb.anchors, run_root).reason.upper())

# --- Test 2: cover-up, the dispute is changed to ACCEPTED afterwards ------
tampered = copy.deepcopy(records)
for r in tampered:
    if r["state_summary"]["invoice_id"] == "FWD-1042" and r["intent"] == "DISPUTED":
        r["intent"], r["context"]["result"] = "ACCEPTED", "within tolerance"
res = verify(tampered, bb.anchors, run_root)
print("TEST 2  Dispute on FWD-1042 changed to ACCEPTED  :", "FAILED -", res.reason)

# --- Test 3: off-chain invoice amount edited afterwards ------------------
edited = dict(INVOICES["FWD-1042"], amount=2400.00)
logged = next(r["state_summary"]["invoice_fingerprint"] for r in records
              if r["state_summary"]["invoice_id"] == "FWD-1042")
match = fingerprint(edited) == logged
print("TEST 3  Off-chain FWD-1042 amount edited to $2,400:",
      "OK" if match else "FAILED - invoice fingerprint does not match the log")
