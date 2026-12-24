"""Essayer de faire montrer à l'aperçu une image fausse : un changement après l'autre, et chaque image encore dite bonne est recalculée et comparée. FUSION=1 : avec modes de fusion et calque d'effets"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import expr_commandes, mattes, folder_time, tl_vue, units
N, B = 40, {}; F = list(range(0, N, 3)); PA = os.environ.get("PARTIE", ""); FUS = os.environ.get("FUSION") or PA.endswith("f"); O = lambda n: S().objects[n]
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9; compo(n=N); ajoute("GRADIENT", "Fond", color=(.1, .2, .5))
    a = ajoute("RECT", "Carré", color=(.9, .3, .1), s=.3); bouge(a, "location", (0, (-5, 0, 0)), (10, (0, 1, 0)), (20, (5, 1, 0)), (30, (2, -2, 0)))
    b = ajoute("ELLIPSE", "Rond", color=(.1, .8, .5), x=3, y=2, s=.25); opa(b, (0, 20), (39, 100)); effet(b, "shadow")
    t = ajoute("TEXT", "Titre", y=-3, s=.6); source_text.key(t, 0, "Un"); source_text.key(t, 20, "Deux")
    c = ajoute("RECT", "Tard", color=(1, 1, 0), x=-6, y=-3, s=.2); plage(c, 25, 39)
    e = ajoute("STAR" if False else "ELLIPSE", "Enfant", color=(1, .2, .8), x=-3, y=3, s=.15); e.parent = a
    x = ajoute("RECT", "Expr", color=(.3, .3, 1), x=6, y=-2, s=.15); expr_commandes.put(x, units.ROT, "time*90")
    d1 = ajoute("RECT", "D1", color=(.6, 1, .2), x=-6, y=2, s=.15); d2 = ajoute("ELLIPSE", "D2", color=(1, 1, 1), x=-5, y=2, s=.1); bouge(d2, "location", (0, (-5, 2, 0)), (39, (-3, 2, 0)))
    k = precomp.ctl(folders.new(bpy.context, [d1, d2])); k.name = "Dossier"
    m1 = ajoute("RECT", "Masqué", color=(1, .5, .5), x=0, y=3, s=.25); m2 = ajoute("ELLIPSE", "Cache", x=0, y=3, s=.15); mattes.give(bpy.context, m1, m2)
    if FUS: a.active_material.ak_mode = "SCREEN"; effet(ajoute("ADJUST", "Réglage"), "vignette")
    with vue(): layers.sync_stack(S())
    S().frame_set(0); recadre()
def pret(): calme(); n = remplis(F=F); ok("rempli", n == N and bonnes(AG.plan(S())) == N, (n, len(AG.pretes(S())), len(AG.RESERVE)))
def cas(q, f, garde=None, refait=True):
    """Le changement, un temps pour que tout se pose, le verdict, puis on remplit de nouveau. garde : combien d'images devaient rester"""
    def va(): f(); AG.geste(); S().view_layers[0].update()
    def juge():
        b = verdict(q, F)
        if garde is not None and b is not None: ok("ne refait que le touché, " + q, garde[0] <= b <= garde[1], (b, garde))
        if refait: remplis(F=F)
    return [va, rien, rien, calme, rien, juge]
def fc(o, p, i=0): return next(c for c in T.curves_of(o) if c.data_path == p and c.array_index == i)
def cle_x():
    c = fc(O("Carré"), "location"); k = c.keyframe_points[1]; k.co.x += 3; k.handle_left.x += 3; k.handle_right.x += 3; c.update()
def cle_v(): c = fc(O("Carré"), "location", 1); c.keyframe_points[2].co.y += 1; c.keyframe_points[2].handle_left.y += 1; c.keyframe_points[2].handle_right.y += 1; c.update()
def noeud(o, t):
    todo = [o.active_material.node_tree]; vus = set()
    while todo:
        g = todo.pop()
        if g in vus: continue
        vus.add(g)
        for n in g.nodes:
            if n.bl_idname == t: return n
            if getattr(n, "node_tree", None): todo.append(n.node_tree)
def couleur(o):
    n = noeud(o, "ShaderNodeEmission") or noeud(o, "ShaderNodeRGB"); s = n.inputs[0] if n.inputs else n.outputs[0]; s.default_value = (1 - s.default_value[0], .5, .1, 1)
def mat_neuve():
    m = O("Carré").active_material.copy(); O("Carré").active_material = m
def param(): 
    i = 0; q = next(q for q in fx.FX["shadow"][3] if q[0] == "distance"); fx.set_param(O("Rond"), i, q, 60)
def ordre_(): o = O("Fond"); L = [x for x in S().objects if "ak_ordre" in x]; print("INFO ordre", [k for k in O("Carré").keys()][:20])
def sommet():
    d = O("Rond").data
    if hasattr(d, "splines") and d.splines: s = d.splines[0]; (s.bezier_points or s.points)[0].co.x += .8 if s.bezier_points else 0
    else: d.vertices[0].co.x += .8; d.update()
def cam(): S().camera.location.x += .5
def cam_anim():
    bouge(S().camera, "location", (0, tuple(S().camera.location)), (39, (S().camera.location.x + 2, *S().camera.location[1:])))
    ok("caméra tirée sans clé : l'aperçu attend", (AG.geste(), S().view_layers[0].update(), AG.plan(S())) and AC.en_attente(S())); S().frame_set(S().frame_current)      # poser la clé de la fin a laissé la caméra à sa place de fin
