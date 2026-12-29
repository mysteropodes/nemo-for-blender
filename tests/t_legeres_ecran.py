"""Versions légères : fabriquées à côté, montrées dans la vue, jamais dans le projet enregistré ni dans l'export"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
import glob, subprocess, time
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import footage, fx, legeres, legeres_ui as U, projet_lu
from bl_ext.user_default.nemo_kit.fx_noeuds import image_node
OUT = os.environ["AK_OUT"]; W, H, N = 2048, 1024, 12; compo(960, 540); sc.frame_start, sc.frame_end = 1, N


def video(p, mode="RGB", codec="H264"):
    """Une vidéo trop large, faite ici : un dégradé et une barre qui avance"""
    s = bpy.data.scenes.new("fab"); s.sequence_editor_create(); im = bpy.data.images.new("m", W, H, alpha=True); y, x = np.mgrid[0:H, 0:W]
    for f in range(N):
        a = np.stack([x / W, y / H, np.full_like(x, .3, float), np.ones_like(x, float)], -1); a[:, 100 + f * 150:200 + f * 150] = (1, 1, 1, 1)
        if mode == "RGBA": a[:H // 2] = 0
        im.pixels.foreach_set(a.astype(np.float32).ravel()); q = f"{OUT}/v_{f:02}.png"; im.filepath_raw, im.file_format = q, "PNG"; im.save(); s.sequence_editor.strips.new_image(f"i{f}", q, 1, f + 1)
    r = s.render; r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = W, H, 100, 25; s.frame_start, s.frame_end = 1, N; s.view_settings.view_transform = "Standard"
    r.image_settings.media_type, r.image_settings.file_format = "VIDEO", "FFMPEG"; r.ffmpeg.format, r.ffmpeg.codec, r.ffmpeg.constant_rate_factor = "QUICKTIME", codec, "HIGH"
    r.image_settings.color_mode = mode; r.film_transparent = mode == "RGBA"
    r.filepath, r.use_file_extension = p, False; bpy.ops.render.render(animation=True, scene=s.name); bpy.data.scenes.remove(s); return p


def points(i, f):
    """L'image f, ramenée à 64 × 32"""
    i.gl_load(frame=f); w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); a = a.reshape(h, w, 4); kx, ky = w // 64, h // 32
    return a[:ky * 32, :kx * 64].reshape(32, ky, 64, kx, 4).mean((1, 3))


def attend():
    """La fabrication avance par minuterie : on la laisse finir"""
    while U.FILE: U._tic(); time.sleep(.1)


def valeurs(o):
    nt = o.material_slots[0].material.node_tree
    return sorted((n.bl_idname, s.name, str(s.default_value if isinstance(s.default_value, (str, bool)) else np.round(np.ravel(s.default_value).astype(float), 6))) for n in nt.nodes for s in n.inputs if hasattr(s, "default_value") and not isinstance(s.default_value, bpy.types.ID) and s.default_value is not None)


def effets(o, i):
    """Un effet posé pendant que la vue montre la version légère est réglé comme sur la vraie vidéo"""
    C, pref, diff, n = bpy.context, bpy.context.preferences.addons["bl_ext.user_default.nemo_kit"].preferences, [], 0
    for k in fx.FX:
        V = []
        for leg in (True, False):
            pref.legeres = leg
            try: q = fx.add(C, o, k)
            except Exception as e: print('SANS', k, repr(e)[:90]); fx.save(o, []); break
            V.append((legeres.VRAIE in i, valeurs(o))); fx.save(o, []); fx.drop(o, q)
        if len(V) == 2: n += 1; diff += [k] * (V[0][1] != V[1][1] or not V[0][0] or V[1][0])
    pref.legeres = True; ok("chaque effet se règle sur la vraie taille", n > 60 and not diff, (n, diff))


