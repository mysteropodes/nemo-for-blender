"""Travailler à plusieurs : l'empreinte de ce qu'on dessine et règle, pour savoir ce qui vient de changer, et ce qui est déjà le même des deux côtés.
comp_empreinte.py dit si un calque a changé en se fiant au nom de son dessin, partagé par ses reflets ; ici le dessin, les clés et les matières se lisent en entier."""
import hashlib
import re
import uuid
import bpy
import numpy as np
from . import comp, comp_empreinte, decor_marques, dossier
from .comp_lien import OF
from .reperes import backstage, in_comp

PART = "ak_part"                                        # numéro d'un calque, d'un dossier ou d'une compo, le même sur toutes les machines
PART_3D = "ak_part_3d"                               # numéro d'une scène 3D
PART_BLOC = "ak_part_bloc"                          # numéro d'un dessin, d'une matière, de clés : deux calques qui se ressemblent n'ont pas pour autant le même
BLOCS = ("materials", "actions", "meshes", "curves", "grease_pencils", "cameras", "lights")
FIN = re.compile(r"\.\d{3,}$")
SAUTE = {"rna_type", "name", "name_full", "users", "tag", "use_fake_user", "is_updated", "is_updated_data", "session_uid", "select", "is_selected", "active", "preview", "asset_data", "original", "library", "library_weak_reference",
         "is_evaluated", "is_library_indirect", "is_missing", "is_runtime_data", "is_editable", "id_type", "hide", "show_expanded", "select_left_handle", "select_right_handle", "select_control_point", "location_absolute", "width_hidden", "dimensions",
         "width", "height", "warning_propagation", "is_active_output", "color_tag", "is_multiuser", "bl_idname", "bl_label", "bl_description", "bl_icon", "parent", "users_material", "users_action", "tool_settings", "filepath_from_user", "node"}
CHAMPS = {"BYTE_COLOR": "color_srgb", "FLOAT_COLOR": "color", "FLOAT_VECTOR": "vector", "FLOAT2": "vector", "STRING": None}
TAILLE = {"FLOAT_VECTOR": 3, "FLOAT2": 2, "BYTE_COLOR": 4, "FLOAT_COLOR": 4, "QUATERNION": 4, "FLOAT4X4": 16, "INT32_2D": 2, "INT16_2D": 2}
SORTES = {"INT": np.int32, "INT8": np.int32, "BOOLEAN": bool, "INT32_2D": np.int32, "INT16_2D": np.int32}
_champs = {}
_menes = {}                                             # {(ce qui porte le réglage, le réglage): les places menées} : une clé ou un pilote lui donne sa valeur, qui change donc toute seule d'une image ou d'une compo à l'autre


def nom(x):
    """Le nom d'un bloc, sans le numéro que Blender ajoute à une copie"""
    return FIN.sub("", x.name)


def _suite(c, champ, n, sorte=np.float32):
    a = np.empty(len(c) * n, sorte)
    c.foreach_get(champ, a)
    return hashlib.md5((np.round(a, 5) + 0.0 if a.dtype.kind == "f" else a).tobytes()).hexdigest()


def _attributs(A):
    """Points, traits et faces d'un maillage ou d'un dessin"""
    out = []
    for a in A:
        champ = CHAMPS.get(a.data_type, "value")
        if a.name.startswith((".sel", ".hide")) or champ is None:
            continue
        out.append((a.name, a.domain, a.data_type, _suite(a.data, champ, TAILLE.get(a.data_type, 1), SORTES.get(a.data_type, np.float32)) if len(a.data) else ""))
    return sorted(out)


def _reglages(x, prof=4):
    """Tous les réglages d'un objet de Blender, et de ce qui lui appartient"""
    if x is None:                                       # un emplacement vide
        return []
    t = x.bl_rna.identifier
    if t not in _champs:
        _champs[t] = [(p.identifier, p.type, p.is_readonly) for p in x.bl_rna.properties if p.identifier not in SAUTE and not p.is_runtime]
    out = [t]
    for n, sorte, fige in _champs[t]:
        menes = _menes.get((x.as_pointer(), n)) if _menes else None
        if sorte == "COLLECTION":
            if prof and not n.startswith(("users", "internal_links")):
                out.append((n, [_reglages(q, prof - 1) if not isinstance(q, bpy.types.ID) else nom(q) for q in getattr(x, n)][:2000]))
            continue
        v = getattr(x, n, None)
        if isinstance(v, bpy.types.ID):
            out.append((n, nom(v)) if not v.is_embedded_data else (n, lu(v)))
        elif isinstance(v, bpy.types.bpy_struct):
            if prof:
                out.append((n, _reglages(v, prof - 1)))
        elif menes:                                     # d'une couleur dont seul le rouge est mené, le vert se lit encore
            out.append((n, [comp_empreinte._plain(q) for i, q in enumerate(v) if i not in menes] if hasattr(v, "__len__") and not isinstance(v, (str, set)) else ""))
        elif not fige:
            out.append((n, sorted(v) if isinstance(v, set) else comp_empreinte._plain(v)))
    return out


