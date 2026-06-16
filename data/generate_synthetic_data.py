#!/usr/bin/env python3
"""
KSP Crime Analytics Platform — Synthetic Data Generator
Generates 100 realistic FIR records with Karnataka-specific data
"""

import csv
import random
import json
from datetime import datetime, timedelta
from faker import Faker

fake = Faker('en_IN')
random.seed(42)

# ─── Karnataka-specific constants ───────────────────────────────────────────

POLICE_STATIONS = [
    ("Whitefield PS", "Whitefield", "Bengaluru East"),
    ("Koramangala PS", "Koramangala", "Bengaluru South"),
    ("Hebbal PS", "Hebbal", "Bengaluru North"),
    ("Malleshwaram PS", "Malleshwaram", "Bengaluru Central"),
    ("Yelahanka PS", "Yelahanka", "Bengaluru North"),
    ("HSR Layout PS", "HSR Layout", "Bengaluru South"),
    ("Jayanagar PS", "Jayanagar", "Bengaluru South"),
    ("Indiranagar PS", "Indiranagar", "Bengaluru East"),
    ("Electronic City PS", "Electronic City", "Bengaluru South"),
    ("Marathahalli PS", "Marathahalli", "Bengaluru East"),
    ("Rajajinagar PS", "Rajajinagar", "Bengaluru West"),
    ("Mysuru North PS", "Mysuru North", "Mysuru"),
    ("Mysuru South PS", "Mysuru South", "Mysuru"),
    ("Mangaluru Central PS", "Mangaluru", "Dakshina Kannada"),
    ("Hubballi PS", "Hubballi", "Dharwad"),
    ("Belagavi PS", "Belagavi", "Belagavi"),
    ("Kalaburagi PS", "Kalaburagi", "Kalaburagi"),
    ("Tumakuru PS", "Tumakuru", "Tumakuru"),
    ("Shivamogga PS", "Shivamogga", "Shivamogga"),
    ("Ballari PS", "Ballari", "Ballari"),
]

CRIME_TYPES = [
    ("Robbery", "IPC 392", "High"),
    ("Assault", "IPC 323", "Medium"),
    ("Cyber Fraud", "IT Act 66C", "High"),
    ("Chain Snatching", "IPC 356", "High"),
    ("Burglary", "IPC 457", "High"),
    ("Vehicle Theft", "IPC 379", "Medium"),
    ("Domestic Violence", "IPC 498A", "Medium"),
    ("Drug Trafficking", "NDPS Act 21", "Critical"),
    ("Murder", "IPC 302", "Critical"),
    ("Kidnapping", "IPC 363", "Critical"),
    ("Cheating", "IPC 420", "Medium"),
    ("Molestation", "IPC 354", "High"),
    ("Arson", "IPC 435", "High"),
    ("Dacoity", "IPC 395", "Critical"),
    ("Extortion", "IPC 383", "High"),
    ("Mobile Phone Theft", "IPC 379", "Low"),
    ("ATM Fraud", "IT Act 66C", "High"),
    ("Land Dispute", "IPC 447", "Low"),
    ("Drunk Driving", "MV Act 185", "Medium"),
    ("Human Trafficking", "IPC 370", "Critical"),
]

MODUS_OPERANDI = {
    "Robbery": ["Armed with knife, approached victim at night", "Gang of 3, used motorbike for escape", "Targeted isolated ATM vestibule"],
    "Assault": ["Dispute over parking, escalated to physical altercation", "Gang rivalry, pre-meditated attack", "Domestic argument turned violent"],
    "Cyber Fraud": ["Phishing link sent via WhatsApp", "OTP fraud posing as bank official", "Fake job offer portal collected bank details", "UPI QR code manipulation"],
    "Chain Snatching": ["Two-wheeler riding, snatched chain at signal", "Distracted victim at busy market", "Targeted elderly women near temple"],
    "Burglary": ["Broke rear window during daytime when house was empty", "Posed as delivery personnel to survey premises", "Cut electricity, entered through terrace"],
    "Vehicle Theft": ["Cloned key used on parked vehicle", "Towed vehicle from parking lot at night", "Pushed motorbike while owner was at shop"],
    "Drug Trafficking": ["Concealed drugs in vegetable cargo", "Used student couriers unaware of content", "Highway intercept, drugs hidden in car spare tyre"],
    "Murder": ["Dispute over property escalated to fatal assault", "Targeted killing, contract murder suspected", "Domestic violence, victim succumbed to injuries"],
    "Cheating": ["Investment fraud promising high returns", "Fake matrimonial scam", "Real estate plot advance taken, fled"],
    "ATM Fraud": ["Card skimmer installed on ATM", "Shoulder surfing PIN, card swapped", "Fake customer service call, obtained card details"],
    "default": ["Victim reported crime after delay", "CCTV footage under analysis", "Witnesses being examined"],
}

