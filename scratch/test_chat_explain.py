import asyncio
import os
import sys

# Ensure backend directory is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.rag.engine import chat, warmup

async def main():
    print("Warming up embed/Qdrant...")
    warmup()
    
    # Test NL->SQL trigger query
    print("\n--- Testing SQL Route ---")
    res1 = await chat("how many total crimes in Bengaluru in 2024?", session_id="test_exp")
    print("Route used:", res1.get("route_used"))
    print("Reasoning steps count:", len(res1.get("reasoning_steps", [])))
    for step in res1.get("reasoning_steps", []):
        print(f"  [{step['title']}]: {step['detail'][:120]}...")
    print("Compliance Seal Hash:", res1.get("compliance_seal", {}).get("seal_hash"))
    print("Response snippet:", res1["response"][:100])

    # Test Hybrid route
    print("\n--- Testing Hybrid Route ---")
    res2 = await chat("Analyze FIR trends in Mysore district", session_id="test_exp")
    print("Route used:", res2.get("route_used"))
    print("Reasoning steps count:", len(res2.get("reasoning_steps", [])))
    for step in res2.get("reasoning_steps", []):
        print(f"  [{step['title']}]: {step['detail'][:120]}...")
    print("Compliance Seal Hash:", res2.get("compliance_seal", {}).get("seal_hash"))
    print("Response snippet:", res2["response"][:100])

if __name__ == "__main__":
    asyncio.run(main())
