"""Le rayon des préréglages : les miens, rangés dans de vrais dossiers du disque, et ceux qui sont livrés.
Un préréglage, c'est un fichier .json ; à côté, au même nom, .blend pour des calques ou une compo entière, .webp pour sa petite planche de douze images."""
import functools
import json
import os
import re
import shutil
import zipfile
from . import fichiers, machine, presets, text_prets

KINDS = {"CLES": "Images clés", "EFFETS": "Effets", "ANIM": "Animation", "CALQUES": "Calques", "COMPO": "Composition"}
ENDS, PACK, HERE = (".json", ".blend", ".webp"), ".nemopresets", "@"         # « @0/3 » : un préréglage livré, le quatrième du premier rayon ; son numéro ne change pas avec la langue
TEXT = "@T"
choix = fichiers.Choix("prereglages_choisis.json", {"fav": [], "rec": [], "vue": "ALL", "aspect": "VIGN", "plies": []})
_seen, _list = {}, {"L": None, "D": None}
TAKEN = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.I)      # des noms que Windows garde pour lui
LIMIT = {".json": 50e6, ".webp": 20e6, ".blend": 4e9}      # au-delà, un fichier reçu n'est pas un préréglage


# ---------------------------------------------------------------- lire
def stale():
    _list.update(L=None, D=None)


def mine():
    if _list["L"] is None:
        _list["L"] = [k for k in presets.mine() if k[0] != HERE]
    return _list["L"]


def dirs():
    """Tous mes dossiers, même vides"""
    if _list["D"] is None:
        top, out = presets.folder(), []
        for d, D, _f in os.walk(top):
            D[:] = sorted((n for n in D if n[0] != "." and not (d == top and n[0] == HERE)), key=str.lower)
            out += [os.path.relpath(os.path.join(d, n), top).replace(os.sep, "/") for n in D]
        _list["D"] = sorted(out, key=str.lower)
    return _list["D"]


@functools.lru_cache(1)
def ours():
    """Les livrés : {rayon: (son nom, {clé: nom})}"""
    return {**{f"@{g}": (name, {f"@{g}/{n}": q for n, q in enumerate(D)}) for g, (name, D) in enumerate(presets._shelf().items())},
            TEXT: ("Texte animé", {f"{TEXT}/{k}": v[0] for k, v in text_prets.PRESETS.items()})}


def split(key):
    """« Dossier/Nom » → (dossier, nom)"""
    home, _, name = key.rpartition("/")
    return home, name


def title(key):
    home, name = split(key)
    return ours().get(home, ("", {}))[1].get(key, name) if home[:1] == HERE else name


def source(key):
    """(nom, rayon) d'un préréglage livré, comme presets.get les demande"""
    return title(key), ours()[split(key)[0]][0]


def number(name, group):
    """L'inverse : la clé d'un livré"""
    return next((k for g, D in ours().values() if g == group for k, n in D.items() if n == name), "")


def found(q):
    """Tous ceux dont le nom, ou le dossier, contient ce mot"""
    return [k for k in mine() if q in k.lower()] + [k for g, D in ours().values() for k, n in D.items() if q in f"{g} {n}".lower()]


def count(q):
    return sum(q in title(k).lower() for k in found(q))


def meta(key):
    """Ce que dit le fichier d'un préréglage à moi, relu seulement s'il a changé ; {} s'il est illisible"""
    p = presets.path(key)
    try:
        at = os.stat(p).st_mtime_ns
        if _seen.get(p, (0,))[0] != at:
            d = presets.get(key)
            n, kind = d.get("repos"), d.get("genre")
            _seen[p] = at, {"genre": kind if kind in KINDS else "ANIM", "repos": min(11, max(0, n)) if isinstance(n, int) else 0, "duree": d.get("duree", 0.0)}
        return _seen[p][1]
    except (OSError, ValueError):
        return {}


def exists(key):
    return key in ours().get(split(key)[0], ("", {}))[1] if key[:1] == HERE else key in mine()


# ---------------------------------------------------------------- ranger
def clean(name):
    """Un nom que tous les systèmes acceptent"""
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", name).lstrip(" ." + HERE)[:80].strip(" .")
    return n + "_" if TAKEN.fullmatch(n) else n


def _same(a, b):
    """Un seul et même fichier, à des majuscules près"""
    return os.path.exists(a) and os.path.exists(b) and os.path.samefile(a, b)


