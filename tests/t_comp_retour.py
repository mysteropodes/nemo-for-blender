"""Une compo posée, retouchée dans la sienne, puis retour par le sélecteur de scène de Blender : la copie est à jour sans autre geste, et encore après avoir rouvert le projet"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import comp_layer as CL
def cree():
    with vue():
        bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); S().name = "Logo"; bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.context.object.name = "Carré"
        bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); S().name = "Hôte"; bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); bpy.ops.nemo_kit.comp("EXEC_DEFAULT", True, do="PLACE", name="Logo")
def va(n): return lambda: setattr(W(), "scene", bpy.data.scenes[n])
def bouge(x): return lambda: setattr(bpy.data.objects["Carré"].location, "x", x)
def copie(): return next((round(o.location.x, 3) for o in S().objects if CL.OF in o and o[CL.OF] and o.name.startswith("Carré")), None)
def sauve(): p = OUT + "/retour.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); bpy.ops.wm.open_mainfile(filepath=p, load_ui=True)
att = [rien] * 6
Q = [cree, *att, lambda: ok("la compo est posée, sa copie est là", S().name == "Hôte" and copie() == 0, (S().name, copie()))]
for q, x in (("au retour", 2), ("une deuxième fois", -1)): Q += [va("Logo"), *att, bouge(x), *att, va("Hôte"), *att, lambda q=q, x=x: ok("la copie est à jour, " + q, copie() == x and not CL.owed(S()), copie())]
Q += [sauve, *att, *att, va("Logo"), *att, bouge(3), *att, va("Hôte"), *att, lambda: ok("et dans le projet rouvert", copie() == 3 and not CL.owed(S()), copie())]
lance(Q, .12)
