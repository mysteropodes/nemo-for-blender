"""Plusieurs parents, à la souris : fil avec Maj et Alt, liste, lignes Parents, valeur tirée, chronomètre, Propriétés, clic droit, annulation, glisser dans la vue"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bpy_extras.view3d_utils import location_3d_to_region_2d as P2
from bl_ext.user_default.nemo_kit import multiparent as mp, parents_lus, panes, snap, finder, mouse
def pt(v): r = G("VIEW_3D", "WINDOW"); q = P2(r, A("VIEW_3D").spaces.active.region_3d, v); return r.x + q.x, r.y + q.y
def coins(n): W().view_layer.update(); o = O(n); return [o.matrix_world @ v for v in snap.corners(o)]
def loin(a, b): return max((x - y).length for x, y in zip(a, b)) * 100
C = lambda: bpy.context
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        S().tool_settings.use_keyframe_insert_auto = False; snap.prefs().snapping = False
        for n, x, k in (("Main", 500, "NULL"), ("Table", 1400, "NULL"), ("Tasse", 900, "RECT")): bpy.ops.nemo_kit.add_layer(kind=k); o = bpy.context.object; o.name = n; o.ak_x = x
        O("Tasse").scale = (.3, .3, 1); panes.show(bpy.context, "Propriétés", "R")
def choisir(*n):
    with vue(): T.pick(bpy.context, [O(k) for k in n])
def lignes(n):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): return [s[1] for s in T.rows(bpy.context, r)[1] if s[0].name == n]
def colx(k="parent"): r = G("DOPESHEET_EDITOR", "CHANNELS"); return r.x + skin.cols(r)[k]
def fil(a, b, **m):
    def f(): y0, y1 = ligne(a)[1], ligne(b)[1]; x = colx() + T.px(8); return tire(x, y0, T.px(-60), y1 - y0, **m)
    return geste(f)
def note(): R["c"] = coins("Tasse")
def fixe(): return loin(R["c"], coins("Tasse")) < .05
def noms(): o = O("Tasse"); return [mp.label(o, i) for i in mp.nums(o)] if mp.on(o) else mp.label(o, 1)
def image(n): return lambda: S().frame_set(n)
def liste(n, **m): return lambda: clic(colx() + T.px(45), ligne(n)[1], **m)
def annule(): touche("Z", oskey=True)
def bouge_main(): O("Main").ak_y -= 200; O("Main").update_tag()
def valeur(n, d):
    def f(): r = G("DOPESHEET_EDITOR", "CHANNELS"); x, y = ligne("Tasse", mp.path(n)); return tire(x + T.px(tl_places.VALUE + 8), y, d, 0)
    return geste(f)
def v_annule(): ok("Cmd+Z : de nouveau un seul parent", O("Tasse").parent == O("Main") and not mp.on(O("Tasse")) and fixe(), noms())
def pas_de_saut(): ok("rien ne saute au passage", fixe(), loin(R["c"], coins("Tasse")))
def cles(i): return [(round(k.co.x), round(k.co.y)) for fc in T.curves_for(O("Tasse"), mp.path(i)) for k in fc.keyframe_points]
def tire_vue(): x, y = pt(O("Tasse").matrix_world.translation); R["p"] = O("Tasse").matrix_world.translation.copy(); return tire(x + 6, y + 6, 80, 40)
def v_vue(): d = (O("Tasse").matrix_world.translation - R["p"]); a, b = pt(R["p"]), pt(O("Tasse").matrix_world.translation); ok("glisser dans la vue : le calque suit la souris", abs(b[0] - a[0] - 80) < 4 and abs(b[1] - a[1] - 40) < 4, (b[0] - a[0], b[1] - a[1]))
def menu_calque(): x, y = ligne("Tasse"); clic(x + T.px(tl_places.NAME + 20), y, "RIGHTMOUSE")
def cherche(): ok("recherche de commandes", sum("multi parent" in " ".join((q[0], *finder.autres(q))).lower() for q in finder.CMDS) >= 5)
def fondu(): W(); bpy.context.window_manager.ak_mp_fade = 8
def cliquer_vers(n):
    def f():
        with vue(): R["r"] = bpy.ops.nemo_kit.parents("EXEC_DEFAULT", True, do="PASS", name=n)
    return f
def ouvre():
    with vue(): T.unfold(O("Tasse"))
def chrono():
    x, y = ligne("Tasse", mp.path(1)); clic(x + T.px(tl_places.WATCH), y)
def dossier():
    with vue(): choisir("Table"); bpy.ops.nemo_kit.folder("EXEC_DEFAULT", True, do="NEW"); choisir("Tasse")
def cles_choisies(f):
    for i in (1, 2):
        for k in T.curves_for(O("Tasse"), mp.path(i))[0].keyframe_points: k.select_control_point = round(k.co.x) == f
def presse(d):
    def f():
        with vue(): bpy.ops.nemo_kit.press("EXEC_DEFAULT", True, do=d)
    return f
def graphe():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): bpy.ops.nemo_kit.graph_switch()
def v_colle(): L = [cles(i) for i in (1, 2)]; ok("cles d'influence copiees puis collees a 70", (70, 0) in L[0] and (70, 100) in L[1] and parents_lus.main(O("Tasse"), 72).name == "Table", L); ok("aucun saut a la cle collee", fixe(), loin(R["c"], coins("Tasse")))
def v_seul(): a = O("Main").animation_data; ok("collees sur un calque sans parents : rien d'ajoute", not (a and a.action and any("ak_inf" in f.data_path for f in T.curves_of(O("Main")))) and not mp.on(O("Main")), [f.data_path for f in T.curves_of(O("Main"))])
Q = [esc, debut, rien, rien, lambda: choisir("Tasse"), rien, note, fil("Tasse", "Main"), rien, rien, lambda: ok("fil simple : un parent ordinaire", O("Tasse").parent == O("Main") and not mp.on(O("Tasse")) and fixe(), noms()),
     lambda: bpy.ops.ed.undo_push(message="x"), rien, fil("Tasse", "Table", shift=True), rien, rien, lambda: ok("Maj+fil : un parent de plus, rien ne bouge", noms() == ["Main", "Table"] and fixe(), (noms(), loin(R["c"], coins("Tasse")))), lambda: ok("la colonne le dit", T.parent_name(O("Tasse")) == "2 parents"),
     lambda: ok("les lignes se montrent", lignes("Tasse")[-3:] == [skin.MP_ROW, mp.path(1), mp.path(2)], lignes("Tasse")), rien, shot("mp_lignes"),
     annule, rien, rien, rien, v_annule, fil("Tasse", "Table", shift=True), rien, rien,
     lambda: clic(ligne("Tasse", skin.MP_ROW)[0] + T.px(tl_places.WATCH + 10), ligne("Tasse", skin.MP_ROW)[1]), rien, lambda: ok("clic sur Parents : replie", mp.path(1) not in lignes("Tasse"), lignes("Tasse")),
     lambda: T.show(O("Tasse"), set(parents_lus.paths(O("Tasse")))), rien, valeur(2, -100), rien, rien, lambda: ok("tirer une influence", 0 <= mp.value(O("Tasse"), 2) < 90 and mp.value(O("Tasse"), 1) == 100, [mp.value(O("Tasse"), i) for i in (1, 2)]), annule, rien, rien, rien, lambda: ok("Cmd+Z rend l'influence", mp.value(O("Tasse"), 2) == 100, mp.value(O("Tasse"), 2)),
     lambda: T.show(O("Tasse"), set(parents_lus.paths(O("Tasse")))), rien, chrono, rien, rien, lambda: ok("chronometre : une cle", len(cles(1)) == 1, cles(1)), chrono, rien, rien, lambda: ok("chronometre coupe", not cles(1)),
     liste("Tasse"), rien, rien, rien, shot("mp_liste"), esc, rien, rien, menu_calque, rien, rien, shot("mp_menu"), esc, rien, rien,
     # Alt : passer à l'image affichée
     lambda: mp.free(O("Tasse")), lambda: T.attach(O("Tasse"), O("Main")), lambda: bpy.ops.ed.undo_push(message="y"), rien, image(20), rien, note, fil("Tasse", "Table", alt=True), rien, rien, pas_de_saut, lambda: ok("Alt+fil : passe a ce parent ici", noms() == ["Main", "Table"] and [q[1] for q in cles(1)] == [100, 0] and [q[1] for q in cles(2)] == [0, 100] and cles(2)[1][0] == 20, (cles(1), cles(2))), rien, shot("mp_passage"),
     bouge_main, rien, lambda: ok("apres 20, il ne suit plus Main", fixe(), loin(R["c"], coins("Tasse"))), image(10), rien, lambda: ok("avant, il le suit", abs(loin(R["c"], coins("Tasse")) - 200) < .5, loin(R["c"], coins("Tasse"))),
     image(30), rien, lambda: choisir("Tasse"), rien, geste(tire_vue), rien, rien, v_vue, fondu, image(40), rien, note, cliquer_vers("Main"), rien, lambda: ok("fondu de 8 images", cles(1)[-2:] == [(40, 0), (48, 100)] and cles(2)[-2:] == [(40, 100), (48, 0)] and fixe(), (cles(1), cles(2))), image(44), rien, rien, shot("mp_fondu"),
     image(60), rien, lambda: choisir("Tasse"), lambda: cles_choisies(20), rien, presse("COPY"), image(70), rien, note, presse("PASTE"), rien, rien, v_colle, lambda: choisir("Main"), rien, presse("PASTE"), rien, rien, v_seul,
     lambda: choisir("Tasse"), rien, lambda: cles_choisies(48), graphe, rien, rien, shot("mp_graphe"), graphe, rien,
     lambda: bpy.ops.ed.undo_push(message="z"), image(90), rien, note, lambda: R.update(k=cles(1)), cliquer_vers("Main"), rien, lambda: ok("encore un passage", len(cles(1)) > len(R["k"]) and fixe(), cles(1)), annule, rien, rien, rien, lambda: ok("Cmd+Z defait le passage", cles(1) == R["k"], (cles(1), R["k"])),
     image(44), rien, dossier, rien, rien, rien, rien, rien, shot("mp_dossier"), cherche, lambda: ok("dessin sans erreur", not skin._error, skin._error)]
deroule(Q, .18)
