"""Travailler à plusieurs avec une scène 3D posée dans une compo : elle arrive avec le projet, une compo neuve la retrouve, et les calques autour se partagent. Deux Blender"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from a_deux import *
import porte
from bl_ext.user_default.nemo_kit import comp, decor, decor_marques as DM
def pilotes(c):
    k = DM.du(c); return sum(len(x.animation_data.drivers) for x in (k, c.camera, c.camera.data, c.world, c.world.node_tree, *k.instance_collection.objects) if x is not None and x.animation_data)
def plateaux(): return [q.name for q in bpy.data.scenes if q.name.startswith("Plateau")]
def formes(c): return sorted(E.nom(o) for o in DM.du(c).instance_collection.objects if o.type == "MESH")
def vu(c): return sorted(o.name for o in DM.du(c).instance_collection.objects if o.type == "MESH"), pilotes(c), c.camera is not None and "ak_camera" in c.camera
if HOTE:
    p = bpy.data.scenes.new("Plateau"); p.world = bpy.data.worlds.new("Air"); m = bpy.data.objects.new("Poteau", bpy.data.meshes.new("Poteau")); m.data.from_pydata([(0, 0, 0), (1, 0, 0), (0, 0, 2)], [], [(0, 1, 2)]); p.collection.objects.link(m)
    p.camera = bpy.data.objects.new("Oeil", bpy.data.cameras.new("Oeil")); p.collection.objects.link(p.camera); p.camera.location.y = -8; p.camera.rotation_euler.x = 1.57
    s = bpy.data.scenes.new("Compo"); comp.setup(s, 1280, 720, 25, 2, (0, 0, 0), "2D"); bpy.context.window.scene = s; A.add_layer(kind="RECT"); decor.poser(s, p); avant = vu(s)
    tourne(.1); ses = PS.partage("Ana", box=False); dit("vu", repr(vu(s))); dit("code", ses.codes["modifier"]); lu("b1"); tourne(1)
    ok("la scène 3D ne se suit pas comme un calque", E.PART not in DM.du(s)); ok("la forme de l'invité arrive", any("Ellipse" in o.name for o in s.objects)); ok("la scène 3D reste", DM.du(s) is not None and vu(s) == avant, vu(s))
    t = bpy.data.scenes.new("Autre"); comp.setup(t, 640, 360, 25, 2, (0, 0, 0), "2D"); decor.poser(t, p); bpy.ops.ed.undo_push(message="compo"); tourne(2.5); dit("a2", repr(vu(t))); lu("b2")
    # une autre scène 3D, retouchée, qui porte presque le même nom : c'est elle qui doit arriver
    q = p.copy(); q.name = "Plateau.001"; r = bpy.data.objects.new("Statue", m.data.copy()); q.collection.objects.link(r); w = bpy.data.scenes.new("Tierce"); comp.setup(w, 640, 360, 25, 2, (0, 0, 0), "2D"); decor.poser(w, q); bpy.ops.ed.undo_push(message="copie"); tourne(2.5); dit("a3", repr(formes(w))); lu("b3")
    ok("ses scènes n'ont pas bougé", plateaux() == ["Plateau", "Plateau.001"], [q.name for q in decor.scenes()])
else:
    a = lu("vu"); ses = entre("Ben", lu("code")); s = bpy.context.scene; ok("la compo montre sa scène 3D, pilotes compris", repr(vu(s)) == a, (a, vu(s)))
    ok("la scène 3D est là", s.get(DM.MARQUE) == bpy.data.scenes.get("Plateau")); A.add_layer(kind="ELLIPSE"); tourne(1.5); dit("b1")
    a = lu("a2"); tourne(1.5); t = bpy.data.scenes.get("Autre"); ok("la compo neuve arrive avec sa scène 3D", t is not None and repr(vu(t)) == a, (a, t and vu(t)))
    ok("c'est celle d'ici, sans double", t.get(DM.MARQUE) == bpy.data.scenes["Plateau"] and plateaux() == ["Plateau"] and sum(o.name.startswith("Poteau") for o in bpy.data.objects) == 1, [q.name for q in bpy.data.scenes]); dit("b2")
    a = lu("a3"); tourne(1.5); t = bpy.data.scenes.get("Tierce"); ok("une copie retouchée de la scène 3D arrive avec sa compo", t is not None and "Statue" in a and repr(formes(t)) == a, (a, t and vu(t))); dit("b3")
fini()
