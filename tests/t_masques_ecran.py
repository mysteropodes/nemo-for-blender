"""Plusieurs masques sur un calque, à la souris : deux tracés à la plume, le mode dans la liste des Propriétés puis dans la timeline, l'œil, le nom, la suppression. Ce qui compte se lit dans la capture de la fenêtre"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np, tempfile
from bl_ext.user_default.nemo_kit import caches, masques, masques_ui, outil_actif, panes, peek, pen, tl_places, trace
from bl_ext.user_default.nemo_kit.columns import cols
from bpy_extras.view3d_utils import location_3d_to_region_2d
Z, D = {}, "DOPESHEET_EDITOR"
act = lambda: bpy.context.view_layer.objects.active
im = lambda: O(Z["im"])
M = lambda: [q for _i, q in caches.drawn(im())]
MT = lambda i: f"\x00MT:{i}"
def ecr(x, y):
    g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, ((x - 960) / 100, (540 - y) / 100, 0)); return g.x + q.x, g.y + q.y
def pt(x, y, **m): return geste(lambda: [lambda: ev(*ecr(x, y), **m), rien, lambda: clic(*ecr(x, y), **m), rien])
def cree():
    f = os.path.join(tempfile.mkdtemp(), "photo.png"); i = bpy.data.images.new("photo", 1920, 1080); y, x = np.mgrid[0:1080, 0:1920].astype(np.float32); a = np.ones((1080, 1920, 4), np.float32)
    a[..., 0] = .9; a[..., 1] = .35 + .3 * x / 1920; a[..., 2] = .2 + .2 * y / 1080; i.pixels.foreach_set(a.ravel()); i.filepath_raw = f; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
    from bl_ext.user_default.nemo_kit.footage import add_image
    with vue(): add_image(bpy.context, f); Z["im"] = bpy.context.object.name; bpy.ops.ed.undo_push(message="image"); bpy.ops.nemo_kit.tool(tool="ROTO")
    T.show(im(), ())
def vu(nom, attendu):
    """La capture, lue au milieu de chaque région : (premier seul, les deux, second seul, dehors) montrent-ils l'image ?"""
    def f():
        for _ in range(3): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        shot(nom)(); i = bpy.data.images.load(OUT + "/" + nom + ".png"); w, h = i.size; p = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(p); p = p.reshape(h, w, 4); k = w / W().width; bpy.data.images.remove(i)
        L = [p[int(b * k), int(a * k), :3] for a, b in (ecr(620, 620), ecr(960, 470), ecr(1300, 330), ecr(1500, 900))]
        ok(f"{nom} : la vue montre {attendu}", [bool(c[0] - c[2] > .25) for c in L] == attendu, [tuple(round(float(v), 2) for v in c) for c in L])
    return f
def liste(n, frac):
    """Un point de la ligne n, comptée de zéro, dans la liste « Masques » des Propriétés ; frac : 0 à gauche, 1 à droite"""
    for a in W().screen.areas:
        for r in a.regions if a.type == "NLA_EDITOR" else ():
            q = peek.panel(r, "AK_PT_masques") if r.type == "UI" else None
            if q: Z["panneau"] = tuple(round(v) for v in q[1:]); u = T.px(1); return r.x + q[1] + frac * (r.width - 24 * u), r.y + q[5] - (18 + 19.5 * n) * u
    return 0, 0
def case(i, k):
    """La case k de la ligne du masque i dans la timeline"""
    c = cols(G(D, "CHANNELS")); x0, y = ligne(Z["im"], MT(i)); x = next(x for q, x, _w in masques_ui.hover(c, T.px) if q == k); return x0 + x, y
def tape(k): return lambda: ev(*Z["at"], k, "PRESS") or ev(*Z["at"], k, "RELEASE")
def ici(f): return geste(lambda: (Z.__setitem__("at", f()), presse(*Z["at"]))[1])
def compo_posee():
    """Une compo de deux formes qui se recouvrent, posée ici, avec un masque au bord doux"""
    from mathutils import Vector
    from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, folders, fx_pile, groupes_3d, layers, mattes, pen_points
    C = bpy.context; A_, B = C.scene, bpy.data.scenes.new("Deux formes"); im().ak_visible = False
    with vue():
        comp.setup(B, 1600, 900, 25, 10, (0, 0, 0), "2D", 1); C.window.scene = B
        for dx, c in ((-2, (.2, .4, .9)), (2, (.9, .7, .1))): bpy.ops.nemo_kit.add_layer(kind="RECT", color=c); C.object.location.x = dx
        folders.settle(B); layers.sync_stack(B); C.window.scene = A_; k = cl.place(C, B); folders.settle(A_); layers.sync_stack(A_); cl.settle(A_); C.view_layer.update()
        x = pen_points.new_layer(C, k); groupes_3d.attache(x, k); m = k.matrix_world.inverted(); pen_points.write(x.data, [{"closed": True, "pts": [[m @ Vector((*p, 0))] * 3 + [False] for p in ((-3, -1), (3, -1), (3, 1), (-3, 1))]}])
        groupes_3d.decoupe(type("R", (), {"report": lambda *a: None})(), C, k, x); x[fx_pile.prop(masques.effect(x), "doux")] = 60.0; x.update_tag(); mattes.settle(A_); T.pick(C, [k])
    Z["k"] = k.name
