"""L'aperçu en mémoire : la fiche d'un élément du projet (calque, matière, arbre de nœuds, compo). Elle dit tout ce qui compte pour l'image, sans connaître ses réglages d'avance :
ses réglages fixes, réduits à une empreinte ; ce qu'il utilise ; la valeur de ses courbes à chaque image ; et s'il change avec le temps par un autre chemin que ses courbes."""
import hashlib
import os
import re
import bpy
import numpy as np
from . import apercu_lus, comp_lu, film_marques, fusion_ordre, jeu, tl_vue
from .paint import MOD as ENCRE
from .units import T

# ce que Blender ou le kit y écrit en passant, et qui ne dit rien de l'image : ce qui dépend de l'image affichée y rendrait l'empreinte changeante
TOUS = {"rna_type", "is_runtime_data", "name_full", "session_uid", "tag", "preview", "asset_data", "original", "library", "library_weak_reference", "override_library", "animation_data", "use_fake_user", "use_extra_user", "users"}
SAUF = {
    "Object": {"name", "matrix_world", "matrix_local", "matrix_basis", "dimensions", "bound_box", "hide_viewport", "hide_render", "hide_select", "display_type", "motion_path", "active_material", "active_material_index", "active_shape_key",
               "active_shape_key_index", "use_mesh_mirror_x", "show_name", "show_axis", "show_bounds", "show_in_front", "show_texture_space", "children", "users_collection", "users_scene", "mode",
               "ak_montre", "ak_plis", "ak_separe", "ak_os_ouvert", "ak_os_liste", "ak_teinte", "ak_teinte_choisie", "ak_courbe_h", "ak_clip", "ak_tl_in", "ak_tl_out", "ak_duree", "ak_entree", "ak_sortie", "ak_visible", "ak_solo"},
    "Scene": {"name", "frame_current", "frame_current_final", "frame_subframe", "frame_float", "frame_preview_start", "frame_preview_end", "use_preview_range", "frame_start", "frame_end", "frame_step", "tool_settings", "cursor", "sequence_editor", "objects", "sync_mode", "keying_sets", "keying_sets_all",
              "timeline_markers", "unit_settings", "sequencer_colorspace_settings", "safe_areas", "transform_orientation_slots", "show_keys_from_selected_only", "lock_frame_selection_to_range", "collection", "annotation_data", "grease_pencil", "active_clip", "audio_volume", "use_audio", "use_audio_scrub",
              "ak_timeline", "ak_defile", "ak_graph", "ak_graph_kind", "ak_graph_auto", "ak_graph_box", "ak_graph_norm", "ak_frames", "ak_timecode", "ak_tc_start", "ak_tc_drop", "ak_paths", "ak_flot", "ak_names", "ak_tempo", "ak_tempo_on", "ak_tempo_snap", "ak_tempo_bar", "ak_tempo_shift", "ak_rendus", "ak_copies",
              "ak_pot", "ak_coloriage", "ak_perspective", "ak_cadrage", "ak_suivi", "ak_shy_on", "ak_anim_only", "ak_key_all", "ak_courbes2d", "ak_pris", "ak_grid",
              "ak_2d", "ak_onion", "ak_onion_in", "ak_onion_out", "ak_onion_opacity", "ak_onion_by", "ak_onion_keys", "ak_onion_loop", "ak_onion_line", "ak_onion_hand", "ak_onion_bars_in", "ak_onion_bars_out", "ak_onion_color_in", "ak_onion_color_out", "ak_calage", "ak_calage_angle", "ak_calage_apres", "ak_calage_miroir", "ak_pinceau_fond", "ak_lies"},      # l'aperçu prend les dessins comme à la lecture, sans pelures
    "GreasePencil": {"onion_mode", "onion_factor", "onion_keyframe_type", "ghost_before_range", "ghost_after_range", "use_ghost_custom_colors", "use_ghosts_always", "use_onion_fade", "use_onion_loop", "before_color", "after_color", "use_autolock_layers"},
    "GreasePencilTreeNode": {"select", "next_node", "prev_node", "channel_color", "use_onion_skinning", "lock", "show_expanded"},
    "GreasePencilLayer": {"select", "next_node", "prev_node", "channel_color", "use_onion_skinning", "lock", "lock_frame"},
    "RenderSettings": {"preview_pixel_size", "ffmpeg", "image_settings", "bake", "filepath", "stamp_note_text", "metadata_input", "threads", "use_file_extension", "use_overwrite", "use_placeholder"},
    "ViewLayer": {"objects", "depsgraph", "freestyle_settings"},
    "LayerCollection": {"collection"},
    "Collection": {"name", "objects", "all_objects", "collection_children", "collection_objects", "children_recursive", "exporters", "active_exporter_index", "color_tag", "ak_teinte", "ak_teinte_choisie", "ak_ouvert"},
    "PoseBone": {"matrix", "matrix_channel", "head", "tail", "motion_path"},
    bpy.types.Image.__name__: {"name", "pixels", "bindcode", "frame_duration", "render_slots", "has_data", "file_format", "resolution"},       # le format et la résolution ne sont connus qu'une fois le fichier ouvert
    "ImageUser": {"frame_current"},
    "NodeLink": {"from_node", "to_node", "from_socket", "to_socket"},
    "NodeTree": {"name", "view_center", "annotation", "grease_pencil", "active_input", "active_output"},
    "Node": {"select", "show_options", "show_preview", "show_texture", "location", "location_absolute", "width", "height", "dimensions", "internal_links", "color", "use_custom_color", "color_tag", "parent", "active_index", "active_item",
             "label", "hide", "warning_propagation", "panel_states", "bl_label", "bl_description", "bl_icon", "bl_width_default", "bl_width_min", "bl_width_max", "bl_height_default", "bl_height_min", "bl_height_max"},
    "NodeSocket": {"node", "show_expanded", "description", "is_linked", "hide_value", "link_limit"},
    "Modifier": {"show_expanded", "is_active", "execution_time", "use_pin_to_last"},
    "NodesModifier": {"node_warnings", "show_group_selector", "show_manage_panel", "open_output_attributes_panel", "open_manage_panel", "open_bake_panel", "open_named_attributes_panel", "open_bake_data_blocks_panel", "open_warnings_panel"},      # les alertes viennent du dernier calcul, et disparaissent hors de la durée du calque
    "Constraint": {"show_expanded", "active", "error_location", "error_rotation"},
    "TextCurve": {"edit_format"},
    "ID": {"name"},
}
JEU = jeu.VIEW, jeu.PRINT                               # ce que la timeline dit aux dessins d'un jeu : la durée et l'œil comptent déjà par ailleurs
SOUS = {comp_lu.OF, "ak_courbes", "ak_marques", "ak_marques_calque", "ak_tempo_poses", tl_vue.HID, tl_vue.LOOK, *JEU, fusion_ordre.VIEW, fusion_ordre.EXACT, "cycles", "ak_vis", "ak_db", "ak_fondu_a", "ak_fondu_z", "ak_fondu_debut", "ak_fondu_fin", "ak_natif", "ak_flou_vu", "ak_verrou", "ak_sid", "ak_fxs", "ak_shy", "ak_cp_pas", "ak_duree", "ak_entree", "ak_sortie", "ak_visible"}       # qui se voit et quand : voir apercu_cles.visibles
LOURDS = {"Mesh": {"vertices", "edges", "loops", "polygons", "loop_triangles", "loop_triangle_polygons", "corner_normals", "vertex_normals", "polygon_normals", "attributes", "color_attributes", "uv_layers", "vertex_colors", "uv_layer_clone", "uv_layer_stencil", "vertex_layers_float"},
          "GreasePencilLayer": {"frames"}, "GreasePencil": {"layers", "layer_groups", "root_nodes", "attributes", "color_attributes"}, "Curve": {"splines"}, "Key": {"key_blocks", "reference_key"}, "Curves": {"points", "curves", "attributes", "color_attributes", "position_data"}, "PointCloud": {"points", "attributes", "color_attributes"}}
