"""Le rendu en arrière-plan : une copie du projet part dans un second Blender, sans fenêtre, et l'on continue à travailler dans le premier.
Chaque travail a son dossier : la copie, la liste de ce qu'il faut rendre et l'avancement. Un seul se rend à la fois, les autres attendent leur tour.
Fermer Blender n'arrête pas un rendu parti : au retour, le kit le retrouve par son dossier."""
import ast
import math
import os
import shutil
import subprocess
import time
import uuid
import bpy
import gpu
from . import export, machine, rangement, renders
from .rangement import vivant
from .rendu_fond_fils import COPIE, ETAT, LISTE, STOP, TRAVAIL, lit, note

A_PLUSIEURS = []                                        # rempli par rendu_partage.py : (dossier, travail) → un travail que d'autres machines partagent, ou None
LOTS = []                                               # les travaux, du plus ancien au plus récent
FIN = {}                                                # comment s'est fini le dernier : fichier, état, pourquoi
VIVANTS = {"RUN", "NEXT"}


def voulu():
    """Faut-il rendre à part ? Sans fenêtre, le rendu est déjà à part"""
    a = bpy.context.preferences.addons.get(__package__)
    return not bpy.app.background and bool(bpy.app.binary_path) and a is not None and a.preferences.rendu_fond


class Lot:
    """Un travail : son dossier, ce qu'il rend, et le programme lancé s'il l'a été d'ici"""

    def __init__(self, d, t):
        self.d, self.t, self.p = d, t, None
        self.e = {"rang": 0, "etats": ["NEXT"] * len(t["liste"]), "fichiers": [q["fichier"] for q in t["liste"]], "durees": [0] * len(t["liste"]), "faites": 0, "images": 0, "debut": 0, "fini": False}

    def ecrit(self):
        note(os.path.join(self.d, TRAVAIL), self.t)

    def part(self):
        self.p = lance(self.d, "rendu_fond_fils", self.t["pilotes"])
        self.t["pid"] = self.p.pid
        self.ecrit()

    def lit(self):
        self.e = lit(os.path.join(self.d, ETAT)) or self.e

    def repart(self):
        """Tombé pendant que le moteur 2D dessinait (un pilote de carte graphique…) : un autre Blender reprend sans lui, là où on en était. Une fois seulement"""
        self.lit()
        if self.e["fini"] or not self.e.get("moteur_2d") or self.t.get("sans_2d"):
            return False
        self.t["sans_2d"] = True
        try:
            self.part()
        except OSError:
            return False
        return True

    def parti(self):
        return bool(self.t.get("pid"))

    def tourne(self):
        return self.p.poll() is None if self.p else vivant(self.t.get("pid"))

    def ici(self):
        """Ce qui se rend en ce moment : (rang, sa ligne)"""
        return self.e["rang"], self.t["liste"][self.e["rang"]]

    def part_faite(self):
        return min(1, self.e["faites"] / self.e["images"]) if self.e["images"] else 0

    def reste(self):
        """Secondes avant la fin de ce fichier, ou None tant qu'on ne peut pas le dire"""
        n = self.e["faites"]
        return (time.time() - self.e["debut"]) / n * (self.e["images"] - n) if n > 4 else None

    def pourquoi(self):
        try:
            with open(os.path.join(self.d, "journal.txt"), encoding="utf-8", errors="replace") as f:
                L = [q.strip() for q in f if q.strip()]
        except OSError:
            return ""
        print("Rendu en arrière-plan :", *L[-15:], sep="\n  ")
        return next((q.split(":", 1)[1].strip() for q in reversed(L) if q.startswith(("Nemo Kit, rendu", "Error:"))), "")[:160]

    def ferme(self):
        """Le dossier de passage s'en va, avec la copie du projet : elle est à nous"""
        if self in LOTS:
            LOTS.remove(self)
        shutil.rmtree(self.d, ignore_errors=True)


def lance(d, module, pilotes=False, copie=True):
    """Un second Blender sans fenêtre, qui fait le travail du dossier d. copie : il ouvre d'abord la copie du projet"""
    a = [bpy.app.binary_path, "--background", *_carte(), "--enable-autoexec" if pilotes else "--disable-autoexec", *([os.path.join(d, COPIE)] if copie else []), "--python-exit-code", "1", "--python-expr",
         f"import addon_utils, importlib; addon_utils.enable({__package__!r}); importlib.import_module({__package__ + '.' + module!r}).fait({d!r})"]
    with open(os.path.join(d, "journal.txt"), "wb") as j:
        return subprocess.Popen(a, stdin=subprocess.DEVNULL, stdout=j, stderr=j, **(machine.HUSH or {"start_new_session": True}))


def _carte():
    """La même façon de parler à la carte graphique que le Blender ouvert"""
    b = gpu.platform.backend_type_get().lower()
    return ["--gpu-backend", b] if b in {"opengl", "vulkan", "metal"} else []


