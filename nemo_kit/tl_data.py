"""Ce que la timeline sait d'un calque : sa durée, son rang, sa couleur, les propriétés qu'il montre, son opacité, ses os, son parent.
Tout est rangé dans le projet. Les versions qui tiennent compte des dossiers et des effets du kit sont dans skin.py et folders.py."""
import math
import re
from contextlib import contextmanager
import bpy
from bpy.props import BoolProperty, FloatVectorProperty, IntProperty, StringProperty
from mathutils import Matrix
from .units import OPA, ROT, T

OPACITY, KEY = OPA, OPA[2:-2]                           # le chemin, et le nom de la donnée
OPACITY_NODE = "AK_Opacite"                             # nœuds : la lecture, puis « _pct » (de 0–100 à 0–1), puis « _mul »
SOLID = {"MESH", "CURVE", "SURFACE", "FONT", "META"}    # ce qui porte une matière
ROW_FOLDER, ROW_BONES, ROW_BONE = "\x00DOSSIER", "\x00OS", "\x00OS:"        # lignes sans propriété : le texte commence par un caractère nul
PROP_NAMES = {"location": "Position", "scale": "Échelle", ROT: "Rotation", "rotation_quaternion": "Rotation", "rotation_axis_angle": "Rotation", OPACITY: "Opacité"}
TURNS = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}
AXES = "XYZW"
# les seize étiquettes, dans l'ordre du menu
TINTS = ("C8443F", "E2CF55", "7FD1C8", "E79CC0", "A9A3E0", "EDB38A", "9CC9A8", "5B7FE0", "5FAE55", "9363C4", "E08A3C", "8D6440", "D45BC0", "4FC4E0", "B9A98A", "3F7A4C")
_hold = [False]                                         # vrai pendant qu'on pose deux bornes ensemble
_icons = None


def tint(i):
    return tuple(int(TINTS[i][k:k + 2], 16) / 255 for k in (0, 2, 4))


def twin(o, own_data=True):
    """Copie d'un calque, pas encore rangée dans une collection. Son animation est à elle ; sa forme aussi, ou partagée"""
    n = o.copy()
    if "ak_cp_de" in n or "ak_cp" in n:                 # un reflet, ou une compo posée
        from .comp_layer import fresh
        fresh(n)
    if own_data and o.data is not None:
        n.data = o.data.copy()
    for a, b in ((o, n), (o.data, n.data)) if own_data else ((o, n),):
        ad = getattr(a, "animation_data", None)
        if ad is None or ad.action is None:
            continue
        to, slot = b.animation_data, ad.action_slot
        to.action = ad.action.copy()
        if slot is not None:                            # une action peut animer plusieurs blocs : rester sur la même part
            to.action_slot = to.action.slots.get(slot.identifier)
    for d in n.animation_data.drivers if n.animation_data else ():
        for v in d.driver.variables:
            for q in v.targets:
                if q.id == o:                           # ce qui se lisait soi-même se lit toujours soi-même
                    q.id = n
    return n


# ---------------------------------------------------------------- les calques
def _rank(o):
    return o.ak_ordre, o.name


def scene_layers(context):
    """Tous les objets de la couche de vue, même masqués"""
    return [o for o in context.view_layer.objects if o is not None]


def layers(context):
    return sorted(T().scene_layers(context), key=_rank)


def picked_layers(context):
    """Les calques choisis. Un calque hors de sa durée reste choisi, même s'il ne se voit plus"""
    return sorted((o for o in T().scene_layers(context) if o.select_get()), key=_rank)


def picked_or_active(context):
    o = context.view_layer.objects.active
    return T().picked_layers(context) or ([o] if o else [])


def folder_layers(context, c):
    inside = set(c.all_objects)
    return [o for o in T().layers(context) if o in inside]


def renumber(context, objs=None):
    for i, o in enumerate(T().ordered_layers(context) if objs is None else objs):
        if o.ak_ordre != i:
            o.ak_ordre = i


