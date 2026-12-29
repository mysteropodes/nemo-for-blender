"""Mesure : que coûte le retour d'une image du moteur 2D vers Blender, dans la vue puis dans un film ?
    blender -P essai_retour.py                 (tout, moins d'une minute)
    blender -P essai_retour.py -- vue          (la vue seulement ; « film » : les films seulement)
Une ligne « BANC {json} » par mesure, puis Blender se ferme. Il lui faut une fenêtre.
Les durées sont en millisecondes par image, la médiane de plusieurs. « processeur » : ce que fait Python avant d'appeler la carte ; « envoi » : l'appel qui crée la texture ;
« carte » : dessiner et attendre que ce soit fait. Le premier se compare d'une machine à l'autre, les deux autres dépendent de la carte."""
import json
import os
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import time
import traceback
import warnings
import bpy
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import du_kit  # noqa: E402, F401 — avant les modules du moteur
import montre  # noqa: E402

TAILLES = (1920, 1080), (3840, 2160)
TOURS, MISE_EN_ROUTE = 6, 2
FILM, FILM_COURT = 100, 30                              # images par film ; la voie la plus lente se contente du film court
UN = np.float32(1 / 255)
_points = []                                            # jamais libéré en route : Blender tombe si un nuanceur encore branché disparaît
warnings.simplefilter("ignore", DeprecationWarning)


def dit(**q):
    print("BANC " + json.dumps(q, ensure_ascii=False), flush=True)


def ms(t):
    return round(t * 1000, 2)


_ecran = {}


def dessine(tex, x, y, largeur, hauteur, opaque=True):
    """Dans un dessin POST_PIXEL de la vue : l'image à cette place, en pixels de la région"""
    if "ecran" not in _ecran:
        i, s = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("nemo_2d_ecran")
        s.smooth("VEC2", "ou")
        i.push_constant("MAT4", "ModelViewProjectionMatrix")
        i.push_constant("FLOAT", "plein")
        i.sampler(0, "FLOAT_2D", "img")
        i.vertex_in(0, "VEC2", "pos")
        i.vertex_in(1, "VEC2", "tex")
        i.vertex_out(s)
        i.fragment_out(0, "VEC4", "c")
        i.vertex_source("void main() { ou = tex; gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0); }")
        # Blender passe encore la surcouche de la vue en gamma 2,2 : on l'enlève d'avance, comme apercu_image.py
        i.fragment_source("void main() { vec4 k = texture(img, ou); c = vec4(pow(max(k.rgb, vec3(0.0)), vec3(2.2)), max(k.a, plein)); }")
        _ecran["ecran"] = gpu.shader.create_from_info(i)
    sh, fondu = _ecran["ecran"], gpu.state.blend_get()
    gpu.state.blend_set("NONE" if opaque else "ALPHA")
    sh.bind()
    sh.uniform_float("plein", float(opaque))
    sh.uniform_sampler("img", tex)
    x1, y1 = x + largeur, y + hauteur
    batch_for_shader(sh, "TRI_FAN", {"pos": [(x, y), (x1, y), (x1, y1), (x, y1)], "tex": [(0, 0), (1, 0), (1, 1), (0, 1)]}).draw(sh)
    gpu.state.blend_set(fondu)


