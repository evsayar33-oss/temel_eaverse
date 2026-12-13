import json
from pathlib import Path
from methods import compare_methods,METHODS
from forward import QUALIFICATION_VERSION
from storage import iter_records,last_record

def test_stream_and_tail_preserve_exact_results(tmp_path):
    path=tmp_path/"ledger.jsonl"
    rows=[{"method_id":METHODS[i%len(METHODS)].method_id,"signal":"WAIT","payload":"x"*100}
          for i in range(1000)]
    rows += [{"method_id":METHODS[0].method_id,"qualification_version":QUALIFICATION_VERSION,
              "signal":"LONG_CANDIDATE","asset":"A","horizon":4,"entry_ts":i*10+1,"exit_ts":i*10+2,
              "observation_id":str(i),"net_excess_return":0.001,"coverage":1.0} for i in range(5)]
    path.write_text("\n".join(json.dumps(r) for r in rows)+"\n  \n")
    assert list(iter_records(path))==rows
    assert compare_methods(iter_records(path))==compare_methods(rows)
    assert sum(r["archived_or_overlapping_records"]+r["observations"] for r in compare_methods(iter_records(path)))==len(rows)
    assert last_record(path)==rows[-1]
    big={"fingerprint":"f","payload":"ğ"*100000}
    with path.open("a",encoding="utf8") as f:f.write(json.dumps(big,ensure_ascii=False)+"\n  \n")
    assert last_record(path)==big
    path.write_text(" \n\t")
    assert last_record(path) is None
    assert last_record(tmp_path/"absent") is None


def test_immutable_compressed_observation_segments(tmp_path):
    import pytest
    from storage import append_observation,iter_observations,last_observation
    legacy=tmp_path/"observations.jsonl"
    first={"fingerprint":"old","metadata":{"observed_at":"old"}}
    legacy.write_text(json.dumps(first)+"\n")
    original=legacy.read_bytes()
    second={"fingerprint":"positive","cells":[{"payload":"same evidence "*100}]*100}
    third={"fingerprint":"negative","cells":[{"payload":"other evidence "*100}]*100}
    a=append_observation(tmp_path,second)
    b=append_observation(tmp_path,third)
    assert a.suffix==".gz" and b.suffix==".gz"
    assert a.stat().st_size<len(json.dumps(second).encode())*.75
    assert list(iter_observations(tmp_path))==[first,second,third]
    assert last_observation(tmp_path)==third
    assert legacy.read_bytes()==original
    assert a.name.startswith("000000000001-") and b.name.startswith("000000000002-")
    a.write_bytes(b"corrupt")
    with pytest.raises((ValueError,OSError,EOFError)):list(iter_observations(tmp_path))
