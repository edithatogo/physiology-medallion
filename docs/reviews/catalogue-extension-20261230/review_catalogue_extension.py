from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib, json, os, subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

CANDIDATE=Path("/workspace/scratch/ac2afa90f0c3/physiology-catalogue-extension")
HANDOFF=Path("/workspace/scratch/ac2afa90f0c3/catalogue-extension-validation-20261230")
EVIDENCE=Path("/workspace/scratch/ac2afa90f0c3/physiology-medallion")
OUT=Path(__file__).parent
BASE="36c643f254608abc9daac1ea901b36a2dc9e5916"
REV="0fe2920526b72c99313f50d81e1d3d11ce665999"
PRIMARY="discovery/primary-evidence/additional-sources.json"
def sha(raw): return hashlib.sha256(raw).hexdigest()
def git(*args,cwd=CANDIDATE): return subprocess.check_output(["git",*args],cwd=cwd)
def read(path): return json.loads(path.read_bytes())
h=read(HANDOFF/"handoff.json")
assert git("rev-parse","HEAD").decode().strip()==h["base_commit"]==BASE
paths={e["path"] for e in h["changed_files"]}
assert paths=={"catalogue/sources.json","catalogue/primary-evidence-integration-20261230.json","tests/test_catalogue.py"}
assert set(git("diff","--name-only","HEAD").decode().splitlines())==paths
for e in h["changed_files"]:
    raw=(CANDIDATE/e["path"]).read_bytes()
    assert sha(raw)==e["sha256"] and len(raw)==e["bytes"]
patch=(HANDOFF/h["patch"]).read_bytes()
assert sha(patch)==h["patch_sha256"]
assert git("diff","--binary","HEAD")==patch
for e in h["artifacts"]:
    raw=(HANDOFF/e["path"]).read_bytes()
    assert sha(raw)==e["sha256"] and len(raw)==e["bytes"]
assert sha((HANDOFF/h["validation_receipt"]).read_bytes())==h["validation_receipt_sha256"]
integration=read(CANDIDATE/"catalogue/primary-evidence-integration-20261230.json")
base_raw=git("show",BASE+":catalogue/sources.json")
base=json.loads(base_raw)
current=read(CANDIDATE/"catalogue/sources.json")
assert sha(base_raw)==integration["baseline_catalogue_sha256"]
assert sha((CANDIDATE/"catalogue/sources.json").read_bytes())==integration["canonical_catalogue_sha256"]
old={e["id"]:e for e in base["sources"]}
new={e["id"]:e for e in current["sources"]}
assert len(old)==30 and len(new)==len(current["sources"])==42
assert all(new[k]==v for k,v in old.items())
assert {k for k in set(base)|set(current) if k!="sources" and base.get(k)!=current.get(k)}=={"catalogue_version","total_sources"}
assert current["total_sources"]==42
assert Counter(e["source_type"] for e in new.values())=={"dataset":39,"publication_only":3}
primary_raw=git("show",REV+":"+PRIMARY,cwd=EVIDENCE)
assert sha(primary_raw)==integration["primary_evidence_sha256"]
primary=json.loads(primary_raw)
assert set(new)-set(old)=={e["id"] for e in primary["sources"]}==set(integration["added_ids"])
assert len(primary["sources"])==12
identities=defaultdict(set)
for e in current["sources"]:
    u=urlsplit(e["canonical_url"])
    tokens={"url:"+u.scheme.lower()+"://"+u.netloc.lower()+unquote(u.path).rstrip("/")}
    if u.hostname in {"doi.org","dx.doi.org"}:
        tokens.add("id:"+unquote(u.path).lstrip("/").lower())
    for v in e.get("identifiers",[]):
        if isinstance(v,str):
            v=v.strip().lower()
            for prefix in ("https://doi.org/","http://doi.org/","doi:"):
                if v.startswith(prefix): v=v[len(prefix):]
            tokens.add("id:"+v)
    for token in tokens: identities[token].add(e["id"])
