"""Un calque passé en 3D garde sa place dans l'image ; un projet d'avant garde la sienne. Et une expression de position se fige en clés sans erreur"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.environ["AK_TESTS"] + "/t_precomp_lot.py").read().split("def place()")[0])
from bl_ext.user_default.nemo_kit import comp, comp_layer, expr_commandes, footage, index, js, reperes
C = bpy.context
TEINTES = {"Carte": (1, 1, 1), "Badge": (1, 0, 0), "Feuille": (0, 1, 0)}


def scene():
    """La carte dessous ; le badge et la feuille dessus, enfants de la carte et l'un sur l'autre"""
    compo()
    k = lay("RECT", "Carte", TEINTES["Carte"], s=.8)
    b = lay("ELLIPSE", "Badge", TEINTES["Badge"], x=-.3, s=.4)
    f = lay("RECT", "Feuille", TEINTES["Feuille"], x=.3, s=.3)
    bpy.context.view_layer.update()
    for o in (b, f):
        o.parent, o.matrix_parent_inverse = k, k.matrix_world.inverted()
    tri()
    return k, b, f


def cube(*L):
    T.pick(C, list(L)); bpy.ops.nemo_kit.layer_3d(); tri()


def ecart(p, q):
    """Part des points qui changent franchement ; un bord peut bouger d'un cheveu quand la compo passe en perspective"""
    return sum(max(abs(a - b) for a, b in zip(p(x, y), q(x, y))) > 128 for x in range(0, 480, 4) for y in range(0, 270, 4)) / (120 * 68)


def z(o):
    return round(o.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.z, 4)


def image():
    k, b, f = scene(); avant = R_("avant"); dehors = [o.name for o in dossiers()]
    for n, L in (("badge", [b]), ("puis_carte", [k]), ("puis_feuille", [f])):
        cube(*L); e = ecart(avant, R_(n)); ok(f"3D, {n} : rien ne bouge a l'image", e < .004, e)
    ok("l'ordre de la liste aussi", [o.name for o in dossiers()] == dehors)
    ok("le Z affiché reste 0", all(abs(reperes.bow(o, "location", 2) + o.location.z) < 1e-4 for o in (k, b, f)))
    b.location.z -= 2; tri(); ok("reculer passe derriere", z(b) < z(k) - 1)
    b.location.z += 2; cube(k, b, f); ok("retour en 2D : plus de trace", not any("ak_3d" in o for o in (k, b, f)))
    e = ecart(avant, R_("retour")); ok("et la meme image", e < .004, e)


def dossiers():
    from bl_ext.user_default.nemo_kit import dossiers_lus
    return dossiers_lus.ordered(sc)


def ancien():
    k, b, f = scene(); b["ak_3d"] = True; b.delta_location.z = 0; tri()
    ok("un calque 3D d'un projet d'avant reste a sa profondeur", b.delta_location.z == 0 and not reperes.range_3d(b), b.delta_location.z)
    layers.set_3d(sc, [f], True); tri(); ok("un calque place dans le monde aussi", f.delta_location.z == 0)


def monte():
    k, b, f = scene(); cube(b); index.key(k, 1, 3); index.key(k, 10, 1); C.view_layer.update()
    q = []
    for g in (1, 12):
        sc.frame_set(g); q.append(z(b) > z(k))
    ok("la carte passe devant un calque 3D par son Index", q == [True, False], q)
    index.key(k, 20, 3); cube(b); cube(b); sc.frame_set(12); ok("3D coupee puis remise : pareil", z(b) < z(k)); sc.frame_set(20); ok("puis elle repasse derriere", z(b) > z(k))


def posee():
    compo(); hote = C.window.scene; petite = bpy.data.scenes.new("Carte"); comp.setup(petite, 480, 270, 25, 2, (0, 0, 0), "2D"); C.window.scene = petite
    bpy.ops.nemo_kit.add_layer(kind="RECT", color=(1, 0, 0)); C.object.name = "Dedans"; C.object.ak_scale_free = True; C.object.scale = (.3, .3, 1)
    C.window.scene = hote; fond = lay("RECT", "Fond", (1, 1, 1), s=.8); r = comp_layer.place(C, petite); tri()
    avant = R_("posee_avant"); k = C.object if C.object != fond else r; ok("la compo posee se voit", avant(240, 135)[1] < 60, avant(240, 135))
    cube(k); e = ecart(avant, R_("posee_3d")); ok("compo posee en 3D : rien ne bouge", reperes.is_3d(k) and e < .004, e)
    k.rotation_euler.y = .8; tri(); p = R_("posee_tourne"); q = [p(x, 135)[1] for x in (180, 210, 240, 270)]; ok("tournee, elle se voit entiere et plus etroite", q[0] > 200 and max(q[1:]) < 60, q)


def fige():
    k, b, f = scene()
    if js.available():
        e = expr_commandes.put(b, "location", "value + [time * 100, 0]"); C.view_layer.update(); ok("l'expression est posee", not e, e)
    else:                                               # sans moteur JavaScript : les valeurs qu'il aurait données
        expr_commandes.ensure = lambda *_a: None; expr_commandes._res[b.name, "location"] = 1, [[n * .1, 0, 0] for n in range(50)]
    try: expr_commandes.freeze(b, "location"); e = ""
    except KeyError as q: e = repr(q)
    n = [len(c.keyframe_points) for c in T.curves_for(b, "location", None)]; ok("les cles sont la", bool(n) and min(n) > 1, n)
    ok("expression de position en cles, sans trajectoire courbe", not e, e)


def fichiers():
    connus = bpy.path.extensions_image | bpy.path.extensions_movie | bpy.path.extensions_audio
    for n in ("import_footage", "replace"):
        P = getattr(bpy.ops.nemo_kit, n).get_rna_type().properties; g = P["filter_glob"].default
        ok(f"{n} : filtre sous la limite de Blender", len(g) < 256, len(g))
        ok(f"{n} : familles de Blender", all(P[q].default for q in ("filter_image", "filter_movie", "filter_sound", "filter_folder")))
        perdus = [e for e in footage.ALL if e not in connus and "*" + e not in g.split(";")]; ok(f"{n} : tout ce qui s'importe se voit", not perdus, perdus)


for q in (image, ancien, monte, posee, fige, fichiers): essai(q)