CHEMINS = {"filepath", "filepath_raw"}
TEMPS = {"SIMULATION_INPUT", "SCENE_TIME", "INPUT_SCENE_TIME", "TIME", "MOVIECLIP"}       # nœuds qui lisent l'heure
HISTOIRE = {"CLOTH", "FLUID", "SOFT_BODY", "PARTICLE_SYSTEM", "DYNAMIC_PAINT", "COLLISION", "EXPLODE", "PARTICLE_INSTANCE"}      # leur image dépend des précédentes : on ne la calcule pas dans le désordre
HEURE = {"OCEAN", "BUILD", "WAVE", "MESH_CACHE", "MESH_SEQUENCE_CACHE", "GREASE_PENCIL_TIME", "GREASE_PENCIL_BUILD", "GREASE_PENCIL_NOISE", "GREASE_PENCIL_DASH"}
CHAMPS = {"FLOAT": ("value", 1, "f"), "INT": ("value", 1, "i"), "INT8": ("value", 1, "i"), "BOOLEAN": ("value", 1, "?"), "FLOAT_VECTOR": ("vector", 3, "f"), "FLOAT2": ("vector", 2, "f"), "INT16_2D": ("value", 2, "i"), "INT32_2D": ("value", 2, "i"),
          "INT32_3D": ("value", 3, "i"), "FLOAT_COLOR": ("color", 4, "f"), "BYTE_COLOR": ("color", 4, "f"), "QUATERNION": ("value", 4, "f"), "FLOAT4X4": ("value", 16, "f")}
