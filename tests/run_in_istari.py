#!/usr/bin/env python3
"""Run modelica-module functions in a live Istari system with full digital thread.

Platform E2E test for @istari:modelica-module v1.0.0.
Tests all 5 functions: ParseModelica, ExtractComponents, ExtractConnections,
ExtractParameters, CompareModels.

Creates a proper Istari system with tracked files, configurations, snapshots,
and an engineering README — not just bare job submission.
"""
import json
import os
import sys
import tempfile
import time
import yaml
from datetime import datetime
from pathlib import Path

# ── Credentials from config (NEVER hardcode) ──
config_path = os.path.expanduser(
    "~/Library/Application Support/istari_digital/istari_digital_config.yaml"
)
with open(config_path) as f:
    cfg = yaml.safe_load(f)
os.environ["ISTARI_REGISTRY_URL"] = cfg["cli"]["istari_digital_registry_url"]
os.environ["ISTARI_REGISTRY_AUTH_TOKEN"] = cfg["cli"]["istari_digital_registry_auth_token"]

from istari_digital_client import Client, NewSource
from istari_digital_client.v2.models import (
    NewSystem, NewSystemConfiguration, NewSnapshot,
    NewSnapshotTag, NewTrackedFile, TrackedFileSpecifierType,
    UpdateTag,
)

FIXTURES = Path(__file__).parent / "test_inputs"
RESULTS_DIR = Path(__file__).parent / "results"
PLATFORM = "https://demo.istari.app"
NOW = datetime.now().strftime("%Y-%m-%d")
AGENT_ID = "e0fddacb-5ff2-4e47-b5df-9b64228e7f55"


def upload_with_retry(client, path, display_name, description, version_name, retries=3, delay=3):
    """Upload a model with retry logic for transient 500s."""
    for attempt in range(retries):
        try:
            if attempt > 0:
                time.sleep(delay * attempt)
            return client.add_model(
                path=str(path), display_name=display_name,
                description=description, version_name=version_name,
            )
        except Exception as e:
            print(f"    Upload attempt {attempt+1}/{retries} failed: {type(e).__name__}: {e}")
            if attempt == retries - 1:
                raise
    return None


def make_snapshot(client, config_id, name, tag_name=None, tag_desc=None):
    """Create snapshot + optional tag."""
    try:
        snap = client.create_snapshot(
            configuration_id=config_id,
            new_snapshot=NewSnapshot(name=name),
        )
        if hasattr(snap, 'id') and snap.id and tag_name:
            client.create_tag(
                snapshot_id=str(snap.id),
                new_snapshot_tag=NewSnapshotTag(name=tag_name, description=tag_desc or tag_name),
            )
            return str(snap.id)
    except Exception as e:
        print(f"    Snapshot skipped: {type(e).__name__}: {e}")
    return None


