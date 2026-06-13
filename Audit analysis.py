# audit analysis 

 
import pandas as pd
import numpy as np
import os
import logging
from datetime import datetime
 
# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("pipeline.log", mode="a"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)
 
CLEAN_DIR   = r"C:\Users\USER\Desktop\data\salesforce\cleaned"
REPORTS_DIR = r"C:\Users\USER\Desktop\data\salesforce\reports"
os.makedirs(REPORTS_DIR, exist_ok=True)
 
 
def load_clean(filename: str, label: str) -> pd.DataFrame:
    path = os.path.join(CLEAN_DIR, filename)
    log.info(f"Loading cleaned {label} from {path}")
    df = pd.read_csv(path, parse_dates=["Close Date", "Created Date"] if "Close" in filename else None)
    return df
 
 
# ── Data Quality Score ─────────────────────────────────────────────────────────
def data_quality_score(df: pd.DataFrame, label: str) -> dict:
    """Score data quality 0-100 based on completeness and validity flags."""
    total_cells   = df.shape[0] * df.shape[1]
    null_cells    = df.isnull().sum().sum()
    completeness  = round((1 - null_cells / total_cells) * 100, 2)
 
    # Validity checks per object
    validity = 100.0
    if label == "Opportunities":
        invalid = df["stage_valid"].value_counts().get(False, 0)
        validity = round((1 - invalid / len(df)) * 100, 2)
    elif label == "Contacts":
        invalid_email = df["email_valid"].value_counts().get(False, 0)
        validity = round((1 - invalid_email / len(df)) * 100, 2)
 
    overall = round((completeness * 0.6 + validity * 0.4), 2)
    result = {
        "object": label,
        "total_records": len(df),
        "completeness_pct": completeness,
        "validity_pct": validity,
        "overall_dq_score": overall
    }
    log.info(f"[DQ Score] {label}: {result}")
    return result
 
 
# ── Opportunity Pipeline Analysis ──────────────────────────────────────────────
def analyse_pipeline(opp: pd.DataFrame) -> dict:
    log.info("Analysing opportunity pipeline...")
 
    stage_summary = (
        opp.groupby("Stage")
           .agg(count=("Opportunity Name", "count"),
                total_amount=("Amount", "sum"),
                avg_probability=("Probability (%)", "mean"))
           .reset_index()
           .sort_values("total_amount", ascending=False)
    )
 
    lead_source_summary = (
        opp.groupby("Lead Source", dropna=False)
           .agg(count=("Opportunity Name", "count"),
                total_amount=("Amount", "sum"))
           .reset_index()
           .sort_values("total_amount", ascending=False)
    )
 
    win_rate = round(
        len(opp[opp["Stage"] == "Closed Won"]) / len(opp) * 100, 2
    )
 
    total_pipeline_value    = opp["Amount"].sum()
    closed_won_value        = opp[opp["Stage"] == "Closed Won"]["Amount"].sum()
    avg_days_to_close       = opp["days_to_close"].mean()
 
    # Stale opportunities: age > 30 days and not closed
    open_opp = opp[~opp["Stage"].isin(["Closed Won", "Closed Lost"])]
    stale    = open_opp[open_opp["Age"] > 30]
 
    results = {
        "win_rate_pct":           win_rate,
        "total_pipeline_value":   round(total_pipeline_value, 2),
        "closed_won_value":       round(closed_won_value, 2),
        "avg_days_to_close":      round(avg_days_to_close, 1),
        "stale_opportunities":    len(stale),
        "missing_lead_source":    int(opp["lead_source_missing"].sum()),
        "prob_amount_flags":      int(opp["prob_amount_flag"].sum()),
        "stage_summary":          stage_summary,
        "lead_source_summary":    lead_source_summary,
        "stale_detail":           stale[["Opportunity Name", "Account Name", "Stage", "Age", "Amount"]]
    }
    return results
 
 
# ── Contact Quality Analysis ───────────────────────────────────────────────────
def analyse_contacts(contacts: pd.DataFrame) -> dict:
    log.info("Analysing contact data quality...")
 
    missing_email  = int(contacts["email_missing"].sum())
    invalid_email  = int((~contacts["email_valid"] & ~contacts["email_missing"]).sum())
    missing_mobile = int(contacts["mobile_missing"].sum())
 
    by_account = (
        contacts.groupby("Account Name")
                .agg(contact_count=("Full Name", "count"),
                     missing_email=("email_missing", "sum"))
                .reset_index()
                .sort_values("contact_count", ascending=False)
    )
 
    return {
        "total_contacts":    len(contacts),
        "missing_email":     missing_email,
        "invalid_email":     invalid_email,
        "missing_mobile":    missing_mobile,
        "contacts_by_account": by_account
    }
 
 
# ── User Audit ─────────────────────────────────────────────────────────────────
def analyse_users(users: pd.DataFrame) -> dict:
    log.info("Analysing user activity...")
 
    never_logged_in  = users[users["never_logged_in"]]
    inactive_users   = users[users["inactive_user"]]
    stale_users      = users[users["days_since_login"] > 90]
 
    return {
        "total_users":          len(users),
        "active_users":         int(users["Active"].sum()),
        "never_logged_in":      len(never_logged_in),
        "inactive_users":       len(inactive_users),
        "stale_users_90d":      len(stale_users),
        "never_logged_in_detail": never_logged_in[["First Name", "Last Name", "Profile", "Active"]],
        "stale_user_detail":      stale_users[["First Name", "Last Name", "Profile", "days_since_login"]]
    }
 
 