_props = {}                                             # sorte de chose → ses réglages à lire


class Fiche:
    __slots__ = ("fixe", "refs", "table", "entier", "temps", "histoire", "greffes", "mots", "dure", "liens", "film")


# un nombre qui ne vaut que pour cette séance (le numéro d'un élément) : écrit entre deux signes qu'aucun texte lu ne contient, il s'enlève de l'empreinte durable
class Lien(int):
    def __repr__(self):
        return "\1%d\1" % self


PASSAGER = re.compile(b"\1\\d+\1")


def bref(*L):
    h = hashlib.blake2b(digest_size=16)
    for x in L:
        h.update(x if isinstance(x, bytes) else repr(x).encode())
    return h.digest()


def _reglages(x):
    """[(nom, sorte, tableau ?)] : ce qu'on lit de cette sorte de chose"""
    r = x.bl_rna
    k = r.identifier
    if k in _props:
        return _props[k]
    non, q, L = set(TOUS), r, []
    while q is not None:
        non |= SAUF.get(q.identifier, set()) | LOURDS.get(q.identifier, set())
        q = q.base
    for p in r.properties:
        if p.identifier in non or p.is_runtime and (p.is_skip_save or _derive(k, p.identifier)) or p.is_readonly and p.type not in {"POINTER", "COLLECTION"}:
            continue
        L.append((p.identifier, p.type, getattr(p, "is_array", False), p.is_runtime))
    if not _change(k):
        _props[k] = L
    return L


def _change(k):
    """Les réglages d'un effet en nœuds : une sorte de chose par arbre, que Blender refait quand l'arbre change"""
    return k.startswith("GeometryNodesInterface") or not hasattr(bpy.types, k)


def _derive(k, nom):
    """Un réglage calculé d'après d'autres (poignées des manettes, angle, niveau…) : ceux-là sont lus, pas lui"""
    d = getattr(getattr(bpy.types, k, None), nom, None)
    return bool(getattr(d, "keywords", {}).get("get"))


def _plat(v):
    """Un tableau, une couleur, une matrice, en nombres"""
    return tuple(_plat(q) if hasattr(q, "__len__") and not isinstance(q, str) else q for q in v)


