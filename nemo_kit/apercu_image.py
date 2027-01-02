"""L'aperçu en mémoire : prendre la compo à une image donnée, la garder sur la carte graphique, la remontrer. Rien ici ne décide quoi garder.
On ne dessine que si une fenêtre l'a déjà fait et qu'elle est toujours là : fenêtre fermée, Blender peut être sans carte graphique, et il tombe."""
import contextlib
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import anim2d, apercu_cadre, apercu_cles, apercu_course, apercu_moteur, apercu_objectif, film_apercu, fusion_tranches, fusion_vue, lit_posees, ombres
from .comp import frame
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


def _lit(x):
    out = []
    for p in x.bl_rna.properties:
        if p.type not in {"POINTER", "COLLECTION"} and not p.is_readonly:
            v = getattr(x, p.identifier)
            out.append((p.identifier, tuple(v) if getattr(p, "is_array", False) or isinstance(v, set) else v))
    return out


def regard(scene, at):
    """Tout ce qui, dans la vue, change l'image de la compo. Ni son zoom, ni sa place, ni son angle : l'image gardée les suit (apercu_peint.py). None : cette vue ne se garde pas"""
    _w, _a, _r, sp = at
    if apercu_cadre.mesure(scene, at) is None or scene.ak_see_shot or scene.render.use_border or bpy.context.window_manager.ak_native:
        return None                                     # l'instantané se montre à la place de la compo ; la zone cible n'en calcule qu'un morceau
    montre = [(k, getattr(sp, k)) for k in dir(sp) if k.startswith("show_object_viewport_")]
    dit = apercu_moteur.nom(scene)
    return dit + repr((film_apercu.regard(scene), _vide(scene), [q for q in _lit(sp.shading) if q[0] != "use_compositor"], apercu_cadre.DESSOUS.reglage(sp), montre, sp.local_view is not None, sp.use_local_collections, sp.use_render_border, sp.clip_start, sp.clip_end,
                 bpy.context.preferences.system.anisotropic_filter))


def _vide(scene):
    """Le damier et la couche Alpha ont besoin de ce qui est vide ; ailleurs, le fond compte comme une image"""
    return scene.render.film_transparent and (scene.ak_alpha or scene.ak_channel == "A")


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


def _pose(quoi, tex, org, coins):
    sh = _nuanceur(quoi)
    gpu.state.blend_set("NONE")
    sh.bind()
    sh.uniform_float("org", org)
    sh.uniform_sampler("img", tex)
    batch_for_shader(sh, "TRI_FAN", {"pos": coins}).draw(sh)


