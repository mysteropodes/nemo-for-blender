"""Reprise des projets d'avant la 0.7, dont la timeline venait du module AE Timeline.   (renomme : laisser)
Leurs données prennent nos noms à l'ouverture, une seule fois. Les anciennes valeurs restent en place : un retour vers la 0.6 reste possible."""
import bpy
from bpy.app.handlers import persistent
from . import tl_data, tl_durees, tl_vue
from .anciens_mots import DATA, _drivers, _path, _set, nodes, words
from .reperes import T

OLD = "ae_timeline_"
MARK = "ak_repris"


# ---------------------------------------------------------------- les blocs de données
def _old(block):
    """{nom sans préfixe: valeur} de ce qu'AE Timeline avait écrit. Ses propriétés, plus déclarées par personne, restent dans les données internes de Blender"""
    out = {}
    system = getattr(block, "bl_system_properties_get", None)
    for box in (system() if system else None, block):
        if box is not None:
            for k in box.keys():
                if k.startswith(OLD):
                    out.setdefault(k[len(OLD):], box[k])
    return out


def _paths(s):
    """Liste de propriétés : une par ligne ; tout premier format, séparée par des virgules"""
    L = s.split("\n") if "\n" in s else s.split(",")
    return "".join(words(p) + "\n" for p in L if p)


def _block(b, names):
    """Reprend les propriétés déclarées ; une valeur déjà posée chez nous l'emporte"""
    was = _old(b)
    if not was or MARK in b:
        return False
    for k, v in was.items():
        new = DATA.get(k)
        if new in names and new not in b and not (new not in tl_durees.READ and b.is_property_set(new)):
            if new in ("ak_montre", "ak_separe"):
                v = _paths(v)
            elif new == "ak_teinte":
                v = tuple(v)[:3]
            else:
                v = type(getattr(b, new))(v)
            setattr(b, new, v)
    b[MARK] = 1
    return was


def _object(o):
    was = _block(o, tl_data.OBJECT)
    if not was:
        return
    if "opacity" in was and tl_data.KEY not in o:
        tl_data.ensure_opacity(o)
        o[tl_data.KEY] = float(was["opacity"])
    if "m" in was and tl_vue.HID not in o:              # sans elle, un calque enregistré hors de sa durée resterait caché pour toujours
        o[tl_vue.HID] = 1
    if "disp" in was and tl_vue.LOOK not in o:
        o[tl_vue.LOOK] = str(was["disp"])


def _scene(s):
    if not _block(s, tl_data.SCENE):
        return
    system = getattr(s, "bl_system_properties_get", None)
    for box in (system() if system else None, s):       # si AE Timeline est encore là, elle ne se dessine pas par-dessus la nôtre
        if box is not None and OLD + "show_bars" in box.keys():
            box[OLD + "show_bars"] = False


def _action(a):
    for lay in a.layers:
        for s in lay.strips:
            for bag in getattr(s, "channelbags", ()):
                for fc in bag.fcurves:
                    _set(fc, "data_path", fc.data_path, _path)


def _texts(box, depth=0):
    """Expressions, tangentes, étiquettes : ce que le kit range par chemin de propriété"""
    for k in list(box.keys()):
        if depth == 0 and not k.startswith("ak_"):
            continue
        v = box[k]
        if isinstance(v, str):
            if words(v) != v:
                box[k] = words(v)
        elif hasattr(v, "keys") and not isinstance(v, bpy.types.ID):
            _texts(v, depth + 1)
            for q in [q for q in v.keys() if words(q) != q]:
                v[words(q)] = v[q]
                del v[q]


BLOCKS = ("objects", "meshes", "curves", "metaballs", "armatures", "cameras", "lights", "lattices", "worlds", "materials", "node_groups", "scenes", "collections", "shape_keys",
          "grease_pencils", "grease_pencils_v3", "texts", "images", "sounds", "speakers", "textures", "lightprobes", "volumes", "pointclouds", "hair_curves", "movieclips", "masks", "linestyles", "brushes")


def run():
    """Tout le projet. Ce qui est déjà repris n'est pas retouché, un bloc lié à un autre fichier jamais"""
    D = bpy.data
    with tl_durees.quiet():                               # pas de calcul de visibilité tant que tout n'est pas là
        for o in D.objects:
            if o.library is None:
                _object(o)
        for c in D.collections:
            if c.library is None:
                _block(c, tl_data.COLLECTION)
        for s in D.scenes:
            if s.library is None:
                _scene(s)
    for a in D.actions:
        if a.library is None:
            _action(a)
    for kind in BLOCKS:
        for b in getattr(D, kind, ()):
            if b.library is not None:
                continue
            _drivers(b)
            _texts(b)
            if kind == "node_groups":
                nodes(b)
            else:
                nodes(getattr(b, "node_tree", None) if kind != "scenes" or bpy.app.version < (5, 0, 0) else None)


@persistent
def _opened(*_a):
    run()


@persistent
def _joined(*_a):
    """Des blocs viennent d'un autre fichier"""
    run()
    for s in bpy.data.scenes:
        T().refresh_visibility(s)


def _late():
    run()
    return None


def _hooks():
    L = [(bpy.app.handlers.load_post, _opened)]
    if hasattr(bpy.app.handlers, "blend_import_post"):
        L.append((bpy.app.handlers.blend_import_post, _joined))
    return L


def register():
    for L, f in _hooks():
        L.insert(0, f)                                  # avant la visibilité, qui lirait des données à leur défaut
    bpy.app.timers.register(_late, first_interval=.05)  # et avant la sienne


def unregister():
    for L, f in _hooks():
        if f in L:
            L.remove(f)
    if bpy.app.timers.is_registered(_late):
        bpy.app.timers.unregister(_late)
