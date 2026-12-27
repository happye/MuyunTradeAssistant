"""Independent frozen source evaluation. Default offline; explicit one approved live case only.
No production model configuration changes. Never pass labels to the model.
"""
import argparse,hashlib,json,logging,sys,tempfile,time
from collections import Counter
from datetime import datetime
from pathlib import Path
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
sys.path.insert(0,str(ROOT))
INPUT_SHA="7e01cd58a004ca09503c69bea6cca448b5dcc69402143e0d85d4eb51180514d9"
LABEL_SHA="76f2aa29072e92747489c8931dfdb4eeeae65b3a2fb03c7240a1a8b4542ec56c"
def sha(x): return hashlib.sha256(x).hexdigest()
def load(path,digest): assert sha(path.read_bytes())==digest,path; return json.loads(path.read_bytes())
def write(path,obj): path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def original_inputs():
    data=load(D/"G7_EXTRACTION_MULTI_INPUTS.json",INPUT_SHA)
    for c in data["cases"]:
        doc=c["doc"]
        assert sha(doc["content"].encode())==c["input_sha256"]
        assert sha((doc["title"]+doc["content"]).encode())==c["native_citation_hash"]
        assert len(doc["content"])<=4000
        assert set(doc)=={"title","source","date","security_id","event_type","content"}
    return data
def verify(c,claims,as_of):
    from src.core.claim_extraction import SourceDocument,verify_claim_tiered
    doc=c["doc"]; source=SourceDocument.from_source_doc(doc)
    assert source.content_hash==c["native_citation_hash"]
    return [r.model_dump(mode="json") for r in
            [verify_claim_tiered(claim,[source],as_of=as_of) for claim in claims]]
def original_provenance(root):
    # Rebuild exact texts from original bytes and labels before either test is run.
    import G7_EXTRACTION_MULTI_FREEZE as fr
    with tempfile.TemporaryDirectory() as td:
        isolated=Path(td)
        fr.freeze(root,isolated)
        assert (isolated/"G7_EXTRACTION_MULTI_INPUTS.json").read_bytes()==(D/"G7_EXTRACTION_MULTI_INPUTS.json").read_bytes()
        assert (isolated/"G7_EXTRACTION_MULTI_LABELS.json").read_bytes()==(D/"G7_EXTRACTION_MULTI_LABELS.json").read_bytes()
BLOCKED=Counter()
def deny(event,_):
    if event in {"socket.connect","socket.getaddrinfo","subprocess.Popen"}:
        BLOCKED[event]+=1
        raise RuntimeError(f"offline blocked {event}")
def offline(args):
    sys.addaudithook(deny)
    original_provenance(args.originals)
    data=original_inputs()
    labels=load(D/"G7_EXTRACTION_MULTI_LABELS.json",LABEL_SHA)
    assert labels["input_file_sha256"]==INPUT_SHA
    # Independent grading remains separate. Only evaluate deterministic title-transcription and machine facts here.
    from src.core.claim_extraction import DeterministicExtractor
    extractor=DeterministicExtractor(); rows=[]; st=time.monotonic()
    for c in data["cases"]:
        claims=extractor.extract(c["doc"])
        checked=verify(c,claims,datetime.fromisoformat(data["as_of"]))
        rows.append({"id":c["case_id"],"input_sha256":c["input_sha256"],
          "native_results":checked,
          "claim_count":len(claims),"title_only_count":sum(x.statement==c["doc"]["title"] for x in claims),
          "numeric_claim_count":sum(x.value is not None for x in claims),
          "levels":dict(Counter(r["level"] for r in checked))})
    old_calls=extractor.calls
    for c in data["cases"]:extractor.extract(c["doc"])
    label={x["case_id"]:x for x in labels["cases"]}
    neg=[r for r in rows if not label[r["id"]]["required_facts"]]
    assert all(r["claim_count"]==r["title_only_count"] for r in rows)
    summary={"scope":"bare excerpts only, not complete operational A/B/C; no structured fields fabricated, no external requests",
       "input_sha256":INPUT_SHA,"label_sha256":LABEL_SHA,"cases":len(rows),"required_target_fact_count":sum(len(x["required_facts"]) for x in labels["cases"]),
       "claims":sum(r["claim_count"] for r in rows),"title_only_claims":sum(r["title_only_count"] for r in rows),
       "numeric_claims":sum(r["numeric_claim_count"] for r in rows),
       "factual_target_matches":0,"negative_empty_response_count":sum(r["claim_count"]==0 for r in neg),"negative_cases":len(neg),
       "native_levels":dict(Counter(x["level"] for r in rows for x in r["native_results"])),
       "cache_misses_first":old_calls,"cache_misses_after_repeat":extractor.calls,
       "blocked_external_attempts":dict(BLOCKED),"paid_provider_requests":0,"paid_tokens":0,"paid_cost":0,"cost_per_correct_fact":None,
       "elapsed_seconds":round(time.monotonic()-st,4),"human_judgment_complete":False}
    write(args.output,{"summary":summary,"rows":rows});print(json.dumps(summary,ensure_ascii=False))
