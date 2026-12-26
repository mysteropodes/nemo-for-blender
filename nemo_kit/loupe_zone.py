"""La loupe encadre une zone et la vue s'en remplit, comme dans After. Avec Alt, le zoom continu suit la main"""
import bpy
from .gfx import Pen
from .style import ACCENT, ACCENT_HI, rgb
from .units import T
from .vue_prise import libre, on_plane, scaled, stick

LEAST = 6                                               # pixels : en dessous, un glissé raté n'est pas une zone
_zone = {}                                              # la zone en cours : {"region": son adresse, "box": (x0, y0, x1, y1)}
_handles = []


def show(context, x0, y0, x1, y1):
    _zone.update(region=context.region.as_pointer(), box=(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))


def drop():
    """Retire la zone ; rend ses bords"""
    box = _zone.get("box")
    _zone.clear()
    return box


def grow(size, box):
    """De combien agrandir pour que la zone tienne entière dans la vue"""
    w, h = box[2] - box[0], box[3] - box[1]
    return min(size[0] / w, size[1] / h) if min(w, h) >= LEAST else None


def go(context, box):
    """La vue se remplit de la zone. Rend faux si elle est trop petite"""
    r, r3 = context.region, context.region_data
    x0, y0, x1, y1 = libre(context.area)
    k = grow((x1 - x0, y1 - y0), box)
    if k is None:
        return False
    r3.update()
    p = on_plane(context, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    r3.view_camera_zoom = scaled(r3.view_camera_zoom, k)
    stick(r, r3, p, (x0 + x1) / 2, (y0 + y1) / 2)
    return True


def _draw():
    if _zone and bpy.context.region.as_pointer() == _zone["region"]:
        p = Pen()
        p.rect(*_zone["box"], rgb(ACCENT, .14), 1, rgb(ACCENT_HI, .95), max(1.5, T().px(1.5)))
        p.flush()


def register():
    if not bpy.app.background:
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL"))


def unregister():
    _zone.clear()
    while _handles:
        bpy.types.SpaceView3D.draw_handler_remove(_handles.pop(), "WINDOW")
