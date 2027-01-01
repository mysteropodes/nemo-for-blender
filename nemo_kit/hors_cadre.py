"""Voir ce qui dépasse du cadre de la compo, comme dans Nemo : les calques continuent autour, sur la couleur de la fenêtre. Le fond de la compo, lui, s'arrête au cadre, qui reste donc lisible.
Rien ne change dans le cadre, ni dans les rendus. Le pourtour se dessine à part, sans fond, et une seule fois tant que rien ne bouge ; les modes de fusion et les calques d'effets n'y agissent pas.
Deux temps : Blender ne sait dessiner une vue à part qu'à la toute fin du dessin (_apres), mais ses poignées doivent rester par-dessus le pourtour. Celui-ci se peint donc avant elles (_avant) au dessin suivant."""
import contextlib
import time
import traceback
from types import SimpleNamespace
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix
from . import apercu_cles, apercu_lecture, canvas, fusion_ordre, ombres
from .comp import comp_camera, frame
from .gfx import Pen
from .units import in_comp

CALME = .15                                             # secondes sans rien changer avant de lisser les bords
LIGNE = (1, 1, 1, .22)
_vues = {}                                              # {région: {"off", "cle", "n", "pret", "f", "tour"}}
_etat = {"tour": 0, "occupe": False, "dit": "", "sien": 0.0}
_poignees, _nuanceur = [], []


def montre(scene):
    """Le passe-partout de la caméra cache ce qui dépasse : sans lui, le pourtour se voit. Le réglage reste dans le projet"""
    cam = comp_camera(scene)
    return bool(cam and not cam.data.show_passepartout)


def bascule(scene):
    """Le bouton de la barre et le menu. Vaut pour toutes les compos du projet : entrer dans une compo ne referme pas le cadre"""
    cache = montre(scene)
    for s in bpy.data.scenes:
        cam = comp_camera(s) if in_comp(s) else None
        if cam and cam.library is None and cam.data.library is None:
            cam.data.show_passepartout = cache
    return not cache


# ---------------------------------------------------------------- peindre autour du cadre
def _pinceau():
    if not _nuanceur:
        i, s = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("ak_autour_iface")
        s.smooth("VEC2", "ou")
        i.push_constant("MAT4", "ModelViewProjectionMatrix")
        i.push_constant("VEC4", "fond")
        i.sampler(0, "FLOAT_2D", "img")
        i.vertex_in(0, "VEC2", "pos")
        i.vertex_in(1, "VEC2", "tex")
        i.vertex_out(s)
        i.fragment_out(0, "VEC4", "c")
        i.vertex_source("void main() { ou = tex; gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0); }")
        # un axe à la fois : sur Mac, comparer deux vecteurs ne donne pas un oui ou un non
        # comme les images gardées de l'aperçu : Blender repasse la surcouche de la vue en gamma 2,2
        i.fragment_source("""void main() {
            vec4 k = ou.x >= 0.0 && ou.y >= 0.0 && ou.x <= 1.0 && ou.y <= 1.0 ? texture(img, ou) : vec4(0.0);
            c = vec4(pow(max(k.rgb + (1.0 - clamp(k.a, 0.0, 1.0)) * fond.rgb, vec3(0.0)), vec3(2.2)), 1.0); }""")
        _nuanceur.append(gpu.shader.create_from_info(i))
    return _nuanceur[0]


def _rien():
    if len(_nuanceur) < 2:
        _nuanceur.append(gpu.types.GPUTexture((1, 1), format="RGBA8"))
    return _nuanceur[1]


def anneau(f, loin):
    """Huit triangles entre le cadre f et un bord hors de la vue"""
    x0, y0, x1, y1 = f
    A, B = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [(x0 - loin, y0 - loin), (x1 + loin, y0 - loin), (x1 + loin, y1 + loin), (x0 - loin, y1 + loin)]
    return [q for i in range(4) for q in (A[i], B[i], B[i - 3], A[i], B[i - 3], A[i - 3])]


@contextlib.contextmanager
def a_plat(region):
    """En pixels de la zone, sans relief : avant les poignées, la vue est encore en volume"""
    profond = gpu.state.depth_test_get()
    with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
        gpu.matrix.load_matrix(Matrix.Identity(4))
        gpu.matrix.load_projection_matrix(Matrix(((2 / region.width, 0, 0, -1), (0, 2 / region.height, 0, -1), (0, 0, 1, 0), (0, 0, 0, 1))))
        gpu.state.depth_test_set("NONE")
        try:
            yield
        finally:
            gpu.state.depth_test_set(profond)


