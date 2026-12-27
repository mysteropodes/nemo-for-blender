"""Un faux service d'IA sur cette machine, qui parle comme Claude, OpenAI ou les autres, et note tout ce qu'il reçoit. SUITE : ses réponses, dans l'ordre ; une réponse peut être une fonction du corps reçu, ou (code, corps)"""
import base64, http.server, json, threading, urllib.error, urllib.parse, urllib.request
RECU, SUITE = [], []


def claude(texte="", *appels):
    C = [{"type": "thinking", "thinking": "", "signature": "sceau"}, *([{"type": "text", "text": texte}] if texte else []), *({"type": "tool_use", "id": f"toolu_{len(RECU)}_{k}", "name": n, "input": a} for k, (n, a) in enumerate(appels))]
    return {"type": "message", "role": "assistant", "content": C, "stop_reason": "tool_use" if appels else "end_turn"}
def chat(texte="", *appels):
    T = [{"id": f"call|{len(RECU)}.{k}", "type": "function", "extra_content": {"google": {"thought_signature": "sceau"}}, "function": {"name": n, "arguments": a if isinstance(a, str) else json.dumps(a)}} for k, (n, a) in enumerate(appels)]
    return {"choices": [{"message": {"role": "assistant", "content": texte or None, **({"tool_calls": T} if T else {})}, "finish_reason": "tool_calls" if T else "stop"}]}
def reponses(texte="", *appels):
    return {"status": "completed", "output": [{"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "sceau"}, *([{"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": texte}]}] if texte else []),
                                             *({"type": "function_call", "id": f"fc_{k}", "call_id": f"call_{len(RECU)}_{k}", "name": n, "arguments": json.dumps(a)} for k, (n, a) in enumerate(appels))]}


def flux(d, vide=False):
    """La même réponse, par morceaux. vide : la dernière ligne ne redit pas ce qui précède"""
    L = [{"type": "response.created", "response": {}}, *({"type": "response.output_item.done", "item": x} for x in d.get("output", ())), {"type": "response.completed", "response": {**d, **({"output": []} if vide else {})}}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in L).encode()
def carte(**d):
    """La carte d'identité que rend ChatGPT"""
    return ".".join(base64.urlsafe_b64encode(b).rstrip(b"=").decode() for b in (b"{}", json.dumps(d).encode(), b"sceau"))
def va(url):
    """Le navigateur"""
    try: return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=5).status
    except urllib.error.HTTPError as e: return e.code


class _S(http.server.BaseHTTPRequestHandler):
    def _rend(self, code, d, **h):
        b = d if isinstance(d, bytes) else json.dumps(d).encode()
        self.send_response(code); self.send_header("Content-Length", str(len(b)))
        for k, v in h.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        RECU.append((self.path, {k.lower(): v for k, v in self.headers.items()}, None))
        if self.path.startswith("/renvoi"): return self._rend(302, {}, Location="http://127.0.0.1:%d/vole" % self.server.server_port)
        if self.path == "/abo/models": return self._rend(200, {"models": [{"slug": "gpt-6.3-astra", "visibility": "list"}, {"slug": "gpt-6.2-sol", "visibility": "list"}, {"slug": "gpt-interne-sol", "visibility": "hide"}]})
        if "models" in self.path: return self._rend(200, {"data": [{"id": n} for n in MODELES]})
        self._rend(200, {})
    def do_POST(self):
        b = self.rfile.read(int(self.headers["Content-Length"])); d = json.loads(b) if b[:1] == b"{" else {k: v[0] for k, v in urllib.parse.parse_qs(b.decode()).items()}; RECU.append((self.path, {k.lower(): v for k, v in self.headers.items()}, d))
        r = SUITE.pop(0) if SUITE else (500, {"error": {"message": "rien à dire"}})
        r = r(d) if callable(r) else r
        self._rend(*(r if isinstance(r, tuple) else (200, r)))
    def log_message(self, *_a): pass


MODELES = ["claude-haiku-5-5", "claude-opus-5-6", "claude-sonnet-5-6"]
S = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _S)
threading.Thread(target=S.serve_forever, daemon=True).start()
ICI = f"http://127.0.0.1:{S.server_port}/v1"
