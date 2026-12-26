"""Nuls sur les points d'un tracé : qui tirent, qui suivent, sur les points choisis ; nul le long du tracé ; relu et rendu sans le kit"""
import sys, os, bpy, math, subprocess; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import units, exprs, fx_pile, lignes_prises, nul_suit, nuls_points as N, nuls_points_ui as U, pen, pen_points, rig, rig_prise, trace
from mathutils import Vector
S, O, C = bpy.context.scene, bpy.ops.nemo_kit, bpy.context
OUTIL = [None]; U.current = lambda _c: OUTIL[0]         # sans fenêtre, pas d'outil en main : on dit lequel
def neuf(x=0, y=0, e=.5):
    O.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, 1, 1)); o = C.object; o.scale = (e, e, 1); o.location = (x, y, 0); C.view_layer.update(); return o
def choisir(*L):
    for o in S.objects: o.select_set(o in L)
    C.view_layer.objects.active = L[0]
def lieu(o): d = C.evaluated_depsgraph_get(); d.update(); return o.evaluated_get(d).matrix_world.translation.copy()
def point(o, k): d = C.evaluated_depsgraph_get(); d.update(); s, i = N.spots(o)[k]; return o.evaluated_get(d).matrix_world @ o.data.splines[s].bezier_points[i].co
def sur(o, n, k): return (lieu(n) - point(o, k)).xy.length < 1e-3
def nuls(): return sorted(C.selected_objects, key=lambda o: o.name)

# tirer : les points choisis seulement
compo(800, 600); o = neuf(); OUTIL[0] = "POINTS"; q = lignes_prises.lines(o, 1)[0]; lignes_prises.choose(C, o, q); lignes_prises.sel["pts"] = {1, 2}; O.nuls(how="DRIVE"); L = nuls()
ok("deux points choisis : deux nuls, posés dessus", [n.name for n in L] == [f"{o.name} · point 2", f"{o.name} · point 3"] and sur(o, L[0], 1) and sur(o, L[1], 2), [n.name for n in L])
avant = [p[0].copy() for p in pen_points.shown(o)[0]["pts"]]; L[0].location.x += 1; C.view_layer.update(); apres = [p[0] for p in pen_points.shown(o)[0]["pts"]]; d = [(b - a).length for a, b in zip(avant, apres)]
ok("bouger un nul bouge son point, et lui seul", d[1] > .5 and max(d[0], d[2], d[3]) < 1e-5, d)
choisir(o); O.nuls(how="DRIVE", all=True); ok("tout le tracé : seulement les points encore libres", len(C.selected_objects) == 2 and N.held(o) == {0, 1, 2, 3}, N.held(o))
choisir(o); ok("plus rien à poser : refusé", O.nuls(how="DRIVE", all=True) == {"CANCELLED"} and O.point_nulls() == {"CANCELLED"})
choisir(o); O.unhook(); ok("détaché : le tracé garde sa forme", not N.held(o) and all((a - p.co).length < 1e-5 for a, p in zip(apres, o.data.splines[0].bezier_points)))

# suivre
compo(800, 600); g = neuf(); o = neuf(1, .5); o.parent = g; g.scale = (-1, 1.5, 1); o.rotation_euler.z = .4; choisir(o); O.nuls(how="FOLLOW", all=True); L = nuls()
ok("quatre nuls suivent, même en miroir et penché", len(L) == 4 and all(sur(o, n, k) for k, n in enumerate(L)), [(lieu(n) - point(o, k)).length for k, n in enumerate(L)])
ok("aucune échelle ni rotation prise à la forme", all((n.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.to_scale() - Vector((1, 1, 1))).length < 1e-6 for n in L))
o.location = (2, 1, 0); g.rotation_euler.z = 1; ok("ils suivent le calque et son parent", all(sur(o, n, k) for k, n in enumerate(L)))
o.data.splines[0].bezier_points[2].co.x += .7; o.data.update_tag(); ok("ils suivent un point retouché à la plume", all(sur(o, n, k) for k, n in enumerate(L)))
L[0].location = (.3, 0, 0); ok("leur position s'ajoute", abs((lieu(L[0]) - point(o, 0)).x - .3) < 1e-4); L[0].location = (0, 0, 0)
D = [f.driver for n in L for f in n.animation_data.drivers]; ok("pilotes simples, sans Python", D and all(d.is_simple_expression and d.is_valid for d in D))
compo(800, 600); o = neuf(); S.frame_set(1); trace.key(o, 1); S.frame_set(11); o.data.splines[0].bezier_points[1].co.y += 2; o.data.update_tag(); trace.key(o, 11); choisir(o)
ok("tracé animé : contrôler est refusé", O.nuls(how="DRIVE", all=True) == {"CANCELLED"}); O.nuls(how="FOLLOW", all=True); n = nuls()[1]; r = []
for f in (1, 6, 11): S.frame_set(f); r.append((sur(o, n, 1), round(lieu(n).y, 3)))
ok("ils suivent les clés de Tracé", all(a for a, _ in r) and r[0][1] != r[1][1] != r[2][1], r)
S.frame_set(1); y = exprs.matrix(n, 6).translation.y; ok("une expression lit la bonne place", abs(y - r[1][1]) < 1e-3, (y, r[1][1]))

