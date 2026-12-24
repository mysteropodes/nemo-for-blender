"""Les petites commandes d'After qui n'ont qu'une touche : toutes les clés, clé d'ancrage, compos voisines, et les signes que Blender ne reconnaît pas sur un clavier français"""
import json
import bpy
from . import anchor, comp_lien, comp_lu, comp_ui, tl_data, tl_keys
from .tl_ops_base import UNDO, _Keyed, free
from .units import T, comp_view, in_comp, in_timeline


class AK_OT_keys_all(_Keyed, bpy.types.Operator):
    "Choisir toutes les clés affichées des calques choisis, ou de tous les calques"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_all", "Choisir toutes les clés visibles", UNDO

    def execute(self, context):
        t = T()
        L = free(context, t.picked_layers(context) or t.layers(context))
        K = [(o, k) for o in L for p in t.shown(o) for fc in t.curves_for(o, p) for k in fc.keyframe_points]
        if not K:                                       # aucune propriété ouverte : celles qui bougent
            K = [(o, k) for o in L for fc in t.all_curves([o]) for k in fc.keyframe_points]
        if not K:
            self.report({"INFO"}, "Aucune clé à choisir")
            return {"CANCELLED"}
        t.pick(context, list(dict.fromkeys(o for o, _k in K)))
        for _o, k in K:
            tl_keys.pick_key(k)
        t.redraw()
        return {"FINISHED"}


class AK_OT_anchor_key(_Keyed, bpy.types.Operator):
    "Poser une clé de point d'ancrage à la tête de lecture"
    bl_idname, bl_label, bl_options = "nemo_kit.anchor_key", "Poser une clé d'ancrage", UNDO

    def execute(self, context):
        t, done = T(), False
        for o in free(context, t.picked_layers(context)):
            anchor.ensure(o)
            done |= tl_data.add_key(o, anchor.PATH, None, t.here(context, o, anchor.PATH))
            t.show(o, t.shown(o) + [anchor.PATH])
        t.redraw()
        return {"FINISHED"} if done else {"CANCELLED"}


class AK_OT_channel_key(bpy.types.Operator):
    "Voir une seule couche : rouge, vert, bleu ou alpha. La même touche encore : toutes"
    bl_idname, bl_label = "nemo_kit.channel_key", "Voir une couche"
    value: bpy.props.StringProperty()

    def execute(self, context):
        return bpy.ops.nemo_kit.viewer(do="channel", value="RGB" if context.scene.ak_channel == self.value else self.value)


class AK_OT_tl_find(bpy.types.Operator):
    "Chercher un calque : on écrit tout de suite dans le champ de la timeline"
    bl_idname, bl_label = "nemo_kit.tl_find", "Chercher dans la timeline"

    @classmethod
    def poll(cls, context):
        return in_timeline(context) and in_comp(context.scene)

    def invoke(self, context, event):
        return bpy.ops.anim.channels_select_filter("INVOKE_DEFAULT")


class AK_MT_flow(bpy.types.Menu):
    bl_label = "Compos voisines"

    def draw(self, context):
        l, s = self.layout, context.scene
        up = [q for q in comp_ui.comps() if q != s and comp_lien.HERE in q and any(comp_lu.comp_of(k) == s for k in comp_lu.uses(q))]
        down = list(dict.fromkeys(comp_lu.comp_of(k) for k in comp_lu.uses(s))) if comp_lien.HERE in s else []
        seen = [q for q in down if q and q != s]
        for title, L, icon in (("Posée dans", up, "TRIA_UP"), ("Contient", seen, "TRIA_DOWN"), ("Autres compos", [q for q in comp_ui.comps() if q not in up + seen + [s]], "SEQUENCE")):
            if L:
                l.label(text=title)
                for q in L:
                    l.operator("nemo_kit.open_comp", text=q.name, icon=icon, translate=False).name = q.name
                l.separator()
        if len(comp_ui.comps()) < 2:
            l.label(text="Aucune autre compo dans le projet")


class AK_OT_flow(bpy.types.Operator):
    "Les compos qui contiennent celle-ci, celles qu'elle contient, et les autres (Tab)"
    bl_idname, bl_label = "nemo_kit.flow", "Compos voisines"

    def invoke(self, context, event):
        if not in_comp(context.scene) or context.mode != "OBJECT" or not (comp_view(context) or in_timeline(context)):
            return {"PASS_THROUGH"}
        bpy.ops.wm.call_menu(name="AK_MT_flow")
        return {"FINISHED"}


# ---------------------------------------------------------------- clavier français
# signe tapé : (touches où Blender le reconnaît déjà, où agir, commande, réglages)
SIGNS = {"/": ({"SLASH", "NUMPAD_SLASH"}, "VIEW", "nemo_kit.comp_nav", {"action": "FIT"}), ":": ({"SEMI_COLON"}, "VIEW", "nemo_kit.comp_nav", {"action": "FULL"}),
         ".": ({"PERIOD", "NUMPAD_PERIOD"}, "VIEW", "nemo_kit.comp_nav", {"action": "IN"}), "'": ({"QUOTE"}, "", "nemo_kit.viewer", {"do": "guide", "value": "safe"}),
         "[": ({"LEFT_BRACKET"}, "TIME", "nemo_kit.layer_edge", {"mode": "MOVE_IN"}), "]": ({"RIGHT_BRACKET"}, "TIME", "nemo_kit.layer_edge", {"mode": "MOVE_OUT"})}
FLAT = {".": (set(), "", "nemo_kit.frames", {"do": "FORWARD"})}              # Animation 2D


class AK_OT_sign(bpy.types.Operator):
    "Le même raccourci sur tous les claviers : le signe tapé compte, pas la touche"
    bl_idname, bl_label = "nemo_kit.sign", "Raccourci par signe"
    bl_options = {"UNDO"}

    def invoke(self, context, event):
        z = SIGNS.get(event.unicode)
        here = "VIEW" if comp_view(context) else "TIME" if in_timeline(context) else None
        if z is None or here is None or event.type in z[0] or event.is_repeat or context.mode == "EDIT_TEXT":
            return {"PASS_THROUGH"}
        _known, where, op, args = FLAT.get(event.unicode, z) if context.scene.ak_2d else z
        if where in ("", here):
            mod, name = op.split(".")
            getattr(getattr(bpy.ops, mod), name)("INVOKE_DEFAULT", **args)
        elif here == "VIEW":
            bpy.ops.nemo_kit.key("INVOKE_DEFAULT", op=op, args=json.dumps(args), tl=True)
        else:
            bpy.ops.nemo_kit.in_view("INVOKE_DEFAULT", op=op, args=json.dumps(args))
        return {"FINISHED"}


classes = AK_OT_keys_all, AK_OT_anchor_key, AK_OT_channel_key, AK_OT_tl_find, AK_MT_flow, AK_OT_flow, AK_OT_sign


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