# ---------------------------------------------------------------- la copie du projet
SURS = {*dir(math), "frame", "abs", "bool", "float", "int", "len", "max", "min", "pow", "round", "sum", "True", "False", "None"}


def _demande(p):
    """Ce pilote demande-t-il le droit de calculer en Python ? Un calcul simple n'en a pas besoin"""
    if p.type != "SCRIPTED" or p.is_simple_expression:
        return False
    try:
        t = ast.parse(p.expression.strip(), mode="eval")
    except SyntaxError:
        return False
    libres = SURS | {v.name for v in p.variables}
    return any(isinstance(n, (ast.Attribute, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)) or isinstance(n, ast.Name) and n.id not in libres for n in ast.walk(t))


def _pilotes():
    for n in dir(bpy.data):
        L = getattr(bpy.data, n)
        for x in L if isinstance(L, bpy.types.bpy_prop_collection) else ():
            for y in (x, getattr(x, "node_tree", None) if n != "node_groups" else None):
                for c in y.animation_data.drivers if y and getattr(y, "animation_data", None) else ():
                    if _demande(c.driver):
                        return True
    return False


def permis(scene):
    """Le projet ouvert a-t-il le droit de calculer en Python ? La copie n'en a jamais plus que lui. Blender ne le dit pas : un pilote d'essai le montre"""
    if bpy.app.autoexec_fail or not _pilotes():
        return bpy.context.preferences.filepaths.use_scripts_auto_execute and not bpy.app.autoexec_fail
    k = "ak_essai_pilote"
    scene[k] = 0.0
    try:
        d = scene.driver_add(f'["{k}"]').driver
        d.type, d.expression = "SCRIPTED", "(7.0).real"                # un calcul que Blender refuse sans ce droit
        bpy.context.view_layer.update()
        return scene.evaluated_get(bpy.context.evaluated_depsgraph_get())[k] == 7
    finally:
        scene.driver_remove(f'["{k}"]')
        del scene[k]


def _peintes(d):
    """Une image peinte et pas enregistrée n'est pas dans la copie : ses pixels partent à côté"""
    L = []
    for i in bpy.data.images:
        if not i.is_dirty or i.source not in {"FILE", "GENERATED"} or i.library or not len(i.pixels):
            continue
        f, sorte = os.path.join(d, f"image_{len(L)}" + (".exr" if i.is_float else ".png")), i.file_format
        try:
            i.file_format = "OPEN_EXR" if i.is_float else "PNG"
            i.save(filepath=f, save_copy=True)
            L.append((i.name, f))
        finally:
            i.file_format = sorte
    note(os.path.join(d, LISTE), L)


def copie(f, **k):
    """Sans la vignette du fichier : Blender la dessine à chaque enregistrement, et c'est le plus long"""
    p = bpy.context.preferences
    sale, v = p.is_dirty, p.filepaths.file_preview_type
    p.filepaths.file_preview_type = "NONE"
    try:
        bpy.ops.wm.save_as_mainfile(filepath=f, copy=True, check_existing=False, **k)
    finally:
        p.filepaths.file_preview_type, p.is_dirty = v, sale


def _choix(q):
    return {k: getattr(q, k) for k in ("kind", "span", *export.Options.__annotations__)}


def confie(context, L):
    """L : [(compo, choix, fichier)]. Copie le projet tel qu'il est maintenant et le confie au second Blender"""
    d = os.path.join(rangement.dossier("rendus"), uuid.uuid4().hex[:12])
    os.makedirs(d)
    try:
        t = {"maitre": os.getpid(), "pid": 0, "racine": os.path.dirname(bpy.data.filepath), "pilotes": permis(context.scene), "projet": bpy.data.filepath,
             "liste": [{"scene": s.name, "choix": _choix(q), "fichier": f} for s, q, f in L]}
        _peintes(d)
        copie(os.path.join(d, COPIE))
        lot = next((l for f in A_PLUSIEURS if (l := f(d, t)) is not None), None) or Lot(d, t)
        lot.ecrit()
    except (OSError, RuntimeError) as e:
        shutil.rmtree(d, ignore_errors=True)
        print("Nemo Kit, rendu en arrière-plan :", e)
        return False
    LOTS.append(lot)
    FIN.clear()
    avance()
    veille()
    return True


# ---------------------------------------------------------------- l'avancement
def pris():
    """Les fichiers déjà promis à un rendu"""
    return {f for l in LOTS for f, e in zip(l.e["fichiers"], l.e["etats"]) if e in VIVANTS}


def _pose(f0, f, etat, duree=0):
    """L'élément de la file qui rend ce fichier. Retrouvé par son nom de fichier : annuler ou rouvrir le projet refait la liste"""
    for _s, _i, q in renders.every():
        if q.path in {f0, f} and (q.state, q.path, q.took) != (etat, f, duree):
            q.state, q.path, q.took = etat, f, duree


