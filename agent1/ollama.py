"""Local-only Ollama structured-output client."""
import json
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

from .core import Agent1Error


class OllamaClient:
    def __init__(self, base_url="http://127.0.0.1:11434", timeout=180, retries=1):
        if not base_url.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]")):
            raise Agent1Error("Ollama endpoint must be loopback-local")
        self.base_url, self.timeout, self.retries = base_url.rstrip("/"), timeout, retries
        self.opener = build_opener(ProxyHandler({}))

    def generate(self, model, prompt, schema):
        body = {"model": model, "prompt": prompt, "stream": False, "format": schema,
                "options": {"temperature": 0, "seed": 1}}
        last = None
        for _ in range(self.retries + 1):
            try:
                request = Request(f"{self.base_url}/api/generate", json.dumps(body).encode(),
                                  {"Content-Type": "application/json"})
                with self.opener.open(request, timeout=self.timeout) as response:
                    result = json.load(response)
                return result["response"], {k: result.get(k) for k in ("created_at", "done_reason", "total_duration", "eval_count")}
            except (URLError, OSError, KeyError, json.JSONDecodeError) as error:
                last = error
        raise Agent1Error(f"Local Ollama request failed after {self.retries + 1} attempt(s): {last}")
