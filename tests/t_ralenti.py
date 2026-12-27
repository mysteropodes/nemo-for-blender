"""Ralentir une vidéo sans saccade : un disque avance de 8 points par image, avec un son à 440 Hz. À 50 %, il doit avancer de 4 à chaque image, le son durer deux fois plus à la même hauteur, et tout revenir quand on l'enlève.
Le projet enregistré se rend pareil sans Nemo Kit."""
import shutil, subprocess, sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import apercu_son, image_entre, projet_liens, projet_lu, ralenti, ralenti_menage, ralenti_ui as r, remap, sound
from bl_ext.user_default.nemo_kit.fx_noeuds import image_node
F, N, LUS = os.path.join(OUT, "disque.mp4"), 30, {}
act = lambda: bpy.context.view_layer.objects.active
fc = lambda: next(iter(T.curves_for(R["o"], remap.PATH)), None)
chez = lambda d, base: ralenti_menage._memes(os.path.dirname(d), base)      # sous Windows, un même dossier s'écrit de plusieurs façons
dossiers = lambda: [d for d in os.listdir(OUT) if d.endswith("ralenti") or " - ralenti " in d]


def film():
    Y, X = np.mgrid[0:180, 0:320]
    fond = 90 + 25 * np.sin(X / 9) * np.sin(Y / 7)
    p = subprocess.Popen([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x180", "-r", "25", "-i", "-", "-f", "lavfi", "-i", f"sine=440:r=48000:d={N / 25}", "-c:v", "libx264", "-crf", "4", "-pix_fmt", "yuv420p", "-c:a", "aac", F], stdin=subprocess.PIPE)
    for i in range(N):
        a = np.repeat(fond[..., None], 3, 2)
        d = np.hypot(X - 40 - 8 * i, Y - 60)            # plus haut que le milieu : une image retournée se verrait
        a[d < 24] = np.stack([235 - 1.5 * d, 40 + 2 * d, 30 + 0 * d], -1)[d < 24]
        p.stdin.write(a.clip(0, 255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait()


def ou(f):
    """Le centre du disque à l'image f de la compo : x, y (de bas en haut), de 0 à 1"""
    s = S(); s.frame_set(f); q = s.render; q.filepath = OUT + "/v.png"; bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(q.filepath); w, h = i.size; p = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); p = p.reshape(h, w, 4)
    y, x = np.nonzero(p[..., 0] - p[..., 2] > .3)
    return (round(float(x.mean() / w), 4), round(float(y.mean() / h), 4)) if len(x) else (-1, -1)


def son(a, b):
    """Force et hauteur du son entre deux images"""
    p = apercu_son.monte(S(), a, b)
    if p is None: return 0, 0
    d = np.asarray(p.data())[:, 0]; d = d[int(len(d) * .15):int(len(d) * .85)]
    return round(float(np.sqrt((d ** 2).mean())), 3), round(float(np.argmax(np.abs(np.fft.rfft(d * np.hanning(len(d))))) * p.specs[0] / len(d)))


def importe():
    with vue(): bpy.ops.nemo_kit.import_footage(filepath=F, files=[{"name": "disque.mp4"}], directory=OUT + "/")
    R["o"] = act(); S().frame_end = 100


def fait(**k):
    """La commande, comme validée dans sa fenêtre, puis l'attente de la fin"""
    def f():
        T.pick(bpy.context, [R["o"]])
        with vue(): R["rep"] = bpy.ops.nemo_kit.ralenti("EXEC_DEFAULT", **k)
    return [f, quand(lambda: not r._etat and not r._trouve, 3, 3000)]


def normal():
    R["p"] = {f: ou(f) for f in (1, 2, 6, 11, 21)}; R["son"] = son(1, 30); print("INFO", R["p"], R["son"], T.span_of(R["o"], S()), flush=True)
    R["pas"] = (R["p"][21][0] - R["p"][1][0]) / 20
    R["avant"] = {k: R["o"][k] for k in ("ak_first", "ak_n", "ak_fps")}, image_node(R["o"]).image
    ok("la vidéo se lit, avec son son", R["pas"] > 0 and R["son"][1] in range(435, 446), (R["pas"], R["son"]))


def doux(n, L, k, e=.16):
    """Le disque est où il doit, à une fraction d'image près. k(f) : l'image de la vidéo attendue"""
    def f():
        V = [ou(q) for q in L]; E = [(v[0] - R["p"][1][0]) / R["pas"] - k(q) for v, q in zip(V, L)]
        ok(n, max(map(abs, E)) < e and all(abs(v[1] - R["p"][1][1]) < .01 for v in V), [round(x, 2) for x in E])
    return f


def ralenti_50():
    o = R["o"]
    ok("deux fois plus long", T.span_of(o, S()) == (1, 60), T.span_of(o, S()))
    ok("une suite d'images à côté du projet", len(dossiers()) == 1 and image_node(o).image.source == "SEQUENCE", dossiers())
    ok("lue à 50 images par seconde", abs(o["ak_fps"] - 50) < .01 and o["ak_n"] == 60, (o["ak_fps"], o["ak_n"]))
    v = son(1, 60); ok("le son dure deux fois plus, à la même hauteur", abs(v[1] - 440) < 6 and abs(v[0] - R["son"][0]) < .1 * R["son"][0], v)
    v = son(45, 60); ok("jusqu'au bout", v[0] > .5 * R["son"][0], v)


def bande():
    v = son(1, 60); ok("comme une bande : deux fois plus grave", abs(v[1] - 220) < 6, v)
    ok("rien n'est fabriqué deux fois pour rien : la vidéo d'origine sert encore de départ", image_node(R["o"]).image != R["avant"][1] and ralenti.vraie(R["o"])[0] == R["avant"][1])


def sans_kit():
    """Le projet enregistré, ouvert par un Blender nu : même image, et le son est dedans"""
    p = os.path.join(OUT, "projet.blend"); s = S(); s.frame_set(12); s.render.filepath = OUT + "/avec.png"; bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    code = f"import bpy;s=next(s for s in bpy.data.scenes if s.name=={s.name!r});bpy.context.window.scene=s;s.frame_set(12);s.render.filepath={OUT + '/nu.png'!r};bpy.ops.render.render(write_still=True);print('SONS',[(x.sound.packed_file is not None,x.left_handle,x.right_handle) for x in s.sequence_editor.strips_all])"
    x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", p, "--python-expr", code], capture_output=True, text=True, timeout=170 * LENT, stdin=subprocess.DEVNULL)
    def lit(n): i = bpy.data.images.load(OUT + "/" + n); a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i); return a
    e = float(np.abs(lit("avec.png") - lit("nu.png")).max()) if os.path.exists(OUT + "/nu.png") else 9
    ok("sans Nemo Kit : la même image", e < .02, (e, x.stderr[-200:])); ok("et le son est rangé dans le projet", "SONS [(True, 1, 61)]" in x.stdout, x.stdout[-300:])


def annule():
    with vue(): bpy.ops.ed.undo()
    R["o"] = act()


def origine():
    o = R["o"] = act(); ok("la vidéo d'origine revient, telle quelle", ({k: o[k] for k in R["avant"][0]}, image_node(o).image) == R["avant"] and not [k for k in o.keys() if k in ralenti.RALENTI], ({k: o[k] for k in R["avant"][0]}, R["avant"], image_node(o).image))


def cles():
    """Remappage : à l'endroit, puis figé, puis à l'envers"""
    T.pick(bpy.context, [R["o"]])
    with vue(): bpy.ops.nemo_kit.time(do="REMAP")
    c = fc(); c.keyframe_points.clear()
    for f, v in ((1, 0), (41, .8), (51, .8), (71, .4)): c.keyframe_points.insert(f, v).interpolation = "LINEAR"
    c.update(); T.set_span(R["o"], 1, 71); T.refresh_visibility(S())


def arret():
    T.pick(bpy.context, [R["o"]]); R["d"] = len(dossiers())
    with vue(): bpy.ops.nemo_kit.ralenti("EXEC_DEFAULT", v=5)
    ok("la barre d'avancement est là", bool(r._etat))


def plans():
    """Un fondu ne déforme rien ; un vrai changement de plan se garde ; un passage où chaque image quitte la précédente n'en est pas une suite de changements"""
    d = np.random.default_rng(3); g = lambda: np.kron(d.uniform(0, 255, (12, 20, 3)), np.ones((15, 16, 1))).astype(np.float32); a, b = g(), g()
    e = image_entre.Entre(a, a * .8); ok("un fondu au noir ne bouge pas", not e.coupe and np.abs(e.a_l_instant(.5) - a * .9).mean() < 1, float(np.abs(e.a_l_instant(.5) - a * .9).mean()))
    e = image_entre.Entre(a, b); ok("un changement de plan : rien n'est inventé", e.coupe and e.a_l_instant(.4) is e.a, (e.perdu, e.reste))
    f = ralenti.Fabrique.__new__(ralenti.Fabrique); c, z = g(), g(); f.ecarts = {}
    ok("suivi d'images calmes, il reste un changement de plan", not f.agite(2, dict(enumerate([a, a, a, b, b, b])))); f.ecarts = {}
    ok("plusieurs de suite : un seul plan, très agité", f.agite(1, dict(enumerate([a, b, c, z])))); f.ecarts = {}
    ok("même quand chaque dessin tient deux images", f.agite(1, dict(enumerate([a, a, b, b, c, c]))))


def projet():
    """Le panneau Projet montre la vidéo, pas ce que le kit a fabriqué. Le projet rassemblé emporte tout"""
    projet_lu.stale(); u, perdus = projet_lu.known(True); L = [x.name for x in projet_lu.media()]; x = projet_lu.find("M:" + projet_lu.full(F))
    ok("volet Projet : la vidéo seule, et elle sert", L == ["disque.mp4"] and u[x.key] and not perdus, (L, perdus))
    d = os.path.join(OUT, "rassemble"); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); q = projet_liens.collect(d); S_ = [r for r, _d, f in os.walk(d) if any(n.startswith("r_0") for n in f)]
    ok("rassemblé avec ses images", q[2] == 0 and len(S_) == 1 and os.path.exists(os.path.join(d, "Médias", "disque.mp4")) and len(os.listdir(S_[0])) == len(os.listdir(ralenti_menage.os.path.dirname(projet_lu.full(image_node(R["o"]).image.filepath)))), (q, S_))


def menage():
    """Ce qui sert reste ; ce qui n'est pas à nous aussi"""
    sert = os.path.basename(os.path.dirname(projet_lu.full(image_node(R["o"]).image.filepath))); autre = os.path.join(OUT, "perso - ralenti"); os.makedirs(autre, exist_ok=True); open(autre + "/r_000001.jpg", "w").write("x"); open(autre + "/notes.txt", "w").write("à moi")
    I = [q for q in ralenti_menage.inutiles() if chez(q[0], OUT)]; N_ = [os.path.basename(q[0]) for q in I]
    ok("ménage : les anciens, jamais celui qui sert ni un dossier à quelqu'un d'autre", N_ and sert not in N_ and "perso - ralenti" not in N_ and set(N_) == set(dossiers()) - {sert, "perso - ralenti"}, (N_, sert))
    ok("un autre projet à côté : rien n'est coché d'avance", not any(q[2] for q in I)); n = len(dossiers())
    with vue(): bpy.ops.nemo_kit.ralenti_menage("EXEC_DEFAULT", dossiers=[{"name": "", "ou": I[0][0], "octets": 1.0, "oui": True}, {"name": "", "ou": I[1][0], "octets": 1.0, "oui": False}, {"name": "", "ou": autre, "octets": 1.0, "oui": True}, {"name": "", "ou": os.path.join(os.path.dirname(I[0][0]), sert), "octets": 1.0, "oui": True}])
    ok("seul le dossier coché et inutile part", len(dossiers()) == n - 1 and not os.path.exists(I[0][0]) and os.path.exists(I[1][0]) and os.path.exists(autre + "/notes.txt") and os.path.exists(os.path.join(OUT, sert)), dossiers()); shutil.rmtree(autre)


ici = lambda: [q[2] for q in ralenti_menage.inutiles() if chez(q[0], R["la"])]
def seul():
    R["tr"], R["la"] = bpy.data.filepath, os.path.join(OUT, "seul"); shutil.rmtree(R["la"], ignore_errors=True); os.makedirs(R["la"])
    shutil.copytree(next(q[0] for q in ralenti_menage.inutiles() if chez(q[0], OUT)), os.path.join(R["la"], "vieux - ralenti")); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(R["la"], "p.blend"))
