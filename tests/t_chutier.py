"""Le chutier et sa visionneuse : ouvrir une vidéo, choisir entrée et sortie, la poser coupée"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import film, footage, medias, visionneuse as v

D = os.path.join(os.environ["AK_OUT"], "suite")


def suite():
    """Trente images, chacune d'un gris à elle : on sait laquelle on lit"""
    os.makedirs(D, exist_ok=True)
    g = bpy.data.images.new("gris", 64, 36)
    for i in range(1, 31):
        a = np.ones((64 * 36, 4), np.float32)
        a[:, :3] = i / 40
        g.pixels.foreach_set(a.ravel())
        g.filepath_raw, g.file_format = os.path.join(D, f"g_{i:03d}.png"), "PNG"
        g.save()
    bpy.data.images.remove(g)
    s = bpy.data.scenes.new("Film")
    s.render.resolution_x, s.render.resolution_y, s.frame_start, s.frame_end, s.render.fps = 64, 36, 1, 30, 24
    s.view_settings.view_transform = "Standard"
    q = s.sequence_editor_create().strips.new_image("g", os.path.join(D, "g_001.png"), 1, 1)
    for i in range(2, 31):
        q.elements.append(f"g_{i:03d}.png")
    q.frame_final_duration = 30
    s.render.image_settings.media_type = "VIDEO"
    s.render.ffmpeg.format, s.render.ffmpeg.codec, s.render.filepath = "MPEG4", "H264", os.path.join(D, "film.mp4")
    s.render.use_file_extension = False
    bpy.ops.render.render(animation=True, scene=s.name)
    bpy.data.scenes.remove(s)
    R["p"] = os.path.join(D, "film.mp4")


def ouvre():
    with vue():
        R["o"] = footage.add_image(bpy.context, R["p"])
    ok("la vidéo est dans le chutier, une seule fois", [m.genre for m in medias.tous()] == ["VIDEO"], [m.nom for m in medias.tous()])
    ok("la visionneuse s'ouvre", bpy.ops.nemo_kit.preview_media("INVOKE_DEFAULT", path=R["p"]) == {"RUNNING_MODAL"})
    ok("elle connaît sa longueur et sa cadence", v._etat["n"] == 30 and abs(v._etat["fps"] - 24) < .1, (v._etat["n"], v._etat["fps"]))


def lit():
    f = film.Film(medias.images(R["p"])[0], 1100)
    G = [float(f.lit(n)[..., 0].mean()) * 40 for n in (1, 10, 25)]
    f.ferme()
    ok("elle lit la bonne image", all(abs(g - n) < .8 for g, n in zip(G, (1, 10, 25))), G)


def touches(*L):
    out = []
    for t in L:
        out += [lambda t=t: touche(*t) if isinstance(t, tuple) else touche(t), rien]
    return out


def marques():
    e = v._etat
    ok("I et O posent l'entrée et la sortie", (e["a"], e["b"]) == (6, 15), (e["a"], e["b"]))


def pose():
    ok("Entrée ferme la visionneuse", not v._etat)
    o, s = bpy.context.object, S()
    par = s.render.fps / s.render.fps_base / 24
    ok("un deuxième calque est posé", o != R["o"] and o.get("ak_calque"))
    ok("il dure de l'entrée à la sortie", abs(o.ak_sortie - o.ak_entree + 1 - 10 * par) < 1.01 and o.ak_entree == s.frame_current, (o.ak_entree, o.ak_sortie, par))
    from bl_ext.user_default.nemo_kit import track_points
    t = track_points.table(o, s)
    ok("sa première image est celle de l'entrée", abs(t[o.ak_entree] - 6) <= 1 and abs(t[o.ak_sortie] - 15) <= 1, (t[o.ak_entree], t[o.ak_sortie]))
    ok("deux calques, un seul média", len(medias.tous()) == 1 and medias.emplois()[medias.cle(R["p"])] == 2, medias.emplois())
    ok("le premier calque n'a pas bougé", R["o"].ak_sortie - R["o"].ak_entree + 1 >= 29 * par)


def reprend():
    ok("la visionneuse retrouve les points", (v._etat["a"], v._etat["b"]) == (6, 15))


def oublie():
    ok("Alt+X reprend tout, Échap garde ce choix", not v._etat and medias.bornes(R["p"]) is None)


rouvre = lambda: bpy.ops.nemo_kit.preview_media("INVOKE_DEFAULT", path=R["p"]) and None
droite = ["RIGHT_ARROW"] * 5
deroule([esc, rien, suite, rien, rien, ouvre, rien, lit, *touches(*droite, "I"), *touches(*["RIGHT_ARROW"] * 9, "O"), marques, shot("visionneuse"), *touches("RET"), rien, pose, rouvre, rien, reprend, lambda: touche("X", alt=True), rien, *touches("ESC"), rien, oublie])
