"""Une scène 3D dans une compo, comme un calque : elle s'y voit par sa propre caméra, avec ses lumières et son ciel, et ses objets cachent
les calques placés derrière eux. Rien n'est copié : le calque montre les objets de la scène, qui continuent de vivre chez elle.
La place est calculée dans decor_pose.py, les lumières et le ciel dans decor_lumiere.py ; ce qui change après coup est suivi par decor_veille.py."""
import json
import bpy
from . import comp, decor_lumiere as lumiere, decor_pose as pose, reperes
from .decor_marques import MARQUE, MONDE, PROF, du, est

VUE, AVANT, SIGNE, OEIL = "ak_decor_vue", "ak_decor_avant", "ak_decor_signe", "ak_decor_oeil"        # sur la compo : sa caméra et ses réglages d'avant ; sur le calque : l'état de la scène quand il a été accordé, et sa caméra, qu'un pilote seul ne ferait pas garder dans le fichier
MONTRES = {"MESH", "CURVE", "CURVES", "SURFACE", "FONT", "META", "VOLUME", "POINTCLOUD", "GREASEPENCIL"}
EEVEE = "BLENDER_EEVEE"
COULEURS = "ak_decor_couleurs"                          # sur le calque : la compo garde ses propres couleurs


def scenes():
    """Les scènes 3D du projet"""
    return [s for s in bpy.data.scenes if not reperes.in_comp(s) and not reperes.backstage(s)]


def refus(s):
    """Pourquoi cette scène ne se pose pas, ou None"""
    if s is None or reperes.in_comp(s):
        return "Seule une scène 3D se pose ainsi"
    if s.camera is None or s.camera.type != "CAMERA":
        return "Cette scène n'a pas de caméra : ajoutez-en une, la compo la suivra"
    return None


# ---------------------------------------------------------------- ce qu'on montre
def _caches(l, haut=False, out=None):
    """Les dossiers éteints pour le rendu, ou écartés de la scène"""
    out = set() if out is None else out
    for q in l.children:
        eteint = haut or q.exclude or q.collection.hide_render
        if eteint:
            out.add(q.collection)
        _caches(q, eteint, out)
    return out


def montres(s):
    """Les objets de la scène qui se dessinent, et ses lumières"""
    non = _caches(s.view_layers[0].layer_collection)
    objets, lampes = [], []
    for o in s.objects:
        if o is None or o.hide_render and not o.animation_data or non and all(c in non for c in o.users_collection if c == s.collection or c in s.collection.children_recursive):
            continue
        if o.type == "LIGHT":
            lampes.append(o)
        elif o.type in MONTRES or o.type == "EMPTY" and o.instance_type == "COLLECTION" and not est(o):
            objets.append(o)
    return objets, lampes


def _reglages(x):
    """Les réglages simples d'un bloc de réglages"""
    out = {}
    for p in x.bl_rna.properties:
        if p.is_readonly or p.identifier in DEDUITS or p.type not in {"BOOLEAN", "INT", "FLOAT", "ENUM", "STRING"} or getattr(p, "is_enum_flag", False):
            continue
        v = getattr(x, p.identifier)
        out[p.identifier] = v if isinstance(v, (bool, int, float, str)) else list(v)
    return out


BLOCS = ("view_settings", "eevee", "cycles")
SIENS = {"taa_samples", "preview_samples"}              # la finesse de la vue reste celle de la compo
DEDUITS = {"white_balance_whitepoint"}                  # calculé par Blender d'après la température et la teinte


def _egal(a, b):
    return abs(a - b) < 1e-3 if isinstance(a, float) and isinstance(b, float) else a == b


def _etat(s):
    """Ce qui fait l'image d'une scène : son moteur, sa finesse, ses couleurs"""
    return {"engine": s.render.engine, **{b: _reglages(getattr(s, b)) for b in BLOCS if getattr(s, b, None) is not None}}


def change_couleurs(c, s):
    """Les couleurs de cette scène changeraient-elles celles des calques ? → leur nom, ou rien"""
    a, b = json.loads(c.get(AVANT) or "{}").get("view_settings") or _reglages(c.view_settings), _reglages(s.view_settings)
    return b["view_transform"] if any(not _egal(a.get(n), b.get(n)) for n in ("view_transform", "look", "exposure", "gamma")) else ""