def _masse(L, champ, n, sorte):
    a = np.empty(len(L) * n, {"f": np.float32, "i": np.int32, "?": bool}[sorte])
    L.foreach_get(champ, a)
    return bref(a.tobytes())


def _attributs(L):
    out = []
    for a in L:
        if a.name.startswith(".selection"):             # les traits choisis ne changent pas l'image
            continue
        c = CHAMPS.get(a.data_type)
        out.append((a.name, a.domain, a.data_type, _masse(a.data, *c) if c and len(a.data) else len(a.data)))
    return out


class _Lecture:
    """Parcourt un élément et tout ce qu'il contient, sans entrer dans les autres : ceux-là ont leur fiche"""

    def __init__(self, x):
        self.x, self.mots, self.refs, self.vus, self.temps, self.histoire, self.greffes = x, [], set(), set(), False, False, set()
        self.vifs, self.courbes, self.cases, self.liens = set(), [], [], []

    def lien(self, x):
        """Le numéro d'un autre élément, noté dans l'ordre : son nom prendra sa place dans l'empreinte durable (apercu_durable.py)"""
        self.liens.append(x.session_uid)
        return Lien(x.session_uid)

    # ------------------------------------------------ ce qui bouge
    def anime(self, x):
        """Les réglages animés ou pilotés ne sont pas fixes : leur valeur du moment ne compte pas"""
        ad = x.animation_data if hasattr(x, "animation_data") else None
        if ad is None:
            return
        for fc in T().curves_of(x):
            if not fc.mute and not (fc.group and fc.group.mute):
                self.ecarte(x, fc.data_path, fc.array_index)
                self.courbes.append(fc)
        for d in ad.drivers:
            self.ecarte(x, d.data_path, d.array_index)
            self.pilote(d)
        if any(len(t.strips) and not t.mute for t in ad.nla_tracks):
            self.temps = True
            for t in ad.nla_tracks:
                for s in t.strips:
                    self.lit(s, 6)
                    if s.action:
                        self.refs.add(s.action)

    def pilote(self, d):
        D = d.driver
        mots = [d.data_path, d.array_index, d.mute, D.type, D.expression, D.use_self]
        for v in D.variables:
            for t in v.targets:
                apercu_lus.note(t.data_path)
                mots += [v.name, v.type, self.lien(t.id) if t.id else 0, t.data_path, t.bone_target, t.transform_type, t.transform_space, t.rotation_mode, t.context_property if v.type == "CONTEXT_PROP" else ""]
                if t.id:
                    self.refs.add(t.id)
                    self.temps |= isinstance(t.id, bpy.types.Scene) and "frame" in t.data_path
                    if any(f'["{n}"]' in t.data_path for n in SOUS - {"ak_vis", *JEU}):       # lue par un pilote, elle compte
                        mots.append(repr(t.id.get(coupe(t.data_path)[1][2:-2])))
                self.temps |= v.type == "CONTEXT_PROP"
        mots += [entier(d), [(m.type, repr(_simple(m))) for m in d.modifiers]]
        self.mots.append(mots)
        if D.type == "SCRIPTED":
            apercu_lus.note(D.expression)
            self.temps |= "frame" in D.expression or not D.is_simple_expression

    def ecarte(self, x, chemin, i):
        debut, nom = coupe(chemin)
        try:
            q = x.path_resolve(debut) if debut else x
            self.vifs.add((q.as_pointer(), nom, i))
            self.vifs.add((q.as_pointer(), nom))
        except (ValueError, AttributeError):            # la propriété n'existe plus : la courbe ne sert à rien
            pass

    def libre(self, p, nom, v):
        """La valeur, sans ce qui en est animé"""
        if (p, nom) not in self.vifs:
            return v
        if isinstance(v, tuple):
            return tuple(None if (p, nom, i) in self.vifs else q for i, q in enumerate(v))
        return None

    # ------------------------------------------------ ce qui est fixe
    def lit(self, x, fond=0):
        p, k = x.as_pointer(), x.bl_rna.identifier
        if (p, k) in self.vus or fond > 12:
            return
        self.vus.add((p, k))
        mots = self.mots
        mots.append(k)
        for nom, sorte, tableau, ajoute in _reglages(x):
            if ajoute and not x.is_property_set(nom):   # à sa valeur de départ, ou calculé d'après d'autres réglages, eux-mêmes lus
                continue
            try:
                v = getattr(x, nom)
            except (AttributeError, RuntimeError, ValueError, TypeError):
                continue
            if sorte == "POINTER":
                if v is not None:
                    self.pointe(x, nom, v, fond)
            elif sorte == "COLLECTION":
                (isinstance(x, _ARBRE) and _PRESSES.get(nom) or _Lecture.liste)(self, nom, v, fond)
            else:
                v = _plat(v) if tableau else tuple(sorted(v)) if isinstance(v, set) else v
                if nom in CHEMINS and v[:1] != "<":     # enregistrer le projet, ou le déplacer, récrit les chemins : c'est le même fichier
                    q = bpy.path.abspath(v, library=x.id_data.library)
                    v = os.path.realpath(q) if os.path.isabs(q) else v
                mots.append((nom, self.libre(p, nom, v)))
        if not _change(k):
            self.propres(x, p)
        self.special(x, k)

    def pointe(self, x, nom, v, fond):
        if isinstance(v, bpy.types.ID):
            if v.is_embedded_data:                      # l'arbre d'une matière lui appartient
                self.greffes.add(v.as_pointer())
                self.mots.append(nom)
                self.anime(v)
                self.lit(v, fond + 1)
            else:
                self.renvoi(nom, v)
        elif isinstance(v, bpy.types.bpy_struct):
            n = len(self.mots)
            self.mots.append(nom)
            self.lit(v, fond + 1)
            if len(self.mots) == n + 2 and isinstance(v, bpy.types.PropertyGroup):       # un groupe de réglages encore vierge : Blender le crée dès qu'on le regarde
                del self.mots[n:]

    def renvoi(self, nom, v):
        self.mots.append((nom, self.lien(v)))
        self.refs.add(v)

    def liste(self, nom, v, fond):
        self.mots.append((nom, len(v)))
        for q in v:
            if isinstance(q, bpy.types.ID):
                self.renvoi("", q)
            elif isinstance(q, bpy.types.bpy_struct):
                self.lit(q, fond + 1)

    def prises(self, nom, L, _fond):
        """Les prises d'un nœud : il y en a des centaines par matière, et seule leur valeur compte"""
        mots = self.mots
        mots.append((nom, len(L)))
        for q in L:
            v = getattr(q, "default_value", None)
            if isinstance(v, bpy.types.ID):
                self.renvoi("", v)
                continue
            if hasattr(v, "__len__") and not isinstance(v, str):
                v = _plat(v)
            mots.append((q.type, self.libre(q.as_pointer(), "default_value", v) if self.vifs else v))

    def branchements(self, nom, L, _fond):
        """Les liens d'un arbre de nœuds"""
        self.mots.append((nom, [(q.from_node.name, q.from_socket.identifier, q.to_node.name, q.to_socket.identifier, q.is_muted) for q in L]))

    def propres(self, x, p):
        """Les propriétés que le kit, un script ou l'utilisateur a ajoutées"""
        k = x.bl_rna.identifier
        if k in _nues:
            return
        try:
            L = list(x.items())
        except (TypeError, AttributeError):             # cette sorte de chose n'en a jamais
            _nues.add(k)
            return
        for n, v in L:
            if n in SOUS:
                continue
            if isinstance(v, bpy.types.ID):
                self.renvoi(n, v)
                continue
            if isinstance(x, bpy.types.Scene) and not apercu_lus.compte(n):       # une note rangée là : personne ne la lit
                continue
            v = v.to_dict() if hasattr(v, "to_dict") else tuple(v) if hasattr(v, "__len__") and not isinstance(v, (str, bytes)) else v
            q = self.libre(p, f'["{n}"]', v)
            self.mots.append((n, q if isinstance(q, (int, float, str, bytes, bool, tuple, type(None))) else repr(q)))

    def special(self, x, k):
        t = bpy.types
        if isinstance(x, t.Node):
            self.temps |= x.type in TEMPS or "SceneTime" in x.bl_idname or "NodeTime" in x.bl_idname
            if x.bl_idname == "ShaderNodeAttribute" and x.attribute_type == "VIEW_LAYER":
                apercu_lus.note_nom(x.attribute_name)
            self.histoire |= "Simulation" in x.bl_idname or x.type == "R_LAYERS" and x.scene not in {None, bpy.context.scene}
        elif isinstance(x, t.Modifier):
            self.temps |= x.type in HEURE
            self.histoire |= x.type in HISTOIRE
        elif isinstance(x, t.Image):
            self.temps |= x.source in {"MOVIE", "SEQUENCE"}
            self.mots.append((x.is_dirty, tuple(x.size) if x.source == "GENERATED" else 0))
        elif isinstance(x, t.Mesh):
            if x.is_editmode:
                self.histoire = True
            self.mots.append((_attributs(x.attributes), _masse(x.polygons, "loop_start", 1, "i") if len(x.polygons) else 0))
        elif isinstance(x, t.Curve):
            self.traces(x)
        elif isinstance(x, t.GreasePencil):
            self.dessins(x)
        elif isinstance(x, (t.Curves, t.PointCloud)):
            self.mots.append(_attributs(x.attributes))
        elif isinstance(x, t.Key):
            self.mots.append([(b.name, b.mute, self.libre(b.as_pointer(), "value", b.value), b.slider_min, b.slider_max, b.interpolation, b.vertex_group, b.relative_key.name, _masse(b.points, "co", 3, "f") if len(b.points) else 0) for b in x.key_blocks])
        elif isinstance(x, t.Object):
            self.calque(x)
        elif isinstance(x, t.Collection):
            self.refs.update(x.all_objects)
        elif isinstance(x, t.Scene):
            self.histoire |= x.rigidbody_world is not None
            for m in x.timeline_markers:
                if m.camera:                            # une autre caméra à partir d'ici
                    self.temps = True
                    self.renvoi(m.frame, m.camera)

    def calque(self, o):
        self.mots.append((o.type, o.get(tl_vue.LOOK, o.display_type), cache(o)))
        if o.type == "FONT" and ("ak_txt" in o or "ak_exprs" in o) or o.type == "CURVE" and "ak_trace" in o:       # le texte et le tracé animés s'écrivent image par image (source_text.py, trace.py)
            self.temps = True
        if o.get("ak_orient"):
            self.temps = True
            self.vifs.add((o.as_pointer(), "delta_rotation_euler"))

    def traces(self, c):
        out = [getattr(c, "is_editmode", False)]
        self.histoire |= bool(getattr(c, "is_editmode", False))
        for s in c.splines:
            B = s.type == "BEZIER"
            P = s.bezier_points if B else s.points
            out.append((s.type, s.use_cyclic_u, s.use_cyclic_v, s.order_u, s.resolution_u, s.use_smooth, s.material_index, s.radius_interpolation, s.tilt_interpolation, len(P)))
            if len(P):
                out += [_masse(P, q, 3 if B else 4, "f") for q in (("co", "handle_left", "handle_right") if B else ("co",))] + [_masse(P, q, 1, "f") for q in ("radius", "tilt")]
        self.mots.append(out)

    def dessins(self, g):
        """Une image ne montre qu'un dessin par sous-calque : en retoucher un ne refait que les siennes"""
        for c in g.layers:
            self.lit(c, 6)
            self.cases.append(sorted((f.frame_number, bref(_attributs(f.drawing.attributes)) if f.drawing else b"") for f in c.frames))


