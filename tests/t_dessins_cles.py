"""Les dessins d'un calque 2D, en propriété à clés dans Motion. AK_IMAGES=1 : captures."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, columns, drawings, fx, gestures, gestes_zones, keylabels, paint, remap, skin, tl_places, tween
IMG = os.environ.get("AK_IMAGES")
P = drawings.PATH
K = lambda n="Dessin": anim2d.keys(O(n))
L = lambda n="Dessin": list(K(n))
C = lambda n="Dessin": drawings.curve(O(n))
CH = lambda n="Dessin": sorted(k.home for k in C(n).keyframe_points if k.select_control_point)
FX = lambda n="Dessin", p="location": sorted({round(k.co.x) for c in T.curves_for(O(n), p) for k in c.keyframe_points})
def trait(o, f, y, pts=14):
    lay = o.data.layers[0]; fr = next((q for q in lay.frames if q.frame_number == f), None) or lay.frames.new(f)
    if y is None: return
    fr.drawing.add_strokes([pts]); s = fr.drawing.strokes[-1]
    for j, p in enumerate(s.points): p.position = (-2 + 4 * j / (pts - 1), y, 0); p.radius = .06; p.opacity = 1
def h(f, n="Dessin"):
    """La hauteur du trait : dit de quel dessin il s'agit"""
    q = next(q for q in O(n).data.layers[0].frames if q.frame_number == f); return round(q.drawing.strokes[0].points[0].position[1], 2) if len(q.drawing.strokes) else None
def poser(ks, n="Dessin", vide=()):
    o = O(n)
    if "ak_couleurs" in o.data: del o.data["ak_couleurs"]
    for lay in o.data.layers:
        for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for i, k in enumerate(ks): trait(o, k, None if k in vide else float(i))
    o.ak_duree = False; o.animation_data_clear(); T.show(o, [P, "location"]); T.pick(bpy.context, [o]); bpy.context.view_layer.objects.active = o
    S().frame_set(1); o.update_tag()
def cle(f, x, n="Dessin"):
    o = O(n); o.location[0] = x; o.keyframe_insert("location", frame=f)
    for c in T.curves_for(o, "location"):
        for k in c.keyframe_points: k.select_control_point = False
def g(): return G("DOPESHEET_EDITOR", "WINDOW")
def tl():
    return bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=g())
def rang(n, p):
    with tl(): return next((q for q in T.rows(bpy.context, g())[1] if getattr(q[0], "name", "") == n and q[1] == p), None)
def pt(f, p=P, n="Dessin", dx=0):
    q = rang(n, p); r = g(); return r.x + T.x_of(r, f) + dx, r.y + (q[2] + q[3]) / 2
def clic_cle(f, p=P, **m): return ("G", lambda: clic_en(*pt(f, p), **m))
def clic_en(x, y, **m):
    return [lambda: ev(x, y, "MOUSEMOVE", "NOTHING"), rien, lambda: ev(x, y, "LEFTMOUSE", "PRESS", **m), lambda: ev(x, y, "LEFTMOUSE", "RELEASE", **m), rien]
def glisse(f0, f1, p=P, dx=0, **m):
    def calc():
        x, y = pt(f0, p, dx=dx); return tire(x, y, pt(f1, p, dx=dx)[0] - x, 0, **m)
    return ("G", calc)
def case(p, **m): return ("G", lambda: clic_en(*ligne_pt(p), **m))
def ligne_pt(dx, p=P, n="Dessin"):
    q = rang(n, p); r = G("DOPESHEET_EDITOR", "CHANNELS"); return r.x + T.px(dx), r.y + (q[2] + q[3]) / 2
def dit(nom, f): return lambda: ok(nom, *f())
def t_(k, **m): return [lambda: touche(k, "DOPESHEET_EDITOR", **m), rien, rien]
def op(f):
    def r():
        with tl(): f()
    return r
def init():
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
    with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
    bpy.ops.object.mode_set(mode="OBJECT")
    with vue(): bpy.ops.nemo_kit.mode2d(on=False)
Q = [init, rien, rien]
# lecture : la ligne, son compte, U, déplier
def a1():
    poser([1, 5, 9, 13], vide=(9,)); T.show(O("Dessin"), [])