def _cles(a):
    out = []
    for b in (b for l in a.layers for s in l.strips for b in s.channelbags):
        for c in b.fcurves:
            K = c.keyframe_points
            out.append((b.slot.identifier if b.slot else "", c.data_path, c.array_index, c.extrapolation, c.mute, len(K), [_suite(K, n, 2) for n in ("co", "handle_left", "handle_right")],
                        [(k.interpolation, k.easing, k.type) for k in K], [_reglages(m, 1) for m in c.modifiers]))
    return out


def _dessin(g):
    out = []
    for l in g.layers:
        out.append((l.name, comp_empreinte._plain(l.opacity), l.blend_mode, l.hide, comp_empreinte._plain(l.tint_color), comp_empreinte._plain(l.tint_factor), l.parent.name if l.parent else ""))
        for f in l.frames:
            d = f.drawing
            out.append((f.frame_number, f.keyframe_type, _suite(d.curve_offsets, "value", 1, np.int32) if d is not None and len(d.strokes) else "", _attributs(d.attributes) if d is not None else ""))
    return out + [nom(m) if m else "" for m in g.materials]


def _mene(x):
    """Note les réglages de x menés par une clé ou un pilote : ils se lisent dans la clé ou le pilote, pas dans leur valeur du moment"""
    ad, L = x.animation_data, []
    if ad is not None:
        L = [(d.data_path, d.array_index) for d in ad.drivers] + [(c.data_path, c.array_index) for l in (ad.action.layers if ad.action else ()) for s in l.strips for b in s.channelbags for c in b.fcurves]
    for p, i in L:
        a, _point, n = p.rpartition(".")
        try:
            _menes.setdefault((x.path_resolve(a).as_pointer(), n), set()).add(i)
        except (ValueError, AttributeError):            # le nœud n'est plus là, ou le réglage est posé sur le bloc même
            continue


def _noeuds(nt):
    _menes.clear()
    _mene(nt)
    try:
        return _lit_noeuds(nt)
    finally:
        _menes.clear()


def _lit_noeuds(nt):
    L = [(l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier) for l in nt.links]
    return [[*_reglages(n, 3), n.name, n.mute, sorted((k, comp_empreinte._plain(v)) for k, v in n.items())] for n in nt.nodes], sorted(L), [(i.name, i.item_type, getattr(i, "socket_type", "")) for i in nt.interface.items_tree]


def _anime(x):
    ad = getattr(x, "animation_data", None)
    if ad is None:
        return ()
    return [lu(ad.action) if ad.action else "", [(d.data_path, d.array_index, d.driver.type, d.driver.expression, [(v.name, v.type, [(nom(t.id) if t.id else "", t.data_path, t.transform_type) for t in v.targets]) for v in d.driver.variables]) for d in ad.drivers]]


def _range(x):
    """Un fichier rangé dans le projet se compare par son contenu, un fichier du disque par son nom"""
    return hashlib.md5(x.packed_file.data).hexdigest() if x.packed_file else bpy.path.basename(x.filepath)


def lu(x):
    """L'empreinte de tout le contenu d'un bloc, clés et pilotes compris"""
    B = bpy.types
    if isinstance(x, B.Mesh):
        q = _attributs(x.attributes), _suite(x.loops, "vertex_index", 1, np.int32), _suite(x.polygons, "loop_start", 1, np.int32), [nom(m) if m else "" for m in x.materials]
    elif isinstance(x, B.GreasePencil):
        q = _dessin(x)
    elif isinstance(x, B.Action):
        q = _cles(x)
    elif isinstance(x, B.NodeTree):
        q = _noeuds(x)
    elif isinstance(x, B.Image):
        q = x.source, x.colorspace_settings.name, x.alpha_mode, tuple(x.size), _range(x)
    elif isinstance(x, (B.Sound, B.VectorFont)):
        q = _range(x)
    elif isinstance(x, B.Text):
        q = x.as_string()
    else:
        q = _reglages(x)
    keys = getattr(x, "shape_keys", None)
    P = sorted((k, comp_empreinte._plain(x[k])) for k in x.keys() if k not in comp_empreinte.OWN and not k.startswith("_"))
    return hashlib.md5(repr((x.bl_rna.identifier, q, P, _anime(x), lu(keys) if keys else "")).encode()).hexdigest()