# Shapper
compo(800, 600); o = neuf(); [rig.add_pin(C, o, x, 0) for x in (-.8, 0, .8)]; rig.build(o); choisir(o); OUTIL[0] = "SHAPPER"; rig_prise.state["vert"] = o.name, 2
ok("forme pliée par Shapper : contrôler est refusé", O.nuls(how="DRIVE") == {"CANCELLED"}); O.nuls(how="TURN"); n = C.object; a = lieu(n); rig.pins(o)[2].location.y += 1; ok("le nul de Shapper suit le point choisi", len(C.selected_objects) == 1 and n.type == "EMPTY" and (lieu(n) - a).length > .05, (lieu(n) - a).length)

# plume : un seul point
compo(800, 600); o = neuf(); OUTIL[0] = "PEN"; pen.sel.update(o=o.name, s=0, i=3); O.nuls(how="FOLLOW"); ok("la plume : le point choisi", len(nuls()) == 1 and sur(o, nuls()[0], 3))

# le long du tracé
compo(800, 600); o = neuf(); OUTIL[0] = "SELECT"; choisir(o); O.nul_trace(); n = C.object; i = next(i for i, k, _ in fx_pile.stack(n) if k == "follow"); p = fx_pile.path(i, "pos"); n[p[2:-2]] = 0.0; n.update_tag()
ok("à 0, sur le premier point", sur(o, n, 0), (lieu(n), point(o, 0))); n[p[2:-2]] = 25.0; n.update_tag(); ok("à 25, un quart plus loin", sur(o, n, 1), (lieu(n), point(o, 1)))
n[p[2:-2]] = 0.0; n.keyframe_insert(p, frame=1); n[p[2:-2]] = 50.0; n.keyframe_insert(p, frame=11); S.frame_set(11); ok("sa Position s'anime", sur(o, n, 2), (lieu(n), point(o, 2)))

# un fichier relu sans le kit
compo(480, 270); o = neuf(-1.2, 0, .3); choisir(o); O.nuls(how="DRIVE", all=True); L = nuls(); L[0].keyframe_insert("location", frame=1); L[0].location.x += .8; L[0].keyframe_insert("location", frame=11)
choisir(o); o.keyframe_insert("rotation_euler", frame=1); o.rotation_euler.z = 1; o.keyframe_insert("rotation_euler", frame=11); r = neuf(1.2, 0, .3); choisir(r); O.nuls(how="FOLLOW", all=True); n = nuls()[0]; r.keyframe_insert("location", frame=1); r.location.y = .6; r.keyframe_insert("location", frame=11)
b = neuf(0, 0, .1); b.parent = n; choisir(r); O.nul_trace(); t = C.object; i = fx_pile.stack(t)[0][0]; p = fx_pile.path(i, "pos"); t[p[2:-2]] = 0.0; t.keyframe_insert(p, frame=1); t[p[2:-2]] = 60.0; t.keyframe_insert(p, frame=11)
c = neuf(0, 0, .08); c.parent = t; F = OUT + "/nuls.blend"; rendu("nuls_kit", 8); G = {x.name: tuple(lieu(x)) for x in (n, b, t, c, *L)}; bpy.ops.wm.save_as_mainfile(filepath=F)
code = f"""import bpy
bpy.ops.wm.open_mainfile(filepath={F!r}, use_scripts=False); s = bpy.data.scenes[{S.name!r}]; assert not hasattr(s, 'ak_compo')
s.frame_set(8); G = {G!r}; print('ECART', max((bpy.data.objects[k].matrix_world.translation - __import__('mathutils').Vector(v)).length for k, v in G.items()))
s.render.filepath = {OUT + '/nuls_nu.png'!r}; bpy.ops.render.render(write_still=True, scene=s.name)"""
E = {k: v for k, v in os.environ.items() if not k.startswith("BLENDER_USER")}; E["BLENDER_USER_RESOURCES"] = OUT + "/vide"
cmd = [bpy.app.binary_path, "--background", "--factory-startup", "--python-expr", code] if bpy.app.binary_path else [sys.executable, "-c", code]
s = subprocess.run(cmd, capture_output=True, text=True, env=E); e = [l for l in s.stdout.splitlines() if l.startswith("ECART")]
ok("sans le kit, les nuls sont à la même place", bool(e) and float(e[0][6:]) < 1e-4, e or s.stderr[-400:])
def lu(n): i = bpy.data.images.load(f"{OUT}/{n}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"; return list(i.pixels)
a, b = lu("nuls_kit"), lu("nuls_nu"); ok("et l'image rendue est la même", len(a) == len(b) and max(abs(x - y) for x, y in zip(a, b)) < 2 / 255 and max(a[::4]) > .5, max(abs(x - y) for x, y in zip(a, b)))
