"""Une fenêtre ouverte petite puis agrandie : chaque colonne reprend sa largeur."""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import docking, dispo_arbre as arbre, etapes, zones
T0 = time.monotonic(); vu = [None]
def larges(): return {k: a.width for k, a in zones.zones(W().screen).items()}
def arbre_(n): return arbre.forme(n) if n is None else [(p["d"], [round(v) for v in p["t"]]) for p in arbre.noeuds(n) if not isinstance(p, str)]
def note(q=""):
    v = (W().width, W().height), larges(), arbre_(docking._now.get("arbre")), arbre_(docking._vu.get("pose")), docking._vu.get("taille"), etapes.occupe()
    if v != vu[0] or q: vu[0] = v; print("DIAG", q, round(time.monotonic() - T0, 2), "fenêtre", v[0], "colonnes", v[1], "| voulu", v[2], "| posé", v[3], "| taille retenue", v[4], "| en cours", v[5], flush=True)
def suit(): note(); return .05
bpy.app.timers.register(suit, first_interval=0, persistent=True)
f = docking._path(); print("DIAG fichier", os.path.basename(f), os.path.isfile(f), open(f, encoding="utf-8").read()[:900] if os.path.isfile(f) else "", flush=True)
note("au chargement")
Q = [*[rien] * 60, lambda: note("au bout"), shot("colonnes"), lambda: ok("colonnes à leur largeur", all(280 < larges()[k] < 330 for k in ("L", "R")), larges())]
deroule(Q, .1)
