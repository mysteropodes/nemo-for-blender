"""L'aperçu en mémoire : prendre l'image de la vue à une image donnée, la garder sur la carte graphique, la remontrer. Rien ici ne décide quoi garder.
On ne dessine que si une fenêtre l'a déjà fait et qu'elle est toujours là : fenêtre fermée, Blender peut être sans carte graphique, et il tombe."""
import contextlib
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import anim2d, apercu_cles, fusion_tranches, fusion_vue
from .comp import frame
from .filmed import films
from .units import in_comp

_gpu = {}                                               # nuanceurs et toiles de travail
_libres = []                                            # images rendues par la réserve : libérées, ou reprises, au prochain dessin
_vues = [None]                                          # les fenêtres au dernier dessin


# ---------------------------------------------------------------- où
def place(scene):
    """(fenêtre, aire, région, vue) où la compo se voit par sa caméra, ou None : la plus grande"""
    best = None
    for w in bpy.context.window_manager.windows if scene.camera else ():
        if w.scene != scene:
            continue
        for a in w.screen.areas:
            sp = a.spaces.active
            if a.type == "VIEW_3D" and sp.region_3d and sp.region_3d.view_perspective == "CAMERA" and sp.shading.type in {"MATERIAL", "RENDERED"} and not sp.region_quadviews:
                r = next(r for r in a.regions if r.type == "WINDOW")
                if r.width > 8 and r.height > 8 and (best is None or r.width * r.height > best[2].width * best[2].height):
                    best = w, a, r, sp
    return best


def cadre(scene, at):
    """La compo à l'écran, en pixels entiers de la zone : (x, y, largeur, hauteur). None hors de la vue"""
    f = frame(type("C", (), {"region": at[2], "space_data": at[3], "scene": scene}), at[2], at[3].region_3d)
    if not f:
        return None
    x0, y0, x1, y1 = max(0, round(f[0])), max(0, round(f[1])), min(at[2].width, round(f[2])), min(at[2].height, round(f[3]))
    return (x0, y0, x1 - x0, y1 - y0) if x1 - x0 > 4 and y1 - y0 > 4 else None


def tournee(r3):
    """La vue est-elle tournée ou retournée (canvas.py) ? Le cadre n'est alors plus droit à l'écran"""
    return abs(getattr(r3, "view_camera_roll", 0.0)) > 1e-6 or getattr(r3, "use_view_flip_x", False)


def _lit(x):
    out = []
    for p in x.bl_rna.properties:
        if p.type not in {"POINTER", "COLLECTION"} and not p.is_readonly:
            v = getattr(x, p.identifier)
            out.append((p.identifier, tuple(v) if getattr(p, "is_array", False) or isinstance(v, set) else v))
    return out


def regard(scene, at):
    """Tout ce qui, dans la vue, change l'image : sa place, son zoom, ses réglages d'affichage. None : cette vue ne se garde pas"""
    w, a, r, sp = at
    r3, c = sp.region_3d, cadre(scene, at)
    if c is None or scene.ak_channel != "RGB" or scene.ak_exposure or scene.ak_alpha or scene.ak_see_shot or scene.ak_2d and scene.ak_flot.look != "NONE" or scene.render.use_border or bpy.context.window_manager.ak_native:
        return None                                     # couches, exposition, damier, instantané : la barre du viewer les peint par-dessus l'image
    if tournee(r3):
        return None
    montre = [(k, getattr(sp, k)) for k in dir(sp) if k.startswith("show_object_viewport_")]
    return repr((r.width, r.height, c, round(r3.view_camera_zoom, 4), tuple(r3.view_camera_offset), _lit(sp.shading), montre, sp.local_view is not None, sp.use_local_collections, sp.use_render_border, sp.clip_start, sp.clip_end,
                 bpy.context.preferences.system.anisotropic_filter))


# ---------------------------------------------------------------- la carte graphique
def _nuanceur(quoi):
    if quoi not in _gpu:
        i = gpu.types.GPUShaderCreateInfo()
        i.push_constant("VEC2", "org")
        i.sampler(0, "FLOAT_2D", "img")
        i.vertex_in(0, "VEC2", "pos")
        i.fragment_out(0, "VEC4", "c")
        i.push_constant("MAT4", "ModelViewProjectionMatrix")
        i.vertex_source("void main() { gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0); }")
        # la surcouche de la vue est encore passée en gamma 2,2 par Blender : on l'enlève d'avance, et l'image revient telle qu'elle était
        i.fragment_source("void main() { vec4 k = texelFetch(img, ivec2(gl_FragCoord.xy + org), 0); c = " + ("k; }" if quoi == "copie" else "vec4(pow(max(k.rgb, vec3(0.0)), vec3(2.2)), 1.0); }"))
        _gpu[quoi] = gpu.shader.create_from_info(i)
    return _gpu[quoi]


