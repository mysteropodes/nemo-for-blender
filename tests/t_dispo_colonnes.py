"""Les colonnes de la timeline suivent la disposition : enregistrer, changer, revenir, passer de l'une à l'autre, relire le fichier"""
import json
import bpy
from bl_ext.user_default.nemo_kit import dispo_fournies as F, docking as K, tl_colonnes as C


def ok(n, c, i=""):
    print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)


def regle(cachees, larges):
    C.poser({"masquees": cachees, "largeurs": larges, "ordre": C.lire()["ordre"]})


depart = C.lire()
K.enregistre("Une")
regle(["IN", "OUT", "DUR", "STRETCH", "MODE"], {"PARENT": 150})
une = C.lire()
ok("élargir une colonne se voit comme un changement", K.changee("Une"))
K.enregistre()
ok("une fois enregistré, plus de changement", not K.changee("Une"))
regle(["IN", "OUT", "DUR", "STRETCH"], {"PARENT": 90})
K.revient()
ok("revenir rend les colonnes enregistrées", C.lire() == une, C.lire())
K.enregistre("Deux")
regle(["NUM"], {"MODE": 120})
deux = C.lire()
K.choisit("Une")
ok("l'autre disposition ramène ses colonnes", C.lire() == une, C.lire())
K.choisit("Deux")
ok("celle qu'on avait quittée a gardé les siennes", C.lire() == deux, C.lire())
K.choisit(F.STANDARD)
ok("une disposition fournie garde ce qu'elle avait", C.lire() == depart or C.lire() == deux, C.lire())
nom, D = F.classeur(json.load(open(K._path(), encoding="utf-8")))
ok("le fichier relu les contient", D["Une"]["garde"]["colonnes"] == une and D["Deux"]["la"]["colonnes"] == deux, D["Deux"]["la"].get("colonnes"))
for q in ("Une", "Deux"):
    K.supprime(q)
C.poser(depart)
