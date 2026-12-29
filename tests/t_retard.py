"""Au rendu, une opacité ou un effet tenus par un pilote montrent la valeur de leur image, même quand un autre pilote bouge le même calque"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
import time
from commun import *
from bl_ext.user_default.nemo_kit import retard, tl_vue
compo(1920, 1080); sc.frame_start, sc.frame_end = 1, 100; N = 60


def courbe(o, p, i, f):
    d = o.driver_add(p) if i is None else o.driver_add(p, i); d.driver.type, d.driver.expression = "SCRIPTED", "frame"
    while d.modifiers: d.modifiers.remove(d.modifiers[0])
    d.keyframe_points.add(101)
    for k, q in enumerate(d.keyframe_points): q.co = k, f(k); q.interpolation = "CONSTANT"
    d.update(); return d


L = []
for n in range(N):
    m = bpy.data.meshes.new(f"m{n}"); m.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)]); o = bpy.data.objects.new(f"c{n}", m); sc.collection.objects.link(o); o["ak_opacite"] = 100.0; L.append(o)
VAL = [courbe(o, '["ak_opacite"]', None, lambda k, n=n: 10 + (k * 7 + n) % 80) for n, o in enumerate(L)]
for o in L:
    for i in (0, 1): courbe(o, "delta_location", i, lambda k: k * .01)
a, b, c, d, e = L[:5]
for o, x, y in ((a, 20, 40), (b, 30, 30)): o.ak_duree, o.ak_entree, o.ak_sortie = True, x, y
c.ak_visible = False; d.hide_render = True; tl_vue.refresh_visibility(sc)
r = sc.render; r.engine = "BLENDER_WORKBENCH"; r.resolution_x, r.resolution_y, r.resolution_percentage = 32, 18, 100
r.image_settings.media_type, r.image_settings.file_format, r.filepath = "IMAGE", "JPEG", os.environ["AK_OUT"] + "/r_"
S = {}


def regarde(s, dg):
    if dg is None or dg.mode != "RENDER": return
    f = s.frame_current; S["images"] = S.get("images", 0) + 1; E = [o.evaluated_get(dg) for o in L]
    S["faux"] = S.get("faux", 0) + sum(abs(x["ak_opacite"] - v.evaluate(f)) > 1e-3 for x, v in zip(E, VAL) if not x.hide_render)
    S.setdefault("vus", {})[f] = tuple(not x.hide_render for x in E[:5])


def rend(secondes):
    S.clear(); t = time.time()
    while time.time() - t < secondes: bpy.ops.render.render(animation=True, scene=sc.name)
    return dict(S)


bpy.app.handlers.frame_change_post.append(regarde); etat = lambda: [(o.hide_render, o.hide_viewport, o.get(tl_vue.HID), len(o.animation_data.drivers)) for o in L]
sc.frame_set(25); av = etat(); A = rend(12); sc.frame_set(25)
ok("au rendu, chaque opacité est celle de son image", A["images"] >= 300 and A["faux"] == 0, (A["images"], A["faux"]))
V = A["vus"]; ok("un calque ne se rend que dans sa barre", all(V[f][0] == (20 <= f <= 40) and V[f][1] == (f == 30) for f in V), V)
ok("ce qui est caché le reste, le reste se voit", all(V[f][2:] == (False, False, True) for f in V), V[1])
ok("après le rendu, le projet est comme avant", etat() == av and not any(retard.MARK in o for o in L), [x for x in zip(av, etat()) if x[0] != x[1]][:3])
H = bpy.app.handlers.frame_change_post


def vue(tours):
    """Dans la vue : combien d'opacités ne sont pas celles de leur image"""
    n = 0
    for f in list(range(1, 101)) * tours:
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); n += sum(abs(o.evaluated_get(dg)["ak_opacite"] - v.evaluate(f)) > 1e-3 for o, v in zip(L, VAL))
    return n


H.remove(regarde); ok("dans la vue aussi, chaque opacité est celle de son image", (n := vue(6)) == 0, n); H.remove(retard._image); print("DANS LA VUE, SANS LA PARADE", vue(6)); H.append(retard._image); H.append(regarde); sc.frame_set(25)
hs = bpy.app.handlers.render_init; hs.remove(retard._avant); B = rend(12); print("SANS LA PARADE", B["images"], B["faux"]); ok("la visibilité est la même que sans la parade", B["vus"] == V)
hs.insert(0, retard._avant); retard.pose(); ok("posé deux fois, un seul pilote", (retard.pose(), sum(d.data_path == "hide_render" for d in e.animation_data.drivers))[1] == 1); p = os.environ["AK_OUT"] + "/retard.blend"
bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); bpy.ops.wm.open_mainfile(filepath=p); ok("enregistré pendant un rendu, le projet se rouvre propre", not any(retard.MARK in o or o.animation_data and any(d.data_path == "hide_render" for d in o.animation_data.drivers) for o in bpy.data.objects))
