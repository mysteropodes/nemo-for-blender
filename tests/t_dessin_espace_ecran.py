"""Dessiner dans l'espace, à la souris : créer le calque, dessiner de face, tourner la vue, changer de plan, pousser la flèche, dessiner sur un volume, annuler"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from flottante import vr, zone, survole, bouton, sur, geste, outil, note, dit, M, PAUSE
import math, numpy as np
from mathutils import Euler, Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import bucket, brosses as br, espace as es, espace_cadre as ec, espace_plan as ep, espace_ui as eu, espace_vue as vues, flybar as fb, flybar_vise as fv, vue_prise
E = lambda: S().ak_espace
o = lambda: W().view_layer.objects.active
r3 = lambda: A("VIEW_3D").spaces.active.region_3d
dr = lambda: bucket.shown(o().data.layers.active, S().frame_current)
n = lambda: len(dr().strokes) if dr() else 0
def survole_puis(a):
    """La main arrive sur une poignée et s'y arrête : Blender l'allume avant qu'on appuie. Sur une machine lente, un appui du même instant tombe à côté et dessine"""
    return [lambda: ev(a[0] - 3, a[1]), lambda: ev(*a), rien, rien, lambda: ev(a[0] + 1, a[1]), rien]
def P(i=-1): d = dr(); return np.array([tuple(p.position) for p in d.strokes[len(d.strokes) + i if i < 0 else i].points])
def ici(v): q = location_3d_to_region_2d(vr(), r3(), Vector(v)); return vr().x + q.x, vr().y + q.y
vrai_dessin = eu._draw; SUIT, LOIN = [], []
def suivi():                                            # ce que la grille montre vraiment, à chaque dessin
    SUIT.append(tuple(E().rot)); vrai_dessin()
    if "NEMO_KIT_OT_tour" in [m.bl_idname for m in W().modal_operators]: LOIN.append(ep.spot["far"])
bpy.types.SpaceView3D.draw_handler_remove(eu._handle, "WINDOW"); eu._handle = bpy.types.SpaceView3D.draw_handler_add(suivi, (), "WINDOW", "POST_VIEW")
def coin():
    """Le coin de la flèche ; rien ne doit couvrir les poignées"""
    x0, y0, x1, y1 = vue_prise.libre(A("VIEW_3D")); k = ep.spot["far"]; L = [ici(es.plane(CTX()) @ Vector((x * k, y * k, 0))) for x, y in (*ep.SIDES.values(), (-1, 1))]
    ok("aucune barre ne couvre les poignées du plan", all(x0 + 20 < x - vr().x < x1 - 20 and y0 + 20 < y - vr().y < y1 - 20 for x, y in L), L); return -k, k
CTX = lambda: type("C", (), {"scene": S(), "region": vr(), "region_data": r3()})
CTX2 = lambda: type("C", (), {"scene": S(), "region": vr(), "region_data": r3(), "area": A("VIEW_3D")})
def mil(dx=0, dy=0): r3().update(); x, y = ici((0, 0, 0)); return x + dx, y + dy
def trait(calc, **m):
    def f():
        L = calc()
        return [lambda: (ev(L[0][0] - 9, L[0][1]), ev(*L[0], **m)), lambda: ev(*L[0], "LEFTMOUSE", "PRESS", **m), *[(lambda q=q: ev(*q, **m)) for q in L[1:]], lambda: ev(*L[-1], "LEFTMOUSE", "RELEASE", **m), rien]
    return geste(f)
cercle = lambda R=90, x=0, y=0: [mil(x + R * math.cos(t), y + R * math.sin(t)) for t in np.linspace(0, 6.1, 22)]
def bord(cote, dx, dy, echap=False):
    """Prendre un bord du plan et le tirer : la grille doit tourner à chaque pas, toujours dans le même sens"""
    def f():
        k, (a, b) = ep.spot["far"], ep.SIDES[cote]; x, y = ici(es.plane(CTX()) @ Vector((a * k, b * k, 0)))
        def tiens(): SUIT.clear(); M["avant"] = tuple(E().rot); ev(x, y, "LEFTMOUSE", "PRESS")
        def juge(): M["angles"] = [round(math.degrees(Euler(q).to_quaternion().rotation_difference(Euler(M["avant"]).to_quaternion()).angle), 1) for q in SUIT]
        fin = (lambda: ev(x + dx, y + dy, "ESC", "PRESS")) if echap else rien
        return [lambda: ev(x - 20, y), lambda: ev(x, y), rien, tiens, *[z for q in range(1, 9) for z in ((lambda q=q: ev(x + dx * q / 8, y + dy * q / 8)), rien)], juge, fin, lambda: ev(x + dx, y + dy, "LEFTMOUSE", "RELEASE"), rien]
    return geste(f)
def suit(nom): return dit(nom, lambda: len(set(M["angles"])) > 5 and all(b >= a - .2 for a, b in zip(M["angles"], M["angles"][1:])) and 15 < M["angles"][-1] < 60, lambda: M["angles"])
def neuf():
    with vue(): bpy.ops.nemo_kit.espace(do="NEW")
