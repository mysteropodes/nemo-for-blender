"""Le volet des brosses et son atelier, à la souris : prendre, étoile, copier, essayer sur la feuille, tirer les poignées, enregistrer, ranger dans un dossier"""
DIT = {"crai": ("chal", "画棒"), "@Encres": ("@Inks", "@墨水")}      # ce que l'essai anglais cherche à la place (en.py)
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from flottante import *
from bl_ext.user_default.nemo_kit import brosses as br, brosses_atelier as at, brosses_encre as en, brosses_rayon as R, brosses_vitrine as V, panes
Z = {}
def pan(): return next(r for a in W().screen.areas if panes.side_of(a) == "R" for r in a.regions if r.type == "UI")
def zones(v=None): return (v or V.shelf).zones.get(pan().as_pointer(), [])
def centre(q): r = pan(); return r.x + (q[0] + q[2]) / 2, r.y + (q[1] + q[3]) / 2
def ou(g, k, v=None): return centre(next(z for z in zones(v) if z[4:] == (g, k)))
def neuf():
    br.choix.name = f"essai_brosses_{os.getpid()}.json"; br.choix.now = {k: list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v for k, v in br.choix.start.items()}
    br.FILE = f"essai_mes_brosses_{os.getpid()}.json"; br._etat["mes"] = {}; br.pick("Encre"); br.held().taille = 40; at.ici.update(edit=False, traits=[])
def volet(): panes.show(bpy.context, "Brosses", "R")
def va(g, k, v=None): return lambda: (Z.update(p=ou(g, k, v)), ev(Z["p"][0] - 3, Z["p"][1]), ev(*Z["p"])) and None
def b(e, k="LEFTMOUSE"): return lambda: ev(*Z["p"], k, e) and None
def clic1(g, k, v=None, bouton="LEFTMOUSE"): return [va(g, k, v), rien, rien, b("PRESS", bouton), rien, b("RELEASE", bouton), rien, rien, rien]
def tire1(g, k, dx, dy, v=None, nom=None):
    pas = lambda t: lambda: (Z.update(p=(Z["a"][0] + dx * t, Z["a"][1] + dy * t)), ev(*Z["p"])) and None
    return [va(g, k, v), rien, lambda: Z.update(a=Z["p"]), b("PRESS"), rien, *sum(([pas(t), rien] for t in (.2, .4, .6, .8, 1)), []), *([shot(nom)] if nom else []), b("RELEASE"), rien, rien, rien]
def vers(k, to):
    return [va("TILE", k), rien, lambda: Z.update(a=Z["p"]), b("PRESS"), rien, *sum(([lambda t=t: (Z.update(p=tuple(q + (r - q) * t for q, r in zip(Z["a"], ou("TITLE", to)))), ev(*Z["p"])) and None, rien] for t in (.3, .7, 1)), []), rien, shot("glisse"), b("RELEASE"), rien, rien, rien]
def feuille(P):
    def pt(q): z = next(z for z in zones(at.atelier) if z[4] == "PAD"); r = pan(); return r.x + z[0] + (z[2] - z[0]) * q[0], r.y + z[3] - (z[3] - z[1]) * q[1]
    return [lambda: (Z.update(p=pt(P[0])), ev(*Z["p"])) and None, rien, b("PRESS"), rien, *[lambda q=q: (Z.update(p=pt(q)), ev(*Z["p"])) and None for q in P[1:]], b("RELEASE"), rien, rien]
def met(k, v):                                          # comme à la souris : dans la fenêtre
    def f():
        with vue(): setattr(bpy.context.window_manager, k, v)
    return f
def page(k): return met("ak_brosse_page", k)
def fait(**k):
    def f():
        with vue(): bpy.ops.nemo_kit.brosse_range(**k)
    return f
