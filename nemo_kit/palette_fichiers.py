"""Les palettes dans des fichiers : .ase, que lisent la plupart des logiciels de dessin, .gpl (Krita, GIMP, Inkscape), .css et .txt. Une palette, ici, c'est (dossier, nom, [(nom de la teinte, couleur)])."""
import os
import re
import struct
from .couleurs import from_hex, hexa, linear, srgb

ECRITS = (".ase", ".gpl", ".css", ".txt")


# ---------------------------------------------------------------- lire
def _ase(data):
    """[(nom du groupe, teintes)] ; les teintes hors de tout groupe sont sous « »"""
    if data[:4] != b"ASEF":
        raise ValueError("Ce fichier n'est pas un .ase")
    n, p, out, now = struct.unpack(">I", data[8:12])[0], 12, [("", [])], 0
    for _b in range(n):
        kind, ln = struct.unpack(">HI", data[p:p + 6])
        q, p = data[p + 6:p + 6 + ln], p + 6 + ln
        if kind == 0xC002:
            now = 0
        if kind not in {1, 0xC001}:
            continue
        c = struct.unpack(">H", q[:2])[0]
        name, r = q[2:2 + c * 2].decode("utf-16-be").rstrip("\0"), 2 + c * 2
        if kind == 0xC001:
            out.append((name, []))
            now = len(out) - 1
            continue
        model, r = q[r:r + 4].decode().strip().upper(), r + 4
        k = {"RGB": 3, "CMYK": 4, "LAB": 3}.get(model, 1)
        v = struct.unpack(f">{k}f", q[r:r + 4 * k])
        if model == "RGB":
            out[now][1].append((name, tuple(linear(x) for x in v)))
        elif model == "GRAY":
            out[now][1].append((name, (linear(v[0]),) * 3))
        elif model == "CMYK":
            out[now][1].append((name, tuple(linear((1 - x) * (1 - v[3])) for x in v[:3])))
    return [(g, [("" if n == hexa(c) else n, c) for n, c in W]) for g, W in out if W]           # une teinte qui n'a que son code pour nom n'en a pas


def read_ase(data):
    """Toutes les teintes d'un .ase (rouge vert bleu, gris, quadrichromie), sans leurs groupes"""
    return [w for _g, W in _ase(data) for w in W]


def read_gpl(text):
    """(nom, teintes) d'une palette de GIMP ou de Krita"""
    nom, out = "", []
    for l in text.splitlines()[1:]:
        if l.lower().startswith("name:"):
            nom = l[5:].strip()
        m = re.match(r"\s*(\d+)\s+(\d+)\s+(\d+)[ \t]*(.*)", l)
        if m:
            t = m[4].strip()
            out.append(("" if t.lower() in {"untitled", "index"} else t, tuple(linear(min(255, int(m[k])) / 255) for k in (1, 2, 3))))
    return nom, out


def read_text(text):
    """Toutes les couleurs écrites en hexadécimal dans un texte : une liste, une adresse coolors, du CSS…"""
    seen, out = set(), []
    text = re.sub(r"""url\(\s*["']?#[^)]*\)|href\s*=\s*["']#[^"']*["']|&#[0-9a-zA-Z]+;|#[\w-]+(?=[^;{}"'\n]*\{)""", " ", text)      # des noms de dégradés ou de règles, pas des couleurs
    code, nu = r"(?<![0-9A-Za-z&])#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![0-9A-Za-z])", r"([0-9a-fA-F]{6})(?![0-9A-Za-z])"
    before = r"(?<=[-/])" if re.search(code, text) else r"(?<![0-9A-Za-z.])"      # sans dièse : comme dans une adresse coolors, ou partout s'il n'y a aucun dièse
    for m in re.finditer(code if "<svg" in text else f"{code}|{before}{nu}", text):      # un dessin a trop de nombres pour ça
        h = next(g for g in m.groups() if g)
        h = h[:6] if len(h) > 4 else h[:3]
        if h.upper() not in seen:
            seen.add(h.upper())
            out.append(("", from_hex(h)))
    return out


