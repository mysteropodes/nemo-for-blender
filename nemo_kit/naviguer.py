"""Molette, deux doigts et touches de zoom : dans la timeline et dans la compo, avec les gestes d'After"""
import math
import bpy
from bpy.props import EnumProperty, IntProperty
from . import canvas, espace, graph, graph_edit, tl_zoom, viewer
from .units import T, comp_view, in_comp, in_timeline
from .vue_prise import scaled, zoom_at

STEPS = 1.5, 3.1, 6.25, 12.5, 25, 100 / 3, 50, 100, 200, 400, 800, 1600        # les crans de zoom d'After
WHEEL = 1.2


class AK_OT_tl_scroll(bpy.types.Operator):
    "Molette ou deux doigts : défile dans les calques. Avec Maj : dans le temps. Avec Alt ou Cmd : zoome dans le temps"
    bl_idname = "nemo_kit.tl_scroll"
    bl_label = "Défiler dans la timeline"
    wheel: IntProperty(default=0, options={"SKIP_SAVE"})
    zoom: IntProperty(default=0, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        t = T()
        if not in_timeline(context) or context.region.type not in {"WINDOW", "CHANNELS"}:
            return {"PASS_THROUGH"}
        if self.wheel:
            dx, dy = 0, self.wheel * 2 * 20 * t.ui_scale()
            if event.shift:
                dx, dy = -dy * 1.5, 0
        elif not self.zoom:
            dx, dy = event.mouse_x - event.mouse_prev_x, event.mouse_y - event.mouse_prev_y
        win = next(r for r in context.area.regions if r.type == "WINDOW")
        curves = graph.on(context) and context.region.type == "WINDOW" and graph_edit.inside(context, event.mouse_region_y) and not self.zoom and not event.alt
        if curves and (event.ctrl or event.oskey or abs(dy) >= abs(dx)):
            graph_edit.scroll(context, event, self.wheel, dx, dy)
            return {"FINISHED"}
        if self.zoom:                                   # au clavier : la tête de lecture reste où elle est
            tl_zoom.by(context, context.area, .77 if self.zoom > 0 else 1.3)
            return {"FINISHED"}
        if event.alt or event.ctrl or event.oskey:      # à la molette : l'image sous la souris reste dessous
            d = self.wheel and (12 if self.wheel > 0 else -12) or dy
            tl_zoom.by(context, context.area, math.exp(d * .012), min(max(event.mouse_x - win.x, 0), win.width))
            return {"FINISHED"}
        if abs(dx) > abs(dy):
            with context.temp_override(region=win):
                bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=int(-dx), deltay=0)
            return {"FINISHED"}
        t.scroll(context, context.region, context.scene.ak_defile + dy)
        t.redraw()
        return {"FINISHED"}


class AK_OT_comp_nav(bpy.types.Operator):
    "Compo : molette ou deux doigts pour zoomer, bouton du milieu, H ou Espace pour déplacer"
    bl_idname = "nemo_kit.comp_nav"
    bl_label = "Naviguer dans la compo"
    action: EnumProperty(items=[("ZOOM", "Zoom", ""), ("PINCH", "Pincer", ""), ("NEAR", "Molette avant", ""), ("FAR", "Molette arrière", ""), ("PAN", "Déplacer", ""), ("IN", "Zoom avant", ""), ("OUT", "Zoom arrière", ""),
                                ("FIT", "Adapter", ""), ("FIT100", "Adapter, jusqu'à 100 %", ""), ("FULL", "100 %", "")])

    def invoke(self, context, event):
        if not comp_view(context):
            return self.libre(context, event) if in_comp(context.scene) and context.region_data and not espace.active(context) else {"PASS_THROUGH"}
        k, r, r3 = self.action, context.region, context.region_data
        if k == "PAN":
            return bpy.ops.view3d.move("INVOKE_DEFAULT") and {"FINISHED"}
        now = viewer.percent(context)
        if k in {"FIT", "FIT100"}:
            canvas.fit(context)
            r3.update()
            if k == "FIT100" and viewer.percent(context) > 100:
                viewer.set_percent(context, 100)
            return {"FINISHED"}
        if k in {"IN", "OUT", "FULL"}:                  # au clavier : par crans, le milieu de la vue ne bouge pas
            to = 100 if k == "FULL" else next((z for z in STEPS if z > now * 1.005), STEPS[-1]) if k == "IN" else next((z for z in reversed(STEPS) if z < now * .995), STEPS[0])
            zoom_at(context, r.width / 2, r.height / 2, scaled(r3.view_camera_zoom, to / max(now, 1e-3)))
            return {"FINISHED"}
        f = {"NEAR": WHEEL, "FAR": 1 / WHEEL}.get(k) or math.exp((event.mouse_y - event.mouse_prev_y) * .004 if k == "ZOOM" else (event.mouse_prev_x - event.mouse_x) / 125)
        zoom_at(context, event.mouse_region_x, event.mouse_region_y, scaled(r3.view_camera_zoom, f))
        return {"FINISHED"}


    def libre(self, context, event):
        """Dans une vue 3D sans cadre : les mêmes gestes"""
        k, r3 = self.action, context.region_data
        if k == "PAN":
            return bpy.ops.view3d.move("INVOKE_DEFAULT") and {"FINISHED"}
        if k in {"FIT", "FIT100", "FULL"}:
            bpy.ops.nemo_kit.viewer(do="zoom", value="100" if k == "FULL" else "FIT")
        else:
            f = {"NEAR": WHEEL, "IN": 1.5, "FAR": 1 / WHEEL, "OUT": 1 / 1.5}.get(k) or math.exp((event.mouse_y - event.mouse_prev_y) * .004 if k == "ZOOM" else (event.mouse_prev_x - event.mouse_x) / 125)
            r3.view_distance /= f
        context.area.tag_redraw()
        return {"FINISHED"}


classes = AK_OT_tl_scroll, AK_OT_comp_nav


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
