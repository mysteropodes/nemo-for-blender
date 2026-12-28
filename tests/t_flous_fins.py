"""Les flous fins : ni marches, ni arêtes, ni grain ; et un effet d'un projet d'avant garde son ancien flou, à l'image près"""
import bpy, os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
OUT = os.environ["AK_OUT"]
def ok(n, c, d=""): print("RESULTAT", "ok   " if c else "ECHEC", n, d if not c else "", flush=True)
from bl_ext.user_default.nemo_kit import fx, fx_clip, fx_pile, fx_table, precomp, units
from bl_ext.user_default.nemo_kit.footage import add_image
C, T = bpy.context, units.T()
def neuf(kind="ELLIPSE"):
    bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=2, comp_name="E", color=(0, 0, 0)); sc = C.scene
    sc.render.resolution_percentage, sc.eevee.taa_render_samples = 50, 16
    if kind: bpy.ops.nemo_kit.add_layer(kind=kind, color=(1, 1, 1))
    return sc, C.object
def q_(kind, k): return next(q for q in fx.FX[kind][3] if q[0] == k)
def pose(o, kind, **v):
    i = fx.add(C, o, kind)
    for k, x in v.items(): fx.set_param(o, i, q_(kind, k), x)
    return i
def qualite(o, i, kind, v): fx.set_param(o, i, q_(kind, "qualite"), v)
def vue(sc, n, coin=None):
    """L'image, ou son rectangle « coin » (de 0 à 1), rouge vert bleu"""
    r = sc.render; r.use_border = r.use_crop_to_border = coin is not None
    if coin: r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = coin
    precomp.settle(sc); C.view_layer.update(); r.filepath = f"{OUT}/{n}.png"; bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(r.filepath); i.colorspace_settings.name = "Non-Color"; p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); w, h = i.size; bpy.data.images.remove(i); return p.reshape(h, w, 4)[..., :3]
def photo(w=960, h=540):
    """Moitié noire, moitié blanche, une bande verte en bas"""
    p = np.zeros((h, w, 4), np.float32); p[..., 3] = 1; p[:, w // 2:, :3] = 1; p[:h // 4] = (0, 1, 0, 1)
    i = bpy.data.images.new("Photo", w, h); i.pixels.foreach_set(p.ravel()); i.filepath_raw = f"{OUT}/photo.png"; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i); add_image(C, f"{OUT}/photo.png"); return C.object
def groupes(o): return [m.node_group.name for m in o.modifiers if m.type == "NODES" and m.node_group and "Halo" in m.node_group.name]
def boucles(o): return sum(n.type == "REPEAT_INPUT" or n.bl_idname == "GeometryNodeRepeatInput" for s in o.material_slots for n in s.material.node_tree.nodes)

def rondeur(P, r0, r1):
    """Sur un disque flou, tous les points à la même distance du centre ont la même valeur → l'écart le plus fort entre eux"""
    h, w = P.shape[:2]; y, x = np.mgrid[:h, :w]; d = np.hypot(x + .5 - w / 2, y + .5 - h / 2); v = P[..., 0]; e = []
    for r in np.arange(r0, r1, .5):
        z = v[abs(d - r) < .12]
        if len(z) > 20: e.append(float(z.std()))
    return max(e)

def forme():
    sc, o = neuf(); sc.render.resolution_percentage = 100; o.scale = (1, 1, 1); L = o.bound_box; ray = max(p[0] for p in L) * 100
    coin = (.5 - (ray + 60) / 1920, .5 - (ray + 60) / 1080, .5 + (ray + 60) / 1920, .5 + (ray + 60) / 1080); i = pose(o, "blur", rayon=4)
    fin = rondeur(vue(sc, "rond_fin", coin), ray - 12, ray + 12); qualite(o, i, "blur", 0); vieux = rondeur(vue(sc, "rond_vieux", coin), ray - 12, ray + 12)
    ok("petit flou : pas de marches le long d'un rond", fin < .04 and fin < vieux * .7, (fin, vieux))
    qualite(o, i, "blur", 1); L = []
    for r in (30.0, 30.6, 31.2, 31.8, 32.4): o[fx.prop(i, "rayon")] = r; o.update_tag(); L.append(float(vue(sc, "suit", coin).mean()))
    d = np.diff(L); ok("le rayon s'anime sans à-coups", np.ptp(d) < 2e-4, L)
    c = vue(sc, "large", coin)[int(ray + 60)][:, 0]; ok("la cloche est lisse et descend tout du long", (np.diff(c[int(ray + 60):]) < .006).all(), "")