def _voulu(c, k, s):
    """Les réglages à donner à la compo : ceux de la scène, sauf les couleurs si le calque garde celles de la compo"""
    E = _etat(s)
    if k.get(COULEURS):
        E["view_settings"] = json.loads(c.get(AVANT) or "{}").get("view_settings") or E["view_settings"]
    return E


def couleurs(c, k, siennes):
    """siennes : la compo garde ses couleurs, et la scène 3D s'y plie ; sinon c'est l'inverse"""
    k[COULEURS] = int(siennes)
    accorder(c, k)


def _mettre(c, E):
    c.render.engine = E["engine"]
    for b in (BLOCS[0], *BLOCS):                        # deux fois : le « look » dépend de la transformation, lue après lui
        x = getattr(c, b, None)
        for n, v in E.get(b, {}).items() if x is not None else ():
            if n not in SIENS and not _egal(getattr(x, n, v), v):
                try:
                    setattr(x, n, v)
                except (TypeError, AttributeError, ValueError):       # un réglage que cette machine n'a pas
                    pass


def _lampe(d):
    """Les réglages d'une lumière que sa copie ne suit pas toute seule : ses choix, ses interrupteurs, ses nœuds"""
    out = {} if d.animation_data else {n: v for n, v in _reglages(d).items() if isinstance(v, (bool, str)) and n != "name"}
    return [d.type, out, lumiere.noeuds(d.node_tree) if d.use_nodes else ""]


def signe(c, k, s):
    """L'état de la scène, vu de la compo : tant qu'il ne change pas, il n'y a rien à accorder"""
    objets, lampes = montres(s)
    cam = s.camera
    d = cam and cam.data
    f = d and d.dof
    q = [k.name, k.instance_collection.name if k.instance_collection else "", [o.name for o in objets], [(o.name, bool(o.animation_data), _lampe(o.data)) for o in lampes], lumiere.empreinte(s.world), bool(k.get(COULEURS)), comp.size_units(c), c.camera.name if c.camera else "",
         cam and (cam.name, d.name, d.type, d.sensor_fit, round(d.sensor_width, 4), round(d.sensor_height, 4), f.use_dof, f.focus_object.name if f.focus_object else "", f.aperture_blades, round(f.aperture_rotation, 4), round(f.aperture_ratio, 4)), _etat(s)]
    return json.dumps(q, default=str)


# ---------------------------------------------------------------- poser, accorder, enlever
def _change(c, a, b):
    """La caméra b prend la place de a, dans cette compo seulement ; les repères du cadre la suivent"""
    L = [q for q in (c.collection, *c.collection.children_recursive) if a.name in q.objects]
    for q in L or [c.collection]:
        q.objects.link(b)
        if L:
            q.objects.unlink(a)
    for n in comp.FRAMING:
        setattr(b.data, n, getattr(a.data, n))
    c.camera = b


def _vue(c):
    """Une caméra pour la compo, à la place de la sienne, qui attend de côté"""
    was = c.camera
    vue = bpy.data.objects.new("Caméra compo", bpy.data.cameras.new("Caméra compo"))
    vue["ak_camera"] = True
    c[VUE] = was
    _change(c, was, vue)
    vue.hide_select = True                              # elle suit celle de la scène : la bouger ici ne ferait rien
    return vue


def _seul(k):
    """Ce dossier ne sert-il qu'à ce calque ? Une compo dupliquée partage celui de l'original"""
    q = k.instance_collection
    return q is not None and not any(o.instance_collection == q for o in bpy.data.objects if o != k)


def accorder(c, k=None):
    """Remet la compo d'accord avec sa scène 3D → vrai si quelque chose a changé"""
    k = k or du(c)
    s = c.get(MARQUE)
    if k is None:
        return enlever(c)
    if not isinstance(s, bpy.types.Scene) or refus(s) or c.camera is None or k.get(SIGNE) == signe(c, k, s):
        return False                                    # une scène supprimée, ou privée de sa caméra : le calque garde ce qu'il montrait
    objets, lampes = montres(s)
    if not _seul(k):
        k.instance_collection = bpy.data.collections.new("Scène 3D · " + s.name)
    q = k.instance_collection
    if len(reperes.scenes(c.camera)) > 1:               # une compo dupliquée partage la caméra de l'original
        vue = c.camera.copy()
        vue.data = vue.data.copy()
        _change(c, c.camera, vue)
    k[OEIL] = s.camera
    e, V = pose.placer(c, k, s.camera)
    pose.filmer(c.camera, k, s.camera, e, V)
    voulus, vieux = set(objets), list(q.objects)
    for o in vieux:
        if o not in voulus:
            q.objects.unlink(o)
            lumiere.jeter(o)
    ici = set(q.objects)
    for o in objets:
        if o not in ici:
            q.objects.link(o)
    for o in lampes:
        q.objects.link(lumiere.copie(o, e, V))
    w = c.world
    c.world = lumiere.ciel(s.world, s.camera, k, comp.get_background(c))
    lumiere.jeter_ciel(w)
    _mettre(c, _voulu(c, k, s))
    k[SIGNE] = signe(c, k, s)
    return True