def pick(context, objs, extend=False):
    """Choisit ces calques ; le dernier devient actif. Caché par la timeline, un calque doit d'abord se remontrer : Blender refuse de choisir ce qui ne se voit pas"""
    objs, vl = list(objs), context.view_layer
    if not extend:
        for o in T().scene_layers(context):
            if o.select_get() and o not in objs:
                o.select_set(False)
    objs = [o for o in objs if o.name in vl.objects]
    for o in objs:
        T().show_again(o)
        o.select_set(True)
    if objs:
        vl.objects.active = objs[-1]
    T().refresh_visibility(context.scene)


# ---------------------------------------------------------------- la durée
def span_of(o, scene):
    """Première et dernière image visibles"""
    return (o.ak_entree, o.ak_sortie) if o.ak_duree else tuple(o.get("ak_cp_bornes") or (scene.frame_start, scene.frame_end))      # dans une compo posée : la durée de celle-ci


def ensure_span(o):
    """Les quatre valeurs que lit un pilote, écrites même à leur défaut : sans elles il serait en panne"""
    for k, v in READ.items():
        if k not in o:
            o[k] = v


def set_span(o, a, b):
    """Les deux bornes ensemble : corrigées l'une après l'autre, elles raccourciraient un calque qu'on emmène loin"""
    a, b = round(a), round(b)
    with quiet():
        if o.ak_entree != a:
            o.ak_entree = a
        if o.ak_sortie != b:
            o.ak_sortie = b
    if not _hold[0]:
        T().refresh_visibility(bpy.context.scene, [o])


@contextmanager
def quiet():
    """Pendant un geste sur beaucoup de calques : la visibilité se refait une seule fois, à la fin"""
    was, _hold[0] = _hold[0], True
    try:
        yield
    finally:
        _hold[0] = was


def give_span(o, scene):
    """Première retouche : le calque reçoit une durée à lui, celle de la compo, et garde la couleur qu'il montrait"""
    if o.ak_duree:
        return
    c = T().tint_of(o)
    with quiet():
        o.ak_teinte = c
        set_span(o, scene.frame_start, scene.frame_end)
        o.ak_duree = True


def move_span(o, delta, with_keys):
    if o.ak_duree:
        set_span(o, o.ak_entree + delta, o.ak_sortie + delta)
    if with_keys:
        T().move_keys([o], delta)


def work_span(scene):
    """La zone de travail est la plage d'aperçu de Blender"""
    return (scene.frame_preview_start, scene.frame_preview_end) if scene.use_preview_range else (scene.frame_start, scene.frame_end)


def set_work(scene, a, b):
    a, b = max(0, round(a)), max(0, round(b))
    scene.use_preview_range = True
    if b < scene.frame_preview_start:                   # Blender ne laisse jamais la fin passer avant le début
        scene.frame_preview_start, scene.frame_preview_end = a, b
    else:
        scene.frame_preview_end, scene.frame_preview_start = b, a


# ---------------------------------------------------------------- les couleurs
def tint_of(o):
    return tuple(o.ak_teinte) if o.ak_duree or o.ak_teinte_choisie else T().type_tint(o)


class _Tints:
    """Étiquette de couleur d'une collection → sa couleur dans le thème de Blender"""

    def get(self, tag, default=None):
        n = tag[6:] if tag.startswith("COLOR_") else ""
        L = bpy.context.preferences.themes[0].collection_color
        return tuple(L[int(n) - 1].color[:3]) if n.isdigit() and 0 < int(n) <= len(L) else default


FOLDER_TINTS = _Tints()


def label_icon(n):
    """Pastille de l'étiquette n. 0 si l'image n'a pas pu se faire : le menu reste utilisable"""
    global _icons
    try:
        if _icons is None:
            import bpy.utils.previews
            _icons = bpy.utils.previews.new()
        name = str(n)
        if name not in _icons:
            side, c, px = 32, tint(n), []
            for y in range(side):
                for x in range(side):                   # carré aux coins ronds : 13 de demi-côté, 5 de rayon
                    dx, dy = max(0, abs(x - 15.5) - 8), max(0, abs(y - 15.5) - 8)
                    px += (*c, max(0.0, min(1.0, 5.5 - math.hypot(dx, dy))))
            p = _icons.new(name)
            p.image_size = side, side
            p.image_pixels_float = px
        return _icons[name].icon_id
    except (RuntimeError, ValueError, KeyError, IndexError, AttributeError):
        return 0


