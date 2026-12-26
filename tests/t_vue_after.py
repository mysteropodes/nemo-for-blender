"""La compo comme dans After : zoom sous la souris et par crans, 100 %, adapter, rectangle de sélection, clic droit, résolutions, compos voisines, signes d'un clavier français"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as P2
from bl_ext.user_default.nemo_kit import canvas, clics_vue, petites_touches, snap, viewer
M, at, CMD = {}, [rien] * 3, {"oskey": True} if sys.platform == "darwin" else {"ctrl": True}
r3 = lambda: A("VIEW_3D").spaces.active.region_3d
def pt(x, y): s = S().render; r = G("VIEW_3D", "WINDOW"); r3().update(); q = P2(r, r3(), Vector(((x - s.resolution_x / 2) / 100, (s.resolution_y / 2 - y) / 100, 0))); return r.x + q.x, r.y + q.y
def pct():
    with vue(): return viewer.percent(bpy.context)
def op(f):
    def g():
        with vue(): f()
    return g
def debut():
    S().tool_settings.use_keyframe_insert_auto = False; snap.prefs().snapping = False
    for n, x, y in (("A", 500, 400), ("B", 1000, 400), ("C", 1500, 800)): bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = n; o.ak_x, o.ak_y = x, y; o.scale = (.4, .4, 1)
    bpy.ops.nemo_kit.viewer(do="zoom", value="40"); T.pick(bpy.context, [])
sel = lambda: sorted(o.name for o in bpy.context.view_layer.objects.selected)
def c(x, y, k="LEFTMOUSE", **m): return lambda: clic(*pt(x, y), k, **m)
def G2(a, b, **m): return geste(lambda: (lambda p, q: tire(*p, q[0] - p[0], q[1] - p[1], **m))(pt(*a), pt(*b)))
def K(k, ou="VIEW_3D", **m): return lambda: touche(k, ou, **m)
def signe(u, ou="VIEW_3D", k="GRLESS"):
    def f(): r = next(x for x in A(ou).regions if x.type == "WINDOW"); p = dict(x=int(r.x + r.width / 2), y=int(r.y + r.height / 2)); ev(p["x"], p["y"]); simule(W(), type=k, value="PRESS", unicode=u, **p); simule(W(), type=k, value="RELEASE", **p)
    return f
# ---- zoom
def roue(k, n=1, **m):
    def f():
        p = pt(1500, 800); M.update(p=p, z=pct()); ev(*p)
        for _ in range(n): ev(*p, k, "PRESS", **m)
    return f
def v_roue(n, k): return lambda: (lambda q: ok(n, abs(pct() / M["z"] / k - 1) < .02 and math.dist(q, M["p"]) < 2, (round(pct(), 1), round(M["z"], 1), round(math.dist(q, M["p"]), 1))))(pt(1500, 800))
def v_pct(n, v): return lambda: ok(n, abs(pct() - v) < .6, round(pct(), 1))
def tourne(): canvas.set_angle(r3(), math.radians(35)); canvas.show(A("VIEW_3D"))
Q = [esc, rien, op(debut), rien, roue("WHEELUPMOUSE", 2), *at, v_roue("molette : zoom avant, le point sous la souris ne bouge pas", 1.44), roue("WHEELDOWNMOUSE", 2), *at, v_roue("molette : zoom arrière, pareil", 1 / 1.44), roue("WHEELUPMOUSE", 1, alt=True), *at, v_roue("Alt+molette : zoom, et pas une autre image", 1.2), lambda: ok("Alt+molette : la tête de lecture n'a pas bougé", S().frame_current == 1 or S().frame_current == S().frame_start, S().frame_current),
     *([op(tourne), rien, roue("WHEELUPMOUSE", 2), *at, v_roue("molette, vue tournée", 1.44)] if canvas.READY else [lambda: print("A PART vue tournée | ce Blender ne sait pas tourner la vue d'une caméra", flush=True)]), op(lambda: canvas.straight(bpy.context)), op(lambda: bpy.ops.nemo_kit.viewer(do="zoom", value="40")), rien]
for n, k, v in ((". : cran suivant", "PERIOD", 50), (". : 100 %", "PERIOD", 100), (", : cran d'avant", "COMMA", 50), (", : 33 %", "COMMA", 33.3), ("/ : 100 %", "SLASH", 100)): Q += [K(k), *at, v_pct(n, v)]
def visible():
    """Ce qu'aucune barre ne couvre dans la vue : (x0, y0, x1, y1)"""
    a = A("VIEW_3D"); r = G("VIEW_3D", "WINDOW"); q = {k: next(((g.x, g.y, g.x + g.width, g.y + g.height) for g in a.regions if g.type in ("HEADER", "TOOL_HEADER", "TOOLS", "UI") and g.alignment == k and min(g.width, g.height) > 1), None) for k in ("LEFT", "RIGHT", "BOTTOM")}
    haut = min([g.y for g in a.regions if g.type in ("HEADER", "TOOL_HEADER") and g.alignment == "TOP" and g.height > 1] + [r.y + r.height])
    return max(r.x, q["LEFT"][2] if q["LEFT"] else 0), max(r.y, q["BOTTOM"][3] if q["BOTTOM"] else 0), min(r.x + r.width, q["RIGHT"][0] if q["RIGHT"] else 1e5), haut