def lire(path):
    """Les palettes d'un fichier : une par groupe d'un .ase, rangées dans un dossier au nom du fichier ; une seule sinon"""
    with open(path, "rb") as f:
        d = f.read()
    nom, fin = os.path.splitext(os.path.basename(path))
    if fin.lower() == ".ase":
        G = _ase(d)
        out = []
        for g, W in G:
            *d, n = couper(g)
            out.append(("/".join(d) or (nom if len(G) > 1 else ""), n or nom, W))
        return out
    t = d.decode("utf-8", "replace")
    if t.lstrip("\ufeff").startswith("GIMP Palette"):
        g, W = read_gpl(t)
        return [("", g or nom, W)] if W else []
    W = read_text(t)
    return [("", nom, W)] if W else []


def couper(chemin):
    """« Client / Affiche » → ["Client", "Affiche"]"""
    return [q.strip() for q in chemin.split("/") if q.strip()] or [""]


def propre(dossier):
    """Un nom de dossier tel qu'on le range : sans barre en trop ni espace autour"""
    return "/".join(q for q in couper(dossier) if q and q.strip("."))


# ---------------------------------------------------------------- écrire
def _nom16(s):
    s = s[:200] + "\0"
    b = s.encode("utf-16-be")
    return struct.pack(">H", len(b) // 2) + b


def write_ase(P):
    """Un groupe par palette, « dossier/nom »"""
    B = []
    for d, n, W in P:
        B.append((0xC001, _nom16("/".join(q for q in (d, n.replace("/", "-")) if q))))
        B += [(1, _nom16(t or hexa(c)) + b"RGB " + struct.pack(">3fH", *(srgb(v) for v in c[:3]), 0)) for t, c in W]
        B.append((0xC002, b""))
    return b"ASEF" + struct.pack(">HHI", 1, 0, len(B)) + b"".join(struct.pack(">HI", k, len(b)) + b for k, b in B)


def _regle(t, pris):
    """Un nom de variable CSS, une seule fois dans le fichier"""
    r = re.sub(r"[^\w]+", "-", t.casefold()).strip("-_") or "couleur"
    n, k = r, 2
    while n in pris:
        n, k = f"{r}-{k}", k + 1
    pris.add(n)
    return n


def write(path, P):
    """Écrit ces palettes ; la fin du nom choisit le format"""
    fin, seul = os.path.splitext(path)[1].lower(), len(P) == 1
    if fin == ".ase":
        d = write_ase(P)
    elif fin == ".gpl":
        nom = P[0][1] if seul else os.path.splitext(os.path.basename(path))[0]
        L = ["GIMP Palette", "Name: " + " ".join(nom.split()), "Columns: 0", "#"]
        for _d, n, W in P:
            L += ["{:3d} {:3d} {:3d}\t{}".format(*(round(srgb(v) * 255) for v in c[:3]), t or (hexa(c) if seul else f"{n} {hexa(c)}")) for t, c in W]
        d = "\n".join(L + [""]).encode()
    elif fin == ".css":
        pris, L = set(), [":root {"]
        for q, n, W in P:
            L.append("  /* " + "/".join(x for x in (q, n) if x).replace("*/", "") + " */")
            L += [f"  --{_regle(t or f'{n}-{i}', pris)}: #{hexa(c)};" for i, (t, c) in enumerate(W, 1)]
        d = "\n".join(L + ["}", ""]).encode()
    elif fin == ".txt":
        d = "\n".join(["#" + hexa(c) for _d, _n, W in P for _t, c in W] + [""]).encode()
    else:
        raise ValueError(f"Format inconnu : {fin}")
    t = path + ".tmp"
    with open(t, "wb") as f:
        f.write(d)
    os.replace(t, path)