collisions={k:sorted(v) for k,v in identities.items() if len(v)>1}
assert not collisions, collisions
allowed={"evidence","eligible_research_tasks","candidate_research_tasks","task_eligibility","pairing_verification","metadata_lineage"}
metadata=[]
changed={}
for source in primary["sources"]:
    e=new[source["id"]]
    delta={k for k in set(source)|set(e) if source.get(k)!=e.get(k)}
    assert delta<=allowed
    changed[e["id"]]=sorted(delta)
    assert e["rights_disposition"]==source["rights_disposition"] and e["admission"]==source["admission"]
    assert e["admission"]["analysis"]["status"]==e["admission"]["publication"]["status"]=="not_admitted"
    assert e["bytes_acquired"]==0 and e["object_integrity"]=="not_verified"
    assert e["pairing"]==source["pairing"]
    pairing=("Source-described synthetic alignment; no observed participant/session pairing." if e["id"]=="scamps-synthetic"
        else "Source description only; not independently verified against acquired recordings or clocks.")
    assert e["pairing_verification"]==pairing
    if "eligible_research_tasks" in source:
        assert "eligible_research_tasks" not in e
        assert source["eligible_research_tasks"]==e["candidate_research_tasks"]
        assert e["task_eligibility"]=="Prospective research candidates only; task-specific analytical admission remains unestablished."
    assert len(source["evidence"])==len(e["evidence"])
    for prior,after in zip(source["evidence"],e["evidence"]):
        norm=dict(after)
        if "preserved_metadata_path" in prior:
            p="discovery/primary-evidence/"+prior["preserved_metadata_path"]
            assert norm["preserved_metadata_path"]==p
            norm["preserved_metadata_path"]=prior["preserved_metadata_path"]
            assert norm.pop("preserved_metadata_revision")==REV
            assert norm.pop("preserved_metadata_url")=="https://github.com/edithatogo/physiology-medallion/blob/"+REV+"/"+p
            raw=git("show",REV+":"+p,cwd=EVIDENCE)
            assert sha(raw)==prior["sha256"]
            metadata.append({"path":p,"sha256":sha(raw),"bytes":len(raw)})
        assert norm==prior
    assert e["metadata_lineage"]=={
        "source_catalogue_url":"https://github.com/edithatogo/physiology-medallion/blob/"+REV+"/"+PRIMARY,
        "source_catalogue_sha256":sha(primary_raw),"source_record_id":source["id"]}
assert len(metadata)==11
assert {x["path"]:x["sha256"] for x in metadata}=={x["path"]:x["sha256"] for x in integration["preserved_metadata_bindings"]}
added=[new[x["id"]] for x in primary["sources"]]
acquisition=Counter(x["admission"]["acquisition"]["status"] for x in added)
assert acquisition=={"conditionally_eligible":8,"blocked":4}
assert {x["id"] for x in added if x["admission"]["acquisition"]["status"]=="blocked"}=={"pure-rppg","ibvp-rgb-thermal","scamps-synthetic","bed-bcg-carlson"}
assert [x["id"] for x in new.values() if x.get("pairing")=="synthetic_relationship"]==["scamps-synthetic"]
assert new["scamps-synthetic"]["participant_count"]==0
assert new["scamps-synthetic"]["rights_disposition"]["commercial_use"]=="prohibited_for_Data_and_Results"
checks=[]
commands=[
    ["python","scripts/validate_catalogue.py"],
    ["python","-m","unittest","discover","-s","tests","-p","test_catalogue.py","-v"],
    ["git","diff","--check","HEAD"],
    ["git","apply","--reverse","--check",str(HANDOFF/h["patch"])]]
for i,command in enumerate(commands):
    r=subprocess.run(command,cwd=CANDIDATE,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"),capture_output=True)
    raw=r.stdout+r.stderr
    log=OUT/("check-"+str(i+1)+".log")
    log.write_bytes(raw)
    checks.append({"command":command,"exit_code":r.returncode,"log":log.name,"sha256":sha(raw)})
    assert r.returncode==0,raw.decode()
for e in h["changed_files"]:
    assert sha((CANDIDATE/e["path"]).read_bytes())==e["sha256"]
receipt={
    "schema_version":1,"reviewer":"/root/standards_reconciliation","reviewed_at_utc":datetime.now(timezone.utc).isoformat(),
    "decision":"accepted_for_metadata_integration_with_declared_limits","blocking_findings":[],
    "base_revision":BASE,"primary_evidence_revision":REV,"primary_evidence_sha256":sha(primary_raw),
    "patch_sha256":sha(patch),"candidate_files":h["changed_files"],"handoff_sha256":sha((HANDOFF/"handoff.json").read_bytes()),
    "checks":checks,"original_source_records_unchanged":30,
    "catalogue_counts":{"entries":42,"dataset_descriptions":39,"publication_only":3,"synthetic_descriptions":1},
    "cross_source_identifier_collisions":collisions,
    "addition_admissions":{"metadata_admitted":12,**dict(acquisition),"analysis_not_admitted":12,"publication_not_admitted":12},
    "source_rights_and_admissions_unchanged":12,"preserved_metadata":metadata,"transformed_fields":changed,
    "scope":"Independent frozen metadata transformation review and focused synthetic catalogue contracts; no new primary-source scientific verification or source acquisition.",
    "candidate_modified":False,"physiological_analysis_executed":False,"payloads_acquired":0,
    "remaining_gates":["Receiving CI","Protected integration","Source-specific acquisition/object integrity/privacy","Task-specific analytical qualification","Publication eligibility"],
    "limitations":["Exact identity checks do not establish unique cohorts or participant independence.",
        "Pairing remains source-described and unverified against recordings and clocks.",
        "Conditional acquisition eligibility does not admit data or release weights.",
        "Preserved baseline acquisition counters remain historical discovery metadata; execution receipts and readiness govern current acquisition."]}
(OUT/"receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
print(json.dumps({"decision":receipt["decision"],"counts":receipt["catalogue_counts"],"admissions":receipt["addition_admissions"],
    "checks_passed":len(checks),"metadata_hashes_verified":len(metadata),"candidate_unchanged":True},indent=2))