def _pose(quoi, tex, org, boite):
    x, y, w, h = boite
    sh = _nuanceur(quoi)
    gpu.state.blend_set("NONE")
    sh.bind()
    sh.uniform_float("org", org)
    sh.uniform_sampler("img", tex)
    batch_for_shader(sh, "TRI_FAN", {"pos": [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]}).draw(sh)


def _copie(tex, org, taille, dans):
    """Recopie un morceau d'une image dans une autre, au pixel"""
    from mathutils import Matrix
    fb = gpu.types.GPUFrameBuffer(color_slots=[dans])
    with fb.bind(), gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
        gpu.matrix.load_matrix(Matrix.Identity(4))
        gpu.matrix.load_projection_matrix(Matrix(((2 / taille[0], 0, 0, -1), (0, 2 / taille[1], 0, -1), (0, 0, 1, 0), (0, 0, 0, 1))))
        _pose("copie", tex, org, (0, 0, *taille))


def montre(tex, c):
    """Peint une image gardée à sa place, dans le dessin de la vue"""
    _pose("ecran", tex, (-c[0], -c[1]), c)


def vue_dessinee():
    """À chaque dessin de la vue : le moment sûr pour libérer ce qui ne sert plus"""
    _vues[0] = fenetres()
    del _libres[8:]                                     # quelques-unes resservent : en créer une coûte plus que la remplir


def fenetres():
    return tuple(w.as_pointer() for w in bpy.context.window_manager.windows)


def reveille(at):
    """Une fenêtre s'est ouverte ou fermée : on attend que la vue se redessine, et on le lui demande, sinon rien ne reprendrait avant le prochain geste"""
    if _vues[0] != fenetres():
        at[2].tag_redraw()


def possible():
    """Peut-on dessiner hors d'un dessin de fenêtre ? Seulement si rien n'a changé depuis le dernier"""
    if bpy.app.background or _vues[0] != fenetres() or bpy.app.is_job_running("RENDER"):
        return False
    try:
        _gpu["sonde"] = gpu.types.GPUOffScreen(4, 4)    # sans carte graphique, Blender le refuse au lieu de tomber
        return True
    except Exception:
        return False


def _chez_soi():
    """Chaque fenêtre a ses toiles : celles faites pendant qu'une autre était active ne servent pas ici"""
    f = gpu.state.active_framebuffer_get()
    if _gpu.get("fenetre") is not f:
        for k in ("toiles", "effets", "toile", "avant"):
            _gpu.pop(k, None)
        _gpu["fenetre"] = f


def rends(images):
    _libres.extend(images)
    images.clear()


def _texture(taille):
    for i, t in enumerate(_libres):
        if (t.width, t.height) == taille:
            return _libres.pop(i)
    return gpu.types.GPUTexture(taille, format="RGBA8")


def oublie():
    """Kit éteint, ou autre projet"""
    _libres.clear()
    _gpu.clear()
    _vues[0] = None


# ---------------------------------------------------------------- prendre une image
@contextlib.contextmanager
def _a_part():
    """Les modes de fusion ont leur image à eux dans la vue : ce qu'on y calcule pour l'aperçu ne doit pas s'y voir. Toiles, état et image sont rendus à la fin"""
    V, P, o = fusion_vue._view, fusion_tranches._pool, fusion_vue._find(bpy.context.scene) if fusion_vue._view else None
    etat, toiles, vu, img = dict(V), P[:], o is not None and o.hide_viewport, fusion_vue._picture(o) if o is not None else None
    if img is not None and "tex" in V:
        t = V["tex"]
        if "avant" not in _gpu or (_gpu["avant"].width, _gpu["avant"].height) != (t.width, t.height):
            _gpu["avant"] = gpu.types.GPUTexture((t.width, t.height), format="RGBA16F")
        _copie(t, (0, 0), (t.width, t.height), _gpu["avant"])
    P[:] = _gpu.get("toiles", [])
    V.pop("off", None)
    if "effets" in _gpu:
        V["off"] = _gpu["effets"]
    try:
        yield
    finally:
        _gpu["toiles"], P[:] = P[:], toiles
        if "off" in V:
            _gpu["effets"] = V["off"]
        if o is not None and o.hide_viewport != vu:     # changer d'image l'a caché : Blender doit le savoir tant que personne n'écoute
            o.hide_viewport = vu
        bpy.context.view_layer.update()
        V.clear()
        V.update(etat)
        if img is not None:
            if "tex" in etat and tuple(img.size) == (etat["tex"].width, etat["tex"].height):
                _copie(_gpu["avant"], (0, 0), tuple(img.size), etat["tex"])
            else:
                V["stale"] = True


