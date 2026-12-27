"""Ranger les effets en les tirant par leur titre, dans Options d'effet : au-dessus, au-dessous, annuler, plusieurs à la fois ; et le titre reste un bouton. Les captures se regardent"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy, time
from bl_ext.user_default.nemo_kit import fx_cartes as K, fx_clip, fx_ordre, fx_pile, fx_tire as D, panes, tl_data
o = lambda: O("Rectangle"); ordre = lambda: [q[1] for q in fx_pile.stack(o())]; num = lambda k: next(q[0] for q in fx_pile.stack(o()) if q[1] == k)
DEP = ["glow", "tint", "twirl", "shadow", "stroke"]
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="RECT")
        for k in DEP: bpy.ops.nemo_kit.fx_add(kind=k)
    panes.show(bpy.context, "Effets", "L"); bpy.ops.ed.undo_push(message="départ")
def replie(): tl_data.plie(o(), [f"V{i}" for i in range(1, 6)], True); pan().tag_redraw()
def pan(): return next(r for a in W().screen.areas if panes.side_of(a) == "L" for r in a.regions if r.type == "UI")
def entre():
    """La souris arrive dans le volet, puis s'y promène : la place des cartes se lit au dessin suivant"""
    r = pan(); return [lambda: ev(r.x + r.width // 2, r.y + r.height // 2), rien, lambda: ev(r.x + r.width // 2 + 3, r.y + r.height // 2), rien, lambda: ok("les poignées se lisent dans l'image", D._vu["neuf"] and bool(D._vu["cartes"]), D._vu)]
def ou(k, dy=0): r = pan(); x, y = D._vu["cartes"][num(k)]; return r.x + x, r.y + y + dy * bpy.context.preferences.system.ui_scale
def tirer(k, sur, dy, photo_=None, fin="LEFTMOUSE", nom=70):
    """Prend l'effet k par son nom, le lâche à dy points du titre de « sur »"""
    def f():
        u = bpy.context.preferences.system.ui_scale; r = pan(); y0 = ou(k)[1]; x0 = r.x + nom * u; x1, y1 = x0 + 20, ou(sur, dy)[1]
        return [lambda: ev(x0 - 2, y0), rien, lambda: ev(x0, y0), rien, lambda: ev(x0, y0, "LEFTMOUSE", "PRESS"), *[(lambda q=q: ev(x0 + (x1 - x0) * q / 5, y0 + (y1 - y0) * q / 5)) for q in range(1, 6)], rien, rien,
                *([shot(photo_)] if photo_ else []), (lambda: ev(x1, y1, "LEFTMOUSE", "RELEASE")) if fin == "LEFTMOUSE" else (lambda: ev(x1, y1, "ESC", "PRESS")), *([lambda: ev(x1, y1, "LEFTMOUSE", "RELEASE")] if fin == "ESC" else []), rien, rien]
    return geste(f)
def maj(v): return lambda: ev(5, 5, "LEFT_SHIFT", v, **({"shift": True} if v == "PRESS" else {}))
E = []
def mesure():
    """Le temps de lire les poignées, à chaque dessin du volet sous la souris"""
    f, L = D.fx_poignee.lire, []
    def g(*k): t = time.perf_counter(); q = f(*k); L.append(time.perf_counter() - t); return q
    D.fx_poignee.lire = g; r = pan(); return [*[lambda: (ev(r.x + 90, r.y + 60), r.tag_redraw()), lambda: (ev(r.x + 92, r.y + 60), r.tag_redraw())] * 4, lambda: setattr(D.fx_poignee, "lire", f), lambda: vite("lire les poignées : moins de 5 ms", L and sorted(L)[len(L) // 2] < .005, [round(x * 1000, 1) for x in L])]
def defile(k):
    """Prend l'effet du haut, attend au bord bas du volet que la dernière carte se voie, lâche tout en bas"""
    u = bpy.context.preferences.system.ui_scale; r = pan(); x, y, n = r.x + 70 * u, ou(k)[1], [0]
    def bas(): return (ev(x + 9 + n[0] % 2, r.y + 8), n.__setitem__(0, n[0] + 1), None if n[0] > 40 or D._tire["avant"] == 0 else ATTENDS)[2]
    return [lambda: ev(x - 2, y), rien, lambda: ev(x, y), rien, lambda: ev(x, y, "LEFTMOUSE", "PRESS"), lambda: ev(x + 4, y - 30), lambda: ev(x + 8, y - 90), bas, shot("defile"), lambda: ev(x + 9, r.y + 8, "LEFTMOUSE", "RELEASE"), rien, rien]
def clique(k, **m):
    def f():
        r = pan(); x, y = r.x + 70 * bpy.context.preferences.system.ui_scale, ou(k)[1]
        return [lambda: ev(x - 2, y, **m), rien, lambda: ev(x, y, **m), rien, lambda: ev(x, y, "LEFTMOUSE", "PRESS", **m), lambda: ev(x, y, "LEFTMOUSE", "RELEASE", **m), rien, lambda: ev(x + 1, y, **m), rien]
    return geste(f)
def vaut(n, *L): return lambda: ok(n, ordre() == list(L), ordre())
def annule(): bpy.ops.ed.undo()
def calcul():
    st = [[1, "a", True], [2, "b", True], [3, "c", True], [4, "d", True]]; P = lambda *k: [q[0] for q in fx_ordre.place(st, *k)]
    ok("avant, à la fin, à sa place", (P([4], 1), P([1], 0), P([2], 3), P([2], 2)) == ([4, 1, 2, 3], [2, 3, 4, 1], [1, 2, 3, 4], [1, 2, 3, 4]), (P([4], 1), P([1], 0), P([2], 3), P([2], 2)))
    ok("plusieurs à la fois gardent leur ordre", (P([3, 1], 0), P([2, 4], 1), P([1, 2], 1)) == ([2, 4, 1, 3], [2, 4, 1, 3], [1, 2, 3, 4]), (P([3, 1], 0), P([2, 4], 1), P([1, 2], 1)))
deroule([calcul, esc, cree, *[rien] * 8, geste(entre), shot("cartes"), replie, *[rien] * 4, geste(entre), shot("repliees"),
    tirer("shadow", "glow", 10, "pendant"), vaut("le quatrième passe en tête", "shadow", "glow", "tint", "twirl", "stroke"), shot("apres"), annule, *[rien] * 4, vaut("annulé d'un coup", *DEP), replie, *[rien] * 4,
    geste(entre), tirer("glow", "stroke", -14, "en_bas"), vaut("le premier passe tout en bas", "tint", "twirl", "shadow", "stroke", "glow"),
    geste(entre), tirer("glow", "tint", 10, fin="ESC"), vaut("Échap : rien ne bouge", "tint", "twirl", "shadow", "stroke", "glow"), lambda: ok("le geste est fini", not D.AK_OT_fx_tire.ici or not D._tire["region"], D._tire),
    geste(entre), clique("twirl"), lambda: ok("un clic choisit l'effet", [q[3] for q in fx_clip.picked] == ["twirl"], fx_clip.picked), vaut("sans rien ranger", "tint", "twirl", "shadow", "stroke", "glow"),
    geste(entre), maj("PRESS"), clique("stroke", shift=True), lambda: ok("Maj+clic en choisit deux", [q[3] for q in fx_clip.picked] == ["twirl", "stroke"], fx_clip.picked), maj("RELEASE"),
    geste(entre), tirer("stroke", "tint", 10, "deux"), vaut("les deux partent ensemble", "twirl", "stroke", "tint", "shadow", "glow"),
    # cartes ouvertes : elles dépassent du volet, il défile sous la main ; puis une grande interface
    fx_clip.clear, lambda: tl_data.plie(o(), [f"V{i}" for i in range(1, 6)], False), *[rien] * 4, geste(entre), geste(lambda: defile("twirl")), lambda: ok("le volet défile : le premier va tout en bas", ordre()[-1] == "twirl", ordre()),
    lambda: setattr(bpy.context.preferences.view, "ui_scale", 1.5), geste(mesure), replie, *[rien] * 8, geste(entre), lambda: ok("cinq poignées avec une grande interface", len(D._vu["cartes"]) == 5, D._vu["cartes"]), lambda: E.append(ordre()), geste(lambda: [tirer(E[0][3], E[0][0], 10, "grand")]), lambda: ok("et le geste y va au bon endroit", ordre() == [E[0][3], *E[0][:3], E[0][4]], ordre()),
    lambda: setattr(bpy.context.preferences.view, "ui_scale", 1.0), *[rien] * 4])
