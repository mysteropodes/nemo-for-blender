"""Le film entier, comme à l'export : blender -b banc.blend --python essai_film.py -- <bibliothèque> <dossier> [scène,scène]
Le moteur seul (film.py) : une compo refusée se dit, bascule.py la donnerait à Blender.
Une ligne « BANC {json} » par compo, « secondes » se compare à celles de rendu_kit.py. La première compo est faite une fois à blanc."""
import json
import os
import sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import du_kit  # noqa: F401 — avant les modules du moteur
import moteur
import refus
from film import film

if __name__ == "__main__":
    bibliotheque, dossier, *reste = sys.argv[sys.argv.index("--") + 1:]
    voulues = reste[0].split(",") if reste else [""]
    os.makedirs(dossier, exist_ok=True)
    noms, bon = sorted(s.name for s in bpy.data.scenes if s.get("ak_compo") and any(s.name.startswith(v) for v in voulues)), True
    for i, nom in enumerate(noms[:1] + noms):
        vers = os.path.join(dossier, f"{nom if i else 'blanc'}.mov")
        try:
            t, n = film(bpy.data.scenes[nom], bibliotheque, vers)
            dit = {"secondes": round(t, 3), "images": n, "poids": os.path.getsize(vers)}
        except (refus.Refus, moteur.Erreur) as e:
            dit, bon = {"refus" if isinstance(e, refus.Refus) else "erreur": str(e)}, False
        if i:
            print("BANC " + json.dumps({"logiciel": "moteur 2d", "quoi": "rendu", "format": "PRORES", "scene": nom, **dit}, ensure_ascii=False), flush=True)
    sys.exit(not bon)
