"""Après l'export d'une compo, le cadre de sélection suit toujours les calques des autres compos.
On compare la vue, au pixel près, à celle d'un calque qu'on vient de choisir à la même image."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import comp_layer as cl, renders
C, D, Q = bpy.context, {}, []; pas = lambda *F: Q.extend(F); att = (rien,) * 3; N = "Rond"
def neuve(nom):
    with vue(): bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=2, comp_name=nom, color=(0, 0, 0))
    s = S(); s.render.resolution_percentage = 10; s.eevee.taa_render_samples = 1; return s
def cree():
    bpy.context.preferences.addons[renders.__package__].preferences.rendu_fond = False      # ici, le rendu dans ce Blender ; l'autre est dans t_rendu_fond_ecran
    C.preferences.view.render_display_type = "WINDOW"; D["a"] = neuve("Dedans")
    with vue(): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="ELLIPSE")
    o = C.object; o.name = N; o.scale = (.25, .25, 1)
    for f, x in ((1, -4), (30, 4)): o.location.x = x; o.keyframe_insert("location", frame=f)
    D["b"] = neuve("Dehors")
    with vue(): D["k"] = cl.place(C, D["a"])
def dans(k): return lambda: setattr(W(), "scene", D[k])
def exporte():
    S().frame_end = 5
    with vue(): bpy.ops.nemo_kit.export("EXEC_DEFAULT", filepath=OUT + "/film", kind="MP4", launch=True)
def pixels(n):
    shot(n)(); i = bpy.data.images.load(OUT + "/" + n + ".png", check_existing=False); w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i)
    g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, O(N).matrix_world.translation); x, y, r = g.x + round(q.x), g.y + round(q.y), round(T.px(60)); return a.reshape(h, w, 4)[y - r:y + r, x - r:x + r, :3]
def ecart(a, b): return int((np.abs(D[a] - D[b]).max(2) > .1).sum()) if D[a].shape == D[b].shape else -1
def choisit(*n): return lambda: T.pick(C, [O(q) for q in n])
def va(f):
    """D'un clic dans la règle du temps : frame_set ferait plus que ce geste"""
    def f_():
        r = G("DOPESHEET_EDITOR", "WINDOW"); clic(r.x + r.view2d.view_to_region(f, 0, clip=False)[0] + 1, r.y + r.height - T.px(8))
    return f_
def prend(k): return lambda: D.update({k: pixels(k)})
def ou():
    o = O(N); e = o.evaluated_get(C.evaluated_depsgraph_get()); print("DIAG", S().name, S().frame_current, "calque", round(o.location.x, 2), "sa place", round(o.matrix_world.translation.x, 2), "évaluée", round(e.matrix_world.translation.x, 2), "fenêtres", [w.scene.name for w in C.window_manager.windows], flush=True)
def cas(k, mot):
    pas(va(1), *att, choisit(N), *att, va(9), *att, va(20), *att, ou, prend(k), choisit(), *att, prend(k + "0"), choisit(N), *att, prend(k + "1"),
        lambda: ok(mot, 0 <= ecart(k, k + "1") < 12 and ecart(k + "0", k + "1") > 100, ("pixels d'écart, et ce que le cadre en fait", ecart(k, k + "1"), ecart(k + "0", k + "1"))))
def vignette():
    """Celle de l'autre compo se refait quand on ne touche à rien : ici, tout de suite. Elle garde l'ancienne place du calque"""
    from bl_ext.user_default.nemo_kit import projet_vignettes as V
    V._comp["want"].clear(); V._comp["want"].add("C:Dehors"); V._comp["stale"].add("C:Dehors"); V._comp["moved"] = 0; V._tick(); o = O(N); a, b = o.matrix_world.translation.x, o.evaluated_get(C.view_layer.depsgraph).matrix_world.translation.x
    ok("la vignette d'une autre compo laisse le calque à sa place", V._comp["ready"] == "C:Dehors" and abs(a - b) < 1e-4, (V._comp["ready"], a, b))
pas(cree, *att, dans("a"), *att, va(9), *att, vignette, *att); cas("avant", "avant l'export, le cadre suit")
uids = lambda: sorted(o.session_uid for o in bpy.data.objects)      # un calque recopié en change
pas(dans("b"), *att, lambda: D.update(uids=uids()), exporte, rien, quand(lambda: not renders._now, 2, 400), *att, lambda: ok("un export ne fait recopier aucun calque d'une compo à l'autre : ce serait dans le fil du rendu, et Blender tomberait", uids() == D["uids"], (D["uids"], uids())), lambda: ok("le film est écrit", os.path.exists(OUT + "/film.mp4")), dans("a"), *att); pas(lambda: ok("la fenêtre du rendu est là et suit la compo ouverte", [w.scene.name for w in C.window_manager.windows] == ["Dedans"] * 2, [w.scene.name for w in C.window_manager.windows])); cas("apres", "après l'export d'une autre compo, le cadre suit")
pas(dans("b"), *att, exporte, rien, quand(lambda: not renders._now, 2, 400), *att, lambda: ok("un deuxième export passe", [w.scene.name for w in C.window_manager.windows] == ["Dehors"] * 2 and len([f for f in os.listdir(OUT) if f.endswith(".mp4")]) == 2, os.listdir(OUT)))
deroule(Q, .18)
