# salesforce CRM data audit pipeline


import pandas as pd
import numpy as np
import os
import logging 
from datetime import datetime


#--------------setup-------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s[%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("pipeline.log"),
        logging.StreamHandler()
              ]
)
log = logging.getLogger(__name__)

#------------paths-----------------------------
RAW_DIR = r"C:\Users\USER\Desktop\data\salesforce"
CLEAN_DIR = r"C:\Users\USER\Desktop\data\salesforce\cleaned"
os.makedirs(CLEAN_DIR, exist_ok=True)

SCHEMA = {
    "opportunities":["Owner Role", "Opportunity Owner","Account Name", "Opportunity Name",
        "Stage", "Fiscal Period", "Amount", "Expected Revenue",
        "Probability (%)", "Age", "Close Date", "Created Date",
        "Next Step", "Lead Source", "Type"],
    "contacts": ["Salutation", "First Name", "Last Name", "Title", "Account Name",
        "Mailing Street", "Mailing City", "Mailing State/Province (text only)",
        "Mailing Zip/Postal Code", "Mailing Country (text only)",
        "Phone", "Fax", "Mobile", "Email", "Account Owner"],
    "users": ["First Name", "Last Name", "Profile", "Username", "Alias",
        "Active", "Last Login"]
}

#----------valid stage values-----------------------------------


VALID_STAGES = {
    "Prospecting", "Qualification", "Needs Analysis",
    "Value Proposition", "Id. Decision Makers",
    "Proposal/Price Quote", "Negotiation/Review",
    "Closed Won", "Closed Lost"
}

def load_raw(filename: str, label: str) ->pd.DataFrame:
    path = os.path.join(RAW_DIR, filename)
    log.info(f"loading{label} from {path}")
    df = pd.read_csv(path) 
    log.info(f" {df.shape[0]} rows, {df.shape[1]} columns")
    return df

def validate_schema(df: pd.DataFrame, expected_cols: list, label: str) ->None:
    missing = [c for c in expected_cols if c not in df.columns]
    extra = [c for c in df.columns if c not in expected_cols]
    if missing:
        log.warning(f"[{label}] Missing expected columns:{ missing}")
    if extra: 
        log.info(f"[{label}] Extra columns found (will retain):{extra}")   


def audit_nulls(df: pd.DataFrame, label: str) -> pd.DataFrame:
    null_counts = df.isnull().sum()
    null_pct = (null_counts/len(df) * 100).round(2)
    audit = pd.DataFrame({"null_count": null_counts, "null_pct": null_pct})
    audit = audit[audit["null_count"]>0].sort_values("null_pct", ascending=False)
    if not audit.empty :
        log.info(f"[{label}] Null audit:\n{audit.to_string()}")
    return audit

 
