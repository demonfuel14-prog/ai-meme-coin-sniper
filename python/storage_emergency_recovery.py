from __future__ import annotations
import hashlib, json, os, shutil, tempfile
from pathlib import Path
MIN_FREE_BYTES=64*1024*1024
MAX_COUNTERFACTUAL_RECORDS=5000
MAX_CORRUPT_HISTORY_FILES=2
def _free(p): return shutil.disk_usage(p).free
def _scratch(root):
    n=0
    for p in root.iterdir():
        if p.is_file() and ((p.name.startswith(".") and ".write-" in p.name) or p.name.endswith((".tmp",".partial",".pending"))):
            try: n+=p.stat().st_size; p.unlink()
            except OSError: pass
    return n
def _backups(root):
    """Delete only generated production-state quarantine snapshots.

    Never prune production_paper_epochs or other protected backup families.
    """
    q=root/"backups"/"production_state_quarantine"
    if not q.is_dir(): return 0
    n=0
    for p in list(q.iterdir()):
        try:
            if p.is_dir():
                n+=sum(x.stat().st_size for x in p.rglob("*") if x.is_file())
                shutil.rmtree(p)
            elif p.is_file():
                n+=p.stat().st_size
                p.unlink()
        except OSError: pass
    return n

def _compact(root):
    p=root/"phase22_counterfactual_state.json"
    if not p.is_file(): return 0
    before=p.stat().st_size
    try: s=json.loads(p.read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError): return 0
    rows=s.get("records")
    if not isinstance(rows,list): return 0
    for r in rows:
        if isinstance(r,dict) and r.get("outcome")!="pending": r.pop("price_path",None)
    if len(rows)>MAX_COUNTERFACTUAL_RECORDS:
        pending=[r for r in rows if isinstance(r,dict) and r.get("outcome")=="pending"]
        resolved=[r for r in rows if not(isinstance(r,dict) and r.get("outcome")=="pending")]
        k=max(0,MAX_COUNTERFACTUAL_RECORDS-len(pending))
        s["records"]=(resolved[-k:]+pending) if k else pending
    rows=s["records"]
    s["seen_addresses"]=sorted({str(r.get("address")) for r in rows if isinstance(r,dict) and r.get("address")})
    s["total_rejected_candidates_recorded"]=len(rows)
    s["resolved_would_win"]=sum(r.get("outcome")=="would_win" for r in rows if isinstance(r,dict))
    s["resolved_would_lose"]=sum(r.get("outcome")=="would_lose" for r in rows if isinstance(r,dict))
    s["pending"]=sum(r.get("outcome")=="pending" for r in rows if isinstance(r,dict))
    s["censored"]=sum(r.get("outcome")=="censored" for r in rows if isinstance(r,dict))
    payload=(json.dumps(s,separators=(",",":"),sort_keys=True)+"\n").encode()
    if _free(root)>len(payload)+8*1024*1024:
        fd,tmp=tempfile.mkstemp(prefix=".phase22-compact-",dir=str(root))
        try:
            with os.fdopen(fd,"wb") as h: h.write(payload); h.flush(); os.fsync(h.fileno())
            os.replace(tmp,p)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
    else:
        with p.open("wb") as h: h.write(payload); h.flush(); os.fsync(h.fileno())
    return max(0,before-p.stat().st_size)
