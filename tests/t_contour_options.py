"""Contour : placement, onde, tremblé, dégradés ; effets réservés au fond ou au contour ; coins arrondis"""
import bpy, os, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_contour_effets.py")).read(); exec(src[:src.index("\ntry:") + 1])
from bl_ext.user_default.nemo_kit import fx_pile
def carre(**v): sc, o = neuf(); i = pose(o, "stroke", **{"couleur": (1, 0, 0, 1), "largeur": 60, **v}); return sc, o, i
def nb(p, c, t=.25): return int((np.abs(p - np.array(c)).max(-1) < t).sum())
def vise(o, i, n): o[f"fx{i}_vise"] = n; fx.rebuild(o)
def total(p): return int((p.max(-1) > .3).sum())
try:
    N = []
    for n in (1, 0, 2): sc, o, i = carre(place=n); N.append(total(vue(sc)))
    ok("intérieur < centre < extérieur", N[0] < N[1] < N[2], N); sc, o = neuf(); a = total(vue(sc)); ok("à l'intérieur, la forme garde sa taille", abs(N[0] - a) <= 8, (N[0], a))
    sc, o, i = carre(); a = nb(vue(sc), R); sc, o, i = carre(onde=100, ondel=60); b = nb(vue(sc), R); ok("onde : le trait s'affine par endroits", .3 * a < b < .85 * a, (a, b))
    sc, o, i = carre(trem=20); p = vue(sc); ok("tremblé : le trait bouge sans trou", .7 * a < nb(p, R) < 1.3 * a, (a, nb(p, R)))
    for g in (1, 2):
        sc, o, i = carre(grad=g, couleur2=(0, 1, 0, 1)); p = vue(sc); ok(f"dégradé {g} : du rouge au vert", nb(p, R, .35) > 12 and nb(p, V, .35) > 12, (nb(p, R, .35), nb(p, V, .35)))
    sc, o, i = carre(); f = pose(o, "fill", couleur=(0, 1, 0, 1)); vise(o, f, 1); p = vue(sc); ok("remplir le fond seul", nb(p, R) > 100 and nb(p, B) < 20 and nb(p, V) > 100, [nb(p, c) for c in (R, V, B)])
    vise(o, f, 2); p = vue(sc); ok("remplir le contour seul", nb(p, R) < 20 and nb(p, B) > 100 and nb(p, V) > 100, [nb(p, c) for c in (R, V, B)])
    sc, o, i = carre(largeur=10); base = vue(sc); t = pose(o, "twirl", angle=60, rayon=400); vise(o, t, 1); p = vue(sc); q = fx_pile.aim(o, t, "twirl"); vise(o, t, 2); w = vue(sc); vise(o, t, 0); z = vue(sc)
    d = lambda x, y: float(np.abs(x - y).sum()); ok("tordre fond, contour ou tout : trois images", min(d(p, base), d(w, base), d(z, base), d(p, w), d(p, z)) > 20 and q == 1, [round(d(*k)) for k in ((p, base), (w, base), (z, base), (p, w), (p, z))])
    fx.save(o, [s for s in fx.stack(o) if s[1] != "stroke"]); ok("sans contour, l'effet agit sur la forme", fx_pile.aim(o, t, "twirl") == 0 and d(vue(sc), base) > 20)
    fx.drop(o, t); ok("rien ne reste après suppression", f"fx{t}_vise" not in o)
    sc, o = neuf(); a = total(vue(sc)); o.ak_round = 180; b = total(vue(sc)); ok("coins arrondis", a > b > .7 * a and len(fx.stack(o)) == 1, (a, b)); o.ak_round = 0; ok("retour à angle vif", abs(total(vue(sc)) - a) < 6)
    bpy.ops.nemo_kit.add_layer(kind="TEXT"); x = C.object; pose(x, "stroke", place=2, grad=2, onde=30, trem=2); vue(sc); ok("sur un texte", True)
except Exception: traceback.print_exc(); ok("sans erreur", False)
