"""Un Blender tout neuf : la scène de départ (cube, lumière, caméra dans « Collection ») devient une compo dont les calques d'effets touchent le fond ; un dossier fait à la main reste."""
import bpy, os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import reperes
C, A = bpy.context, bpy.ops.nemo_kit
def neuf(nom="Collection"):
    s = bpy.data.scenes.new("Neuve"); C.window.scene = s; [bpy.data.collections.remove(c) for c in list(bpy.data.collections) if c.name == "Collection"]
    c = bpy.data.collections.new(nom); s.collection.children.link(c); o = bpy.data.objects.new("Cube", bpy.data.meshes.new("Cube")); c.objects.link(o)
    C.view_layer.active_layer_collection = C.view_layer.layer_collection.children[0]; sys.modules["commun"].sc = s; return s, c, o
def regle(): A.comp_settings(preset="CUSTOM", width=480, height=270, fps=25, seconds=2, color=(.5, .5, .5), mode="2D")
s, c, o = neuf(); regle(); ok("le dossier de départ est rangé, le cube reste", not s.collection.children and o.name in s.collection.objects and "Collection" not in bpy.data.collections, [q.name for q in s.collection.children_recursive])
ok("l'espace 3D de Blender est reconnu, dans sa langue", reperes.space3d() is not None, [w.name for w in bpy.data.workspaces]); print("NOMS", bpy.app.translations.locale, reperes.usine("Layout", "WorkSpace"), reperes.usine("Collection", "Collection"), flush=True)
w = reperes.space3d(); n = w.name; w.name = "布" + "局"; ok("un projet né dans un Blender chinois : son espace 3D est reconnu", reperes.space3d() == w, w.name); w.name = n
ok("ces noms chinois sont ceux de Blender", bpy.app.translations.locale != "zh_HANS" or all(z in reperes.usine(m, t)[1:3] for (m, z), t in zip(reperes.CHINOIS.items(), ("WorkSpace", "Collection"))), [reperes.usine(m, "") for m in reperes.CHINOIS])
ok("les nouveaux calques vont à la racine", C.collection == s.collection, C.collection.name)
ok("la tête de lecture part de 0", s.frame_start == 0 and s.frame_current == 0, s.frame_current)
A.add_layer(kind="ADJUST"); A.fx_add(kind="degrade"); C.view_layer.update(); p = rendu("fond"); ok("un calque d'effets touche le fond", not proche(p(20, 135), p(460, 135), 40), (p(20, 135), p(460, 135)))
A.comp_new(comp_name="Autre", preset="CUSTOM", width=480, height=270, fps=25, seconds=2, mode="2D"); ok("nouvelle compo : à 0 aussi", C.scene.name.startswith("Autre") and C.scene.frame_current == 0, C.scene.frame_current)
s, c, o = neuf(reperes.usine("Collection", "Collection")[1]); regle(); ok("rangé aussi sous son nom dans la langue de Blender", not s.collection.children, [q.name for q in s.collection.children_recursive])
s, c, o = neuf(); s.frame_current = 40; regle(); ok("une tête déjà placée ne bouge pas", s.frame_current == 40, s.frame_current)
s, c, o = neuf(); c.color_tag = "COLOR_01"; regle(); ok("un dossier coloré à la main reste", c.name in s.collection.children)
s, c, o = neuf(); c.name = "Décor"; regle(); ok("un dossier nommé reste", c.name in s.collection.children and o.name in c.objects)
s, c, o = neuf(); s["ak_compo"] = True; regle(); ok("une compo déjà faite ne change pas", c.name in s.collection.children)
s, c, o = neuf(); t = bpy.data.scenes.new("Autre"); t.collection.children.link(c); regle(); ok("partagé avec une autre scène : il reste", c.name in s.collection.children)
tr = bpy.app.translations; mots = [tr.pgettext(q) for q in ("Preferences", "Add-ons", "System")]; dits = ("Pour revenir : Préférences › Add-ons › Nemo Kit › Apparence d'avant.", "Autoriser d'abord l'accès en ligne : Préférences › Système")
ok("le chemin des réglages porte les mots que Blender affiche", mots[0] in dits[0] and mots[1] in dits[0] and mots[0] in dits[1] and mots[2] in dits[1], (tr.locale, mots, dits))
print("FIN")
