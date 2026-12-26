"""La visionneuse du panneau Projet : ouvrir une vidéo ou une suite d'images, choisir entrée et sortie, la poser coupée"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import entree_sortie, film, footage, panes, projet_ligne, projet_lu as P, projet_zones as Z, visionneuse as v, vue_prise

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


def cle(p=None): return "M:" + P.full(p or R["p"])


def ouvre():
    with vue():
        R["o"] = footage.add_image(bpy.context, R["p"])
    ok("la visionneuse s'ouvre", bpy.ops.nemo_kit.preview_media("INVOKE_DEFAULT", key=cle()) == {"RUNNING_MODAL"})
    ok("elle connaît sa longueur et sa cadence", v._etat["n"] == 30 and abs(v._etat["fps"] - 24) < .1, (v._etat["n"], v._etat["fps"]))


def lit():
    f = film.Film(entree_sortie.images(R["p"])[0], 1100)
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
    ok("le premier calque n'a pas bougé", R["o"].ak_sortie - R["o"].ak_entree + 1 >= 29 * par)


def reprend():
    ok("la visionneuse retrouve les points", (v._etat["a"], v._etat["b"]) == (6, 15))


def souris():
    """La barre et le bouton se voient tout entiers, et se cliquent là où on les voit"""
    a, e = A("VIEW_3D"), v._etat
    r, (x0, y0, x1, y1) = G("VIEW_3D", "WINDOW"), vue_prise.libre(a)
    g, d, y = e["barre"]
    ok("aucune barre de la vue ne couvre les commandes", 0 <= g < d <= x1 - x0 and 0 < e["poser"][1] < e["poser"][3] < y < y1 - y0 and not any(q.type in {"HEADER", "TOOL_HEADER", "TOOLS"} and q.width > 1 and q.x < r.x + x0 + d and q.x + q.width > r.x + x0 + g and q.y < r.y + y0 + y and q.y + q.height > r.y + y0 for q in a.regions), (e["barre"], e["poser"], (x0, y0, x1, y1)))
    X, Y = r.x + x0 + (g + d) / 2, r.y + y0 + y
    return [lambda: ev(X, Y), lambda: ev(X, Y, "LEFTMOUSE", "PRESS"), lambda: ev(X, Y, "LEFTMOUSE", "RELEASE"), rien, lambda: ok("un clic au milieu de la barre va au milieu du film", abs(v._etat["k"] - 15.5) <= 1, v._etat["k"])]


def oublie():
    ok("Alt+X reprend tout, Échap garde ce choix", not v._etat and entree_sortie.bornes(R["p"]) is None)


def suite_seule():
    """La suite d'images est dans le projet, sans calque"""
    R["s"] = os.path.join(D, "g_001.png")
    footage.keep(R["s"], True)
    P.stale()
    ok("la suite s'ouvre", bpy.ops.nemo_kit.preview_media("INVOKE_DEFAULT", key=cle(R["s"])) == {"RUNNING_MODAL"} and v._etat["n"] == 30, v._etat.get("n"))


def suite_lue():
    g = float(np.mean(v._etat["tex"].read().to_list(), axis=(0, 1))[0])
    ok("on avance dans la suite : la sixième image est à l'écran", v._etat["k"] == 6 and abs(g - v.LINEAIRE[round(6 / 40 * 255)]) < .004, (v._etat["k"], g))


def suite_posee():
    o, s = bpy.context.object, S()
    from bl_ext.user_default.nemo_kit import track_points
    t = track_points.table(o, s)
    ok("la suite est posée entière, pas une seule image", o.get("ak_n") == 30, o.get("ak_n"))
    ok("et coupée de l'entrée à la sortie", abs(t[o.ak_entree] - 6) <= 1 and abs(t[o.ak_sortie] - 15) <= 1, (t[o.ak_entree], t[o.ak_sortie]))
    n = len(s.objects)
    bpy.ops.nemo_kit.project_add(key=cle(R["s"]))
    o = bpy.context.object
    ok("ajoutée depuis le panneau, elle garde ses points", len(s.objects) == n + 1 and o.ak_sortie - o.ak_entree < 15, (o.ak_entree, o.ak_sortie))


def carte():
    """La grande vignette, en haut du panneau, ouvre la visionneuse"""
    panes.show(bpy.context, "Projet", "L")
    projet_ligne.chosen[:] = [cle(R["s"])]
    projet_ligne.redraw()


def clic_carte():
    r = G("NLA_EDITOR", "UI")
    q = Z.box(r, "WATCH")
    x, y = r.x + (q[0] + q[2]) / 2, r.y + (q[1] + q[3]) / 2
    return [lambda: ev(x - 2, y), lambda: ev(x, y), rien, shot("carte"), lambda: ev(x, y, "LEFTMOUSE", "PRESS"), lambda: ev(x, y, "LEFTMOUSE", "RELEASE"), rien, rien, lambda: ok("cliquer la vignette du panneau ouvre la visionneuse", v._etat.get("n") == 30)]


rouvre = lambda: bpy.ops.nemo_kit.preview_media("INVOKE_DEFAULT", key=cle()) and None
ENTREE, SORTIE = [*["RIGHT_ARROW"] * 5, "I"], [*["RIGHT_ARROW"] * 9, "O"]
deroule([esc, rien, suite, rien, rien, ouvre, rien, lit, *touches(*ENTREE, *SORTIE), marques, shot("visionneuse"), *touches("RET"), rien, rien, pose, rouvre, rien, rien, geste(souris), reprend, lambda: touche("X", alt=True), rien, *touches("ESC"), rien, oublie,
         suite_seule, rien, *touches(*ENTREE), suite_lue, *touches(*SORTIE, "RET"), rien, rien, suite_posee, carte, *[rien] * 4, geste(clic_carte), *touches("ESC"), rien])
