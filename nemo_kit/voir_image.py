"""Les viewers en plus : l'image d'une compo qui n'est pas celle qu'on a ouverte, effets et modes de fusion compris. Blender ne montre qu'une scène par fenêtre ;
la compo se dessine donc à part, avec les réglages de la vue de la compo ouverte, puis son image se pose dans le viewer (voir_vue.py)."""
import contextlib
import types
import bpy
from . import anim2d, apercu_cadre, apercu_cles, apercu_image, comp_lu, fusion_ordre, fusion_vue, profondeur, temps_lecture, voir_suivi


# ---------------------------------------------------------------- où et quand
def hote():
    """(fenêtre, aire, région, vue) : la plus grande vue 3D. C'est elle qui prête ses réglages au dessin"""
    best = None
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            r = next((r for r in a.regions if r.type == "WINDOW"), None) if a.type == "VIEW_3D" else None
            if r and r.width > 8 and r.height > 8 and (best is None or r.width * r.height > best[2].width * best[2].height):
                best = w, a, r, a.spaces.active
    return best


def _descend(haut, f, bas):
    """L'image de la compo « bas » quand celle où elle est posée est à l'image f ; None si elle n'y est pas, ou sans temps à elle"""
    pile, vues = [(haut, f)], {haut}
    while pile:
        c, t = pile.pop(0)
        for k in comp_lu.uses(c):
            s = comp_lu.comp_of(k)
            if s is None or s in vues or not temps_lecture.on_(k):
                continue
            g = temps_lecture.case(temps_lecture.image(k, temps_lecture.clock(c, t)(k), c))
            if s == bas:
                return g
            vues.add(s)
            pile.append((s, g))
    return None


def _remonte(haut, bas, but):
    """L'image de « haut » où « bas » est à l'image but : de proche en proche depuis celle où l'on est. None si elle ne passe jamais"""
    f, vues = haut.frame_current, set()
    for _ in range(12):
        if f in vues:
            break
        vues.add(f)
        g = _descend(haut, f, bas)
        if g is None:
            return None
        if g == but:
            return f if haut.frame_start <= f <= haut.frame_end else None
        f = max(haut.frame_start, min(haut.frame_end, f + but - g))
    return None


def image_de(s, ouverte):
    """L'image que montre la compo s : elle suit la tête de lecture de la compo ouverte si l'une est posée dans l'autre ; sinon, elle reste à la sienne"""
    if s == ouverte:
        return s.frame_current
    f = None
    if s in comp_lu.parts(ouverte):
        f = _descend(ouverte, ouverte.frame_current, s)
    elif ouverte in comp_lu.parts(s):
        f = _remonte(s, ouverte, ouverte.frame_current)
    return s.frame_current if f is None else max(s.frame_start, min(s.frame_end, f))


def liees(a, b):
    """Changer l'une peut-il changer l'image de l'autre ?"""
    return a == b or b in comp_lu.parts(a) or a in comp_lu.parts(b)


# ---------------------------------------------------------------- dessiner
@contextlib.contextmanager
def _reglee(sp):
    """La vue qui prête ses réglages est peut-être en fil de fer : le viewer, lui, montre toujours la compo finie"""
    sh, avant = sp.shading, sp.shading.type
    try:
        if avant not in {"MATERIAL", "RENDERED"}:
            sh.type = "MATERIAL"
        yield
    finally:
        if sh.type != avant:
            sh.type = avant


@contextlib.contextmanager
def _de_biais(sp):
    """Une vue 3D se dessine sans le compositeur : ses effets sont calés sur la caméra"""
    sh, avant = sp.shading, sp.shading.use_compositor
    try:
        if avant != "DISABLED":
            sh.use_compositor = "DISABLED"
        yield
    finally:
        if sh.use_compositor != avant:
            sh.use_compositor = avant


@contextlib.contextmanager
def _transparent(s, vide):
    """Le damier et la couche Alpha montrent ce qui est vide : le fond ne se dessine pas"""
    avant = s.render.film_transparent
    try:
        if vide and not avant:
            s.render.film_transparent = True
        yield
    finally:
        if s.render.film_transparent != avant:
            s.render.film_transparent = avant
            s.view_layers[0].update()