def essais():
    a, b = video(f"{OUT}/large.mov"), video(f"{OUT}/claire.mov", "RGBA", "PNG"); C = bpy.context
    o, k = footage.add_image(C, a), footage.add_image(C, b); i, j = image_node(o).image, image_node(k).image
    for x in legeres.videos(): legeres.efface(x)
    vrai = {(x.name, f): points(x, f) for x in (i, j) for f in (1, 5, N)}; noms = (i.filepath, j.filepath); ok("une vidéo de plus de 1920 points est lourde", legeres.lourde(i))
    for x in C.selected_objects: x.select_set(False)
    o.select_set(True); C.view_layer.objects.active = o; ok("une commande la met en route", bpy.ops.nemo_kit.legeres(do="LAYER") == {"FINISHED"} and len(U.FILE) == 1); attend()
    ok("la vue montre la version légère", legeres.VRAIE in i and tuple(i.size) == (1280, 640) and i.frame_duration == N, (tuple(i.size), i.frame_duration, U.RATES)); bpy.ops.nemo_kit.legeres(do="HEAVY"); attend()
    ok("la transparence suit", legeres.VRAIE in j and points(j, 3)[2, 5, 3] < .02 < .98 < points(j, 3)[30, 5, 3], points(j, 3)[[2, 30], 5, 3])
    d = {q: float(abs(points(x, q[1]) - vrai[q]).mean()) for x in (i, j) for q in vrai if q[0] == x.name}; ok("mêmes images, mêmes couleurs, au même moment", max(d.values()) < .012, {q: round(v, 4) for q, v in d.items()})
    ok("sa taille et son fichier restent ceux d'origine", legeres.taille(i) == (W, H) and legeres.entier(i) == os.path.normpath(a) and any(x.path == os.path.normpath(a) for x in projet_lu.media()) and not any(x.path == legeres.prete(i) for x in projet_lu.media()))
    effets(o, i)
    p = f"{OUT}/projet.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    with bpy.data.libraries.load(p) as (src, dst): dst.images = [i.name]
    q = dst.images[0]; ok("le projet enregistré ne connaît que la vraie vidéo", bpy.path.basename(q.filepath) == "large.mov" and legeres.VRAIE not in q, q.filepath); bpy.data.images.remove(q)
    ok("après l'enregistrement, la vue garde la version légère", legeres.VRAIE in i and tuple(i.size) == (1280, 640))
    vu = []; bpy.app.handlers.render_pre.append(lambda *_a: vu.append(tuple(i.size))); r = sc.render; r.filepath = f"{OUT}/rendu.png"; r.image_settings.file_format = "PNG"; bpy.ops.render.render(write_still=True); ok("un rendu se sert de la vraie", vu == [(W, H)], vu); legeres.accorde()
    a_ = C.preferences.addons["bl_ext.user_default.nemo_kit"].preferences; a_.legeres = False; ok("réglage éteint : la vraie vidéo revient", legeres.VRAIE not in i and tuple(i.size) == (W, H) and i.filepath == noms[0]); a_.legeres = True; ok("rallumé : la légère aussi", legeres.VRAIE in i)
    f = legeres.prete(i); bpy.ops.nemo_kit.legeres(do="DELETE"); ok("supprimée : la vraie vidéo revient et le disque est libéré", legeres.VRAIE not in i and not os.path.exists(f)); bpy.ops.nemo_kit.legeres(do="CLEAR")
    ok("il ne reste rien à côté", not glob.glob(os.path.join(os.path.dirname(f), f"*.{os.getpid()}.*"))); os.utime(a, (1, 1)); bpy.ops.nemo_kit.legeres(do="LAYER"); U._tic(); U.arrete(); ok("arrêtée : rien ne reste", not U.FILE and not legeres.prete(i) and not glob.glob(os.path.join(os.path.dirname(f), f"*.{os.getpid()}.*")))


def va():
    import traceback
    try: essais()
    except Exception: traceback.print_exc(); print("RESULTAT ECHEC essai interrompu", flush=True)
    print("FIN", flush=True); os._exit(0)


bpy.app.timers.register(va, first_interval=2)
