"""Tenir un point de la compo sous la souris : pour zoomer dessus et pour tirer la vue, droite, tournée ou en miroir"""
import math
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector

ZOOM = -30, 600                                         # les bornes de Blender


def scaled(z, k):
    """Le zoom de caméra qui montre la compo k fois plus grande que le zoom z"""
    return max(ZOOM[0], min(ZOOM[1], (math.sqrt((z / 50 + math.sqrt(2)) ** 2 * k) - math.sqrt(2)) * 50))


def plane(r, r3, x, y, z=0.0):
    """Point du plan de la compo sous ce pixel de la zone"""
    a, d = region_2d_to_origin_3d(r, r3, (x, y)), region_2d_to_vector_3d(r, r3, (x, y))
    return a + d * ((z - a.z) / d.z) if abs(d.z) > 1e-6 else a


def on_plane(context, x, y, z=0.0):
    """Point de la compo sous la souris"""
    return plane(context.region, context.region_data, x, y, z)


def stick(r, r3, p, x, y):
    """Glisse la vue pour amener le point p sous ce pixel"""
    for _ in range(2):
        r3.update()
        a = location_3d_to_region_2d(r, r3, p)
        ox, oy = r3.view_camera_offset
        i, j, D = -.01 if ox > 0 else .01, -.01 if oy > 0 else .01, []      # vers le milieu : Blender borne le décalage à 1
        for d in ((i, 0), (0, j)):                      # vue tournée : chaque décalage bouge en x et en y
            r3.view_camera_offset = (ox + d[0], oy + d[1])
            r3.update()
            b = location_3d_to_region_2d(r, r3, p)
            D.append((b - a) / sum(d) if a is not None and b is not None else Vector((0, 0)))
        (e, g), (h, i) = D
        det = e * i - g * h
        if a is None or abs(det) < 1e-6:
            r3.view_camera_offset = (ox, oy)
            break
        r3.view_camera_offset = (ox + ((x - a.x) * i - (y - a.y) * h) / det, oy + ((y - a.y) * e - (x - a.x) * g) / det)
    r3.update()


def zoom_at(context, x, y, z):
    """Change le zoom en gardant le même point sous la souris"""
    r, r3 = context.region, context.region_data
    r3.update()
    p = plane(r, r3, x, y)
    r3.view_camera_zoom = max(ZOOM[0], min(ZOOM[1], z))
    stick(r, r3, p, x, y)
