"""LLM provider interface with a hard budget guard, a cost ledger and offline replay.

No call is ever made unless `budget.toml` exists and states, written by the team:

    max_usd = 25.0                 # global cap for this ledger
    per_call_max_output_tokens = 8000
    [pricing."claude-sonnet-5-5"]  # USD per million tokens, copied from the provider's price page
    input_per_mtok = ...
    output_per_mtok = ...

Prices are never assumed by this code. Before each call the worst case (input estimate +
max output) is checked against the remaining budget; the call is refused if it could cross
the cap. Every call (live or replayed) is appended to the cost ledger.

Replay: a cassette maps sha256(role, model, prompt) to a recorded response. `ReplayProvider`
serves only from the cassette and fails on a miss, so tests and re-runs are offline and free.
"""
from __future__ import annotations

import hashlib
import json
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODEL = "claude-sonnet-5-5"   # doc 17: Sonnet 5.5 for every generation role


class BudgetError(RuntimeError):
    pass


class ReplayMiss(KeyError):
    pass


@dataclass
class Budget:
    max_usd: float
    per_call_max_output_tokens: int
    pricing: dict[str, dict[str, float]]

    @classmethod
    def load(cls, path: Path) -> "Budget":
        if not Path(path).exists():
            raise BudgetError(f"no budget file at {path}: refusing to call any paid API "
                              "(write max_usd and pricing yourself; see crucible.llm docstring)")
        d = tomllib.loads(Path(path).read_text())
        if not isinstance(d.get("max_usd"), (int, float)) or d["max_usd"] <= 0:
            raise BudgetError("budget.toml must set a positive max_usd")
        pricing = d.get("pricing") or {}
        for m, p in pricing.items():
            if not all(isinstance(p.get(k), (int, float)) and p[k] >= 0 for k in ("input_per_mtok", "output_per_mtok")):
                raise BudgetError(f"pricing for {m} needs input_per_mtok and output_per_mtok")
        return cls(float(d["max_usd"]), int(d.get("per_call_max_output_tokens", 8000)), pricing)

    def price(self, model: str, in_tok: int, out_tok: int) -> float:
        if model not in self.pricing:
            raise BudgetError(f"no pricing configured for model {model}; refusing")
        p = self.pricing[model]
        return in_tok / 1e6 * p["input_per_mtok"] + out_tok / 1e6 * p["output_per_mtok"]


class CostLedger:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(x) for x in self.path.read_text().splitlines() if x.strip()]

    def spent_usd(self) -> float:
        return round(sum(e.get("usd", 0.0) for e in self.entries() if e.get("live")), 6)

    def append(self, rec: dict) -> None:
        with self.path.open("a") as f:
            f.write(json.dumps({"t": time.time(), **rec}, sort_keys=True) + "\n")

    def summary(self) -> dict:
        es = self.entries()
        by_role: dict[str, dict] = {}
        for e in es:
            r = by_role.setdefault(e["role"], {"calls": 0, "live_calls": 0, "usd": 0.0, "in_tok": 0, "out_tok": 0})
            r["calls"] += 1
            r["live_calls"] += int(bool(e.get("live")))
            r["usd"] = round(r["usd"] + (e.get("usd", 0.0) if e.get("live") else 0.0), 6)
            r["in_tok"] += e.get("in_tok", 0)
            r["out_tok"] += e.get("out_tok", 0)
        return {"calls": len(es), "live_usd": self.spent_usd(), "by_role": by_role}


def call_key(role: str, model: str, prompt: str) -> str:
    return hashlib.sha256(f"{role}\0{model}\0{prompt}".encode()).hexdigest()


def estimate_tokens(text: str) -> int:
    """Conservative upper estimate (about 3 characters per token) used only for the guard."""
    return len(text) // 3 + 16


class Cassette:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}

    def get(self, key: str) -> dict | None:
        return self.data.get(key)

    def put(self, key: str, rec: dict) -> None:
        self.data[key] = rec
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=1, sort_keys=True))


class Provider:
    """complete(role, prompt) -> text. Subclasses implement `_raw`."""
    live = False

    def __init__(self, ledger: CostLedger, model: str = DEFAULT_MODEL, cassette: Cassette | None = None):
        self.ledger, self.model, self.cassette = ledger, model, cassette

    def complete(self, role: str, prompt: str, *, max_tokens: int = 4000) -> str:
        key = call_key(role, self.model, prompt)
        text, in_tok, out_tok, usd = self._raw(role, prompt, max_tokens, key)
        self.ledger.append({"role": role, "model": self.model, "key": key, "live": self.live,
                            "in_tok": in_tok, "out_tok": out_tok, "usd": usd,
                            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()})
        if self.cassette is not None and self.live:
            self.cassette.put(key, {"role": role, "model": self.model, "text": text,
                                    "in_tok": in_tok, "out_tok": out_tok, "recorded": time.time()})
        return text

    def _raw(self, role, prompt, max_tokens, key):  # pragma: no cover - interface
        raise NotImplementedError