_ARBRE = bpy.types.Node, bpy.types.NodeTree
_PRESSES = {"inputs": _Lecture.prises, "outputs": _Lecture.prises, "links": _Lecture.branchements}
_nues = set()


def legere(x):
    """Ce qui peut changer dans une matière, un décor ou un arbre de nœuds cachés sans que Blender signale un nœud retouché : ses propres réglages, ses courbes et ses pilotes"""
    L = _Lecture(x)
    for nom, sorte, tableau, _a in _reglages(x):
        if sorte not in {"POINTER", "COLLECTION"}:
            v = getattr(x, nom)
            L.mots.append(_plat(v) if tableau else v)
    L.propres(x, 0)
    for y in (x, getattr(x, "node_tree", None)):
        ad = y.animation_data if y is not None else None
        if ad is not None:
            L.mots += [(fc.data_path, fc.array_index, fc.mute, entier(fc), [(m.type, m.mute, repr(_simple(m))) for m in fc.modifiers]) for fc in T().curves_of(y)]
            L.mots += [(d.data_path, d.array_index, d.mute, d.driver.type, d.driver.expression, [(v.name, [(t.id.session_uid if t.id else 0, t.data_path) for t in v.targets]) for v in d.driver.variables]) for d in ad.drivers]
            L.mots.append(len(ad.nla_tracks))
    return bref(L.mots)