def photo_():
    sc, _o = neuf(None); o = photo(); i = pose(o, "blur", rayon=40); K = (.45, .5, .55, .7)
    grain = lambda P: float((P - P.mean(0, keepdims=True))[..., 0].std()); large = lambda P: float(np.interp(.8, P[..., 0].mean(0), range(P.shape[1])) - np.interp(.2, P[..., 0].mean(0), range(P.shape[1])))
    ok("l'image est lue en boucle", boucles(o) == 1, boucles(o)); a = vue(sc, "photo_fin", K); qualite(o, i, "blur", 0); ok("l'ancien flou n'a pas de boucle", boucles(o) == 0); b = vue(sc, "photo_vieux", K)
    ok("le grain s'en va", grain(a) < grain(b) * .3, (grain(a), grain(b))); ok("le flou garde sa largeur", abs(large(a) / large(b) - 1) < .15, (large(a), large(b)))
    for kind, v in (("dblur", {"angle": 90, "rayon": 80}), ("rblur", {"zoom": 80})):
        fx.save(o, []); i = pose(o, kind, **v); a = vue(sc, kind + "_fin", K); qualite(o, i, kind, 0); b = vue(sc, kind + "_vieux", K); ok(kind + " : sans grain non plus", grain(a) < grain(b) * .4, (grain(a), grain(b)))
    fx.save(o, []); nt = o.active_material.node_tree; ok("effets retirés : la matière redevient celle d'origine", boucles(o) == 0 and not [n.name for n in nt.nodes if n.name.startswith("AK_fx")], [n.name for n in nt.nodes])

def ordre():
    sc, _o = neuf(None); o = photo(); pose(o, "key", couleur=(0, 1, 0, 1)); i = pose(o, "blur", rayon=40); K = (.55, .28, .65, .47); a = vue(sc, "cle_fin", K)[..., 0].mean(1)
    ok("une couleur effacée avant le flou fond avec lui", a[0] < .05 and a[-1] > .95 and ((a > .1) & (a < .9)).sum() > 8, a.round(2).tolist()); ok("sans vert resté au bord", vue(sc, "cle_bord", K)[..., 1].max() < 1.01)
    fx.save(o, []); i = pose(o, "blur", rayon=20); pose(o, "seuil"); ok("une couleur réglée après agit sur l'image floue", boucles(o) == 1); K = (.45, .5, .55, .7); m = vue(sc, "seuil", K)[..., 0]; ok("et rend un bord net", ((m > .2) & (m < .8)).mean() < .06, float(((m > .2) & (m < .8)).mean()))
    fx.save(o, []); pose(o, "blur"); pose(o, "relief"); ok("un relief posé après a besoin de l'ancien flou", boucles(o) == 0)
    fx.save(o, []); pose(o, "relief"); pose(o, "blur"); ok("posé avant, non", boucles(o) == 1)

def ancien():
    sc, o = neuf("TEXT"); K = (.3, .3, .7, .7); i, j, k = pose(o, "blur", rayon=12), pose(o, "shadow", lissage=20), pose(o, "glow", rayon=50)
    ok("un effet neuf est fin", all(o[fx.prop(n, "qualite")] == 1 for n in (i, j, k)) and all("fin" in g for g in groupes(o)) and len(groupes(o)) == 3, groupes(o))
    for n in (i, j, k): del o[fx.prop(n, "qualite")]
    fx.rebuild(o); ok("celui d'un projet d'avant garde son groupe", all("fin" not in g for g in groupes(o)) and all(o[fx.prop(n, "qualite")] == 0 for n in (i, j, k)), groupes(o))
    ok("et ses matières", not any("(fin)" in m.name for m in bpy.data.materials if m.name.startswith("AK ") and m.users and any(m == x for g in o.modifiers for x in [getattr(getattr(g.properties.inputs, s.identifier, None), "value", None) for s in g.node_group.interface.items_tree if s.in_out == "INPUT"])))
    T.pick(C, [o]); fx_clip.pick_fx(o, i); bpy.ops.nemo_kit.press(do="COPY"); bpy.ops.nemo_kit.add_layer(kind="TEXT"); b = C.object; T.pick(C, [b]); bpy.ops.nemo_kit.press(do="PASTE"); n = fx.stack(b)[-1][0]
    ok("copié puis collé : le même ancien flou", b[fx.prop(n, "qualite")] == 0 and fx.stack(b)[-1][1] == "blur", (fx.stack(b), dict(b.items()).get(fx.prop(n, "qualite"))))
    ok("la remise à zéro donne la qualité fine", fx_table.neuf("blur", q_("blur", "qualite")) == 1 and fx_table.neuf("blur", q_("blur", "rayon")) == 20)

