"""Avec fenêtre : « Précomposer dans une compo à part… » s'ouvre, le choix et les cases se font à la souris, et le choix grisé dit pourquoi"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ecran import *
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, fx, fx_pile, precomp_choix
comp.setup(S(), 1280, 720, 25, 4, (.1, .1, .12), "2D")
V, _draw = {}, precomp_choix.draw
def draw(op, l):
    """Ce que montre la fenêtre"""
    V.update(att=op.attributes, fit=op.fit, enter=op.enter, bad=op.bad, name=op.name)
    return _draw(op, l)
precomp_choix.draw = draw
def deb():
    with vue():
        for i, k in enumerate(("RECT", "ELLIPSE")):
            bpy.ops.nemo_kit.add_layer(kind=k); o = bpy.context.object; o.name = ("Carte", "Rond")[i]; o.location.x = 3 * i - 1.5; o.scale = (.5, .3, 1)
        o = O("Carte"); o.keyframe_insert("location", frame=1); o.location.x += 2; o.keyframe_insert("location", frame=40); bpy.context.view_layer.objects.active = o; fx.add(bpy.context, o, "hue"); T.give_span(o, S()); T.set_span(o, 10, 60)
def choisir(*N): return lambda: T.pick(bpy.context, [O(n) for n in N])
def ouvre():
    R["la"] = set(bpy.data.scenes); V.clear(); r = G("VIEW_3D", "WINDOW"); V["souris"] = r.x + r.width // 2, r.y + r.height // 2; ev(*V["souris"])
    with vue(): bpy.ops.nemo_kit.comp("INVOKE_DEFAULT", do="NEW")
def dans(n):
    """Un vrai clic sur une ligne de la fenêtre : Blender l'ouvre avec le bouton OK sous la souris, les lignes se comptent de là vers le haut"""
    def f():
        x, y = V["souris"]; print("DIT fenêtre", V, flush=True); return presse(x - T.px(100), y + T.px(RANG[n]))
    return geste(f)
RANG = {"nom": 147, "ici": 111, "dedans": 92, "duree": 55, "ouvrir": 30, "ici, grisé": 136}
if bpy.app.version < (5, 3): RANG = {n: RANG["ici" if n == "ici, grisé" else n] - 156 for n in RANG}      # Blender 5.2 ouvre la même fenêtre avec le nom sous la souris, pas le bouton OK : elle s'allonge vers le bas
def valide():
    with vue(): touche("RET")
def faite():
    s = next((x for x in bpy.data.scenes if x not in R["la"]), None); R["s"] = s; k = next(iter(cl.uses(S())), None); R["k"] = k
    ok("la compo est faite, ses attributs sont restés ici", s is not None and k is not None and len(T.curves_for(k, "location")) == 3 and [q[1] for q in fx_pile.stack(k)] == ["hue"], (s, k, k and [(c.data_path, c.array_index) for c in T.curves_of(k)], k and fx_pile.stack(k)))
    ok("elle s'est réglée sur la durée du calque", s is not None and (s.frame_start, s.frame_end) == (10, 60), s and (s.frame_start, s.frame_end))
deroule([deb, rien, rien, choisir("Carte"), rien, ouvre, rien, rien, rien, rien, shot("fenetre"), lambda: ok("la fenêtre s'ouvre sur « Déplacer », les deux cases vides", V.get("att") == "MOVE" and not V.get("fit") and not V.get("enter") and not V.get("bad"), V),
         dans("ici"), rien, rien, dans("ici"), rien, rien,      # le nom est en cours de saisie : comme partout dans Blender, le premier clic ailleurs ne fait que la fermer
         lambda: ok("clic : « Laisser les attributs ici »", V.get("att") == "LEAVE", V), dans("duree"), rien, rien, lambda: ok("clic : la durée se règle", V.get("fit") is True, V), rien, shot("fenetre_choisie"), valide, rien, rien, rien, rien, faite, shot("faite"),
         choisir("Rond"), rien, lambda: O("Rond").select_set(True), lambda: R["k"].select_set(True), rien, ouvre, rien, rien, rien, rien, shot("fenetre_grisee"), lambda: ok("deux calques : le choix est grisé et dit pourquoi", bool(V.get("bad")), V), dans("ici, grisé"), rien, rien, dans("ici, grisé"), rien, rien, lambda: ok("clic sur le choix grisé : rien ne change", V.get("att") == "MOVE", V), esc, rien, shot("fin")], .12)