def fais(**k):
    def f():
        with vue(): bpy.ops.nemo_kit.espace(**k)
    return f
def tourne(a, b):
    def f():
        from mathutils import Euler
        r3().view_rotation = Euler((math.radians(a), math.radians(b), 0), "XYZ").to_quaternion(); A("VIEW_3D").tag_redraw()
    return f
def vers(cle, choix, pas, part=1):
    """Du bouton du plan à un réglage de son menu, en ligne droite, en pas petits pas. La main a sa propre cadence, 25 fois par seconde :
    au rythme des essais ralentis, elle s'arrêterait assez longtemps sur chaque bouton pour l'ouvrir"""
    H = {}
    def bouge():
        k = H["k"] / pas
        if k > part: M["menu"] = fb.over["open"], fb.over["hot"]; H["fin"] = True; return None
        (ax, ay), (bx, by) = H["ab"]; ev(ax + (bx - ax) * k, ay + (by - ay) * k); H["k"] += 1; return .04
    def f():
        if not H:
            b = zone("pick", cle, choix) if choix else next((vr().x + (z[0] + z[2]) / 2, vr().y + (z[1] + z[3]) / 2) for z in fb._zones[vr().as_pointer()] if cle in z[4])
            H.update(k=0, ab=(zone("tile", "plan"), b)); bpy.app.timers.register(bouge, first_interval=.04)
        return None if H.get("fin") else ATTENDS
    return f
