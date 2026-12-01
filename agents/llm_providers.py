"""Provider adapters for the LLM seller battery (plan 2026-12-01, Stage 4.1). Standard library only (urllib); every
network call goes through a Transport, which tests replace with a mock, so no test touches the network.

Each adapter builds one provider request from (model spec, system, messages), parses a reply into
(text, usage) with usage = {"input_tokens", "output_tokens"} as billed (reasoning or thinking tokens count as
output), and runs the provider's batch API: submit, status, results.

Model spec (prompts/battery_v1/models.json, filled in by Randall; the harness refuses aliases):
    {"name": "MODEL_A", "provider": "anthropic" | "openai" | "gemini", "model_id": "<pinned id>",
     "temperature": 1.0 | null,      # null: the provider's default (recorded), for models that refuse a temperature
     "reasoning": {...} | null,      # one fixed setting per model, provider-specific (below), recorded
     "max_tokens": int}              # max output tokens, fixed per model
  reasoning: anthropic {"budget_tokens": N} (extended thinking; the API requires temperature 1 with it);
             openai {"effort": "minimal" | "low" | "medium" | "high"};
             gemini {"thinking_budget": N}.

Reasoning traces (plan deviation D5.2): parse_full() returns {"text", "usage", "trace", "raw"}: usage adds
"reasoning_tokens" where the provider reports them (None where it does not); trace = {"kind": "full" | "summary" |
"none", "text"}; raw = the provider's whole response object. Anthropic returns thinking text when thinking is on;
whether it is the full chain or a summary depends on the model, so the model spec's "thinking_returned" ("full" or
"summary") labels it; check_spec refuses an Anthropic spec with thinking on and no such label (D6). OpenAI's chat completions return no reasoning text ("none"; reasoning tokens
from usage.completion_tokens_details). Gemini returns thought summaries when includeThoughts is on ("summary";
thoughtsTokenCount). send() keeps the last full reply, with its latency in seconds, in adapter.last.

API keys come only from the environment (ANTHROPIC_API_KEY, OPENAI_API_KEY, GOOGLE_API_KEY) and are sent only in
request headers; they are never written to any file, log, URL or exception message.

The batch endpoints and fields are written from the providers' public documentation as known on 2026-11-30; the
first real batch of each provider should be a 2-request smoke batch (the harness's --smoke-batch) before any pilot.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import uuid

KEY_ENV = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GOOGLE_API_KEY"}
ALIASES = ("latest", "default")


class ProviderError(RuntimeError):
    pass


def check_spec(spec: dict) -> None:
    for k in ("name", "provider", "model_id", "max_tokens"):
        if k not in spec:
            raise ValueError(f"model spec needs {k!r}")
    mid = str(spec["model_id"])
    if spec["provider"] not in KEY_ENV:
        raise ValueError(f"unknown provider {spec['provider']!r}")
    if not mid or mid == "PLACEHOLDER" or mid in ALIASES or mid.endswith("-latest"):
        raise ValueError(f"model {spec['name']}: a pinned model id is required, got {mid!r}")
    if int(spec["max_tokens"]) <= 0:
        raise ValueError("max_tokens must be positive")
    # 2026-11-30 (Randall, D6): an Anthropic model with thinking on must say what its thinking text is, so trace_kind
    # is a recorded fact about the model, not the adapter's default.
    if spec["provider"] == "anthropic" and (spec.get("reasoning") or {}).get("budget_tokens") \
            and spec.get("thinking_returned") not in ("full", "summary"):
        raise ValueError(f"model {spec['name']}: thinking is on, so thinking_returned must be \"full\" or \"summary\" "
                         f"(got {spec.get('thinking_returned')!r})")


class UrllibTransport:
    """POST/GET JSON or bytes. Errors never include request headers (the key is in them)."""

    def __init__(self, timeout: float = 120.0):
        self.timeout = timeout

    def __call__(self, method: str, url: str, headers: dict, body: bytes | None = None) -> tuple[int, bytes]:
        req = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except urllib.error.URLError as e:
            raise ProviderError(f"network error for {method} {url.split('?')[0]}: {e.reason}") from None


def _key(provider: str, env=None) -> str:
    env = os.environ if env is None else env
    k = env.get(KEY_ENV[provider], "")
    if not k:
        raise ProviderError(f"{KEY_ENV[provider]} is not set")
    return k


def _json(status: int, raw: bytes, what: str) -> dict:
    try:
        obj = json.loads(raw.decode("utf-8")) if raw else {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        obj = None
    if status >= 400 or obj is None:
        msg = (obj or {}).get("error") if isinstance(obj, dict) else None
        raise ProviderError(f"{what}: HTTP {status}: {json.dumps(msg)[:300] if msg else raw[:300]!r}")
    return obj


class Adapter:
    provider = ""

    def __init__(self, transport=None, env=None):
        self.t = transport or UrllibTransport()
        self.env = env

    def sampling_record(self, spec: dict) -> dict:
        """What is sent, for the run record and the cache key."""
        return {"temperature": spec.get("temperature"), "reasoning": spec.get("reasoning"),
                "max_tokens": int(spec["max_tokens"]), "provider_default_temperature": spec.get("temperature") is None}

    def send(self, spec: dict, system: str, messages: list[dict]) -> tuple[str, dict]:
        raise NotImplementedError

    def batch_submit(self, spec: dict, items: list[tuple[str, str, list[dict]]]) -> str:
        raise NotImplementedError

    def batch_status(self, batch_id: str) -> str:
        """"running" | "done" | "failed"."""
        raise NotImplementedError

    def batch_results(self, batch_id: str) -> dict:
        """{custom_id: (text, usage) or ProviderError}."""
        raise NotImplementedError


# ------------------------------------------------------------------ Anthropic

class Anthropic(Adapter):
    provider = "anthropic"
    BASE = "https://api.anthropic.com/v1"

    def _h(self):
        return {"x-api-key": _key(self.provider, self.env), "anthropic-version": "2023-06-01",
                "content-type": "application/json"}

    def body(self, spec, system, messages) -> dict:
        b = {"model": spec["model_id"], "max_tokens": int(spec["max_tokens"]), "system": system,
             "messages": [{"role": m["role"], "content": m["content"]} for m in messages]}
        if spec.get("temperature") is not None:
            b["temperature"] = float(spec["temperature"])
        r = spec.get("reasoning") or {}
        if r.get("budget_tokens"):
            b["thinking"] = {"type": "enabled", "budget_tokens": int(r["budget_tokens"])}
        return b

    @staticmethod
    def parse_full(obj: dict, spec: dict | None = None) -> dict:
        text = "".join(c.get("text", "") for c in obj.get("content", []) if c.get("type") == "text")
        think = "".join(c.get("thinking", "") for c in obj.get("content", []) if c.get("type") == "thinking")
        u = obj.get("usage", {})
        kind = ((spec or {}).get("thinking_returned") or "summary") if think else "none"
        return {"text": text, "usage": {"input_tokens": int(u.get("input_tokens", 0)),
                                        "output_tokens": int(u.get("output_tokens", 0)), "reasoning_tokens": None},
                "trace": {"kind": kind, "text": think or None}, "raw": obj}

    @classmethod
    def parse(cls, obj: dict) -> tuple[str, dict]:
        f = cls.parse_full(obj)
        return f["text"], {k: f["usage"][k] for k in ("input_tokens", "output_tokens")}

    def send(self, spec, system, messages):
        t0 = time.time()
        st, raw = self.t("POST", f"{self.BASE}/messages", self._h(),
                         json.dumps(self.body(spec, system, messages)).encode())
        self.last = {**self.parse_full(_json(st, raw, "anthropic messages"), spec), "latency_s": time.time() - t0}
        return self.last["text"], self.last["usage"]

    def batch_submit(self, spec, items):
        self.spec = spec
        reqs = [{"custom_id": cid, "params": self.body(spec, s, m)} for cid, s, m in items]
        st, raw = self.t("POST", f"{self.BASE}/messages/batches", self._h(), json.dumps({"requests": reqs}).encode())
        return _json(st, raw, "anthropic batch submit")["id"]

    def batch_status(self, batch_id):
        st, raw = self.t("GET", f"{self.BASE}/messages/batches/{batch_id}", self._h())
        o = _json(st, raw, "anthropic batch status")
        return "done" if o.get("processing_status") == "ended" else "running"

    def batch_results(self, batch_id):
        st, raw = self.t("GET", f"{self.BASE}/messages/batches/{batch_id}", self._h())
        url = _json(st, raw, "anthropic batch status").get("results_url")
        st, raw = self.t("GET", url, self._h())
        if st >= 400:
            raise ProviderError(f"anthropic batch results: HTTP {st}")
        out = {}
        for line in raw.decode("utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                res = r.get("result", {})
                out[r["custom_id"]] = (self.parse_full(res["message"], getattr(self, "spec", None))
                                       if res.get("type") == "succeeded"
                                       else ProviderError(f"anthropic batch item {res.get('type')}"))
        return out


# ------------------------------------------------------------------ OpenAI

class OpenAI(Adapter):
    provider = "openai"
    BASE = "https://api.openai.com/v1"

    def _h(self, ctype="application/json"):
        return {"authorization": f"Bearer {_key(self.provider, self.env)}", "content-type": ctype}

    def body(self, spec, system, messages) -> dict:
        b = {"model": spec["model_id"], "max_completion_tokens": int(spec["max_tokens"]),
             "messages": [{"role": "system", "content": system}] +
                         [{"role": m["role"], "content": m["content"]} for m in messages]}
        if spec.get("temperature") is not None:
            b["temperature"] = float(spec["temperature"])
        r = spec.get("reasoning") or {}
        if r.get("effort"):
            b["reasoning_effort"] = r["effort"]
        return b

    @staticmethod
    def parse_full(obj: dict, spec: dict | None = None) -> dict:
        ch = obj.get("choices") or [{}]
        text = (ch[0].get("message") or {}).get("content") or ""
        u = obj.get("usage", {})
        rt = (u.get("completion_tokens_details") or {}).get("reasoning_tokens")
        return {"text": text, "usage": {"input_tokens": int(u.get("prompt_tokens", 0)),
                                        "output_tokens": int(u.get("completion_tokens", 0)),
                                        "reasoning_tokens": None if rt is None else int(rt)},
                "trace": {"kind": "none", "text": None}, "raw": obj}

    @classmethod
    def parse(cls, obj: dict) -> tuple[str, dict]:
        f = cls.parse_full(obj)
        return f["text"], {k: f["usage"][k] for k in ("input_tokens", "output_tokens")}

    def send(self, spec, system, messages):
        t0 = time.time()
        st, raw = self.t("POST", f"{self.BASE}/chat/completions", self._h(),
                         json.dumps(self.body(spec, system, messages)).encode())
        self.last = {**self.parse_full(_json(st, raw, "openai chat"), spec), "latency_s": time.time() - t0}
        return self.last["text"], self.last["usage"]

    def batch_submit(self, spec, items):
        lines = "\n".join(json.dumps({"custom_id": cid, "method": "POST", "url": "/v1/chat/completions",
                                      "body": self.body(spec, s, m)}) for cid, s, m in items).encode()
        bnd = uuid.uuid4().hex
        form = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"purpose\"\r\n\r\nbatch\r\n"
                f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"batch.jsonl\"\r\n"
                f"Content-Type: application/jsonl\r\n\r\n").encode() + lines + f"\r\n--{bnd}--\r\n".encode()
        st, raw = self.t("POST", f"{self.BASE}/files", self._h(f"multipart/form-data; boundary={bnd}"), form)
        fid = _json(st, raw, "openai file upload")["id"]
        st, raw = self.t("POST", f"{self.BASE}/batches", self._h(),
                         json.dumps({"input_file_id": fid, "endpoint": "/v1/chat/completions",
                                     "completion_window": "24h"}).encode())
        return _json(st, raw, "openai batch submit")["id"]

    def batch_status(self, batch_id):
        st, raw = self.t("GET", f"{self.BASE}/batches/{batch_id}", self._h())
        s = _json(st, raw, "openai batch status").get("status")
        return "done" if s == "completed" else ("failed" if s in ("failed", "expired", "cancelled") else "running")

    def batch_results(self, batch_id):
        st, raw = self.t("GET", f"{self.BASE}/batches/{batch_id}", self._h())
        o = _json(st, raw, "openai batch status")
        out = {}
        for fid in (o.get("output_file_id"), o.get("error_file_id")):
            if not fid:
                continue
            st, raw = self.t("GET", f"{self.BASE}/files/{fid}/content", self._h())
            if st >= 400:
                raise ProviderError(f"openai batch file: HTTP {st}")
            for line in raw.decode("utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    resp = r.get("response") or {}
                    out[r["custom_id"]] = (self.parse_full(resp["body"]) if resp.get("status_code") == 200
                                           else ProviderError(f"openai batch item {resp.get('status_code')}"))
        return out


# ------------------------------------------------------------------ Gemini

class Gemini(Adapter):
    provider = "gemini"
    BASE = "https://generativelanguage.googleapis.com/v1beta"

    def _h(self):
        return {"x-goog-api-key": _key(self.provider, self.env), "content-type": "application/json"}

    def body(self, spec, system, messages) -> dict:
        gc = {"maxOutputTokens": int(spec["max_tokens"])}
        if spec.get("temperature") is not None:
            gc["temperature"] = float(spec["temperature"])
        r = spec.get("reasoning") or {}
        if r.get("thinking_budget") is not None:
            gc["thinkingConfig"] = {"thinkingBudget": int(r["thinking_budget"]),
                                    "includeThoughts": int(r["thinking_budget"]) != 0}     # D5.2: thought summaries
        return {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
                             for m in messages],
                "generationConfig": gc}

    @staticmethod
    def parse_full(obj: dict, spec: dict | None = None) -> dict:
        cands = obj.get("candidates") or [{}]
        parts = (cands[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        thought = "".join(p.get("text", "") for p in parts if p.get("thought"))
        u = obj.get("usageMetadata", {})
        th = int(u.get("thoughtsTokenCount", 0))
        return {"text": text, "usage": {"input_tokens": int(u.get("promptTokenCount", 0)),
                                        "output_tokens": int(u.get("candidatesTokenCount", 0)) + th,
                                        "reasoning_tokens": th},
                "trace": {"kind": "summary" if thought else "none", "text": thought or None}, "raw": obj}

    @classmethod
    def parse(cls, obj: dict) -> tuple[str, dict]:
        f = cls.parse_full(obj)
        return f["text"], {k: f["usage"][k] for k in ("input_tokens", "output_tokens")}

    def send(self, spec, system, messages):
        t0 = time.time()
        st, raw = self.t("POST", f"{self.BASE}/models/{spec['model_id']}:generateContent", self._h(),
                         json.dumps(self.body(spec, system, messages)).encode())
        self.last = {**self.parse_full(_json(st, raw, "gemini generateContent"), spec), "latency_s": time.time() - t0}
        return self.last["text"], self.last["usage"]

    def batch_submit(self, spec, items):
        reqs = [{"request": self.body(spec, s, m), "metadata": {"key": cid}} for cid, s, m in items]
        body = {"batch": {"display_name": f"bazaar-{uuid.uuid4().hex[:8]}",
                          "input_config": {"requests": {"requests": reqs}}}}
        st, raw = self.t("POST", f"{self.BASE}/models/{spec['model_id']}:batchGenerateContent", self._h(),
                         json.dumps(body).encode())
        return _json(st, raw, "gemini batch submit")["name"]

    def _get(self, name):
        st, raw = self.t("GET", f"{self.BASE}/{name}", self._h())
        return _json(st, raw, "gemini batch status")

    def batch_status(self, batch_id):
        o = self._get(batch_id)
        s = (o.get("metadata") or {}).get("state") or o.get("state")
        if o.get("done") or s == "BATCH_STATE_SUCCEEDED":
            return "done"
        return "failed" if s in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED") else "running"

    def batch_results(self, batch_id):
        o = self._get(batch_id)
        resp = o.get("response") or {}
        inl = (resp.get("inlinedResponses") or {}).get("inlinedResponses") or resp.get("inlinedResponses") or []
        out = {}
        for r in inl:
            cid = (r.get("metadata") or {}).get("key")
            out[cid] = self.parse_full(r["response"]) if "response" in r else ProviderError(f"gemini batch item {r.get('error')}")
        return out


ADAPTERS = {"anthropic": Anthropic, "openai": OpenAI, "gemini": Gemini}


def adapter(provider: str, transport=None, env=None) -> Adapter:
    return ADAPTERS[provider](transport=transport, env=env)