S1 = [(.08 + .84 * t, .5 + .3 * math.sin(t * 9)) for t in np.linspace(0, 1, 22)]
deroule([debut, *PAUSE, calque, *PAUSE, outil("BRUSH"), *PAUSE, neuf, volet, *[rien] * 8, quand(lambda: len(zones()) > 8, 3, 40), shot("liste"), lambda: ok("les familles et les brosses se montrent", {("TITLE", "@Encres"), ("TILE", "Encre"), ("TILE", br.PLAIN)} <= {z[4:] for z in zones()}, zones()[:3]),
    *clic1("TILE", "Calligraphie"), lambda: ok("un clic prend la brosse", br.held().nom == "Calligraphie"), lambda: setattr(br.held(), "taille", 90), *clic1("TILE", "Encre"), lambda: ok("chaque brosse retrouve sa taille", br.held().nom == "Encre" and br.held().taille == 40, br.held().taille), *clic1("TILE", "Calligraphie"), lambda: ok("et l'autre la sienne", br.held().taille == 90, br.held().taille),
    *clic1("TILE", "Calligraphie"), *PAUSE, lambda: ok("un clic sur celle qu'on tient ouvre l'atelier", at.ici["edit"] and zones(at.atelier), at.ici), shot("atelier"),
    *feuille(S1), lambda: ok("on dessine sur la feuille", len(at.ici["traits"]) == 1 and len(at.ici["traits"][0][0]) > 15, len(at.ici["traits"])), page("PLUME"), *PAUSE, shot("plume"), lambda: Z.update(v=br.values()), *tire1("GRIP", "plat", 0, 30, at.atelier), lambda: ok("tirer le petit bout change la plume", br.values()["plat"] != Z["v"]["plat"], (Z["v"]["plat"], br.values()["plat"])),
    *tire1("GRIP", "angle", -20, 40, at.atelier, "angle"), lambda: ok("tirer le grand bout la tourne", br.values()["angle"] != Z["v"]["angle"], br.values()["angle"]), page("BOUTS"), *PAUSE, *tire1("GRIP", "debut", 60, 0, at.atelier, "bouts"), lambda: ok("la pointe suit la poignée", br.values()["debut"] > 15, br.values()["debut"]),
    page("GESTE"), *PAUSE, *tire1("GRIP", "bas", 0, 20, at.atelier), *tire1("GRIP", "milieu", 0, 12, at.atelier, "pression"), lambda: ok("la courbe de pression aussi", br.values()["pression"] != Z["v"]["pression"] and br.values()["reponse"] != 0, br.values()), lambda: ok("un modèle du kit reste intact", br.every()["Calligraphie"]["debut"] == 3 and br.changed()),
    fait(do="COPY", name="Calligraphie"), *PAUSE, lambda: ok("copiée avec ses réglages du moment, et tenue", br.held().nom == "Calligraphie 2" and br.mine("Calligraphie 2") and not br.changed(), (br.held().nom, br.changed())), page("TRAIT"), lambda: setattr(br.held(), "sorte", "HAIRS"), *PAUSE, shot("poils"),
    fait(do="WRITE"), lambda: ok("enregistrer garde les réglages", br.every()["Calligraphie 2"]["sorte"] == "HAIRS" and not br.changed()), page("MATIERE"), *PAUSE, shot("matiere"), page("COULEUR"), *PAUSE, shot("couleur"), *clic1("CLEAR", "", at.atelier), lambda: ok("la croix efface la feuille", not at.ici["traits"]),
    fait(do="CLOSE"), lambda: R.new_dir("Bande dessinée"), *PAUSE, *PAUSE, *vers("Calligraphie 2", "Bande dessinée"), lambda: ok("glisser la range dans un dossier", R.home("Calligraphie 2") == "Bande dessinée", br.choix.all()["ou"]), shot("range"),
    va("TILE", "Encre"), rien, rien, va("STAR", "Encre"), rien, rien, b("PRESS"), rien, b("RELEASE"), rien, lambda: ok("l'étoile l'enlève des favorites", "Encre" not in br.choix.all()["fav"], br.choix.all()["fav"]), *clic1("TILE", "Calligraphie 2", None, "RIGHTMOUSE"), shot("menu"), esc, *PAUSE,
    met("ak_brosse_aspect", "VIGN"), *PAUSE, shot("vignettes"), met("ak_brosse_aspect", "LISTE"), met("ak_brosse_mot", "crai"), *PAUSE, lambda: ok("chercher", [z[5] for z in zones() if z[4] == "TILE"] == [n for n in ("Craie", "Craie grasse") if "crai" in n.lower()], zones()), met("ak_brosse_mot", ""),
    lambda: (lambda c: (c.__enter__(), bpy.ops.nemo_kit.brosses_open("INVOKE_DEFAULT"), c.__exit__(None, None, None)))(vue()) and None, *PAUSE, *PAUSE, shot("rapide"), esc, *PAUSE, lambda: br.pick(br.PLAIN)])
