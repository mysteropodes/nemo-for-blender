"""L'aperçu et ce qui vient d'ailleurs : suite d'images, image changée sur le disque, compo posée, solo, ordre, tracé animé, effet animé, caméra, deuxième compo. Mêmes contrôles que t_apercu_faux"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__)); os.environ["CAS"] = "rien"
import ecran; vl_, ecran.lance = ecran.lance, lambda *a, **k: None
exec(open(os.path.join(os.path.dirname(__file__), "t_apercu_faux.py")).read()); lance = vl_
from bl_ext.user_default.nemo_kit import footage, remap, trace, folder_time, comp as K_
def suite():
    D = OUT + "/suite"; os.makedirs(D, exist_ok=True)
    for f in range(1, 41):
        a = np.zeros((64, 64, 3), int); a[..., 0] = f * 6; a[:, : f + 8, 1] = 200; image_(D + f"/v_{f:03d}.png", a)
    image_(OUT + "/fixe.png", np.full((64, 64, 3), (220, 40, 200))); return D + "/v_001.png"
def image_(p, a):
    i = bpy.data.images.new("t", a.shape[1], a.shape[0]); i.pixels.foreach_set(np.dstack([a / 255, np.ones(a.shape[:2])]).astype(np.float32).ravel()); i.filepath_raw, i.file_format = p, "PNG"; i.save(); bpy.data.images.remove(i)
def monte3():
    AG.reglages().apercu = True; AG.REPOS = 1e9; p = suite()
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
    s = S(); s.name = "Logo"; compo(n=N, w=800, h=600); r = ajoute("RECT", "Logo carré", color=(1, .1, .1), s=.4); bouge(r, "location", (0, (-1, 0, 0)), (39, (1, 0, 0)))
    W().scene = bpy.data.scenes["Hote"] if "Hote" in bpy.data.scenes else bpy.data.scenes[0]
    if S() == s:
        with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
def monte4():
    if S().name == "Logo" or not units.in_comp(S()):
        with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
    S().name = "Hote"; compo(n=N); ajoute("GRADIENT", "Fond", color=(.1, .2, .5)); S().frame_set(0)
    with vue(): footage.add_image(bpy.context, OUT + "/suite/v_001.png")
    v = bpy.context.object; v.name = "Vidéo"; v.location.x = -4; v.scale = (3, 3, 1)
    with vue(): footage.add_image(bpy.context, OUT + "/fixe.png")
    v = bpy.context.object; v.name = "Fixe"; v.location.x = 5; v.scale = (3, 3, 1)
    with vue(): print("INFO pose", bpy.ops.nemo_kit.comp("EXEC_DEFAULT", True, do="PLACE", name="Logo"))
    b = ajoute("ELLIPSE", "Rond", color=(.1, .8, .5), x=2, y=2, s=.25); trace.key(b, 0); e = ajoute("RECT", "Effet", color=(1, .6, .1), y=-3, s=.2); i = effet(e, "blur"); q = fx.prop(i, fx.FX["blur"][3][0][0]); C["q"] = q
    for f, v in ((10, 0), (39, 60)): e[q] = type(e[q])(v); e.keyframe_insert(f'["{q}"]', frame=f)
    print("INFO calques", [(o.name, o.type, "ak_n" in o) for o in S().objects], flush=True); recadre()
def disque(): image_(OUT + "/fixe.png", np.full((64, 64, 3), (20, 240, 40))); [i.reload() for i in bpy.data.images if "fixe" in i.filepath]
def dans_logo(f):
    def g(): C["ici"], C["cles"] = S().name, set((AC._carte.get("cles") or {}).values()); W().scene = bpy.data.scenes["Logo"]; f()
    return g
def retour(): W().scene = bpy.data.scenes["Hote"]
def rouge(): couleur(bpy.data.objects["Logo carré"])
def cle_effet(): c = fc(O("Effet"), f'["{C["q"]}"]'); c.keyframe_points[1].co.y = 20; c.update()
def solo(on): return lambda: setattr(O("Rond"), "ak_solo", on)
def ordre(): o = O("Fond"); L = T.layers(bpy.context) if hasattr(T, "layers") else []; O("Rond").location.z, O("Fixe").location.z = O("Fixe").location.z, O("Rond").location.z
def remappe():
    v = O("Vidéo"); print("INFO vidéo", [k for k in v.keys() if k[3:] in ("n", "fps", "start", "src", "remap")]); remap.on(v, S(), [(0, 0.0), (39, .5)]) if "ak_n" in v else setattr(v, "ak_entree", 5)
SIG = []
def relit():
    for x in S().objects: x.select_set(x.name == "Vidéo")
    bpy.context.view_layer.objects.active = O("Vidéo")
    with vue(): print("INFO relit", bpy.ops.nemo_kit.reload("EXEC_DEFAULT", True), flush=True)
def disque2():
    i = next(i for i in bpy.data.images if "fixe" in i.filepath); i.pixels.foreach_set(np.tile(np.array([.1, .1, 1, 1], np.float32), 64 * 64)); i.update()
def esp(scene, dg=None):
    if not AC._etat["muet"]: SIG.append([(u.id.name, "g" * u.is_updated_geometry + "t" * u.is_updated_transform + "s" * u.is_updated_shading) for u in dg.updates if u.is_updated_geometry or u.is_updated_transform][:8])
def dit(q):
    def f(): AG.plan(S()); print("INFO DOUTES", q, {next((o.name for c in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.scenes) for o in c if o.session_uid == k), k): v for k, v in AC._doutes.items()}, SIG[:6], "bons", len(AG.pretes(S())), flush=True); SIG.clear()
    return f
def cam2():
    c = S().camera; d = c.copy(); d.data = c.data.copy(); S().collection.objects.link(d); d.location.x += 1; S().camera = d
CAS3 = [cas("vidéo déplacée", lambda: setattr(O("Vidéo").location, "y", 1), (0, 0)), cas("vidéo remappée", remappe), cas("image du disque", disque), cas("pixels peints", disque2), cas("relecture demandée", relit, (0, 0)), cas("solo", solo(True), (0, 0)), cas("solo rendu", solo(False), (N, N)), cas("ordre", ordre), cas("clé d'effet", cle_effet, (10, 12)), cas("tracé animé", lambda: (S().frame_set(30), sommet(), trace.key(O("Rond"), 30))),
        cas("après le tracé", lambda: S().frame_set(0), (N, N)), cas("une autre caméra", cam2)]
def logo1():
    """Logo a peut-être déjà sa propre carte : ce qui compte, c'est qu'aucune image de Hote n'y serve"""
    L = set((AC.probable(S()) or {}).values()); ok("rien de gardé pour la mauvaise compo", S().name == "Logo" and C["cles"] and not L & C["cles"] and not AG.pretes(S()), (S().name, len(C["cles"]), len(L), len(L & C["cles"]), len(AG.pretes(S()))))
POSE = [dans_logo(rouge), *[rien] * 6, logo1, retour, *[rien] * 8, *cas("compo posée recolorée", lambda: None), dans_logo(lambda: bpy.data.objects["Logo carré"].location.__setitem__(1, .5)), *[rien] * 6, retour, *[rien] * 8, *cas("compo posée déplacée", lambda: None)]
COMPARE = [*comparaison(0, "video"), dit("comparée"), *comparaison(21, "video"), dit("fin")]      # l'image gardée contre la vue finie : sans carte graphique, t_apercu le fait
lance([monte3, *[rien] * 5, monte4, *[rien] * 8, pret, *[e for c in CAS3 for e in c], *POSE, lambda: bpy.app.handlers.depsgraph_update_post.append(esp), dit("avant"), lambda: S().frame_set(12), *[rien] * 4, dit("image 12"), lambda: S().frame_set(0), *[rien] * 4, dit("image 0"), *(COMPARE if not logiciel() else [])], .12)
