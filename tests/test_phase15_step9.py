import json, os, time
import pytest
from python.production_state_quarantine import *

def test_corrupt_json_is_snapshotted_without_deleting_source(tmp_path):
    p=tmp_path/'bad.json'; raw=b'{"broken":'; p.write_bytes(raw)
    q=tmp_path/'q'
    with pytest.raises(ProductionStateQuarantineError): validate_or_quarantine_json(p, expected_type=dict, quarantine_root=q)
    assert p.read_bytes()==raw
    copies=list(q.rglob('bad.json')); assert len(copies)==1 and copies[0].read_bytes()==raw
    manifest=json.loads((copies[0].parent/'manifest.json').read_text()); assert manifest['source_preserved'] is True and len(manifest['sha256'])==64

def test_valid_json_is_not_quarantined(tmp_path):
    p=tmp_path/'ok.json'; p.write_text('{"x":1}')
    assert validate_or_quarantine_json(p, expected_type=dict)=={'x':1}
    assert not (tmp_path/'q').exists()

def test_stale_artifact_detection(tmp_path):
    p=tmp_path/'state.json.tmp'; p.write_text('x'); os.utime(p,(1,1))
    assert find_stale_artifacts(tmp_path, older_than_seconds=10, now=100)==[p]

def test_stale_artifact_scan_ignores_disappearing_atomic_scratch(tmp_path, monkeypatch):
    from python import production_state_quarantine as quarantine

    scratch = tmp_path / ".phase16_monitoring_state.json.writer.tmp"
    scratch.write_text("{}", encoding="utf-8")

    real_stat = quarantine.Path.stat
    calls = {"scratch": 0}

    def racing_stat(path, *args, **kwargs):
        result = real_stat(path, *args, **kwargs)
        if path == scratch:
            calls["scratch"] += 1
            if calls["scratch"] == 1:
                scratch.unlink()
        return result

    monkeypatch.setattr(quarantine.Path, "stat", racing_stat)
    assert quarantine.find_stale_artifacts(
        tmp_path,
        older_than_seconds=-1,
    ) == []
