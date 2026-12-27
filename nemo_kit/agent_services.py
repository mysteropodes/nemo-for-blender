"""Les IA que l'agent sait appeler, et leur façon de parler. Le fil de la conversation est gardé sous une seule forme ; chaque service reçoit la sienne.
Un tour du fil : {"qui": "moi", "texte", "images"} ; {"qui": "ia", "texte", "appels", "brut", "par"} ; {"qui": "outils", "rend": [{"id", "nom", "texte", "images", "rate"}]}. Une image : (genre, base64)."""
import ipaddress
import json
import re
import urllib.parse

VERSION = "2026-10-21"                                  # de l'API de Claude
REPLI = "server-side-fallback-2026-07-01"
A_REPLI = ("claude-opus-5-6", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-6", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1")
LONG = 16000                                            # jetons : la plus longue réponse demandée à Claude

# clé : (nom, adresse, façon de parler, où trouver une clé ou le programme, modèles préférés dans l'ordre ; un nombre entre parenthèses : prendre le plus grand)
_GPT = (r"gpt-(\d+)\.?(\d*)-sol$", r"gpt-(\d+)\.?(\d*)-astra$", r"gpt-(\d+)\.?(\d*)$")
SERVICES = {
    "chatgpt": ("ChatGPT", "https://api.openai.com/v1", "abonnement", "https://chatgpt.com/settings/usage", _GPT),     # sans clé : voir agent_connexion.py
    "claude": ("Claude", "https://api.anthropic.com/v1", "claude", "https://platform.claude.com/settings/keys", (r"claude-opus-5-6$", r"claude-opus-(\d+)-(\d+)$", r"claude-sonnet-(\d+)-(\d+)$", r"claude-")),
    "openai": ("OpenAI", "https://api.openai.com/v1", "reponses", "https://platform.openai.com/api-keys", _GPT),
    "gemini": ("Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "chat", "https://aistudio.google.com/apikey", (r"gemini-flash-latest$", r"gemini-(\d+)\.?(\d*)-flash$", r"gemini-(\d+)\.?(\d*)-pro", r"gemini-")),
    "mistral": ("Mistral", "https://api.mistral.ai/v1", "chat", "https://console.mistral.ai/api-keys", (r"mistral-large-latest$", r"mistral-medium-latest$", r"mistral-")),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1", "chat", "https://openrouter.ai/settings/keys", (r"anthropic/claude-opus-(\d+)\.?(\d*)$", r"openai/gpt-(\d+)\.?(\d*)")),
    "ollama": ("Ollama", "http://127.0.0.1:11434/v1", "chat", "https://ollama.com/download", (r"qwen(\d+)\.?(\d*)-?vl", r"qwen(\d+)\.?(\d*)", r"gemma(\d+)", r"mistral|ministral")),
    "lmstudio": ("LM Studio", "http://127.0.0.1:1234/v1", "chat", "https://lmstudio.ai/download", (r"qwen(\d+)\.?(\d*)-?vl", r"qwen(\d+)\.?(\d*)", r"gemma-?(\d+)")),
    "autre": ("Autre service", "", "chat", "", ()),
}
MUETS = re.compile(r"embed|whisper|tts|audio|realtime|moderation|image|dall|sora|veo|imagen|transcri|search|ocr|rerank|live|lyria|computer", re.I)     # ne tiennent pas une conversation avec des outils


# ---------------------------------------------------------------- l'adresse
def ici(url):
    """Cette adresse reste-t-elle sur cette machine ?"""
    h = urllib.parse.urlsplit(url).hostname or ""
    if h == "localhost":
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def adresse(t):
    """L'adresse d'un service, vérifiée. Vide : elle ne va pas. En clair (http) seulement sur cette machine : ailleurs, la clé passerait à la vue de tous"""
    t = t.strip().rstrip("/")
    t = re.sub(r"/(chat/completions|models|messages|responses)$", "", t)
    try:
        u = urllib.parse.urlsplit(t)
        bon = u.hostname and not u.username and not u.password and not u.query and not u.fragment and (u.port is None or u.port > 0)
    except ValueError:
        return ""
    return t if bon and t.isprintable() and " " not in t and (u.scheme == "https" or u.scheme == "http" and ici(t)) else ""


def reconnait(k, choisi=""):
    """À quel service va cette clé ? D'après son début, sinon celui qu'on vient de choisir. Vide : on ne sait pas, elle ne part nulle part"""
    k = k.strip()
    if not re.fullmatch(r"[\x21-\x7e]{20,600}", k) or "://" in k:
        return ""
    if choisi == "autre":
        return choisi
    for debut, s in (("sk-ant-", "claude"), ("sk-or-", "openrouter"), ("AIza", "gemini"), ("AQ.", "gemini"), ("sk-", "openai")):
        if k.startswith(debut):
            return s
    return choisi if choisi == "mistral" and k.isalnum() else ""


# ---------------------------------------------------------------- les modèles
def modeles(d):
    """Ce que répond /models → les noms de ceux qui savent se servir d'outils, autant que le service le dit"""
    out = []
    if isinstance(d, dict) and isinstance(d.get("models"), list):       # par l'abonnement ChatGPT : leur ordre est celui du service
        return [m["slug"] for m in d["models"] if isinstance(m, dict) and m.get("visibility") == "list" and isinstance(m.get("slug"), str)]
    for m in (d.get("data") or []) if isinstance(d, dict) else []:
        n = str(m.get("id") or "").removeprefix("models/") if isinstance(m, dict) else ""
        p = m.get("supported_parameters") if n else None
        k = m.get("capabilities") if n else None
        if n and not MUETS.search(n) and (not isinstance(p, list) or "tools" in p) and not (isinstance(k, dict) and k.get("function_calling") is False):
            out.append(n)
    return sorted(dict.fromkeys(out), key=str.lower)


def choisit(service, L):
    """Le modèle à prendre quand la personne n'a rien choisi"""
    for q in SERVICES[service][4]:
        got = [(tuple(int(x or 0) for x in m.groups()), n) for n in L if (m := re.match(q, n, re.I))]
        if got:
            return max(got)[1]
    return L[0] if L else ""


# ---------------------------------------------------------------- la demande
def entetes(genre, cle, modele=""):
    h = {"Content-Type": "application/json", "User-Agent": "Nemo-Kit"}
    if genre == "claude":
        h.update({"x-api-key": cle, "anthropic-version": VERSION})
        if modele in A_REPLI:
            h["anthropic-beta"] = REPLI
    elif cle:
        h["Authorization"] = "Bearer " + cle
    return h


def demande(genre, modele, consigne, outils, fil, par):
    """(suite de l'adresse, corps) pour demander la suite du fil. par : (service, modèle), pour ne rendre qu'à lui ce qu'il a écrit sous sa forme"""
    if genre == "claude":
        d = {"model": modele, "max_tokens": LONG, "system": consigne, "tools": [{"name": o["nom"], "description": o["aide"], "input_schema": o["recoit"]} for o in outils],
             "cache_control": {"type": "ephemeral"}, "messages": [_claude(t, par) for t in fil]}
        return "/messages", {**d, "fallbacks": "default"} if modele in A_REPLI else d
    if genre in ("reponses", "abonnement"):
        return "/responses", {"model": modele, **({"stream": True} if genre == "abonnement" else {}), "instructions": consigne, "store": False, "include": ["reasoning.encrypted_content"],
                              "tools": [{"type": "function", "name": o["nom"], "description": o["aide"], "parameters": o["recoit"], "strict": False} for o in outils],
                              "input": [x for t in fil for x in _reponses(t, par)]}
    return "/chat/completions", {"model": modele, "tools": [{"type": "function", "function": {"name": o["nom"], "description": o["aide"], "parameters": o["recoit"]}} for o in outils],
                                 "messages": [{"role": "system", "content": consigne}, *(x for t in fil for x in _chat(t, par))]}


def _ident(i):
    """Un identifiant d'appel que tous les services acceptent"""
    return re.sub(r"[^a-zA-Z0-9_-]", "_", str(i))[:64] or "appel"


def _claude(t, par):
    image = lambda q: {"type": "image", "source": {"type": "base64", "media_type": q[0], "data": q[1]}}
    if t["qui"] == "moi":
        return {"role": "user", "content": [*map(image, t["images"]), {"type": "text", "text": t["texte"]}]}
    if t["qui"] == "ia":
        if t["par"] == par and t["brut"]:
            return {"role": "assistant", "content": t["brut"]}
        return {"role": "assistant", "content": [*([{"type": "text", "text": t["texte"]}] if t["texte"].strip() else []), *({"type": "tool_use", "id": _ident(a["id"]), "name": a["nom"], "input": a["args"]} for a in t["appels"])]}
    return {"role": "user", "content": [{"type": "tool_result", "tool_use_id": _ident(r["id"]), "content": [{"type": "text", "text": r["texte"] or "ok"}, *map(image, r["images"])], **({"is_error": True} if r["rate"] else {})} for r in t["rend"]]}


def _reponses(t, par):
    image = lambda q: {"type": "input_image", "image_url": f"data:{q[0]};base64,{q[1]}"}
    if t["qui"] == "moi":
        return [{"role": "user", "content": [*map(image, t["images"]), {"type": "input_text", "text": t["texte"]}]}]
    if t["qui"] == "ia":
        if t["par"] == par and t["brut"]:
            return t["brut"]
        return [*([{"role": "assistant", "content": t["texte"]}] if t["texte"].strip() else []), *({"type": "function_call", "call_id": _ident(a["id"]), "name": a["nom"], "arguments": json.dumps(a["args"], ensure_ascii=False)} for a in t["appels"])]
    return [{"type": "function_call_output", "call_id": _ident(r["id"]), "output": [{"type": "input_text", "text": ("Erreur : " if r["rate"] else "") + (r["texte"] or "ok")}, *map(image, r["images"])]} for r in t["rend"]]


def _chat(t, par):
    image = lambda q: {"type": "image_url", "image_url": {"url": f"data:{q[0]};base64,{q[1]}"}}
    if t["qui"] == "moi":
        return [{"role": "user", "content": [*map(image, t["images"]), {"type": "text", "text": t["texte"]}] if t["images"] else t["texte"]}]
    if t["qui"] == "ia":
        if t["par"] == par and t["brut"]:
            return [t["brut"]]
        L = [{"id": _ident(a["id"]), "type": "function", "function": {"name": a["nom"], "arguments": json.dumps(a["args"], ensure_ascii=False)}} for a in t["appels"]]
        return [{"role": "assistant", "content": t["texte"], **({"tool_calls": L} if L else {})}]
    pareil = t.get("par") == par                        # le service attend son propre identifiant, tel quel
    out = [{"role": "tool", "tool_call_id": r["id"] if pareil else _ident(r["id"]), "content": ("Erreur : " if r["rate"] else "") + (r["texte"] or "ok")} for r in t["rend"]]
    L = [q for r in t["rend"] for q in r["images"]]     # ici, le résultat d'un outil ne peut pas porter d'image : elle suit, dans un message
    return out + ([{"role": "user", "content": [*map(image, L), {"type": "text", "text": "Voici l'image demandée."}]}] if L else [])


# ---------------------------------------------------------------- la réponse
def _args(v):
    """Ce que l'IA donne à un outil. None : illisible, l'outil ne part pas"""
    try:
        d = json.loads(v or "{}") if isinstance(v, str) else v
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def reponse(genre, d, par):
    """La réponse du service → (tour, fin). fin : "" tout va bien ; "coupe", "refus", "vide" ou "illisible" sinon. Une réponse coupée ou refusée ne garde aucun appel"""
    try:
        texte, appels, brut, fin = {"claude": _lit_claude, "reponses": _lit_reponses, "abonnement": _lit_reponses}.get(genre, _lit_chat)(d)
    except (KeyError, TypeError, IndexError, AttributeError):
        return None, "illisible"
    if fin:
        appels, brut = [], None
    if not texte.strip() and not appels:
        return None, fin or "vide"
    return {"qui": "ia", "texte": texte, "appels": appels, "brut": brut, "par": par}, fin


def _lit_claude(d):
    C = d["content"]
    fin = {"refusal": "refus", "max_tokens": "coupe", "model_context_window_exceeded": "plein", "schema_enforcement_failed": "illisible"}.get(d.get("stop_reason"), "")
    A = [{"id": c["id"], "nom": c["name"], "args": _args(c["input"])} for c in C if c["type"] == "tool_use"] if d.get("stop_reason") == "tool_use" else []
    return "\n\n".join(c["text"] for c in C if c["type"] == "text"), A, C, fin


def _lit_reponses(d):
    L = d["output"]
    P = [c for x in L if x["type"] == "message" for c in x["content"]]
    fin = "coupe" if d.get("status") == "incomplete" else "refus" if any(c["type"] == "refusal" for c in P) else ""
    return "\n\n".join(c["text"] for c in P if c["type"] == "output_text"), [{"id": x["call_id"], "nom": x["name"], "args": _args(x["arguments"])} for x in L if x["type"] == "function_call"], L, fin


def _lit_chat(d):
    q = d["choices"][0]
    m = q["message"]
    t = m.get("content") or ""
    if isinstance(t, list):                             # un service rend parfois son texte en morceaux
        t = "\n\n".join(c.get("text") or "" for c in t if isinstance(c, dict) and c.get("type") == "text")
    T = m.get("tool_calls") or []
    for k, c in enumerate(T):
        c.setdefault("type", "function")
        c["id"] = c.get("id") or f"appel_{k}"
    A = [{"id": c["id"], "nom": c["function"]["name"], "args": _args(c["function"].get("arguments"))} for c in T]
    brut = {"role": "assistant", "content": m.get("content") or "", **({"tool_calls": T} if T else {}), **{k: m[k] for k in ("reasoning_details", "reasoning_content") if m.get(k)}}
    return t, A, brut, {"length": "coupe", "content_filter": "refus"}.get(q.get("finish_reason"), "") or ("refus" if m.get("refusal") else "")


# ---------------------------------------------------------------- ce qui n'a pas marché
def message(d):
    """La phrase d'erreur d'un service, où qu'il la range"""
    e = d.get("error", d) if isinstance(d, dict) else d[0] if isinstance(d, list) and d else ""
    e = e.get("error", e) if isinstance(e, dict) else e
    if isinstance(e, dict) and str(e.get("code")).startswith("subscription_sharing"):
        return e["code"]
    t = e.get("message") or e.get("detail") or "" if isinstance(e, dict) else e
    return " ".join(str(t).split())[:240]


def a_sec(code, dit):
    """Le compte n'a plus de crédit : redemander n'y changera rien"""
    return code == 402 or any(m in dit.lower() for m in ("credit balance", "insufficient_quota", "exceeded your current quota", "billing", "usage_limit_exceeded"))


def pourquoi(nom, code, dit, attente=""):
    """Une erreur du service → la phrase à montrer"""
    bas = dit.lower()
    if bas == "subscription_sharing_usage_limit_exceeded":
        return "Ce que l'abonnement ChatGPT permet est épuisé pour l'instant. Le détail est dans les réglages de ChatGPT, Utilisation"
    if bas == "subscription_sharing_user_not_eligible":
        return "Ce compte ChatGPT ne peut pas servir ici : il faut un abonnement Plus ou Pro. Choisir une autre IA"
    if code == 401 or "api key" in bas and code in (400, 403):
        return f"{nom} refuse la clé : elle est fausse, ou elle a été supprimée"
    if a_sec(code, dit):
        return f"{nom} : le compte n'a plus de crédit. Il se recharge sur le site du service"
    if code == 429:
        return f"{nom} a reçu trop de demandes de ce compte. Réessayer dans {attente if attente.isdigit() else 60} s"
    if code >= 500:
        return f"{nom} est surchargé ou en panne. Réessayer dans un moment"
    if "does not support tools" in bas or "tool use" in bas and code == 404:
        return "Ce modèle ne sait pas se servir des outils du kit : en choisir un autre"
    if code == 404 and "model" in bas:
        return "Ce modèle n'existe plus chez ce service : en choisir un autre"
    if "image" in bas and any(m in bas for m in ("support", "vision", "modal")):
        return "Ce modèle ne sait pas lire les images : en choisir un autre"
    if code == 413 or any(m in bas for m in ("too long", "context length", "context window", "too large")):
        return "La conversation est devenue trop longue pour ce modèle : en commencer une nouvelle"
    return f"{nom} ne répond pas comme prévu (erreur {code})" + (f" : {dit}" if dit else "")


def propre(t, maison):
    """Un texte à envoyer, sans le chemin du dossier personnel, qui porte souvent un nom"""
    for m in {maison, maison.replace("\\", "/"), maison.replace("\\", "\\\\")} - {"", "/"}:
        t = re.sub(re.escape(m), "~", t, flags=re.I)
    return t
