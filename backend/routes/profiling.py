"""
KSP — Offender Profiling Routes
Risk scoring, behavioral analysis, repeat offender detection
"""

from fastapi import APIRouter, Query, Depends
from typing import Optional
from backend.db.database import query_db, execute_db
from backend.auth_utils import get_current_user, RoleChecker
import sqlite3
import pandas as pd
import numpy as np
import os

router = APIRouter(prefix="/api/profiling", tags=["Profiling"])
allowed_roles = RoleChecker(["investigator", "analyst", "supervisor", "admin"])

# Global XGBoost model state
_xgb_model = None
_xgb_enabled = False

def train_xgb_model():
    global _xgb_model, _xgb_enabled
    try:
        import xgboost as xgb
        # Load from database
        db_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        db_path = os.path.join(db_dir, "data", "crime.db")
        conn = sqlite3.connect(db_path)
        df = pd.read_sql_query("SELECT age, gender, prior_cases, gang_affiliated, socio_economic_status, education FROM accused", conn)
        conn.close()

        if len(df) < 5:
            print("⚠️ Not enough accused records to train XGBoost.")
            return

        # Preprocessing
        df['age'] = pd.to_numeric(df['age'], errors='coerce').fillna(32)
        df['gender_code'] = df['gender'].apply(lambda x: 1 if str(x).lower() == 'male' else 0)
        df['prior_cases'] = pd.to_numeric(df['prior_cases'], errors='coerce').fillna(0)
        df['gang_code'] = df['gang_affiliated'].apply(lambda x: 1 if str(x).lower() in ('true', '1') or bool(x) else 0)
        
        ses_map = {'bpl': 0, 'lower class': 0, 'lower middle class': 1, 'middle class': 2, 'upper middle class': 3, 'rich': 4}
        df['ses_code'] = df['socio_economic_status'].apply(lambda x: ses_map.get(str(x).lower(), 1))
        
        edu_map = {'illiterate': 0, 'primary education': 1, 'high school': 2, 'graduation': 3, 'post graduate': 4}
        df['edu_code'] = df['education'].apply(lambda x: edu_map.get(str(x).lower(), 2))

        # Target: Recidivism risk (1 if prior_cases >= 3 else 0)
        y = (df['prior_cases'] >= 3).astype(int)
        
        # Features
        X = df[['age', 'gender_code', 'prior_cases', 'gang_code', 'ses_code', 'edu_code']]

        # Train model
        model = xgb.XGBClassifier(
            max_depth=3,
            n_estimators=50,
            learning_rate=0.1,
            random_state=42
        )
        model.fit(X, y)
        
        _xgb_model = model
        _xgb_enabled = True
        print("🚀 Successfully trained XGBoost offender risk scoring model!")
    except Exception as e:
        print(f"⚠️ Failed to train XGBoost: {e}. Falling back to rule-based scoring.")

# Trigger initial training
train_xgb_model()


