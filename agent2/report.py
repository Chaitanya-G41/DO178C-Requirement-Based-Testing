"""Offline, non-executable inspection report over saved execution evidence."""
from html import escape

from agent1.core import atomic_json, load_json


def render(run):
    manifest = load_json(run / "manifest.json")
    results = load_json(run / "results.json") if (run / "results.json").is_file() else []
    trace = load_json(run / "traceability.json") if (run / "traceability.json").is_file() else {"gaps": []}
    analysis = load_json(run / "mcdc.json") if (run / "mcdc.json").is_file() else {}
    conditions = [c for d in analysis.get("decisions", []) for c in d["conditions"]]
    summary = {
        "run_id": manifest["run_id"], "module": manifest.get("module"),
        "declared_scope": manifest.get("scope", "Reviewed-suite execution within the source/build boundaries of config.json; not certification evidence"),
        "operational_test_approval": manifest.get("operational_test_approval"),
        "execution_status": manifest["status"], "coverage_status": manifest.get("coverage_status", "unavailable"),
        "result_counts": {status: sum(r["status"] == status for r in results) for status in ("passed", "failed", "blocked", "error")},
        "mcdc": {"layout_supported": analysis.get("layout_supported"), "observed_decisions": len(analysis.get("decisions", [])),
                 "conditions": len(conditions), "covered": sum(c["status"] == "covered" for c in conditions),
                 "note": "Counts apply only to observed MC/DC records in selected sources; zero records does not prove completeness"},
        "reported_gaps": len(trace["gaps"]), "error": manifest.get("error"),
        "scope": "Execution and measured structural evidence are distinct. Completed execution is not closed coverage, requirement adequacy, tool qualification or certification.",
        "artifacts": [name for name in ("manifest.json", "inputs.json", "config.json", "preflight.json", "results.json",
                      "coverage.json", "coverage-scoped.json", "coverage.txt", "mcdc.json", "traceability.json") if (run / name).is_file()]}
    atomic_json(run / "summary.json", summary)

    def cell(value):
        return escape(str(value))

    def table(headers, rows):
        return "<table><thead><tr>" + "".join(f"<th>{cell(h)}</th>" for h in headers) + "</tr></thead><tbody>" + "".join(
            "<tr>" + "".join(f"<td>{cell(v)}</td>" for v in row) + "</tr>" for row in rows) + "</tbody></table>"

    outcomes = table(["Test", "Requirement", "Outcome", "Reason"], [
        [r["test_id"], r["requirement_id"], r["status"], r.get("reason", "Inspect assertions in results.json")]
        for r in results])
    pairs = table(["Decision / condition", "Mapping", "Outcome", "Attributed pair"], [
        [c["condition_id"], d["mapping_status"], c["status"], ", ".join(c.get("observed_independence_pair") or [])]
        for d in analysis.get("decisions", []) for c in d["conditions"]])
    gaps = table(["Decision / test", "Status", "Explanation"], [
        [g.get("condition_id") or g.get("decision_id") or g.get("test_id") or g.get("source", "unmapped"),
         g["status"], g["explanation"]] for g in trace["gaps"]])
    artifacts = " · ".join(f'<a href="{name}">{name}</a>' for name in summary["artifacts"])
    page = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Agent 2 evidence — {cell(summary['run_id'])}</title>
<style>body{{font:16px system-ui,sans-serif;margin:2rem auto;padding:0 1rem;max-width:1200px;color:#192635;background:#fafbfc}}table{{border-collapse:collapse;width:100%;font-size:.9rem}}td,th{{border:1px solid #cbd5df;padding:.5rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}}th{{background:#e9eff5}}p{{line-height:1.6}}.note{{padding:1rem;background:#fff3d6;border-left:4px solid #9b6700}}a{{color:#064d96}}</style>
<h1>Agent 2: {cell(summary['run_id'])}</h1>
<p class="note">Run scope: {cell(summary['declared_scope'])}</p>
<p class="note">{cell(summary['scope'])}</p>
<p>Execution: <strong>{cell(summary['execution_status'])}</strong>. Coverage: <strong>{cell(summary['coverage_status'])}</strong>.<br>
Passed: {summary['result_counts']['passed']}; failed: {summary['result_counts']['failed']}; blocked: {summary['result_counts']['blocked']}; error: {summary['result_counts']['error']}.<br>
Observed MC/DC conditions: {summary['mcdc']['covered']}/{summary['mcdc']['conditions']}; reported gaps: {summary['reported_gaps']}.</p>
<p>{cell(summary['mcdc']['note'])}</p><p>{cell(summary.get('error') or '')}</p>
<h2>Saved evidence</h2><p>{artifacts}</p><h2>Test outcomes</h2>{outcomes}
<h2>MC/DC attribution</h2>{pairs}<h2>Open obligations</h2>{gaps}
<p>No script, network request or approval action is embedded in this report. Inspect artifacts.json with the verify command to check saved bytes.</p></html>'''
    (run / "report.html").write_text(page, encoding="utf-8")
    return summary
