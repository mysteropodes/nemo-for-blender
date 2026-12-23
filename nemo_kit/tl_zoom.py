"""Le zoom dans le temps, comme dans After : au clavier autour de la tête de lecture, à la molette sous la souris, et d'une touche entre l'image et toute la compo"""
import bpy
from .units import T

NEAR = 16                                               # au plus près : une image fait ce nombre de pixels d'interface
PAD = 28                                                # marge de chaque côté quand toute la compo se voit


def window(area):
    return next(r for r in area.regions if r.type == "WINDOW")


def span(r):
    """Première et dernière image que montre la zone, à virgule"""
    return r.view2d.region_to_view(0, 0)[0], r.view2d.region_to_view(r.width, 0)[0]


def limits(context, r):
    """Le moins et le plus d'images que la zone peut montrer : au plus près, et toute la compo"""
    t, s = T(), context.scene
    return r.width / t.px(NEAR), (s.frame_end + 1 - s.frame_start) * r.width / max(1, r.width - 2 * t.px(PAD))


def show(context, area, want, frame, x):
    """La timeline montre « want » images, « frame » sous le pixel x"""
    r = window(area)
    with context.temp_override(area=area, region=r):
        for _ in range(8):                              # Blender n'applique qu'une partie du zoom demandé : on recommence jusqu'à y être
            a, b = span(r)
            if abs(b - a - want) < want * .005:
                break
            bpy.ops.view2d.zoom("EXEC_REGION_WIN", deltax=(b - a - want) / 2)
        a, b = span(r)
        bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=round((frame - x * (b - a) / r.width - a) * r.width / (b - a)))
    area.tag_redraw()


def whole(context, area):
    r = window(area)
    show(context, area, limits(context, r)[1], context.scene.frame_start, T().px(PAD))


def by(context, area, k, x=None):
    """k fois plus d'images à l'écran. x : le pixel qui ne bouge pas ; sans lui, la tête de lecture, ramenée au milieu si elle était dehors"""
    r, f = window(area), context.scene.frame_current
    (a, b), (near, far) = span(r), limits(context, r)
    want = min(max((b - a) * k, near), max(far, b - a) if k < 1 else far)
    if want >= far * .999 and k > 1:
        return whole(context, area)
    if x is None:
        x = (f + .5 - a) * r.width / (b - a)
        return show(context, area, want, f + .5, x if 0 <= x <= r.width else r.width / 2)
    show(context, area, want, a + x * (b - a) / r.width, x)


class AK_OT_tl_whole(bpy.types.Operator):
    "Passer de toute la composition à un zoom sur l'image, et retour"
    bl_idname = "nemo_kit.tl_whole"
    bl_label = "Zoom image ou composition entière"

    @classmethod
    def poll(cls, context):
        return bool(T()) and T().is_open(context)

    def execute(self, context):
        r = window(context.area)
        a, b = span(r)
        near, far = limits(context, r)
        if b - a < far * .98:
            whole(context, context.area)
        else:
            show(context, context.area, near, context.scene.frame_current + .5, r.width / 2)
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_tl_whole)


def unregister():
    bpy.utils.unregister_class(AK_OT_tl_whole)
