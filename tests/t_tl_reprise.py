"""Anciens projets : fabrique (PARTIE=fait), relit (PARTIE=lit), annexe et lie (PARTIE=ajoute).   (renomme : laisser)"""
import json, os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
QUOI = os.environ.get("PARTIE", "fait"); OUT = os.environ["S"] + "/out/reprise"; os.makedirs(OUT, exist_ok=True); os.environ["AK_OUT"] = OUT
from commun import *
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, folders, fx, layers, mattes, precomp, tl_data, tl_reprise, tl_vue, units
class _O:                                               # relu à chaque fois : la liste d'un projet fermé fait planter Blender
    def __getattr__(self, n): return getattr(bpy.data.objects, n)
    def __getitem__(self, n): return bpy.data.objects[n]
    def __iter__(self): return iter(bpy.data.objects)
T = units.T(); O = _O(); C = bpy.context
IM = (1, 12, 20, 21, 40, 41)
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=1):
    bpy.ops.nemo_kit.add_layer(kind=k, color=color); o = bpy.context.object; o.name = name; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def photo(nom):
    import commun; commun.sc = bpy.context.scene
    out = []
    for f in IM: p = rendu(f"{nom}_{f}", f); out.append([p(x, y) for x in range(6, 480, 12) for y in range(6, 270, 12)])
    return out
