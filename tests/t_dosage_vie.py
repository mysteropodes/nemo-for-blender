"""Un effet dosé dans la vie d'un projet : masque dessiné, dossier, copies, préréglage, compo posée, expression, script, fichier relu avec et sans l'extension"""
import os, sys, json; sys.path.insert(0, os.environ["R"] + "/tests")
os.environ["PARTIE"] = "aucune"; exec(open(os.environ["R"] + "/tests/t_dosage.py", encoding="utf-8").read().replace("os.path.dirname(__file__)", 'os.environ["R"] + "/tests"'))
from mathutils import Vector
from bl_ext.user_default.nemo_kit import caches, comp, comp_layer as cl, dossier, expr_commandes, exprs, folders, fx_clip, groupes_3d, layers, masques, mattes, pen, pen_points, precomp, presets, script_host
MOITIE = xx + .5 < W / 2                                # la moitié gauche de l'image
class R:
    def report(self, *a): pass
def trace(o, x0, y0, x1, y1):
    """Un masque rectangle, comme à la plume ; en pixels depuis le milieu, y vers le haut"""
    x = pen_points.new_layer(C, o); groupes_3d.attache(x, o); m = o.matrix_world.inverted()
    pen_points.write(x.data, [{"closed": True, "pts": [[(m @ Vector((*v, 0))) for v in [(a / 100, b / 100)] * 3] + [False] for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]}]); pen.cut(R(), C, o, x); mattes.settle(sc); return x
def loin(d=3): return np.abs(xx + .5 - W / 2) > d
def juge(nom, im, dedans, dehors, zone, tol=1.2):
    a, b = ecart(im[zone & loin()], dedans[zone & loin()]), ecart(im[~zone & loin()], dehors[~zone & loin()]); ok(nom, a < tol and b < tol, (round(a, 2), round(b, 2), "effet", round(ecart(dedans, dehors), 1)))


def dessine(quoi, sorte, **v):
    o = calque(quoi); nu = vu("nu"); i = fx.add(C, o, sorte); [regle_(o, i, sorte, k, w) for k, w in v.items()]; plein = vu("plein"); trace(o, -200, -200, 0, 200)
    ok(f"{quoi} · {sorte} : le masque découpe d'abord", ecart(vu("coupe")[~MOITIE & loin()], nu[~MOITIE & loin()]) > 5); pose.pose(o, i, sorte); q = pose.masques(o, sorte); ok(f"{quoi} · {sorte} : le masque est proposé", len(q) == 1); pose.zone(o, i, lu.DESSINEE, q[0]); C.view_layer.update()
    juge(f"{quoi} · {sorte} : l'effet dans le masque dessiné", vu("dessine"), plein, nu, MOITIE); q = pose.masques(o, sorte)[0]; q.nom = "Autre nom"; q.invert = True; mattes.settle(sc); C.view_layer.update()
    juge(f"{quoi} · {sorte} : masque renommé et inversé", vu("inverse"), plein, nu, ~MOITIE); return o, i, nu, plein
def regle_(o, i, sorte, k, v): fx.set_param(o, i, next(q for q in fx.FX[sorte][3] if q[0] == k), v)


o, i, nu, plein = dessine("forme", "tint")
# ---------- la copie d'un calque garde son masque à elle ; le masque supprimé rend l'effet entier
T_ = fx.T(); T_.pick(C, [o]); avant = set(bpy.data.objects); bpy.ops.nemo_kit.duplicate(); n = next(x for x in bpy.data.objects if x not in avant and "ak_fx" in x and "fx1_noir" in x)
q = lu.masque(n, i); ok("calque dupliqué : sa zone est son propre masque", q is not None and q.obj != lu.masque(o, i).obj, q and q.nom); o.hide_render = True; C.view_layer.update(); juge("calque dupliqué : même image", vu("double"), plein, nu, ~MOITIE)
masques.drop(n, caches.drawn(n)[0][0]); mattes.settle(sc); C.view_layer.update(); ok("masque supprimé : l'effet revient partout", ecart(vu("sans"), plein) < 1.2)
dessine("image", "blur", rayon=20); o, i, nu, plein = dessine("image", "mosaic")
# ---------- copier et coller l'effet, préréglage
o = calque("forme"); i = fx.add(C, o, "tint"); pose.pose(o, i, "tint"); pose.zone(o, i, lu.RECTANGLE); regle(o, i, "effet", 40); regle(o, i, "z_l", 77); o.keyframe_insert('["fx1_effet"]', frame=1); regle(o, i, "effet", 90); o.keyframe_insert('["fx1_effet"]', frame=20)
fx_clip.pick_fx(o, i); fx_clip.copy(C); d = fx_clip.held["L"][0]; A.add_layer(kind="ELLIPSE"); p = C.object; j, perdu = fx_clip.paste_fx(C, p, d, 1, 25.0); ok("coller : force, zone et clés", (p[f"fx{j}_z_l"], p[f"fx{j}_z_genre"]) == (77, 2) and len(fx.T().curves_for(p, f'["fx{j}_effet"]')) == 1 and not perdu, (perdu, dict(genre=p.get(f"fx{j}_z_genre"))))
r = json.loads(json.dumps(presets.read(o, "ANIM") if hasattr(presets, "read") else presets.capture(o, "ANIM"))); A.add_layer(kind="ELLIPSE"); p = C.object; perdu = presets.apply(C, p, r, 1); ok("préréglage : force, zone et clés", p.get("fx1_z_l") == 77 and p.get("fx1_z_genre") == 2 and len(fx.T().curves_for(p, '["fx1_effet"]')) == 1, perdu)
ok("la timeline montre ces réglages", {'["fx1_effet"]', '["fx1_z_doux"]'} <= set(fx_pile.paths(o))); fx.reset(o, i, "tint"); ok("réinitialiser enlève le dosage", not lu.on(o, i) and not fx.T().curves_for(o, '["fx1_effet"]'))
# ---------- une expression sur la force
o = calque("forme"); nu = vu("nu"); i = fx.add(C, o, "invert"); plein = vu("plein"); pose.pose(o, i, "invert"); e = expr_commandes.put(o, '["fx1_effet"]', "time < 1 ? 0 : 100"); a, b = vu("ex1", 1), vu("ex2", 40); ok("expression sur la force", not e and ecart(a, nu) < 1.2 and ecart(b, plein) < 1.2, (e, ecart(a, nu), ecart(b, plein)))