Q = [esc, cree, *[rien] * 8, lambda: panes.show(bpy.context, "Propriétés", "R"), *[rien] * 8,      # un essai voisin a pu laisser un autre onglet devant
  pt(480, 260), pt(1140, 260), pt(1140, 780), pt(480, 780), pt(480, 260), *[rien] * 5,
  lambda: ok("premier tracé fermé : un masque, le calque reste choisi et visible", len(M()) == 1 and act() == im() and im().ak_visible and M()[0].op == "ADD", ([q.nom for q in M()], act().name)), vu("un_masque", [True, True, False, False]),
  pt(800, 180), pt(1440, 180), pt(1440, 560), pt(800, 560), pt(800, 180), *[rien] * 5,
  lambda: ok("second tracé : un masque de plus, choisi", [q.nom for q in M()] == ["Masque 1", "Masque 2"] and masques.chosen(im())[0] == 1, [q.nom for q in M()]), vu("ajouter", [True, True, True, False]),
  lambda: ok("rien de cassé dans la timeline", not skin._error, skin._error),
  ici(lambda: liste(1, .7)), *[rien] * 4, shot("menu_liste"), tape("TWO"), *[rien] * 6, lambda: ok("Soustraire, dans la liste des Propriétés", M()[1].op == "SUB", (M()[1].op, Z.get("panneau")))
  , vu("soustraire", [True, False, False, False]),
  ici(lambda: case(1, "MODE")), *[rien] * 4, shot("menu_timeline"), tape("THREE"), *[rien] * 6, lambda: ok("Intersection, dans la timeline", M()[1].op == "INTER", M()[1].op), vu("intersection", [False, True, False, False]),
  ici(lambda: case(1, "MODE")), *[rien] * 4, tape("FOUR"), *[rien] * 6, lambda: ok("Différence", M()[1].op == "DIFF", M()[1].op), vu("difference", [True, False, True, False]),
  ici(lambda: case(1, "MODE")), *[rien] * 4, tape("FIVE"), *[rien] * 6, lambda: ok("Aucun", M()[1].op == "NONE", M()[1].op), vu("aucun", [True, True, False, False]),
  lambda: setattr(M()[1], "op", "ADD"), *[rien] * 3, ici(lambda: case(0, "EYE")), *[rien] * 5, lambda: ok("l'œil du premier s'éteint", not M()[0].vu), vu("oeil", [False, True, True, False]),
  ici(lambda: case(0, "EYE")), *[rien] * 3, ici(lambda: case(1, "INVERT")), *[rien] * 5, lambda: ok("Inverser", M()[1].invert and M()[0].vu), vu("inverse", [True, True, False, True]),
  ici(lambda: case(1, "INVERT")), *[rien] * 3, ici(lambda: case(0, "TWIRL")), *[rien] * 4, lambda: ok("le triangle montre le tracé et les réglages", T.shown(M()[0].obj) == masques.lines(M()[0].obj) or set(T.shown(M()[0].obj)) == set(masques.lines(M()[0].obj)), T.shown(M()[0].obj)), shot("deplie"),
  geste(lambda: (lambda x, y: presse(x + T.px(tl_places.PROP + 20), y))(*ligne(Z["im"], MT(0)))), *[rien] * 4, lambda: ok("cliquer son nom le choisit, la plume en main", masques.chosen(im())[0] == 0 and outil_actif.current(bpy.context) == "ROTO", (masques.chosen(im())[0], outil_actif.current(bpy.context)))
  , geste(lambda: (lambda a, b: tire(*a, b[0] - a[0], b[1] - a[1]))(ecr(480, 780), ecr(560, 860))), *[rien] * 5, lambda: ok("son point se tire aussitôt", len(M()) == 2 and any(abs(p[0].x * 100 + 960 - 560) < 5 and abs(540 - p[0].y * 100 - 860) < 5 for p in pen.read(M()[0].obj.data)[0]["pts"]), [tuple(round(v, 2) for v in p[0]) for p in pen.read(M()[0].obj.data)[0]["pts"]]), shot("retouche"),
  lambda: touche("Z", oskey=True), *[rien] * 5, lambda: ok("Cmd+Z le remet", not any(abs(p[0].x * 100 + 960 - 560) < 5 for p in pen.read(M()[0].obj.data)[0]["pts"])),
  geste(lambda: (lambda x, y: presse(x + T.px(tl_places.WATCH), y))(*ligne(M()[0].obj.name, trace.PATH))), *[rien] * 4, lambda: ok("le chronomètre du tracé pose une clé sur le masque", trace.animated(M()[0].obj)), shot("cle"),
  ici(lambda: case(1, "CROSS")), *[rien] * 5, lambda: ok("la croix enlève le masque et sa forme", len(M()) == 1 and M()[0].nom == "Masque 1", [q.nom for q in M()]), vu("retire", [True, True, False, False]),
  compo_posee, *[rien] * 8, shot("compo_posee"), lambda: setattr(O(Z["k"]), "ak_par_camera", True), *[rien] * 12, shot("compo_en_image"), lambda: ok("compo posée : un masque, découpée comme une image", len(caches.drawn(O(Z["k"]))) == 1 and O(Z["k"]).ak_par_camera),
  lambda: ok("rien de cassé", not skin._error, skin._error)]
deroule(Q, .1)