def modif(): m = O("Carré").modifiers.new("Onde", "SIMPLE_DEFORM"); m.deform_method = "TAPER"; m.factor = 1.2
def contrainte(): c = O("Tard").constraints.new("COPY_ROTATION"); c.target = O("Carré")
def tourne(): O("Carré").rotation_euler.z += .4
def attr(o, k, v): return lambda: setattr(O(o), k, v)
CAS = [cas("rien", lambda: None, (N, N)), cas("sélection", lambda: (O("Carré").select_set(True), setattr(bpy.context.view_layer.objects, "active", O("Carré"))), (N, N)), cas("autre image", lambda: S().frame_set(17), (N, N)), cas("retour au début", lambda: S().frame_set(0), (N, N)),
       cas("clé déplacée", cle_x, (0, N - 15)), cas("valeur d'une clé", cle_v, (0, N - 15)), cas("position d'un calque tard", lambda: O("Tard").location.__setitem__(1, -2), (25, 25)), cas("couleur", lambda: couleur(O("Tard")), (25, 25)),
       cas("matière remplacée", mat_neuve), cas("réglage d'effet", param, (0, 0)), cas("effet ajouté", lambda: effet(O("Tard"), "glow"), (25, 25)), cas("effet sur le premier", lambda: effet(O("Titre"), "blur"), (0, 0)),
       cas("entrée avancée", lambda: plage(O("Tard"), 20, 39), (35, 35)), cas("œil", lambda: setattr(O("Rond"), "ak_visible", False), (0, 0)), cas("œil rendu", lambda: setattr(O("Rond"), "ak_visible", True), (N, N)),
       cas("texte", lambda: source_text.key(O("Titre"), 20, "Trois"), (0, 20)), cas("police", lambda: setattr(O("Titre").data, "size", O("Titre").data.size * 1.4), (0, 0)), cas("expression", lambda: expr_commandes.put(O("Expr"), units.ROT, "time*200"), (0, 1)),
       cas("expression du temps", lambda: expr_commandes.put(O("Expr"), "location", "[thisComp.width/2+200*Math.sin(time*3), 700]"), (0, 1)), cas("parent", lambda: setattr(O("Enfant"), "parent", None), (0, 0)), cas("dossier déplacé", lambda: O("Dossier").location.__setitem__(1, .6), (0, 0)),
       cas("dossier remappé", lambda: folder_time.on(O("Dossier"), S(), [(0, 0), (39, 10)]), (0, 1)), cas("cache déplacé", lambda: O("Cache").location.__setitem__(0, .7), (0, 0)), cas("sommet", sommet, (0, 0)), cas("modificateur", modif, (0, 0)), cas("contrainte", contrainte),
       cas("ce que lit la contrainte", tourne, (0, 0)), cas("fond", lambda: S().__setitem__("ak_essai", 1), (N, N)), cas("caméra", cam, (0, 0)), cas("caméra animée", cam_anim, (0, 1)), cas("mode de fusion", lambda: setattr(O("Tard").active_material, "ak_mode", "MULTIPLY"))]
def pousse(m): return lambda: bpy.ops.ed.undo_push(message=m)
def annule():
    with bpy.context.temp_override(window=W()): bpy.ops.ed.undo()
def refait_():
    with bpy.context.temp_override(window=W()): bpy.ops.ed.redo()
def zoome(z): return lambda: setattr(A("VIEW_3D").spaces.active.region_3d, "view_camera_zoom", A("VIEW_3D").spaces.active.region_3d.view_camera_zoom + z)
def taille(w, h): return lambda: (setattr(S().render, "resolution_x", w), setattr(S().render, "resolution_y", h))
FIN = [pousse("base"), *cas("avant annulation", lambda: O("Titre").location.__setitem__(1, 2)), lambda: O("Fond").location.__setitem__(1, -1), pousse("fond"), *cas("fond déplacé", lambda: None), annule, *cas("annulé", lambda: None, (N, N)), refait_, *cas("rétabli", lambda: None, (N, N)),
       *cas("zoom", zoome(3), (0, 0)), *cas("zoom rendu", zoome(-3), (N, N)), *cas("taille de la compo", taille(1080, 1080), (0, 0)), *cas("taille rendue", taille(1920, 1080), (N, N)), *cas("calque supprimé", lambda: bpy.data.objects.remove(O("D2")))]
COUPES = (0, 6, 10, 13, 17, 21, 25, 31)               # PARTIE=1/8 à 7/8 : des morceaux qui se suffisent ; 8/8 : l'annulation et la vue ; un f à la fin : avec modes de fusion
Q = os.environ.get("CAS"); L = [c for c in CAS]; m = len(L) // 2 + 1; L = L[:m] if Q == "1" else L[m:] if Q == "2" else L if not Q else []
if PA and not Q: i = int(PA[0]); Q = "3" if i == 8 else PA; L = CAS[COUPES[i - 1]:COUPES[i]] if i < 8 else []; assert len(CAS) == COUPES[-1]
lance([monte, *[rien] * 6, pret, *[e for c in L for e in c], *(FIN if Q in (None, "3") else []), lambda: print("INFO images", len(AG.RESERVE), round(AG.RESERVE.total / 1e6), "Mo", flush=True)], .12)