def accorde():
    """La file montre où en sont les travaux"""
    for l in LOTS:
        for q, f, e, n in zip(l.t["liste"], l.e["fichiers"], l.e["etats"], l.e["durees"]):
            _pose(q["fichier"], f, e, n)


def _finit(l):
    """Son programme s'est arrêté : tout est rendu, ou il est tombé en route"""
    l.lit()
    e = l.e
    if not e["fini"]:
        ici = next((i for i, x in enumerate(e["etats"]) if x in VIVANTS), 0)
        e["etats"] = ["FAIL" if i == ici else "WAIT" if x in VIVANTS else x for i, x in enumerate(e["etats"])]
    accorde()
    rate = "FAIL" in e["etats"]
    k = e["etats"].index("FAIL") if rate else e["rang"]
    FIN.update(etat="FAIL" if rate else "DONE", fichier=e["fichiers"][k], pourquoi=l.pourquoi() if rate else "")
    l.ferme()


def avance():
    """Un pas de surveillance : lire les notes, fermer ce qui est fini, lancer le suivant"""
    for l in [l for l in LOTS if l.parti()]:
        if l.tourne():
            l.lit()
        elif not l.repart():
            _finit(l)
    if LOTS and not any(l.parti() for l in LOTS):
        try:
            LOTS[0].part()
        except OSError as x:
            print("Nemo Kit, rendu en arrière-plan :", x)
            _finit(LOTS[0])
    accorde()


def arrete(l):
    """Arrête ce travail tout de suite. Un film commencé ne se lit pas : il s'en va ; les images déjà écrites restent"""
    l.lit()
    if l.p and l.p.poll() is None:
        l.p.terminate()
        try:
            l.p.wait(5)
        except subprocess.TimeoutExpired:
            l.p.kill()
            l.p.wait(5)
    elif l.parti():                                     # parti avant que Blender ne soit fermé : il lit cette note à sa prochaine image
        note(os.path.join(l.d, STOP), 1)
    i, q = l.ici()
    e, f = l.e["etats"], l.e["fichiers"][i]
    if e[i] == "RUN" and q["choix"]["kind"] not in {"PNG", "SOUND"} and l.p and os.path.isfile(f):
        os.remove(f)
    l.e["etats"] = ["STOP" if x == "RUN" or i == j and x == "NEXT" else "WAIT" if x == "NEXT" else x for j, x in enumerate(e)]
    accorde()
    if l.p or not l.parti():
        l.ferme()
    else:
        LOTS.remove(l)                                  # son dossier s'en va au prochain démarrage


def redessine():
    """La file de rendu, et l'en-tête de la compo"""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            for r in a.regions if a.type in {"NLA_EDITOR", "VIEW_3D"} else ():
                if r.type == ("UI" if a.type == "NLA_EDITOR" else "HEADER"):
                    r.tag_redraw()


def _tic():
    if LOTS:
        avance()
    redessine()
    return .5 if LOTS else None


def veille():
    if bpy.app.timers.is_registered(_tic):
        bpy.app.timers.unregister(_tic)
    bpy.app.timers.register(_tic, first_interval=.5, persistent=True)


def retrouve():
    """Au démarrage : reprendre les rendus partis avant que Blender ne se ferme, jeter les dossiers dont plus personne ne s'occupe"""
    r = rangement.dossier("rendus")
    for n in sorted(os.listdir(r)):
        d = os.path.join(r, n)
        t = lit(os.path.join(d, TRAVAIL))
        if any(l.d == d for l in LOTS) or t is None and time.time() - os.path.getmtime(d) < 600:      # un autre Blender est peut-être en train de le remplir
            continue
        if t and t["maitre"] != os.getpid() and vivant(t["maitre"]):
            continue
        if t and t.get("partage"):                      # les autres machines ne sont plus là : celle-ci le refait seule. Prêtée, elle n'a plus rien à y faire
            if t.get("recu") and not vivant(t["pid"]):
                shutil.rmtree(d, ignore_errors=True)
            elif not vivant(t["pid"]):
                LOTS.append(Lot(d, {**t, "partage": False, "maitre": os.getpid(), "pid": 0}))
                LOTS[-1].ecrit()
        elif t and vivant(t["pid"]) and not os.path.exists(os.path.join(d, STOP)):
            l = Lot(d, {**t, "maitre": os.getpid()})
            l.ecrit()
            LOTS.append(l)
        else:
            shutil.rmtree(d, ignore_errors=True)
    if LOTS:
        avance()
        veille()


# ---------------------------------------------------------------- ce que la file et l'export demandent
def file(context):
    """Tout ce qui attend dans la file part ensemble"""
    L, t = [], pris()
    for s, _i, q in renders.every():
        if q.on and q.state == "WAIT":
            q.path = renders.free(q.path, q.kind, t, q)
            t.add(q.path)
            L.append((s, q, q.path))
    return bool(L) and confie(context, L)


def exporte(context, q, path):
    return confie(context, [(context.scene, q, path if q.kind == "PNG" else path + export.ending(q.kind, q))])
