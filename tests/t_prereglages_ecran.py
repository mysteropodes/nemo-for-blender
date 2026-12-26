"""Le panneau Préréglages : garder un calque, le reposer d'un clic, ranger en glissant dans un dossier, plier, l'étoile, les trois affichages, les menus"""
DIT = {"gliss": ("slide", "滑")}      # ce que l'essai anglais cherche à la place (en.py)
import os, sys, tempfile; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy
from bl_ext.user_default.nemo_kit import panes, peek, presets, presets_rayon as R, presets_vitrine as V, reperes, vitrine, vitrine_images as I
w = lambda: bpy.context.window_manager; D = tempfile.mkdtemp(); presets.folder = lambda: D; Z = {}
def pan(): return next(r for a in W().screen.areas if panes.side_of(a) == "R" for r in a.regions if r.type == "UI")
def zones(): return V.shelf.zones.get(pan().as_pointer(), [])
def ou(genre, k): r = pan(); q = next(z for z in zones() if z[4:] == (genre, k)); return r.x + (q[0] + q[2]) / 2, r.y + (q[1] + q[3]) / 2
def cles(): return len([k for fc in reperes.T().curves_of(O("Rectangle")) for k in fc.keyframe_points])
def cree():
    R.stale(); R.choix.name = "essai_choisis.json"; R.choix.now = {k: list(v) if isinstance(v, list) else v for k, v in R.choix.start.items()}
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="ELLIPSE", color=(1, .4, .1)); o = bpy.context.object; o.scale = (.4, .4, 1)
        for f, x in ((0, -4), (15, 2), (22, 1)): o.location.x = x; o.keyframe_insert("location", index=0, frame=f)
        bpy.ops.nemo_kit.preset_save(name="Arrivée", genre="ANIM"); bpy.ops.nemo_kit.preset_save(name="Balle", genre="CALQUES"); R.new_dir("Mes entrées"); R.new_dir("Mes entrées/Titres")
        bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.context.object.name = "Rectangle"; bpy.context.scene.frame_set(0); bpy.ops.ed.undo_push(message="départ")
    w().ak_pre_search = ""; panes.show(bpy.context, "Préréglages", "R")
def va(genre, k): return lambda: (Z.update(p=ou(genre, k)), ev(Z["p"][0] - 3, Z["p"][1]), ev(*Z["p"])) and None
def appuie(b="LEFTMOUSE"): return lambda: ev(*Z["p"], b, "PRESS") and None
def lache(b="LEFTMOUSE"): return lambda: ev(*Z["p"], b, "RELEASE") and None
def clic1(genre, k, b="LEFTMOUSE"): return [va(genre, k), rien, rien, appuie(b), rien, lache(b), rien, rien, rien]
def tire(k, to, genre="TILE", nom=None):
    def bouge(t): return lambda: (Z.update(p=tuple(a + (b - a) * t for a, b in zip(Z["a"], ou("TITLE", to)))), ev(*Z["p"])) and None
    return [va(genre, k), rien, lambda: Z.update(a=Z["p"]), appuie(), rien, bouge(.3), rien, bouge(.7), rien, bouge(1), rien, rien, *([shot(nom)] if nom else []), lache(), rien, rien, rien, rien]
def aspect(a): return lambda: setattr(w(), "ak_pre_aspect", a)
deroule([esc, cree, *[rien] * 10, quand(lambda: any(z[4] == "TILE" for z in zones()), 3, 40), quand(lambda: any("Arrivée" in k for k in I._tex), 3, 40), shot("tout"),
    lambda: ok("mes préréglages, mes dossiers et les livrés se montrent", {("TILE", "Arrivée"), ("TILE", "Balle"), ("TITLE", "/"), ("TITLE", "Mes entrées"), ("TITLE", "Mes entrées/Titres"), ("TITLE", "@0")} <= {z[4:] for z in zones()}, {z[4:] for z in zones()}),
    *clic1("TILE", "Arrivée"), lambda: ok("un clic pose l'animation sur le calque choisi", cles() == 3, cles()), lambda: ok("il passe dans les récents", R.choix.all()["rec"][:1] == ["Arrivée"], R.choix.all()), lambda: bpy.ops.ed.undo(), rien, rien, lambda: ok("Cmd+Z le retire", cles() == 0, cles()),
    *tire("Arrivée", "Mes entrées", nom="glisse"), lambda: ok("glisser sur un dossier range", "Mes entrées/Arrivée" in R.mine() and cles() == 0, (R.mine(), cles())), shot("range"),
    *tire("Mes entrées/Titres", "/", "TITLE"), lambda: ok("un dossier se range aussi", "Titres" in R.dirs() and "Mes entrées/Titres" not in R.dirs(), R.dirs()),
    *clic1("TITLE", "Mes entrées"), lambda: ok("un clic sur le titre le replie", "Mes entrées" in R.choix.all()["plies"] and ("TILE", "Mes entrées/Arrivée") not in {z[4:] for z in zones()}, R.choix.all()["plies"]), *clic1("TITLE", "Mes entrées"), lambda: ok("un autre le rouvre", ("TILE", "Mes entrées/Arrivée") in {z[4:] for z in zones()}),
    va("TILE", "Balle"), rien, rien, va("STAR", "Balle"), rien, rien, appuie(), rien, lache(), rien, rien, lambda: ok("l'étoile le met dans les favoris", R.choix.all()["fav"] == ["Balle"], R.choix.all()["fav"]),
    *clic1("TILE", "Balle", "RIGHTMOUSE"), shot("menu"), esc, rien, rien, va("TILE", "Mes entrées/Arrivée"), rien, rien, rien, shot("survol"),
    aspect("LISTE"), *[rien] * 5, shot("liste"), lambda: ok("en liste : un par ligne", len({round(z[0]) for z in zones() if z[4] == "TILE"}) == 1, zones()[:4]), aspect("ANIM"), *[rien] * 12, shot("animees"), aspect("VIGN"),
    lambda: setattr(w(), "ak_pre_search", "gliss"), *[rien] * 5, shot("cherche"), lambda: ok("la recherche trouve dans les livrés", zones() and all("gliss" in (R.title(z[5]) + z[5]).lower() for z in zones() if z[4] == "TILE"), zones()), lambda: setattr(w(), "ak_pre_search", ""), rien, rien,
    lambda: (lambda c: c.__enter__() and None or (bpy.ops.nemo_kit.preset_save("INVOKE_DEFAULT"), c.__exit__(None, None, None)))(vue()) and None, *[rien] * 5, shot("enregistrer"), esc, *[rien] * 4])