# ---------------------------------------------------------------- les os
_BONE = re.compile(r'pose\.bones\["((?:[^"\\]|\\.)*)"\]\.?(.*)', re.S)


def bone_path(name, prop):
    return f'pose.bones["{bpy.utils.escape_identifier(name)}"].{prop}'


def bone_of(p):
    """« pose.bones["Bras"].location » → ("Bras", "location"), sinon None"""
    m = _BONE.match(p)
    return (bpy.utils.unescape_identifier(m[1]), m[2]) if m else None


def bones(o):
    """[(os, profondeur)] du parent aux enfants"""
    out = []

    def walk(L, depth):
        for b in L:
            out.append((b, depth))
            walk(b.children, depth + 1)
    if o.type == "ARMATURE":
        walk([b for b in o.data.bones if b.parent is None], 0)
    return out


def bone_shown(o, name):
    return [p for p in T().shown(o) if (bone_of(p) or ("",))[0] == name]


def bone_props(o, name):
    b = o.pose.bones.get(name)
    return [bone_path(name, q) for q in ("location", TURNS.get(b.rotation_mode, ROT), "scale")] if b else []


def unfold_bone(o, name):
    mine = bone_shown(o, name)
    T().show(o, [p for p in T().shown(o) if p not in mine] if mine else T().shown(o) + bone_props(o, name))


def pick_bone(context, o, name):
    """Le calque et cet os seul, dans le mode où l'on est"""
    T().pick(context, [o])
    for b in o.pose.bones:
        on = b.name == name
        try:
            b.select = on                               # depuis Blender 5, le choix est sur l'os de la pose
        except AttributeError:
            b.bone.select = on
    o.data.bones.active = o.data.bones.get(name)


# ---------------------------------------------------------------- les propriétés affichées
def rotation_of(o):
    return TURNS.get(o.rotation_mode, ROT)


def path_of(o, letter):
    return {"P": "location", "S": "scale", "R": rotation_of(o), "T": OPACITY}[letter]


def _lines(s):
    return [p for p in s.split("\n") if p]


FIRST = {"ak_dessins": -2}                              # les dessins d'un calque 2D, puis l'ancrage (posé par anchor.py), puis le reste


def _place(p):
    b = bone_of(p)
    if b:
        return 5, b[0], 0
    if p in FIRST:
        return FIRST[p], "", 0
    return ({"location": 0, "scale": 1, OPACITY: 3}.get(p, 2 if p.startswith("rotation") else 4)), "", 0


def shown(o):
    return sorted(dict.fromkeys(_lines(o.ak_montre)), key=_place)


def plis(o):
    """Les groupes repliés d'un calque : "TR" Transformation, "FX" Effets, "FX3" l'effet n° 3"""
    return set(_lines(o.ak_plis))


def plie(o, names, on):
    s = "".join(sorted(q + "\n" for q in (plis(o) | set(names) if on else plis(o) - set(names))))
    if o.ak_plis != s:
        o.ak_plis = s


def groups(p):
    return {"FX", "FX" + p[4:].partition("_")[0]} if p.startswith('["fx') else {"TR"}


def show(o, paths, keep=False):
    """keep : les groupes repliés le restent. Sinon, ce qu'on demande à voir se voit"""
    paths = sorted(paths) if isinstance(paths, (set, frozenset)) else list(paths or ())
    s = "".join(p + "\n" for p in dict.fromkeys(paths))
    if o.ak_montre != s:
        if o.ak_plis and paths and not keep:
            was = set(_lines(o.ak_montre))
            plie(o, set().union(*(groups(p) for p in (paths if was - set(paths) else set(paths) - was))), False)
        o.ak_montre = s


def animated(o):
    return sorted(dict.fromkeys(fc.data_path for fc in T().curves_of(o)), key=_place)


