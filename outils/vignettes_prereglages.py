"""Fabrique les vignettes animées des préréglages livrés : chacun posé par le kit sur la même étoile, ou sur un mot.
Dans Blender : Blender -b --python outils/vignettes_prereglages.py → nemo_kit/icons/prereglages/*.webp et prereglages.json
AK_SEUL=@T/ZOOM,@T/SPIN : seulement ceux-là, les autres gardent leur vignette"""
import json, math, os, sys
import bpy
from bl_ext.user_default.nemo_kit import comp, presets, presets_film, presets_rayon as R, reperes
ici = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nemo_kit", "icons"); os.makedirs(ici + "/prereglages", exist_ok=True)
C, ops, rest, poids = bpy.context, bpy.ops.nemo_kit, {}, 0
SEUL = [k for k in os.environ.get("AK_SEUL", "").split(",") if k]
COUL = {"@0": (1, .23, .12), "@1": (.98, .62, .12), "@2": (.16, .52, 1), "@T": (1, .8, .45)}
for g, (name, D) in R.ours().items():
    for key in D:
        if SEUL and key not in SEUL: continue
        ops.comp_new(preset="16_9", fps=25, seconds=4, comp_name=key, color=(.0065, .0075, .0145)); S = C.scene; S.render.resolution_x, S.render.resolution_y = 960, 540; comp.place_camera(S, "2D")
        if g == R.TEXT:
            ops.add_layer(kind="TEXT", color=COUL[g]); o = C.object; o.data.body = "Nemo"; o.data.size = 2.4
            if key == "@T/WEIGHT":                      # une police qui a plusieurs graisses, prête avant de poser la vague
                import time
                from bl_ext.user_default.nemo_kit import axes_ui
                bpy.context.preferences.system.use_online_access = True; ops.google_font(police="Montserrat", forme="Regular"); axes_ui.demande(o, "wght")
                while axes_ui.S and axes_ui._attend() is not None: time.sleep(.1)
        else:
            ops.add_layer(kind="ELLIPSE", color=COUL[g]); o = C.object; sp = o.data.splines[0]; sp.bezier_points.add(6)
            for n, p in enumerate(sp.bezier_points):
                r, a = (1.35 if n % 2 == 0 else .62), math.pi / 2 + n * math.pi / 5; p.handle_left_type = p.handle_right_type = "VECTOR"; p.co = (r * math.cos(a), r * math.sin(a), 0); p.radius = 0
        S.frame_set(0); reperes.T().pick(C, [o]); ops.preset_apply(name=key); C.view_layer.update()
        K = [k.co.x for fc in reperes.T().curves_of(o) for k in fc.keyframe_points]
        b = max(max(K, default=0) * 1.12, 12) if K else {"Tourner": 200 * 72 / 360 / 1.0}.get(name, 50)
        sheet, still = presets_film.shoot(S, 0, b); f = f"{ici}/prereglages/{key[1:].replace('/', '_')}.webp"
        i = bpy.data.images.new("p", 640, 270); i.pixels.foreach_set(sheet.ravel()); i.file_format = "WEBP"; i.save(filepath=f, quality=78); poids += os.path.getsize(f)
        rest[key] = 0 if g == "@1" else 11 if g in {"@0", "@T"} else still; print("FAIT", key, D[key], still)
if SEUL:
    with open(ici + "/prereglages.json", encoding="utf-8") as f: rest = {**json.load(f), **rest}
with open(ici + "/prereglages.json", "w", encoding="utf-8") as f: json.dump(rest, f)
print("FAIT", len(rest), poids // 1024, "ko")
