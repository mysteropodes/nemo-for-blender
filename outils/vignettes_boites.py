"""Les images des modèles de l'effet Boîte, posés par le kit lui-même sur un petit texte.
Dans Blender : [AK_SEUL=bulle,ruban] Blender -b --python outils/vignettes_boites.py → nemo_kit/icons/boites/00.webp…"""
import os
import bpy
from bl_ext.user_default.nemo_kit import boite_ui, comp, fx
from bl_ext.user_default.nemo_kit.boite_modeles import MODELS
ici = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nemo_kit", "icons", "boites"); os.makedirs(ici, exist_ok=True)
SEUL = [k for k in os.environ.get("AK_SEUL", "").split(",") if k]
TEXTE = {1: ("motion\ndesign", .7), 2: ("motion\n2D 3D", .68), 3: ("Nemo", .9)}          # des mots qui se lisent pareil en français et en anglais
LONG = {"soustitre": "motion\ndesign", "surligneur": "motion\ndesign", "souligne": "motion\ndesign"}
PETIT = {"nuage", "ruban", "eclat", "pinceau", "ticket"}
C = bpy.context
bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=2, comp_name="B", color=(.075, .08, .11)); S = C.scene
r = S.render; r.resolution_x = r.resolution_y = 288; r.resolution_percentage = 50; comp.place_camera(S, "2D"); S.eevee.taa_render_samples = 32
im = r.image_settings; im.file_format = "WEBP"; im.quality = 90; im.color_mode = "RGB"
bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object
i = fx.add(C, o, "boite")
for n, (key, (name, V)) in enumerate(MODELS.items()):
    if SEUL and key not in SEUL: continue
    o.data.body, o.data.size = TEXTE.get(V.get("par"), ("Nemo", .76))
    o.data.body = LONG.get(key, o.data.body)
    if key in PETIT: o.data.size = .66
    for k in ("par", "modele"): o.pop(f"fx{i}_{k}", None)
    boite_ui.model(o, i, key); C.view_layer.update()
    r.filepath = f"{ici}/{n:02}.webp"; bpy.ops.render.render(write_still=True); print("FAIT", n, key, os.path.getsize(r.filepath))