KANNADA_NAMES_MALE = [
    "Rajesh Kumar", "Suresh Gowda", "Mahesh Reddy", "Ramesh Naik", "Ganesh Hegde",
    "Venkatesh Rao", "Prasad Shetty", "Ravi Shankar", "Anil Kumar", "Santosh Verma",
    "Manjunath S", "Shivakumar B", "Nagaraj M", "Basavaraju K", "Hanumantha Reddy",
    "Srinivas Murthy", "Lokesh Gowda", "Darshan Kumar", "Praveen Singh", "Kiran Raj",
    "Mohammed Imran", "Abdul Rasheed", "Farukh Khan", "Saleem Ahmed", "Irfan Pasha",
    "Xavier D'Souza", "Peter Fernandes", "Roshan Crasta", "Stanley Pinto", "George Rodrigues",
]

KANNADA_NAMES_FEMALE = [
    "Kavitha Devi", "Lakshmi Bai", "Meena Kumari", "Savitha Reddy", "Usha Rani",
    "Rekha Gowda", "Sudha Murthy", "Anitha S", "Padmavathi K", "Vijayalakshmi R",
    "Fatima Begum", "Sabeena Khan", "Zareena Pasha", "Reshma Sultana", "Mumtaz Banu",
    "Maria Pinto", "Sherly D'Souza", "Cecilia Fernandes", "Rose Crasta", "Anita Rodrigues",
]

OCCUPATIONS = [
    "Daily Wage Labourer", "Auto Rickshaw Driver", "Software Engineer", "Shopkeeper",
    "Carpenter", "Electrician", "Student", "Unemployed", "Farmer", "Security Guard",
    "Driver", "Mechanic", "Plumber", "Painter", "Street Vendor", "Domestic Worker",
    "Business Owner", "Teacher", "Government Employee", "Retired",
]

SOCIO_ECONOMIC = ["BPL", "Lower Middle Class", "Middle Class", "Upper Middle Class", "High Income"]

INVESTIGATION_STATUS = ["Under Investigation", "Chargesheeted", "Closed - Undetected", "Closed - Detected", "Trial in Court", "Arrested"]

BANK_NAMES = ["SBI", "Canara Bank", "HDFC Bank", "ICICI Bank", "Indian Bank", "Karnataka Bank", "Vijaya Bank", "Union Bank"]

def generate_fir_number(year, ps_code, seq):
    return f"FIR-{year}-{ps_code:02d}-{seq:04d}"

def random_date(start_year=2022, end_year=2025):
    start = datetime(start_year, 1, 1)
    end = datetime(end_year, 12, 31)
    delta = end - start
    return start + timedelta(days=random.randint(0, delta.days))

def generate_accused_profile():
    gender = random.choice(["Male", "Male", "Male", "Female"])  # 75% male
    name = random.choice(KANNADA_NAMES_MALE if gender == "Male" else KANNADA_NAMES_FEMALE)
    age = random.randint(18, 55)
    return {
        "name": name,
        "age": age,
        "gender": gender,
        "occupation": random.choice(OCCUPATIONS),
        "address": f"{random.randint(1, 500)}, {fake.street_name()}, {random.choice([ps[1] for ps in POLICE_STATIONS])}",
        "nationality": "Indian",
        "socio_economic_status": random.choice(SOCIO_ECONOMIC),
        "education": random.choice(["Illiterate", "Primary", "Secondary", "Graduation", "Post Graduate"]),
        "prior_cases": random.randint(0, 8),
        "gang_affiliated": random.choice([True, False, False, False]),
    }

def generate_victim_profile():
    gender = random.choice(["Male", "Female", "Male"])
    name = random.choice(KANNADA_NAMES_MALE if gender == "Male" else KANNADA_NAMES_FEMALE)
    age = random.randint(15, 75)
    return {
        "name": name,
        "age": age,
        "gender": gender,
        "occupation": random.choice(OCCUPATIONS),
        "address": f"{random.randint(1, 500)}, {fake.street_name()}, {random.choice([ps[1] for ps in POLICE_STATIONS])}",
        "injury_sustained": random.choice(["None", "Minor", "Grievous", "Fatal"]),
        "financial_loss": random.randint(0, 500000) if random.random() > 0.3 else 0,
    }

