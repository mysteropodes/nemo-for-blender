"""Annulations en rafale, avec des accords non enregistrés entre deux étapes"""
import os; os.environ["AK_Q"] = "vide"; exec(open(os.environ["AK_TESTS"] + "/t_comps.py").read())
from bl_ext.user_default.nemo_kit import comp_empreinte
from bl_ext.user_default.nemo_kit import comp_lien
import random, faulthandler; faulthandler.enable()
def film():
    A = vide(); lay("SOLID", "Fond", (.1, .1, .2), s=1); B = neuve("Logo", 1100, 700, 100)
    lay("RECT", "Carré", (1, .2, .2), -2.6, .6, .5); lay("ELLIPSE", "Rond", (.1, .5, 1), 2.4, .6, .5); lay("TEXT", "Mot", (1, .9, .2), 0, -2.2, 1.6); layers.sync_stack(B); va(A); C.view_layer.update()
def P(m): bpy.ops.ed.undo_push(message=m)
def coup():
    s = C.scene; U = cl.uses(s); a = random.choice(ACT); print("ACTE", a, len(U))
    if a == "pose": bpy.ops.nemo_kit.comp(do="PLACE", name="Logo") if len(U) < 4 else None; P("pose")
    elif a == "sel" : T.pick(C, [random.choice(U)]) if U else None; P("sel")
    elif a in ("bouge", "bougesans") and U:
        m = cl.every(cl.scan(s, random.choice(U))); m = random.choice(m); m.location.y += .1; m.update_tag(); a == "bouge" and P("bouge")
    elif a == "origine": D.objects["Rond"].location.x += .1; D.objects["Rond"].update_tag(); P("origine")
    elif a == "retire" and len(U) > 1: T.pick(C, [U[0]]); bpy.ops.nemo_kit.folder(do="DELETE"); P("retire")
    elif a == "couleur" and U: m = random.choice(cl.every(cl.scan(s, random.choice(U)))); m.active_material.diffuse_color = (random.random(),) * 3 + (1,); P("couleur")
    elif a == "defait": bpy.ops.ed.undo()
    elif a == "refait": bpy.ops.ed.redo() if bpy.ops.ed.redo.poll() else None
    C.view_layer.update()
    if random.random() < .85:
        veille()
        if cl.settle(C.scene): BAD.append(("encore", a))
        for x in D.objects:
            q = comp_lien.source(x)
            if q is not None and "location" not in comp_empreinte._alive(x) and abs(x.location.y - q.location.y) > 1e-4 and x.parent and cl.COMP in x.parent:
                BAD.append(("écart", a, x.name)); print("ECART", g, a, x.name, tuple(round(v, 4) for v in x.location), "origine", q.name, tuple(round(v, 4) for v in q.location), "vu", list(x.get(cl.SEEN) or ()), "empreintes", comp_empreinte.sign(q), comp_empreinte.sign(x, True), [(u.name, [round(v, 4) for m in cl.every(cl.scan(s, u)) if comp_lien.source(m) is q for v in m.location]) for u in cl.uses(s)], flush=True)
    for x in D.objects:
        n = len(x.data.materials) if x.data and hasattr(x.data, "materials") else 0
        if n != len(x.material_slots): print("DESACCORD", x.name, n, len(x.material_slots), flush=True)
BAD = []
ACT = os.environ.get("ACTES", "pose sel bouge bougesans origine retire couleur defait defait defait refait").split()
t = time.time(); g = int(os.environ.get("GRAINE", 1))
while time.time() - t < 25:
    random.seed(g); print("GRAINE", g, flush=True); film(); P("film"); bpy.ops.nemo_kit.comp(do="PLACE", name="Logo"); P("pose")
    for i in range(25):
        try: coup()
        except Exception as e:
            if "non-undo" in str(e) or "poll" in str(e): continue
            traceback.print_exc(); print("RESULTAT ECHEC coup", g, i); break
    g += 1
ok("rafales : ni plantage, ni écart, ni accord sans fin", not BAD, (g, "tirages", BAD[:3])); print("FIN")
