import requests
import json
import time
import sqlite3
import os

BACKEND = "http://localhost:8000"
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "crime.db")

def print_result(msg, passed):
    if passed:
        print(f"  \033[92m[PASS]\033[0m {msg}")
    else:
        print(f"  \033[91m[FAIL]\033[0m {msg}")

def test_pipeline():
    print("\033[1;36m========================================================\033[0m")
    print("\033[1;36m       KSP CRIME PLATFORM PIPELINE INTEGRATION TEST     \033[0m")
    print("\033[1;36m========================================================\033[0m")

    # Generate unique test accounts
    ts = int(time.time())
    users = {
        "supervisor": {
            "username": f"sup_pipe_{ts}",
            "password": "pipeline_password_123",
            "role": "supervisor"
        },
        "analyst": {
            "username": f"ana_pipe_{ts}",
            "password": "pipeline_password_123",
            "role": "analyst"
        },
        "investigator": {
            "username": f"inv_pipe_{ts}",
            "password": "pipeline_password_123",
            "role": "investigator"
        },
        "policymaker": {
            "username": f"pol_pipe_{ts}",
            "password": "pipeline_password_123",
            "role": "policymaker"
        }
    }

    tokens = {}

    print("\n\033[1;34m[1/6] Registering test accounts...\033[0m")
    for role, payload in users.items():
        try:
            r = requests.post(f"{BACKEND}/api/auth/register", json=payload, timeout=5)
            if r.status_code == 200:
                tokens[role] = r.json().get("token")
                print_result(f"Registered {role} user: {payload['username']}", True)
            else:
                print_result(f"Register {role} failed (status {r.status_code}): {r.text}", False)
        except Exception as e:
            print_result(f"Register {role} exception: {str(e)}", False)

    if len(tokens) < 4:
        print("\033[91mInitialization failed. Aborting pipeline tests.\033[0m")
        return

    print("\n\033[1;34m[2/6] Testing Role-Based Access Control (RBAC) rules...\033[0m")
    
    # Test 1: Investigator tries to access Forecast (restricted to analyst/supervisor/admin)
    try:
        r = requests.get(f"{BACKEND}/api/forecast/early-warning", 
                         headers={"Authorization": f"Bearer {tokens['investigator']}"})
        print_result("Investigator access to /api/forecast/early-warning blocked (403)", r.status_code == 403)
    except Exception as e:
        print_result(f"Investigator forecast block check exception: {str(e)}", False)

    # Test 2: Analyst tries to access Forecast (should succeed)
    try:
        r = requests.get(f"{BACKEND}/api/forecast/early-warning", 
                         headers={"Authorization": f"Bearer {tokens['analyst']}"})
        print_result("Analyst access to /api/forecast/early-warning allowed (200)", r.status_code == 200)
    except Exception as e:
        print_result(f"Analyst forecast allow check exception: {str(e)}", False)

    # Test 3: Supervisor tries to access Forecast (should succeed)
    try:
        r = requests.get(f"{BACKEND}/api/forecast/early-warning", 
                         headers={"Authorization": f"Bearer {tokens['supervisor']}"})
        print_result("Supervisor access to /api/forecast/early-warning allowed (200)", r.status_code == 200)
    except Exception as e:
        print_result(f"Supervisor forecast allow check exception: {str(e)}", False)

    # Test 4: Investigator access to generic Analytics route (should succeed)
    try:
        r = requests.get(f"{BACKEND}/api/analytics/crime-trends", 
                         headers={"Authorization": f"Bearer {tokens['investigator']}"})
        print_result("Investigator access to /api/analytics/crime-trends allowed (200)", r.status_code == 200)
    except Exception as e:
        print_result(f"Investigator analytics allow check exception: {str(e)}", False)

    # Test 4b: Policymaker access to Forecast (should succeed)
    try:
        r = requests.get(f"{BACKEND}/api/forecast/early-warning", 
                         headers={"Authorization": f"Bearer {tokens['policymaker']}"})
        print_result("Policymaker access to /api/forecast/early-warning allowed (200)", r.status_code == 200)
    except Exception as e:
        print_result(f"Policymaker forecast allow check exception: {str(e)}", False)

    # Test 4c: Policymaker access to Chat (should be blocked)
    try:
        r = requests.post(f"{BACKEND}/api/chat", json={"query": "test", "session_id": "test", "language": "en"},
                          headers={"Authorization": f"Bearer {tokens['policymaker']}"})
        print_result("Policymaker access to /api/chat blocked (403)", r.status_code == 403)
    except Exception as e:
        print_result(f"Policymaker chat block check exception: {str(e)}", False)

    # Test 4d: Policymaker access to Profiling (should be blocked)
    try:
        r = requests.get(f"{BACKEND}/api/profiling/repeat-offenders",
                          headers={"Authorization": f"Bearer {tokens['policymaker']}"})
        print_result("Policymaker access to /api/profiling/repeat-offenders blocked (403)", r.status_code == 403)
    except Exception as e:
        print_result(f"Policymaker profiling block check exception: {str(e)}", False)

    # Test 4e: Policymaker access to Criminal Network (should be blocked)
    try:
        r = requests.get(f"{BACKEND}/api/network/criminal",
                          headers={"Authorization": f"Bearer {tokens['policymaker']}"})
        print_result("Policymaker access to /api/network/criminal blocked (403)", r.status_code == 403)
    except Exception as e:
        print_result(f"Policymaker network block check exception: {str(e)}", False)

    # Test 5: Analyst access to Audit Logs (restricted to supervisor/admin)
    try:
        r = requests.get(f"{BACKEND}/api/analytics/audit-logs", 
                         headers={"Authorization": f"Bearer {tokens['analyst']}"})
        print_result("Analyst access to /api/analytics/audit-logs blocked (403)", r.status_code == 403)
    except Exception as e:
        print_result(f"Analyst audit block check exception: {str(e)}", False)

    # Test 6: Supervisor access to Audit Logs (should succeed)
    try:
        r = requests.get(f"{BACKEND}/api/analytics/audit-logs", 
                         headers={"Authorization": f"Bearer {tokens['supervisor']}"})
        print_result("Supervisor access to /api/analytics/audit-logs allowed (200)", r.status_code == 200)
    except Exception as e:
        print_result(f"Supervisor audit allow check exception: {str(e)}", False)

    print("\n\033[1;34m[3/6] Testing Chat Interface & RAG Query Execution...\033[0m")
    session_id = f"pipe_session_{ts}"
    chat_payload = {
        "query": "Who are the repeat offenders in Whitefield?",
        "session_id": session_id,
        "language": "en"
    }
    chat_response = None
    try:
        r = requests.post(f"{BACKEND}/api/chat", json=chat_payload, 
                          headers={"Authorization": f"Bearer {tokens['investigator']}"})
        if r.status_code == 200:
            chat_response = r.json()
            print_result("Investigator successfully sent chat query (200)", True)
            print(f"    RAG Response snippet: {chat_response.get('response')[:80]}...")
            sources = chat_response.get("sources", [])
            print_result(f"RAG retrieved {len(sources)} sources from vector index", len(sources) > 0)
        else:
            print_result(f"Chat query failed (status {r.status_code}): {r.text}", False)
    except Exception as e:
        print_result(f"Chat query exception: {str(e)}", False)

    print("\n\033[1;34m[4/6] Testing Text-to-Speech (TTS) Voice response generation...\033[0m")
    try:
        tts_url = f"{BACKEND}/api/chat/tts?text=Welcome+officer&language=en"
        r = requests.get(tts_url, headers={"Authorization": f"Bearer {tokens['investigator']}"})
        print_result("TTS stream generation succeeded (200)", r.status_code == 200)
        print_result("TTS response content-type is audio/mpeg", r.headers.get("content-type") == "audio/mpeg")
    except Exception as e:
        print_result(f"TTS exception: {str(e)}", False)

    print("\n\033[1;34m[5/6] Testing ReportLab PDF Exporter...\033[0m")
    try:
        pdf_payload = {
            "session_id": session_id,
            "title": "KSP Integration Test Report"
        }
        r = requests.post(f"{BACKEND}/api/chat/export-pdf", json=pdf_payload, 
                          headers={"Authorization": f"Bearer {tokens['investigator']}"})
        print_result("PDF Generation succeeded (200)", r.status_code == 200)
        print_result("PDF response content-type is application/pdf", r.headers.get("content-type") == "application/pdf")
    except Exception as e:
        print_result(f"PDF Exporter exception: {str(e)}", False)

    print("\n\033[1;34m[6/6] Verifying SQLite Audit Log Compliance...\033[0m")
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        # Find the chat entry in SQLite
        row = conn.execute("""
            SELECT * FROM audit_log 
            WHERE endpoint = '/api/chat' AND username = ? 
            ORDER BY id DESC LIMIT 1
        """, (users["investigator"]["username"],)).fetchone()
        conn.close()

        if row:
            row_dict = dict(row)
            print_result("Audit log found for the test chat operation", True)
            print_result(f"Captured Username matches: {row_dict['username']}", row_dict['username'] == users["investigator"]["username"])
            print_result(f"Captured Query matches: {row_dict['query']}", row_dict['query'] == chat_payload['query'])
            
            # Verify sources JSON
            sources_logged = json.loads(row_dict['sources'])
            print_result(f"Captured Sources JSON list has {len(sources_logged)} entries", len(sources_logged) > 0)
            print_result("Sources JSON keys contain 'fir_number' and 'crime_type'", 
                         all(k in sources_logged[0] for k in ["fir_number", "crime_type", "location", "year"]))
            print_result(f"Captured Response Time: {row_dict['response_ms']} ms", row_dict['response_ms'] > 0)
        else:
            print_result("Audit log not found in SQLite for test chat operation", False)
    except Exception as e:
        print_result(f"Audit verification exception: {str(e)}", False)

    print("\n\033[1;36m========================================================\033[0m")
    print("\033[1;36m                    TEST RUN COMPLETE                   \033[0m")
    print("\033[1;36m========================================================\033[0m\n")

if __name__ == "__main__":
    test_pipeline()
