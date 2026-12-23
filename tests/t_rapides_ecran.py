"""À la souris et au clavier : choisir un effet dans la timeline et dans le volet Effets, Cmd+C, Cmd+V ; panneau Aligner. Captures"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx, fx_clip, panes, press, skin, tl_places
P = {}
def lay(kind, nom, x, y=0):
    with vue(): bpy.ops.nemo_kit.add_layer(kind=kind, color=(1, .5, .1))
    o = bpy.context.object; o.name = nom; o.location.x, o.location.y, o.scale = x, y, (.3, .3, 1); return o
def prep():
    for n, x, y in (("A", -4, 1), ("B", 0, -1), ("C", 3, 2)): lay("RECT", n, x, y)
    a = O("A"); i = fx.add(bpy.context, a, "blur"); a[fx.prop(i, "rayon")] = 25.0; a.keyframe_insert(fx.path(i, "rayon"), frame=1); fx.add(bpy.context, a, "shadow"); T.show(a, [fx.path(1, "rayon"), fx.path(2, "distance"), "location"]); T.pick(bpy.context, [a]); panes.show_controls(bpy.context)
def nomfx(n, o="A"): return lambda: (lambda q: clic(q[0] + T.px(tl_places.WATCH + 10), q[1]))(ligne(o, skin.FX_ROW + str(n)))
def survol(): r = G("DOPESHEET_EDITOR", "CHANNELS"); ev(r.x + r.width // 2, r.y + 60)
def tl(k, **m): return lambda: (lambda r: clic(r.x + r.width // 2, r.y + 60, k, **m))(G("DOPESHEET_EDITOR", "CHANNELS"))
def calque(n, **m): return lambda: col(n, tl_places.NAME + 10, **m)
def volet(): return next(a for a in W().screen.areas if a.type == "NLA_EDITOR" and panes.side_of(a) == "L")
def titre():
    """Le nom du premier effet dans le volet : on le cherche en glissant la souris, sans rien écrire"""
    r = next(x for x in volet().regions if x.type == "UI"); return r.x + 90, r.y + r.height - P.get("y", 62)
def modal(): return any("fx_pick" in m.bl_idname or "fx_pick" in m.bl_idname.lower() for m in W().modal_operators)
def dedans(k, **m):
    def f():
        if not modal(): return ok("volet Effets : le choix tient le clavier", False, "touche non envoyée")
        x, y = titre(); ev(x, y, k, "PRESS", **m); ev(x, y, k, "RELEASE", **m)
    return f
def cherche():
    out = []
    for y in range(40, 130, 9): out += [lambda y=y: None if modal() else (P.update(y=y), clic(*titre())), rien]
    return out
pile = lambda n: [k for _i, k, _o in fx.stack(O(n))]
deroule([esc, prep, rien, rien, nomfx(1), rien, rien, lambda: ok("timeline : l'effet est choisi", fx_clip.picked == [("FX", "A", 1, "blur")], fx_clip.picked), shot("effet_choisi"), tl("C", oskey=True), lambda: ev(300, 300), rien, lambda: ok("Cmd+C sur l'effet", press._held["what"] == "CLIP", press._held),
 calque("B"), rien, calque("C", oskey=True), rien, rien, tl("V", oskey=True), rien, rien, lambda: ok("Cmd+V sur deux calques", pile("B") == ["blur"] == pile("C"), (pile("B"), pile("C"), [o.name for o in bpy.context.selected_objects])), lambda: ok("avec sa cle", len(T.curves_for(O("B"), fx.path(1, "rayon"))) == 1),
 calque("A"), rien, rien, geste(cherche), lambda: ok("volet Effets : clic sur le nom", modal() and len(fx_clip.picked) == 1, (fx_clip.picked, P)), shot("volet"), dedans("C", oskey=True), rien, lambda: P.update(l=fx_clip.held.get("L", [{}])[0].get("kind")), survol, rien, rien, lambda: ok("la souris sortie, le clavier est rendu", not modal()),
 calque("B"), rien, tl("V", oskey=True), rien, rien, lambda: ok("copie depuis le volet, colle dans la timeline", len(pile("B")) == 2 and pile("B")[1] == P["l"], (pile("B"), P)),
 lambda: T.show(O("C"), []), rien, rien, lambda: col("A", tl_places.PROP + 6, "location"), rien, lambda: T.show(O("C"), [fx.path(1, "rayon")]), rien,      # repliée : à une autre échelle, la ligne de A tombait sous le bas de la timeline
 lambda: ok("nom d'une propriete : choisie", fx_clip.picked == [("PROP", "A", "location", None)], fx_clip.picked), tl("C", oskey=True), lambda: ev(300, 300), rien, calque("C"), rien, tl("V", oskey=True), rien, rien, lambda: ok("position collee", abs(O("C").location.x + 4) < 1e-4, O("C").location.x),
 calque("B"), rien, nomfx(1, "B"), rien, tl("DEL"), rien, rien, lambda: ok("Suppr enleve l'effet, pas le calque", "B" in S().objects and len(pile("B")) == 1, pile("B") if "B" in S().objects else ""),
 nomfx(1, "C"), rien, lambda: P.update(c=list(fx_clip.picked)), lambda: (lambda r: clic(r.x + r.width // 2, r.y + 60))(G("VIEW_3D", "WINDOW")), rien, lambda: ok("un clic dans la compo oublie l'effet", len(P["c"]) == 1 and not fx_clip.picked, (P["c"], fx_clip.picked)),
 lambda: [o.select_set(True) for n in "ABC" for o in [O(n)]], rien, shot("aligner"), rien], .14)
