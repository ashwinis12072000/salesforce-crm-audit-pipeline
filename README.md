# Salesforce CRM Data Audit Pipeline

A Python-based data quality audit pipeline built on real Salesforce CRM exports — covering Opportunities, Contacts, and Users. The pipeline ingests raw reports, performs schema validation, deduplication, null-handling, and generates a structured audit report with data quality scores.

---

## Project Overview

| Item | Detail |
|---|---|
| **Domain** | CRM / Sales Operations |
| **Data Source** | Salesforce Developer Org (live exports) |
| **Objects Audited** | Opportunities, Contacts, Users |
| **Total Records** | 40 records across 3 objects |
| **Tech Stack** | Python, Pandas, NumPy |
| **Output** | Cleaned CSVs + text audit report |

---

## Key Findings (from real data)

- **$2.95M total pipeline value** identified across 16 deduplicated opportunities
- **56.25% win rate** — 9 of 16 opportunities at Closed Won stage
- **$1.13M revenue** linked to opportunities with missing Lead Source — a data gap affecting attribution analysis
- **2 duplicate opportunities** and **1 duplicate contact** detected and removed
- **3 system users** (Integration, Security, Chatter) flagged as never-logged-in — standard Salesforce service accounts
- Contact DQ score of **83.05%** driven by missing mailing address fields — flagged for CRM hygiene improvement

---

## Project Structure

```
crm_audit_pipeline/
│
├── data/
│   ├── raw/                        # Salesforce export CSVs (source)
│   │   ├── report_opportunities.csv
│   │   ├── report_contacts.csv
│   │   └── report_users.csv
│   └── cleaned/                    # Output of Step 1
│       ├── opportunities_clean.csv
│       ├── contacts_clean.csv
│       └── users_clean.csv
│
├── reports/
│   └── crm_audit_report.txt        # Final audit report (Step 2 output)
│
├── 01_ingest_and_clean.py          # Step 1: Ingest, validate, clean
├── 02_audit_analysis.py            # Step 2: Audit scoring and reporting
├── pipeline.log                    # Run log
└── README.md
```

---

## Pipeline Steps

### Step 1 — Ingest & Clean (`01_ingest_and_clean.py`)

- Loads all 3 Salesforce export CSVs
- Validates column schemas against expected Salesforce object fields
- Runs null audits on each object and logs completeness metrics
- Cleans Opportunities:
  - Parses date fields (`Close Date`, `Created Date`) to datetime
  - Flags invalid stage values against the standard Salesforce pipeline
  - Detects probability/amount mismatches (e.g., Closed Won ≠ 100%)
  - Engineers `days_to_close` feature
  - Deduplicates on `Opportunity Name + Account Name`
- Cleans Contacts:
  - Validates email format via regex
  - Flags missing email and mobile
  - Deduplicates on email address
- Cleans Users:
  - Flags never-logged-in and inactive accounts
  - Engineers `days_since_login`

### Step 2 — Audit Analysis & Reporting (`02_audit_analysis.py`)

- Computes a **Data Quality Score (0–100)** per object:
  - 60% weight on completeness, 40% on validity
- Analyses opportunity pipeline health:
  - Win rate, total vs closed-won value, average days to close
  - Stage and lead source breakdown tables
  - Stale opportunity detection (open + age > 30 days)
- Analyses contact data quality by account
- Audits user activity (never logged in, stale logins)
- Generates a full structured audit report saved to `reports/`

---

## Sample Audit Output

```
── DATA QUALITY SCORES ──────────────────────────────────────────────
  Opportunities  | Records: 16 | Completeness: 93.42% | Validity: 100.0% | Overall DQ: 96.05%
  Contacts       | Records: 19 | Completeness: 82.27% | Validity: 84.21% | Overall DQ: 83.05%
  Users          | Records: 5  | Completeness: 86.0%  | Validity: 100.0% | Overall DQ: 91.6%

── OPPORTUNITY PIPELINE HEALTH ─────────────────────────────────────
  Total Pipeline Value   : $2,955,000.00
  Closed Won Value       : $1,460,000.00
  Win Rate               : 56.25%
  Missing Lead Source    : 4 records  ($1.13M in unattributed revenue)
```

---

## How to Run

```bash
# Clone the repo
git clone https://github.com/ashwinisb200138/salesforce-crm-audit-pipeline
cd salesforce-crm-audit-pipeline

# Install dependencies
pip install pandas numpy

# Place your Salesforce export CSVs in data/raw/
# then run:
python 01_ingest_and_clean.py
python 02_audit_analysis.py

# Report appears in reports/crm_audit_report.txt
```

---

## Skills Demonstrated

- **Data Quality Assessment** — completeness scoring, validity checks, null auditing
- **ETL Pipeline Design** — modular two-stage pipeline with logging at every step
- **Salesforce CRM Knowledge** — real object schemas, standard stage values, lead source attribution
- **Python / Pandas** — date parsing, regex validation, deduplication, feature engineering
- **Business Analysis** — win rate, pipeline value, revenue attribution gap analysis

---

## Author

**Ashwini Suresh**  
B.Tech Engineering Physics, NIT Calicut (2024)  
[LinkedIn](https://linkedin.com/in/ashwini-suresh-79706223b) · [GitHub](https://github.com/ashwinisb200138)
