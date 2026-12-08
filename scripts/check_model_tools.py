"""Bounded synthetic Responses API tool probe; no database access."""
import argparse
import json
import os
import time
import unittest
from unittest.mock import patch
from urllib import error, request


# Standard short-context prices, USD per million tokens, checked 2026-12-07.
RATES = {"gpt-6.2-sol": (2, 10), "gpt-6.2-astra": (8, 40),
         "gpt-5.4": (2.5, 15)}
MAX_OUTPUT = 1024
MAX_REQUEST_BYTES = 12000
TOOL = {"type": "function", "name": "inspect_workload", "strict": True,
        "description": "Inspect synthetic workload metrics by workload name.",
        "parameters": {"type": "object", "properties": {
            "workload": {"type": "string", "enum": ["demo"]}},
            "required": ["workload"], "additionalProperties": False}}


class ProbeError(Exception):
    pass


class OpenAIProvider:
    """The probe calls respond(items); provider-specific translation stays here."""
    def __init__(self, model, key):
        self.model, self.key = model, key

    def respond(self, items):
        body = {"model": self.model, "input": items, "tools": [TOOL],
                "parallel_tool_calls": False, "max_output_tokens": MAX_OUTPUT,
                "reasoning": {"effort": "low"}, "store": False}
        data = json.dumps(body).encode("utf-8")
        if len(data) > MAX_REQUEST_BYTES:
            raise ProbeError("Request exceeds byte limit")
        req = request.Request("https://api.openai.com/v1/responses", data=data,
                              headers={"Authorization": "Bearer " + self.key,
                                       "Content-Type": "application/json"})
        try:
            with request.urlopen(req, timeout=60) as response:
                result = json.load(response)
        except (error.URLError, TimeoutError, ValueError, OSError) as exc:
            # Do not print remote error bodies or request headers.
            raise ProbeError("API request failed or timed out") from exc
        if not isinstance(result, dict) or result.get("status") != "completed":
            raise ProbeError("API response incomplete or malformed")
        if not isinstance(result.get("output"), list):
            raise ProbeError("API output missing")
        usage = result.get("usage")
        if not isinstance(usage, dict) or any(
            type(usage.get(k)) is not int or usage[k] < 0
            for k in ("input_tokens", "output_tokens")
        ):
            raise ProbeError("API usage missing or malformed; cannot estimate cost")
        return result["output"], usage


def run_probe(provider):
    """Use only respond(items), preserving returned opaque continuation items."""
    items = [{"role": "user", "content": "Inspect workload demo. Use the tool; "
              "then report the measured latency in milliseconds."}]
    started = time.monotonic()
    first, usage1 = provider.respond(items)
    calls = [item for item in first if isinstance(item, dict) and
             item.get("type") == "function_call"]
    if len(calls) != 1 or calls[0].get("name") != "inspect_workload":
        raise ProbeError("Expected exactly one permitted tool call")
    try:
        arguments = json.loads(calls[0]["arguments"])
        call_id = calls[0]["call_id"]
    except (KeyError, TypeError, ValueError) as exc:
        raise ProbeError("Malformed tool call") from exc
    if arguments != {"workload": "demo"} or not isinstance(call_id, str) or not call_id:
        raise ProbeError("Invalid tool arguments or call ID")
    items += first + [{"type": "function_call_output", "call_id": call_id,
                       "output": json.dumps({"latency_ms": 137})}]
    second, usage2 = provider.respond(items)
    if any(isinstance(item, dict) and item.get("type") == "function_call" for item in second):
        raise ProbeError("Unexpected additional tool call")
    texts = [part.get("text", "") for item in second if isinstance(item, dict)
             and item.get("type") == "message" for part in item.get("content", [])
             if isinstance(part, dict) and part.get("type") == "output_text"]
    if not any("137" in text for text in texts):
        raise ProbeError("Final response did not report synthetic measurement")
    return {"elapsed_seconds": round(time.monotonic() - started, 3),
            "usage": [usage1, usage2], "final_text": texts}


def budget(model):
    if model not in RATES:
        raise ProbeError("Unknown model pricing; add verified rates before running")
    # Each serialized request is limited to 12 KB; assume at most one input token
    # per byte, plus 4096 tokens for provider-side tool/schema overhead per call.
    # No automatic retries, hosted tools, cache retention option or service tier.
    input_rate, output_rate = RATES[model]
    estimate = 2 * ((MAX_REQUEST_BYTES + 4096) * input_rate +
                    MAX_OUTPUT * output_rate) / 1_000_000
    if estimate > 1:
        raise ProbeError("Estimated maximum exceeds $1")
    return estimate


class OfflineTests(unittest.TestCase):
    def test_exchange(self):
        class Fake:
            def __init__(self): self.count = 0
            def respond(self, items):
                self.count += 1
                if self.count == 1:
                    return ([{"type": "function_call", "name": "inspect_workload",
                              "call_id": "c1", "arguments": '{"workload":"demo"}'}], {})
                assert json.loads(items[-1]["output"])["latency_ms"] == 137
                return ([{"type": "message", "content": [{"type": "output_text",
                         "text": "Latency was 137 ms."}]}], {})
        self.assertEqual(len(run_probe(Fake())["usage"]), 2)

    def test_bad_calls(self):
        for call in ({"name": "other", "arguments": "{}", "call_id": "x"},
                     {"name": "inspect_workload", "arguments": "bad", "call_id": "x"},
                     {"name": "inspect_workload", "arguments": '{"workload":"other"}', "call_id": "x"}):
            class Fake:
                def respond(self, items): return ([dict(call, type="function_call")], {})
            with self.assertRaises(ProbeError): run_probe(Fake())

    def test_transport_and_usage_fail_closed(self):
        provider = OpenAIProvider("gpt-6.2-sol", "dummy")
        with patch("urllib.request.urlopen", side_effect=TimeoutError):
            with self.assertRaises(ProbeError): provider.respond([])
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self): return b'{"status":"completed","output":[]}'
        with patch("urllib.request.urlopen", return_value=Response()):
            with self.assertRaises(ProbeError): provider.respond([])

    def test_budget(self):
        self.assertLess(budget("gpt-6.2-astra"), 1)
        with self.assertRaises(ProbeError): budget("unknown")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--model", default="gpt-6.2-sol")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        result = unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(OfflineTests))
        return 0 if result.wasSuccessful() else 1
    if not args.live:
        parser.error("Select --self-test or --live")
    try:
        maximum = budget(args.model)
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ProbeError("OPENAI_API_KEY is not set")
        result = run_probe(OpenAIProvider(args.model, key))
        rates = RATES[args.model]
        result["estimated_cost_usd"] = sum(
            (u["input_tokens"] * rates[0] + u["output_tokens"] * rates[1]) / 1_000_000
            for u in result["usage"])
        result.update(model=args.model, estimated_max_usd=maximum)
        print(json.dumps(result, indent=2))
        return 0
    except ProbeError as exc:
        print("Probe failed:", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