def free(home, name):
    """La clé d'un préréglage neuf : jamais d'écrasement"""
    base, n = (home + "/" if home else "") + name, 2
    k = base
    while any(os.path.exists(presets.path(k, e)) for e in ENDS):
        k, n = f"{base} {n}", n + 1
    return k


def _follow(old, new):
    """Les favoris et les récents suivent ce qui change de nom ; new vide : ils l'oublient"""
    def to(k):
        return new + k[len(old):] if k == old or k.startswith(old + "/") else k
    for q in ("fav", "rec", "plies"):
        L = choix.all()[q]
        choix.put(q, [to(k) for k in L] if new else [k for k in L if to(k) == k])
    stale()


def move(key, home, name=""):
    """Range un préréglage dans un autre dossier, ou lui donne un autre nom → sa nouvelle clé"""
    here, was = split(key)
    name = clean(name) or was
    if (home, name) == (here, was):
        return key
    new = (home + "/" if home else "") + name
    if not _same(presets.path(key), presets.path(new)):  # seulement des majuscules : le disque croit que le nom est pris
        new = free(home, name)
    for e in ENDS:
        if os.path.exists(presets.path(key, e)):
            os.rename(presets.path(key, e), presets.path(new, e))
    _follow(key, new)
    return new


def drop(key):
    """À la corbeille"""
    for e in ENDS:
        if os.path.exists(presets.path(key, e)):
            machine.trash(presets.path(key, e))
    _follow(key, "")


def new_dir(name, home=""):
    """Un dossier de plus → sa clé. « A/B » : l'un dans l'autre"""
    p = "/".join(q for q in map(clean, name.split("/")) if q)
    if not p:
        return ""
    k = (home + "/" if home else "") + p
    os.makedirs(presets.path(k, ""), exist_ok=True)
    stale()
    return k


def move_dir(old, new):
    """Renomme un dossier, ou le range dans un autre → sa clé, "" si c'est impossible"""
    new = "/".join(q for q in map(clean, new.split("/")) if q)
    if not new or new == old:
        return old
    if new.startswith(old + "/") or os.path.exists(presets.path(new, "")) and not _same(presets.path(old, ""), presets.path(new, "")):
        return ""
    if "/" in new:
        os.makedirs(presets.path(split(new)[0], ""), exist_ok=True)
    os.rename(presets.path(old, ""), presets.path(new, ""))
    _follow(old, new)
    return new


def drop_dir(k):
    machine.trash(presets.path(k, ""))
    _follow(k, "")


def write(key, d):
    os.makedirs(os.path.dirname(presets.path(key)), exist_ok=True)
    with open(presets.path(key), "w", encoding="utf-8") as f:
        json.dump({"nemo_kit": 1, **d}, f, ensure_ascii=False)
    stale()


# ---------------------------------------------------------------- donner et recevoir
def pack(to, keys):
    """Réunit des préréglages dans un seul fichier à donner, dossiers compris → leur nombre"""
    with zipfile.ZipFile(to, "w", zipfile.ZIP_DEFLATED) as z:
        for k in keys:
            for e in ENDS:
                if os.path.exists(presets.path(k, e)):
                    z.write(presets.path(k, e), k + e)
    return len(keys)


def unpack(src):
    """Ajoute ceux d'un fichier reçu, sans rien écraser → leurs clés. Seuls entrent des fichiers de préréglage, à leur place"""
    out = []
    os.makedirs(presets.folder(), exist_ok=True)
    with zipfile.ZipFile(src) as z:
        names = {i.filename: i.file_size for i in z.infolist() if i.filename.endswith(ENDS)}
        if any(n > LIMIT[os.path.splitext(k)[1]] for k, n in names.items()) or sum(names.values()) > shutil.disk_usage(presets.folder()).free / 2:
            raise ValueError(src)
        L = [(n, [q for q in map(clean, n[:-5].split("/")) if q]) for n in sorted(names) if n.endswith(".json")]
        for n, _parts in L:                             # tout est contrôlé avant d'écrire quoi que ce soit
            presets.sound(json.loads(z.read(n).decode("utf-8")))
        for n, parts in L:
            if not parts:
                continue
            home = "/".join(parts[:-1])
            os.makedirs(presets.path(home, "") if home else presets.folder(), exist_ok=True)
            k = free(home, parts[-1])
            for e in ENDS:
                if n[:-5] + e in names:
                    with z.open(n[:-5] + e) as a, open(presets.path(k, e), "wb") as b:
                        shutil.copyfileobj(a, b)
            out.append(k)
    stale()
    return out