def clean_opportunities(df: pd.DataFrame) -> pd.DataFrame:
    log.info("Cleaning Opportunities...")
 
    # Parse dates
    for col in ["Close Date", "Created Date"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")
 
    # Parse numeric
    for col in ["Amount", "Expected Revenue", "Probability (%)", "Age"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
 
    # Flag invalid stages
    df["stage_valid"] = df["Stage"].isin(VALID_STAGES)
    invalid_stages = df[~df["stage_valid"]]["Stage"].unique()
    if len(invalid_stages):
        log.warning(f"  Invalid stage values found: {invalid_stages}")
 
    # Flag missing Lead Source
    df["lead_source_missing"] = df["Lead Source"].isnull()
 
    # Flag amount/probability mismatch (Closed Won should be 100%)
    df["prob_amount_flag"] = (
        (df["Stage"] == "Closed Won") & (df["Probability (%)"] != 100)
    ) | (
        (df["Stage"] == "Closed Lost") & (df["Probability (%)"] != 0)
    )
 
    # Days to close (Created → Close)
    df["days_to_close"] = (df["Close Date"] - df["Created Date"]).dt.days
 
    # Fill Next Step nulls
    df["Next Step"] = df["Next Step"].fillna("Not specified")
 
    # Fill Type nulls
    df["Type"] = df["Type"].fillna("Unknown")
 
    # Deduplication check
    dupes = df.duplicated(subset=["Opportunity Name", "Account Name"])
    log.info(f"  Duplicate opportunities: {dupes.sum()}")
    df = df[~dupes].reset_index(drop=True)
 
    log.info(f"  Cleaned shape: {df.shape}")
    return df
 
 
def clean_contacts(df: pd.DataFrame) -> pd.DataFrame:
    log.info("Cleaning Contacts...")
 
    # Standardize names
    df["First Name"] = df["First Name"].str.strip().str.title()
    df["Last Name"]  = df["Last Name"].str.strip().str.title()
    df["Full Name"]  = df["First Name"] + " " + df["Last Name"]
 
    # Email validation flag
    df["email_valid"] = df["Email"].str.contains(r"^[\w\.\+\-]+@[\w\-]+\.[a-z]{2,}$",
                                                   na=False, regex=True)
    df["email_missing"] = df["Email"].isnull()
 
    # Flag missing mobile
    df["mobile_missing"] = df["Mobile"].isnull()
 
    # Standardize country
    df["Mailing Country (text only)"] = (
        df["Mailing Country (text only)"].str.strip().str.upper()
    )
 
    # Deduplication
    dupes = df.duplicated(subset=["Email"])
    log.info(f"  Duplicate contacts (by email): {dupes.sum()}")
    df = df[~dupes].reset_index(drop=True)
 
    # Fill missing Title
    df["Title"] = df["Title"].fillna("Unknown")
 
    log.info(f"  Cleaned shape: {df.shape}")
    return df
 
 
def clean_users(df: pd.DataFrame) -> pd.DataFrame:
    log.info("Cleaning Users...")
 
    # Parse last login
    df["Last Login"] = pd.to_datetime(df["Last Login"], errors="coerce")
 
    # Flag never-logged-in users
    df["never_logged_in"] = df["Last Login"].isnull()
 
    # Active flag to bool
    df["Active"] = df["Active"].astype(bool)
 
    # Flag inactive users still in org
    df["inactive_user"] = ~df["Active"]
 
    # Days since last login
    today = pd.Timestamp(datetime.today().date())
    df["days_since_login"] = (today - df["Last Login"]).dt.days
 
    log.info(f"  Cleaned shape: {df.shape}")
    return df
 
 
def save_cleaned(df: pd.DataFrame, filename: str, label: str) -> None:
    path = os.path.join(CLEAN_DIR, filename)
    df.to_csv(path, index=False)
    log.info(f"[{label}] Saved cleaned data → {path}")
 
 
def main():
    log.info("=" * 60)
    log.info("Salesforce CRM Audit Pipeline — Step 1: Ingest & Clean")
    log.info("=" * 60)
 
    # Load
    opp      = load_raw("report1773500088506.csv",  "Opportunities")
    contacts = load_raw("report1773500288324.csv",  "Contacts")
    users    = load_raw("report1773500445838.csv",  "Users")
 
    # Validate schemas
    validate_schema(opp,      SCHEMA["opportunities"], "Opportunities")
    validate_schema(contacts, SCHEMA["contacts"],      "Contacts")
    validate_schema(users,    SCHEMA["users"],         "Users")
 
    # Null audits
    audit_nulls(opp, "Opportunities")
    audit_nulls(contacts, "Contacts")
    audit_nulls(users,    "Users")
 
    # Clean
    opp_clean      = clean_opportunities(opp)
    contacts_clean = clean_contacts(contacts)
    users_clean    = clean_users(users)
 
    # Save
    save_cleaned(opp_clean,      "opportunities_clean.csv", "Opportunities")
    save_cleaned(contacts_clean, "contacts_clean.csv",      "Contacts")
    save_cleaned(users_clean,    "users_clean.csv",         "Users")
 
    log.info("Step 1 complete. Cleaned files written to data/cleaned/")
 
 
if __name__ == "__main__":
    main()
