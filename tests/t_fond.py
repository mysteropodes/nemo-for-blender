"""Fond gris foncé des nouvelles compos ; les compos existantes, la couleur choisie et les projets enregistrés ne changent pas"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import comp, depart
C, A = bpy.context, bpy.ops.nemo_kit
G = tuple(comp.GREY); eq = lambda a, b: max(abs(x - y) for x, y in zip(a, b)) < 1e-5; fond = lambda: comp.get_background(C.scene)
A.comp_new(preset="16_9", fps=25, seconds=1, comp_name="Neuve"); s = C.scene; ok("nouvelle compo : gris fonce", eq(fond(), G), fond())
s.render.resolution_percentage = 10; s.render.filepath = os.path.join(OUT, "fond.png"); s.render.image_settings.file_format = "PNG"; bpy.ops.render.render(write_still=True, scene=s.name); i = bpy.data.images.load(s.render.filepath); i.colorspace_settings.name = "Non-Color"; v = [round(x * 255) for x in i.pixels[:3]]; ok("a l'ecran et au rendu : 42, 42, 42", all(abs(x - 42) <= 1 for x in v), v)
comp.set_background(s, (0, 0, 0)); A.comp_settings(preset="CUSTOM", width=320, height=180, fps=25, seconds=1); ok("changer la taille garde le fond noir choisi", eq(fond(), (0, 0, 0)), fond())
A.comp_settings(preset="CUSTOM", width=320, height=180, fps=25, seconds=1, color=(1, 0, 0)); ok("couleur choisie", eq(fond(), (1, 0, 0)))
comp.set_background(s, (0, 0, 0)); depart._fresh(); ok("projet neuf, compo vide et noire : gris", eq(fond(), G)); comp.set_background(s, (0, 0, 0)); A.add_layer(kind="RECT", color=(1, 0, 0)); depart._fresh(); ok("compo avec des calques : reste noire", eq(fond(), (0, 0, 0)))
bpy.data.objects.remove(C.object); p = os.path.join(OUT, "noir.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); ok("projet enregistre : son noir reste", eq(comp.get_background(bpy.context.scene), (0, 0, 0)))