# ---------------------------------------------------------------- les images
def fabrique(w, h, n=4):
    """n images différentes, première ligne en haut : dégradés, disques nets, un peu de grain, et une opacité qui varie"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    grain = np.random.default_rng(1).integers(0, 6, (h, w), np.uint8)
    out = []
    for k in range(n):
        a = np.empty((h, w, 4), np.uint8)
        a[..., 0], a[..., 1] = x / w * 249 + grain, y / h * 255
        a[..., 2] = 128 + 100 * np.sin((x + y) * 20 / w + k)
        a[..., 3] = (x + k * 40) % 256
        for j in range(8):
            cx, cy, r = (j * .13 + k * .02) * w, (.15 + j * .1) * h, (.02 + j * .008) * w
            a[(x - cx) ** 2 + (y - cy) ** 2 < r * r] = j * 71 % 256, j * 133 % 256, j * 37 % 256, 255
        out.append(a)
    return out


# ---------------------------------------------------------------- (a) la vue
def attend(tex):
    """Lire un point oblige la carte à finir"""
    fb = gpu.types.GPUFrameBuffer(color_slots=[tex])
    with fb.bind():
        fb.read_color(0, 0, 1, 1, 4, 0, "FLOAT")


def relit(tex):
    """Les octets d'une texture RGBA, ligne du bas en premier. Une seule règle d'arrondi pour les formats flottants"""
    b = tex.read()
    a = np.asarray(b)
    if a.dtype != np.uint8:
        a = np.rint(a.astype(np.float32) * 255).astype(np.uint8)
    return a.reshape(tex.height, tex.width, 4)


def en_flottants(a, garde):
    b = garde.setdefault("flottants", np.empty(a.shape, np.float32))
    np.multiply(a, UN, out=b)
    return b.reshape(-1)


def voie_flottants(fmt):
    def f(a, garde):
        t0 = time.perf_counter()
        plat = en_flottants(a, garde)
        d = gpu.types.Buffer("FLOAT", plat.size, plat)
        t1 = time.perf_counter()
        tex = gpu.types.GPUTexture((a.shape[1], a.shape[0]), format=fmt, data=d)
        t2 = time.perf_counter()
        attend(tex)
        return tex, False, (t1 - t0, t2 - t1, time.perf_counter() - t2)
    return f


def voie_octets(facon):
    """La voie de montre.py : les octets tels quels, séparés par la carte. Seul RG32F demande un travail au processeur, compté dans l'envoi"""
    def f(a, garde):
        t0 = time.perf_counter()
        passage = montre.envoie(a, facon)
        t1 = time.perf_counter()
        tex = garde["tex"] = montre.separe(passage, facon, garde.get("tex"))
        attend(tex)
        return tex, True, (0, t1 - t0, time.perf_counter() - t1)
    return f


def voie_points(a, garde):
    """Un tampon de sommets, seul à accepter les entiers : un point dessiné par point de l'image"""
    h, w = a.shape[:2]
    if not _points:
        i, s = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("essai_points")
        s.flat("VEC4", "k")
        i.push_constant("IVEC2", "taille")
        i.vertex_in(0, "UINT", "u")
        i.vertex_out(s)
        i.fragment_out(0, "VEC4", "c")
        i.vertex_source("void main() { int n = gl_VertexID; vec2 p = (vec2(n % taille.x, taille.y - 1 - n / taille.x) + 0.5) / vec2(taille) * 2.0 - 1.0; gl_Position = vec4(p, 0.0, 1.0); gl_PointSize = 1.0;"
                        " k = vec4(float(u & 255u), float((u >> 8) & 255u), float((u >> 16) & 255u), float(u >> 24)) / 255.0; }")
        i.fragment_source("void main() { c = k; }")
        forme = gpu.types.GPUVertFormat()
        forme.attr_add(id="u", comp_type="U32", len=1, fetch_mode="INT")
        _points.extend((gpu.shader.create_from_info(i), forme))
    if "tex" not in garde:
        garde["tex"] = gpu.types.GPUTexture((w, h), format="RGBA8")
    sh, forme = _points
    t0 = time.perf_counter()
    vb = gpu.types.GPUVertBuf(forme, w * h)
    vb.attr_fill("u", a.reshape(-1).view(np.uint32))
    lot = gpu.types.GPUBatch(type="POINTS", buf=vb)
    t1 = time.perf_counter()
    with gpu.types.GPUFrameBuffer(color_slots=[garde["tex"]]).bind():
        gpu.state.blend_set("NONE")
        gpu.state.point_size_set(1)
        sh.bind()
        sh.uniform_int("taille", (w, h))
        lot.draw(sh)
    attend(garde["tex"])
    return garde["tex"], True, (t1 - t0, 0, time.perf_counter() - t1)


def _image(a, garde):
    if "image" not in garde:
        im = garde["image"] = bpy.data.images.new("essai", a.shape[1], a.shape[0], alpha=True)
        im.colorspace_settings.name = "Non-Color"       # sinon la texture serait en couleurs linéaires
        im.alpha_mode = "CHANNEL_PACKED"
    return garde["image"]


def voie_pixels(a, garde):
    im = _image(a, garde)
    t0 = time.perf_counter()
    im.pixels.foreach_set(en_flottants(a, garde))
    im.update()
    t1 = time.perf_counter()
    tex = gpu.texture.from_image(im)
    t2 = time.perf_counter()
    attend(tex)
    return tex, False, (t1 - t0, t2 - t1, time.perf_counter() - t2)