def compute_risk_score(accused: dict) -> dict:
    """Compute risk score 0–100 using XGBoost with rule-based fallback"""
    factors = []
    prior = int(accused.get("prior_cases", 0))
    gang = bool(accused.get("gang_affiliated", False) or str(accused.get("gang_affiliated", "")).lower() in ("true", "1") or accused.get("gang_name", ""))
    age = int(accused.get("age", 30))
    gender = accused.get("gender", "Male")
    ses = accused.get("socio_economic_status", "Middle Class")
    edu = accused.get("education", "High School")
    severity = accused.get("severity", "Low")
    case_count = int(accused.get("case_count", 1))

    # Add explanations for factors
    if prior > 0:
        factors.append(f"{prior} prior recorded cases")
    if gang:
        factors.append(f"Gang member: {accused.get('gang_name', 'Unknown')}")
    if 18 <= age <= 30:
        factors.append("Peak recidivism age group (18–30)")
    if case_count > 1:
        factors.append(f"Active in {case_count} recorded incidents")

    score = 0
    if _xgb_enabled and _xgb_model is not None:
        try:
            # Preprocess features
            gender_code = 1 if str(gender).lower() == 'male' else 0
            gang_code = 1 if gang else 0
            
            ses_map = {'bpl': 0, 'lower class': 0, 'lower middle class': 1, 'middle class': 2, 'upper middle class': 3, 'rich': 4}
            ses_code = ses_map.get(str(ses).lower(), 1)
            
            edu_map = {'illiterate': 0, 'primary education': 1, 'high school': 2, 'graduation': 3, 'post graduate': 4}
            edu_code = edu_map.get(str(edu).lower(), 2)

            feature_dict = {
                'age': [float(age)],
                'gender_code': [float(gender_code)],
                'prior_cases': [float(prior)],
                'gang_code': [float(gang_code)],
                'ses_code': [float(ses_code)],
                'edu_code': [float(edu_code)]
            }
            X = pd.DataFrame(feature_dict)
            
            # Predict recidivism probability
            prob = float(_xgb_model.predict_proba(X)[0][1])
            
            # Severity factor (20% of score)
            severity_scores = {"Critical": 20, "High": 15, "Medium": 8, "Low": 3}
            sev_score = severity_scores.get(severity, 5)
            
            # Combine
            score = int(prob * 80 + sev_score)
            factors.append("Recidivism probability computed via XGBoost model")
        except Exception as e:
            print(f"XGBoost scoring error: {e}")

    # Heuristic fallback if XGBoost fails or is disabled
    if not _xgb_enabled or score == 0:
        # Recidivism (40 pts)
        score += min(40, prior * 7)
        # Gang affiliation (25 pts)
        if gang:
            score += 25
        # Crime severity (20 pts)
        severity_scores = {"Critical": 20, "High": 15, "Medium": 8, "Low": 3}
        score += severity_scores.get(severity, 5)
        # Age factor (10 pts)
        if 18 <= age <= 30:
            score += 10
        # Multiple locations (5 pts)
        if case_count > 1:
            score += 5
        factors.append("Heuristic scoring applied")

    score = min(100, max(0, score))

    # Risk category
    if score >= 75:
        category = "Critical Risk"
        color = "#ef4444"
    elif score >= 50:
        category = "High Risk"
        color = "#f97316"
    elif score >= 25:
        category = "Medium Risk"
        color = "#eab308"
    else:
        category = "Low Risk"
        color = "#22c55e"

    return {
        "risk_score": score,
        "risk_category": category,
        "risk_color": color,
        "risk_factors": factors,
    }


@router.get("/repeat-offenders")
async def get_repeat_offenders(min_cases: int = 2, limit: int = 20, user: dict = Depends(allowed_roles)):
    """List repeat offenders with risk scoring"""
    records = query_db("""
        SELECT a.name, a.age, a.gender, a.occupation,
               a.prior_cases, a.gang_affiliated, a.gang_name,
               a.socio_economic_status, a.education,
               COUNT(a.fir_number) as case_count,
               GROUP_CONCAT(a.fir_number, ' | ') as fir_numbers,
               MAX(f.severity) as max_severity,
               GROUP_CONCAT(DISTINCT f.crime_type) as crime_types,
               GROUP_CONCAT(DISTINCT f.location) as locations,
               MAX(f.incident_date) as last_seen,
               MIN(f.incident_date) as first_seen,
               a.accused_id
        FROM accused a
        JOIN firs f ON a.fir_id = f.fir_id
        WHERE a.prior_cases >= ?
        GROUP BY a.name
        ORDER BY a.prior_cases DESC, case_count DESC
        LIMIT ?
    """, (min_cases, limit))

    result = []
    for r in records:
        risk = compute_risk_score(r)
        behavioral_tags = []

        # Behavioral tagging
        crime_list = (r.get("crime_types") or "").split(",")
        if len(crime_list) > 1:
            behavioral_tags.append("Multi-Crime Offender")
        if r.get("gang_affiliated") or r.get("gang_name"):
            behavioral_tags.append("Gang Affiliated")
        if int(r.get("prior_cases", 0)) >= 5:
            behavioral_tags.append("Habitual Criminal")
        if "Robbery" in crime_list or "Dacoity" in crime_list:
            behavioral_tags.append("Violent Criminal")
        if "Cyber Fraud" in crime_list or "ATM Fraud" in crime_list:
            behavioral_tags.append("Tech-Savvy Offender")
        if "Drug Trafficking" in crime_list:
            behavioral_tags.append("Narcotics Linked")

        result.append({
            **r,
            **risk,
            "behavioral_tags": behavioral_tags,
            "fir_list": (r.get("fir_numbers") or "").split(" | "),
            "crime_type_list": crime_list,
            "location_list": (r.get("locations") or "").split(","),
        })

    return {"offenders": result, "total": len(result)}


