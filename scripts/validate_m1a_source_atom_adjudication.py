#!/usr/bin/env python3
"""Expand and validate the compact M1-A source-atom adjudication CSV.

The compact CSV is a run-length overlay on a SHA-256-pinned diagnostic. Each
inclusive atom-index range addresses source_atom_accounting.atoms within one
fixture. The expanded CSV restores all P2 identity and evidence fields from the
diagnostic. Standard library only.
"""
from __future__ import annotations
import argparse, csv, gzip, hashlib, io, json, sys, zipfile
from collections import Counter, defaultdict
from pathlib import Path

FIELDS = ["fixture", "observation_id", "kind", "disposition", "outcome_id", "reason",
          "p2_identity_key", "source_address_id", "evidence_location", "nested_path",
          "coordinate_space", "bounds", "text"]

def sha(data: bytes) -> str: return hashlib.sha256(data).hexdigest()

class ValidationError(RuntimeError): pass

def load_diagnostic(path: Path):
    raw = path.read_bytes()
    payload = gzip.decompress(raw) if path.suffix == ".gz" else raw
    return json.loads(payload), raw, payload

def json_cell(value):
    return "" if value is None else json.dumps(value, ensure_ascii=False, separators=(",", ":"))

def walk(value, path, label):
    current = value
    for part in path:
        try: current = current[int(part)] if isinstance(current, list) else current[str(part)]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ValidationError(f"{label}: cannot resolve {part!r}: {exc}") from exc
    return current

def atom_value(evidence, atom):
    loc = atom["evidence_location"]
    if loc["section"] == "mapper_input": root = evidence["mapper_input"]
    elif loc["section"] == "page_observations": root = evidence["page_observations"]
    else: raise ValidationError(f"unsupported evidence section {loc['section']!r}")
    parts = [p for p in loc["path"].strip("/").split("/") if p]
    return walk(walk(root, parts, atom["observation_id"]), atom["nested_path"], atom["observation_id"])

def expand(mapping_path, diagnostic, diagnostic_raw, diagnostic_payload, summary):
    compact = mapping_path.read_bytes()
    meta = summary["compact_mapping"]
    if sha(compact) != meta["sha256"]: raise ValidationError("compact mapping SHA-256 mismatch")
    if len(compact) != meta["size_bytes"]: raise ValidationError("compact mapping size mismatch")
    # Hash the original serialized payload, not the parsed diagnostic mapping.
    if (
        sha(diagnostic_raw) != meta["diagnostic_sha256"]
        and sha(diagnostic_payload) != meta["diagnostic_sha256_uncompressed"]
    ):
        raise ValidationError("compact mapping is pinned to a different diagnostic SHA-256")
    reader = csv.DictReader(io.StringIO(compact.decode("utf-8"), newline=""))
    expected = {"fixture", "atom_start", "atom_end", "disposition", "outcome_id", "reason"}
    if reader.fieldnames is None or not expected.issubset(reader.fieldnames): raise ValidationError("compact CSV header mismatch")
    grouped = defaultdict(list)
    for row in reader: grouped[row["fixture"]].append(row)
    fixtures = diagnostic["fixtures"]
    names = [f["fixture"] for f in fixtures]
    if list(grouped) != names: raise ValidationError("compact CSV fixture order differs from diagnostic")
    rows = []
    for fixture in fixtures:
        name = fixture["fixture"]; atoms = fixture["source_atom_accounting"]["atoms"]
        next_index = 0
        for run in grouped[name]:
            try: start, end = int(run["atom_start"]), int(run["atom_end"])
            except ValueError as exc: raise ValidationError(f"{name}: invalid atom range") from exc
            if start != next_index or end < start or end >= len(atoms): raise ValidationError(f"{name}: gap/overlap/out-of-range run {start}-{end}")
            disposition, owner, reason = run["disposition"], run["outcome_id"], run["reason"]
            if not reason: raise ValidationError(f"{name}: empty reason")
            for index in range(start, end + 1):
                atom = atoms[index]
                rows.append({"fixture":name,"observation_id":atom["observation_id"],"kind":atom["kind"],
                    "disposition":disposition,"outcome_id":owner,"reason":reason,
                    "p2_identity_key":json_cell(atom["p2_identity_key"]),"source_address_id":atom["source_address_id"],
                    "evidence_location":json_cell(atom["evidence_location"]),"nested_path":json_cell(atom["nested_path"]),
                    "coordinate_space":atom.get("coordinate_space") or "","bounds":json_cell(atom.get("bounds")),
                    "text":atom.get("text") or ""})
            next_index = end + 1
        if next_index != len(atoms): raise ValidationError(f"{name}: runs cover {next_index} of {len(atoms)} atoms")
    if sum(len(v) for v in grouped.values()) != meta["run_count"]: raise ValidationError("compact run count mismatch")
    return rows