def voie_fichier(a, garde):
    """Un fichier TIFF sans compression, fait en mémoire et donné à une image de Blender : tout reste en octets"""
    im = _image(a, garde)
    t0 = time.perf_counter()
    d = tete_tiff(a.shape[1], a.shape[0]) + a.tobytes()
    im.pack(data=d, data_len=len(d))
    im.source = "FILE"
    im.colorspace_settings.name, im.alpha_mode = "Non-Color", "CHANNEL_PACKED"
    t1 = time.perf_counter()
    tex = gpu.texture.from_image(im)
    t2 = time.perf_counter()
    attend(tex)
    return tex, True, (t1 - t0, t2 - t1, time.perf_counter() - t2)


VOIES = [("octets_R32F", voie_octets("R32F")), ("octets_R32UI", voie_octets("R32UI")), ("moities_RG32F", voie_octets("RG32F")), ("flottants_RGBA8", voie_flottants("RGBA8")), ("flottants_RGBA16F", voie_flottants("RGBA16F")),
         ("flottants_RGBA32F", voie_flottants("RGBA32F")), ("points", voie_points), ("image_pixels", voie_pixels), ("image_tiff", voie_fichier)]


def mesure_vue():
    for w, h in TAILLES:
        images = fabrique(w, h)
        for nom, voie in VOIES:
            if nom == "points" and w > 1920:            # hors course, et très long
                continue
            garde, temps, faux = {}, [], 0
            try:
                if nom == "octets_R32UI" and not montre.juste("R32UI"):
                    dit(mesure="vue", voie=nom, taille=[w, h], exact=False, note="refusé par cette carte")
                    continue
                for k in range(MISE_EN_ROUTE + TOURS):
                    a = images[k % len(images)]
                    t = time.perf_counter()
                    tex, tete_en_bas, trois = voie(a, garde)
                    trois = *trois, time.perf_counter() - t
                    if k >= MISE_EN_ROUTE:
                        temps.append(trois)
                    if k in (1, MISE_EN_ROUTE + TOURS - 1):      # la relecture ne compte pas dans la durée
                        faux += int((relit(tex) != (a[::-1] if tete_en_bas else a)).any(axis=2).sum())
                m = [ms(statistics.median(c)) for c in zip(*temps)]
                dit(mesure="vue", voie=nom, taille=[w, h], processeur=m[0], envoi=m[1], carte=m[2], total=m[3], exact=not faux, points_faux=faux)
            except Exception as e:
                dit(mesure="vue", voie=nom, taille=[w, h], erreur=str(e))
            if "image" in garde:
                bpy.data.images.remove(garde["image"])


