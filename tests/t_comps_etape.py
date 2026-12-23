"""Une commande du kit faite dans une compo posée tient en une seule étape d'annulation, copies comprises"""
import os; os.environ["AK_Q"] = "vide"; exec(open(os.environ["AK_TESTS"] + "/t_comps.py").read())
from bl_ext.user_default.nemo_kit import comp_lien
def etat(): return {o.name: (round(o.location.y, 3), tuple(sorted(round(k.co.x) for fc in T.curves_of(o) for k in fc.keyframe_points)), o.ak_entree, o.get("ak_fx", "") and str(o["ak_fx"])) for o in D.objects if o.users_scene}
def essai_():
    A = vide(); lay("SOLID", "Fond", (.1, .1, .2), s=1); B = neuve("Logo", 1100, 700, 100); lay("RECT", "Carré", (1, .2, .2), -2.6, .6, .5); lay("ELLIPSE", "Rond", (.1, .5, 1), 2.4, .6, .5); layers.sync_stack(B); va(A); C.view_layer.update()
    k = cl.place(C, B, frame=11); q = cl.place(C, B, frame=31); cl.settle(A); cl.log(); A.frame_set(25); bpy.ops.ed.undo_push(message="départ")
    D_ = lambda n: next(o for o in cl.every(cl.scan(C.scene, cl.uses(C.scene)[0])) if comp_lien.title(o) == n)
    CMD = [("clé", lambda: bpy.ops.nemo_kit.key_here("EXEC_DEFAULT", True, prop="P")), ("bord", lambda: bpy.ops.nemo_kit.layer_edge("EXEC_DEFAULT", True, mode="TRIM_IN")), ("doubler", lambda: bpy.ops.nemo_kit.duplicate("EXEC_DEFAULT", True))]
    for n, f in CMD:
        T.pick(C, [D_("Rond")]); C.view_layer.update(); bpy.ops.ed.undo_push(message="choix"); a = etat(); f(); b = etat(); ok(n + " : tout est accordé en sortant", b != a and not cl.settle(C.scene) and not cl._debt[0], cl._debt)
        bpy.ops.ed.undo(); veille(); ok(n + " : un seul Annuler suffit", etat() == a, [(x, a.get(x), etat().get(x)) for x in {*a, *etat()} if a.get(x) != etat().get(x)][:3]); bpy.ops.ed.redo(); veille(); ok(n + " : Rétablir aussi", etat() == b and not cl.settle(C.scene)); bpy.ops.ed.undo(); veille()
essai_(); print("FIN")