Q += [a1, rien, *t_("U"), dit("U montre la ligne Dessins", lambda: (rang("Dessin", P) is not None, T.shown(O("Dessin")))),
      *t_("U"), dit("U de nouveau la referme", lambda: (rang("Dessin", P) is None,)),
      lambda: T.unfold(O("Dessin")), rien, dit("déplié : première ligne du calque", lambda: (next(q[1] for q in T.rows(bpy.context, g())[1] if q[0] == O("Dessin")) == P,)),
      dit("une clé par dessin, à sa vraie image", lambda: ([f for f, _s in T.key_marks(O("Dessin"), P)] == [1, 5, 9, 13], T.key_marks(O("Dessin"), P))),
      lambda: S().frame_set(6), dit("le compte dit le dessin affiché", lambda: (T.value_cells(O("Dessin"), P)[0][1] == "2 / 4", T.value_cells(O("Dessin"), P))),
      dit("rien de choisi au départ", lambda: (CH() == [], CH()))]
# choisir, glisser
Q += [lambda: poser([1, 5, 9, 13]), rien, clic_cle(5), dit("clic : ce dessin seul", lambda: (CH() == [5], CH())), clic_cle(13, shift=True), dit("Maj+clic en ajoute un", lambda: (CH() == [5, 13], CH())),
      glisse(13, 17), dit("glisser déplace les deux, ensemble", lambda: (L() == [1, 9, 17], L())), dit("le dessin déplacé recouvre celui qui était là", lambda: ((h(9), h(17)) == (1, 3), (h(9), h(17)))),
      dit("ils restent choisis", lambda: (CH() == [9, 17], CH())),
      op(lambda: bpy.ops.ed.undo()), rien, dit("annuler remet tout", lambda: (L() == [1, 5, 9, 13] and h(9) == 2, L()))]
def avant(): Q0["k"] = L()
Q0 = {}
def esc_drag():
    x, y = pt(5); x1 = pt(8)[0]
    return [lambda: ev(x, y, "MOUSEMOVE", "NOTHING"), rien, lambda: ev(x, y, "LEFTMOUSE", "PRESS"), *[lambda i=i: ev(x + (x1 - x) * i / 4, y) for i in range(1, 5)], rien,
            dit("pendant le geste, la clé suit la souris et le dessin attend", lambda: ([f for f, _s in T.key_marks(O("Dessin"), P)] == [1, 8, 9, 13] and L() == [1, 5, 9, 13], T.key_marks(O("Dessin"), P))),
            lambda: ev(x1, y, "ESC", "PRESS"), lambda: ev(x1, y, "LEFTMOUSE", "RELEASE"), rien]
Q += [lambda: poser([1, 5, 9, 13]), rien, ("G", esc_drag), dit("Échap ne bouge rien", lambda: (L() == [1, 5, 9, 13] and not C().dirty, L()))]
# mélangés aux clés ordinaires
def mel(): poser([1, 5, 9, 13]); cle(5, 0); cle(9, 3); cle(20, 5)
def cadre():
    (x0, y0), (x1, y1) = pt(4, "location"), pt(10, P); return tire(x0, y0 - 6, x1 - x0, y1 - y0 + 12)
def cadre0():
    a_, b = pt(3, P), pt(10, "location"); hi, lo = max(a_[1], b[1]), min(a_[1], b[1]); return tire(a_[0], hi + 7, b[0] - a_[0], lo - hi - 14)
Q += [mel, rien, ("G", cadre0), dit("le cadre prend dessins et clés de position", lambda: (CH() == [5, 9] and [f for f, s in T.key_marks(O("Dessin"), "location") if s] == [5, 9], (CH(), T.key_marks(O("Dessin"), "location")))),
      glisse(9, 11), dit("un seul geste déplace les deux", lambda: (L() == [1, 7, 11, 13] and FX() == [7, 11, 20], (L(), FX())))]
def boite(k):
    def calc():
        with tl(): b = gestes_zones.key_box(g(), T.rows(bpy.context, g())[1])
        r = g(); x = r.x + (b[2] if k == "R" else b[0]); y = r.y + (b[1] + b[3]) / 2; ppf = 1 / T.frames_per_pixel(r); return tire(x, y, 4 * ppf, 0)
    return ("G", calc)
