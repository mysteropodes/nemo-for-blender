"""Le rendu en arrière-plan, côté second Blender : il ouvre la copie du projet, rend ce qu'on lui a confié et note où il en est.
Lancé par rendu_fond.py, sans fenêtre. Rien ici ne touche au projet de l'utilisateur."""
import json
import os
import time
import types
import bpy
from . import export, pixels, rendu_2d, renders

TRAVAIL, ETAT, STOP, COPIE = "travail.json", "etat.json", "stop", "copie.blend"
LISTE = "liste.json"                                    # les images peintes et pas encore enregistrées : leur nom, leur fichier


def note(p, d):
    """Posé d'un coup : l'autre Blender ne lit jamais une note à moitié écrite"""
    t = p + ".tmp"
    with open(t, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    for _ in range(20):
        try:
            os.replace(t, p)
            return
        except PermissionError:                         # Windows : l'autre la lit en ce moment
            time.sleep(.02)


def lit(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _remet(d, racine):
    """Ce que la copie n'a pas : les images peintes et pas enregistrées, et le dossier du vrai projet pour les chemins courts que Blender ne connaît pas"""
    for nom, f in lit(os.path.join(d, LISTE)) or ():
        i = bpy.data.images.get(nom)
        if i:
            espace, alpha = i.colorspace_settings.name, i.alpha_mode
            if i.packed_file:
                i.unpack(method="REMOVE")
            i.source, i.filepath = "FILE", f
            pixels.relit(i)
            i.colorspace_settings.name, i.alpha_mode = espace, alpha
    for x in (*bpy.data.objects, *bpy.data.scenes) if racine else ():
        for k in [k for k in x.keys() if isinstance(x[k], str) and x[k].startswith("//")]:
            x[k] = bpy.path.abspath(x[k], start=racine)


class Suivi:
    """Où en est le travail, noté à chaque image écrite"""

    def __init__(self, d, L):
        self.d, self.scene, self.vu = d, None, 0
        self.e = {"rang": 0, "etats": ["NEXT"] * len(L), "fichiers": [q["fichier"] for q in L], "durees": [0] * len(L), "faites": 0, "images": 0, "debut": 0, "fini": False, "moteur_2d": False}

    def ecrit(self):
        note(os.path.join(self.d, ETAT), self.e)

    def image(self, scene, *_a):
        """Blender vient d'écrire une image. Un rendu dans le rendu (une vidéo, un modèle) n'en est pas une"""
        if self.scene != rendu_2d.pour(scene):
            return
        self.e["faites"] += 1
        if os.path.exists(os.path.join(self.d, STOP)):
            print("Nemo Kit, rendu : arrêté", flush=True)
            os._exit(3)
        if time.time() - self.vu > .2:
            self.vu = time.time()
            self.ecrit()

    def essai(self, oui):
        """Le moteur 2D dessine : si ce Blender tombe maintenant, celui de l'utilisateur en relance un qui s'en passe"""
        self.e["moteur_2d"] = oui
        self.ecrit()

    def reprend(self):
        """Le film recommence à sa première image"""
        self.e.update(faites=0, debut=time.time())
        self.ecrit()


def _un(q, i, suivi):
    s, e = bpy.data.scenes.get(q["scene"]), suivi.e
    if s is None:
        return "FAIL"
    bpy.context.window_manager.windows[0].scene = s
    o = types.SimpleNamespace(**q["choix"])
    a, b = renders.span(s, o)
    f = q["fichier"]
    if not (o.kind == "PNG" and os.path.isdir(f)):
        f = renders.free(f, o.kind, (), o)              # le nom a pu être pris pendant l'attente
        e["fichiers"][i] = f
        os.makedirs(os.path.dirname(f), exist_ok=True)
    suivi.scene = s.session_uid
    e["etats"][i] = "RUN"
    e.update(rang=i, faites=0, images=0 if o.kind == "SOUND" else b - a + 1, debut=time.time())
    suivi.ecrit()
    return "DONE" if renders.once(bpy.context, o, export.stem(f) if o.kind != "PNG" else f) else "FAIL"


def _garde(suivi, avant):
    """Relancé après une chute : ce qui était fini le reste, et le film coupé en route s'en va"""
    e, i = suivi.e, avant["rang"]
    for k in "etats", "fichiers", "durees":
        e[k][:i] = avant[k][:i]
    f = avant["fichiers"][i]
    if avant["etats"][i] == "RUN" and avant["choix"] not in {"PNG", "SOUND"} and os.path.isfile(f):
        os.remove(f)
    return i


def fait(d):
    """Le travail du dossier d, du début à la fin"""
    if hasattr(os, "nice"):
        os.nice(5)                                      # le Blender où l'on travaille passe avant
    t = lit(os.path.join(d, TRAVAIL))
    _remet(d, t["racine"])
    suivi = Suivi(d, t["liste"])
    bpy.app.handlers.render_write.append(suivi.image)
    rendu_2d.REPRISE.append(suivi.reprend)
    rendu_2d.ESSAI.append(suivi.essai)
    avant, depuis = lit(os.path.join(d, ETAT)) if t.get("sans_2d") else None, 0
    if avant:
        rendu_2d.COUPE.append(True)
        depuis = _garde(suivi, {**avant, "choix": t["liste"][avant["rang"]]["choix"]["kind"]})
    for i, q in list(enumerate(t["liste"]))[depuis:]:
        t0 = time.time()
        try:
            r = _un(q, i, suivi)
        except (OSError, RuntimeError, TypeError, ValueError) as x:
            print("Nemo Kit, rendu :", x, flush=True)
            r = "FAIL"
        suivi.e["etats"][i], suivi.e["durees"][i] = r, round(time.time() - t0)
        suivi.ecrit()
    suivi.e["fini"] = True
    suivi.ecrit()
