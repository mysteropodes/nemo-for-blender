"""Tout ce qu'un projet contient, mis à plat : {chemin: valeur}. Sert à comparer un projet avant l'enregistrement et une fois rouvert"""
import hashlib, os
import bpy

# calculé par Blender à l'ouverture, ou propre à la session : rien de tout cela n'est un réglage du projet
SAUTE = {"rna_type", "bl_rna", "original", "is_evaluated", "session_uid", "users", "tag", "is_updated", "is_updated_data", "is_library_indirect", "name_full", "library", "library_weak_reference", "preview", "asset_data", "pixels", "bindcode", "has_data",
         "is_dirty", "is_missing", "depsgraph", "matrix_world", "matrix_basis", "matrix_local", "bound_box", "dimensions", "is_runtime_data", "loop_triangles", "loop_triangle_polygons", "corner_normals", "vertex_normals", "polygon_normals", "edges", "loops", "vertices", "polygons", "uv_layers", "color_attributes", "strokes", "dimensions_eval",
         "select", "select_control_point", "select_left_handle", "select_right_handle", "show_expanded", "warning_propagation", "objects_scene", "all_objects", "view_center", "location_absolute", "dimension", "fcurve_evaluated", "texspace_location", "texspace_size", "frame_duration", "storage_type", "node_warnings", "is_visible"}
SESSION = {"ak_ambiance_de"}                            # un repère fait de numéros que Blender redonne à chaque ouverture ; les nœuds, eux, sont comparés
HORS = {"all_ids", "window_managers", "screens", "workspaces", "libraries", "version", "file"}


def _simple(v):
    if isinstance(v, float): return float(f"{v:.5g}")
    if isinstance(v, (bool, int, str, type(None))): return v
    if isinstance(v, (set, frozenset)): return tuple(sorted(v))
    if isinstance(v, bytes): return hashlib.md5(v).hexdigest()
    if isinstance(v, bpy.types.ID): return f"<{v.bl_rna.identifier} {v.name}>"
    if hasattr(v, "to_dict"): return {k: _simple(x) for k, x in v.items()}
    if hasattr(v, "to_list"): return tuple(_simple(x) for x in v.to_list())
    try: return tuple(_simple(x) for x in v)
    except TypeError: return repr(v)


def _tas(v):
    """Un grand tableau de points : son empreinte suffit"""
    for n in ("value", "vector", "color", "co"):
        if len(v) and hasattr(v[0], n):
            return hashlib.md5("|".join(repr(_simple(getattr(e, n))) for e in v).encode()).hexdigest()
    return None


_fiches = {}
def _fiche(x):
    """[(nom, sorte, est-ce un chemin ?, valeur de départ)] : une valeur restée celle de départ ne se note pas"""
    c = type(x)
    if c not in _fiches:
        L = []
        for p in x.bl_rna.properties:
            if p.identifier in SAUTE or p.is_skip_save: continue
            d = None if p.type in {"POINTER", "COLLECTION"} else tuple(p.default_array) if getattr(p, "is_array", False) else None if p.type == "ENUM" else p.default
            L.append((p.identifier, p.type, p.type == "STRING" and p.subtype in {"FILE_PATH", "DIR_PATH"}, _simple(d) if d is not None else None))
        _fiches[c] = L
    return _fiches[c]


def _propres(x, ou, out):
    try: K = list(x.keys())
    except (TypeError, AttributeError): return
    for k in K:
        if k not in x.bl_rna.properties and k not in SESSION: out[f"{ou}[{k}]"] = _simple(x[k])


def _lis(x, ou, out, vus):
    cle = x.as_pointer(), x.bl_rna.identifier
    if cle in vus: return
    vus.add(cle); _propres(x, ou, out)
    for n, sorte, chemin, depart in _fiche(x):
        try: v = getattr(x, n)
        except (AttributeError, TypeError, RuntimeError, UnicodeDecodeError): continue
        if n == "file_format" and isinstance(x, bpy.types.Image): continue      # Blender l'apprend en lisant l'image
        if sorte == "POINTER":
            if v is None or n == "animation_data" and not (v.action or v.drivers or v.nla_tracks): continue      # des données d'animation vides
            if isinstance(v, bpy.types.ID) and not v.is_embedded_data: out[f"{ou}.{n}"] = _simple(v)
            elif hasattr(v, "bl_rna"): _lis(v, f"{ou}.{n}", out, vus)
        elif sorte == "COLLECTION":
            if len(v): out[f"{ou}.{n}#"] = len(v)
            if len(v) and (isinstance(x, bpy.types.Attribute) or n == "data" and isinstance(x, bpy.types.ShapeKey)): out[f"{ou}.{n}"] = _tas(v); continue
            for i, q in enumerate(v):
                if isinstance(q, bpy.types.ID): out[f"{ou}.{n}<{q.name}>"] = True
                elif hasattr(q, "bl_rna"): _lis(q, f"{ou}.{n}[{i}]", out, vus)
        elif chemin: out[f"{ou}.{n}"] = os.path.normpath(bpy.path.abspath(v)) if v else ""
        else:
            v = _simple(v)
            if depart is None or v != depart: out[f"{ou}.{n}"] = v


def _ecrans(out):
    """Les réglages de chaque vue : ce qu'on y montre, et comment"""
    for s in bpy.data.screens:
        _propres(s, f"screens/{s.name}", out)
        for i, a in enumerate(s.areas):
            for sp in a.spaces:
                if sp.type == "VIEW_3D":
                    for n in ("shading", "overlay"): _lis(getattr(sp, n), f"screens/{s.name}[{i}].{n}", out, set())


def sans_usage():
    """Ce dont rien ne se sert, de proche en proche : la matière d'un maillage que plus aucun objet ne montre en est"""
    M, seuls = bpy.data.user_map(), set()
    while True:
        n = {x for x, qui in M.items() if x not in seuls and not x.use_fake_user and not x.use_extra_user and not isinstance(x, (bpy.types.Scene, bpy.types.Text, bpy.types.WindowManager, bpy.types.Screen, bpy.types.WorkSpace)) and not (qui - seuls - {x})}
        if not n: return seuls
        seuls |= n


def lis():
    """(l'état, les éléments dont personne ne se sert et que Blender ne garde donc pas)"""
    out, noms, seuls = {}, [], sans_usage()
    for p in bpy.data.bl_rna.properties:
        if p.type != "COLLECTION" or p.identifier in HORS: continue
        for x in getattr(bpy.data, p.identifier):
            if x in seuls: noms.append(f"{p.identifier}/{x.name}"); continue
            _lis(x, f"{p.identifier}/{x.name}", out, set())
    _ecrans(out); return out, noms


def ecarts(a, b):
    """[(chemin, avant, après)]"""
    return [(k, a.get(k, "RIEN"), b.get(k, "RIEN")) for k in sorted(a.keys() | b.keys()) if a.get(k, "RIEN") != b.get(k, "RIEN")]