def tient(nom): return dit(nom, lambda: M["menu"] == ("plan", ("pick", "e.kind", "FLOOR")), lambda: M["menu"])
def loin_barre(): ev(*mil(0, -250)); ev(*mil(4, -250))
def plan(k): return lambda: setattr(E(), "kind", k)
def annule(): x, y = mil(0, -200); commande(x, y, "Z")
Q = [lambda: br.pick(br.PLAIN), neuf, *PAUSE, dit("le calque est là, prêt à dessiner", lambda: es.active(bpy.context) or o().get("ak_espace") and o().mode == "PAINT_GREASE_PENCIL"), dit("la barre propose le plan et les volumes", lambda: all(any(z[4] == ("tile", k) for z in fb._zones[vr().as_pointer()]) for k in eu.NAMES)), shot("0_neuf"),
     trait(cercle), *PAUSE, dit("de face : un trait, à plat", lambda: n() == 1 and np.abs(P()[:, 2]).max() < 1e-3, lambda: (n(),)), shot("1_face"),
     lambda: bpy.ops.ed.undo_push(message="essai"), bord("R", -80, 0), *PAUSE, suit("de face, un bord se tire et la grille suit en direct"), dit("poussé vers le centre, le bord s'éloigne", lambda: (es.plane(CTX()) @ Vector((1, 0, 0))).z < -.2), shot("1a_bord"),
     annule, *PAUSE, dit("annuler remet le plan, le dessin reste", lambda: np.abs(np.array(E().rot)).max() < 1e-4 and n() == 1, lambda: (tuple(E().rot), n())),
     bord("T", 0, -80), *PAUSE, suit("le bord du haut aussi"), bord("L", 60, 0, True), *PAUSE, dit("Échap rend le plan tel qu'il était", lambda: np.abs(np.array(E().rot) - M["avant"]).max() < 1e-4, lambda: (tuple(E().rot), M["avant"])), fais(do="E_HOME"), *PAUSE,
     survole("plan"), *PAUSE, sur("pick", "e.kind", "SIDE"), quand(lambda: not W().modal_operators, 2), dit("un plan vu par la tranche : la vue se tourne vers lui", lambda: r3().view_perspective == "PERSP" and not es.edge_on(CTX(), es.plane(CTX())) and vues.aim(CTX()) is None), shot("1b_glisse"),
     lambda: ev(*mil(0, -200)), plan("FACE"), lambda: setattr(r3(), "view_perspective", "CAMERA"), *PAUSE,
     trait(lambda: [mil(0, -150), mil(60, -140), mil(120, -130)], alt=True), *PAUSE, dit("depuis la caméra aussi, Alt + glisser tourne autour, sans dessiner", lambda: r3().view_perspective == "PERSP" and n() == 1, lambda: (r3().view_perspective, n())), lambda: setattr(r3(), "view_perspective", "CAMERA"), *PAUSE,
     survole("orbit"), *PAUSE, bouton("orbit"), *PAUSE, dit("la vue quitte la caméra", lambda: r3().view_perspective == "PERSP"), shot("1b_tour"), note("rot", lambda: r3().view_rotation.copy()),
     LOIN.clear, trait(lambda: [mil(0, -150), mil(60, -140), mil(120, -130), mil(420, -60)], alt=True), *PAUSE, dit("en tournant, le cadre du plan garde sa taille", lambda: len(LOIN) > 1 and len(set(LOIN)) == 1, lambda: LOIN),
     dit("au lâcher aussi, tant que ses poignées se voient", lambda: not ec.seen(CTX2(), es.plane(CTX()), LOIN[0]) or ep.spot["far"] == LOIN[0], lambda: (LOIN[0], ep.spot["far"])),
     dit("Alt + glisser tourne autour, sans dessiner", lambda: r3().view_rotation.rotation_difference(M["rot"]).angle > .05 and n() == 1, lambda: (r3().view_rotation.rotation_difference(M["rot"]).angle, n())),
     tourne(-20, 40), *PAUSE, bord("R", -50, 0), *PAUSE, suit("de trois quarts : la grille suit le bord"), shot("1d_bord"), fais(do="E_HOME"), *PAUSE,
     tourne(-20, 55), plan("SIDE"), *PAUSE, shot("2_cote"), trait(cercle), *PAUSE, dit("de côté : debout, de profil", lambda: n() == 2 and np.ptp(P()[:, 0]) < .02 and np.ptp(P()[:, 2]) > .5, lambda: (n(), np.ptp(P(), 0))), shot("3_cote"),
     annule, *PAUSE, dit("annuler retire ce trait seulement", lambda: n() == 1, n),
     plan("FACE"), note("loc", lambda: Vector(E().loc)), *PAUSE,
     geste(lambda: (lambda a, b: survole_puis(a) + tire(*a, b[0] - a[0], b[1] - a[1])[1:])(*(lambda k: (lambda c: (ici((*c, k * .6)), ici((*c, k * 2.6))))(coin()))(es.size_at(type("C", (), {"region": vr(), "region_data": r3()}), Vector()) * 75 * T.ui_scale()))), *PAUSE,
     dit("la flèche pousse le plan", lambda: E().loc[2] > .2 and abs(E().loc[0]) < 1e-3, lambda: tuple(E().loc)), shot("4_pousse"),
     lambda: bpy.ops.ed.undo_push(message="essai"), fais(do="E_HOME"), dit("le plan revient au centre", lambda: tuple(E().loc) == (0, 0, 0)), fais(do="E_BALL"), plan("SHAPES"), lambda: bpy.ops.ed.undo_push(message="essai"), *PAUSE,
     trait(lambda: [mil(x, 15 * math.sin(x / 20)) for x in range(-36, 37, 6)]), *PAUSE, dit("sur la sphère : le trait l'épouse", lambda: n() == 2 and np.abs(np.linalg.norm(P(), axis=1) - 1.8).max() < .06, lambda: (n(), np.linalg.norm(P(), axis=1).round(2)[:3])), shot("5_sphere"),
     lambda: br.pick("Pinceau sec"), trait(lambda: [mil(x, 20) for x in range(-30, 31, 6)]), *PAUSE, dit("avec une brosse", lambda: n() > 6, n), annule, *PAUSE, dit("un seul pas pour l'annuler", lambda: n() == 2, n), lambda: br.pick(br.PLAIN),
     survole("plan"), *PAUSE, dit("le choix du plan s'ouvre", lambda: fb.over["open"] == "plan"), shot("6_barre"),
     vers("e.kind", "FLOOR", 8), *PAUSE, tient("en biais vers le menu, le bouton voisin ne le remplace pas"),
     loin_barre, *PAUSE, survole("plan"), *PAUSE, vers("e.kind", "FLOOR", 45), *PAUSE, tient("lentement aussi, quelques pixels à la fois"),
     dit("quitter le bouton d'un pixel, à la même hauteur, garde le menu", lambda: fv.inside((565, 593), (500, 300, 900, 560), 566, 593) and not fv.inside((565, 593), (500, 300, 900, 560), 590, 593) and not fv.inside((565, 593), (500, 300, 900, 560), 566, 596)),
     loin_barre, *PAUSE, survole("plan"), *PAUSE, vers("e.kind", "FLOOR", 160, .4), dit("pixel par pixel, comme une vraie souris", lambda: M["menu"][0] == "plan", lambda: M["menu"]),
     loin_barre, *PAUSE, survole("plan"), *PAUSE, vers("E_HOME", None, 45), *PAUSE, dit("jusqu'au dernier bouton du menu, en longeant toute la barre", lambda: M["menu"][0] == "plan" and M["menu"][1][1] == "E_HOME", lambda: M["menu"]),
     loin_barre, *PAUSE, survole("plan"), *PAUSE, vers("e.kind", "FLOOR", 45, .35), quand(lambda: fb.over["open"] != "plan", 3), dit("arrêtée en route sur un autre bouton, la souris ouvre le sien", lambda: fb.over["hot"][0] == "tile" and fb.over["open"] == fb.over["hot"][1] != "plan", lambda: (fb.over["open"], fb.over["hot"])),
     survole("plan"), *PAUSE,
     survole(fb.ALWAYS[0]), *PAUSE, dit("s'arrêter sur un autre bouton ouvre le sien", lambda: fb.over["open"] == fb.ALWAYS[0], lambda: fb.over["open"]), survole("plan"), *PAUSE,
     sur("pick", "e.kind", "FLOOR"), *PAUSE, dit("un clic choisit le sol", lambda: E().kind == "FLOOR", lambda: E().kind), lambda: ev(*mil(0, -250)), *PAUSE, shot("7_sol"),
     bouton("orbit"), *PAUSE, dit("retour à la caméra", lambda: r3().view_perspective == "CAMERA"), shot("8_camera")]
deroule(Q)