def base_props(o):
    """Ce que le triangle d'un calque montre"""
    full = o.type != "ARMATURE" and (KEY in o or o.type in SOLID)
    return ["location", "scale", rotation_of(o)] + ([OPACITY] if full else [])


def is_unfolded(o):
    return bool(o.ak_montre.strip()) or o.type == "ARMATURE" and o.ak_os_ouvert


def unfold(o):
    if is_unfolded(o):
        show(o, ())
        o.ak_os_ouvert = False
        return
    T().prepare_opacity(o)
    show(o, T().base_props(o), keep=True)
    if o.type == "ARMATURE":
        o.ak_os_ouvert = True


def split_of(o):
    return set(_lines(o.ak_separe))


def flip_split(o, p):
    L = _lines(o.ak_separe)
    o.ak_separe = "".join(q + "\n" for q in ([q for q in L if q != p] if p in L else L + [p]))


# ---------------------------------------------------------------- les valeurs
def value(o, p):
    """La valeur telle que Blender la tient, None si la propriété n'existe plus"""
    if p == OPACITY:
        return o.get(KEY, 100.0)
    try:
        return o.path_resolve(p)
    except (ValueError, TypeError):
        return None


def many(v):
    return hasattr(v, "__len__") and not isinstance(v, str)


def splits(o, p):
    v = None if p == OPACITY or p.startswith("\x00") else value(o, p)
    return many(v) and len(v) > 1


def in_degrees(p):
    return p.endswith(ROT)


def read_value(o, p, i):
    v = value(o, p)
    if many(v):
        v = v[i or 0]
    if not isinstance(v, (int, float)):
        return 0.0
    return math.degrees(v) if in_degrees(p) else float(v)


def write_value(o, p, i, v):
    if p == OPACITY:
        o[KEY] = max(0.0, min(100.0, float(v)))
        o.update_tag()
        return
    v, was = math.radians(v) if in_degrees(p) else v, value(o, p)
    if was is None:
        return
    if many(was):
        for k in range(len(was)) if i is None else (i,):
            was[k] = v
    else:
        home, _dot, name = p.rpartition(".")
        owner = o.path_resolve(home) if home else o
        if p.endswith('"]'):
            home, _q, name = p.rpartition('["')
            (o.path_resolve(home) if home else o)[bpy.utils.unescape_identifier(name[:-2])] = type(was)(v)
        else:
            setattr(owner, name, type(was)(v))
    o.update_tag()


def value_text(p, v):
    return f"{v:.0f}%" if p == OPACITY else f"{v:.1f}°" if in_degrees(p) else f"{v:.2f}"


def value_cells(o, p):
    """[(composante, texte)] : une par axe, une seule sans axe"""
    v = value(o, p)
    if v is None or isinstance(v, str):
        return []
    return [(i, T().value_text(p, read_value(o, p, i))) for i in (range(len(v)) if many(v) else (None,))]


def value_boxes(o, p, ci=None):
    """[(composante, texte, gauche, droite)] : le dessin et le clic lisent la même place"""
    from .gfx import width
    from .tl_places import VALUE
    u, out = T().px, []
    x = u(VALUE)
    for i, s in T().value_cells(o, p):
        if ci is None or i in (ci, None):
            w = width(s, u(11))
            out.append((i, s, x, x + w))
            x += w + u(7)
    return out


def drag_step(p):
    return .5 if p == OPACITY or in_degrees(p) else .01


def name_of(p, ci=None):
    b = bone_of(p)
    q = b[1] if b else p
    s = PROP_NAMES.get(q) or (q[2:-2] if q.startswith('["') else q)
    return s if ci is None else f"{s} {AXES[ci]}"


def key_if_animated(context, o, p, i):
    """Une clé à la tête de lecture si la propriété en a déjà, ou si Blender en pose tout seul"""
    if not (any(fc.data_path == p for fc in T().curves_of(o)) or context.scene.tool_settings.use_keyframe_insert_auto):
        return False
    f = context.scene.frame_current
    if "ak_cp_de" in o:                                 # dans une compo posée : à son heure à elle
        from .temps_lecture import case, clock
        f = case(clock(context.scene, f)(o))
    return add_key(o, p, i, f)