def coche():
    ok("projet enregistré et seul dans son dossier : coché d'avance", ici() == [True], (ici(), bpy.data.is_dirty))
    with vue(): bpy.ops.ed.undo_push(message="essai")
def decoche(): ok("des changements non enregistrés : plus rien n'est coché d'avance", bpy.data.is_dirty and ici() == [False], (bpy.data.is_dirty, ici())); bpy.ops.wm.save_as_mainfile(filepath=R["tr"]); shutil.rmtree(R["la"])


def commence():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=4, color=(0, 0, 0), mode="2D")
    S().eevee.use_shadows = False                       # le rendu sans carte graphique est lent, et rien ici n'a d'ombre
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "travail.blend"))


deroule([esc, plans, film, commence, lambda: S().frame_set(1), importe, rien, normal,
         *fait(v=50, images="FLUIDE", son="VOIX"), rien, ralenti_50, projet, doux("deux fois plus lent, une image nouvelle à chaque image", (1, 2, 3, 4, 13, 24, 25, 40), lambda f: (f - 1) / 2), shot("ralenti"), sans_kit,
         *fait(v=50, images="FLUIDE", son="BANDE"), rien, bande,
         *fait(v=100, images="AUCUNE", son="VOIX"), rien, origine, doux("et sa vitesse", (2, 6, 11, 21), lambda f: f - 1),
         lambda: (T.pick(bpy.context, [R["o"]]), ok("durée d'origine", T.span_of(R["o"], S()) == (1, 30), T.span_of(R["o"], S()))),
         *fait(v=40, images="MELANGE", son="MUET"), rien, lambda: ok("muet sur demande", son(1, 60)[0] < .002, son(1, 60)), lambda: ok("40 % : une image fabriquée pour chaque image de la compo", abs(R["o"]["ak_fps"] - 62.5) < .01, R["o"]["ak_fps"]),
         annule, rien, origine,
         *fait(v=100, images="AUCUNE", son="VOIX"), cles, rien, *fait(images="FLUIDE", son="VOIX"), rien,
         doux("remappée : elle suit ses clés, sans saccade", (2, 3, 20, 40, 45, 50, 53, 58, 70), lambda f: 25 * float(np.interp(f, (1, 41, 51, 71), (0, .8, .8, .4)))),
         lambda: ok("remappée : le son la suit, et se tait sur l'arrêt", abs(son(3, 38)[1] - 440) < 6 and son(43, 49)[0] < .02 and abs(son(53, 69)[1] - 440) < 12, (son(3, 38), son(43, 49), son(53, 69))),
         menage, seul, rien, rien, coche, rien, decoche, rien, arret, rien, lambda: touche("ESC"), quand(lambda: not r._etat, 2, 200), lambda: ok("Échap : rien ne change et rien ne reste", not r._trouve and len(dossiers()) == R["d"], (dossiers(), R["d"])), rien], .15)
