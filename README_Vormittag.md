# Landed Cost Reconciliation Demo (Jake Vormittag)

**Use case:** An AI agent at an import wholesale distributor checks the freight, duty, brokerage and trucking charges on an ocean container against contract rates, accepts charges within a 5% tolerance, and disputes charges above it, while vendors submit invoices and a cost analyst approves disputed charges.

**What the file does:** `examples/landed_cost_demo.py` logs each decision with only IDs, invoice fingerprints, actions and results (no dollar amounts), combines them into one run root with CrypAnchor, and shows that verification passes on the honest log but fails when a dispute is changed to "accepted" or an invoice amount is edited afterwards. All data is made up for testing.

**How to run:** With Python 3.9 or newer, run `python examples/landed_cost_demo.py` from the repository's main folder; no extra packages are needed.

Adapted from CrypAnchor by tangur: https://github.com/tangur/CrypAnchor
