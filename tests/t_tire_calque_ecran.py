"""Tirer un effet ou un préréglage de son volet sur un calque, dans la vue et dans la timeline ; Alt et tirer un média du projet : remplacer"""
import os, sys, shutil; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as P2
from bl_ext.user_default.nemo_kit import fx_choisis as K, fx_noeuds, fx_pile, fx_vitrine as X, panes, peek, presets_vitrine as PV, projet_ligne as V_, projet_lu as P, projet_zones as Z_, tire_calque, tl_places
Z, at, Dm, w = {}, [rien] * 3, OUT + "/medias", lambda: bpy.context.window_manager
kinds = lambda n: [q[1] for q in fx_pile.stack(O(n))]
def png(p, c, l=64):
    i = bpy.data.images.new("t", l, 36); i.pixels = list(c) * (l * 36); i.filepath_raw = p; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
def cree():
    K.forget(); K.choix.now = {k: list(v) if isinstance(v, list) else v for k, v in K.choix.start.items()}; shutil.rmtree(Dm, ignore_errors=True); os.makedirs(Dm); png(Dm + "/un.png", (1, 0, 0, 1)); png(Dm + "/deux.png", (0, 1, 0, 1), 128)
    with vue():
        for n, x in (("A", 500), ("B", 1000), ("C", 1500)): bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = n; o.ak_x, o.ak_y = x, 300; o.scale = (.4, .4, 1)
        bpy.ops.nemo_kit.place(path=Dm + "/un.png"); o = bpy.context.object; o.name = "Image"; o.ak_x, o.ak_y = 500, 800; o.scale = (4, 4, 1); bpy.ops.nemo_kit.import_footage(filepath=Dm + "/deux.png", alone=True); bpy.ops.nemo_kit.viewer(do="zoom", value="40")
    w().ak_fx_search = ""; w().ak_fx_vue = "FAV"; panes.show(bpy.context, "Propriétés", "R"); P.stale(); panes.show(bpy.context, "Projet", "L"); T.pick(bpy.context, [])
r3 = lambda: A("VIEW_3D").spaces.active.region_3d
def pt(x, y): s = S().render; r = G("VIEW_3D", "WINDOW"); r3().update(); q = P2(r, r3(), Vector(((x - s.resolution_x / 2) / 100, (s.resolution_y / 2 - y) / 100, 0))); return r.x + q.x, r.y + q.y
def pan(): return next(r for a in W().screen.areas if panes.side_of(a) == "R" for r in a.regions if r.type == "UI")
def tuile(v, k):
    def f(): r = pan(); q = next(z for z in v.shelf.zones[r.as_pointer()] if z[4:] == ("TILE", k)); return r.x + (q[0] + q[2]) / 2, r.y + (q[1] + q[3]) / 2
    return f
def media(n):
    def f(): r = G("NLA_EDITOR", "UI"); q = Z_.box(r, "ROW", next(x for x in P.everything() if x.name == n).key); return r.x + q[0] + 110, r.y + (q[1] + q[3]) / 2
    return f
def tiree(de, vers, nom="", fin="LEFTMOUSE", **m):
    def f():
        (a, b), (x, y) = de(), vers()
        return [lambda: ev(a - 3, b), lambda: ev(a, b), rien, lambda: ev(a, b, "LEFTMOUSE", "PRESS"), *[(lambda q=q: ev(a + (x - a) * q / 5, b + (y - b) * q / 5, **m)) for q in range(1, 6)], rien, *([shot(nom)] if nom else []), lambda: Z.update(vise=tire_calque._ici["nom"]), lambda: ev(x, y, fin, "RELEASE" if fin == "LEFTMOUSE" else "PRESS", **m), rien, lambda: ev(x, y, "LEFTMOUSE", "RELEASE") if fin != "LEFTMOUSE" else None, rien, rien, rien]
    return geste(f)
