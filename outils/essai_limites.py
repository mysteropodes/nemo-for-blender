"""Le contrôle attrape-t-il chaque faute ? Copie le kit, y met une faute à la fois, et vérifie qu'elle est vue. python3 outils/essai_limites.py"""
import json, os, shutil, sys, tempfile
import limites as l
with open(l.FICHE, encoding="utf-8") as f: F = json.load(f)
rate, GROS = 0, max(F["fichiers"], key=F["fichiers"].get)          # le plus gros des fichiers encore au-dessus de la règle
def cas(nom, attendu, **ajouts):
    global rate
    with tempfile.TemporaryDirectory() as d:
        k = os.path.join(d, "k"); shutil.copytree(l.KIT, k, ignore=shutil.ignore_patterns("__pycache__", "wheels", "icons", "*.blend"))
        for m, t in ajouts.items():
            with open(os.path.join(k, m + ".py"), "a", encoding="utf-8") as f: f.write(t)
        L = l.compare(l.lit(k), F); bon = len(L) == 0 if attendu is None else any(attendu in x for x in L)
    rate += not bon; print("RESULTAT", "ok   " if bon else "ECHEC", nom, L[:2])
cas("le code d'aujourd'hui passe", None)
cas("fichier déjà trop gros qui grossit", f"{GROS} : fichier", **{GROS: "\nX = 1\n"})
cas("petit fichier qui dépasse 500", "tint : fichier", tint="\n" + "X = 1\n" * 500)
cas("fonction trop longue", "tint.longue : fonction", tint="\ndef longue():\n" + "    x = 1\n" * 101)
cas("calcul importe l'interface", "tint > tools", tint="\nfrom . import tools\n")
cas("import caché dans une fonction", "tint > tools", tint="\ndef f():\n    from .tools import SHAPES\n")
cas("calcul importe Blender", "tint : dans « calcul »", tint="\nimport bpy\n")
cas("nouveau fichier sans étage", "tout_neuf : pas encore", tout_neuf="X = 1\n")
cas("nouvelle boucle", "s'importent en rond", pdf="\nfrom . import icc\n", icc="\nfrom . import pdf\n")
cas("scène supprimée hors de comp.drop_scene", "supprime une scène", icc="\ndef jeter(D, s):\n    D.scenes.remove(s)\n")
cas("scène supprimée ailleurs dans comp", "comp, ligne", comp="\ndef jeter(s):\n    bpy.data.scenes.remove(s)\n")
g = l.serre(l.lit(), json.loads(json.dumps({**F, "fichiers": {**F["fichiers"], GROS: 5000}, "en_rond": 999})))
bon = g["fichiers"][GROS] < 5000 and g["en_rond"] < 999; rate += not bon; print("RESULTAT", "ok   " if bon else "ECHEC", "serrer abaisse les plafonds")
g = l.serre(l.lit(), json.loads(json.dumps({**F, "fichiers": {GROS: 600}}))); bon = g["fichiers"] == {GROS: 600}; rate += not bon; print("RESULTAT", "ok   " if bon else "ECHEC", "serrer ne relève jamais un plafond")
sys.exit(rate > 0)