def profondeur(c, s):
    """Où mettre les calques : juste derrière le sujet, à l'image que montre la compo"""
    now, sub = s.frame_current, s.frame_subframe
    s.frame_set(c.frame_current)
    p = float(pose.trouver(s, montres(s)[0], s.camera))
    if s.frame_current != now:
        s.frame_set(now, subframe=sub)
    return p


def poser(c, s):
    """Montre la scène 3D s dans la compo c → son calque. Si elle en montre déjà une, s prend sa place, avec sa durée dans la timeline et les calques qui la suivent"""
    k = du(c)
    if k is not None:
        return _remplace(c, k, s)
    if MARQUE in c:
        enlever(c)
    if c.camera is None:
        comp.place_camera(c, "2D")
    c[MONDE], c[AVANT] = c.world, json.dumps(_etat(c))
    _vue(c)
    k = bpy.data.objects.new(s.name, None)
    k.instance_type, k.empty_display_size = "COLLECTION", .01
    c.collection.objects.link(k)
    ordre = [getattr(o, "ak_ordre", 0) for o in c.objects if o != k]
    if hasattr(k, "ak_ordre"):
        k.ak_ordre = max(ordre, default=0) + 1          # tout en bas de la liste
    k[MARQUE], c[MARQUE] = 1, s
    k.lock_location = k.lock_rotation = k.lock_scale = (True,) * 3
    k.lock_rotation_w = True                            # sa place vient de la caméra de la scène
    _au_sujet(c, k, s)
    accorder(c, k)
    return k


def _au_sujet(c, k, s):
    k[PROF] = profondeur(c, s)
    k.id_properties_ui(PROF).update(min=.001, soft_min=.1, soft_max=max(20.0, k[PROF] * 4), step=1, precision=2, description="Distance entre la caméra de la scène et les calques : plus grande, davantage d'objets passent devant eux")


def _remplace(c, k, s):
    was = c[MARQUE]
    if was == s:
        return k
    if isinstance(was, bpy.types.Scene) and k.name.split(".")[0] == was.name.split(".")[0]:
        k.name = s.name                                 # un calque renommé à la main garde son nom
    if k.instance_collection is not None and _seul(k):
        k.instance_collection.name = "Scène 3D · " + s.name
    c[MARQUE] = s
    _au_sujet(c, k, s)
    accorder(c, k)
    return k


def enlever(c, k=None):
    """La compo retrouve sa caméra, son fond et ses réglages d'avant → vrai si elle montrait une scène"""
    if MARQUE not in c:
        return False
    vue, was, w = c.camera, c.get(VUE), c.world
    if k is not None:
        q, seul = k.instance_collection, _seul(k)
        bpy.data.objects.remove(k)
        if seul:
            L = list(q.objects)
            bpy.data.collections.remove(q)
            for o in L:
                lumiere.jeter(o)
    if isinstance(was, bpy.types.Object) and vue is not None and vue != was:
        if was.users_scene:                             # une compo dupliquée partage la caméra d'avant avec l'original
            was = was.copy()
            was.data = was.data.copy()
        _change(c, vue, was)
        if not vue.users_scene:
            bpy.data.cameras.remove(vue.data)
    c.world = c.get(MONDE)
    lumiere.jeter_ciel(w)
    _mettre(c, json.loads(c.get(AVANT) or "{}") or _etat(c))
    for n in (MARQUE, VUE, MONDE, AVANT):
        if n in c:
            del c[n]
    return True


def menage():
    """Les dossiers et les copies de lumières qu'un calque effacé à la main a laissés"""
    for q in [q for q in bpy.data.collections if q.name.startswith("Scène 3D · ") and not q.users_dupli_group]:
        L = [o for o in q.objects if lumiere.DE in o]
        bpy.data.collections.remove(q)
        for o in L:
            lumiere.jeter(o)