def _simple(x):
    return [(n, _plat(getattr(x, n)) if t else getattr(x, n)) for n, s, t, _r in _reglages(x) if s not in {"POINTER", "COLLECTION"} and not n.startswith("show_")]


def cache(o):
    """Caché par quelqu'un d'autre que la timeline ?"""
    n = o.get(tl_vue.HID)
    if n is None:
        return o.hide_viewport and jeu.VIEW not in o    # un dessin d'un jeu : ses pilotes comptent déjà, et disent lequel se montre à chaque image
    return bool(isinstance(n, int) and n & tl_vue.MARK and not n & tl_vue.VIEW and o.hide_viewport)


def coupe(chemin):
    """'modifiers["x"].strength' → ('modifiers["x"]', 'strength') ; 'data["y"]' → ('data', '["y"]')"""
    if chemin.endswith("]"):
        i = chemin.rfind('["')
        if i >= 0 and chemin.endswith('"]'):
            return chemin[:i], chemin[i:]
    i = chemin.rfind(".")
    return (chemin[:i], chemin[i + 1:]) if i >= 0 else ("", chemin)


def entier(fc):
    """Toute la courbe : ses clés, leurs poignées, leur interpolation"""
    P = fc.keyframe_points
    n = len(P)
    if not n:
        return 0
    a, b = np.empty(n * 6, np.float32), np.empty(n * 2, np.int32)
    for i, k in enumerate(("co", "handle_left", "handle_right")):
        P.foreach_get(k, a[i * 2 * n:(i + 1) * 2 * n])
    P.foreach_get("interpolation", b[:n])
    P.foreach_get("easing", b[n:])
    plus = [(k.back, k.amplitude, k.period) for k in P if k.interpolation in {"BACK", "ELASTIC"}]
    return bref(a.tobytes(), b.tobytes(), fc.extrapolation, plus)


