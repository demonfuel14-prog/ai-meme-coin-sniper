from __future__ import annotations
import json, os, shutil, tempfile
from pathlib import Path
MIN_FREE_BYTES=64*1024*1024
MAX_COUNTERFACTUAL_RECORDS=5000
def _free(p): return shutil.disk_usage(p).free
def _scratch(root):
    n=0
    for p in root.iterdir():
        if p.is_file() and ((p.name.startswith(".") and ".write-" in p.name) or p.name.endswith((".tmp",".partial",".pending"))):
            try: n+=p.stat().st_size; p.unlink()
            except OSError: pass
    return n
def _backups(root):
    d=root/"backups"
    if not d.is_dir(): return 0
    dirs=sorted((p for p in d.iterdir() if p.is_dir()),key=lambda p:p.stat().st_mtime,reverse=True)
    n=0
    for p in dirs[1:]:
        try:
            n+=sum(x.stat().st_size for x in p.rglob("*") if x.is_file()); shutil.rmtree(p)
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
def recover_storage(data_dir):
    root=Path(data_dir); root.mkdir(parents=True,exist_ok=True); before=_free(root)
    scratch=_scratch(root); backups=0; compact=0
    if _free(root)<MIN_FREE_BYTES: backups=_backups(root)
    if _free(root)<MIN_FREE_BYTES: compact=_compact(root)
    corrupt=_preserve_corrupt_optional_history(root)
    return {"free_before":before,"free_after":_free(root),"scratch_bytes_removed":scratch,"backup_bytes_removed":backups,"counterfactual_bytes_removed":compact,"corrupt_history_preserved_as":corrupt}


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
