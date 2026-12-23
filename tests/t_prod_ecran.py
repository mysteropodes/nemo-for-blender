"""À l'écran : interrupteur de flou, liste des préréglages, file de rendu qui avance toute seule, rendu lancé par un script d'After"""
import os, sys, shutil, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import panes, units, skin, renders, scripts
D = os.environ["S"] + "/out/prod_file"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
def pose():
    with vue():
        for n, y in (("Haut", 1.5), ("Bas", -1.5)):
            bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); o = bpy.context.object; o.name = n; o.scale = (.2, .2, 1); o.location = (-5, y, 0); o.keyframe_insert("location", frame=0); o.location.x = 5; o.keyframe_insert("location", frame=12)
        S().frame_end = 12; S().frame_set(6); S().render.resolution_percentage = 25; units.T().pick(bpy.context, [o])
def flou():
    r = G("DOPESHEET_EDITOR" if any(a.type == "DOPESHEET_EDITOR" for a in W().screen.areas) else "NLA_EDITOR", "CHANNELS"); return None
def clic_flou():
    a = next(a for a in W().screen.areas if any(r.type == "CHANNELS" and r.height > 40 for r in a.regions)); r = next(r for r in a.regions if r.type == "CHANNELS"); c = skin.cols(r)
    with bpy.context.temp_override(window=W(), area=a, region=r): rows, *_ = skin.T().rows(bpy.context, r)
    y0, y1 = next((y0, y1) for _i, o, y0, y1 in rows if o.name == "Haut"); return clic(r.x + c["blur"], r.y + (y0 + y1) / 2)
def montre(): w = bpy.context.window_manager; w.ak_fx_search = "préréglage"; panes.show(bpy.context, "Propriétés", "R")
def file():
    for k, q in (("a", "MP4"), ("b", "PRORES")): renders.add(S(), f"{D}/{k}", q)
    panes.show(bpy.context, "Rendu", "R")
def go():
    with vue(): bpy.ops.nemo_kit.queue(do="RUN")
def fini(): ok("deux rendus l'un après l'autre", sorted(os.listdir(D)) == ["a.mp4", "b.mov"] and [q.state for q in S().ak_rendus] == ["DONE", "DONE"], (sorted(os.listdir(D)), [q.state for q in S().ak_rendus])); ok("réglages d'affichage remis", bpy.context.preferences.view.render_display_type != "NONE" and not renders._now)
def script():
    p = D + "/../rq.jsx"; open(p, "w").write('var c = app.project.activeItem; var r = app.project.renderQueue.items.add(c); r.outputModule(1).file = new File("%s/c.mov"); app.project.renderQueue.render();' % D); scripts.keep("scripts_autorisations.json", {**scripts.store("scripts_autorisations.json", {})[1], p: ["write"], os.path.normpath(p): ["write"]}); scripts.launch(os.path.normpath(p))
Q = [pose, rien, rien, clic_flou, rien, rien, lambda: ok("un clic allume le flou du calque et de la compo", O("Haut").ak_flou and not O("Bas").ak_flou and S().render.use_motion_blur, (O("Haut").ak_flou, O("Bas").ak_flou)), montre, rien, rien, shot("pre"), file, rien, rien, shot("file"), go, quand(lambda: all(q.state not in ("WAIT", "RUN") for q in S().ak_rendus) and not bpy.app.is_job_running("RENDER"), 5, 1500), fini, shot("fini"), script, quand(lambda: os.path.exists(D + "/c.mov") and not bpy.app.is_job_running("RENDER"), 10, 1500), lambda: ok("rendu lancé par un script", os.path.exists(D + "/c.mov"), os.listdir(D)), shot("script")]
deroule(Q)
