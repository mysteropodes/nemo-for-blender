"""Choisir un mode de fusion, poser un cache"""
import bpy
from . import legeres
from .blending import ITEMS, KEY, _find, apply_mode
from .comp import PX
from .fusion_ordre import GARDE
from .fx_noeuds import image_node


def _mark(x):
    if x.ak_mode == "NORMAL" and GARDE not in x:
        x.pop(KEY, None)
    else:
        x[KEY] = 1


def _chosen(x, context):
    """Un mode vient d'être choisi. Les anciens calques de la compo passent avec lui au calcul d'After : les deux ne se mélangent pas"""
    _mark(x)
    q = x.get("ak_matiere_de")                          # la jumelle d'une matière (matiere3d.py) : l'originale retient son mode, pour la prochaine jumelle
    if q is not None:
        q.pop(GARDE, None)
        if GARDE in x:
            q[GARDE] = 1
        q.ak_mode = x.ak_mode
    if isinstance(x, bpy.types.Material):
        apply_mode(x)
    if KEY in x and context and context.scene:
        for m in {s.material for o in context.scene.objects if o is not None for s in o.material_slots} - {None, x}:
            if m.ak_mode != "NORMAL" and KEY not in m:
                _mark(m)
                apply_mode(m)


class AK_OT_matte(bpy.types.Operator):
    "Montre une image ou une vidéo seulement à l'intérieur d'un texte ou d'une forme. Sélectionner l'image, puis la forme en dernier (Maj+clic)"
    bl_idname = "nemo_kit.matte"
    bl_label = "Cache : image dans la forme"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.object is not None and len(context.selected_objects) == 2

    def execute(self, context):
        shape = context.object
        src = next((o for o in context.selected_objects if o != shape), None)
        t0 = image_node(src) if src else None
        m = shape.active_material
        if not t0 or not m or not _find(m.node_tree, "BSDF_PRINCIPLED"):
            self.report({"WARNING"}, "Sélectionner d'abord l'image ou la vidéo, puis le texte ou la forme en dernier")
            return {"CANCELLED"}
        nt = m.node_tree
        from .fx_noeuds import clean
        clean(nt, _find(nt, "BSDF_PRINCIPLED"))             # les effets se rebranchent après le cache
        for n in [n for n in nt.nodes if n.name.startswith("AK_cache")]:
            if n.name.startswith("AK_cache_alpha") and n.inputs[0].is_linked:       # rebranche l'opacité d'origine
                nt.links.new(n.inputs[0].links[0].from_socket, _find(nt, "BSDF_PRINCIPLED").inputs["Alpha"])
            nt.nodes.remove(n)
        b = _find(nt, "BSDF_PRINCIPLED")

        def node(t, name, x):
            n = nt.nodes.new(t)
            n.name, n.location = "AK_cache_" + name, (x, 600)
            return n
        tc = node("ShaderNodeTexCoord", "coord", -1300)
        tc.object = src                     # l'image garde sa place, son échelle et ses clés
        mp = node("ShaderNodeMapping", "cadre", -1100)
        w, h = legeres.taille(t0.image)
        if not w or not h:                      # une suite d'images pas encore lue ne connaît pas sa taille : le calque, si
            w, h = (PX * (max(v.co[i] for v in src.data.vertices) - min(v.co[i] for v in src.data.vertices)) for i in (0, 1))
        mp.inputs["Scale"].default_value = (PX / w, PX / h, 1)
        mp.inputs["Location"].default_value = (0.5, 0.5, 0)
        t = node("ShaderNodeTexImage", "image", -900)
        t.image, t.extension = t0.image, "CLIP"
        for k in ("frame_duration", "frame_start", "frame_offset", "use_auto_refresh", "use_cyclic"):
            setattr(t.image_user, k, getattr(t0.image_user, k))
        if t0.image.source in {"MOVIE", "SEQUENCE"}:
            from . import temps_video
            temps_video.adopt(src, context.scene)
            temps_video.wire(context.scene, src, t)
        nt.links.new(tc.outputs["Object"], mp.inputs[0])
        nt.links.new(mp.outputs[0], t.inputs[0])
        nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
        a = node("ShaderNodeMath", "alpha", -400)
        a.operation = "MULTIPLY"
        if b.inputs["Alpha"].is_linked:
            nt.links.new(b.inputs["Alpha"].links[0].from_socket, a.inputs[0])
        else:
            a.inputs[0].default_value = b.inputs["Alpha"].default_value
        nt.links.new(t.outputs["Alpha"], a.inputs[1])
        nt.links.new(a.outputs[0], b.inputs["Alpha"])
        from .fx import rebuild
        rebuild(shape)
        apply_mode(m)
        if hasattr(src, "ak_visible"):
            src.ak_visible = False
        else:
            src.hide_render = src.hide_viewport = True
        return {"FINISHED"}


def register():
    bpy.types.Material.ak_mode = bpy.props.EnumProperty(name="Mode de fusion", items=ITEMS, update=_chosen)
    bpy.types.Collection.ak_mode = bpy.props.EnumProperty(name="Mode de fusion", items=ITEMS, update=_chosen)      # un dossier, fondu d'un bloc
    bpy.utils.register_class(AK_OT_matte)


def unregister():
    bpy.utils.unregister_class(AK_OT_matte)
    del bpy.types.Material.ak_mode, bpy.types.Collection.ak_mode
