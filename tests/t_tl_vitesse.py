"""Fluidité avec 200 calques animés : dessin, changement d'image, lecture, gestes. Chiffres en millisecondes. AK_CALQUES change le nombre."""
import os, sys, time; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import skin, tl_data, tl_vue
N = int(os.environ.get("AK_CALQUES", 200)); Q = []; pas = lambda *F: Q.extend(F); D = "DOPESHEET_EDITOR"; R = {}
def med(f, n=15):
    L = []
    for _ in range(n): t = time.perf_counter(); f(); L.append((time.perf_counter() - t) * 1000)
    return round(sorted(L)[n // 2], 2)
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="RECT"); a = bpy.context.object; c = a.users_collection[0]
        for i in range(N - 1):
            o = a.copy(); o.data = a.data.copy(); o.name = f"Calque {i:03d}"; c.objects.link(o)
        L = [o for o in S().objects if o.type == "CURVE" or o.type == "MESH"]
        for i, o in enumerate(L):
            T.give_span(o, S()); T.set_span(o, 1 + i % 60, 120 + i % 80)
            for f in (10 + i % 40, 50 + i % 40, 100 + i % 40): o.location.x = (f * 7 + i) % 5; o.keyframe_insert("location", frame=f)
        T.pick(bpy.context, []); S().frame_end = 250
    R["L"] = L
def ctx(r): return bpy.context.temp_override(window=W(), area=A(D), region=G(D, r))
def dessine(nom, r, f, borne):
    with ctx(r):
        import gpu
        m = med(f); vite(f"{N} calques : {nom}", m < borne, f"{m} ms")
def mesure(etat):
    dessine(f"disposition des lignes, {etat}", "WINDOW", lambda: T.rows(bpy.context, G(D, "WINDOW")), 8)
    from types import SimpleNamespace as NS
    from bl_ext.user_default.nemo_kit import liste_survol
    dessine(f"survol de la liste, {etat}", "CHANNELS", lambda: liste_survol.look(bpy.context, NS(mouse_region_x=T.px(130), mouse_region_y=G(D, "CHANNELS").height // 2)), 6)
    dessine(f"dessin des barres, {etat}", "WINDOW", skin.draw_bars, 16); dessine(f"dessin de la liste, {etat}", "CHANNELS", skin.draw_list, 16)
def images():
    k = [20]
    def un(): k[0] += 1; S().frame_set(k[0])
    a = med(un, 40); h = list(bpy.app.handlers.frame_change_pre); bpy.app.handlers.frame_change_pre[:] = [f for f in h if f is not tl_vue._frame]; k[0] = 20; b = med(un, 40); bpy.app.handlers.frame_change_pre[:] = h
    v = med(lambda: tl_vue._frame(S()), 20); vite(f"{N} calques : visibilité et opacité, par image", v < 4, f"{v} ms (image entière {a} ms, sans la timeline {b} ms)")
def enregistre():
    from bl_ext.user_default.nemo_kit import tl_natif
    a = med(lambda: tl_natif._before(), 1); n = sum(len(o.animation_data.drivers) for o in R["L"] if o.animation_data); b = med(lambda: tl_natif._after(), 1); p = os.environ["AK_OUT"] + "/vitesse.blend"
    c = med(lambda: bpy.ops.wm.save_as_mainfile(filepath=p, copy=True), 5); h = [(k, f) for k, f in tl_natif.HOOKS]
    for k, f in h: getattr(bpy.app.handlers, k).remove(f)
    d = med(lambda: bpy.ops.wm.save_as_mainfile(filepath=p, copy=True), 5)
    for k, f in h: getattr(bpy.app.handlers, k).append(f)
    vite(f"{N} calques : enregistrer", c - d < 400, f"{c} ms, {d} ms sans les pilotes natifs ({n} pilotes, posés en {a} ms, retirés en {b} ms)")
    bpy.ops.wm.save_as_mainfile(filepath=p); ok("enregistré : le projet n'est pas marqué modifié", not bpy.data.is_dirty); ok("aucun pilote ne reste", not any(tl_natif.MARK in o or o.animation_data and len(o.animation_data.drivers) for o in R["L"]))
def ouvre():
    for o in R["L"]: T.show(o, ["location"])
    T.redraw()
def joue():
    S().frame_set(1); R["f"] = []; f = lambda s, *a: R["f"].append(time.perf_counter()); R["h"] = f; bpy.app.handlers.frame_change_post.append(f)
    with bpy.context.temp_override(window=W(), area=A(D), region=G(D, "WINDOW")): bpy.ops.screen.animation_play()
def stop():
    bpy.app.handlers.frame_change_post.remove(R["h"])
    with bpy.context.temp_override(window=W(), area=A(D), region=G(D, "WINDOW")): bpy.ops.screen.animation_cancel(restore_frame=False)
    F = R["f"]; i = (len(F) - 1) / (F[-1] - F[0]) if len(F) > 2 else 0; c = S().render.fps / S().render.fps_base; vite(f"{N} calques : lecture", i > c * .9, f"{i:.1f} images par seconde pour {c:g} demandées")
def geste_():
    from bl_ext.user_default.nemo_kit import gestures
    with ctx("WINDOW"):
        T.pick(bpy.context, R["L"]); C = list(T.all_curves(R["L"]))
        for f in C:
            for k in f.keyframe_points: k.select_control_point = True
        m = med(lambda: T.move_keys(R["L"], 1), 7); K = sum(len(f.keyframe_points) for f in C); ok("il y a bien des clés à décaler", K >= 9 * N, f"{K} clés"); vite(f"{N} calques : décaler toutes leurs clés d'une image", m < 60, f"{m} ms, {K} clés")
        m = med(lambda: [T.move_span(o, 1, True) for o in R["L"]], 7); vite(f"{N} calques : déplacer toutes les barres", m < 60, f"{m} ms")
pas(cree, rien, rien, lambda: mesure("repliés"), images, enregistre, joue, *[rien] * 30, stop, ouvre, rien, lambda: mesure("dépliés"), shot("deplies"), joue, *[rien] * 30, stop, geste_, rien, lambda: mesure("tous choisis"), shot("choisis"))
deroule(Q)