def _coins(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def _copie(tex, org, taille, dans):
    """Recopie un morceau d'une image dans une autre, au pixel"""
    from mathutils import Matrix
    fb = gpu.types.GPUFrameBuffer(color_slots=[dans])
    with fb.bind(), gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
        gpu.matrix.load_matrix(Matrix.Identity(4))
        gpu.matrix.load_projection_matrix(Matrix(((2 / taille[0], 0, 0, -1), (0, 2 / taille[1], 0, -1), (0, 0, 1, 0), (0, 0, 0, 1))))
        _pose("copie", tex, org, _coins(0, 0, *taille))


def montre(tex, c):
    """Peint une image gardée à sa place, pixel pour pixel. c : (x, y, largeur, hauteur)"""
    _pose("ecran", tex, (-c[0], -c[1]), _coins(*c))


def montre_dans(tex, coins):
    """Peint une image de toute la vue, dans ces quatre coins"""
    _pose("ecran", tex, (0, 0), coins)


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
        for k in ("toiles", "effets", "toile", "avant", "films"):
            _gpu.pop(k, None)
        _gpu["fenetre"] = f


def double(tex, taille):
    """Une copie à garder de ce qui vient d'être dessiné : la toile, elle, ressert"""
    t = _texture(taille)
    _copie(tex, (0, 0), taille, t)
    return t


def rends(images):
    _libres.extend(images)
    images.clear()


def _texture(taille):
    for i, t in enumerate(_libres):
        if (t.width, t.height) == taille:
            return _libres.pop(i)
    return gpu.types.GPUTexture(taille, format="RGBA8")


def depuis(points):
    """Une image pour la carte graphique, d'après ses points de 0 à 1 (hauteur, largeur, 4)"""
    h, w, _n = points.shape
    return gpu.types.GPUTexture((w, h), format="RGBA8", data=gpu.types.Buffer("FLOAT", points.shape, points))


def oublie():
    """Kit éteint, ou autre projet"""
    _libres.clear()
    _gpu.clear()
    apercu_objectif.oublie()
    apercu_moteur.oublie()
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


def filme(scene, at, n):
    """Les compos posées « par leur caméra » se filment à l'image où l'on est"""
    film_apercu.prend(scene, at, n, _gpu.setdefault("films", {}))


def _va(scene, at, f, n):
    """Amène la compo à l'image f, calques, vue et modes de fusion compris. False : pas possible maintenant"""
    if scene.frame_current != f or scene.frame_subframe:
        scene.frame_set(f)
    else:
        at[0].view_layer.update()
    filme(scene, at, n)
    at[3].region_3d.update()                            # la caméra a pu bouger, ou changer d'échelle : la vue ne le sait qu'à son prochain dessin
    return _fond(scene, at, n)


def _dessine(scene, at, n, taille, vue, proj, ou, vide=False):
    """La vue dessinée à part ; avec un flou de profondeur, depuis tout l'objectif"""
    with ou:
        if apercu_objectif.voulu(scene):
            return apercu_objectif.moyenne(scene, at[0].view_layer.depsgraph, n, taille, vue, proj, lambda v, p, k: _une(scene, at, k, taille, v, p, vide))
        return _une(scene, at, n, taille, vue, proj, vide)


def _une(scene, at, n, taille, vue, proj, vide):
    """La vue dessinée à part, en n échantillons, sans ses tracés. vide : le fond reste transparent. Rend la toile : elle resservira"""
    w, _a, r, sp = at
    toile, e = _gpu.get("toile"), scene.evaluated_get(w.view_layer.depsgraph)
    if toile is None or (toile.width, toile.height) != taille:
        toile = None
        _gpu.pop("toile", None)
        toile = _gpu["toile"] = gpu.types.GPUOffScreen(*taille, format="RGBA8")      # une seule à la fois : Blender garde pour chacune de quoi dessiner toute une vue
    avant = e.eevee.taa_samples, sp.overlay.show_overlays, e.render.preview_pixel_size
    try:
        e.eevee.taa_samples, sp.overlay.show_overlays, e.render.preview_pixel_size = n, False, "1"        # la toile a déjà la taille voulue
        with ombres.sans(scene, e):
            toile.draw_view3d(scene, w.view_layer, sp, r, vue, proj, do_color_management=True, draw_background=not (vide or _vide(scene)))
    finally:
        e.eevee.taa_samples, sp.overlay.show_overlays, e.render.preview_pixel_size = avant
    return toile


def prend(scene, at, f, n):
    """(image, octets, échantillons) de toute la compo à l'image f, en n échantillons ; le moteur 2D, lui, la finit tout de suite. La compo reste à l'image f : à l'appelant de revenir. None : pas possible maintenant"""
    if not possible():
        return None
    tex = apercu_moteur.prend(scene, at, f, _texture)
    if tex is not None:
        return tex, tex.width * tex.height * 4, max(n, scene.eevee.taa_samples or 16)
    apercu_course.blender(apercu_moteur.qui(scene), n)
    if not _va(scene, at, f, n):
        return None
    q, dg = apercu_cadre.mesure(scene, at), at[0].view_layer.depsgraph
    if q is None:
        return None
    cam = scene.camera.evaluated_get(dg)
    toile = _dessine(scene, at, n, q[2], cam.matrix_world.normalized().inverted(), apercu_cadre.projection(scene, dg, *q[:2]), apercu_cadre.seul(scene, at))
    tex = _texture(q[2])
    _copie(toile.texture_color, (0, 0), q[2], tex)
    return tex, q[2][0] * q[2][1] * 4, n


def prend_vue(scene, at, f, n):
    """L'image de la vue telle qu'elle est à l'écran, au pixel, même tournée ou agrandie : elle ne sert qu'à couvrir l'image où l'on est. None : pas possible maintenant"""
    if not possible() or not _va(scene, at, f, n):
        return None
    r, r3, taille = at[2], at[3].region_3d, (at[2].width, at[2].height)
    toile = _dessine(scene, at, n, taille, r3.view_matrix, r3.window_matrix, contextlib.nullcontext())
    tex = _texture(taille)
    _copie(toile.texture_color, (0, 0), taille, tex)
    return tex


def cadrage(scene, at):
    """Ce que la vue montre de la compo : son zoom, sa place, son angle"""
    r3 = at[3].region_3d
    return at[2].width, at[2].height, round(r3.view_camera_zoom, 4), tuple(r3.view_camera_offset), getattr(r3, "view_camera_roll", 0.0), getattr(r3, "use_view_flip_x", False), scene.render.preview_pixel_size


@contextlib.contextmanager
def ailleurs(scene, at, longue=True, pour=""):
    """Le temps de prendre des images ailleurs : la compo revient ensuite où elle était, et la vue n'a rien vu passer. longue, pour : voir apercu_moteur.seance"""
    ici, sous = scene.frame_current, scene.frame_subframe
    _chez_soi()
    at[0].view_layer.update()                           # ce que Blender a encore à signaler, avant qu'on cesse de l'écouter
    with apercu_cles.muet(), lit_posees.serie(), anim2d.comme_lu(scene, at[0].view_layer), _a_part(), film_apercu.a_part(_gpu.setdefault("films", {})):
        try:
            apercu_moteur.seance(scene, longue, pour)
            yield
        finally:
            apercu_moteur.ferme()
            if (scene.frame_current, scene.frame_subframe) != (ici, sous):
                scene.frame_set(ici, subframe=sous)
                at[3].region_3d.update()


def permis(scene):
    """La compo peut-elle se garder telle qu'elle est affichée ? (lieu, regard), ou None"""
    if bpy.app.background or not in_comp(scene) or not (bpy.context.mode == "OBJECT" or scene.ak_2d and "GREASE_PENCIL" in bpy.context.mode):
        return None
    at = place(scene)
    q = at and regard(scene, at)
    return (at, q) if q else None
