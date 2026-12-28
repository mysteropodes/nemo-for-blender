"""Images de référence du kit : blender -b banc.blend --python reference.py -- <dossier> <échantillons> <scène,scène> <images> [suffixe]"""
import importlib, json, os, sys, time
import bpy
D, ECH, S, I, *SUF = sys.argv[sys.argv.index("--") + 1:]
KIT = next(k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "nemo_kit")
avant = importlib.import_module(f"{KIT}.viewer").before_render
fusion = importlib.import_module(f"{KIT}.fusion")
vu = []
bpy.app.handlers.render_pre.append(lambda s, *_a: vu.append(len([q for q in bpy.data.scenes if q.name.startswith(fusion.TEMP)])))
os.makedirs(D, exist_ok=True)
for n in S.split(","):
    s = bpy.data.scenes[n]
    bpy.context.window_manager.windows[0].scene = s
    s.eevee.use_shadows, s.eevee.taa_render_samples = "ak_decor" in s, int(ECH)          # une scène 3D garde ses ombres
    im = s.render.image_settings
    im.media_type, im.file_format, im.color_mode, im.color_depth = "IMAGE", "PNG", "RGB", "8"
    for i in map(int, I.split(",")):
        s.frame_set(i)
        avant(s)
        s.render.filepath = os.path.join(D, f"{n}_{i}{SUF[0] if SUF else ''}.png")
        vu.clear()
        t = time.perf_counter()
        bpy.ops.render.render(write_still=True, scene=n)
        print("REF " + json.dumps({"scene": n, "image": i, "secondes": round(time.perf_counter() - t, 1), "tranches": max(vu, default=0), "echantillons": int(ECH), "tramage": s.render.dither_intensity, "filtre": round(s.render.filter_size, 3)}), flush=True)