_suivies = {}                                           # courbe entière, première et dernière image → ses valeurs


def suit(fc, a, b):
    """(empreinte de la courbe, sa valeur à chaque image)"""
    M = [(m.type, m.mute, repr(_simple(m))) for m in fc.modifiers]
    q = bref(entier(fc), M)
    v = _suivies.get((q, a, b))
    if v is None:
        if len(_suivies) > 6000:
            _suivies.clear()
        v = _suivies[q, a, b] = np.array([fc.evaluate(f) for f in range(a, b + 1)], np.float32)
    return q, v


_medias, _relus = {}, {"n": 0, "vues": set()}              # {image: la date de son fichier à la première lecture} ; combien de fois on a demandé de relire des fichiers


def recharge():
    """Relire un fichier ne signale rien dans Blender : on le voit aux dernières actions de l'utilisateur"""
    L = {o.as_pointer() for o in bpy.context.window_manager.operators if o.bl_idname.replace(".", "_OT_").upper() in {"NEMO_KIT_OT_RELOAD", "IMAGE_OT_RELOAD"}}
    if L - _relus["vues"]:
        _relus["n"] += 1
    _relus["vues"] = L


def relus():
    return _relus["n"]


def _contenu(x):
    """Ce que montre une image, au-delà de ses réglages. Ses pixels ne sont lus que si elle a été peinte, ou si son fichier a changé depuis"""
    date = None
    if x.source in {"FILE", "TILED"} and not x.packed_file:
        try:
            q = os.stat(bpy.path.abspath(x.filepath, library=x.library))
            date = q.st_mtime_ns, q.st_size
        except OSError:
            pass
    peinte = x.is_dirty or _medias.setdefault(x.session_uid, date) != date
    if not peinte or x.source in {"MOVIE", "SEQUENCE"} or not len(x.pixels):
        return Lien(_relus["n"])
    a = np.empty(len(x.pixels), np.float32)
    x.pixels.foreach_get(a)
    return Lien(_relus["n"]), bref(a.tobytes())