@router.get("/offender/{accused_id}")
async def get_offender_profile(accused_id: str, user: dict = Depends(allowed_roles)):
    """Detailed behavioral profile for a specific offender"""
    records = query_db("""
        SELECT a.*, f.crime_type, f.location, f.district, f.incident_date,
               f.severity, f.investigation_status, f.ipc_section,
               f.modus_operandi, f.weapons_used, f.time_of_incident,
               f.fir_number as fir_ref
        FROM accused a
        JOIN firs f ON a.fir_id = f.fir_id
        WHERE a.accused_id = ? OR a.name LIKE ?
    """, (accused_id, f"%{accused_id}%"))

    if not records:
        return {"error": "Offender not found"}

    base = records[0]
    risk = compute_risk_score({**base, "case_count": len(records)})

    timeline = [{
        "date": r["incident_date"],
        "crime": r["crime_type"],
        "location": r["location"],
        "fir": r["fir_ref"],
        "status": r["investigation_status"],
        "modus_operandi": r["modus_operandi"],
        "weapons": r["weapons_used"],
        "time": r["time_of_incident"],
    } for r in records]

    # MO analysis
    mos = [r["modus_operandi"] for r in records]
    times = [r["time_of_incident"] for r in records]
    locations = list(set(r["location"] for r in records))

    # Preferred operating time
    hours = []
    for t in times:
        try:
            h = int(t.split(":")[0])
            hours.append(h)
        except:
            pass
    avg_hour = sum(hours) // len(hours) if hours else 12
    if 6 <= avg_hour < 12:
        time_pref = "Morning (06:00–12:00)"
    elif 12 <= avg_hour < 18:
        time_pref = "Afternoon (12:00–18:00)"
    elif 18 <= avg_hour < 22:
        time_pref = "Evening (18:00–22:00)"
    else:
        time_pref = "Night (22:00–06:00)"

    return {
        "profile": {
            "name": base["name"],
            "age": base["age"],
            "gender": base["gender"],
            "occupation": base["occupation"],
            "address": base["address"],
            "prior_cases": base["prior_cases"],
            "gang_name": base["gang_name"],
            "socio_economic_status": base["socio_economic_status"],
            "education": base["education"],
        },
        **risk,
        "case_summary": {
            "total_cases": len(records),
            "preferred_locations": locations[:5],
            "preferred_time": time_pref,
            "primary_modus_operandi": mos[0] if mos else "",
            "all_crime_types": list(set(r["crime_type"] for r in records)),
        },
        "timeline": sorted(timeline, key=lambda x: x["date"], reverse=True),
    }


@router.get("/similar-cases/{fir_number:path}")
async def get_similar_cases(fir_number: str, user: dict = Depends(allowed_roles)):
    """Find similar past cases using modus operandi and crime type"""
    target = query_db("SELECT * FROM firs WHERE fir_number = ?", (fir_number,), one=True)
    if not target:
        return {"error": "FIR not found", "similar": []}

    similar = query_db("""
        SELECT f.*, a.name as accused_name, a.prior_cases
        FROM firs f
        LEFT JOIN accused a ON f.fir_id = a.fir_id
        WHERE f.crime_type = ?
          AND f.fir_number != ?
          AND (f.location = ? OR f.severity = ?)
        ORDER BY f.incident_date DESC
        LIMIT 10
    """, (target["crime_type"], fir_number, target["location"], target["severity"]))

    return {
        "target_fir": target,
        "similar": similar,
        "match_criteria": f"Same crime type ({target['crime_type']}), location, or severity",
    }


@router.get("/case-transactions/{fir_number:path}")
async def get_case_transactions(fir_number: str, user: dict = Depends(allowed_roles)):
    """Fetch financial transactions linked to a specific FIR number"""
    case = query_db("SELECT case_id FROM firs WHERE fir_number = ?", (fir_number,), one=True)
    if not case:
        return {"transactions": []}

    txs = query_db("""
        SELECT * FROM financial_transactions 
        WHERE case_id = ? 
        ORDER BY transaction_date DESC
    """, (case["case_id"],))
    return {"transactions": txs}


@router.post("/recommend-freeze/{transaction_id}")
async def recommend_freeze(transaction_id: str, user: dict = Depends(allowed_roles)):
    """Mark a transaction for recommended freeze in database"""
    execute_db("""
        UPDATE financial_transactions 
        SET freeze_recommended = 'Y' 
        WHERE transaction_id = ?
    """, (transaction_id,))
    return {"status": "success", "message": f"Transaction {transaction_id} flagged for freeze."}

