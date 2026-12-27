"""Forme ou Masque à la plume : les deux boutons en haut de la compo, et ce que donnent les clics selon le calque choisi."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import caches, docking, outil_actif, pen, pen_choix
from bpy_extras.view3d_utils import location_3d_to_region_2d
Z = {}
C = lambda: bpy.context
act = lambda: C().view_layer.objects.active
outil = lambda k: lambda: vu(lambda: bpy.ops.nemo_kit.tool(tool=k))
def vu(f):
    with vue(): return f()
fait, montre = lambda: vu(lambda: pen_choix.fait(C())), lambda: vu(lambda: pen_choix.montre(C()))
def ecr(x, y):
    g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, ((x - 960) / 100, (540 - y) / 100, 0)); return g.x + q.x, g.y + q.y
def pt(x, y, **m): return geste(lambda: [lambda: ev(*ecr(x, y), **m), rien, lambda: clic(*ecr(x, y), **m), rien])
def tri(x, y): return [pt(x, y), pt(x + 200, y), pt(x + 100, y + 160), pt(x, y), rien, rien]
def calque(nom, kind):
    def f():
        vu(lambda: bpy.ops.nemo_kit.add_layer(kind=kind)); Z[nom] = act().name; bpy.ops.ed.undo_push(message=nom)
    return f
def choisir(*noms): return lambda: T.pick(C(), [O(Z[n]) for n in noms])
def vide(): [o.select_set(False) for o in S().objects]
def en_haut():
    docking._now.update(bar="TOP"); docking._bar()
def compte(): Z["n"] = len(formes())
formes = lambda: [o for o in S().objects if o.type == "CURVE" and o.get("ak_calque") and caches.DRAWN not in o and "ak_roto" not in o]
M = lambda n: len(caches.drawn(O(Z[n])))
def bouton(quoi):
    """Un vrai clic sur le bouton : on avance dans l'en-tête, après le nom de la compo, jusqu'à ce que le choix change"""
    def pas(k):
        def f():
            r = G("VIEW_3D", "HEADER")
            if fait() != quoi and 20 + 16 * k < r.width * .4: clic(r.x + 20 + 16 * k, r.y + r.height // 2)
        return f
    return [q for k in range(32) for q in (pas(k), rien)] + [rien, rien]
def image():
    import numpy as np
    im = bpy.data.images.new("photo", 1600, 900); p = np.ones((900, 1600, 4), np.float32); p[..., 2] = .3; im.pixels.foreach_set(p.ravel()); im.filepath_raw = OUT + "/photo.png"; im.file_format = "PNG"; im.save()
    vu(lambda: bpy.ops.nemo_kit.import_footage(filepath=OUT + "/photo.png", files=[{"name": "photo.png"}], directory=OUT + "/")); Z["image"] = act().name
Q = [esc, rien, vide, outil("PEN"), rien, lambda: ok("rien de choisi : pas de question, une forme", not montre() and fait() == "FORME"),
  calque("solide", "SOLID"), outil("SELECT"), rien, lambda: ok("sans la plume, pas de boutons", not montre()), outil("PEN"), rien, rien, shot("solide_forme"),
  lambda: ok("un solide : les boutons, sur Forme comme avant", montre() and fait() == "FORME"), *bouton("MASQUE"), shot("solide_masque"), lambda: ok("clic sur Masque", fait() == "MASQUE"),
  compte, *tri(500, 300), lambda: ok("le tracé découpe le solide, qui reste choisi", M("solide") == 1 and len(formes()) == Z["n"] and act() == O(Z["solide"]), (M("solide"), act().name)), shot("solide_decoupe"),
  *tri(1000, 300), lambda: ok("un autre tracé : un masque de plus", M("solide") == 2, M("solide")),
  *bouton("FORME"), lambda: ok("clic sur Forme", fait() == "FORME"), *tri(700, 650), lambda: ok("à côté des masques : une forme sur son calque", M("solide") == 2 and len(formes()) == Z["n"] + 1 and act().type == "CURVE" and caches.DRAWN not in act(), (M("solide"), act().name)), lambda: Z.update(forme=act().name), shot("forme_a_cote"),
  # une forme choisie
  pt(1300, 650), pt(1400, 650), pt(1350, 750), pt(1300, 650), lambda: ok("sur une forme, Forme ajoute un tracé au même calque", [len(q["pts"]) for q in pen.read(act().data)] == [3, 3] and len(formes()) == Z["n"] + 1),
  *bouton("MASQUE"), *tri(720, 670), lambda: ok("sur une forme, Masque la découpe", M("forme") == 1 and len(formes()) == Z["n"] + 1 and act() == O(Z["forme"]), (M("forme"), act().name)), shot("forme_decoupee"),
  # le choix fait sur un calque ne piège pas une forme neuve
  vide, rien, *tri(300, 800), lambda: ok("rien de choisi, Masque resté allumé : une forme, et la plume reste sur elle", len(formes()) == Z["n"] + 2 and act().type == "CURVE" and fait() == "FORME", (len(formes()), fait())),
  # changer d'avis en plein tracé
  choisir("solide"), rien, *bouton("FORME"), pt(300, 200), pt(400, 200), pt(350, 300), lambda: ok("un tracé en cours", bool(pen.cur["o"])), *bouton("MASQUE"), lambda: ok("changer pendant un tracé le termine", not pen.cur["o"] and fait() == "MASQUE" and "ak_neuve" not in act(), act().name),
  # la liste des masques
  choisir("solide"), outil("PEN"), rien, *bouton("FORME"), lambda: vu(lambda: bpy.ops.nemo_kit.masque(do="NEW", layer=Z["solide"])), rien, lambda: ok("« un masque de plus », dans la liste : la plume fait un masque", fait() == "MASQUE" and outil_actif.current(C()) == "ROTO", outil_actif.current(C())),
  *bouton("FORME"), lambda: ok("Forme, depuis Roto à la main : la plume", outil_actif.current(C()) == "PEN" and fait() == "FORME", outil_actif.current(C())),
  # texte et image
  calque("texte", "TEXT"), outil("PEN"), rien, *bouton("MASQUE"), *tri(900, 480), lambda: ok("un texte se découpe aussi", M("texte") == 1, M("texte")),
  outil("SELECT"), vide, image, rien, outil("PEN"), rien, lambda: ok("une image : Masque d'office, comme avant", fait() == "MASQUE"), *bouton("FORME"), compte, *tri(600, 300), lambda: ok("sur une image, Forme dessine un calque", M("image") == 0 and len(formes()) == Z["n"] + 1, (M("image"), len(formes()))), shot("image_forme"),
  choisir("image"), rien, *bouton("MASQUE"), *tri(900, 600), lambda: ok("puis Masque la découpe", M("image") == 1, M("image")), shot("image_masque"),
  choisir("image", "solide"), rien, lambda: ok("deux calques choisis : pas de boutons", not montre()),
  # un groupe entier, et la barre d'outils rangée en haut
  choisir("texte", "forme"), lambda: vu(lambda: bpy.ops.nemo_kit.group_3d()), rien, lambda: Z.update(groupe=act().name), outil("PEN"), rien, *bouton("MASQUE"), *tri(800, 420), lambda: ok("un groupe se découpe d'un bloc", M("groupe") == 1, (M("groupe"), act().name)),
  en_haut, *[rien] * 6, shot("barre_en_haut"), lambda: ok("barre en haut : les boutons restent", docking.on_top() and montre()), lambda: ok("rien de cassé dans les en-têtes", not skin._error, skin._error)]
deroule(Q, .05)
