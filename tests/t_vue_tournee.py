"""Vue tournée et miroir : gestes, réglages, tout ce qui se clique par-dessus, caméra 3D, fenêtre détachée, réouverture ; le rendu ne bouge pas"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as P2
from bl_ext.user_default.nemo_kit import canvas, comp, fx_comp, outils_familles, rulers, snap, viewer, vue_prise
def r3(): return A("VIEW_3D").spaces.active.region_3d
def deg(): return round(math.degrees(canvas.angle(r3())), 2)
def monde(x, y): s = S().render; return Vector(((x - s.resolution_x / 2) / 100, (s.resolution_y / 2 - y) / 100, 0))
def pt(x, y):
    """Pixel de compo → fenêtre, par la vraie projection de Blender"""
    r = G("VIEW_3D", "WINDOW"); q = P2(r, r3(), monde(x, y)); return r.x + q.x, r.y + q.y
def compo(p): s = S().render; return p[0] * 100 + s.resolution_x / 2, s.resolution_y / 2 - p[1] * 100
def pres(a, b, e=1.5): return all(abs(x - y) <= e for x, y in zip(a, b))
def outil(k):
    def f():
        with vue(): bpy.ops.nemo_kit.tool(tool=k)
    return f
def tourne(a, f=False):
    def g():
        with vue():
            canvas.straight(bpy.context)
            if f: bpy.ops.nemo_kit.canvas_view(do="FLIP")
            canvas.set_angle(r3(), math.radians(a)); canvas.show(A("VIEW_3D"))
    return g
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        S().tool_settings.use_keyframe_insert_auto = False; snap.prefs().snapping = True; S().camera.data.show_safe_areas = True; S().ak_rulers = S().ak_show_guides = True; rulers.save(S(), [])
        for n, x, y, e in (("Mur", 1500, 300, .5), ("Carre", 500, 700, .3)): bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = n; o.ak_x, o.ak_y = x, y; o.scale = (e, e, 1)
        bpy.ops.nemo_kit.viewer(do="zoom", value="35")
def rendu(n):
    def f():
        s = S(); s.render.resolution_percentage = 25; s.render.filepath = OUT + "/" + n + ".png"; bpy.ops.render.render(write_still=True); s.render.resolution_percentage = 100
        im = bpy.data.images.load(s.render.filepath); R[n] = im.pixels[:]; bpy.data.images.remove(im)
    return f
# ---- gestes
def alt(dx, dy, **m):
    def f(): r = G("VIEW_3D", "WINDOW"); return tire(r.x + r.width * .5 + 10, r.y + r.height * .5 + 200, dx, dy, alt=True, **m)
    return f
def v_alt(): R["a"] = deg(); ok("Alt+glisser vers la droite, au-dessus du centre : la vue tourne à droite", 25 < deg() < 65, deg())
def v_maj(): ok("Maj : pas de 15°", deg() != 0 and abs(deg() / 15 - round(deg() / 15)) < .01, deg())
def dbl():
    r = G("VIEW_3D", "WINDOW"); x, y = r.x + r.width * .5, r.y + 120
    for v in ("PRESS", "RELEASE", "PRESS", "RELEASE"): ev(x, y, "LEFTMOUSE", v, alt=True)
def v_droit(n): return lambda: ok(n, not canvas.turned(r3()), (deg(), r3().use_view_flip_x))
def champ(): bpy.context.window_manager.ak_turn = math.radians(33); ok("angle tapé dans la barre", deg() == 33 and abs(bpy.context.window_manager.ak_turn - math.radians(33)) < 1e-4, deg())
def ops():
    with vue():
        bpy.ops.nemo_kit.canvas_view(do="RIGHT"); a = deg(); bpy.ops.nemo_kit.canvas_view(do="LEFT"); b = deg(); ok("commandes : cran de 15° suivant, puis précédent", (a, b) == (45, 30), (a, b))
        bpy.ops.nemo_kit.canvas_view(do="FLIP"); ok("miroir : l'image se retourne telle quelle", r3().use_view_flip_x and deg() == -30, deg())
        bpy.ops.nemo_kit.canvas_view(do="RESET"); v_droit("remettre droit : angle et miroir")()
        canvas.set_angle(r3(), 1); bpy.ops.nemo_kit.viewer(do="zoom", value="FIT"); v_droit("Adapter à la fenêtre remet droit")()
        bpy.ops.nemo_kit.viewer(do="zoom", value="35")
# ---- ce qui se clique par-dessus
def plat():
    """Les coordonnées à plat du kit et la projection de Blender disent la même chose"""
    bpy.context.view_layer.update()
    with vue():
        c = bpy.context; f = viewer.frame(c); t = canvas.of(c, f=f); r, W0, H0 = c.region, *[S().render.resolution_x, S().render.resolution_y]; e = 0
        for x, y in ((0, 0), (1920, 0), (300, 900), (1920, 1080)):
            q = t.screen(f[0] + x / W0 * (f[2] - f[0]), f[3] - y / H0 * (f[3] - f[1])); p = pt(x, y); e = max(e, abs(q[0] + r.x - p[0]), abs(q[1] + r.y - p[1])); b = t.flat(*q); e = max(e, abs(t.screen(*b)[0] - q[0]))
    ok(f"cadre à sa place ({deg():g}°{' miroir' if r3().use_view_flip_x else ''})", e < 1.2, round(e, 2))
def zoom():
    with vue():
        x, y = pt(1200, 300); g = bpy.context.region; z = r3().view_camera_zoom, tuple(r3().view_camera_offset); vue_prise.zoom_at(bpy.context, x - g.x, y - g.y, z[0] + 20); r3().update(); q = pt(1200, 300)
        ok("zoom : le point sous la souris reste sous la souris", pres((x, y), q, 1.5), ((x, y), q)); r3().view_camera_zoom, r3().view_camera_offset = z; r3().update()
def seul(n):
    def f():
        for o in S().objects: o.select_set(o.name == n)
        W().view_layer.objects.active = O(n)
    return f
def pose(): O("Carre").ak_x, O("Carre").ak_y = 500, 700; bpy.context.view_layer.update()
def aimant():
    (a, b), (c, d) = pt(520, 710), pt(983, 553); return tire(a, b, c - a, d - b, False)          # à 3 et 3 px de compo du centre
def lignes():
    L = snap.live; ok("aimant : traits le long des axes de la compo", len(L) >= 2 and all(abs(x0 - x1) < .01 or abs(y0 - y1) < .01 for x0, y0, x1, y1 in L), L)
def lache(): ev(*pt(983, 553), "LEFTMOUSE", "RELEASE")
def v_aimant(): o = O("Carre"); ok("aimant : centre de la compo", pres((o.ak_x, o.ak_y), (960, 540), .1), (o.ak_x, o.ak_y))
def regle(axe, v):
    def f():
        with vue():
            c = bpy.context; f = viewer.frame(c); t = canvas.of(c, f=f); x0, y0, x1, y1 = rulers.field(c, f, t); g = c.region; k = T.px(8)
            a = t.screen(*((x0 + k, (y0 + y1) / 2 - 40) if axe == "x" else ((x0 + x1) / 2, y1 - k)))
        a = a[0] + g.x, a[1] + g.y; b = pt(*((v, 540) if axe == "x" else (960, v))); return tire(*a, b[0] - a[0], b[1] - a[1])
    return f
def v_repere(axe, v): return lambda: ok(f"repère {axe} tiré d'une règle", any(a == axe and abs(q - v) <= 3 for a, q in rulers.guides(S())), rulers.guides(S()))
def forme():
    a, b = pt(300, 200), pt(700, 500); return tire(*a, b[0] - a[0], b[1] - a[1])
def v_forme():
    bpy.context.view_layer.update(); o = bpy.context.object; C = [compo(o.matrix_world @ Vector(q)) for q in o.bound_box]; b = min(c[0] for c in C), min(c[1] for c in C), max(c[0] for c in C), max(c[1] for c in C)
    ok("forme tracée d'un coin à l'autre, d'aplomb dans la compo", pres(b, (300, 200, 700, 500), 4) and abs(o.rotation_euler.z) < 1e-6, [round(v) for v in b]); bpy.data.objects.remove(o)
P = ((900, 200), (1100, 260), (1000, 420))
def plume(i): return lambda: clic(*pt(*P[i]))
def v_plume():
    o = bpy.context.object; s = o.data.splines[0]; Q = [compo(o.matrix_world @ (b.co if s.type == "BEZIER" else b.co.xyz)) for b in (s.bezier_points if s.type == "BEZIER" else s.points)]
    ok("plume : les points sous les clics", len(Q) == 3 and all(pres(a, b, 4) for a, b in zip(Q, P)), [(round(a), round(b)) for a, b in Q])
def texte(): clic(*pt(600, 880))
def v_texte():
    o = bpy.context.object; ok("texte posé sous le clic", o.type == "FONT" and pres(compo(o.location), (600, 880), 4), compo(o.location))
def seltext():
    if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
def poignee():
    from bl_ext.user_default.nemo_kit import cage
    bpy.context.view_layer.update(); o = O("Mur"); R["mur"] = tuple(o.scale); (a, b), (c, d) = pt(1600, 400), pt(1660, 460); return tire(a, b, c - a, d - b)
def v_poignee(): o = O("Mur"); ok("poignée d'angle tirée vers l'extérieur : le calque grandit", o.scale.x > R["mur"][0] * 1.15 and abs(o.scale.x / o.scale.y - R["mur"][0] / R["mur"][1]) < .35, tuple(o.scale)); o.scale = (.5, .5, 1); o.ak_x, o.ak_y = 1500, 300
def scene(a, f=False):
    n = f"{a}{'_miroir' if f else ''}"
    return [outil("SELECT"), tourne(a, f), rien, rien, plat, zoom, pose, seul("Carre"), rien, rien, geste(aimant), rien, lignes, shot("aimant" + n), lache, rien, v_aimant, lambda: rulers.save(S(), []), geste(regle("x", 1500)), rien, v_repere("x", 1500), geste(regle("y", 250)), rien, v_repere("y", 250), shot("regles" + n), lambda: rulers.save(S(), []),
            seul("Mur"), rien, rien, geste(poignee), rien, v_poignee, lambda: bpy.ops.object.select_all(action="DESELECT"), outil("RECT"), rien, geste(forme), rien, v_forme, lambda: bpy.ops.object.select_all(action="DESELECT"), outil("PEN"), rien, plume(0), rien, rien, rien, rien, plume(1), rien, rien, rien, rien, plume(2), rien, rien, v_plume, shot("plume" + n),
            outil("SELECT"), rien, outil("TEXT"), rien, texte, rien, v_texte, seltext, shot("texte" + n), outil("SELECT")]
# ---- caméra 3D animée
def cam3d():
    c = S().camera; comp.place_camera(S(), "3D"); c.keyframe_insert("location", frame=1); c.keyframe_insert("rotation_euler", frame=1); c.location.x += 4; c.rotation_euler.y += .25; c.keyframe_insert("location", frame=40); c.keyframe_insert("rotation_euler", frame=40); S().frame_set(30); bpy.context.view_layer.update(); r3().update()
def v_cam():
    with vue(): f = viewer.frame(bpy.context); t = canvas.of(bpy.context, f=f); g = bpy.context.region
    c = S().camera; m = [c.matrix_world @ v for v in c.data.view_frame(scene=S())]; e = 0
    for v, q in zip(m, ((f[2], f[3]), (f[2], f[1]), (f[0], f[1]), (f[0], f[3]))): p = P2(g, r3(), v); e = max(e, (Vector(t.screen(*q)) - p).length)
    ok("caméra 3D animée : cadre à sa place", e < 1.5, round(e, 2))
def orbite(): r = G("VIEW_3D", "WINDOW"); R["cam"] = S().camera.matrix_world.copy(); return tire(r.x + r.width // 2, r.y + r.height // 2, 80, 0)
def v_orbite(): d = S().camera.matrix_world.translation - R["cam"].translation; ok("orbite à 90° : tirer à droite fait tourner la caméra selon la main", abs(d.y) > abs(d.x) * 2, tuple(d))
def rouvre():
    tourne(25)(); bpy.ops.wm.save_as_mainfile(filepath=OUT + "/a.blend", copy=True); R["n"] = 1; bpy.ops.wm.open_mainfile(filepath=OUT + "/a.blend")
def damier():
    with vue(): bpy.ops.nemo_kit.viewer(do="alpha")
# ---- calque d'effets : flou directionnel, masqué dans la vue tournée, jamais au rendu
def effets():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="ADJUST"); bpy.ops.nemo_kit.fx_add(kind="dblur"); o = bpy.context.object; o["fx1_rayon"] = 200.0; o.update_tag()
def compo_vue(): return A("VIEW_3D").spaces.active.shading.use_compositor
def v_rendu(): a, b = R["avant"], R["apres"]; e = max(abs(x - y) for x, y in zip(a, b)); ok("vue tournée et en miroir, avec un calque d'effets : le rendu ne bouge pas d'un pixel", len(a) == len(b) and e == 0 and max(a[0::4]) > .1 and a != R["nu"], e)
def v_masque(): ok("vue tournée : flou directionnel masqué", compo_vue() == "DISABLED", compo_vue())
def v_remis():
    ok("vue droite : calques d'effets revenus", compo_vue() == "CAMERA" and canvas.HIDDEN not in W().screen, compo_vue())
    with vue(): bpy.data.objects.remove(next(o for o in S().objects if o.get("ak_adjust"))); fx_comp.build(S())
RENDU = [rendu("nu"), effets, rien, rendu("avant"), tourne(40, True), rien, rien, v_masque, shot("effets"), rendu("apres"), v_rendu, tourne(0), rien, rien, v_remis, rien]
Q = [esc, debut, rien, *(RENDU if canvas.READY else []), geste(alt(170, 0)), rien, v_alt, geste(alt(150, -40, shift=True)), rien, v_maj, rien, rien, rien, rien, dbl, rien, v_droit("deux clics avec Alt : droit"), champ, ops]
if canvas.READY:
    Q += scene(-30) + scene(40, True) + [tourne(-30), damier, rien, rien, shot("damier"), damier, cam3d, rien, rien, v_cam, shot("cam3d"), tourne(-90), outil("ORBIT"), rien, geste(orbite), rien, v_orbite, outil("SELECT"), rouvre, *[rien] * 10, lambda: v_droit("un projet rouvert est droit")()]
else:
    Q = [esc, debut, rien, lambda: ok("Blender sans rotation de vue : rien ne se montre", not canvas.FIND and outils_familles.VIEWS == ("HAND",)), shot("ancien")]
deroule(Q)