def _fond(scene, at, n):
    """L'image des modes de fusion et des calques d'effets, à l'image où l'on est. False : elle ne peut pas se faire maintenant"""
    if not fusion_vue.wanted(scene) or fusion_vue.place(scene) is None:
        return True
    lieu = fusion_vue.place(scene)
    plan = fusion_vue._plan(scene, lieu)
    if lieu[1] != at[1]:
        return False
    if not plan:
        o = fusion_vue._find(scene)
        if o is not None and not o.hide_viewport:
            o.hide_viewport = True
            at[0].view_layer.update()
        return True
    taille = fusion_vue._size(scene, lieu)
    o = fusion_vue._screen(scene, taille)
    if plan["fx"]:
        fusion_vue._asides(scene, taille, plan["fx"])
    at[0].view_layer.update()
    V = fusion_vue._view
    V.update(plan, img=fusion_vue._picture(o), stale=False, fine=True, job=None, go=False)
    for _q in fusion_vue._compose(scene, lieu, n):
        pass
    return True


def prend(scene, at, f, n):
    """(image, octets, cadre) de la compo à l'image f, en n échantillons. La compo reste à l'image f : à l'appelant de revenir. None : pas possible maintenant"""
    w, _a, r, sp = at
    c = cadre(scene, at)
    if c is None or not possible():
        return None
    if scene.frame_current != f or scene.frame_subframe:
        scene.frame_set(f)
    else:
        w.view_layer.update()
    sp.region_3d.update()                               # la caméra a pu bouger, ou changer d'échelle : la vue ne le sait qu'à son prochain dessin
    if not _fond(scene, at, n):
        return None
    toile = _gpu.get("toile")
    if toile is None or (toile.width, toile.height) != (r.width, r.height):
        toile = _gpu["toile"] = gpu.types.GPUOffScreen(r.width, r.height, format="RGBA8")
    e, r3 = scene.evaluated_get(w.view_layer.depsgraph), sp.region_3d
    avant = e.eevee.taa_samples, sp.overlay.show_overlays
    try:
        e.eevee.taa_samples, sp.overlay.show_overlays = n, False
        with fusion_vue.offscreen(scene, w.view_layer, r, sp):
            toile.draw_view3d(scene, w.view_layer, sp, r, r3.view_matrix, r3.window_matrix, do_color_management=True, draw_background=True)
    finally:
        e.eevee.taa_samples, sp.overlay.show_overlays = avant
    tex = _texture(c[2:])
    _copie(toile.texture_color, c[:2], c[2:], tex)
    return tex, c[2] * c[3] * 4, c


@contextlib.contextmanager
def ailleurs(scene, at):
    """Le temps de prendre des images ailleurs : la compo revient ensuite où elle était, et la vue n'a rien vu passer"""
    ici, sous = scene.frame_current, scene.frame_subframe
    _chez_soi()
    with apercu_cles.muet(), anim2d.comme_lu(scene, at[0].view_layer), _a_part():
        try:
            yield
        finally:
            if (scene.frame_current, scene.frame_subframe) != (ici, sous):
                scene.frame_set(ici, subframe=sous)
                at[3].region_3d.update()


def permis(scene):
    """La compo peut-elle se garder telle qu'elle est affichée ? (lieu, regard), ou None"""
    if bpy.app.background or not in_comp(scene) or not (bpy.context.mode == "OBJECT" or scene.ak_2d and "GREASE_PENCIL" in bpy.context.mode) or films(scene):
        return None                                     # une compo « par sa caméra » se dessine avec la vue (film_vue.py) : hors d'elle, son image serait celle d'avant
    at = place(scene)
    q = at and regard(scene, at)
    return (at, q) if q else None