def a_l_ecran():
    """Le vrai trajet : poser, dessiner dans la vue 3D, photographier la fenêtre, comparer un grand morceau de la vue, à gauche de l'écran d'accueil. En étapes : Blender doit pouvoir redessiner entre deux"""
    w = bpy.context.window_manager.windows[0]
    aire = max((a for a in w.screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width * a.height)
    r = next(r for r in aire.regions if r.type == "WINDOW")
    a = fabrique(1920, 1080, 1)[0]
    a[..., 3] = 255
    tex, vu = montre.pose(a), []

    def peint():
        t = time.perf_counter()
        dessine(tex, 0, 0, 1920, 1080)
        vu.append(time.perf_counter() - t)
    poignee = bpy.types.SpaceView3D.draw_handler_add(peint, (), "WINDOW", "POST_PIXEL")
    dossier = tempfile.mkdtemp()
    try:
        aire.tag_redraw()
        yield .5
        with bpy.context.temp_override(window=w, area=aire, region=r):
            bpy.ops.screen.screenshot(filepath=os.path.join(dossier, "vue.png"))
        im = bpy.data.images.load(os.path.join(dossier, "vue.png"))
        p = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(p)
        p = np.rint(p.reshape(im.size[1], im.size[0], 4) * 255).astype(np.int16)
        if not p[..., :3].any():                        # vu sous Xvfb, où la fenêtre montre pourtant l'image
            dit(mesure="ecran", note="Blender photographie ici une fenêtre noire : comparaison impossible", dessins=len(vu), dessine=ms(statistics.median(vu)) if vu else None)
            return
        x, y, l, k = r.width // 20, r.height // 30, r.width // 3, r.height * 7 // 10
        l, k = min(l, 1920 - x), min(k, 1080 - y)
        e = np.abs(p[r.y + y:r.y + y + k, r.x + x:r.x + x + l, :3] - a[::-1][y:y + k, x:x + l, :3])
        dit(mesure="ecran", points_compares=int(l * k), points_differents=int(e.any(axis=2).sum()), ecart_max=int(e.max()), dessins=len(vu), dessine=ms(statistics.median(vu)) if vu else None)
    finally:
        bpy.types.SpaceView3D.draw_handler_remove(poignee, "WINDOW")
        shutil.rmtree(dossier, ignore_errors=True)


# ---------------------------------------------------------------- (b) les films
def tete_tiff(w, h):
    """L'en-tête d'un TIFF RGBA 8 bits sans compression : les octets du moteur suivent tels quels, première ligne en haut"""
    lignes = [(256, 4, w), (257, 4, h), (258, 3, None), (259, 3, 1), (262, 3, 2), (273, 4, None), (277, 3, 4), (278, 4, h), (279, 4, w * h * 4), (284, 3, 1), (338, 3, 2)]
    fin = 8 + 2 + 12 * len(lignes) + 4
    debut = (fin + 8 + 15) // 16 * 16
    o = b"II*\0" + struct.pack("<IH", 8, len(lignes))
    for n, genre, v in lignes:
        o += struct.pack("<HHII", n, genre, 4 if n == 258 else 1, {258: fin, 273: debut}.get(n, v))
    return (o + struct.pack("<I4H", 0, 8, 8, 8, 8)).ljust(debut, b"\0")


def ecrit_tiff(chemin, a):
    with open(chemin, "wb", buffering=0) as f:
        f.write(tete_tiff(a.shape[1], a.shape[0]))
        f.write(a.data)


def scene_de_film(genre, chemin, n):
    s = bpy.data.scenes.new("essai film")
    r = s.render
    r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = 1920, 1080, 100, 25
    s.frame_start, s.frame_end, r.dither_intensity = 1, n, 0
    r.image_settings.media_type, r.image_settings.file_format, r.image_settings.color_mode = "VIDEO", "FFMPEG", "RGB"
    if genre == "h264":
        r.ffmpeg.format, r.ffmpeg.codec, r.ffmpeg.constant_rate_factor = "MPEG4", "H264", "HIGH"
    else:
        r.ffmpeg.format, r.ffmpeg.codec, r.ffmpeg.ffmpeg_prores_profile = "QUICKTIME", "PRORES", "422_STD"
    r.ffmpeg.audio_codec, r.filepath = "NONE", chemin
    o = bpy.data.objects.new("essai", bpy.data.cameras.new("essai"))        # Blender ne rend rien sans caméra
    s.collection.objects.link(o)
    s.camera = o
    return s


def film_sequenceur(images, genre, chemin, n):
    """Par le séquenceur, sans rien d'installé : chaque image est écrite juste avant d'être lue, puis effacée. Rend (durée, dont la nôtre)"""
    dossier, notre = tempfile.mkdtemp(), []
    s = scene_de_film(genre, chemin, n)
    s.view_settings.view_transform = "Standard"

    def nom(f):
        return os.path.join(dossier, "i%05d.tif" % f)

    def avant(sc, *_):
        t, f = time.perf_counter(), sc.frame_current
        ecrit_tiff(nom(f), images[f % len(images)])
        if f > 2:                                       # la première sert de modèle à toute la suite
            os.remove(nom(f - 1))
        notre.append(time.perf_counter() - t)
    ecrit_tiff(nom(1), images[1])
    q = s.sequence_editor_create().strips.new_image("essai", nom(1), 1, 1)
    for f in range(2, n + 1):
        q.elements.append(os.path.basename(nom(f)))
    bpy.app.handlers.render_pre.append(avant)
    try:
        t = time.perf_counter()
        bpy.ops.render.render(animation=True, scene=s.name)
        return time.perf_counter() - t, sum(notre)
    finally:
        bpy.app.handlers.render_pre.remove(avant)
        bpy.data.scenes.remove(s)
        shutil.rmtree(dossier, ignore_errors=True)


class EssaiMoteur(bpy.types.RenderEngine):
    bl_idname = "NEMO_ESSAI_RETOUR"
    bl_label = "Essai retour"
    images, notre, garde = [], [], {}

    def render(self, depsgraph):
        t = time.perf_counter()
        a = self.images[depsgraph.scene.frame_current % len(self.images)]
        res = self.begin_result(0, 0, a.shape[1], a.shape[0])
        res.layers[0].passes["Combined"].rect.foreach_set(en_flottants(a[::-1], self.garde))
        self.end_result(res)
        self.notre.append(time.perf_counter() - t)


def film_moteur(images, genre, chemin, n):
    """Un moteur de rendu écrit en Python : ni fichier de passage, ni séquenceur, mais tout passe en flottants"""
    s = scene_de_film(genre, chemin, n)
    s.view_settings.view_transform, s.render.engine = "Raw", EssaiMoteur.bl_idname
    EssaiMoteur.images = images
    EssaiMoteur.notre.clear()
    try:
        t = time.perf_counter()
        bpy.ops.render.render(animation=True, scene=s.name)
        return time.perf_counter() - t, sum(EssaiMoteur.notre)
    finally:
        bpy.data.scenes.remove(s)


def film_tuyau(images, genre, chemin, n):
    """ffmpeg, s'il est installé"""
    codec = ["libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p"] if genre == "h264" else ["prores_aw", "-profile:v", "2", "-pix_fmt", "yuv422p10le"]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "1920x1080", "-r", "25", "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", *codec,
                          "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", chemin], stdin=subprocess.PIPE)
    t, notre = time.perf_counter(), 0
    for f in range(1, n + 1):
        u = time.perf_counter()
        p.stdin.write(images[f % len(images)].data)
        notre += time.perf_counter() - u
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg a échoué")
    return time.perf_counter() - t, notre


