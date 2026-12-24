"""Nos noms d'effets : anciens noms, noms anglais et noms des scripts compris partout ; recherche ; image inchangée"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import fx, fx_pile, finder, exprs, expr_commandes, script_host
C, A = bpy.context, bpy.ops.nemo_kit
compo(320, 180); EN = os.environ.get("AK_EN"); NOM = lambda k: fx.FX[k][0]
perdus = [k for k, v in fx.OLD.items() if script_host.find_fx(v) != k or script_host.find_fx(NOM(k)) != k]; ok("ancien et nouveau nom trouvent le meme effet", not perdus, perdus)
ok("noms des scripts", all(script_host.find_fx(n) == k for k, n in (("blur", "ADBE Gaussian Blur 2"), ("glow", "Glow"), ("shadow", "Drop Shadow"), ("rough", "ADBE Roughen Edges"), ("trim", "Trim Paths"), ("tile", "Motion Tile"))))
v = [v[0] for v in fx.FX.values()]; ok("aucun nom en double", len(set(v)) == len(v), [n for n in v if v.count(n) > 1])
L = [n for _k, n, _d in finder._ENUM]; ok("la recherche connait les noms d'After", all(any(a.lower() in x.lower() and "→" in x for x in L) for a in ("Gaussian Blur", "Trim Paths", "Roughen Edges", "Venetian Blinds", "Motion Tile")))
A.add_layer(kind="RECT", color=(1, 0, 0)); o = C.object; fx.add(C, o, "turb"); fx.add(C, o, "blur"); i = fx.stack(o)[-1][0]; o[fx.prop(i, "rayon")] = 42.0
if fx_pile.fits(o, "turb") if hasattr(fx, "fits") else True: ok("titre affiche", fx_pile.title(o, i, "blur") == NOM("blur"), fx_pile.title(o, i, "blur"))
for n in (NOM("blur"), fx.OLD["blur"], "Gaussian Blur", "Flou gaussien", "Flou", "Blur"):
    A.add_layer(kind="RECT", color=(0, 0, 1)); q = C.object; expr_commandes.put(q, "rotation_euler", f'thisComp.layer("{o.name}").effect("{n}")(1)'); C.view_layer.update(); ok(f"expression effect(« {n} »)", abs(q.rotation_euler.z * 57.29578 - 42) < .01 or abs(q.rotation_euler.z * 57.29578 + 42) < .01, round(q.rotation_euler.z * 57.29578, 2))
