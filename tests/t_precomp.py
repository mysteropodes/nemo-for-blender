"""Dossier-précomp et colonne Cache dans la vraie interface : lignes, clics, listes, fil à tirer, ouvrir seul, barre."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import folders, layers, mattes, precomp, fx, fx_pile
from types import SimpleNamespace as NS
def double(x, y):                                          # Blender ne simule pas les doubles clics : on change le second appui
    import bl_ext.user_default.nemo_kit.mouse as m
    k = next(v for v in vars(m).values() if isinstance(v, type) and hasattr(v, "dossier")); f = k.dossier
    def g(self, context, event, *a):
        k.dossier = f; return f(self, context, NS(value="DOUBLE_CLICK", shift=False, oskey=False, ctrl=False, alt=False, mouse_region_x=event.mouse_region_x, mouse_region_y=event.mouse_region_y, type=event.type), *a)
    k.dossier = g; clic(x, y)
Q = []; pas = lambda *F: Q.extend(F)
C = lambda n="Dossier 1": bpy.data.collections.get(n)
K = lambda n="Dossier 1": precomp.ctl(C(n))
c = lambda: skin.cols(G("DOPESHEET_EDITOR", "CHANNELS"))
def ldos(n="Dossier 1", p=None):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): subs = T.rows(bpy.context, r)[1]
    q = next(s for s in subs if (s[0] == C(n) and s[1] == T.ROW_FOLDER if p is None else s[0] == K(n) and s[1] == p)); return r.x, r.y + (q[2] + q[3]) / 2
def cd(x, n="Dossier 1", p=None, **m): x0, y = ldos(n, p); clic(x0 + x, y, **m)
def cl(x, n, p=None, **m): x0, y = ligne(n, p); clic(x0 + x, y, **m)
def choisir(*n):
    for o in S().objects: o.select_set(o.name in n)
    bpy.context.view_layer.objects.active = O(n[0]) if n else None
def choisis(): return {o.name for o in S().objects if o.select_get()}
def lignes():
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): rows, subs, *_ = T.rows(bpy.context, r)
    return [n for _y, n in sorted([(-q[3], q[1].name) for q in rows] + [(-s[3], s[0].name if s[1] == T.ROW_FOLDER else s[1]) for s in subs])]
def cree():
    with vue():
        for k, col in (("SOLID", (.1, .2, .5)), ("RECT", (1, .3, .1)), ("ELLIPSE", (.2, .9, .4)), ("TEXT", (1, 1, 1))): bpy.ops.nemo_kit.add_layer(kind=k, color=col)
    O("Rectangle").location.x, O("Ellipse").location.x = -2, 2
    for n, a, b in (("Rectangle", 10, 40), ("Ellipse", 30, 90)): T.give_span(O(n), S()); T.set_span(O(n), a, b)
    S().frame_set(35); choisir("Rectangle", "Ellipse")
pas(esc, esc, cree, rien, rien, lambda: touche("C", oskey=True, shift=True), rien, rien, lambda: ok("Cmd+Maj+C : precomposer = dossier", C("Précomp 1") and K("Précomp 1") and choisis() == {"Précomp 1"}, (list(bpy.data.collections), choisis())),
    lambda: touche("G", oskey=True, shift=True), rien, rien, lambda: ok("degroupe", not C("Précomp 1") and not [o for o in S().objects if precomp.inner(o)]), lambda: choisir("Rectangle", "Ellipse"), lambda: touche("G", oskey=True), rien, rien, rien,
    lambda: ok("Cmd+G", choisis() == {"Dossier 1"}, choisis()), lambda: ok("lignes du dossier", lignes()[:4] == ["Texte", "Dossier 1", "Ellipse", "Rectangle"], lignes()), shot("dossier"))
pas(lambda: cd(T.px(tl_places.TWIRL), oskey=True), rien, rien, lambda: ok("Geometrie sur demande, avant les calques", lignes()[2] == skin.TR_ROW, lignes()), lambda: ok("Geometrie se deplie", [x for x in lignes() if x in ("location", "scale", "rotation_euler", units.OPA)] == ["location", "scale", "rotation_euler", units.OPA], lignes()), shot("geometrie"),
    lambda: cd(T.px(tl_places.WATCH), p="location"), rien, rien, lambda: ok("chronometre du dossier", len(T.curves_for(K(), "location", None)) >= 2), lambda: cd(T.px(tl_places.WATCH), p=skin.TR_ROW), rien)
pas(lambda: touche("T", "DOPESHEET_EDITOR"), rien, rien, lambda: ok("T montre l'opacite du dossier", units.OPA in lignes() and "scale" not in lignes(), lignes()), lambda: touche("T", "DOPESHEET_EDITOR"), rien)
# effet par la recherche habituelle, dossier choisi
def ajoute(k):
    with vue(): bpy.ops.nemo_kit.fx_add(kind=k)
pas(lambda: ajoute("turb"), rien, rien, rien, lambda: ok("effet sur le dossier", [k for _i, k, _o in fx.stack(K())] == ["turb"] and any(k == "turb" and h for _i, k, _o, h in fx_pile.full(O("Ellipse"))), fx_pile.full(O("Ellipse"))), lambda: ajoute("shadow"), rien, rien, rien, lambda: ok("ombre sous le dossier", K().get("ak_fond") is not None), shot("effets"),
    lambda: cd(c()["fx"]), rien, rien, rien, lambda: ok("fx du dossier : tout eteint", not any(on for *_q, on in fx.stack(K())), fx.stack(K())), lambda: cd(c()["fx"]), rien, rien, rien, lambda: ok("fx rallume", all(on for *_q, on in fx.stack(K()))))
# colonne cache : fil du solide vers le texte
def fil(de, a): return lambda: geste(lambda: (lambda x, y, y2: tire(x, y, 60, y2 - y))(ligne(de)[0] + c()["matte"] + T.px(8), ligne(de)[1], a()[1]))[1]()
pas(geste(fil("Solide", lambda: ligne("Texte"))), rien, rien, rien, lambda: ok("fil du cache", [mattes.target(q) for q in O("Solide").ak_mattes] == [O("Texte")] and not O("Texte").ak_visible, list(O("Solide").ak_mattes)), shot("cache"),
    lambda: cl(c()["matte"] + c()["mw"] - T.px(12), "Solide"), rien, rien, rien, lambda: ok("bascule inverse", O("Solide").ak_mattes[0].invert), lambda: cl(c()["matte"] + c()["mw"] - T.px(12), "Solide"), rien, rien, lambda: cl(c()["matte"] + c()["mw"] - T.px(28), "Solide"), rien, rien, rien, lambda: ok("bascule luminance", O("Solide").ak_mattes[0].mode == "LUMA"), lambda: cl(c()["matte"] + c()["mw"] - T.px(28), "Solide"), rien, rien,
    lambda: cl(c()["matte"] + T.px(50), "Solide"), rien, rien, rien, shot("cache_liste"), esc, rien, rien, lambda: ok("Echap ne change rien", len(O("Solide").ak_mattes) == 1),
    lambda: bpy.ops.nemo_kit.track_matte(do="ADD", layer="Solide", name="Dossier 1", folder=True), rien, rien, rien, lambda: ok("deux caches : deux lignes", lignes().count(skin.MT_ROW + "0") == 1 and lignes().count(skin.MT_ROW + "1") == 1, lignes()), lambda: ok("le dossier-cache s'eteint", C().ak_hide), shot("deux_caches"),
    lambda: cl(c()["parent"] + T.px(8), "Solide", skin.MT_ROW + "0"), rien, rien, rien, lambda: ok("croix : retire un cache", [mattes.target(q) for q in O("Solide").ak_mattes] == [C()] and O("Texte").ak_visible), lambda: bpy.ops.nemo_kit.track_matte(do="CLEAR", layer="Solide"), rien, rien, lambda: ok("plus de cache, dossier rallume", not C().ak_hide))
# barre : milieu et bords
X = lambda f: G("DOPESHEET_EDITOR", "WINDOW").x + T.x_of(G("DOPESHEET_EDITOR", "WINDOW"), f)
pas(geste(lambda: tire(X(60), ldos()[1], X(70) - X(60))), rien, rien, shot("barre"), lambda: ok("barre du dossier : tout suit", T.span_of(O("Rectangle"), S()) == (20, 50) and T.span_of(O("Ellipse"), S()) == (40, 100) and T.span_of(K(), S()) == (20, 100), (T.span_of(O("Rectangle"), S()), T.span_of(O("Ellipse"), S()))),
    geste(lambda: tire(X(101) - 2, ldos()[1], X(81) - X(101))), rien, rien, lambda: ok("bord du dossier : lui seul raccourcit", T.span_of(K(), S()) == (20, 80) and T.span_of(O("Ellipse"), S()) == (40, 100), T.span_of(K(), S())), lambda: S().frame_set(90), rien, lambda: ok("coupe : contenu invisible apres", O("Ellipse").hide_render), lambda: S().frame_set(45), rien, lambda: ok("visible avant", not O("Ellipse").hide_render))
# ouvrir seul
pas(lambda: choisir(), rien, lambda: double(ldos()[0] + T.px(tl_places.NAME + 20), ldos()[1]), rien, rien, rien, lambda: ok("double-clic : ouvert seul", S().ak_dans == "Dossier 1" and "Texte" not in lignes() and O("Texte").hide_render and not O("Ellipse").hide_render, (S().ak_dans, lignes())), shot("ouvert"),
    lambda: bpy.ops.nemo_kit.add_layer(kind="NULL") if False else ajoute_nul(), rien, rien, rien, rien, rien, lambda: ok("nouveau calque dans le dossier", "Nul" in C().objects, [o.name for o in C().objects]), lambda: bpy.ops.nemo_kit.folder(do="LEAVE"), rien, rien, lambda: ok("retour a la compo", not S().ak_dans and "Texte" in lignes() and not O("Texte").hide_render))
def ajoute_nul():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="NULL")
# clic dans la compo, dossier replié
def ecran_de(o):
    from bpy_extras.view3d_utils import location_3d_to_region_2d as L
    r = G("VIEW_3D", "WINDOW"); p = L(r, A("VIEW_3D").spaces.active.region_3d, o.matrix_world.translation); return r.x + p.x, r.y + p.y
def eteint(): 
    for n in ("Texte", "Solide"): O(n).ak_visible = False
    for i, *_ in fx.stack(K()): pass
    C().ak_ouvert = False; choisir(); S().frame_set(45)
pas(eteint, rien, rien, rien, lambda: clic(*ecran_de(O("Ellipse"))), rien, rien, rien, rien, lambda: ok("clic dans la compo : le dossier replie se prend entier", choisis() == {"Dossier 1"}, choisis()), shot("clic"),
    lambda: setattr(C(), "ak_ouvert", True), lambda: choisir(), rien, lambda: clic(*ecran_de(O("Ellipse"))), rien, rien, rien, rien, lambda: ok("deplie : le calque seul", choisis() == {"Ellipse"}, choisis()))
# timides
pas(lambda: bpy.ops.nemo_kit.switch(do="SHY"), lambda: bpy.ops.nemo_kit.switch(do="HIDE_SHY"), rien, rien, lambda: ok("timide : hors liste, a l'image", "Ellipse" not in lignes() and not O("Ellipse").hide_render, lignes()), shot("timide"), lambda: bpy.ops.nemo_kit.switch(do="HIDE_SHY"), rien, lambda: ok("remontre", "Ellipse" in lignes()))
# annuler, dupliquer
pas(lambda: choisir("Dossier 1"), rien, lambda: touche("D", oskey=True), rien, rien, rien, lambda: ok("Cmd+D copie le dossier entier", len([x for x in bpy.data.collections if x.name.startswith("Dossier 1")]) == 2 and len([o for o in S().objects if o.name.startswith("Ellipse")]) == 2, [x.name for x in bpy.data.collections]), shot("copie"),
    lambda: touche("BACK_SPACE"), rien, rien, lambda: ok("Suppr : la copie part en entier", len([o for o in S().objects if o.name.startswith("Ellipse")]) == 1, [o.name for o in S().objects]), lambda: touche("Z", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z la ramene", len([o for o in S().objects if o.name.startswith("Ellipse")]) == 2))
deroule(Q)
