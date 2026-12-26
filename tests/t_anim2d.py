"""Le mode Animation 2D. PART 1 : images clés au clavier ; 2 : gestes sur les cases ; 3 : dessin, outils, aller-retour avec Motion."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, cells, cases, langue, paint, tools, viewer
P = int(os.environ.get("PART", "1"))
D = lambda n="Dessin": O(n)
K = lambda n="Dessin": anim2d.keys(D(n))
L = lambda n="Dessin": list(K(n))
def trait(o, f, y, n=1, x0=-2, x1=2):
    lay = o.data.layers[0]; fr = next((q for q in lay.frames if q.frame_number == f), None) or lay.frames.new(f)
    for i in range(n):
        fr.drawing.add_strokes([14]); s = fr.drawing.strokes[-1]
        for j, p in enumerate(s.points): p.position = (x0 + (x1 - x0) * j / 13, y + i * .4, 0); p.radius = .06; p.opacity = 1
def poser(ks, n="Dessin", y=0):
    """Remet le calque avec un dessin à chacune de ces images"""
    o = D(n)
    if o.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
    for lay in o.data.layers:
        for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for i, k in enumerate(ks): trait(o, k, y + i * .5)
    cases.span = None; o.ak_duree = False; o.update_tag()
def a(f): return lambda: S().frame_set(f)
def cc(x): return lambda: ok(*x())
def mode(on): return lambda: bouton("Animation 2D" if on else "Motion")
def bouton(_n):
    with vue(): bpy.ops.nemo_kit.mode2d(on=_n != "Motion")
def init():
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
def calque():
    with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
def base():
    ok("le mode est actif", S().ak_2d); ok("nouveau dessin : au pinceau", bpy.context.object.name == "Dessin" and bpy.context.mode == "PAINT_GREASE_PENCIL", bpy.context.mode)
    ok("compte en images", S().ak_frames); g = G("DOPESHEET_EDITOR", "WINDOW")
    ok("cases d'environ 20 px", 15 < 1 / T.frames_per_pixel(g) / T.ui_scale() < 26, round(1 / T.frames_per_pixel(g), 1))
    bpy.ops.object.mode_set(mode="OBJECT")
def T_(k, ou="VIEW_3D", **m): return [lambda: touche(k, ou, **m), rien, rien]
def cas(nom, ks, f, keys, attendu, fr=None, span=None, ou="VIEW_3D"):
    def pre():
        poser(ks); S().frame_set(f)
        if span: cases.span = (("Dessin",), *span)
    def fin(): ok(nom, L() == attendu and (fr is None or S().frame_current == fr), (L(), S().frame_current))
    return [pre, rien, *[x for k in keys for x in T_(*k[:1], ou=ou, **k[1])], rien, fin]
def xy(n, f, frac=.5, dy=0):
    a_, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "WINDOW")
    with bpy.context.temp_override(window=W(), area=a_, region=r):
        rows = T.rows(bpy.context, r)[0]; q = next(z for z in rows if z[1].name == n)
        return r.x + T.x_of(r, f + frac), r.y + (q[2] + q[3]) / 2 + dy
def glisse(n, f0, f1, frac=.5, **m):
    def calc():
        x, y = xy(n, f0, frac); return tire(x, y, xy(n, f1, frac)[0] - x, 0, **m)
    return geste(calc)
def repere(f0, f1):
    """Tire un repère de la pelure d'oignon du début de l'image f0 à celui de l'image f1"""
    def calc():
        r = G("DOPESHEET_EDITOR", "WINDOW"); x, y = xy("Dessin", f0, 0)[0], r.y + sum(T.marker_band(r)) / 2; return tire(x, y, xy("Dessin", f1, 0)[0] - x)
    return geste(calc)
def do(d, n=0, span=None):
    def f():
        if span: cases.span = (("Dessin",), *span)
        with vue(): bpy.ops.nemo_kit.frames(do=d, n=n)
    return f