class ReplayProvider(Provider):
    """Offline: serves only recorded responses; a miss is an error, never a live call."""

    def __init__(self, ledger: CostLedger, cassette: Cassette, model: str = DEFAULT_MODEL):
        super().__init__(ledger, model, cassette)

    def _raw(self, role, prompt, max_tokens, key):
        rec = self.cassette.get(key)
        if rec is None:
            raise ReplayMiss(f"no recorded response for role={role} key={key[:12]}")
        return rec["text"], rec.get("in_tok", 0), rec.get("out_tok", 0), 0.0


class AnthropicProvider(Provider):
    """Live provider. Constructing it requires a Budget; every call is pre-checked against it.
    The `anthropic` SDK is imported lazily and is not a hard dependency."""
    live = True

    def __init__(self, ledger: CostLedger, budget: Budget, model: str = DEFAULT_MODEL,
                 cassette: Cassette | None = None, client=None):
        super().__init__(ledger, model, cassette)
        self.budget = budget
        budget.price(model, 0, 0)  # refuses early if the model has no configured price
        self._client = client

    def _client_or_new(self):
        if self._client is None:
            import anthropic  # noqa: PLC0415
            self._client = anthropic.Anthropic()
        return self._client

    def _raw(self, role, prompt, max_tokens, key):
        max_tokens = min(max_tokens, self.budget.per_call_max_output_tokens)
        worst = self.budget.price(self.model, estimate_tokens(prompt), max_tokens)
        spent = self.ledger.spent_usd()
        if spent + worst > self.budget.max_usd:
            raise BudgetError(f"call would risk crossing max_usd={self.budget.max_usd} "
                              f"(spent {spent:.4f}, worst case {worst:.4f}); aborting before the call")
        client = self._client_or_new()
        with client.messages.stream(model=self.model, max_tokens=max_tokens,
                                    messages=[{"role": "user", "content": prompt}]) as stream:
            msg = stream.get_final_message()
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        in_tok, out_tok = msg.usage.input_tokens, msg.usage.output_tokens
        return text, in_tok, out_tok, round(self.budget.price(self.model, in_tok, out_tok), 6)


class OpenAIProvider(Provider):
    """OpenAI live provider. Supports gpt-4o, gpt-4o-mini and OpenAI-compatible endpoints."""
    live = True

    def __init__(self, ledger: CostLedger, budget: Budget, model: str = "gpt-4o",
                 cassette: Cassette | None = None, api_key: str | None = None,
                 base_url: str = "https://api.openai.com/v1"):
        super().__init__(ledger, model, cassette)
        self.budget = budget
        budget.price(model, 0, 0)
        import os
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = os.environ.get("OPENAI_BASE_URL", base_url).rstrip("/")

    def _raw(self, role, prompt, max_tokens, key):
        import json
        import urllib.error
        import urllib.request
        max_tokens = min(max_tokens, self.budget.per_call_max_output_tokens)
        worst = self.budget.price(self.model, estimate_tokens(prompt), max_tokens)
        spent = self.ledger.spent_usd()
        if spent + worst > self.budget.max_usd:
            raise BudgetError(f"call would risk crossing max_usd={self.budget.max_usd} "
                              f"(spent {spent:.4f}, worst case {worst:.4f}); aborting before the call")
        if not self.api_key:
            raise BudgetError("OPENAI_API_KEY environment variable not set")
        payload = json.dumps({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.2
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"OpenAI API error {e.code}: {err_body}") from e
        choice = data["choices"][0]["message"]
        text = choice.get("content", "") or ""
        usage = data.get("usage", {})
        in_tok = usage.get("prompt_tokens", estimate_tokens(prompt))
        out_tok = usage.get("completion_tokens", estimate_tokens(text))
        return text, in_tok, out_tok, round(self.budget.price(self.model, in_tok, out_tok), 6)


class GeminiProvider(Provider):
    """Google Gemini live provider using REST API with budget guard."""
    live = True

    def __init__(self, ledger: CostLedger, budget: Budget, model: str = "gemini-2.0-flash",
                 cassette: Cassette | None = None, api_key: str | None = None):
        super().__init__(ledger, model, cassette)
        self.budget = budget
        budget.price(model, 0, 0)
        import os
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY", "")

    def _raw(self, role, prompt, max_tokens, key):
        import json
        import urllib.error
        import urllib.request
        max_tokens = min(max_tokens, self.budget.per_call_max_output_tokens)
        worst = self.budget.price(self.model, estimate_tokens(prompt), max_tokens)
        spent = self.ledger.spent_usd()
        if spent + worst > self.budget.max_usd:
            raise BudgetError(f"call would risk crossing max_usd={self.budget.max_usd} "
                              f"(spent {spent:.4f}, worst case {worst:.4f}); aborting before the call")
        if not self.api_key:
            raise BudgetError("GEMINI_API_KEY or GOOGLE_API_KEY environment variable not set")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.2}
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Gemini API error {e.code}: {err_body}") from e
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts)
        usage = data.get("usageMetadata", {})
        in_tok = usage.get("promptTokenCount", estimate_tokens(prompt))
        out_tok = usage.get("candidatesTokenCount", estimate_tokens(text))
        return text, in_tok, out_tok, round(self.budget.price(self.model, in_tok, out_tok), 6)


