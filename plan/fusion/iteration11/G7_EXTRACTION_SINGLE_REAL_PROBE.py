"""One expressly authorized real DeepSeek request; no automatic reruns.

Run in the securely configured Muyun runtime, with --live-one and isolated HOME.
Only this frozen public source excerpt is sent. Request hook enforces a single
official HTTPS endpoint, no SDK retries, no redirects and the agreed budgets.
"""
import hashlib
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

FROZEN_SHA = "f78dfcde03158c76d77dfae0242e2fa12bcf0bcfbb21dc818da11d775b90725b"


def run(frozen, output):
    logging.disable(logging.CRITICAL)
    sys.path.insert(0, str(Path.cwd()))
    from pypdf import PdfReader
    import src.core.claim_llm_extractor as lm
    from src.core.ai_model import estimate_messages_tokens
    from src.core.claim_extraction import DeterministicExtractor, SourceDocument, verify_claim_tiered
    from src.data.source_check import fix_curl_ssl_paths

    def sha(raw):
        return hashlib.sha256(raw).hexdigest()

    assert sha(frozen.read_bytes()) == FROZEN_SHA
    data = json.loads(frozen.read_bytes())
    selected = data["selected"]
    # Independent archived public PDF bytes, not provider-produced citation truth.
    for row in (selected, data["cross_period_control"]):
        path = Path(row["source_path"])
        assert sha(path.read_bytes()) == row["pdf_sha256"]
        page = PdfReader(path).pages[row["page_1based"] - 1].extract_text()
        assert sha(page.encode()) == row["page_text_sha256"]
        start, end = row["span"]
        expected = row["doc"]["content"] if "doc" in row else row["text"]
        assert page[start:end] == expected
    source_doc = selected["doc"]
    assert sha(source_doc["content"].encode()) == selected["input_sha256"]
    assert len(source_doc["content"]) <= 4000
    as_of = datetime.fromisoformat(data["as_of"])
    source = SourceDocument.from_source_doc(source_doc)
    assert fix_curl_ssl_paths()

    def verify(claims):
        return [verify_claim_tiered(c, [source], as_of=as_of).model_dump(mode="json") for c in claims]

    baseline = DeterministicExtractor()
    baseline_claims = baseline.extract(source_doc)
    baseline_results = verify(baseline_claims)

    lock = output.with_suffix(".attempted")
    # Preserve one-attempt state even if the provider times out or returns an error.
    if lock.exists() or output.exists():
        raise RuntimeError("One-attempt receipt already exists")

    # Native config/client loader; credentials never printed, copied or serialized.
    native_default = lm.CALL_MAX_TOKENS
    lm.CALL_MAX_TOKENS = 500
    extractor = lm.LLMClaimExtractor()
    assert extractor._client is not None and extractor._model == "deepseek-flash"
    extractor._client = extractor._client.with_options(max_retries=0)
    assert extractor._client.max_retries == 0
    base_url = extractor._client.base_url
    assert base_url.scheme == "https" and base_url.host == "api.deepseek.com"
    http = extractor._client._client
    http.follow_redirects = False
    requests = []
    responses = []

    def request_hook(req):
        assert req.url.scheme == "https" and req.url.host == "api.deepseek.com"
        assert req.method == "POST" and req.url.path in ("/chat/completions", "/v1/chat/completions")
        assert not requests
        raw = json.loads(req.content)
        assert raw.get("model") == "deepseek-flash"
        assert raw.get("max_tokens") == 500
        messages = raw["messages"]
        count = estimate_messages_tokens(messages)
        assert count <= 8000
        assert messages[0] == {"role": "system", "content": lm.SYSTEM_PROMPT}
        assert messages[1]["content"].endswith(source_doc["content"])
        assert data["cross_period_control"]["text"] not in messages[1]["content"]
        record = {
            "method": req.method, "official_endpoint": req.url.host + req.url.path,
            "model": raw["model"], "max_tokens": raw["max_tokens"],
            "source_chars": len(source_doc["content"]), "prompt_chars": sum(len(m["content"]) for m in messages),
            "estimated_prompt_tokens": count,
            "prompt_sha256": sha(lm.SYSTEM_PROMPT.encode()),
            "messages_sha256": sha(json.dumps(messages, ensure_ascii=False, sort_keys=True).encode()),
            "top_level_thinking_disabled": raw.get("thinking") == {"type": "disabled"},
            "nested_thinking_disabled": raw.get("extra_body") == {"thinking": {"type": "disabled"}},
        }
        with lock.open("x") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        requests.append(record)

    def response_hook(resp):
        record = {"http_status": resp.status_code}
        if resp.status_code == 200:
            obj = resp.read()
            parsed = json.loads(obj)
            usage = parsed.get("usage") or {}
            record["returned_model"] = parsed.get("model")
            record["usage"] = {k: v for k, v in usage.items() if isinstance(v, int) and not isinstance(v, bool)}
            record["choices"] = [{"finish_reason": choice.get("finish_reason"),
                                  "content": (choice.get("message") or {}).get("content"),
                                  "reasoning_chars": len((choice.get("message") or {}).get("reasoning_content") or "")}
                                 for choice in parsed.get("choices", [])]
        responses.append(record)

    http.event_hooks = {"request": [request_hook], "response": [response_hook]}
    try:
        claims = extractor.extract(source_doc)
        results = verify(claims)
        # Reuse same instance/input once to prove native cache; hook would reject any repeat HTTP send.
        repeated = extractor.extract(source_doc)
        record = {
            "frozen_sha256": FROZEN_SHA,
            "source_pdf_sha256": selected["pdf_sha256"],
            "native_default_output_limit": native_default,
            "one_time_test_output_limit": lm.CALL_MAX_TOKENS,
            "request_attempts": len(requests), "requests": requests, "provider_responses": responses,
            "sdk_retries": extractor._client.max_retries, "redirects": http.follow_redirects,
            "baseline": {"claims": len(baseline_claims), "numeric_claims": sum(c.value is not None for c in baseline_claims),
                         "cv6": baseline_results},
            "real": {"claims": len(claims), "numeric_claims": sum(c.value is not None for c in claims),
                     "native_calls_after_repeat": extractor.calls, "native_total_usage_tokens": extractor.last_usage_tokens,
                     "native_failures": extractor.failures, "native_truncations": extractor.truncations,
                     "same_cached_result": claims == repeated, "cv6": results},
            "known_invoice_cost": None,
        }
        output.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
        # No secret-containing headers, configs or API error message logged.
        print(json.dumps({"request_attempts": len(requests), "http_status": [r["http_status"] for r in responses],
                          "usage": [r.get("usage") for r in responses],
                          "claims": len(claims), "levels": [r["level"] for r in results],
                          "failures": extractor.failures, "truncations": extractor.truncations}, ensure_ascii=False))
    finally:
        extractor._client.close()
        lm.CALL_MAX_TOKENS = native_default


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "--live-one":
        raise SystemExit("Usage: --live-one FROZEN_JSON OUTPUT_JSON (one explicitly authorized provider request)")
    run(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