def adapte(n):
    """Toute la compo se voit, au milieu, aussi grande que la place le permet"""
    def f():
        s = S().render; (x0, y1), (x1, y0), V = pt(0, 0), pt(s.resolution_x, s.resolution_y), visible()
        dedans = x0 >= V[0] - 1 and y0 >= V[1] - 1 and x1 <= V[2] + 1 and y1 <= V[3] + 1; milieu = max(abs(x0 + x1 - V[0] - V[2]), abs(y0 + y1 - V[1] - V[3])) < 4; plein = max((x1 - x0) / (V[2] - V[0]), (y1 - y0) / (V[3] - V[1])) > .9
        ok(n, dedans and milieu and plein and 20 < pct() < 100 and not canvas.turned(r3()), (dedans, milieu, plein, round(pct(), 1), [round(v) for v in (x0, y0, x1, y1)], V))
    return f
def recouvre(on): return lambda: setattr(bpy.context.preferences.system, "use_region_overlap", on)
def aide(): return [w for w in W().modal_operators if "help" in w.bl_idname.lower()]
Q += [K("SLASH", shift=True), *at, adapte("Maj+/ adapte la vue, sans ouvrir l'aide"), lambda: M.update(fit=pct()), K("SLASH"), *at, K("SLASH", "DOPESHEET_EDITOR", shift=True), *at, adapte("Maj+/ souris sur la timeline : pareil"), shot("maj_slash"), K("SLASH", "DOPESHEET_EDITOR"), *at, v_pct("/ souris sur la timeline : 100 %", 100),
      K("SLASH", alt=True), *at, lambda: ok("Alt+/ : adapter, sans dépasser 100 %", abs(pct() - min(100, M["fit"])) < .6, (pct(), M["fit"])), lambda: ok("jamais la vue locale de Blender", A("VIEW_3D").spaces.active.local_view is None)]
for on in (False, True): Q += [recouvre(on), *at, K("SLASH"), *at, K("SLASH", shift=True), *at, adapte(f"adapter, les volets {'par-dessus' if on else 'à côté de'} l'image"), shot(f"adapte_{on}")]
# ---- clavier français : « : » et « / » sur une touche inconnue de Blender, « . » avec Maj+;, « ' » sur la touche 4
Q += [signe(":"), *at, v_pct("AZERTY, la touche : / : 100 %", 100), signe("/"), *at, adapte("AZERTY, Maj et cette touche : adapter"), signe("."), *at, lambda: ok("AZERTY, Maj+; : zoom avant", pct() > M["fit"] + 1, pct()), signe("/", "DOPESHEET_EDITOR"), *at, adapte("AZERTY, souris sur la timeline"),
      lambda: M.update(g=viewer.guide(S(), "safe")), signe("'", k="FOUR"), *at, lambda: ok("AZERTY, ' : zones de sécurité", viewer.guide(S(), "safe") != M["g"]), signe("'", k="FOUR"), *at,
      lambda: (T.pick(bpy.context, [O("A")]), S().frame_set(30)), rien, signe("[", k="FIVE"), *at, lambda: ok("AZERTY, [ : l'entrée du calque vient ici", T.span_of(O("A"), S())[0] == 30, T.span_of(O("A"), S())), lambda: S().frame_set(40), rien, signe("[", "DOPESHEET_EDITOR", k="FIVE"), *at, lambda: ok("AZERTY, [ sur la timeline", T.span_of(O("A"), S())[0] == 40, T.span_of(O("A"), S())),
      lambda: S().frame_set(1), op(lambda: T.pick(bpy.context, [])), op(lambda: bpy.ops.nemo_kit.viewer(do="zoom", value="40")), op(lambda: setattr(O("A"), "ak_duree", False)), rien]
