"""Les réglages de couleur de Blender (AgX, exposition, contraste, courbes…), mis dans une table que lit le moteur : l'image se mélange en lumière linéaire, puis passe une fois par la table.
Blender la calcule lui-même : une image qui contient toutes les couleurs, enregistrée avec ces réglages."""
import os
import tempfile
import numpy as np
import bpy

COTE = 64                                               # couleurs par côté ; comme dans fine.wgsl
NOIR, TOUT = 2.0 ** -10, 18                             # la table va de 0 à 256, en doublant à chaque pas


def simple(s):
    """Les couleurs d'une compo du kit, que le moteur connaît sans table"""
    v = s.view_settings
    return v.view_transform == "Standard" and v.look in {"None", ""} and not v.exposure and v.gamma == 1 and not v.use_curve_mapping and not getattr(v, "use_white_balance", False)


def table(s):
    """→ (COTE, COTE × COTE, 4) : le rouge en x, le vert en y, le bleu de carré en carré. s : une scène à nous, dont le format d'image change"""
    n = COTE
    t = np.maximum(2.0 ** (np.arange(n) / (n - 1) * TOUT - 10) - NOIR, 0).astype(np.float32)
    p = np.ones((n, n * n, 4), np.float32)
    p[:, :, 0], p[:, :, 1], p[:, :, 2] = np.tile(t, n), t[:, None], np.repeat(t, n)
    i = bpy.data.images.new("NK vue", n * n, n, float_buffer=True)
    f, chemin = s.render.image_settings, None
    try:
        i.pixels.foreach_set(p.ravel())
        f.media_type, f.file_format, f.color_mode, f.color_depth = "IMAGE", "PNG", "RGB", "16"
        s.render.dither_intensity = 0
        d, chemin = tempfile.mkstemp(suffix=".png")
        os.close(d)
        i.save_render(chemin, scene=s)
        lue = bpy.data.images.load(chemin)
        try:
            lue.colorspace_settings.name = "Non-Color"
            q = np.empty(n * n * n * lue.channels, np.float32)
            lue.pixels.foreach_get(q)
        finally:
            bpy.data.images.remove(lue)
    finally:
        bpy.data.images.remove(i)
        if chemin:
            os.remove(chemin)
    p[..., :3] = q.reshape(n, n * n, -1)[..., :3]
    return np.rint(np.clip(p, 0, 1) * 255).astype(np.uint8)