# ── Generate Audit Report ──────────────────────────────────────────────────────
def generate_report(dq_scores, pipeline, contact_audit, user_audit) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = []
 
    lines.append("=" * 70)
    lines.append("  SALESFORCE CRM DATA AUDIT REPORT")
    lines.append(f"  Generated: {now}")
    lines.append("=" * 70)
 
    # Data Quality Scores
    lines.append("\n── DATA QUALITY SCORES ──────────────────────────────────────────────")
    for score in dq_scores:
        lines.append(
            f"  {score['object']:<18} | Records: {score['total_records']:<4} | "
            f"Completeness: {score['completeness_pct']}% | "
            f"Validity: {score['validity_pct']}% | "
            f"Overall DQ: {score['overall_dq_score']}%"
        )
 
    # Pipeline Health
    lines.append("\n── OPPORTUNITY PIPELINE HEALTH ─────────────────────────────────────")
    lines.append(f"  Total Pipeline Value   : ${pipeline['total_pipeline_value']:,.2f}")
    lines.append(f"  Closed Won Value       : ${pipeline['closed_won_value']:,.2f}")
    lines.append(f"  Win Rate               : {pipeline['win_rate_pct']}%")
    lines.append(f"  Avg Days to Close      : {pipeline['avg_days_to_close']} days")
    lines.append(f"  Stale Opportunities    : {pipeline['stale_opportunities']} (Age > 30d, still open)")
    lines.append(f"  Missing Lead Source    : {pipeline['missing_lead_source']} records")
    lines.append(f"  Prob/Amount Mismatches : {pipeline['prob_amount_flags']} records")
 
    lines.append("\n  Stage Breakdown:")
    lines.append(pipeline['stage_summary'].to_string(index=False))
 
    lines.append("\n  Lead Source Breakdown:")
    lines.append(pipeline['lead_source_summary'].to_string(index=False))
 
    if not pipeline['stale_detail'].empty:
        lines.append("\n  Stale Opportunity Detail:")
        lines.append(pipeline['stale_detail'].to_string(index=False))
 
    # Contact Quality
    lines.append("\n── CONTACT DATA QUALITY ────────────────────────────────────────────")
    lines.append(f"  Total Contacts         : {contact_audit['total_contacts']}")
    lines.append(f"  Missing Email          : {contact_audit['missing_email']}")
    lines.append(f"  Invalid Email Format   : {contact_audit['invalid_email']}")
    lines.append(f"  Missing Mobile         : {contact_audit['missing_mobile']}")
    lines.append("\n  Contacts by Account:")
    lines.append(contact_audit['contacts_by_account'].to_string(index=False))
 
    # User Audit
    lines.append("\n── USER ACTIVITY AUDIT ─────────────────────────────────────────────")
    lines.append(f"  Total Users            : {user_audit['total_users']}")
    lines.append(f"  Active Users           : {user_audit['active_users']}")
    lines.append(f"  Never Logged In        : {user_audit['never_logged_in']}")
    lines.append(f"  Inactive Users         : {user_audit['inactive_users']}")
    lines.append(f"  Stale (>90d no login)  : {user_audit['stale_users_90d']}")
 
    if not user_audit['never_logged_in_detail'].empty:
        lines.append("\n  Never Logged In Detail:")
        lines.append(user_audit['never_logged_in_detail'].to_string(index=False))
 
    lines.append("\n" + "=" * 70)
    lines.append("  END OF REPORT")
    lines.append("=" * 70)
 
    report_text = "\n".join(lines)
 
    # Save to file
    report_path = os.path.join(REPORTS_DIR, "crm_audit_report.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)
 
    print("\n" + report_text)
    log.info(f"Audit report saved → {report_path}")
 
 
def main():
    log.info("=" * 60)
    log.info("Salesforce CRM Audit Pipeline — Step 2: Analysis & Reporting")
    log.info("=" * 60)

    # Load cleaned data
    opp      = pd.read_csv(os.path.join(CLEAN_DIR, "opportunities_clean.csv"))
    contacts = pd.read_csv(os.path.join(CLEAN_DIR, "contacts_clean.csv"))
    users    = pd.read_csv(os.path.join(CLEAN_DIR, "users_clean.csv"))

    # Data quality scoring
    dq_scores = [
        data_quality_score(opp,      "Opportunities"),
        data_quality_score(contacts, "Contacts"),
        data_quality_score(users,    "Users"),
    ]
 
    # Analyses
    pipeline      = analyse_pipeline(opp)
    contact_audit = analyse_contacts(contacts)
    user_audit    = analyse_users(users)
 
    # Generate report
    generate_report(dq_scores, pipeline, contact_audit, user_audit)
 
    log.info("Step 2 complete.")
 
 
if __name__ == "__main__":
    main()
 