def expanded_csv(rows):
    out=io.StringIO(newline=""); writer=csv.DictWriter(out,fieldnames=FIELDS,lineterminator="\n")
    writer.writeheader();writer.writerows(rows);return out.getvalue().encode("utf-8")

def owner_bbox(rows, fixture, owner):
    boxes=[json.loads(r["bounds"]) for r in rows if r["fixture"]==fixture and r["outcome_id"]==owner and r["disposition"]=="assigned_to_outcome" and r["bounds"]]
    if not boxes: raise ValidationError(f"{fixture}: owner {owner} has no bounded atoms")
    return min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)

def non_crossing(rows, fixture, owners):
    boxes={o:owner_bbox(rows,fixture,o) for o in owners}
    for i,left in enumerate(owners):
        for right in owners[i+1:]:
            a,b=boxes[left],boxes[right]
            dx=max(0.0,min(a[2],b[2])-max(a[0],b[0]));dy=max(0.0,min(a[3],b[3])-max(a[1],b[1]))
            if dx*dy>1e-6: raise ValidationError(f"{fixture}: owner envelopes overlap: {left}/{right}")

def validate(rows, diagnostic, diagnostic_raw, summary, archives_path):
    counts=Counter(r["disposition"] for r in rows); ids=[r["observation_id"] for r in rows]
    if len(ids)!=len(set(ids)): raise ValidationError("duplicate observation IDs")
    if counts.get("unresolved",0): raise ValidationError("unresolved atoms remain")
    accounting=summary["accounting"]
    if len(rows)!=accounting["source_atom_count"] or len(ids)!=accounting["unique_observation_ids"]: raise ValidationError("summary atom/identity count mismatch")
    if dict(sorted(counts.items()))!=accounting["disposition_counts"]: raise ValidationError("summary disposition counts mismatch")
    outcomes={f["fixture"]:{o["id"]:o.get("status") for o in f["outcome_contract"].get("downstream_outcomes",[])} for f in diagnostic["fixtures"]}
    for r in rows:
        assigned=r["disposition"]=="assigned_to_outcome"
        if assigned!=bool(r["outcome_id"]): raise ValidationError(f"{r['observation_id']}: disposition/owner mismatch")
        if assigned:
            status=outcomes[r["fixture"]].get(r["outcome_id"])
            if status is None or status=="ambiguous": raise ValidationError(f"{r['fixture']}: undeclared or ambiguous owner {r['outcome_id']}")
    source_checks=capture_checks=locator_checks=0
    by_fixture=defaultdict(list)
    for r in rows:by_fixture[r["fixture"]].append(r)
    with zipfile.ZipFile(archives_path) as archive:
        names=set(archive.namelist())
        for f in diagnostic["fixtures"]:
            name=f["fixture"];local=by_fixture[name];atoms=f["source_atom_accounting"]["atoms"];atom_by_id={a["observation_id"]:a for a in atoms}
            if {r["observation_id"] for r in local}!=set(atom_by_id):raise ValidationError(f"{name}: atom inventory mismatch")
            source_sha=f["outcome_contract"]["source_sha256"];source_path=f"archives/admitted/{name[:-4]}/{source_sha}.source"
            if source_path not in names or sha(archive.read(source_path))!=source_sha:raise ValidationError(f"{name}: source PDF hash mismatch")
            source_checks+=1;evidence_list=[]
            if len(f["captures"])!=2:raise ValidationError(f"{name}: expected two captures")
            for number,capture in enumerate(f["captures"],1):
                prefix=f"archives/{name[:-4]}/capture-{number}/";eb=archive.read(prefix+"evidence.json");manifest=json.loads(archive.read(prefix+"manifest.json"));ev=json.loads(eb)
                if sha(eb)!=capture["evidence_sha256"] or sha(eb)!=manifest["evidence_sha256"]:raise ValidationError(f"{name}: capture evidence hash mismatch")
                if manifest["source_identity"]["sha256"]!=source_sha or ev["mapper_input"]["source_sha256"]!=source_sha:raise ValidationError(f"{name}: capture source hash mismatch")
                evidence_list.append(ev);capture_checks+=1
            for r in local:
                a=atom_by_id[r["observation_id"]]
                for key in ("kind","source_address_id"):
                    if r[key]!=a[key]:raise ValidationError(f"{name}/{r['observation_id']}: {key} mismatch")
                for key in ("p2_identity_key","evidence_location","nested_path","bounds"):
                    if (json.loads(r[key]) if r[key] else None)!=a.get(key):raise ValidationError(f"{name}/{r['observation_id']}: {key} mismatch")
                if r["coordinate_space"]!=(a.get("coordinate_space") or "") or r["text"]!=(a.get("text") or ""):raise ValidationError(f"{name}/{r['observation_id']}: coordinate/text mismatch")
                if atom_value(evidence_list[0],a)!=atom_value(evidence_list[1],a):raise ValidationError(f"{name}/{r['observation_id']}: capture locator disagreement")
                locator_checks+=1
            occ=defaultdict(list)
            for r in local:
                if r["kind"]=="image_occurrence":
                    node=atom_value(evidence_list[0],atom_by_id[r["observation_id"]]);occ[node.get("payload",{}).get("asset_sha256")].append(r)
            for r in local:
                if r["kind"]!="image_resource":continue
                node=atom_value(evidence_list[0],atom_by_id[r["observation_id"]]);refs=occ.get(node.get("payload",{}).get("asset_sha256"),[])
                owners={x["outcome_id"] for x in refs if x["disposition"]=="assigned_to_outcome"};nonassigned=any(x["disposition"]!="assigned_to_outcome" for x in refs)
                if r["disposition"]=="assigned_to_outcome" and (owners!={r["outcome_id"]} or nonassigned):raise ValidationError(f"{name}: image-resource owner/reference mismatch")
                if r["disposition"]=="ambiguous" and len(owners)<2 and not nonassigned:raise ValidationError(f"{name}: unsupported ambiguous image resource")
                if r["disposition"]=="excluded" and owners:raise ValidationError(f"{name}: excluded resource has assigned occurrences")
    non_crossing(rows,"a2_p09.pdf",["table_m","table_n","table_o","table_p"])
    non_crossing(rows,"a2_p19.pdf",["table_jj","table_kk","table_ll"])
    non_crossing(rows,"t_periodic.pdf",["main_periodic_grid","lanthanide_series","actinide_series"])
    worksheet=[r for r in rows if r["fixture"]=="e_equations.pdf" and r["disposition"]=="ambiguous" and r["kind"]=="drawing_component" and "Frame component of the Big Ideas / Details panel" in r["reason"]]
    shared=[r for r in rows if r["fixture"]=="e_equations.pdf" and r["disposition"]=="ambiguous" and r["kind"]=="image_resource"]
    periodic=[r for r in rows if r["fixture"]=="t_periodic.pdf" and r["disposition"]=="ambiguous" and "Separator drawing spans detached periodic-table components" in r["reason"]]
    if (len(worksheet),len(shared),len(periodic))!=(3,13,81):raise ValidationError("fixture-specific ambiguous decisions changed")
    edge=[r for r in rows if r["fixture"]=="t_periodic.pdf" and r["kind"]=="text_character" and ":text_span:15." in r["source_address_id"] and r["bounds"] and abs(json.loads(r["bounds"])[0]-457.38507)<0.01]
    if len(edge)!=31 or any(r["outcome_id"]!="actinide_series" for r in edge):raise ValidationError("actinide edge labels are not assigned to actinide_series")
    if any(r["outcome_id"]=="negative_table_control" for r in rows):raise ValidationError("negative_table_control owns atoms")
    return {"status":"passed","atom_count":len(rows),"unique_observation_ids":len(ids),"disposition_counts":dict(sorted(counts.items())),"source_hash_checks":source_checks,"capture_hash_checks":capture_checks,"exact_locator_checks":locator_checks}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--mapping",required=True,type=Path);p.add_argument("--summary",required=True,type=Path);p.add_argument("--diagnostic",required=True,type=Path);p.add_argument("--archives",required=True,type=Path);p.add_argument("--output-csv",type=Path);p.add_argument("--output-gzip",type=Path);a=p.parse_args()
    try:
        diagnostic,raw,payload=load_diagnostic(a.diagnostic);summary=json.loads(a.summary.read_text(encoding="utf-8"));rows=expand(a.mapping,diagnostic,raw,payload,summary);out=expanded_csv(rows)
        if sha(out)!=summary["accounting"]["csv_sha256"] or len(out)!=summary["accounting"]["csv_size_bytes"]:raise ValidationError("expanded CSV hash/size differs from summary")
        result=validate(rows,diagnostic,raw,summary,a.archives)
        if a.output_csv:a.output_csv.write_bytes(out)
        if a.output_gzip:a.output_gzip.write_bytes(gzip.compress(out,compresslevel=9,mtime=0))
        result.update({"expanded_csv_sha256":sha(out),"expanded_csv_size_bytes":len(out)});print(json.dumps(result,indent=2,sort_keys=True));return 0
    except (OSError,KeyError,TypeError,ValueError,zipfile.BadZipFile,ValidationError) as exc:
        print(f"M1-A validation FAILED: {exc}",file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
