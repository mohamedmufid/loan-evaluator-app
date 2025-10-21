
import streamlit as st
import pandas as pd
import zipfile
import io
from pathlib import Path

st.set_page_config(page_title="Loan Decision Evaluator", page_icon="💳", layout="centered")

st.title("💳 Loan Decision Evaluator")
st.write("Upload a **ZIP** of Excel files or one/more **.xlsx** files. The app calculates approve/reject based on credit score, income stability, and repayment history.")

# ---- Scoring helpers ----
def score_credit(cs: int) -> int:
    try:
        cs = int(cs)
    except Exception:
        return 0
    if cs >= 720: return 2
    if 660 <= cs < 720: return 1
    return 0

def score_income(stability: str) -> int:
    mapping = {"stable": 2, "moderate": 1, "unstable": 0}
    return mapping.get(str(stability).strip().lower(), 0)

def score_repayment(history: str) -> int:
    mapping = {"good": 2, "average": 1, "poor": 0}
    return mapping.get(str(history).strip().lower(), 0)

REQUIRED_COLS = ["ApplicationID","ApplicantName","CreditScore","IncomeStability","RepaymentHistory"]

def evaluate_df(df: pd.DataFrame) -> pd.DataFrame:
    # Ensure required columns are present
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    out = df.copy()
    out["CreditScore_pts"] = out["CreditScore"].apply(score_credit)
    out["IncomeStability_pts"] = out["IncomeStability"].apply(score_income)
    out["RepaymentHistory_pts"] = out["RepaymentHistory"].apply(score_repayment)
    out["TotalPoints"] = out["CreditScore_pts"] + out["IncomeStability_pts"] + out["RepaymentHistory_pts"]
    out["Decision"] = out["TotalPoints"].apply(lambda p: "APPROVE" if p >= 4 else "REJECT")
    return out[["ApplicationID","ApplicantName","CreditScore","IncomeStability","RepaymentHistory",
                "CreditScore_pts","IncomeStability_pts","RepaymentHistory_pts","TotalPoints","Decision"]]

def read_excels_from_zip(zip_bytes: bytes):
    results = []
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        # iterate over files that end with .xlsx
        excel_names = [n for n in zf.namelist() if n.lower().endswith(".xlsx")]
        if not excel_names:
            raise ValueError("No .xlsx files found inside the ZIP.")
        for name in excel_names:
            with zf.open(name) as f:
                df = pd.read_excel(f)
            res = evaluate_df(df)
            res.insert(0, "SourceFile", Path(name).name)
            results.append(res)
    return pd.concat(results, ignore_index=True)

def read_excels_from_uploads(files):
    results = []
    for f in files:
        df = pd.read_excel(f)
        res = evaluate_df(df)
        res.insert(0, "SourceFile", f.name)
        results.append(res)
    return pd.concat(results, ignore_index=True)

st.subheader("Upload Files")
uploaded_zip = st.file_uploader("Upload a ZIP (containing .xlsx files)", type=["zip"], accept_multiple_files=False)
uploaded_excels = st.file_uploader("Or upload one or more Excel files", type=["xlsx"], accept_multiple_files=True)

if st.button("Evaluate"):

    if uploaded_zip is None and not uploaded_excels:
        st.warning("Please upload a ZIP or at least one Excel file.")
    else:
        try:
            if uploaded_zip is not None:
                results = read_excels_from_zip(uploaded_zip.read())
            else:
                results = read_excels_from_uploads(uploaded_excels)

            st.success("Evaluation complete.")
            st.dataframe(results)

            # Prepare downloadable Excel
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
                results.to_excel(writer, index=False, sheet_name="Decisions")
            output.seek(0)
            st.download_button(
                label="Download Summary Excel",
                data=output,
                file_name="loan_decisions_summary.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        except Exception as e:
            st.error(f"Error: {e}")

st.markdown("---")
st.caption("Expected columns in each Excel file: ApplicationID, ApplicantName, CreditScore, IncomeStability, RepaymentHistory.")
