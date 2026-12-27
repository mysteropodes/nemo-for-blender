"""Ce que veulent dire les réponses de Kitsu : la taille et la durée d'un plan, la liste des tâches, les remarques et leurs dessins, chacun à son image."""
import math
import re
from datetime import datetime

# « v3 00:00:01:06 (31) » : la version, le temps, et l'image comptée à partir de 1. C'est ce que Kitsu écrit à la place de @frame
MARQUE = re.compile(r"v(\d+) (?:\d+:)?\d+:\d+[.:]\d+ \((\d+)\)")
CADENCE = 25.0                                          # celle que Kitsu suppose quand personne ne l'a dite


def nombre(v, defaut=None):
    try:
        x = float(str(v).replace(",", "."))
    except ValueError:
        return defaut
    return x if math.isfinite(x) and x > 0 else defaut


def cadence(plan, projet):
    return next((v for v in (nombre((plan.get("data") or {}).get("fps")), nombre(plan.get("fps")), nombre(projet.get("fps"))) if v and v <= 240), CADENCE)


def taille(plan, projet):
    """Le premier « 1920x1080 » qu'on trouve : celui du plan, puis celui du projet"""
    for v in ((plan.get("data") or {}).get("resolution"), projet.get("resolution")):
        m = re.fullmatch(r"\s*(\d+)\s*[xX×*]\s*(\d+)\s*", str(v or ""))
        if m and all(16 <= int(q) <= 16384 for q in m.groups()):
            return int(m[1]), int(m[2])
    return 1920, 1080


def duree(plan, projet):
    """En images : le nombre donné, sinon l'écart entre la première et la dernière, sinon cinq secondes"""
    n = nombre(plan.get("nb_frames"))
    d = plan.get("data") or {}
    a, b = nombre(d.get("frame_in")), nombre(d.get("frame_out"))
    if not n and a and b and b >= a:
        n = b - a + 1
    return max(1, min(1_000_000, round(n or cadence(plan, projet) * 5)))