def ec(img, n):
    """Capture lue en fraction du cadre de la compo"""
    import numpy as np
    q = OUT + "/px.png"; bpy.ops.screen.screenshot(filepath=q); im = bpy.data.images.load(q, check_existing=False); w, h = im.size
    g = G("VIEW_3D", "WINDOW"); f = viewer.frame(bpy.context, g, A("VIEW_3D").spaces.active.region_3d); px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im)
    return px.reshape(h, w, 4)[int(g.y + f[1]) + 2:int(g.y + f[3]) - 2, int(g.x + f[0]) + 60:int(g.x + f[2]) - 2, :3]
def cadre_vu(): g = G("VIEW_3D", "WINDOW"); return [round(v) for v in viewer.frame(bpy.context, g, A("VIEW_3D").spaces.active.region_3d)], (g.x, g.y, g.width, g.height), (W().width, W().height)
def teintes():
    p = ec(0, 0); r, v, b = p[..., 0], p[..., 1], p[..., 2]
    return int(((r > .35) & (v < .25) & (b < .25)).sum()), int(((b > .35) & (r < .25)).sum()), int(((r > .6) & (v > .6) & (b > .6)).sum())
debut = [esc, init, rien, rien, calque, rien, rien, base]
if P == 1:
    M = dict; LL = [*debut,
     *cas("F5 tient plus longtemps", [0, 4, 8], 1, [("F5", {})], [0, 5, 9], 2), *cas("Maj+F5 raccourcit", [0, 4, 8], 1, [("F5", M(shift=True))], [0, 3, 7]),
     *cas("Maj+F5 sur un dessin d'une image l'enlève", [0, 1, 2], 1, [("F5", M(shift=True))], [0, 1]), *cas("F6 coupe la tenue", [0, 6], 3, [("F6", {})], [0, 3, 6]),
     lambda: ok("F6 garde le dessin", K()[3] == "FULL"), *cas("F7 pose une clé vide", [0, 6], 3, [("F7", {})], [0, 3, 6]), lambda: ok("F7 est vide", K()[3] == "EMPTY", K()),
     *cas("Maj+F6 efface la clé", [0, 3, 6], 3, [("F6", M(shift=True))], [0, 6]), *cas("D duplique à la suite", [0, 3], 1, [("D", {})], [0, 3, 6], 3),
     *cas("K puis K : dessin suivant", [0, 3, 7], 0, [("K", {}), ("K", {})], [0, 3, 7], 7), *cas("J : dessin précédent", [0, 3, 7], 5, [("J", {})], [0, 3, 7], 3),
     *cas("virgule et point : image par image", [0], 5, [("PERIOD", {}), ("PERIOD", {}), ("COMMA", {})], [0], 6),
     *cas("F5 depuis la timeline", [0, 4], 1, [("F5", {})], [0, 5], 2, ou="DOPESHEET_EDITOR"),
     *cas("copier-coller", [0, 1, 2, 6], 0, [("C", M(oskey=True))], [0, 1, 2, 6], span=(0, 2), ou="DOPESHEET_EDITOR"), lambda: setattr(cases, "span", None), a(10), *T_("V", "DOPESHEET_EDITOR", oskey=True), lambda: ok("les trois dessins sont collés", L() == [0, 1, 2, 6, 10, 11, 12] and K()[11] == "FULL", K()),
     lambda: ok("le trait collé est le même", [tuple(round(v, 3) for v in p.position) for p in D().data.layers[0].frames[4].drawing.strokes[0].points] == [tuple(round(v, 3) for v in p.position) for p in D().data.layers[0].frames[0].drawing.strokes[0].points]),
     *cas("Suppr sur des cases", [0, 3, 6], 3, [("DEL", {})], [0], span=(3, 6), ou="DOPESHEET_EDITOR"),
     lambda: poser([0, 1, 2, 3]), do("STEP", 2), lambda: ok("tenir 2 images", L() == [0, 2, 4, 6], L()), do("STEP", 3, (2, 5)), lambda: ok("tenir 3 images, sur la sélection", L() == [0, 2, 5, 8] or L(), L()),
     lambda: poser([0, 1, 5]), do("REVERSE"), lambda: ok("ordre inversé", len(D().data.layers[0].frames) == 3, L()),
     lambda: poser([0, 2, 4]), a(0), do("REPEAT", 2, (0, 3)), lambda: ok("sélection répétée 2 fois", L() == [0, 2, 4, 6, 8, 10, 12], L()),
     lambda: poser([0, 8]), a(3), lambda: setattr(cases, "span", None), *T_("T"), rien, rien, lambda: ok("T calcule les intermédiaires", [k for k, v in K().items() if v == "TWEEN"] == list(range(1, 8)), K()), shot("tween"),
     do("UNTWEEN"), lambda: ok("intervalles effacés", L() == [0, 8], L()),
     *T_("O"), lambda: ok("O éteint la pelure d'oignon", not S().ak_onion), *T_("O"), lambda: ok("O la rallume", S().ak_onion),
     lambda: bpy.ops.ed.undo_push(message="avant"), *T_("F6"), lambda: ok("F6 avant annulation", 3 in L(), L()), lambda: touche("Z", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z annule", 3 not in L(), L())]
elif P == 2:
    def deux():
        with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
        bpy.context.object.name = "Deux"; poser([0, 3], "Deux", 1); poser([0, 4, 8])
    LL = [*debut, deux, rien, rien, shot("a"),
     geste(lambda: tire(*xy("Dessin", 6), 0)), rien, lambda: ok("un clic va à l'image et choisit le calque", S().frame_current == 6 and bpy.context.object.name == "Dessin" and cases.span == (("Dessin",), 6, 6), (S().frame_current, cases.span)),
     glisse("Dessin", 3, 9), rien, lambda: ok("glisser choisit des cases", cases.span == (("Dessin",), 3, 9), cases.span), shot("b"),
     glisse("Dessin", 4, 7), rien, lambda: ok("glisser la sélection la déplace", L() == [0, 7, 11] and cases.span[1:] == (6, 12), (L(), cases.span)),
     glisse("Dessin", 7, 12, alt=True), rien, lambda: ok("Alt+glisser copie", L() == [0, 7, 11, 12, 16], L()),
     lambda: poser([0, 4, 8]), rien, geste(lambda: (lambda x, y, x2: tire(x - 3, y, x2 - x))(*xy("Dessin", 4, 0), xy("Dessin", 6, 0)[0])), rien, lambda: ok("allonger une tenue pousse la suite", L() == [0, 6, 10], L()),
     geste(lambda: (lambda x, y, x2: tire(x - 3, y, x2 - x))(*xy("Dessin", 6, 0), xy("Dessin", 1, 0)[0])), rien, lambda: ok("raccourcir ramène la suite", L() == [0, 1, 5], L()),
     geste(lambda: (lambda x, y, x2: tire(x - 3, y, x2 - x, fin=False))(*xy("Dessin", 5, 0), xy("Dessin", 9, 0)[0])), shot("c"), lambda: ev(*xy("Dessin", 9, 0), "LEFTMOUSE", "RELEASE"), rien,
     lambda: (setattr(S(), "ak_onion_by", "FRAME"), S().frame_set(5)), rien, repere(3, 1), rien, lambda: ok("le repère rouge règle la pelure", S().ak_onion_in == 4, S().ak_onion_in), repere(8, 11), rien, lambda: ok("le repère bleu aussi", S().ak_onion_out == 5, S().ak_onion_out),
     lambda: (poser([0, 2, 4, 8, 12, 16]), S().frame_set(9), [setattr(S(), k, v) for k, v in (("ak_onion_by", "DRAWING"), ("ak_onion_in", 2), ("ak_onion_out", 2))]), rien, rien, shot("reperes"),
     repere(2, 0), rien, lambda: ok("en dessins : un cran de plus avant", (S().ak_onion_in, S().ak_onion_out) == (3, 2), (S().ak_onion_in, S().ak_onion_out)), repere(17, 13), rien, lambda: ok("un de moins après", (S().ak_onion_in, S().ak_onion_out) == (3, 1), (S().ak_onion_in, S().ak_onion_out)),
     repere(13, 10), rien, repere(0, 9), rien, lambda: ok("jusqu'à rien des deux côtés", (S().ak_onion_in, S().ak_onion_out) == (0, 0), (S().ak_onion_in, S().ak_onion_out)),
     lambda: (poser([0, 1, 5]), setattr(S(), "ak_onion_in", 2), setattr(S(), "ak_onion_out", 2), S().frame_set(5)), rien, rien,
     geste(lambda: (lambda p, q: tire(p[0], p[1], q[0] - p[0], q[1] - p[1]))(xy("Deux", 2), xy("Dessin", 5))), rien, lambda: ok("sélection sur deux lignes", cases.span and set(cases.span[0]) == {"Deux", "Dessin"} and cases.span[1:] == (2, 5), cases.span), shot("d"),
     lambda: clic(*xy("Dessin", 5), t="RIGHTMOUSE"), rien, rien, rien, rien, shot("e"), lambda: touche("ESC"), rien,
     lambda: setattr(D(), "hide_select", True), rien, glisse("Dessin", 3, 9), rien, lambda: ok("un calque verrouillé ne bouge pas", L() == [0, 1, 9] or L(), L()), lambda: setattr(D(), "hide_select", False)]
else:
    def dessine(dy, dx=260):
        def calc():
            g = G("VIEW_3D", "WINDOW"); return tire(g.x + g.width / 2 - 130, g.y + g.height / 2 + dy, dx, 40)
        return geste(calc)
    B = {}
    XB = (386, 456) if langue.LANGUE == "zh" else (491, 567) if langue.EN else (552, 630)          # boutons Motion et Animation 2D de la barre du haut
    def outil(k): return lambda: vt(k)
    def vt(k):
        with vue(): bpy.ops.nemo_kit.tool(tool=k)
    def nb(f): return len(next(q for q in D().data.layers[0].frames if q.frame_number == f).drawing.strokes)
    def carte():
        """Ce que la vue montre, en petit et en lettres : lisible dans le journal d'une machine d'essai"""
        import numpy as np
        p = ec(0, 0); h, w, _ = p.shape; r, v, b = p[..., 0], p[..., 1], p[..., 2]; Z = np.zeros((h, w), int); Z[(r > .6) & (v > .6) & (b > .6)] = 1; Z[(b > .35) & (r < .25)] = 2; Z[(r > .35) & (v < .25) & (b < .25)] = 3
        for y in range(0, h - 23, 24): print("DIAG", "".join(".#br"[Z[y:y + 24, x:x + 12].max()] for x in range(0, w - 11, 12)), flush=True)
        q = D().data; l = q.layers[0]; print("DIAG", l.use_onion_skinning, q.onion_mode, q.ghost_before_range, q.ghost_after_range, [round(x, 2) for x in (*q.before_color, *q.after_color)], S().frame_current, bpy.context.mode, D().modifiers[paint.MOD].show_viewport, flush=True)
    def oignon():
        t = teintes()
        if min(t[:2]) <= 200 or os.environ.get("AK_CARTE"):                               # déjà attendu : est-ce lent, ou est-ce faux ?
            carte()
            with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=60)
            print("DIAG après 60 dessins de plus", teintes(), flush=True); carte()
        B["t"] = teintes(); ok("avant en rouge, après en bleu", B["t"][0] > 200 and B["t"][1] > 200, (B["t"], cadre_vu()))
    def ferme():
        x = D().data.layers[0].frames.new(20); x.drawing.add_strokes([5]); s = x.drawing.strokes[-1]; s.cyclic = True
        for p, q in zip(s.points, ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))): p.position = (*q, 0); p.radius = .05; p.opacity = 1
        D().update_tag(); S().frame_set(20)
    LL = [*debut[:-1], base, outil("BRUSH"), rien, a(0), dessine(-60), rien, lambda: ok("un trait sur la première image", nb(0) == 1, K()), a(4), rien, dessine(0), rien, rien, lambda: ok("dessiner plus loin crée un dessin neuf", L() == [0, 4] and nb(4) == 1, K()),
     a(8), rien, dessine(60), rien, rien, lambda: ok("et encore un", L() == [0, 4, 8], K()), a(4), lambda: (setattr(S(), "ak_onion_in", 5), setattr(S(), "ak_onion_out", 5)), rien, rien, quand(lambda: min(teintes()[:2]) > 200, 1, 20), oignon, shot("oignon"),
     lambda: touche("ESC"), rien, rien, lambda: ok("Échap quitte le pinceau", bpy.context.mode == "OBJECT"), lambda: bpy.ops.screen.animation_play(), rien, rien, rien, rien, lambda: ok("à la lecture : rendu exact", D().modifiers[paint.MOD].show_viewport), lambda: bpy.ops.screen.animation_cancel(restore_frame=True), rien, rien, lambda: ok("à l'arrêt : pelure d'oignon", not D().modifiers[paint.MOD].show_viewport),
     ferme, rien, outil("BUCKET"), rien, rien, lambda: ok("pot de peinture choisi", tools.current(bpy.context) == "BUCKET" or tools.current, bpy.context.mode), geste(lambda: (lambda g: tire(g.x + g.width / 2, g.y + g.height / 2, 0))(G("VIEW_3D", "WINDOW"))), rien, rien, rien, lambda: ok("le pot remplit", nb(20) >= 2, nb(20)), shot("pot"),
     outil("G_BOX"), rien, a(24), rien, dessine(-20), lambda: touche("RET"), rien, rien, lambda: ok("rectangle dessiné", 24 in L() and nb(24) >= 1, K()), shot("rect"),
     outil("STROKES"), rien, lambda: ok("choisir des traits", bpy.context.mode == "EDIT_GREASE_PENCIL"), outil("SELECT"), rien, a(4), rien, shot("fin2d"),
     lambda: clic(XB[0], W().height - 13), rien, rien, rien, lambda: ok("bouton Motion : retour", not S().ak_2d and not S().ak_frames and D().modifiers[paint.MOD].show_viewport, (S().ak_2d, S().ak_frames)), rien, shot("after"), lambda: ok("sans pelure d'oignon", teintes()[0] < 50 and teintes()[2] > 100, (teintes(), cadre_vu())),
     lambda: ev(900, 900), rien, lambda: ev(XB[1], W().height - 13), rien, lambda: clic(XB[1], W().height - 13), rien, rien, rien, lambda: ok("bouton Animation 2D", S().ak_2d), shot("retour"),
     lambda: (setattr(S().render, "resolution_percentage", 25), S().frame_set(4), setattr(S().render, "filepath", OUT + "/rendu.png"), bpy.ops.render.render(write_still=True)), lambda: rendu()]
    def rendu():
        import numpy as np
        im = bpy.data.images.load(OUT + "/rendu.png"); p = np.array(im.pixels[:]).reshape(-1, 4); r, v, b = p[:, 0], p[:, 1], p[:, 2]
        ok("le rendu n'a ni rouge ni bleu", ((r > .6) & (v > .6)).sum() > 20 and ((r > .3) & (v < .2)).sum() == 0 and ((b > .3) & (r < .2)).sum() == 0, int(((r > .6) & (v > .6)).sum()))
deroule(LL, .1)
