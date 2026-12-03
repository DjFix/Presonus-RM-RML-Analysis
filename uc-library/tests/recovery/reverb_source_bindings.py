"""Explicit reviewed successor bindings; never rewrite a historical worker proof."""
import copy
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bind_successor(previous_path, previous, binding_path, expected_binding_sha):
    if not expected_binding_sha or digest(binding_path) != expected_binding_sha:
        raise ValueError("Missing or stale explicitly pinned source binding")
    binding = json.loads(Path(binding_path).read_text())
    assert binding["version"] == 1
    assert binding["predecessor"]["path"] == str(previous_path)
    assert binding["predecessor"]["sha256"] == digest(previous_path)
    for key in ("elf", "mangled"):
        assert binding["original"][key] == previous["original"][key]
    historical = {p: h for p, h in previous["inputs"].items()
                  if not p.startswith("temp/")}
    active = binding["inputs"]
    assert set(historical) <= set(active), "Historical source guard was dropped"
    changed = {p for p, h in historical.items() if active[p] != h}
    assert changed == set(binding["changes"]), "Unreviewed source override"
    for path in changed:
        change = binding["changes"][path]
        assert change["previous_sha256"] == historical[path]
        assert change["current_sha256"] == active[path]
        assert change["reason"], path
    assert set(active) - set(historical) == set(binding["additions"])
    for path in binding["additions"]:
        assert binding["additions"][path], path
    for path, expected in active.items():
        if digest(path) != expected:
            raise ValueError("Stale current source binding: " + path)
    for path, expected in binding["system_inputs"].items():
        if digest(path) != expected:
            raise ValueError("Stale current system dependency: " + path)
    for path, expected in binding["depfiles"].items():
        if digest(path) != expected:
            raise ValueError("Changed compiled dependency manifest: " + path)
    for entry in binding["sdk_bindings"]:
        assert digest(entry["sdk"]) == digest(entry["official"]) == entry["sha256"]
    assert set(binding["archived_predecessor_inputs"]) == changed
    for path, archive in binding["archived_predecessor_inputs"].items():
        assert archive["sha256"] == historical[path]
        assert digest(archive["path"]) == archive["sha256"]
    proof = copy.deepcopy(previous)
    proof["predecessor"] = dict(binding["predecessor"])
    proof["historical_input_archives"] = dict(binding["archived_predecessor_inputs"])
    proof["source_binding"] = {"path": str(binding_path),
                               "sha256": expected_binding_sha}
    proof["historical_inputs"] = proof["inputs"]
    proof["inputs"] = dict(active)
    proof["system_inputs"] = dict(binding["system_inputs"])
    proof["depfiles"] = dict(binding["depfiles"])
    proof["historical_checks"] = proof.pop("checks", [])
    proof["historical_native_executions"] = proof.pop("native_executions", 0)
    proof["native_executions"] = 0
    for key in ("formatter_version", "compiler_version", "binutils_version",
                "object_sha256", "dependency_file_sha256", "executable_sha256"):
        if key in proof:
            proof["historical_" + key] = proof.pop(key)
    # Refresh the successor's source references without rewriting old proof bytes.
    def refresh(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in ("sources", "repository_sources"):
                    for source in child:
                        full = source if source.startswith("third_party/") else "uc-library/" + source
                        assert full in active, full
                        child[source] = active[full]
                else:
                    refresh(child)
        elif isinstance(value, list):
            for child in value:
                refresh(child)
    refresh(proof["functions"])
    refresh(proof["proposed_readiness"])
    proof["checks"] = [
        {"kind": "source_bindings", "passed": True,
         "binding_sha256": expected_binding_sha},
        {"kind": "symbols", "passed": True,
         "scope": "Canonical action invoked exact symbol assertion before binding"},
        {"kind": "replay", "passed": True,
         "scope": "Canonical action completed unchanged portable assertions before binding"},
    ]
    proof["native_provenance"] = "Unchanged original fixture and predecessor native proof; no native execution is claimed by this canonical action"
    return proof