def taches(plans, genres, miennes=None):
    """[(tâche, plan, « Séquence / Plan · Tâche »)], dans l'ordre des noms. miennes : l'identifiant de la personne, pour ne garder que les siennes"""
    out = []
    for p in plans:
        if p.get("canceled"):
            continue
        ou = " / ".join(q for q in (p.get("episode_name"), p.get("sequence_name"), p.get("name")) if q)
        for t in p.get("tasks") or ():
            if miennes is None or miennes in (t.get("assignees") or ()):
                out.append((t, p, f"{ou} · {genres.get(t.get('task_type_id'), '?')}"))
    return sorted(out, key=lambda q: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", q[2])])


def etats(L, chef):
    """Les états qu'on peut donner en envoyant une version, celui qui demande un avis d'abord"""
    bons = [e for e in L if not e.get("archived") and not e.get("for_concept") and (chef or e.get("is_artist_allowed", True))]
    return sorted(bons, key=lambda e: (not e.get("is_feedback_request"), e.get("priority") or 0, e.get("name") or ""))


# ---------------------------------------------------------------- les remarques
def decoupe(texte):
    """Une remarque peut parler de plusieurs images → [(version, image depuis 0, texte)]. Ce qui précède la première marque la rejoint"""
    M = list(MARQUE.finditer(texte or ""))
    if not M:
        return [(None, None, (texte or "").strip())]
    out = []
    for i, m in enumerate(M):
        avant = texte[:m.start()] if i == 0 else ""
        dit = " ".join((avant + " " + texte[m.end():M[i + 1].start() if i + 1 < len(M) else None]).split())
        out.append((int(m[1]), max(0, int(m[2]) - 1), dit))
    return out


def nom(p):
    p = p or {}
    return p.get("full_name") or " ".join(q for q in (p.get("first_name"), p.get("last_name")) if q)


def _date(v):
    """Kitsu donne l'heure universelle sans le dire"""
    return str(v)[:19] + "Z" if v else ""


def _tour(*L):
    """Un nombre qui monte à chaque retouche faite dans Kitsu : la version la plus récente l'emporte quand deux personnes ont lu à des moments différents"""
    try:
        return max(0, int((max(datetime.fromisoformat(str(v)[:19]) for v in L if v) - datetime(2020, 1, 1)).total_seconds()))
    except ValueError:
        return 0


def remarques(commentaires, dessins, gens, cad, depart=0):
    """Tout ce qu'on a dit d'une tâche, dans la forme de remarques.py. commentaires : ceux de la tâche ; dessins : ses versions, avec leurs annotations ; gens : {identifiant: nom} ; depart : la première image de la compo"""
    out, version = [], None
    for c in sorted(commentaires, key=lambda c: c.get("created_at") or ""):
        version = next((p.get("revision") for p in c.get("previews") or ()), version)      # comme Kitsu : une remarque parle de la dernière version envoyée avant elle
        qui = nom(c.get("person")) or gens.get(c.get("person_id"), "")
        base = {"auteur": qui, "date": _date(c.get("created_at")), "tour": _tour(c.get("created_at"), c.get("updated_at"))}
        rep = [{"id": r.get("id"), "auteur": gens.get(r.get("person_id"), ""), "texte": r.get("text") or "", "date": _date(r.get("date"))} for r in c.get("replies") or ()]
        for i, (v, f, t) in enumerate(decoupe(c.get("text"))):
            if t or f is not None:
                out.append({**base, "id": f"{c['id']}/{i}", "version": v or version, "image": None if f is None else depart + f, "texte": t, "reponses": rep if i == 0 else []})
        for i, q in enumerate(c.get("checklist") or ()):
            f = nombre(q.get("frame"))                  # comptée à partir de 1, comme dans le texte
            out.append({**base, "id": f"{c['id']}/case{i}", "version": q.get("revision") or version, "image": None if f is None else depart + int(f) - 1, "texte": q.get("text") or "", "fait": bool(q.get("checked"))})
    for p in dessins:
        for a in p.get("annotations") or ():
            r = _dessin(p, a, gens, cad, depart)
            if r:
                out.append(r)
    return out


def _dessin(p, a, gens, cad, depart):
    O = [o for o in (a.get("drawing") or {}).get("objects") or () if isinstance(o, dict)]
    T = [t for o in O for t in traits(o)]
    mots = " ".join(str(o.get("text")).strip() for o in O if o.get("text"))
    s = nombre(a.get("time"), 0)
    if not O:
        return None
    f = round(s / (round(1 / cad, 4)))                  # Kitsu arrondit la durée d'une image à quatre chiffres : compter comme lui, sinon l'image dérive
    qui = ", ".join(dict.fromkeys(q for q in (gens.get(o.get("createdBy") or o.get("person_id"), "") for o in O) if q))
    return {"id": f"{p['id']}/{f}", "version": p.get("revision"), "image": depart + f, "texte": mots or "Dessin sur l'image", "auteur": qui, "date": _date(p.get("created_at")), "traits": T, "tour": _tour(p.get("created_at"), p.get("updated_at"))}


# ---------------------------------------------------------------- les dessins
def couleur(t):
    """« #f40 », « #ff4400 » ou « rgb(255, 68, 0) » → « FF4400 »"""
    m = re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", str(t or ""))
    if m:
        return (m[1] if len(m[1]) == 6 else "".join(c * 2 for c in m[1])).upper()
    m = re.fullmatch(r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,/\s]+[\d.]+)?\s*\)", str(t or ""))
    return "".join(f"{min(255, round(nombre(q, 0))):02X}" for q in m.groups()) if m else "FF4040"


def _num(o, k, d=0.0):
    v = o.get(k, d)
    return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else d


