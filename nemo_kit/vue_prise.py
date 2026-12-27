"""Tenir un point de la compo sous la souris : pour zoomer dessus et pour tirer la vue, droite, tournée ou en miroir"""
import math
import bpy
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


def grandeur(r, r3):
    """Une vue 3D libre, sans cadre : pixels de l'écran pour une unité, au point autour duquel on tourne"""
    r3.update()
    o = r3.view_location
    a, b = (location_3d_to_region_2d(r, r3, q) for q in (o, o + r3.view_rotation @ Vector((1, 0, 0))))
    return (b - a).length if a and b else 0.0


def adapte(a, r, r3, w, h):
    """Vue 3D libre : le milieu de la compo au milieu, de la même taille que vue de face et entière. w, h : la compo, en unités"""
    x0, y0, x1, y1 = libre(a)
    r3.view_location = (0, 0, 0)
    n = grandeur(r, r3)
    if n:
        r3.view_distance *= n / (min((x1 - x0) / w, (y1 - y0) / h) * .95)


def libre(a):
    """Ce qu'on voit vraiment de la vue, en pixels de sa région : (x0, y0, x1, y1). Avec le chevauchement des volets (Préférences › Système), qui est allumé d'origine, les barres passent par-dessus l'image"""
    r = next(r for r in a.regions if r.type == "WINDOW")
    x0, y0, x1, y1 = 0, 0, r.width, r.height
    for q in a.regions:
        if q.type == "WINDOW" or q.width <= 1 or q.height <= 1:
            continue
        x, y, k = q.x - r.x, q.y - r.y, q.alignment
        if k == "LEFT" and q.height > 60 and x < r.width / 2:
            x0 = max(x0, x + q.width)
        elif k == "RIGHT" and x > r.width / 2:
            x1 = min(x1, x)
        elif k == "TOP" and y > r.height / 2:
            y1 = min(y1, y)
        elif k == "BOTTOM" and y < r.height / 2:
            y0 = max(y0, y + q.height)
    return (x0, y0, x1, y1) if x1 - x0 > 40 and y1 - y0 > 40 else (0, 0, r.width, r.height)


def milieu(a, r, r3):
    """Amène le milieu de la compo au milieu de ce qu'on voit"""
    x0, y0, x1, y1 = libre(a)
    r3.view_camera_offset = (0, 0)
    if (x0, y0, x1, y1) != (0, 0, r.width, r.height):
        r3.update()
        stick(r, r3, plane(r, r3, r.width / 2, r.height / 2), (x0 + x1) / 2, (y0 + y1) / 2)


def cadre(context):
    """Toute la compo, aussi grande que possible dans ce qu'on voit de la vue"""
    a, r, r3, q = context.area, context.region, context.region_data, context.scene.render
    bpy.ops.view3d.view_center_camera()                 # Blender compte toute la région, barres comprises
    x0, y0, x1, y1 = libre(a)
    w, h = q.resolution_x * q.pixel_aspect_x, q.resolution_y * q.pixel_aspect_y
    r3.view_camera_zoom = scaled(r3.view_camera_zoom, min((x1 - x0) / w, (y1 - y0) / h) / min(r.width / w, r.height / h))
    milieu(a, r, r3)


def zoom_at(context, x, y, z):
    """Change le zoom en gardant le même point sous la souris"""
    r, r3 = context.region, context.region_data
    r3.update()
    p = plane(r, r3, x, y)
    r3.view_camera_zoom = max(ZOOM[0], min(ZOOM[1], z))
    stick(r, r3, p, x, y)