def _repair_archive_manifest_hash(root):
    """Restore a missing archive manifest hash only after full archive validation."""
    rollover=root/"production_paper_rollover_state.json"
    if not rollover.is_file(): return None
    try:
        state=json.loads(rollover.read_text(encoding="utf-8-sig"))
        archive=Path(state.get("archive_dir",""))
        if not archive.is_absolute(): archive=root/archive
        manifest_path=archive/"manifest.json"
        hash_path=archive/"manifest.sha256"
        if hash_path.is_file(): return None
        if not manifest_path.is_file():
            listing=sorted(p.name for p in archive.iterdir()) if archive.is_dir() else []
            print(f"[storage-recovery] archive manifest missing; archive={archive} dir_exists={archive.is_dir()} files={listing}",flush=True)
            return None
        manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
        expected_names=(
            "paper_trade_history.json","simulated_execution_history.jsonl",
            "champion_challenger_history.json","champion_challenger_shadow_history.json",
            "challenger_test_state.json","strategy_proposal_history.json",
            "experiment_history.json","daily_limit_state.json","runtime_state.json","scanner_state.json",
        )
        entries=manifest.get("files")
        if manifest.get("archive_engine_version")!="production_paper_archive_v1" or not isinstance(entries,list):
            return None
        names=tuple(e.get("filename") for e in entries if isinstance(e,dict))
        if names!=expected_names: return None
        for e in entries:
            p=archive/e["filename"]
            if not p.is_file() or p.stat().st_size!=e.get("size_bytes"): return None
            h=hashlib.sha256()
            with p.open("rb") as fh:
                for chunk in iter(lambda:fh.read(1024*1024),b""): h.update(chunk)
            if h.hexdigest()!=e.get("sha256"): return None
        digest=hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        tmp=archive/".manifest.sha256.repair"
        tmp.write_text(digest+"\n",encoding="utf-8")
        os.replace(tmp,hash_path)
        print(f"[storage-recovery] restored validated archive manifest hash: {hash_path}",flush=True)
        return str(hash_path)
    except Exception as exc:
        print(f"[storage-recovery] archive hash repair skipped: {exc}",flush=True)
        return None

def _prune_old_corrupt_history(root):
    """Bound preserved corrupt-history snapshots so recovery cannot regrow the volume."""
    files=sorted(
        (p for p in root.glob("champion_challenger_history.corrupt-*.json") if p.is_file()),
        key=lambda p:p.stat().st_mtime,
        reverse=True,
    )
    removed=0
    for p in files[MAX_CORRUPT_HISTORY_FILES:]:
        try:
            removed+=p.stat().st_size
            p.unlink()
        except OSError:
            pass
    return removed

def _ensure_optional_history(root):
    p=root/"champion_challenger_history.json"
    if p.is_file(): return False
    tmp=root/".champion_challenger_history.recovery.tmp"
    tmp.write_text("[]\n",encoding="utf-8")
    os.replace(tmp,p)
    print("[storage-recovery] initialized missing optional champion/challenger history as an empty list",flush=True)
    return True

def recover_storage(data_dir):
    root=Path(data_dir); root.mkdir(parents=True,exist_ok=True); before=_free(root)
    scratch=_scratch(root); backups=0; compact=0
    if _free(root)<MIN_FREE_BYTES: backups=_backups(root)
    if _free(root)<MIN_FREE_BYTES: compact=_compact(root)
    corrupt=_preserve_corrupt_optional_history(root)
    corrupt_history_bytes_removed=_prune_old_corrupt_history(root)
    optional_history_initialized=_ensure_optional_history(root)
    archive_hash_repaired=_repair_archive_manifest_hash(root)
    return {"free_before":before,"free_after":_free(root),"scratch_bytes_removed":scratch,"backup_bytes_removed":backups,"counterfactual_bytes_removed":compact,"corrupt_history_preserved_as":corrupt,"corrupt_history_bytes_removed":corrupt_history_bytes_removed,"optional_history_initialized":optional_history_initialized,"archive_manifest_hash_repaired":archive_hash_repaired}


def _preserve_corrupt_optional_history(root):
    p=root/"champion_challenger_history.json"
    if not p.is_file(): return None
    try:
        value=json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(value,list): raise ValueError("expected list")
        return None
    except Exception as exc:
        target=root/f"champion_challenger_history.corrupt-{int(__import__('time').time())}.json"
        os.replace(p,target)
        print(f"[storage-recovery] preserved invalid optional history as {target.name}: {exc}",flush=True)
        return target.name
