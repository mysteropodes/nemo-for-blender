"""Les tableaux de données du projet (JSON, CSV, TSV) : une expression les lit avec footage("tableau.csv").
Le texte du fichier voyage dans le projet, dans un bloc de texte de Blender : il se lit et se rend même si le fichier n'est plus là.
Rien n'y est jamais exécuté : js/donnees.js le lit comme des données."""
import hashlib
import os
import bpy
from . import expr_notes, formats

CLE, DATE, VU = "ak_donnees", "ak_date", "ak_empreinte"        # sur le bloc : le fichier d'origine, sa date, et l'empreinte de ce qu'il contient
MAX = 20e6                                              # au-delà, le projet et chaque calcul deviendraient trop lourds


def tous():
    return [t for t in bpy.data.texts if CLE in t]


def nom(t):
    """Celui qu'on écrit dans footage(…) : le nom du fichier"""
    return os.path.basename(t[CLE].replace("\\", "/"))


def cite(n):
    return f'footage("{n}").sourceData'


def mode(n):
    """Comment s'en servir, en une ligne"""
    return f"« {n} » se lit dans une expression : {cite(n)}"


def chemin(t):
    return os.path.normpath(bpy.path.abspath(t[CLE], library=t.library))


def trouve(n):
    """Le tableau de ce nom. Les majuscules ne comptent que pour départager"""
    L = [t for t in tous() if nom(t).casefold() == str(n).casefold()]
    return next((t for t in L if nom(t) == n), L[0] if L else None)


def lit(path):
    """Le texte d'un fichier, dans l'un des codages qu'écrivent les tableurs"""
    if os.path.getsize(path) > MAX:
        raise ValueError(f"{os.path.basename(path)} : trop lourd, 20 Mo au plus")
    with open(path, "rb") as f:
        b = f.read()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        t = b.decode("utf-16", "replace")
    else:
        try:
            t = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = b.decode("cp1252", "replace")
    if "\0" in t:
        raise ValueError(f"{os.path.basename(path)} : ce n'est pas un fichier de texte")
    return t.replace("\r\n", "\n").replace("\r", "\n")


def _remplit(t, path):
    s, date = lit(path), os.path.getmtime(path)
    v = hashlib.sha256(s.encode("utf-8", "replace")).hexdigest()[:20]
    neuf = t.get(VU) != v
    if neuf:
        t.from_string(s)
    t[VU], t[DATE] = v, date
    return neuf


def garde(path):
    """Ajoute ce tableau au projet, ou relit celui qui y est déjà → son bloc"""
    p = os.path.normpath(bpy.path.abspath(path))
    if not os.path.isfile(p):
        raise RuntimeError(f"Fichier introuvable : {os.path.basename(p)}")
    t = next((t for t in tous() if chemin(t) == p), None)
    if t is None:
        double = trouve(os.path.basename(p))
        if double is not None:                          # footage(…) ne connaît que le nom : deux fichiers qui le portent se confondraient
            raise ValueError(f"Le projet a déjà un tableau nommé {nom(double)} : le remplacer, ou renommer le fichier")
        s = lit(p)                                      # illisible : rien n'est encore créé
        t = bpy.data.texts.new(os.path.basename(p))
        t.from_string(s)
        t.use_fake_user = True
        t[CLE] = path if path.startswith("//") else p
    _remplit(t, p)
    return t


def relit(t):
    """Relit le fichier → a-t-il changé ?"""
    return _remplit(t, chemin(t))


def pointe(t, path):
    """Le même tableau, lu dans un autre fichier. Les expressions qui citent l'ancien nom suivent"""
    p, vieux = os.path.normpath(bpy.path.abspath(path)), nom(t)
    if os.path.splitext(p)[1].lower() not in formats.DATA:
        raise ValueError("Choisir un fichier JSON, CSV ou TSV")
    double = trouve(os.path.basename(p))
    if double not in (None, t):
        raise ValueError(f"Le projet a déjà un tableau nommé {nom(double)} : le remplacer, ou renommer le fichier")
    _remplit(t, p)
    t[CLE], t.name = p, os.path.basename(p)
    if nom(t) != vieux:
        for o in citent(vieux):
            R = expr_notes.recs(o)
            for r in R.values():
                for g in "\"'`":
                    r["t"] = r["t"].replace(g + vieux + g, g + nom(t) + g)
            expr_notes._save(o, R)


def citent(n):
    """Les calques dont une expression cite ce nom"""
    n = n.casefold()
    return [o for o in bpy.data.objects if expr_notes.KEY in o and any(g + n + g in r.get("t", "").casefold() for r in expr_notes.recs(o).values() for g in "\"'`")]


def lu(n, tout, note):
    """Réponse au moteur d'expressions : l'empreinte du tableau, ou son texte"""
    note("T", str(n))
    t = trouve(n)
    return None if t is None else t.as_string() if tout else t[VU]


def empreinte(n):
    t = trouve(n)
    return t and t[VU]


def reprend(path, objs):
    """Des calques viennent d'un autre projet : les tableaux que citent leurs expressions les suivent"""
    textes = "\n".join(r.get("t", "") for o in objs if expr_notes.KEY in o for r in expr_notes.recs(o).values()).casefold()
    if "footage" not in textes:
        return
    la = {nom(t).casefold() for t in tous()}
    with bpy.data.libraries.load(path) as (there, here):
        here.texts = [n for n in there.texts if n.casefold() not in la and n.casefold() in textes]
    for t in here.texts:
        if t is not None and CLE not in t:              # un texte ordinaire du même nom
            bpy.data.texts.remove(t)
        elif t is not None and t[CLE].startswith("//"):
            t[CLE] = os.path.normpath(bpy.path.abspath(t[CLE], start=os.path.dirname(path)))