def traits(o):
    """Les lignes d'un objet dessiné dans Kitsu, chacune à sa place dans l'image. Un trait à la main prend l'épaisseur de sa pression moyenne. Le texte n'a pas de ligne : on le lit dans la remarque"""
    genre, W, H = str(o.get("type") or "").lower(), _num(o, "canvasWidth"), _num(o, "canvasHeight")
    w, h = _num(o, "width"), _num(o, "height")
    if W <= 0 or H <= 0:
        return []
    if genre == "psstroke":
        L = [[(_num(p, "x"), _num(p, "y"), _num(p, "pressure", 1.0)) for p in o.get("strokePoints") or () if isinstance(p, dict)]]
        pivot, w, h = None, 0.0, 0.0                    # la taille écrite s'arrête avant la fin du geste : les points disent la vraie
    elif genre == "path":
        L, pivot = _chemin(o.get("path")), o.get("pathOffset")
    elif genre in {"line", "arrow"}:
        a, b = (_num(o, "x1"), _num(o, "y1"), 1.0), (_num(o, "x2"), _num(o, "y2"), 1.0)
        L, pivot, tete = [[a, b]], {"x": (a[0] + b[0]) / 2, "y": (a[1] + b[1]) / 2}, _num(o, "arrowHeadSize", 15)
        if genre == "arrow" and a[:2] != b[:2] and tete > 0:
            r = math.atan2(b[1] - a[1], b[0] - a[0]) + math.pi
            L.append([(b[0] + math.cos(r + d) * tete, b[1] + math.sin(r + d) * tete, 1.0) for d in (-math.pi / 6, math.pi / 6)])
            L[1].insert(1, b)
    elif genre == "rect":
        L, pivot = [[(x, y, 1.0) for x, y in ((0, 0), (w, 0), (w, h), (0, h), (0, 0))]], {"x": w / 2, "y": h / 2}
    elif genre in {"ellipse", "circle"}:
        L, pivot = [[(w / 2 * (1 + math.cos(i * math.pi / 18)), h / 2 * (1 + math.sin(i * math.pi / 18)), 1.0) for i in range(37)]], {"x": w / 2, "y": h / 2}
    else:
        return []
    P = [p for l in L for p in l]
    if not P:
        return []
    x0, x1, y0, y1 = min(p[0] for p in P), max(p[0] for p in P), min(p[1] for p in P), max(p[1] for p in P)
    e = _num(o, "strokeWidth", 1)
    o = {"left": x0 - e / 2, "top": y0 - e / 2, **o}    # un objet écrit à la main n'a parfois que ses points
    va = _place(o, (w or x1 - x0) + e, (h or y1 - y0) + e, (_num(pivot, "x"), _num(pivot, "y")) if isinstance(pivot, dict) else ((x0 + x1) / 2, (y0 + y1) / 2))
    gros, c = max(.5, e) / W, couleur(o.get("stroke") or o.get("fill"))
    return [{"teinte": c, "epais": gros * sum(p[2] for p in l) / len(l), "points": [v for p in l for x, y in (va(*p[:2]),) for v in (x / W, y / H)]} for l in L if len(l) > 1]


def _place(o, w, h, pivot):
    """Du repère de l'objet à celui de la toile : agrandi, tourné autour de son point d'attache, posé. Sa boîte compte l'épaisseur du trait, moitié de chaque côté"""
    a, kx, ky = math.radians(_num(o, "angle")), _num(o, "scaleX", 1) or 1, _num(o, "scaleY", 1) or 1
    ca, sa, g, t = math.cos(a), math.sin(a), _num(o, "left"), _num(o, "top")
    dx, dy = ({"center": 0.0, "right": -.5, "bottom": -.5}.get(o.get(q), .5) * v for q, v in (("originX", w * kx), ("originY", h * ky)))
    cx, cy = g + dx * ca - dy * sa, t + dx * sa + dy * ca

    def va(x, y):
        x, y = (x - pivot[0]) * kx, (y - pivot[1]) * ky
        return x * ca - y * sa + cx, x * sa + y * ca + cy
    return va


def _chemin(p):
    """Un tracé du web, ses courbes en petits segments"""
    out, la = [], (0.0, 0.0)
    for q in p if isinstance(p, list) else ():
        if not isinstance(q, list) or not q or not all(isinstance(v, (int, float)) for v in q[1:]):
            continue
        k, v = str(q[0]).upper(), q[1:]
        P = [la, *zip(v[::2], v[1::2])]
        if k == "M" and len(v) >= 2:
            out.append([(*P[1], 1.0)])
        elif k in "LQC" and out and len(P) == {"L": 2, "Q": 3, "C": 4}[k]:
            for i in range(1, 2 if k == "L" else 9):
                D, s = P, i / (1 if k == "L" else 8)
                while len(D) > 1:
                    D = [(a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s) for a, b in zip(D, D[1:])]
                out[-1].append((*D[0], 1.0))
        elif k == "Z" and out:
            out[-1].append(out[-1][0])
        if len(v) >= 2:
            la = P[-1]
    return out