Q += [lambda: anim2d.remap(O("Dessin"), {13: 30}), rien, rien, boite("R"), dit("tirer le bord de la boîte étire les deux sortes", lambda: (L() == [1, 7, 15, 30] and FX() == [7, 15, 20] and h(15) == 2, (L(), FX()))),
      mel, rien, clic_cle(5), clic_cle(13, shift=True), glisse(13, 21, alt=True), dit("Alt+glisser étire depuis la première", lambda: (L() == [1, 5, 9, 21], L())),
      *t_("RIGHT_ARROW", alt=True), dit("Alt+flèche pousse d'une image", lambda: (L() == [1, 6, 9, 22], L()))]
# copier, coller, effacer
def cp(d): return op(lambda: bpy.ops.nemo_kit.press("EXEC_DEFAULT", True, do=d))
Q += [mel, rien, ("G", cadre0), lambda: keylabels.put(next(k for k in C().keyframe_points if k.home == 9), 3), cp("COPY"), lambda: S().frame_set(30), cp("PASTE"),
      dit("copier-coller mélangé : même décalage", lambda: (L() == [1, 5, 9, 13, 30, 34] and FX() == [5, 9, 20, 30, 34], (L(), FX()))), dit("les mêmes dessins", lambda: ((h(30), h(34)) == (1, 2), (h(30), h(34)))),
      dit("la couleur part avec le dessin", lambda: (drawings.inks(O("Dessin").data) == {9: 3, 34: 3}, drawings.inks(O("Dessin").data))), dit("les dessins collés sont choisis", lambda: (CH() == [30, 34], CH())),
      glisse(34, 36), dit("la couleur suit le dessin déplacé", lambda: (drawings.inks(O("Dessin").data) == {9: 3, 36: 3} and L()[-2:] == [32, 36], (drawings.inks(O("Dessin").data), L()))),
      cp("CUT"), dit("couper les retire", lambda: (L() == [1, 5, 9, 13], L())),
      mel, rien, clic_cle(5), *t_("DEL"), dit("Suppr efface le dessin choisi, pas le calque", lambda: (O("Dessin") is not None and L() == [1, 9, 13] and FX() == [5, 9, 20], L())),
      lambda: S().frame_set(10), lambda: [setattr(k, "select_control_point", True) for k in C().keyframe_points], *t_("DEL"), dit("tout effacer garde le dessin affiché", lambda: (L() == [9] and h(9) == 2, L()))]
# navigateur
Q += [lambda: poser([1, 5, 9, 13]), lambda: S().frame_set(6), case(skin.K_NEXT), dit("flèche ▸", lambda: (S().frame_current == 9, S().frame_current)), case(skin.K_PREV), dit("flèche ◂", lambda: (S().frame_current == 5, S().frame_current)),
      case(skin.K_KEY), dit("losange sur un dessin : le retire", lambda: (L() == [1, 9, 13], L())), lambda: S().frame_set(11), case(skin.K_KEY), dit("losange ailleurs : le dessin affiché y devient une clé", lambda: (L() == [1, 9, 11, 13] and h(11) == h(9), L())),
      case(tl_places.PROP + 10), dit("clic sur le nom : tous les dessins", lambda: (CH() == [1, 9, 11, 13], CH())), case(tl_places.WATCH), dit("clic sur le crayon : n'efface rien", lambda: (L() == [1, 9, 11, 13], L())),
      case(tl_places.VALUE + 6), dit("clic sur le compte : sans effet sur les dessins", lambda: (L() == [1, 9, 11, 13], L())),
      op(lambda: bpy.ops.nemo_kit.drawings("EXEC_DEFAULT", True, do="BLANK", name="Dessin")), dit("dessin vide ici", lambda: (K()[11] == "EMPTY", K())),
      lambda: S().frame_set(1), *t_("K"), dit("K va au dessin suivant quand la ligne est ouverte", lambda: (S().frame_current == 9, S().frame_current)),
      lambda: (T.show(O("Dessin"), ["location"]), S().frame_set(1)), *t_("K"), dit("… pas quand elle est fermée", lambda: (S().frame_current != 9, S().frame_current))]
# avec le calque, les dossiers, les liens
def suit():
    poser([1, 5, 9]); o = O("Dessin"); T.give_span(o, S()); T.set_span(o, 1, 20); T.move_span(o, 10, True)