def add_key(o, p, i, frame):
    try:
        done = bool(o.keyframe_insert(p, index=-1 if i is None else i, frame=frame))
        if done and p.startswith('["fx'):
            from . import fx
            fx.hold(o, p, frame)
        return done
    except (TypeError, RuntimeError):
        return False


# ---------------------------------------------------------------- l'opacité
def ensure_opacity(o):
    """100 pour un calque qui n'en a pas. Une matière qui ne trouve pas cette donnée lit 0, et le calque disparaît"""
    if KEY not in o:
        o[KEY] = 100.0
        o.id_properties_ui(KEY).update(min=0.0, max=100.0, soft_min=0.0, soft_max=100.0, default=100.0, precision=0, subtype="PERCENTAGE")


def _mounted(m):
    nt = m.node_tree if m else None
    return nt is not None and OPACITY_NODE in nt.nodes


def _mount(m):
    """L'opacité du calque multiplie ce qui entrait dans l'alpha ; rend vrai si la matière la lit"""
    if m.library or m.node_tree is None:
        return _mounted(m)
    from .tl_reprise import material
    material(m)                                         # une matière d'avant, passée entre les mailles
    if _mounted(m):
        return True
    nt = m.node_tree
    face = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if face is None:
        return False
    alpha = face.inputs["Alpha"]
    was, x, y = alpha.links[0].from_socket if alpha.is_linked else None, face.location.x, face.location.y - 420
    read, pct, mul = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeMath")
    for k, (n, end) in enumerate(((read, ""), (pct, "_pct"), (mul, "_mul"))):
        n.name = n.label = OPACITY_NODE + end
        n.location = x - 640 + 200 * k, y
    read.attribute_type, read.attribute_name = "OBJECT", KEY
    pct.operation, pct.inputs[1].default_value = "DIVIDE", 100.0
    mul.operation, mul.use_clamp = "MULTIPLY", True
    nt.links.new(read.outputs["Fac"], pct.inputs[0])
    nt.links.new(pct.outputs[0], mul.inputs[1])         # l'entrée 1 est toujours reliée : precomp.veil y glisse ses nœuds
    if was:
        nt.links.new(was, mul.inputs[0])
    else:
        mul.inputs[0].default_value = alpha.default_value
    nt.links.new(mul.outputs[0], alpha)
    m.surface_render_method = "BLENDED"
    return True


def materials(o):
    return [s.material for s in o.material_slots if s.material]


def prepare_opacity(o):
    """Rend l'opacité du calque lisible par ses matières. Un nul ou une caméra en a une aussi, comme dans After : elle ne se voit pas, mais un script ou une expression peut s'en servir"""
    ensure_opacity(o)
    if o.type not in SOLID:
        return
    if not materials(o) and o.data.library is None:
        from .layers import flat_material
        m = flat_material(o.name)
        if o.material_slots:
            o.material_slots[0].material = m
        else:
            o.data.materials.append(m)
    M = [m for m in materials(o) if _mount(m)]
    if any(m.users > 1 for m in M):                     # les autres calques peints de la même matière
        for q in bpy.data.objects:
            if q != o and KEY not in q and q.type in SOLID and q.library is None and any(m in M for m in materials(q)):
                ensure_opacity(q)


def complete_opacity(scene):
    """Rattrape les calques qui ont reçu plus tard une matière qui lit l'opacité"""
    for o in scene.objects:
        if o is not None and KEY not in o and o.type in SOLID and o.library is None and any(map(_mounted, materials(o))):
            ensure_opacity(o)


# ---------------------------------------------------------------- le parent
def loops(child, parent):
    """Ce lien ferait-il une boucle ?"""
    while parent is not None:
        if parent == child:
            return True
        parent = parent.parent
    return False