# ---------------------------------------------------------------- un calque, une compo
def reflet(o):
    """Ce calque montre celui d'une autre compo : il se refait tout seul, on n'envoie que l'original"""
    return OF in o


def numerote_3d(tenus):
    """Une scène 3D porte aussi un numéro, à part : elle ne se suit pas, mais une compo qui arrive retrouve la sienne. Une copie en reçoit un neuf ; après une annulation, une scène retrouve le sien. tenus : {scène: numéro}"""
    vus = set()
    for s in sorted((s for s in bpy.data.scenes if not in_comp(s) and not backstage(s) and s.library is None), key=lambda s: s.session_uid):
        u = tenus.get(s.session_uid) or s.get(PART_3D)
        if not u or u in vus:
            u = uuid.uuid4().hex[:12]
        if s.get(PART_3D) != u:
            s[PART_3D] = u
        tenus[s.session_uid] = u
        vus.add(u)


def numerote_blocs(tenus):
    """Les dessins, matières et clés portent aussi un numéro, un par bloc : celui qui arrive retrouve le sien, jamais son sosie. tenus : {bloc: numéro}"""
    vus = set()
    for x in sorted((x for k in BLOCS for x in getattr(bpy.data, k) if x.library is None and "ak_interne" not in x), key=lambda x: x.session_uid):
        u = tenus.get(x.session_uid) or x.get(PART_BLOC)
        if not isinstance(u, str) or u in vus:
            u = uuid.uuid4().hex[:12]
        if x.get(PART_BLOC) != u:
            x[PART_BLOC] = u
        tenus[x.session_uid] = u
        vus.add(u)


def interne(o):
    """Objet de travail du kit, refait sur chaque machine. Le contrôle d'un dossier, lui, se partage. Une scène 3D posée n'est qu'une vue sur une scène qui ne voyage pas en direct"""
    return dossier.inner(o) and not dossier.is_ctl(o) or decor_marques.est(o)


def calque(o):
    """(empreinte sans les valeurs qu'un simple message sait porter, empreinte complète)"""
    q = [comp_empreinte.sign(o, False, True), o.name]
    q += [lu(x) if x is not None else 0 for x in (o.data if not isinstance(o.data, bpy.types.Object) else None, o.animation_data.action if o.animation_data else None)]
    q += [lu(s.material) if s.material else 0 for s in o.material_slots]
    socle = hashlib.md5(repr(q).encode()).hexdigest()
    live = comp_empreinte._alive(o)
    v = [[comp_empreinte._plain(getattr(o, p)) for p in comp_empreinte.MOVES if p not in live], comp_empreinte._plain(o.delta_location)[:2], [(k, comp_empreinte._plain(o[k])) for k in comp_empreinte._values(o, live)]]
    return socle, hashlib.md5(repr((socle, v)).encode()).hexdigest()


def cite(o):
    """Les blocs dont le changement peut changer ce calque, par leur numéro : un nom change trop vite"""
    L = [o, o.data, getattr(o.data, "shape_keys", None), o.animation_data.action if o.animation_data else None]
    for s in o.material_slots:
        if s.material:
            L += [s.material, s.material.node_tree]
    L += [x.animation_data.action for x in L[1:] if x is not None and getattr(x, "animation_data", None)]
    L += [m.node_group for m in o.modifiers if m.type == "NODES"]
    return {x.session_uid for x in L if x is not None}


def suivis(s):
    """Les objets d'une compo qu'on suit un par un : {numéro: objet}"""
    return {o[PART]: o for o in s.objects if o is not None and PART in o and not reflet(o)}


REGLAGES = ("resolution_x", "resolution_y", "fps", "fps_base", "film_transparent", "use_motion_blur", "motion_blur_shutter")


def reglages(s):
    """Ce qui se règle sur la compo elle-même : taille, cadence, durée, fond, marqueurs"""
    M = s.get("ak_marques")
    return {"r": {n: comp_empreinte._plain(getattr(s.render, n)) for n in REGLAGES}, "duree": [s.frame_start, s.frame_end], "fond": [round(c, 5) for c in comp.get_background(s)], "nom": s.name,
            "marqueurs": sorted([m.name, m.frame] for m in s.timeline_markers), "teintes": {k: [round(float(c), 5) for c in v] for k, v in M.items()} if M else {}}