def lie():
    poser([1, 5, 9]); o = O("Dessin"); T.give_span(o, S()); T.set_span(o, 1, 20); remap.stretch(bpy.context, [o], 2)
def envers():
    poser([1, 5, 11]); o = O("Dessin"); T.give_span(o, S()); T.set_span(o, 1, 20)
    with vue(): bpy.ops.nemo_kit.time(do="REVERSE")
def decal(c, n):
    def r():
        poser([1, 5, 11, 20])
        with tl(): gestures.time_offset(bpy.context, c, n)
    return r
Q += [suit, dit("le calque déplacé emmène ses dessins", lambda: (L() == [11, 15, 19], L())), lie, dit("étiré, ils s'étirent", lambda: (L() == [1, 9, 17], L())),
      envers, dit("à l'envers : même durée pour chacun", lambda: (L() == [1, 11, 17] and [h(f) for f in L()] == [2, 1, 0], (L(), [h(f) for f in L()]))),
      decal(8, 3), dit("TimeOffset ajoute du temps", lambda: (L() == [1, 5, 14, 23], L())), decal(16, -8), dit("TimeOffset en retire, sans perdre le dessin tenu après la coupe", lambda: (L() == [1, 5, 8, 12] and h(8) == 2, (L(), h(8))))]
def dossier():
    poser([1, 5, 9]); o = O("Dessin"); T.give_span(o, S()); T.set_span(o, 1, 20)
    with tl(): bpy.ops.nemo_kit.folder(do="NEW")
def dossier2():
    from bl_ext.user_default.nemo_kit import precomp
    c = O("Dessin").users_collection[0]; Q0["c"] = c.name
    if precomp.ctl(c): T.move_span(precomp.ctl(c), 6, True)
Q += [dossier, rien, dossier2, dit("dans un dossier qu'on déplace, ils suivent", lambda: (L() == [7, 11, 15], (L(), Q0["c"]))), op(lambda: bpy.ops.ed.undo()), rien]
# dessin au curseur
def curseur():
    poser([1, 5, 9]); fx.add(bpy.context, O("Dessin"), "turn")
def bornes():
    o = O("Dessin"); i = next(i for i, k, _on in fx.stack(o) if k == "turn"); return [o[fx.prop(i, n)] for n in "ab"]
Q += [curseur, rien, dit("curseur posé de 1 à 9", lambda: (bornes() == [1, 9], bornes())), clic_cle(9), glisse(9, 14), dit("curseur : la fin suit le dernier dessin", lambda: (bornes() == [1, 14] and L() == [1, 5, 14], (bornes(), L()))),
      lambda: T.move_keys([O("Dessin")], 3), dit("… et le début aussi", lambda: (bornes() == [4, 17], bornes())),
      op(lambda: bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=next(i for i, k, _on in fx.stack(O("Dessin")) if k == "turn")))]
# intermédiaires
def inter():
    poser([1, 9]); o = O("Dessin"); S().frame_set(3); q = tween.read(o, 1); q.update(step=2, live=True, sig=0); tween.write(o, 1, q); tween.compute(o, 1, 9, tween.read(o, 1))
def nb(): return sum(v == "TWEEN" for v in K().values())
Q += [inter, rien, dit("intermédiaires présents", lambda: (nb() == 3, K())), dit("ils ne comptent pas comme des dessins", lambda: (drawings.count(O("Dessin"))[1] == 2, drawings.count(O("Dessin")))),
      clic_cle(9), glisse(9, 13), rien, rien, rien, rien, rien, rien, dit("l'intervalle automatique se refait à la nouvelle durée", lambda: (L()[-1] == 13 and nb() == 5, K())),
      op(lambda: bpy.ops.nemo_kit.drawings("EXEC_DEFAULT", True, do="FIRM", name="Dessin")), rien, rien, rien, dit("changés en dessins, ils le restent", lambda: (nb() == 0 and len(L()) == 7, K()))]
# Animation 2D : rien ne se voit ni ne se prend
def deux(on):
    with vue(): bpy.ops.nemo_kit.mode2d(on=on)