def ecart(a, b): return max(max(abs(u - v) for u, v in zip(p, q)) for i, j in zip(a, b) for p, q in zip(i, j))
def etat():
    """Tout ce que la timeline sait du projet"""
    s = bpy.context.scene; s.frame_set(12); d = {}
    for o in sorted(s.objects, key=lambda o: o.name):
        q = {k: getattr(o, k) for k in tl_data.OBJECT}; q["ak_teinte"] = [round(v, 4) for v in q["ak_teinte"]]
        q["ak_opacite"] = round(o.get("ak_opacite", -1), 3); q["exprs"] = o.get("ak_exprs", ""); q["courbes"] = sorted((fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in T.curves_of(o))
        q["pilotes"] = sorted([c.data_path, c.is_valid, sorted(t.data_path for v in c.driver.variables for t in v.targets)] for c in (o.animation_data.drivers if o.animation_data else ())); q["cache"] = [o.hide_render, o.hide_viewport, o.display_type]
        d[o.name] = q
    d["dossiers"] = {c.name: c.ak_ouvert for c in s.collection.children_recursive}; d["scene"] = [s.ak_timeline]
    d["noeuds"] = {m.name: sorted(n.name for n in m.node_tree.nodes) for m in bpy.data.materials if m.node_tree and m.name != "Material"}; d["actions"] = sorted((a.name, sorted(fc.data_path for l in a.layers for st in l.strips for b in st.channelbags for fc in b.fcurves)) for a in bpy.data.actions)
    return json.loads(json.dumps(d))
def differe(a, b, p=""):
    if isinstance(a, dict) and isinstance(b, dict): return [x for k in sorted({*a, *b}) for x in differe(a.get(k), b.get(k), p + "/" + k)]
    return [] if a == b else [(p, a, b)]
if QUOI == "fait":
    import ancien
    compo(); sc.frame_start, sc.frame_end = 1, 50; sc.ak_timeline = True
    f = lay("SOLID", "Fond", (.1, .1, .3)); a = lay("RECT", "Plage", (1, 0, 0), x=-1.7, y=.8, s=.12); T.give_span(a, sc); T.set_span(a, 21, 40)
    b = lay("RECT", "Ferme", (0, 1, 0), x=-1.2, y=.8, s=.12); b.ak_visible = False
    c = lay("ELLIPSE", "Anime", (1, 1, 0), x=-.6, y=.8, s=.12); T.prepare_opacity(c)
    for q, v in ((1, 0), (30, 100)): c["ak_opacite"] = float(v); c.keyframe_insert('["ak_opacite"]', frame=q)
    T.show(c, ['["ak_opacite"]', "location"]); c.ak_separe = "location\n"; c.ak_teinte, c.ak_teinte_choisie = (.2, .9, .4), True
    d = lay("RECT", "Nla", (0, 1, 1), x=0, y=.8, s=.12); T.prepare_opacity(d)
    for q, v in ((1, 100), (10, 20)): d["ak_opacite"] = float(v); d.keyframe_insert('["ak_opacite"]', frame=q)
    act = d.animation_data.action; tr = d.animation_data.nla_tracks.new(); st = tr.strips.new("bande", 5, act); st.action_slot = act.slots[0]; d.animation_data.action = None
    e = lay("RECT", "Partage", (1, 0, 1), x=.6, y=.8, s=.12); T.prepare_opacity(e); e.animation_data_create(); e.animation_data.action = c.animation_data.action; e.animation_data.action_slot = c.animation_data.action.slots[0]
    g = lay("RECT", "Fente2", (1, .5, 0), x=1.2, y=.8, s=.12); T.prepare_opacity(g); g.animation_data_create(); act = c.animation_data.action; sl = act.slots.new("OBJECT", "deux"); g.animation_data.action = act; g.animation_data.action_slot = sl
    for q, v in ((1, 80), (30, 30)): g["ak_opacite"] = float(v); g.keyframe_insert('["ak_opacite"]', frame=q)
    h = lay("RECT", "Dedans", (1, 1, 1), x=-1.6, y=-.4, s=.15); c1 = folders.new(C, [h], "Petit"); k1 = precomp.ctl(c1); T.ensure_opacity(k1); k1["ak_opacite"] = 50.0; c2 = folders.new(C, [c1], "Grand"); k2 = precomp.ctl(c2); T.ensure_opacity(k2); k2["ak_opacite"] = 50.0; c2.ak_ouvert = False; T.give_span(k2, sc); T.set_span(k2, 1, 40)
    m = lay("ELLIPSE", "Cache", x=-.6, y=-.4, s=.12); r = lay("RECT", "Decoupe", (1, 1, 1), x=-.6, y=-.4, s=.18); T.prepare_opacity(m); m["ak_opacite"] = 60.0; mattes.give(C, r, m); T.give_span(m, sc); T.set_span(m, 1, 20)
    x = lay("RECT", "Effets", (1, .3, .3), x=.5, y=-.4, s=.15); T.prepare_opacity(x); x["ak_opacite"] = 50.0; fx.add(C, x, "shadow"); fx.add(C, x, "stroke")
    z = lay("RECT", "Exprime", (1, 1, 1), x=1.4, y=-.4, s=.15); T.prepare_opacity(z); expr_commandes.put(z, units.OPA, "time * 50 + 10")
    w = lay("RECT", "Masque", (1, 1, 1), x=2, y=.8, s=.12); w.hide_render = w.hide_viewport = True
    n = lay("ADJUST", "Reglage"); fx.add(C, n, "invert"); T.give_span(n, sc); T.set_span(n, 40, 50)
    folders.settle(sc); layers.sync_stack(sc); T.refresh_visibility(sc); T.pick(C, []); sc.frame_set(12)
    ims = photo("neuf"); json.dump([etat(), ims], open(OUT + "/avant.json", "w")); sc.frame_set(12); T.refresh_visibility(sc)
    ok("le projet montre quelque chose", len({tuple(p) for p in ims[2]}) > 6, len({tuple(p) for p in ims[2]})); ok("expression en place", "ak_opacite" in z.get("ak_exprs", ""), z.get("ak_exprs"))
    ancien.age(OUT + "/vieux.blend"); L = [(k, o.name) for o in O for k in [*o.keys(), *(o.bl_system_properties_get() or {}).keys()] if k.startswith("ae_timeline_")]
    ok("anciennes données posées", len({k for k, _n in L}) >= 11, sorted({k for k, _n in L})); ok("plus aucune nouvelle", not any("ak_opacite" in o or o.is_property_set("ak_ordre") for o in O))
if QUOI == "lit":
    av, ims = json.load(open(OUT + "/avant.json"))
    bpy.ops.wm.open_mainfile(filepath=OUT + "/vieux.blend"); sc = bpy.context.scene
    ok("hors de sa durée à l'enregistrement : marque reprise", tl_vue.HID in O["Plage"]); ok("AE Timeline éteinte dans la scène", (sc.bl_system_properties_get() or {}).get("ae_timeline_show_bars") in (0, False))
    ap = etat(); D = differe(av, ap); ok("toutes les données sont là", not D, D[:6])
    ph = photo("repris"); ok("même image, six moments", ecart(ims, ph) <= 1, [ecart([a], [b]) for a, b in zip(ims, ph)])
    sc.frame_set(21); ok("il réapparaît à son entrée, comme avant", not O["Plage"].hide_render and not O["Plage"].hide_viewport and O["Plage"].display_type == "TEXTURED", O["Plage"].display_type); ok("masqué à la main : le reste", O["Masque"].hide_render)
    ok("anciennes valeurs laissées en place", "ae_timeline_opacity" in O["Anime"])
    for i in (1, 2):
        bpy.ops.wm.save_as_mainfile(filepath=OUT + f"/repris{i}.blend", check_existing=False); bpy.ops.wm.open_mainfile(filepath=OUT + f"/repris{i}.blend"); sc = bpy.context.scene
        D = differe(ap, etat()); ok(f"enregistré, rouvert ({i}) : rien ne bouge", not D, D[:4])
    O["Anime"].ak_entree = 7; O["Nla"]["ak_opacite"] = 33.0; tl_reprise.run(); ok("une valeur d'aujourd'hui n'est jamais écrasée", O["Anime"].ak_entree == 7 and O["Nla"]["ak_opacite"] == 33)
    for n in ("ae_timeline_opacity",): ok("matière : montage renommé, pas doublé", all(sum(q.name.startswith("AK_Opacite") for q in m.node_tree.nodes) in (0, 3) for m in bpy.data.materials if m.node_tree))
if QUOI == "nu":                                        # ancien projet repris, enregistré, puis rendu par un Blender sans rien
    import subprocess, commun
    av, ims = json.load(open(OUT + "/avant.json")); bpy.ops.wm.open_mainfile(filepath=OUT + "/vieux.blend"); bpy.context.scene.frame_set(12); bpy.ops.wm.save_as_mainfile(filepath=OUT + "/nu.blend", check_existing=False)
    open(OUT + "/nu.py", "w").write(f"import bpy; s = bpy.context.scene; im = s.render.image_settings; im.media_type = 'IMAGE'; im.file_format = 'PNG'; im.color_mode = 'RGBA'\nfor f in {IM}: s.frame_set(f); s.render.filepath = '{OUT}/nu_' + str(f) + '.png'; bpy.ops.render.render(write_still=True)")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = OUT + "/vide"; os.makedirs(OUT + "/vide", exist_ok=True)
    x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--disable-autoexec", OUT + "/nu.blend", "--python", OUT + "/nu.py"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=90 * 2 * float(os.environ.get("LENT", 1))); open(OUT + "/nu.log", "w").write(x.stdout + x.stderr); E = []
    for f, a in zip(IM, ims):
        i = bpy.data.images.load(f"{OUT}/nu_{f}.png"); i.colorspace_settings.name = "Non-Color"; p = list(i.pixels); w = i.size[0]; E.append(max(abs(round(p[(y * w + x_) * 4 + c] * 255) - v[c]) for (x_, y), v in zip([(x_, y) for x_ in range(6, 480, 12) for y in range(6, 270, 12)], a) for c in range(4)))
    ok("ancien projet repris, puis rendu sans le kit : même image, six moments", max(E) <= 1, E)
if QUOI == "deux":                                      # AE Timeline encore allumée à côté : ses propriétés sont déclarées
    import ancien
    for cls, L in ancien.P.items():
        for k, v in L.items(): setattr(cls, ancien.OLD + k, v)
    av, ims = json.load(open(OUT + "/avant.json")); bpy.ops.wm.open_mainfile(filepath=OUT + "/vieux.blend"); sc = bpy.context.scene
    ok("les deux côte à côte : mêmes données", not (D := differe(av, etat())), D[:5]); ok("son affichage est éteint, pas le nôtre", not getattr(sc, ancien.OLD + "show_bars") and sc.ak_timeline)
if QUOI == "ajoute":
    av, ims = json.load(open(OUT + "/avant.json")); compo()
    with bpy.data.libraries.load(OUT + "/vieux.blend") as (src, dst): dst.objects = ["Plage", "Anime"]
    for o in dst.objects: sc.collection.objects.link(o)
    tl_reprise._joined(); a = O["Plage"]; ok("annexé par script puis repris", (a.ak_entree, a.ak_sortie, a.ak_duree) == (21, 40, True) and "ak_opacite" in O["Anime"], (a.ak_entree, a.ak_sortie)); ok("sa courbe d'opacité aussi", [fc.data_path for fc in T.curves_of(O["Anime"])] == ['["ak_opacite"]'], [fc.data_path for fc in T.curves_of(O["Anime"])])
    bpy.ops.wm.append(directory=OUT + "/vieux.blend/Object/", filename="Fente2"); a = O.get("Fente2"); ok("annexé par le menu : repris tout seul", a and "ak_opacite" in a and T.curves_of(a)[0].data_path == '["ak_opacite"]', a and list(a.keys()))
    
    with bpy.data.libraries.load(OUT + "/vieux.blend", link=True) as (src, dst): dst.collections = [n for n in src.collections if "Petit" in n][:1]; print("LIE", list(src.collections))
    sc.collection.children.link(dst.collections[0]); tl_reprise._joined(); L = [o for o in O if o.library]; ok("lié : laissé tel quel, sans erreur", L and not any(tl_reprise.MARK in o for o in L), [o.name for o in L]); p = rendu("lie", 12); ok("et il se voit", any(p(x, y)[0] > 40 for x in range(0, 480, 8) for y in range(0, 270, 8)))
    from bl_ext.user_default.nemo_kit import presets, kbar, scripts
    d = presets.folder(); os.makedirs(d, exist_ok=True); f = os.path.join(d, "Essai ancien.json"); open(f, "w").write(json.dumps({"keys": [['["ae_timeline_opacity"]', 0, []]], "op": "ae_timeline.easy_ease"})); q = presets.get("Essai ancien"); os.remove(f)
    ok("préréglage d'avant, traduit à la lecture", q == {"keys": [['["ak_opacite"]', 0, []]], "op": "nemo_kit.ease"}, q)
    f = OUT + "/toolbars.json"; json.dump({"toolbars": [{"name": "Vieille", "buttons": []}], "x": "ae_timeline.layer_to_cti"}, open(f, "w")); ok("barre KBar d'avant lisible", kbar.read(f)[0][0] == "Vieille")
    ok("commande traduite", tl_reprise.words("bpy.ops.ae_timeline.layer_to_cti(mode='MOVE_IN')") == "bpy.ops.nemo_kit.layer_edge(mode='MOVE_IN')")
print("FIN")
