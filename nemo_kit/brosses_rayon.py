"""Le rangement des brosses : les familles du kit, mes dossiers, les favoris, la recherche, et les fichiers à donner. Les réglages sont dans brosses.py"""
import base64
import json
from . import brosse_texture, brosses
from . import brosse_trait as bt
from .brosses import PLAIN, choix

HERE, PACK = "@", ".nemobrosses"                        # « @Encres » : une famille du kit


def families():
    """{clé: (nom, [brosses])} : celles du kit"""
    return {HERE + n: (n, [*((PLAIN,) if i == 0 else ()), *L]) for i, (n, L) in enumerate(bt.FAMILLES.items())}


def dirs():
    return choix.all()["jeux"]


def home(n):
    """Le dossier d'une brosse, "" pour une des miennes qui n'est pas rangée"""
    if not brosses.mine(n):
        return next((k for k, (_n, L) in families().items() if n in L), "")
    d = choix.all()["ou"].get(n, "")
    return d if d in dirs() else ""


def inside(d):
    return [n for n in brosses.store() if home(n) == d]


def exists(n):
    return n == PLAIN or n in brosses.every()


def found(q):
    return [n for n in brosses.store() if q in f"{home(n)} {n}".lower()] + [n for name, L in families().values() for n in L if q in f"{name} {n}".lower()]


def move(n, to):
    if brosses.mine(n):
        choix.put("ou", {**{k: v for k, v in choix.all()["ou"].items() if k != n}, **({n: to} if to else {})})


def new_dir(name):
    """Un dossier de plus → son nom"""
    n, i = name.strip()[:60].replace("/", "-").lstrip(HERE) or "Dossier", 2
    k = n
    while k in dirs():
        k, i = f"{n} {i}", i + 1
    choix.put("jeux", [*dirs(), k])
    return k


def name_dir(d, to):
    """Change son nom, à sa place → faux si le nom est déjà pris"""
    to = to.strip()[:60].replace("/", "-").lstrip(HERE)
    if not to or to != d and to in dirs():
        return False
    choix.put("jeux", [to if k == d else k for k in dirs()])
    choix.put("ou", {k: to if v == d else v for k, v in choix.all()["ou"].items()})
    return True


def drop_dir(d):
    """Enlève un dossier ; ses brosses restent, hors des dossiers"""
    choix.put("jeux", [k for k in dirs() if k != d])
    choix.put("ou", {k: v for k, v in choix.all()["ou"].items() if v != d})


# ---------------------------------------------------------------- donner et recevoir
def pack(path, names):
    """Écrit ces brosses dans un fichier → combien"""
    L = [{"nom": n, "dossier": home(n), "reglages": brosses.every()[n]} for n in names if n in brosses.every()]
    I = {n: base64.b64encode(d).decode() for n in {q["reglages"]["image"] for q in L} if n[:1] == brosse_texture.MIENNE for d in [brosse_texture.donne(n)] if d}
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"nemo_kit": "brosses", "brosses": L, **({"images": I} if I else {})}, f, ensure_ascii=False, indent=1)
    return len(L)


def unpack(path):
    """Ajoute les brosses d'un fichier reçu, sans rien écraser → leurs noms"""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if not isinstance(d, dict) or not isinstance(d.get("brosses"), list):
        raise ValueError(path)
    out, I, eu = [], d["images"] if isinstance(d.get("images"), dict) else {}, {}
    for q in d["brosses"][:500]:
        if not isinstance(q, dict) or not isinstance(q.get("nom"), str):
            continue
        to = q.get("dossier") if isinstance(q.get("dossier"), str) else ""
        to = to.replace("/", "-")[:60] if to[:1] != HERE else ""
        if to and to not in dirs():
            to = new_dir(to)
        v = brosses.clean(q.get("reglages"))
        n = v["image"]
        if n[:1] == brosse_texture.MIENNE and isinstance(I.get(n), str):
            if n not in eu:
                try:
                    eu[n] = brosse_texture.recoit(n, base64.b64decode(I[n]))
                except (ValueError, OSError, RuntimeError):     # une image abîmée : la brosse arrive sans elle
                    eu[n] = ""
            v["image"] = eu[n]
        out.append(brosses.add(q["nom"], v, to))
    return out
