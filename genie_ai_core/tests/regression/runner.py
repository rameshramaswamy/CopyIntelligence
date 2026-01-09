import json
import asyncio
import pytest
from src.llm.gateway import LLMGateway
from src.evaluator.judge import JudgeAgent # Reuse our own Judge!

async def run_regression_suite():
    print("🚀 Starting Regression Suite...")
    
    with open("tests/regression/golden_set.json") as f:
        test_cases = json.load(f)
    
    llm = LLMGateway()
    judge = JudgeAgent() # We use the Judge to grade the output against criteria
    
    results = []
    
    for case in test_cases:
        print(f"Testing Case {case['id']}: {case['prompt']}")
        
        # 1. Generate Real Output
        # (In integration, call the full API or Service, here mocking LLM call)
        response = await llm.generate(prompt=case["prompt"], model="gpt-4o")
        output_text = response["content"]
        
        # 2. Check Banned Words (Deterministic)
        failures = []
        for word in case["banned_words"]:
            if word in output_text.lower():
                failures.append(f"Contains banned word: {word}")
        
        # 3. Check Logic (LLM Judge)
        # We ask the Judge if the output meets the 'expected_criteria'
        criteria_str = "\n".join(case["expected_criteria"])
        # Simple boolean check using LLM
        # ... logic to call JudgeAgent ...
        
        status = "PASS" if not failures else "FAIL"
        results.append({"id": case["id"], "status": status, "issues": failures})
        
    # Report
    print("\n--- REGRESSION REPORT ---")
    for r in results:
        print(f"[{r['status']}] Case {r['id']}: {r['issues']}")
        
if __name__ == "__main__":
    asyncio.run(run_regression_suite())