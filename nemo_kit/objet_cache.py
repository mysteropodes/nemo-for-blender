"""L'objet caché d'un calque : un maillage hors de la scène, que ses nœuds lisent"""
import bpy


def holder(o, key, tag):
    """L'objet rangé sous cette clé ; un calque dupliqué reçoit le sien"""
    h = o.get(key)
    if h is not None and h.get("ak_de") != o.name:
        other = bpy.data.objects.get(h.get("ak_de", ""))
        if other is not None and other is not o and other.get(key) == h:
            h = None
        else:
            h["ak_de"] = o.name
    if h is None:
        h = bpy.data.objects.new(tag + o.name, bpy.data.meshes.new(tag + o.name))
        h["ak_de"], h["ak_interne"] = o.name, 1
        o[key] = h
    return h