def dossier():
    sc, o = neuf("RECT"); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); C.view_layer.objects.active = o; bpy.ops.nemo_kit.folder("EXEC_DEFAULT", do="NEW"); k = C.object; i, j = pose(k, "blur", rayon=20), pose(k, "shadow"); precomp.settle(sc); C.view_layer.update()
    fins = lambda: [g for g in groupes(o) if "fin" in g]; ok("le flou d'un dossier est fin sur ses calques", len(fins()) == 1, groupes(o))
    sous = lambda: [n for n in bpy.data.node_groups if n.name.startswith("AK Dossier · ") and any(x.type == "BLUR_ATTRIBUTE" for x in n.nodes)]; ok("et son ombre aussi", len(sous()) == 1)
    qualite(k, i, "blur", 0); qualite(k, j, "shadow", 0); precomp.settle(sc); C.view_layer.update(); ok("en ancienne qualité, tout suit", not fins() and not sous(), (groupes(o), sous()))

def posee():
    """L'ombre ne change pas la matière du calque : la compo du dessus doit voir quand même que sa qualité a changé"""
    from bl_ext.user_default.nemo_kit import comp_layer as cl
    for kind in ("blur", "shadow"):
        A, _o = neuf("RECT"); B, o = neuf("RECT"); i = pose(o, kind); C.window.scene = A; bpy.data.objects.remove(_o); cl.place(C, B); precomp.settle(A); C.view_layer.update()
        fin = lambda: [any("fin" in g for g in groupes(x)) for x in A.objects if x.get("ak_fx")]; ok(f"une compo posée montre le flou fin : {kind}", fin() == [True], fin())
        C.window.scene = B; qualite(o, i, kind, 0); C.window.scene = A
        while cl.follow(): pass                         # ce que fait l'interface un instant après chaque action
        cl.settle(A); C.view_layer.update(); ok(f"et suit la qualité changée dans la compo d'origine : {kind}", fin() == [False], fin())

def degrade():
    """Un dégradé garde le cadre du calque : le flou ne l'étire pas avec son halo"""
    sc, o = neuf("RECT"); pose(o, "ramp"); a = vue(sc, "degrade_net", (.46, .4, .54, .6)); i = pose(o, "blur", rayon=80); b = vue(sc, "degrade_fin", (.46, .4, .54, .6)); e = float(np.abs(a - b).max()); ok("sous un flou fin, le milieu du dégradé ne bouge pas", np.ptp(a) > .1 and e < .03, (float(np.ptp(a)), e))
    qualite(o, i, "blur", 0); e = float(np.abs(a - vue(sc, "degrade_ancien", (.46, .4, .54, .6))).max()); ok("en ancienne qualité, il s'étire comme avant", e > .03, e)

def reglage():
    sc, o = neuf(); i = pose(o, "blur"); noms = lambda x, k="blur": [q[0] for q in fx_pile.params(k, x, 1)]; ok("la qualité se règle sur un calque", "qualite" in noms(o)); ok("et n'a pas de clé", not any("qualite" in p for p in fx_pile.paths(o)), fx_pile.paths(o))
    bpy.ops.nemo_kit.add_layer(kind="ADJUST"); a = C.object; pose(a, "blur"); pose(a, "glow"); ok("pas sur un calque d'effets, déjà fin", noms(a) == ["rayon"] and "qualite" not in noms(a, "glow"), (noms(a), noms(a, "glow")))

for f in [globals()[n] for n in (os.environ.get("PARTIE") or "forme,photo_,ordre,ancien,dossier,posee,degrade,reglage").split(",")]:
    try: f()
    except Exception: print("RESULTAT ECHEC", f.__name__, traceback.format_exc())
print("FIN")