def main():
    firs = []
    accused_list = []
    victims_list = []

    # Generate repeat offenders (10 people who appear in multiple FIRs)
    repeat_offenders = [generate_accused_profile() for _ in range(10)]
    for ro in repeat_offenders:
        ro["prior_cases"] = random.randint(3, 8)
        ro["gang_affiliated"] = random.random() > 0.4

    # Generate 3 gangs
    gangs = {
        "Whitefield Gang": [random.choice(KANNADA_NAMES_MALE) for _ in range(4)],
        "South Bengaluru Network": [random.choice(KANNADA_NAMES_MALE) for _ in range(3)],
        "Cyber Cell": [random.choice(KANNADA_NAMES_MALE) for _ in range(5)],
    }

    fir_id_counter = 1

    for i in range(100):
        ps_idx = random.randint(0, len(POLICE_STATIONS) - 1)
        ps_name, location, district = POLICE_STATIONS[ps_idx]

        crime_type, ipc_section, severity = random.choice(CRIME_TYPES)
        incident_date = random_date()
        report_date = incident_date + timedelta(hours=random.randint(1, 72))
        year = incident_date.year

        fir_num = generate_fir_number(year, ps_idx + 1, i + 1)

        # Decide if this involves a repeat offender
        use_repeat = random.random() < 0.35
        if use_repeat:
            accused_profile = random.choice(repeat_offenders).copy()
        else:
            accused_profile = generate_accused_profile()

        # Possibly add gang affiliation
        gang_name = None
        if accused_profile.get("gang_affiliated"):
            gang_name = random.choice(list(gangs.keys()))

        victim_profile = generate_victim_profile()

        mo_options = MODUS_OPERANDI.get(crime_type, MODUS_OPERANDI["default"])
        mo = random.choice(mo_options)

        status = random.choice(INVESTIGATION_STATUS)
        investigating_officer = fake.name()

        # Financial crime data
        has_financial = crime_type in ["Cyber Fraud", "ATM Fraud", "Cheating", "Drug Trafficking", "Human Trafficking"]
        financial_account = f"{random.choice(BANK_NAMES)}-{random.randint(100000000000, 999999999999)}" if has_financial else None
        transaction_amount = random.randint(5000, 2000000) if has_financial else 0

        fir_record = {
            "fir_id": fir_id_counter,
            "fir_number": fir_num,
            "year": year,
            "month": incident_date.month,
            "day_of_week": incident_date.strftime("%A"),
            "time_of_incident": f"{random.randint(0,23):02d}:{random.randint(0,59):02d}",
            "police_station": ps_name,
            "location": location,
            "district": district,
            "crime_type": crime_type,
            "ipc_section": ipc_section,
            "severity": severity,
            "modus_operandi": mo,
            "incident_date": incident_date.strftime("%Y-%m-%d"),
            "report_date": report_date.strftime("%Y-%m-%d"),
            "investigation_status": status,
            "investigating_officer": investigating_officer,
            "gang_name": gang_name or "",
            "has_financial_crime": has_financial,
            "financial_account": financial_account or "",
            "transaction_amount": transaction_amount,
            "property_stolen": random.randint(1000, 100000) if crime_type in ["Robbery", "Burglary", "Vehicle Theft", "Chain Snatching"] else 0,
            "weapons_used": random.choice(["None", "Knife", "Iron Rod", "Firearm", "None", "None"]) if crime_type in ["Robbery", "Assault", "Murder", "Dacoity"] else "None",
            "scene_description": f"Incident occurred at {location}, {district}. {mo}.",
            "full_text": f"FIR No {fir_num}: Crime of {crime_type} (Section {ipc_section}) reported at {ps_name}. Incident occurred on {incident_date.strftime('%d %B %Y')} at {location}, {district}. Accused: {accused_profile['name']}, Age {accused_profile['age']}, {accused_profile['occupation']}. Victim: {victim_profile['name']}, Age {victim_profile['age']}. Modus Operandi: {mo}. Status: {status}.",
        }

        accused_record = {
            "fir_id": fir_id_counter,
            "fir_number": fir_num,
            "accused_id": f"ACC-{fir_id_counter:04d}",
            **accused_profile,
            "gang_name": gang_name or "",
            "arrest_date": (report_date + timedelta(days=random.randint(1, 30))).strftime("%Y-%m-%d") if status in ["Chargesheeted", "Trial in Court", "Arrested"] else "",
        }

        victim_record = {
            "fir_id": fir_id_counter,
            "fir_number": fir_num,
            "victim_id": f"VIC-{fir_id_counter:04d}",
            **victim_profile,
        }

        firs.append(fir_record)
        accused_list.append(accused_record)
        victims_list.append(victim_record)
        fir_id_counter += 1

    # Write CSVs
    import os
    os.makedirs("data", exist_ok=True)

    def write_csv(filename, records):
        if not records:
            return
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)
        print(f"✅ Written {len(records)} records → {filename}")

    write_csv("data/firs.csv", firs)
    write_csv("data/accused.csv", accused_list)
    write_csv("data/victims.csv", victims_list)

    print(f"\n📊 Summary:")
    print(f"   Total FIRs: {len(firs)}")
    print(f"   Crime types: {len(set(r['crime_type'] for r in firs))}")
    print(f"   Districts covered: {len(set(r['district'] for r in firs))}")
    print(f"   Date range: 2022–2025")
    print(f"   Financial crime records: {sum(1 for r in firs if r['has_financial_crime'])}")
    print(f"   Gang-linked cases: {sum(1 for r in accused_list if r['gang_name'])}")


if __name__ == "__main__":
    main()