Q += [lambda: poser([1, 5, 9]), clic_cle(5), lambda: deux(True), rien, dit("onglet Animation 2D : pas de ligne, pas de clé choisie", lambda: (rang("Dessin", P) is None and not T.picked_keys_by_layer(bpy.context), 0)), lambda: deux(False), rien,
      lambda: setattr(O("Dessin"), "hide_select", True), case(skin.K_KEY), dit("calque verrouillé : le losange ne fait rien", lambda: (L() == [1, 5, 9], L())), lambda: setattr(O("Dessin"), "hide_select", False)]
# d'un calque à l'autre, avec un sous-calque de plus ; ouvrir l'autre onglet ; beaucoup de dessins
def autre():
    poser([1, 5, 9]); a_ = O("Dessin"); b = a_.copy(); b.data = a_.data.copy(); b.name = "Second"; S().collection.objects.link(b)
    poser([1], "Second"); T.pick(bpy.context, [a_]); T.show(a_, [P])
    lay = a_.data.layers.new("dessus"); lay.frames.new(5).drawing.add_strokes([3])
def vers():
    T.pick(bpy.context, [O("Second")]); S().frame_set(12)
def ouvrir():
    bpy.ops.nemo_kit.drawings("EXEC_DEFAULT", True, do="OPEN", name="Dessin")
def lourd():
    import time
    poser(list(range(1, 501))); L_ = []
    with tl():
        for f in (lambda: T.key_marks(O("Dessin"), P), lambda: list(T.all_curves(T.layers(bpy.context))), lambda: skin.key_shapes if False else drawings.count(O("Dessin"))):
            t0 = time.perf_counter(); f(); L_.append(round((time.perf_counter() - t0) * 1000, 1))
        t0 = time.perf_counter()
        for k in C().keyframe_points: k.select_control_point = True
        L_.append(round((time.perf_counter() - t0) * 1000, 1)); t0 = time.perf_counter(); T.move_keys([O("Dessin")], 7); L_.append(round((time.perf_counter() - t0) * 1000, 1))
    ok("500 dessins : décalés, et vite (ms : lignes, courbes, compte, choix, déplacement)", L()[0] == 8 and L()[-1] == 507 and max(L_[:3]) < 25, L_)
Q += [autre, rien, clic_cle(5), clic_cle(9, shift=True), cp("COPY"), vers, cp("PASTE"), dit("coller sur un autre calque de dessin", lambda: (L("Second") == [1, 12, 16] and h(12, "Second") == 1, (L("Second"), L()))),
      dit("… sa ligne s'ouvre", lambda: (P in T.shown(O("Second")),)), lambda: bpy.data.objects.remove(O("Second")), lambda: O("Dessin").data.layers.remove(O("Dessin").data.layers[1]),
      lambda: (poser([1, 5]), S().frame_set(3)), clic_cle(5), op(lambda: bpy.ops.nemo_kit.key_label("EXEC_DEFAULT", True, n=2)), dit("couleur par le menu des clés", lambda: (drawings.inks(O("Dessin").data) == {5: 2}, drawings.inks(O("Dessin").data))),
      op(ouvrir), rien, dit("ouvrir dans Animation 2D", lambda: (S().ak_2d, S().ak_2d)), lambda: deux(False), rien, lourd]
if IMG:
    def vue1():
        inter(); o = O("Dessin")
        for f, y in ((17, 1.), (19, None), (24, 2.), (27, 0.)): trait(o, f, y)
        cle(5, 0); cle(14, 3); cle(24, 1); drawings.ink(o.data, {17: 1, 24: 2}); T.show(o, [P, "location", "scale"])
        for k in C().keyframe_points: k.select_control_point = k.home in (17, 19)
        S().frame_set(18)
    def droit():
        x, y = pt(24); return [lambda: ev(x, y, "MOUSEMOVE", "NOTHING"), rien, lambda: ev(x, y, "RIGHTMOUSE", "PRESS"), lambda: ev(x, y, "RIGHTMOUSE", "RELEASE"), rien, rien]
    Q += [vue1, rien, rien, shot("dessins"), rien, op(lambda: anim2d.zoom_cells(bpy.context, 20)), rien, rien, shot("pres"), rien, ("G", droit), rien, shot("menu"), rien, esc, rien]
def erreurs(): ok("la timeline s'est toujours dessinée", not skin._error, skin._error)
deroule(Q + [erreurs], .12)
