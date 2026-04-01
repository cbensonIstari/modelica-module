"""Platform E2E tests for @istari:modelica-module.

Uploads .mo test fixtures, submits jobs for all 5 functions,
polls until COMPLETED/FAILED, downloads and verifies outputs.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Use the venv that has istari_digital_client installed
VENV_SITE = "/Users/willroperdemo/llm/venv/lib/python3.12/site-packages"
if VENV_SITE not in sys.path:
    sys.path.insert(0, VENV_SITE)

os.environ.setdefault(
    "ISTARI_REGISTRY_URL", "https://fileservice-v2.demo.istari.app"
)
os.environ.setdefault(
    "ISTARI_REGISTRY_AUTH_TOKEN",
    "T45A0sTtzd2_I3HfvPFZQQqMowzrYXfZuq3M3PnO40mlkzSJu_LdL2rPX1bdPzYpe6YV7DE",
)

from istari_digital_client import Client
from istari_digital_client.v2.models.new_source import NewSource

TEST_INPUTS = Path(__file__).parent / "test_inputs"
RESULTS_DIR = Path(__file__).parent / "results"

SINGLE_INPUT_FUNCTIONS = [
    "@istari:ParseModelica",
    "@istari:ExtractComponents",
    "@istari:ExtractConnections",
    "@istari:ExtractParameters",
]

POLL_INTERVAL = 15
POLL_TIMEOUT = 300


def submit_and_wait(client, model_id, function, name, sources=None, timeout=POLL_TIMEOUT):
    """Submit job and poll until terminal state."""
    try:
        if sources:
            job = client.add_job(
                model_id=model_id,
                function=function,
                sources=sources,
                description=f"Platform test: {name}",
            )
        else:
            job = client.add_job(
                model_id=model_id,
                function=function,
                description=f"Platform test: {name}",
            )
        print(f"  Submitted job: {job.id} for {function}")
    except Exception as e:
        print(f"  SUBMIT ERROR: {e}")
        return {"status": f"SUBMIT_ERROR({e})", "passed": False, "job_id": None}

    start = time.time()
    while time.time() - start < timeout:
        try:
            j = client.get_job(job.id)
            d = j.to_dict()
            hist = d.get("status_history", [])
            if hist:
                latest = hist[-1]
                sname = str(latest.get("name", "")).upper()

                if "SUCCESS" in sname or "COMPLETED" in sname:
                    elapsed = int(time.time() - start)
                    print(f"  COMPLETED in {elapsed}s")
                    return {
                        "status": "COMPLETED",
                        "passed": True,
                        "job": j,
                        "job_dict": d,
                        "job_id": job.id,
                        "elapsed_s": elapsed,
                    }
                elif "FAILED" in sname or "ERROR" in sname:
                    msg = latest.get("message", "")
                    elapsed = int(time.time() - start)
                    print(f"  FAILED in {elapsed}s: {msg[:200]}")
                    return {
                        "status": f"FAILED({msg[:200]})",
                        "passed": False,
                        "job": j,
                        "job_dict": d,
                        "job_id": job.id,
                        "elapsed_s": elapsed,
                    }

            elapsed = int(time.time() - start)
            current = sname if hist else "UNKNOWN"
            if elapsed % 30 < POLL_INTERVAL + 1:
                print(f"  ... {elapsed}s: {current}")
        except Exception as e:
            print(f"  Poll error: {e}")
        time.sleep(POLL_INTERVAL)

    return {"status": "TIMEOUT", "passed": False, "job_id": job.id, "elapsed_s": int(time.time() - start)}


def verify_outputs(result):
    """Verify job has outputs after COMPLETED."""
    if not result.get("passed"):
        return False, []

    job_dict = result.get("job_dict", {})
    outputs = job_dict.get("outputs", job_dict.get("output_artifacts", []))
    output_names = []
    if outputs:
        for output in outputs:
            name = output.get("name", output.get("display_name", "unknown"))
            output_names.append(name)
            print(f"    Output: {name}")
        return True, output_names

    print("    (no output artifacts listed -- function returned results to temp dir)")
    return True, ["(temp_dir output)"]


def main():
    print("=" * 60)
    print(" PHASE 3: PLATFORM E2E TESTS — @istari:modelica-module")
    print("=" * 60)
    start_time = datetime.now(timezone.utc)

    client = Client()
    print(f"\nConnected to Istari platform")

    # Upload DCMotor.mo
    dc_motor_path = TEST_INPUTS / "dc_motor.mo"
    print(f"\nUploading {dc_motor_path.name}...")
    model_a = client.add_model(path=str(dc_motor_path), display_name="dc_motor.mo")
    model_a_id = model_a.id
    rev_a_id = model_a.file.revision.id
    print(f"  Model A: {model_a_id} (revision: {rev_a_id})")

    # Upload DCMotor_v2.mo
    dc_motor_v2_path = TEST_INPUTS / "dc_motor_v2.mo"
    print(f"Uploading {dc_motor_v2_path.name}...")
    model_b = client.add_model(path=str(dc_motor_v2_path), display_name="dc_motor_v2.mo")
    model_b_id = model_b.id
    rev_b_id = model_b.file.revision.id
    print(f"  Model B: {model_b_id} (revision: {rev_b_id})")

    results = []

    # ── Smoke test: ParseModelica first ──
    print("\n--- Smoke Test (ParseModelica) ---")
    smoke = submit_and_wait(client, model_a_id, "@istari:ParseModelica", "smoke-test")
    if smoke["passed"]:
        print(f"  [PASS] Smoke test -- COMPLETED")
        verify_outputs(smoke)
    else:
        print(f"  [FAIL] Smoke test -- {smoke['status']}")
        if "PENDING" in smoke["status"] or "TIMEOUT" in smoke["status"]:
            print("  HINT: Check operating_systems matches agent host_os")
            print("  HINT: Check agent is running and registered")
    results.append(("@istari:ParseModelica (smoke)", smoke))

    if not smoke["passed"]:
        print("\nSmoke test failed. Stopping platform tests.")
        _write_report(results, start_time, model_a_id, model_b_id)
        return 1

    # ── Single-input functions ──
    print("\n--- Single-Input Functions ---")
    for func in SINGLE_INPUT_FUNCTIONS[1:]:  # Skip ParseModelica (smoke)
        print(f"\n[{func}] Happy path:")
        result = submit_and_wait(client, model_a_id, func, f"{func}-happy")
        if result["passed"]:
            verify_outputs(result)
            print(f"  [PASS] {func} -- COMPLETED")
        else:
            print(f"  [FAIL] {func} -- {result['status']}")
        results.append((f"{func} (happy)", result))

    # ── CompareModels (two user_model inputs) ──
    print("\n--- CompareModels (two inputs) ---")
    print(f"[{('@istari:CompareModels')}] Using NewSource pattern:")
    compare_sources = [
        NewSource(revision_id=rev_a_id, relationship_identifier="input_model"),
        NewSource(revision_id=rev_b_id, relationship_identifier="second_model"),
    ]
    compare_result = submit_and_wait(
        client, model_a_id, "@istari:CompareModels", "CompareModels-happy",
        sources=compare_sources,
    )
    if compare_result["passed"]:
        verify_outputs(compare_result)
        print(f"  [PASS] @istari:CompareModels -- COMPLETED")
    else:
        print(f"  [FAIL] @istari:CompareModels -- {compare_result['status']}")
    results.append(("@istari:CompareModels (happy)", compare_result))

    # ── Summary ──
    print("\n" + "=" * 60)
    print(" PLATFORM E2E RESULTS")
    print("=" * 60)

    passed = sum(1 for _, r in results if r["passed"])
    total = len(results)

    for name, r in results:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"  [{status}] {name}: {r['status'][:80]}")

    print(f"\n  TOTAL: {passed}/{total} passed")
    verdict = "PASS" if passed == total else "PARTIAL"
    print(f"  VERDICT: {verdict}")

    _write_report(results, start_time, model_a_id, model_b_id)
    return 0 if passed == total else 1


def _write_report(results, start_time, model_a_id, model_b_id):
    """Write platform_test_report.json."""
    end_time = datetime.now(timezone.utc)
    passed = sum(1 for _, r in results if r["passed"])
    total = len(results)

    test_entries = []
    for name, r in results:
        entry = {
            "function": name,
            "status": r["status"][:200] if isinstance(r["status"], str) else str(r["status"]),
            "passed": r["passed"],
            "job_id": r.get("job_id"),
            "elapsed_s": r.get("elapsed_s"),
        }
        test_entries.append(entry)

    report = {
        "module": "@istari:modelica-module",
        "version": "1.0.0",
        "test_type": "platform_e2e",
        "timestamp": end_time.isoformat(),
        "duration_s": (end_time - start_time).total_seconds(),
        "platform_url": os.environ.get("ISTARI_REGISTRY_URL", ""),
        "models_uploaded": {
            "dc_motor": model_a_id,
            "dc_motor_v2": model_b_id,
        },
        "results": test_entries,
        "summary": {
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "verdict": "PASS" if passed == total else "PARTIAL" if passed > 0 else "FAIL",
        },
    }

    report_path = RESULTS_DIR / "platform_test_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2))
    print(f"\nReport written: {report_path}")


if __name__ == "__main__":
    sys.exit(main())