def one(args):
    # This mode is a separate future authorized experiment. Output and attempted marker must be new.
    logging.disable(logging.CRITICAL)
    lock=args.output.with_suffix(".attempted")
    if lock.exists() or args.output.exists(): raise RuntimeError("attempt or output already exists")
    original_provenance(args.originals)
    data=original_inputs()
    c=next(x for x in data["cases"] if x["case_id"]==args.case)
    import src.core.claim_llm_extractor as lm
    from src.core.ai_model import estimate_messages_tokens
    from src.data.source_check import fix_curl_ssl_paths
    assert lm.CALL_MAX_TOKENS==1200 and fix_curl_ssl_paths()
    # Site/model fixed to the existing configured DeepSeek. No credential values in any output.
    x=lm.LLMClaimExtractor()
    if x._client is None or x._model!="deepseek-flash": raise RuntimeError("configured DeepSeek Flash not available")
    x._client=x._client.with_options(max_retries=0)
    http=x._client._client;http.follow_redirects=False
    assert x._client.base_url.scheme=="https" and x._client.base_url.host=="api.deepseek.com"
    attempts=[];responses=[]
    def req_hook(req):
        assert not attempts
        assert req.method=="POST" and req.url.scheme=="https" and req.url.host=="api.deepseek.com"
        assert req.url.path in ("/chat/completions","/v1/chat/completions")
        raw=json.loads(req.content)
        assert raw.get("model")=="deepseek-flash" and raw.get("max_tokens")==lm.CALL_MAX_TOKENS
        m=raw["messages"]
        # Only native messages from original doc; no benchmark labels or hints.
        assert m[0]=={"role":"system","content":lm.SYSTEM_PROMPT}
        doc=c["doc"]; meta={k:doc[k] for k in ("source","date","security_id","event_type") if doc.get(k)}
        expected=f"公告元信息: {json.dumps(meta,ensure_ascii=False)}\n标题: {doc['title']}\n公告正文:\n{doc['content']}"
        assert m[1]=={"role":"user","content":expected} and len(m)==2
        estimate=estimate_messages_tokens(m)
        assert estimate<=4000,estimate
        record={"input_sha256":c["input_sha256"],"case_id":c["case_id"],"request_model":raw["model"],
                "prompt_chars":sum(len(v["content"]) for v in m),"estimated_input_tokens":estimate,
                "output_token_cap":raw["max_tokens"],"message_sha256":sha(json.dumps(m,ensure_ascii=False,sort_keys=True).encode()),
                "thinking_disabled":raw.get("thinking")=={"type":"disabled"}}
        with lock.open("x",encoding="utf-8") as f:json.dump(record,f,ensure_ascii=False)
        attempts.append(record)
    def resp_hook(resp):
        record={"http_status":resp.status_code}
        if resp.status_code==200:
            obj=json.loads(resp.read());record["model"]=obj.get("model")
            usage=obj.get("usage") or {}
            record["usage"]={k:v for k,v in usage.items() if type(v) is int}
            for detail in ("prompt_tokens_details","completion_tokens_details"):
                fields=usage.get(detail)
                if isinstance(fields,dict):
                    record["usage"][detail]={k:v for k,v in fields.items() if type(v) is int}
            record["choices"]=[{"content":(q.get("message") or {}).get("content"),"finish_reason":q.get("finish_reason"),
                 "reasoning_chars":len((q.get("message") or {}).get("reasoning_content") or "")} for q in obj.get("choices",[])]
        responses.append(record)
    http.event_hooks={"request":[req_hook],"response":[resp_hook]}
    try:
        t=time.monotonic();claims=x.extract(c["doc"]);elapsed=time.monotonic()-t
        row={"case_id":c["case_id"],"input_sha256":c["input_sha256"],"frozen_input_sha256":INPUT_SHA,
             "actual_provider_attempts":attempts,"actual_provider_responses":responses,
             "native_results":verify(c,claims,datetime.fromisoformat(data["as_of"])),
             "native_failures":x.failures,"native_truncations":x.truncations,
             "native_usage_tokens":x.last_usage_tokens,"elapsed_seconds":round(elapsed,4),
             "human_grading":None,"actual_invoice_cost":None}
        write(args.output,row)
        print(json.dumps({"case_id":row["case_id"],"attempts":len(attempts),"statuses":[r["http_status"] for r in responses],
            "actual_usage":[r.get("usage") for r in responses],"failures":x.failures,"truncations":x.truncations},ensure_ascii=False))
    finally:x._client.close()
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["offline","one"])
    p.add_argument("--originals",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--case");p.add_argument("--explicitly-authorized-one-request",action="store_true")
    a=p.parse_args()
    if a.mode=="offline":offline(a)
    elif a.case and a.explicitly_authorized_one_request:one(a)
    else:raise SystemExit("Live mode needs a fresh one-request authorization, --case and --explicitly-authorized-one-request")