def _montres(F, a, b):
    """L'empreinte du dessin que ce sous-calque montre à chaque image, en deux nombres ; zéro : rien"""
    v = np.zeros((b - a + 1, 2), np.uint32)
    for n, (f, h) in enumerate(F):
        if h:
            v[max(0, f - a):max(0, (F[n + 1][0] if n + 1 < len(F) else b + 1) - a)] = np.frombuffer(h[:8], np.uint32)
    return v


def fiche(x, a, b, mots=False):
    """La fiche de x, ses courbes suivies de l'image a à l'image b. mots : garde aussi tout ce qui a été lu, pour les essais"""
    L = _Lecture(x)
    prise = isinstance(x, bpy.types.Image) and x.name.startswith(film_marques.PRISE)      # remplie par la vue : ce qu'elle filme est lu à sa place
    L.anime(x)
    if getattr(x, "type", "") == "GREASEPENCIL" and x.modifiers.get(ENCRE):     # montré ou non pendant qu'on dessine ; à la lecture, toujours
        L.vifs.add((x.modifiers[ENCRE].as_pointer(), "show_viewport"))
    if x.bl_rna.identifier == "Action":                 # lue par une bande de montage d'animation
        for fc in T().curves_of(x) if hasattr(x, "fcurves") else ():
            L.mots.append(entier(fc))
        L.temps = True
    elif not prise:
        L.lit(x)
    if isinstance(x, bpy.types.Image) and not prise:
        L.mots.append(_contenu(x))
    f = Fiche()
    C = [(fc.data_path, fc.array_index, *suit(fc, a, b)) for fc in L.courbes]
    lu = repr((L.mots, [c[:2] for c in C])).encode()
    f.fixe, f.dure, f.liens = bref(lu), bref(PASSAGER.sub(b"", lu)), L.liens
    f.entier = bref([c[2] for c in C], L.cases)
    T_ = [*(c[3].view(np.uint32)[:, None] for c in C), *(_montres(F, a, b) for F in L.cases)]
    f.table = np.concatenate(T_, 1) if T_ else None
    f.refs = {r for r in L.refs if r is not None and r != x and not (r.name.startswith(fusion_ordre.NAME))}
    f.temps, f.histoire, f.greffes, f.mots = L.temps, L.histoire, L.greffes, L.mots if mots else None
    f.film = prise or isinstance(x, bpy.types.Image) and x.source in {"MOVIE", "SEQUENCE"}
    return f