def main():
    client = Client()
    version_log = []
    job_results = []

    # ══════════════════════════════════════════════════════════
    # PHASE 1: Create System + Upload ALL Files
    # ══════════════════════════════════════════════════════════
    print("=" * 60)
    print("PHASE 1: Create System + Upload All Files")
    print("=" * 60)

    system = client.create_system(NewSystem(
        name=f"modelica-module — Modelica Model Analysis ({NOW})",
        description=(
            "Validation of @istari:modelica-module (v1.0.0) for Transfer Matrix "
            "domain (System Simulation / Modelica). Tests ParseModelica, "
            "ExtractComponents, ExtractConnections, ExtractParameters, and "
            "CompareModels against Modelica .mo fixtures including a DC Motor "
            "model, a Spring-Mass-Damper model, and a v1/v2 comparison pair."
        ),
    ))
    system_id = str(system.id)
    system_url = f"{PLATFORM}/systems/{system_id}"
    print(f"  System: {system_url}")

    # Upload README
    readme_dir = Path(tempfile.mkdtemp())
    readme_path = readme_dir / "SYSTEM_README.md"
    readme_path.write_text(
        f"# modelica-module — Modelica Model Analysis\n\n"
        f"**System:** [{system_url}]({system_url})\n\n"
        f"## Status\n\n| Step | Status |\n|------|--------|\n"
        f"| System created | DONE |\n| Files uploading | IN PROGRESS |\n\n"
        f"## Version History\n\n| Ver | Change |\n|-----|--------|\n"
        f"| v1 | Initial system setup |\n"
    )
    version_log.append("Initial system setup")

    time.sleep(1)
    readme_model = upload_with_retry(client, readme_path,
        "System README", "Living documentation for modelica-module validation", "v1 — Initial setup")
    readme_id = str(readme_model.id)
    readme_file_id = str(readme_model.revision.file_id)
    print(f"  README: {PLATFORM}/models/{readme_id}")

    # Upload ALL input .mo fixtures
    input_models = {}
    fixture_files = [
        ("dc_motor.mo", "DC Motor Model (dc_motor.mo)",
         "Modelica DC motor model with resistor, inductor, inertia — R=1.0, L=0.01, J=0.01"),
        ("dc_motor_v2.mo", "DC Motor v2 (dc_motor_v2.mo)",
         "Modified DC motor with added capacitor and changed R=2.0 — for CompareModels diff"),
        ("spring_mass_damper.mo", "Spring-Mass-Damper (spring_mass_damper.mo)",
         "Translational spring-mass-damper system — m=1.0, k=100.0, d=0.5"),
    ]

    for fname, display, desc in fixture_files:
        fpath = FIXTURES / fname
        if not fpath.exists():
            print(f"  SKIP {fname} — not found")
            continue
        time.sleep(2)
        model = upload_with_retry(client, fpath, display, desc, f"v1 — {fname}")
        input_models[fname] = {
            "model": model,
            "model_id": str(model.id),
            "file_id": str(model.revision.file_id),
            "rev_id": str(model.file.revision.id) if hasattr(model, 'file') and hasattr(model.file, 'revision') else None,
        }
        print(f"  {fname}: {PLATFORM}/models/{model.id}")

    # ══════════════════════════════════════════════════════════
    # PHASE 2: Create Configuration Tracking ALL Files
    # ══════════════════════════════════════════════════════════
    print(f"\n{'=' * 60}")
    print("PHASE 2: Create Configuration with All Tracked Files")
    print("=" * 60)

    tracked_files = [
        NewTrackedFile(file_id=readme_file_id, specifier_type=TrackedFileSpecifierType.LATEST),
    ]
    for fname, info in input_models.items():
        tracked_files.append(
            NewTrackedFile(file_id=info["file_id"], specifier_type=TrackedFileSpecifierType.LATEST)
        )

    config = client.create_configuration(
        system_id=system_id,
        new_system_configuration=NewSystemConfiguration(
            name="Baseline — All Modelica inputs uploaded",
            tracked_files=tracked_files,
        ),
    )
    current_config_id = str(config.id)
    current_tracked = list(tracked_files)
    print(f"  Config: {current_config_id} ({len(tracked_files)} tracked files)")

    # Baseline snapshot
    make_snapshot(client, current_config_id,
                  "Baseline — README + all Modelica models uploaded",
                  "baseline", "System initialized with all inputs before any jobs")

    # Update README with inputs listed
    version_num = 2
    version_log.append("All Modelica input models uploaded")

    input_table = ""
    for fname, info in input_models.items():
        input_table += f"| {fname} | {PLATFORM}/models/{info['model_id']} |\n"

    readme_path.write_text(
        f"# modelica-module — Modelica Model Analysis\n\n"
        f"**System:** [{system_url}]({system_url})\n"
        f"**Module:** @istari:modelica-module v1.0.0\n"
        f"**Domain:** System Simulation — Modelica Language\n\n"
        f"## Inputs\n\n"
        f"| Model | Link |\n|-------|------|\n{input_table}\n"
        f"## Status\n\n| Step | Status |\n|------|--------|\n"
        f"| System created | DONE |\n| All files uploaded | DONE |\n"
        f"| ParseModelica | PENDING |\n| ExtractComponents | PENDING |\n"
        f"| ExtractConnections | PENDING |\n| ExtractParameters | PENDING |\n"
        f"| CompareModels | PENDING |\n\n"
        f"## Version History\n\n| Ver | Change |\n|-----|--------|\n"
        f"| v1 | Initial setup |\n| v2 | All inputs uploaded |\n"
    )
    client.update_model(model_id=readme_id, path=str(readme_path),
                        version_name="v2 — All Modelica input models uploaded")

    # ══════════════════════════════════════════════════════════
    # PHASE 3: Run Each Function
    # ══════════════════════════════════════════════════════════
    dc_motor = input_models["dc_motor.mo"]
    dc_motor_v2 = input_models["dc_motor_v2.mo"]
    smd = input_models.get("spring_mass_damper.mo")

    functions = [
        {
            "name": "ParseModelica", "key": "@istari:ParseModelica",
            "model_id": dc_motor["model_id"], "sources": None,
            "desc": "Parse the DC Motor model into an AST/structural summary",
        },
        {
            "name": "ExtractComponents", "key": "@istari:ExtractComponents",
            "model_id": dc_motor["model_id"], "sources": None,
            "desc": "Extract component declarations (resistor, inductor, inertia)",
        },
        {
            "name": "ExtractConnections", "key": "@istari:ExtractConnections",
            "model_id": dc_motor["model_id"], "sources": None,
            "desc": "Extract connect() equations between components",
        },
        {
            "name": "ExtractParameters", "key": "@istari:ExtractParameters",
            "model_id": dc_motor["model_id"], "sources": None,
            "desc": "Extract parameter declarations with types, defaults, units",
        },
        {
            "name": "CompareModels", "key": "@istari:CompareModels",
            "model_id": dc_motor["model_id"],
            "sources": [
                NewSource(revision_id=dc_motor["rev_id"], relationship_identifier="input_model"),
                NewSource(revision_id=dc_motor_v2["rev_id"], relationship_identifier="second_model"),
            ],
            "desc": "Diff DC Motor v1 vs v2 — detect parameter changes, added capacitor",
        },
    ]

    for func in functions:
        fname = func["name"]
        fkey = func["key"]
        print(f"\n{'=' * 60}")
        print(f"FUNCTION: {fname}")
        print("=" * 60)

        # Pre-job snapshot
        make_snapshot(client, current_config_id,
                      f"Pre-job — about to run {fname}",
                      f"pre-{fname.lower()}", f"About to run {fname}")

        # Submit job
        print(f"  Submitting {fkey} (agent: {AGENT_ID[:12]}...)...")
        try:
            job_kwargs = dict(
                model_id=func["model_id"], function=fkey,
                assigned_agent_id=AGENT_ID,
                description=f"Platform E2E validation: {fname} — {func['desc']}",
            )
            if func["sources"]:
                job_kwargs["sources"] = func["sources"]
            job = client.add_job(**job_kwargs)
            job_id = str(job.id)
            print(f"  Job: {PLATFORM}/jobs/{job_id}")
        except Exception as e:
            print(f"  SUBMIT ERROR: {e}")
            job_results.append({
                "function": fkey, "name": fname, "status": "SUBMIT_ERROR",
                "job_id": None, "artifacts": [], "duration": 0, "timeline": "",
                "summary": f"Submit failed: {e}",
            })
            continue

        # Poll for completion (15s intervals, 300s timeout)
        print(f"  Waiting...", end="", flush=True)
        start = time.time()
        final_status = "TIMEOUT"
        timeline_str = ""

        while time.time() - start < 300:
            j = client.get_job(job_id)
            d = j.to_dict()
            hist = d.get("status_history", [])
            if hist:
                latest = str(hist[-1].get("name", "")).upper()
                if "COMPLETED" in latest or "SUCCESS" in latest:
                    final_status = "COMPLETED"
                    timeline_str = " -> ".join(str(h.get("name", "")) for h in hist)
                    break
                elif "FAILED" in latest:
                    final_status = "FAILED"
                    timeline_str = " -> ".join(str(h.get("name", "")) for h in hist)
                    break
            print(".", end="", flush=True)
            time.sleep(15)

        elapsed = int(time.time() - start)
        print(f" {final_status} ({elapsed}s)")

        # Review artifacts
        artifact_details = []
        new_artifact_file_ids = []

        if final_status == "COMPLETED":
            try:
                arts = client.list_model_artifacts(model_id=func["model_id"])
                for art in arts.items:
                    afid = str(art.revision.file_id) if hasattr(art, 'revision') and art.revision else None
                    detail = {
                        "id": str(art.id), "name": str(art.name or ""),
                        "size": art.size if hasattr(art, 'size') else 0,
                        "link": f"{PLATFORM}/artifacts/{art.id}",
                        "file_id": afid,
                        "content": None,
                    }
                    # Read JSON content
                    if str(art.name).endswith('.json'):
                        try:
                            detail["content"] = json.loads(art.read_text())
                        except Exception:
                            pass
                    artifact_details.append(detail)
                    if afid:
                        new_artifact_file_ids.append(afid)
                    print(f"  Artifact: {detail['name']} ({detail.get('size', '?')} bytes)")
            except Exception as e:
                print(f"  Artifact listing error: {e}")

        job_results.append({
            "function": fkey, "name": fname, "status": final_status,
            "job_id": job_id, "artifacts": artifact_details,
            "duration": elapsed, "timeline": timeline_str,
            "desc": func["desc"],
        })

        # Create NEW configuration with artifacts tracked
        existing_file_ids = {tf.file_id for tf in current_tracked}
        if new_artifact_file_ids:
            for afid in new_artifact_file_ids:
                if afid not in existing_file_ids:
                    current_tracked.append(
                        NewTrackedFile(file_id=afid, specifier_type=TrackedFileSpecifierType.LATEST)
                    )
                    existing_file_ids.add(afid)
            try:
                new_config = client.create_configuration(
                    system_id=system_id,
                    new_system_configuration=NewSystemConfiguration(
                        name=f"After {fname} — {len(current_tracked)} files",
                        tracked_files=current_tracked,
                    ),
                )
                current_config_id = str(new_config.id)
                print(f"  New config: {current_config_id} ({len(current_tracked)} tracked files)")
            except Exception as e:
                print(f"  Config creation failed: {e}")

        # Post-job snapshot
        make_snapshot(client, current_config_id,
                      f"Post-{fname} — {final_status}, {len(artifact_details)} artifacts",
                      f"post-{fname.lower()}", f"{fname} {final_status}")

        # Update README with results
        version_num += 1
        version_log.append(f"Results from {fname} ({final_status})")

        # Rebuild README
        status_rows = "| System created | DONE |\n| All files uploaded | DONE |\n"
        for jr in job_results:
            status_rows += f"| {jr['name']} | {jr['status']} ({jr.get('duration',0)}s) |\n"
        for f2 in functions:
            if not any(jr['name'] == f2['name'] for jr in job_results):
                status_rows += f"| {f2['name']} | PENDING |\n"

        results_sections = ""
        for jr in job_results:
            results_sections += (
                f"\n### {jr['name']}\n\n"
                f"**Job:** [{jr['job_id'][:8] if jr['job_id'] else 'N/A'}...]({PLATFORM}/jobs/{jr['job_id']})\n"
                f"**Status:** {jr['status']} | **Duration:** {jr.get('duration',0)}s\n\n"
            )
            if jr['artifacts']:
                results_sections += "| Artifact | Size | Link |\n|----------|------|------|\n"
                for a in jr['artifacts']:
                    results_sections += f"| {a['name']} | {a.get('size','?')}B | [{a['id'][:8]}...]({a['link']}) |\n"
                results_sections += "\n"

        ver_table = ""
        for i, v in enumerate(version_log):
            ver_table += f"| v{i+1} | {v} |\n"

        readme_path.write_text(
            f"# modelica-module — Modelica Model Analysis\n\n"
            f"**System:** [{system_url}]({system_url})\n"
            f"**Module:** @istari:modelica-module v1.0.0\n"
            f"**Domain:** System Simulation — Modelica Language\n\n"
            f"## Inputs\n\n| Model | Link |\n|-------|------|\n{input_table}\n"
            f"## Status\n\n| Step | Status |\n|------|--------|\n{status_rows}\n"
            f"## Results\n{results_sections}\n"
            f"## Version History\n\n| Ver | Change |\n|-----|--------|\n{ver_table}\n"
        )
        client.update_model(model_id=readme_id, path=str(readme_path),
                            version_name=f"v{version_num} — Results from {fname}")

        # Documented snapshot
        make_snapshot(client, current_config_id,
                      f"Documented — {fname} results in README",
                      f"documented-{fname.lower()}", f"README updated with {fname} results")

    # ══════════════════════════════════════════════════════════
    # PHASE 4: Final Summary + Report
    # ══════════════════════════════════════════════════════════
    print(f"\n{'=' * 60}")
    print("PHASE 4: Final Summary")
    print("=" * 60)

    completed = sum(1 for r in job_results if r["status"] == "COMPLETED")
    failed = sum(1 for r in job_results if r["status"] != "COMPLETED")

    # Save run_report.json for AI README rewrite
    run_report = {
        "module": "@istari:modelica-module",
        "module_version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
        "system_id": system_id,
        "system_url": system_url,
        "readme_model_id": readme_id,
        "readme_path": str(readme_path),
        "final_config_id": current_config_id,
        "agent_id": AGENT_ID,
        "functions_tested": [],
        "input_models": [],
        "summary": {
            "total": len(functions),
            "completed": completed,
            "failed": failed,
            "tracked_files": len(current_tracked),
            "version_num": version_num,
        },
    }

    for fname_key, info in input_models.items():
        run_report["input_models"].append({
            "name": fname_key, "model_id": info["model_id"],
        })

    for jr in job_results:
        func_entry = {
            "name": jr["name"],
            "function_key": jr["function"],
            "status": jr["status"],
            "job_id": jr.get("job_id"),
            "job_url": f"{PLATFORM}/jobs/{jr.get('job_id')}" if jr.get("job_id") else None,
            "duration_seconds": jr.get("duration", 0),
            "timeline": jr.get("timeline", ""),
            "description": jr.get("desc", ""),
            "artifacts": jr.get("artifacts", []),
        }
        run_report["functions_tested"].append(func_entry)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = RESULTS_DIR / "run_report.json"
    report_path.write_text(json.dumps(run_report, indent=2))
    print(f"\n  Run report saved: {report_path}")

    # Save system URL
    url_path = RESULTS_DIR / "system_url.txt"
    url_path.write_text(system_url + "\n")
    print(f"  System URL saved: {url_path}")

    # ── FINAL CONSOLE REPORT ──
    print(f"\n{'=' * 60}")
    print(f"SYSTEM URL: {system_url}")
    print(f"{'=' * 60}")
    print(f"Functions: {len(functions)} | COMPLETED: {completed} | FAILED: {failed}")
    print(f"Tracked files: {len(current_tracked)} | README versions: {version_num}")

    return system_url, run_report


if __name__ == "__main__":
    url, report = main()
    print(f"\n\nFINAL SYSTEM LINK: {url}")
