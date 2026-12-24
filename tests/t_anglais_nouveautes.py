"""Les nouveautés dans un Blender en anglais : mêmes images qu'en français, et un fichier fait dans une langue reste juste dans l'autre."""
import os, sys, bpy; sys.path.insert(0, os.environ["R"] + "/tests")
import numpy as np
NOM = "bl_ext.user_default.nemo_kit"
from commun import *
def image(n): rendu(n); i = bpy.data.images.load(OUT + "/" + n + ".png", check_existing=False); a = np.empty(i.size[0] * i.size[1] * 4, np.float32); i.pixels.foreach_get(a); return a.reshape(i.size[1], i.size[0], 4)[..., :3]
def ecart(a, b): return round(float((np.abs(a - b).max(2) > .1).mean()) * 100, 3)
def monde():
    import importlib
    fx, lettres = (importlib.import_module(NOM + "." + m) for m in ("fx", "lettres")); C, NK = bpy.context, bpy.ops.nemo_kit
    compo(480, 270); P = lambda i, k, c, v: fx.set_param(o, i, next(q for q in fx.FX[k][3] if q[0] == c), v)
    NK.add_layer(kind="RECT", color=(1, 1, 1)); o = C.object; o.location.x = -1.4; o.scale = (.4, .4, 1); fx.add(C, o, "forme"); i = fx.stack(o)[-1][0]; P(i, "forme", "branches", 7); P(i, "forme", "creux", 60); P(i, "forme", "rond", 40); fx.add(C, o, "degrade"); i = fx.stack(o)[-1][0]; P(i, "degrade", "n", 4); P(i, "degrade", "c4", (0, 1, 0, 1)); P(i, "degrade", "c2", (0, 0, 1, 1)); P(i, "degrade", "p2", 20)
    NK.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body = "Styles"; o.data.size = .7; o.location.x = 1; lettres.dress(o, (0, 1, 2), color=(1, .1, .1), size=160); lettres.dress(o, (4,), color=(.1, 1, .1), size=60); fx.rebuild(o); C.view_layer.update()
def langue(l):
    bpy.ops.preferences.addon_disable(module=NOM); [sys.modules.pop(k) for k in list(sys.modules) if k.startswith(NOM)]; bpy.context.preferences.view.language = l; bpy.ops.preferences.addon_enable(module=NOM); return sys.modules[NOM + ".langue"].EN
monde(); a = image("fr"); f = OUT + "/fr.blend"; bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
ok("Blender passe en anglais", langue("en_US")); monde(); b = image("en"); ok("mêmes images", ecart(a, b) < .05 and a.std() > .05, ecart(a, b)); g = OUT + "/en.blend"; bpy.ops.wm.save_as_mainfile(filepath=g, copy=True)
F = sys.modules[NOM + ".fx"]; ok("réglages traduits", [q[1] for q in F.FX["degrade"][3] if q[0] in ("n", "c3", "p2")] == ["Number of Colors", "Color 3", "Location 2"], [q[1] for q in F.FX["degrade"][3]][:9])
def refait(f):
    import importlib
    bpy.ops.wm.open_mainfile(filepath=f); sys.modules["commun"].sc = bpy.context.scene; fx = importlib.import_module(NOM + ".fx"); [fx.rebuild(o) for o in bpy.context.scene.objects if o.get("ak_calque") and o.type in {"FONT", "CURVE"}]; bpy.context.view_layer.update()
refait(f); ok("fichier français rouvert en anglais, effets refaits", ecart(a, image("fr_en")) < .05, ecart(a, image("fr_en")))
ok("retour au français", not langue("fr_FR")); refait(g); ok("fichier anglais rouvert en français, effets refaits", ecart(a, image("en_fr")) < .05, ecart(a, image("en_fr")))
print("FIN")
