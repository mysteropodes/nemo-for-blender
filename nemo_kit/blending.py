"""Modes de fusion et caches, directement dans la matière du calque (visibles en direct dans la vue)."""
import bpy
from .comp import PX
from .fusion_modes import TABLE

TAG = "AK_fusion"
KEY = "ak_fusion"                                       # sur une matière ou un dossier : fondu comme dans After, par fusion.py. Sans elle, l'ancien calcul reste
OLD = {"NORMAL": 0, "MULTIPLY": 1, "SCREEN": 2, "ADD": 3}                 # numéros enregistrés dans les anciens projets : ne jamais les changer
TIPS = {"MULTIPLY": "Assombrit : le blanc disparaît", "SCREEN": "Éclaircit : le noir disparaît", "ADD": "Lumière, lueurs, flammes"}
MODES = [(q[0], q[1], TIPS.get(q[0], "")) for q in TABLE if q]
_new = iter(range(4, 100))
ITEMS = [q and (q[0], q[1], TIPS.get(q[0], ""), "NONE", OLD[q[0]] if q[0] in OLD else next(_new)) for q in TABLE]       # None : un trait dans le menu


def _find(nt, kind):
    return next((n for n in nt.nodes if n.type == kind and not n.name.startswith("AK_fx_cache")), None)


def apply_mode(m):
    nt = m.node_tree
    b, out = _find(nt, "BSDF_PRINCIPLED"), _find(nt, "OUTPUT_MATERIAL")
    if not b or not out:
        return
    for n in [n for n in nt.nodes if n.name.startswith(TAG)]:
        nt.nodes.remove(n)

    def node(t, i):
        n = nt.nodes.new(t)
        n.name, n.location = TAG, (b.location.x + 180 * i, b.location.y - 700)
        return n

    def feed(src, dst):
        """Recopie dans dst ce qui alimente src (lien ou valeur)"""
        if src.is_linked:
            nt.links.new(src.links[0].from_socket, dst)
        else:
            dst.default_value = src.default_value
    if m.ak_mode == "NORMAL" or KEY in m:
        nt.links.new(b.outputs[0], out.inputs["Surface"])
        return
    mix = node("ShaderNodeMix", 0)          # couleur dosée par l'opacité
    mix.data_type = "RGBA"
    neutral = 1.0 if m.ak_mode == "MULTIPLY" else 0.0
    feed(b.inputs["Alpha"], mix.inputs[0])
    mix.inputs[6].default_value = (neutral, neutral, neutral, 1)
    feed(b.inputs["Emission Color"], mix.inputs[7])
    clear = node("ShaderNodeBsdfTransparent", 2)
    clear.inputs[0].default_value = (1, 1, 1, 1)
    if m.ak_mode == "MULTIPLY":
        nt.links.new(mix.outputs[2], clear.inputs[0])
        nt.links.new(clear.outputs[0], out.inputs["Surface"])
        return
    if m.ak_mode == "SCREEN":
        inv = node("ShaderNodeInvert", 1)
        nt.links.new(mix.outputs[2], inv.inputs["Color"])
        nt.links.new(inv.outputs[0], clear.inputs[0])
    em, add = node("ShaderNodeEmission", 1), node("ShaderNodeAddShader", 3)
    nt.links.new(mix.outputs[2], em.inputs["Color"])
    nt.links.new(em.outputs[0], add.inputs[0])
    nt.links.new(clear.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Surface"])


def _mark(x):
    if x.ak_mode == "NORMAL":
        x.pop(KEY, None)
    else:
        x[KEY] = 1


def _chosen(x, context):
    """Un mode vient d'être choisi. Les anciens calques de la compo passent avec lui au calcul d'After : les deux ne se mélangent pas"""
    _mark(x)
    if isinstance(x, bpy.types.Material):
        apply_mode(x)
    if KEY in x and context and context.scene:
        for m in {s.material for o in context.scene.objects if o is not None for s in o.material_slots} - {None, x}:
            if m.ak_mode != "NORMAL" and KEY not in m:
                _mark(m)
                apply_mode(m)


def image_node(o):
    for s in o.material_slots:
        if s.material and s.material.node_tree:
            n = next((n for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not n.name.startswith(("AK_cache", "AK_fx_cache"))), None)
            if n:
                return n
    return None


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
        from .fx_color import clean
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
        w, h = t0.image.size
        mp.inputs["Scale"].default_value = (PX / w, PX / h, 1)
        mp.inputs["Location"].default_value = (0.5, 0.5, 0)
        t = node("ShaderNodeTexImage", "image", -900)
        t.image, t.extension = t0.image, "CLIP"
        for k in ("frame_duration", "frame_start", "frame_offset", "use_auto_refresh", "use_cyclic"):
            setattr(t.image_user, k, getattr(t0.image_user, k))
        if t0.image.source in {"MOVIE", "SEQUENCE"}:
            from . import remap
            remap.adopt(src, context.scene)
            remap.wire(context.scene, src, t)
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