def verifie_film(chemin, images, n):
    """(images du film, écart moyen sur 255 de la pire de trois d'entre elles). La compression laisse toujours un écart. Sans ffmpeg, seul le compte est vérifié"""
    s = bpy.data.scenes.new("essai relecture")
    duree = s.sequence_editor_create().strips.new_movie("essai", chemin, 1, 1).frame_duration
    bpy.data.scenes.remove(s)
    if not shutil.which("ffmpeg"):
        return duree, None
    ici, e = [0, n // 2, n - 1], []
    lu = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", chemin, "-vf", "select='%s',scale=in_color_matrix=bt709" % "+".join("eq(n,%d)" % k for k in ici), "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                        capture_output=True).stdout
    for f, a in zip(ici, np.frombuffer(lu, np.uint8).reshape(-1, 1080, 1920, 3)):
        e.append(float(np.abs(a.astype(np.int16) - images[(f + 1) % len(images)][..., :3]).mean()))
    return duree, round(max(e), 2) if len(e) == 3 else None


def mesure_films():
    images = fabrique(1920, 1080)
    for a in images:
        a[..., 3] = 255
    bpy.utils.register_class(EssaiMoteur)
    dossier = tempfile.mkdtemp()
    voies = [("tuyau_ffmpeg", film_tuyau, FILM)] if shutil.which("ffmpeg") else []
    voies += [("sequenceur_au_fil", film_sequenceur, FILM), ("moteur_python", film_moteur, FILM_COURT)]
    try:
        for genre, fin in (("h264", ".mp4"), ("prores422", ".mov")):
            for nom, voie, n in voies:
                chemin = os.path.join(dossier, nom + "_" + genre + fin)
                try:
                    t, notre = voie(images, genre, chemin, n)
                    duree, ecart = verifie_film(chemin, images, n)
                    dit(mesure="film", voie=nom, genre=genre, images=n, par_image=ms(t / n), dont_envoi=ms(notre / n), images_relues=duree, ecart_moyen=ecart, mo=round(os.path.getsize(chemin) / 1e6, 1))
                except Exception as e:
                    dit(mesure="film", voie=nom, genre=genre, erreur=str(e))
    finally:
        bpy.utils.unregister_class(EssaiMoteur)
        shutil.rmtree(dossier, ignore_errors=True)


def tout():
    t = time.perf_counter()
    quoi = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    dit(mesure="machine", carte=gpu.platform.renderer_get(), mode=gpu.platform.backend_type_get(), pilote=gpu.platform.version_get(), blender=bpy.app.version_string, systeme=sys.platform, coeurs=os.cpu_count(),
        facon_retenue=montre.facon())
    if not quoi or "vue" in quoi:
        yield from a_l_ecran()
        mesure_vue()
    if not quoi or "film" in quoi:
        mesure_films()
    dit(mesure="fin", secondes=round(time.perf_counter() - t, 1))


_suite = tout()


def pas():
    """Minuteur : une étape après l'autre ; à la fin, ou en cas de panne, Blender se ferme"""
    try:
        return next(_suite)
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    montre.oublie()
    bpy.ops.wm.quit_blender()


if bpy.app.background:
    print("Cette mesure a besoin d'une fenêtre : relancer sans -b")
elif bpy.data.filepath or bpy.data.is_dirty:
    print("Un projet est ouvert : cette mesure ferme Blender à la fin, elle ne se lance donc que dans un Blender vide")
else:
    bpy.app.timers.register(pas, first_interval=1)
