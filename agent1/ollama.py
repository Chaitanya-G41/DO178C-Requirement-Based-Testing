"""Local-only Ollama structured-output client."""
import json
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from .core import Agent1Error


class OllamaClient:
    def __init__(self, base_url="http://127.0.0.1:11435", timeout=300, retries=0,
                 num_ctx=4096, num_predict=1536, seed=1, temperature=0, keep_alive=0):
        parsed = urlsplit(base_url)
        if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
                or parsed.username or parsed.password or parsed.path not in {"", "/"}
                or parsed.query or parsed.fragment or parsed.port is None):
            raise Agent1Error("Ollama endpoint must be loopback-local")
        self.base_url, self.timeout, self.retries = base_url.rstrip("/"), timeout, retries
        if num_ctx <= 0 or num_predict <= 0 or timeout <= 0 or retries < 0:
            raise Agent1Error("Context, output budget and timeout must be positive; retries nonnegative")
        self.options = {"temperature": temperature, "seed": seed, "num_ctx": num_ctx, "num_predict": num_predict}
        self.keep_alive = keep_alive
        self.opener = build_opener(ProxyHandler({}))

    def generate(self, model, prompt, schema):
        if model.endswith("-cloud") or ":cloud" in model:
            raise Agent1Error("Cloud models are not permitted for offline inference")
        body = {"model": model, "prompt": prompt, "stream": False, "format": schema,
                "think": False, "keep_alive": self.keep_alive,
                "options": self.options}
        last = None
        for _ in range(self.retries + 1):
            try:
                request = Request(f"{self.base_url}/api/generate", json.dumps(body).encode(),
                                  {"Content-Type": "application/json"})
                with self.opener.open(request, timeout=self.timeout) as response:
                    result = json.load(response)
                metadata = {k: result.get(k) for k in (
                    "model", "created_at", "done_reason", "total_duration", "eval_count",
                    "prompt_eval_count", "load_duration", "eval_duration")}
                metadata.update(request_options=self.options, think=False, keep_alive=self.keep_alive,
                                done=result.get("done"), empty_response=not bool(result["response"].strip()))
                return result["response"], metadata
            except (URLError, OSError, KeyError, json.JSONDecodeError) as error:
                last = error
        raise Agent1Error(f"Local Ollama request failed after {self.retries + 1} attempt(s): {last}")