def entoure(tex, f0, tour0, f, tour, region, taille=None):
    """Peint ce qui est hors du cadre f, puis son trait. tex : toute une vue sans fond, prise quand son cadre était f0 et sa zone de cette taille ; agrandie, tirée ou tournée depuis, elle suit le cadre.
    Sans elle, il n'y a que la couleur de la fenêtre"""
    large, haut = taille or ((tex.width, tex.height) if tex else (1, 1))
    bord = f if tour.on else tuple(round(v) for v in f)
    pos = anneau(bord, 2 * (region.width + region.height))

    def lieu(x, y):
        x, y = (f0[i] + (v - f[i]) / (f[i + 2] - f[i]) * (f0[i + 2] - f0[i]) for i, v in enumerate((x, y)))
        x, y = tour0.screen(x, y)
        return (x / large, y / haut) if tex else (-1.0, -1.0)
    sh = _pinceau()
    with a_plat(region), tour.draw():
        gpu.state.blend_set("NONE")
        sh.bind()
        sh.uniform_float("fond", (*bpy.context.preferences.themes[0].view_3d.camera_passepartout[:3], 1.0))
        sh.uniform_sampler("img", tex or _rien())
        batch_for_shader(sh, "TRIS", {"pos": pos, "tex": [lieu(*q) for q in pos]}).draw(sh)
        p, (x0, y0, x1, y1) = Pen(), bord
        for q in ((x0 - 1, y0 - 1, x1 + 1, y0), (x0 - 1, y1, x1 + 1, y1 + 1), (x0 - 1, y0, x0, y1), (x1, y0, x1 + 1, y1)):
            tour.bar(p, *q, LIGNE)
        p.flush()


# ---------------------------------------------------------------- dessiner la vue sans son fond
@contextlib.contextmanager
def _nue(scene, vl, sp, n):
    """Le temps d'un dessin : ni fond, ni tracés, ni effets calés sur le cadre. Tout se règle sur la copie de travail de Blender : rien ne passe dans le projet"""
    e = scene.evaluated_get(vl.depsgraph)
    r, sh, o = e.render, sp.shading, sp.overlay
    avant = r.film_transparent, e.eevee.taa_samples, o.show_overlays, sh.use_compositor
    try:
        r.film_transparent, e.eevee.taa_samples = True, n
        if avant[2]:
            o.show_overlays = False
        if avant[3] != "DISABLED":
            sh.use_compositor = "DISABLED"
        with ombres.sans(scene, e):
            yield
    finally:
        r.film_transparent, e.eevee.taa_samples = avant[:2]
        _etat["sien"] = time.perf_counter() + .2
        if avant[2]:
            o.show_overlays = True
        if avant[3] != "DISABLED":
            sh.use_compositor = avant[3]


def dessine(scene, vl, sp, region, off, n):
    """Ce que montre la vue en ce moment, sans fond, dans la toile off"""
    r3 = sp.region_3d
    with _nue(scene, vl, sp, n):
        off.draw_view3d(scene, vl, sp, region, r3.view_matrix, r3.window_matrix, do_color_management=True, draw_background=False)


def _regard(c):
    r3, r = c.region_data, c.region
    return (c.scene.session_uid, c.scene.frame_current, _etat["tour"], r.width, r.height, c.space_data.shading.type, c.scene.render.preview_pixel_size,
            tuple(round(v, 5) for m in (r3.view_matrix, r3.window_matrix) for l in m for v in l))


def _refait(c, f, tour):
    """Redessine la vue sans son fond si elle a changé. Vite d'abord ; ses bords se lissent dès que rien ne bouge. Vrai : il faut la repeindre"""
    r = c.region
    k, cle, plein = r.as_pointer(), _regard(c), c.scene.eevee.taa_samples or 16
    for q in [q for q in _vues if q != k][1:]:          # une fenêtre fermée ne garde rien
        del _vues[q]
    v = _vues.setdefault(k, {"off": None, "cle": None, "n": 0, "pret": False})
    if v["cle"] == cle and (v["n"] >= plein or not v["pret"]):
        return False
    n = plein if v["cle"] == cle else 1
    if v["off"] is None or (v["off"].width, v["off"].height) != (r.width, r.height):
        v["off"] = gpu.types.GPUOffScreen(r.width, r.height, format="RGBA16F")
    dessine(c.scene, c.view_layer, c.space_data, r, v["off"], n)
    v.update(cle=cle, n=n, pret=False, f=f, tour=tour)
    if not any(w.screen.is_animation_playing for w in c.window_manager.windows):      # en lecture, l'image suivante arrive déjà
        bpy.app.timers.register(lambda a=c.area: _encore(a), first_interval=0)
        if n < plein:
            _plus_tard()
    return True