def choix(*N): return lambda: (T.pick(bpy.context, [O(n) for n in N]), setattr(bpy.context.view_layer.objects, "active", O(N[0]))) and None
def dans(n): return lambda: (lambda q: (q[0] + T.px(tl_places.NAME + 10), q[1]))(ligne(n))
im = lambda: fx_noeuds.image_node(O("Image")).image
sel = lambda: sorted(o.name for o in T.picked_layers(bpy.context))
Q = [esc, cree, *[rien] * 8, quand(lambda: any(z[4] == "TILE" for z in X.shelf.zones.get(pan().as_pointer(), ())), 3, 60),
     tiree(tuile(X, "glow"), lambda: pt(500, 300), "effet_vue"), lambda: ok("effet tiré sur un calque de la vue", Z["vise"] == "A" and kinds("A") == ["glow"] and not kinds("B") and sel() == ["A"], (Z, kinds("A"), sel())),
     choix("C"), *at, tiree(tuile(X, "blur"), dans("B"), "effet_liste"), lambda: ok("effet tiré sur une ligne de la timeline", Z["vise"] == "B" and kinds("B") == ["blur"] and not kinds("C") and sel() == ["B"], (Z, kinds("B"), kinds("C"), sel())),
     choix("B", "C"), *at, tiree(tuile(X, "shadow"), lambda: pt(1500, 300)), lambda: ok("lâché sur un calque choisi : à tous ceux qui le sont", kinds("B") == ["blur", "shadow"] and kinds("C") == ["shadow"], (kinds("B"), kinds("C"))),
     tiree(tuile(X, "shadow"), lambda: pt(1000, 900)), lambda: ok("lâché dans le vide : rien", [len(kinds(n)) for n in "ABC"] == [1, 2, 1], [kinds(n) for n in "ABC"]), tiree(tuile(X, "shadow"), lambda: pt(500, 300), fin="ESC"), lambda: ok("Échap : rien", kinds("A") == ["glow"] and not tire_calque._ici["vue"], kinds("A")),
     choix("A"), *at, geste(lambda: presse(*tuile(X, "shadow")())), *at, lambda: ok("un simple clic : comme avant", kinds("A") == ["glow", "shadow"], kinds("A")), lambda: commande(*pt(1000, 900), "Z"), *at, *at, lambda: ok("Cmd+Z le retire, lui seul", kinds("A") == ["glow"] and kinds("C") == ["shadow"], (kinds("A"), kinds("C"))),
     lambda: panes.show(bpy.context, "Projet", "L"), *[rien] * 6,      # poser un effet a ouvert ses réglages à la place du projet
     quand(lambda: V_.redraw() or not P.known(True)[1] and Z_.box(G("NLA_EDITOR", "UI"), "ROW", next(x for x in P.everything() if x.name == "deux.png").key), 5, 60), tiree(media("deux.png"), lambda: pt(500, 800), "remplace", alt=True), lambda: ok("Alt et tirer un média : il remplace", Z["vise"] == "Image" and im().name.startswith("deux") and abs(O("Image").scale.x - 4) < 1e-4, (Z, im().name)),
     lambda: Z.update(n=len(S().objects)), tiree(media("un.png"), dans("Image"), alt=True), lambda: ok("sur la ligne de la timeline aussi, sans calque de plus", im().name.startswith("un") and len(S().objects) == Z["n"], (im().name, len(S().objects), Z)),
     tiree(media("deux.png"), lambda: pt(500, 300), alt=True), lambda: ok("sur une forme : rien", len(S().objects) == Z["n"] and im().name.startswith("un"), (Z, im().name)), tiree(media("deux.png"), lambda: pt(1000, 900)), lambda: ok("sans Alt : posé, comme avant", len(S().objects) == Z["n"] + 1, (Z, len(S().objects))),
     lambda: panes.show(bpy.context, "Préréglages", "R"), *[rien] * 6, quand(lambda: any(z[4] == "TILE" for z in PV.shelf.zones.get(pan().as_pointer(), ())), 3, 60), lambda: Z.update(k=next(z[5] for z in PV.shelf.zones[pan().as_pointer()] if z[4] == "TILE" and z[5][:1] == "@" and not z[5].startswith("@TEXT"))), choix("A"), *at,
     lambda: Z.update(c=sum(1 for _ in T.all_curves([O("B")]))), geste(lambda: tiree(tuile(PV, Z["k"]), lambda: pt(1000, 300), "prereglage")[1]()), lambda: ok("préréglage tiré sur un calque", sum(1 for _ in T.all_curves([O("B")])) + len(kinds("B")) > Z["c"] + 2 and not any(True for _ in T.all_curves([O("A")])), (Z, sum(1 for _ in T.all_curves([O("B")])), kinds("B")))]
deroule(Q)