def _fond(s, at, taille, n, face=True):
    """L'image des modes de fusion et des calques d'effets, posée sur l'écran de cette compo-là ; face : vue par la caméra, sinon l'écran se cache.
    La compo ouverte n'a qu'un écran, celui que montre aussi la grande vue : il garde sa taille à elle, sinon elle deviendrait floue"""
    lieu = fusion_vue.place(s) if face else None
    taille = fusion_vue._size(s, lieu) if lieu else taille
    vl, o = at[0].view_layer, fusion_vue._find(s)
    plan = fusion_vue._plan(s, at) if face and fusion_ordre.wanted(s) and not profondeur.etranger(s) else None
    if not plan:
        if o is not None and not o.hide_viewport:
            o.hide_viewport = True
            vl.update()
        return
    o = fusion_vue._screen(s, taille)
    if plan["fx"]:
        fusion_vue._asides(s, taille, plan["fx"])
        fusion_vue._follow(s)
    vl.update()
    fusion_vue._view.update(plan, img=fusion_vue._picture(o), stale=False, fine=True, job=None, go=False)
    for _q in fusion_vue._compose(s, at, n):
        pass


def _faite(s, vide):
    """L'image des modes de fusion est-elle déjà prête dans la grande vue ? Elle ressert telle quelle : ni calcul ni mémoire de plus"""
    V, lieu = fusion_vue._view, fusion_vue.place(s)
    if not lieu or vide or fusion_vue.ESSAI or V.get("scene") != s.name or "tex" not in V or V.get("stale") or not V.get("fine"):
        return False
    o = fusion_vue._find(s)
    return o is not None and not o.hide_viewport and tuple(fusion_vue._picture(o).size) == fusion_vue._size(s, lieu)


def _allege():
    """L'image est lissée : les toiles des modes de fusion, lourdes, se referont au prochain changement"""
    for k in ("toiles", "effets"):
        apercu_image._gpu.pop(k, None)


def _remet(vl, compos):
    """Rend sa place à chaque calque de la compo ouverte. Blender l'écrit d'après la dernière compo calculée ; or une compo qui se sert
    d'un calque sans le montrer elle-même l'y pose de travers, et les poignées du calque resteraient en arrière.
    La compo ouverte passe donc en dernier ; les autres d'abord, sinon Blender les recalculerait plus tard et y verrait un changement"""
    dg = vl.depsgraph
    L = [o for o in vl.objects if o.matrix_world != o.evaluated_get(dg).matrix_world]
    for o in L:
        o.update_tag(refresh={"OBJECT"})
    if L:
        for s in compos:
            s.view_layers[0].update()
        vl.update()


def prend(s, lieu, f, taille, n, autres=(), regard=None, vide=False, fin=False, note=None):
    """L'image de la compo s à son image f, en n échantillons, à cette taille ; autres : les compos des autres viewers ; regard : (vue, projection) d'une vue 3D ; vide : garder la transparence ; fin : c'est l'image lissée, la dernière ; note : appelée quand tout est à sa place, à cette image-là. None : pas possible maintenant"""
    if not apercu_image.possible() or s.camera is None:
        return None
    ici = lieu[0].scene
    lieu[0].view_layer.update()                         # d'abord la compo ouverte : _remet compare avec ce qu'elle vient de calculer
    vl = s.view_layers[0]
    at = types.SimpleNamespace(view_layer=vl), *lieu[1:]
    avant, faite = s.frame_current, regard is None and s == ici and s.frame_current == f and _faite(s, vide)
    apercu_image._chez_soi()
    with apercu_cles.muet(), anim2d.comme_lu(s, vl), apercu_image._a_part(), _reglee(at[3]), _transparent(s, vide):
        fusion_vue._view.clear()
        with bpy.context.temp_override(scene=s, view_layer=vl):
            if s.frame_current != f:
                s.frame_current = f
            vl.update()
            with voir_suivi.en_direct(s, f, ici):
                if not faite:
                    _fond(s, at, taille, n, regard is None)
                dg, r = vl.depsgraph, s.render
                if regard is None:
                    cam = s.camera.evaluated_get(dg)
                    regard = cam.matrix_world.normalized().inverted(), cam.calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y, scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)
                    ou = apercu_cadre.seul(s, at)
                else:
                    ou = _de_biais(at[3])
                if note:
                    note(s)
                toile = apercu_image._dessine(s, at, n, taille, *regard, ou, vide)
                tex = apercu_image._texture(taille)
                apercu_image._copie(toile.texture_color, (0, 0), taille, tex)
        if s.frame_current != avant:                    # chaque compo garde sa tête de lecture : on la retrouve où on l'a laissée. Calculée ici, sinon Blender le ferait plus tard et y verrait un changement
            s.frame_current = avant
            vl.update()
        _remet(lieu[0].view_layer, {s, *autres} - {ici})                 # ici, tant que personne n'écoute : l'aperçu gardé en mémoire n'est pas à refaire
        if fin and not faite:
            _allege()
    return tex