class OllamaProvider(Provider):
    """Local Ollama provider. $0 spend recorded in cost ledger."""
    live = True

    def __init__(self, ledger: CostLedger, model: str = "qwen2.5-coder:7b",
                 cassette: Cassette | None = None, host: str | None = None):
        super().__init__(ledger, model, cassette)
        import os
        self.host = (host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")

    def _raw(self, role, prompt, max_tokens, key):
        import json
        import urllib.error
        import urllib.request
        url = f"{self.host}/api/generate"
        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "options": {"num_predict": max_tokens, "temperature": 0.2}
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as e:
            raise RuntimeError(f"Ollama connection error at {self.host}: {e}") from e
        text = data.get("response", "")
        in_tok = data.get("prompt_eval_count", estimate_tokens(prompt))
        out_tok = data.get("eval_count", estimate_tokens(text))
        return text, in_tok, out_tok, 0.0


def resolve_provider(provider_type: str, ledger: CostLedger, *, budget: Budget | None = None,
                     model: str | None = None, cassette: Cassette | None = None) -> Provider:
    """Factory helper to instantiate the configured provider."""
    ptype = (provider_type or "anthropic").lower()
    if ptype == "anthropic":
        if budget is None:
            raise BudgetError("AnthropicProvider requires a budget configuration")
        return AnthropicProvider(ledger, budget, model=model or DEFAULT_MODEL, cassette=cassette)
    if ptype == "openai":
        if budget is None:
            raise BudgetError("OpenAIProvider requires a budget configuration")
        return OpenAIProvider(ledger, budget, model=model or "gpt-4o", cassette=cassette)
    if ptype == "gemini":
        if budget is None:
            raise BudgetError("GeminiProvider requires a budget configuration")
        return GeminiProvider(ledger, budget, model=model or "gemini-2.0-flash", cassette=cassette)
    if ptype == "ollama":
        return OllamaProvider(ledger, model=model or "qwen2.5-coder:7b", cassette=cassette)
    if ptype == "replay":
        if cassette is None:
            raise ValueError("ReplayProvider requires a cassette")
        return ReplayProvider(ledger, cassette, model=model or DEFAULT_MODEL)
    raise ValueError(f"Unknown provider type: {provider_type!r}")


class ScriptedProvider(Provider):
    """SYNTHETIC, offline: answers each role from a queue of human-written responses and
    records them into a cassette marked `"source": "scripted"`, so the exact prompt/response
    pairs can be replayed later by ReplayProvider. It is never a model and costs nothing;
    anything produced with it must be reported as scripted, not as model output."""

    def __init__(self, ledger: CostLedger, answers: dict[str, list[str]], cassette: Cassette,
                 model: str = "scripted"):
        super().__init__(ledger, model, cassette)
        self.answers = {k: list(v) for k, v in answers.items()}

    def _raw(self, role, prompt, max_tokens, key):
        q = self.answers.get(role) or []
        if not q:
            raise ReplayMiss(f"scripted provider has no answer left for role={role}")
        text = q.pop(0)
        self.cassette.put(key, {"role": role, "model": self.model, "text": text, "in_tok": 0, "out_tok": 0,
                                "source": "scripted", "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()})
        return text, 0, 0, 0.0