def _base(o):
    """Le repère dans lequel ses propres valeurs s'appliquent"""
    p = o.parent
    if p is None:
        return Matrix()
    m = p.matrix_world
    b = p.pose.bones.get(o.parent_bone) if o.parent_type == "BONE" and p.pose else None
    if b:
        m = m @ b.matrix @ Matrix.Translation((0, b.length, 0))      # un enfant s'accroche au bout de l'os
    return m @ o.matrix_parent_inverse


def attach(child, parent, bone=""):
    """Change le parent sans rien changer à l'image, ni aux valeurs, ni aux clés. Faux si le lien ferait une boucle"""
    from . import precomp
    if parent is not None and loops(child, parent):
        return False
    bpy.context.view_layer.update()
    if parent is None:
        if child.parent is not None:
            if child.parent_type == "BONE":             # d'abord sur l'armature elle-même : le détachement ne connaît que les objets
                attach(child, child.parent)
            precomp.attach(child, None)
        return True
    base = _base(child)
    child.parent = parent
    child.parent_type, child.parent_bone = ("BONE", bone) if bone else ("OBJECT", "")
    child.matrix_parent_inverse = Matrix()
    child.matrix_parent_inverse = _base(child).inverted_safe() @ base
    return True


def parent_name(o):
    p = o.parent
    return "" if p is None else f"{p.name} : {o.parent_bone}" if o.parent_type == "BONE" else p.name


# ---------------------------------------------------------------- inscription
def _span(self, context):
    if _hold[0]:
        return
    if self.ak_sortie < self.ak_entree:
        with quiet():
            self.ak_sortie = self.ak_entree
    _seen(self, context)


def _seen(self, context):
    if not _hold[0] and context.scene:
        T().refresh_visibility(context.scene, [self])


def _opened(self, context):
    self.ak_defile = 0
    T().redraw()


READ = {"ak_duree": False, "ak_entree": 1, "ak_sortie": 250, "ak_visible": True}


def _open(prop, key, **k):
    """Une donnée rangée à la vue de tous, sous ["ak_…"] comme l'opacité : un pilote la lit encore dans un Blender sans le kit"""
    v, kind = READ[key], type(READ[key])

    def put(o, x):
        o[key] = x
    return prop(default=v, get=lambda o: kind(o.get(key, v)), set=put, **k)


OBJECT = {"ak_duree": _open(BoolProperty, "ak_duree", name="Durée propre", description="Le calque a ses propres points d'entrée et de sortie", update=_span),
          "ak_entree": _open(IntProperty, "ak_entree", name="Point d'entrée", description="Première image visible", update=_span),
          "ak_sortie": _open(IntProperty, "ak_sortie", name="Point de sortie", description="Dernière image visible", update=_span),
          "ak_ordre": IntProperty(name="Rang", description="Le plus petit est au-dessus"),
          "ak_teinte": FloatVectorProperty(name="Étiquette", subtype="COLOR", size=3, min=0, max=1, default=(.6, .6, .7)),
          "ak_teinte_choisie": BoolProperty(name="Étiquette choisie"),
          "ak_visible": _open(BoolProperty, "ak_visible", name="Visible", description="L'œil du calque", update=_seen),
          "ak_montre": StringProperty(name="Propriétés affichées"),
          "ak_plis": StringProperty(name="Groupes repliés"),
          "ak_separe": StringProperty(name="Dimensions séparées"),
          "ak_os_ouvert": BoolProperty(name="Os affichés"),
          "ak_os_liste": BoolProperty(name="Liste des os dépliée", default=True)}
COLLECTION = {"ak_ouvert": BoolProperty(name="Dossier déplié", default=True)}
SCENE = {"ak_timeline": BoolProperty(name="Timeline du kit", update=_opened),
         "ak_defile": IntProperty(name="Défilement", min=0)}
HOMES = ((bpy.types.Object, OBJECT), (bpy.types.Collection, COLLECTION), (bpy.types.Scene, SCENE))


def register():
    for home, P in HOMES:
        for k, v in P.items():
            setattr(home, k, v)


def unregister():
    global _icons
    if _icons is not None:
        bpy.utils.previews.remove(_icons)
        _icons = None
    for home, P in HOMES:
        for k in P:
            delattr(home, k)