# ---------- un dossier : ses effets dosés passent sur ses calques, et son ombre
def dossier_(sorte, **v):
    o = calque("forme"); o.scale = (.5, .5, 1); C.view_layer.update(); c = folders.new(C, [o]); folders.settle(sc); C.view_layer.update(); k = precomp.ctl(c); nu = vu("nu"); i = fx.add(C, k, sorte); [regle_(k, i, sorte, a, b) for a, b in v.items()]; folders.settle(sc); C.view_layer.update(); plein = vu("plein")
    pose.pose(k, i, sorte); folders.settle(sc); regle(k, i, "effet", 40); m = vu("d40"); clair = (np.maximum(plein, nu)[..., :3] < .98).all(-1); e = ecart(m[clair], (nu * .6 + plein * .4)[clair]); ok(f"dossier · {sorte} : 40 % mêle les deux", ecart(nu, plein) > .5 and e < 1.2, (round(e, 2), "effet", round(ecart(nu, plein), 1)))
    pose.zone(k, i, lu.RECTANGLE); folders.settle(sc); [regle(k, i, a, b) for a, b in dict(effet=100, z_x=-100, z_y=0, z_l=200, z_h=300, z_doux=1).items()]; juge(f"dossier · {sorte} : zone sur la moitié gauche", vu("dz"), plein, nu, MOITIE); pose.retire(k, i); folders.settle(sc); C.view_layer.update(); ok(f"dossier · {sorte} : dosage enlevé", ecart(vu("dr"), plein) < 1.2)
dossier_("tint"); dossier_("shadow", distance=25); dossier_("wipe", fin=50)
# ---------- une compo posée porte l'effet dosé de son calque, et le sien
o = calque("forme"); nu = vu("nu"); i = fx.add(C, o, "invert"); plein = vu("plein"); fx.drop(o, i); fx.save(o, [])
B = bpy.data.scenes.new("Posée"); comp.setup(B, W, H, 25, 2, (0, 0, 0), "2D", 1); Asc = C.scene; C.window.scene = B; A.add_layer(kind="RECT", color=(.9, .3, .1)); o2 = C.object; o2.scale = (.65, .65, 1); i = fx.add(C, o2, "invert"); pose.pose(o2, i, "invert"); pose.zone(o2, i, lu.RECTANGLE)
[regle(o2, i, a, b) for a, b in dict(z_x=-150, z_y=0, z_l=300, z_h=900, z_doux=1).items()]; folders.settle(B); layers.sync_stack(B); C.window.scene = Asc; o.hide_render = True; k = cl.place(C, B); folders.settle(Asc); layers.sync_stack(Asc); cl.settle(Asc); C.view_layer.update(); juge("compo posée : la zone de l'effet du dedans", vu("posee"), plein, nu, MOITIE)
# ---------- script : les réglages se lisent et s'écrivent
o = calque("forme"); i = fx.add(C, o, "tint"); pose.pose(o, i, "tint"); pose.zone(o, i, lu.ELLIPSE); L = script_host.effects(o)[0][5]; ok("les scripts voient la force et la zone", {"effet", "z_l"} <= {q[0] for q in L}, [q[0] for q in L]); s = exprs.settings(o, i, "tint"); ok("les expressions aussi", any(q[0] == '["fx1_effet"]' for q in s))
# ---------- enregistré, relu, puis sans l'extension : même image
regle(o, i, "effet", 70); [regle(o, i, a, b) for a, b in dict(z_l=120, z_h=90, z_doux=20).items()]; o.keyframe_insert('["fx1_effet"]', frame=1); un = vu("un"); f = OUT + "/dosage.blend"; bpy.ops.wm.save_as_mainfile(filepath=f); bpy.ops.wm.open_mainfile(filepath=f); sc = bpy.context.scene; import commun; commun.sc = sc; ok("projet relu : même image", ecart(vu("deux"), un) < .6)
import addon_utils; addon_utils.disable("bl_ext.user_default.nemo_kit"); bpy.ops.wm.open_mainfile(filepath=f); sc = commun.sc = bpy.context.scene; ok("sans l'extension : même image", ecart(vu("trois"), un) < .6)