# ---- choisir
def maj(on): return lambda: ev(*pt(1300, 600), "LEFT_SHIFT", "PRESS" if on else "RELEASE", shift=on)
def v_sel(n, L): return lambda: ok(n, sel() == L, sel())
def lache_cmd(): ev(*pt(960, 540), "OSKEY" if "oskey" in CMD else "LEFT_CTRL", "RELEASE")      # Blender garde la dernière touche tenue pour reconnaître un glisser
ou = lambda n: (round(O(n).ak_x), round(O(n).ak_y))
Q += [G2((300, 200), (1200, 600)), *at, v_sel("rectangle dans le vide : ce qu'il touche", ["A", "B"]), maj(True), rien, geste(lambda: (lambda p, q: tire(*p, q[0] - p[0], q[1] - p[1], fin=False, shift=True))(pt(1300, 600), pt(1520, 850))), rien, shot("rectangle"), lambda: ev(*pt(1520, 850), "LEFTMOUSE", "RELEASE", shift=True), *at, v_sel("Maj : il ajoute", ["A", "B", "C"]), maj(False), rien,
      lambda: ok("rien n'a bougé", (ou("A"), ou("B"), ou("C")) == ((500, 400), (1000, 400), (1500, 800)), (ou("A"), ou("B"), ou("C"))), c(200, 950), *at, v_sel("clic dans le vide : plus rien", []), G2((700, 200), (850, 500)), *at, v_sel("rectangle qui ne touche rien : rien", []),
      G2((500, 400), (600, 450)), *at, lambda: ok("tirer un calque pas encore choisi : il se choisit et suit", sel() == ["A"] and ou("A") == (600, 450), (sel(), ou("A"))), lambda: touche("Z", **CMD), lache_cmd, *at, lambda: ok("Cmd+Z : il revient", ou("A") == (500, 400), ou("A")),
      G2((100, 100), (1900, 1050)), *at, v_sel("rectangle depuis une sélection : il la remplace", ["A", "B", "C"]), c(200, 950), *at, lambda: setattr(O("B"), "hide_select", True), rien, G2((300, 200), (1200, 600)), *at, v_sel("un calque verrouillé n'est pas pris", ["A"]), lambda: setattr(O("B"), "hide_select", False)]
# ---- clic droit
vus = []
def espion(cls):
    d = cls.draw
    def draw(self, context): vus.append((cls.__name__, context.area.type if context.area else None)); d(self, context)
    cls.draw = draw
espion(petites_touches.AK_MT_flow)
def v_menu(n, ou): return lambda: (ok(n, vus[-1:] == [("AK_MT_flow", ou)], vus[-3:]), vus.clear())
Q += [c(200, 950), *at, c(1500, 800, "RIGHTMOUSE"), *at, shot("menu_calque"), esc, *at, v_sel("clic droit sur un calque : il est choisi", ["C"]), op(lambda: T.pick(bpy.context, [O("A"), O("B")])), rien, c(500, 400, "RIGHTMOUSE"), *at, esc, *at, v_sel("clic droit sur un calque de la sélection : elle reste", ["A", "B"]),
      c(200, 950, "RIGHTMOUSE"), *at, shot("menu_vide"), esc, *at, v_sel("clic droit dans le vide : plus rien", [])]
# ---- résolutions, compos voisines, nouvelle compo
res = lambda: S().render.preview_pixel_size
Q += [op(lambda: T.pick(bpy.context, [O("A"), O("B")])), K("J", shift=True, **CMD), *at, lambda: ok("Cmd+Maj+J : demi", res() == "2", res()), K("J", "DOPESHEET_EDITOR", shift=True, alt=True, **CMD), *at, lambda: ok("Cmd+Alt+Maj+J : quart", res() == "4", res()), K("J", **CMD), *at, lambda: ok("Cmd+J : pleine, et les deux calques sont toujours là", res() == "1" and "A" in S().objects and "B" in S().objects, res()), op(lambda: bpy.ops.nemo_kit.viewer(do="res", value="AUTO"))]
def deux(): s = S(); bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); M["n"] = S().name; bpy.ops.nemo_kit.comp(do="PLACE", name=s.name); M["s"] = s.name
Q += [op(deux), *at, op(lambda: bpy.ops.view3d.view_center_camera()), K("TAB"), *at, v_menu("Tab dans la compo : le menu des compos voisines", "VIEW_3D"), shot("compos_voisines"), esc, *at, lambda: ok("Tab : pas de mode Édition", bpy.context.mode == "OBJECT", bpy.context.mode), rien, K("TAB", "DOPESHEET_EDITOR"), *at, v_menu("Tab dans la timeline : pareil", "DOPESHEET_EDITOR"), shot("compos_timeline"), esc, *at,
      op(lambda: bpy.ops.nemo_kit.open_comp(name=M["s"])), *at, lambda: ok("Tab, puis un nom : la compo s'ouvre", S().name == M["s"], S().name), K("N", "DOPESHEET_EDITOR", **CMD), *at, shot("cmd_n"), esc, *at]
# ---- plume et pinceau : le zoom et Espace restent, le clic droit est le leur
def prend(k): return op(lambda: bpy.ops.nemo_kit.tool(tool=k))
Q += [op(lambda: bpy.ops.nemo_kit.viewer(do="zoom", value="40")), prend("BRUSH"), rien, roue("WHEELUPMOUSE", 1), *at, v_roue("pinceau : la molette zoome sous la souris", 1.2), K("SLASH"), *at, v_pct("pinceau : / 100 %", 100), prend("SELECT"), rien, K("F1", "DOPESHEET_EDITOR"), *at, shot("aide_f1"), esc]
deroule(Q)
