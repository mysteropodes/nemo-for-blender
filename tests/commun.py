import bpy, os, sys
OUT = os.environ["AK_OUT"]
sc = bpy.context.scene
def compo(w=480, h=270, color=(0, 0, 0), mode="2D"):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=w, height=h, fps=25, seconds=2, color=color, mode=mode)
    sc.eevee.taa_render_samples = 8
def rendu(nom, frame=1):
    sc.frame_set(frame)
    im = sc.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"
    sc.render.filepath = os.path.join(OUT, nom + ".png"); bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(sc.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = list(i.pixels); w = i.size[0]
    return lambda x, y: tuple(round(v * 255) for v in p[(y * w + x) * 4:(y * w + x) * 4 + 4])
def ok(nom, cond, info=""):
    print("RESULTAT", "ok " if cond else "ECHEC", nom, info, flush=True)
def mac_loue():
    """Un Mac virtuel (GitHub) : trois cœurs et une carte graphique partagés. La vitesse n'y dit rien, elle se mesure sur un vrai Mac"""
    import subprocess; return sys.platform == "darwin" and subprocess.run(["sysctl", "-n", "hw.model"], capture_output=True, text=True).stdout.startswith("VirtualMac")
def vite(nom, cond, info=""):
    """Une mesure de temps : sans carte graphique (machines de GitHub), un dépassement ne dit rien du kit. Il se compte à part"""
    import gpu
    try: lent = any(m in gpu.platform.renderer_get().lower() for m in ("llvmpipe", "softpipe", "lavapipe", "swiftshader", "basic render"))
    except Exception: lent = bool(os.environ.get("CI"))
    if not cond and lent: print("A PART", nom, "| trop lent ici, sans carte graphique :", info, flush=True)
    elif not cond and mac_loue(): print("A PART", nom, "| trop lent sur ce Mac virtuel, à mesurer sur un vrai :", info, flush=True)
    else: ok(nom, cond, info)
def proche(a, b, t=3): return all(abs(x - y) <= t for x, y in zip(a, b))