def _encore(a):
    """Minuteur : la vue se redessine, ses poignées par-dessus le pourtour neuf"""
    with contextlib.suppress(ReferenceError):           # la zone a pu être fermée entre-temps
        a.tag_redraw()


def _plus_tard():
    if bpy.app.timers.is_registered(_lisse):
        bpy.app.timers.unregister(_lisse)
    bpy.app.timers.register(_lisse, first_interval=CALME)


def _lisse():
    for v in _vues.values():
        v["pret"] = True
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            for r in a.regions if a.type == "VIEW_3D" else ():
                if r.as_pointer() in _vues:
                    r.tag_redraw()


def visible(f, tour, region):
    """Voit-on autre chose que le cadre ?"""
    return any(not (f[0] <= x <= f[2] and f[1] <= y <= f[3]) for x, y in (tour.flat(*q) for q in ((0, 0), (region.width, 0), (region.width, region.height), (0, region.height))))


def a_peindre(scene, region, sp):
    """(cadre, rotation) dans cette vue, si l'on y voit ce qui dépasse. None : rien à peindre"""
    if not in_comp(scene) or bpy.context.window_manager.ak_native or sp.shading.type not in {"MATERIAL", "RENDERED"} or not montre(scene):
        return None
    f = frame(SimpleNamespace(scene=scene), region, sp.region_3d)
    tour = f and canvas.Turn(sp.region_3d, f)
    return (f, tour) if f and visible(f, tour, region) else None


def _ici(c):
    """L'aperçu en lecture couvre tout à la fin (hors_cadre_garde.py) : rien à faire dessous"""
    return None if _etat["occupe"] or apercu_lecture.montre_ici(c.region) else a_peindre(c.scene, c.region, c.space_data)


def _sur(quoi):
    """Un dessin qui rate se dit une fois, et ne casse pas la vue"""
    def g():
        blend = gpu.state.blend_get()
        try:
            quoi(bpy.context)
        except Exception:
            e = traceback.format_exc()
            if e != _etat["dit"]:
                _etat["dit"] = e
                print("Nemo Kit, autour du cadre :", e, sep="\n")
        finally:
            _etat["occupe"] = False
            gpu.state.blend_set(blend)
    return g


def _peint(c, q):
    v = _vues.get(c.region.as_pointer())
    if v and v["cle"] and v["cle"][0] == c.scene.session_uid:
        entoure(v["off"].texture_color, v["f"], v["tour"], *q, c.region)


@_sur
def _avant(c):
    q = _ici(c)
    if q:
        _peint(c, q)


@_sur
def _apres(c):
    q = None if bpy.app.is_job_running("RENDER") else _ici(c)
    if q:
        _etat["occupe"] = True                          # dessiner la vue à part rappelle ces fonctions
        if _refait(c, *q):                              # le temps d'un geste, le pourtour neuf passe devant les poignées : mieux qu'un calque coupé en deux au bord du cadre
            _peint(c, q)


# ---------------------------------------------------------------- quand refaire
@bpy.app.handlers.persistent
def _change(_scene, dg=None):
    if not _vues or dg is None or apercu_cles.en_sourdine():      # l'aperçu change d'image pour lui-même, et revient
        return
    L = [u for u in dg.updates if not u.id.name.startswith(fusion_ordre.NAME)]      # l'écran des modes de fusion ne se voit que dans le cadre
    if not L or time.perf_counter() < _etat["sien"] and all(isinstance(u.id, bpy.types.Scene) and not (u.is_updated_geometry or u.is_updated_transform or u.is_updated_shading) for u in L):
        _etat["sien"] = 0.0                             # Blender signale une fois la scène dont on vient d'emprunter les réglages
        return
    _etat["tour"] += 1


@bpy.app.handlers.persistent
def _vide(*_a):
    """Autre projet, ou Blender qui se ferme : la carte graphique reprend tout"""
    _vues.clear()


ECOUTES = (("depsgraph_update_post", _change), ("load_pre", _vide), ("exit_pre", _vide))


def register():
    if bpy.app.background:
        return
    V = bpy.types.SpaceView3D
    _poignees.extend(V.draw_handler_add(f, (), "WINDOW", q) for f, q in ((_avant, "POST_VIEW"), (_apres, "POST_PIXEL")))
    for h, f in ECOUTES:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for p in _poignees:
        bpy.types.SpaceView3D.draw_handler_remove(p, "WINDOW")
    _poignees.clear()
    for h, f in ECOUTES:
        L = getattr(bpy.app.handlers, h)
        if f in L:
            L.remove(f)
    _vide()
    _nuanceur.clear()
