"""Export Rive : de petites compos rendues par Blender, puis dessinées par la commande « rive » aux mêmes instants, et superposées. Sans cette commande, seul le projet écrit est relu. Une partie par lancement"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from svg_banc import *
from bl_ext.user_default.nemo_kit import build2d, comp, export_rive, expr_commandes, export_rive_cles as cles, folder_time, footage, mattes, paint, pen_points, precomp, text_prets, text_range, trace
import math, xml.etree.ElementTree as ET
W, BLEU, ROUGE, NOIR, quoi = (1, 1, 1), (.1, .4, .9), (.9, .12, .08), (0, 0, 0, 1), os.environ.get("PARTIE", "")
DR = os.path.join(OUT, "rive"); os.makedirs(DR, exist_ok=True); RIVE = export_rive.tool()
def r(nom, px, py, forme="RECT", e=.2, c=BLEU):
    o = new(forme, nom, px, py, c); o.scale = (e, e, 1); return o
def pick(*L):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; C.view_layer.objects.active = L[0]
def dossier(nom, *L):
    pick(*L); bpy.ops.nemo_kit.folder("EXEC_DEFAULT", do="NEW"); k = next(o for o in sc.objects if "ak_ctl" in o and not o.get("vu")); k["vu"] = 1; c = precomp.folder(k); c.name = nom; return k, c
def cle(o, path, *K, i=-1, mode=None):
    """Des clés : (image, valeur), …"""
    for f, v in K:
        if path.startswith("["): o[path[2:-2]] = v
        elif i < 0: setattr(o, path, v)
        else: getattr(o, path)[i] = v
        o.keyframe_insert(path, index=i, frame=f)
    if mode:
        for fc in export_rive.export_svg.T().curves_of(o):
            if fc.data_path == path and (i < 0 or fc.array_index == i):
                for k in fc.keyframe_points: k.interpolation = mode
def ecrit(nom, **q):
    """Le projet Rive de la compo courante → (dossier, texte, export)"""
    d = os.path.join(DR, nom); shutil.rmtree(d, ignore_errors=True); e, n = export_rive.export(C, d, **q); t = open(os.path.join(d, "scene.rml"), encoding="utf-8").read() if n else ""
    print("DIT", nom, export_rive.told(e), "|", e.count, "calques", e.keys, "clés", len(t)); ET.fromstring(t.encode()); return d, t, e
def capture(d, F):
    """Dessine ces images d'une seule traite → ce que « rive » dit de travers, ou rien"""
    L, at, fps = [], 0, sc.render.fps / sc.render.fps_base
    for f in F:
        ms = round((f - sc.frame_start) / fps * 1000) + 1; L += [f"advance {ms - at}ms"] if ms > at else []; L.append(f"screenshot {d}_{f}_rive.png"); at = ms
    x = subprocess.run([RIVE, d, "--commands"], input="\n".join([*L, "quit", ""]), capture_output=True, text=True, timeout=60); s = x.stdout + x.stderr
    return "" if "0 errors, 0 warnings" in s and all(os.path.exists(f"{d}_{f}_rive.png") for f in F) else s[-600:]
def compare(nom, F, moyen=.6, gros=.002, **q):
    sc.frame_set(sc.frame_current); avant = etat(); d, t, e = ecrit(nom, **q); apres = etat(); ok(nom + " : la compo est rendue telle quelle", apres == avant, [(x, y) for x, y in zip([*avant[:4], *avant[4]], [*apres[:4], *apres[4]]) if x != y])
    if not RIVE: print("A PART", nom, "| commande « rive » absente, rien à comparer", flush=True); return t, e
    sc.eevee.taa_render_samples = 32; mal = capture(d, F); ok(nom + " : construit sans erreur ni alerte", not mal, mal)
    for f in F if not mal else ():
        rendu(f"rive/{nom}_{f}", f); a, b = (pixels.read_png(f"{d}_{f}{x}.png")[..., :3] * 255 for x in ("", "_rive"))
        if a.shape != b.shape: ok(f"{nom} {f} : même taille", False, (a.shape, b.shape)); continue
        g = np.maximum(loin(a, b), loin(b, a)); m, k = float(g.mean()), float((g > 24).mean()); pixels.png(f"{d}_{f}_ecart.png", np.dstack([np.clip(g * 4, 0, 255)] * 3).astype(np.uint8))
        ok(f"{nom}, image {f} : superposé", m <= moyen and k <= gros, f"écart {m:.3f}/255, pixels faux {100 * k:.3f} %, pire {g.max():.0f}")
    return t, e
def etat(): return sc.frame_current, len(bpy.data.scenes), len(bpy.data.objects), len(bpy.data.meshes), [(o.name, o.hide_viewport, o.hide_get(), [m.show_viewport for m in o.modifiers]) for o in sc.objects]
def keys(t, p): return [len(k.findall("*")) for k in ET.fromstring(t.encode()).iter("KeyedProperty") if k.get("propertyKey") == str(p)]
if quoi == "formes":
    compo(480, 270, W); r("Carré", -170, 70, c=ROUGE); o = r("Ovale", -60, 70, "ELLIPSE"); o.scale = (.3, .2, 1); o.rotation_euler.z = .4
    eff(r("Trait", 50, 70, "ELLIPSE"), "stroke", largeur=40, couleur=NOIR); eff(r("Vif", 170, 70, c=(.9, .6, .1)), "stroke", largeur=40, joint=1, place=1, couleur=(0, 0, .5, 1))
    r("Titre", -150, -60, "TEXT", .5, (0, 0, 0)); eff(r("Tirets", 20, -60, "ELLIPSE"), "stroke", largeur=24, tiret=60, vide=40, tdecal=20, bout=1, couleur=NOIR); g = new("GRADIENT", "Dégradé", 160, -70); g.scale = (.2, .2, 1)
    t, e = compare("formes", [0]); ok("rectangle, ovale et tracé restent ce qu'ils sont", "<Rectangle" in t and "<Ellipse" in t and "<CubicDetachedVertex" in t); ok("rien de cuit, rien de perdu", not e.cooked and not e.lost and not e.near, (e.cooked, e.near, e.lost))
    from bl_ext.user_default.nemo_kit import fx, lettres; compo(480, 270, W); o = r("styles", 0, 0, "TEXT", .8, (0, 0, 0)); o.data.body = "Styles"; lettres.dress(o, (0, 1, 2), color=(1, .1, .1), size=160); lettres.dress(o, (4,), color=(.1, .4, 1), size=60); fx.rebuild(o); C.view_layer.update()
    t, e = compare("styles", [0]); ok("plusieurs styles : trois couleurs, rien de perdu", not e.lost and t.count("<SolidColor") >= 3, (e.cooked, e.near, e.lost))
if quoi == "cles":
    compo(480, 270, W); a = r("Balle", -180, 80, "ELLIPSE", .15, ROUGE); cle(a, "location", (0, (-1.8, .8, 0)), (20, (1.8, .8, 0)), (45, (0, .3, 0))); b = r("Bras", -120, -20, e=.2); cle(b, "rotation_euler", (0, 0.0), (30, 2.2), i=2); cle(b, "scale", (5, (.2, .2, 1)), (25, (.3, .12, 1)), mode="LINEAR")
    m = r("Main", 60, 0, "ELLIPSE", .5, (.1, .7, .3)); m.parent = b; m.location = (1.5, 0, 0); m["ak_ordre"] = 0; p = r("Saute", 150, -80, e=.12, c=(.5, .1, .7)); cle(p, "location", (0, (1.5, -.8, 0)), (12, (1.9, -.8, 0)), (30, (1.5, -.3, 0)), mode="CONSTANT")
    q = r("Brève", 60, -90, e=.1, c=NOIR[:3]); q.ak_duree = True; q.ak_entree, q.ak_sortie = 10, 30; t, e = compare("cles", [0, 7, 13, 22, 33, 48], moyen=.6)
    ok("les clés restent les siennes : 3 sur x, pas une par image", max(keys(t, 13)) <= 3 and not e.cooked, (keys(t, 13), e.cooked))
if quoi == "couleurs":
    compo(480, 270, W); a = r("Vire", -170, 70, c=ROUGE); n = next(n for n in a.active_material.node_tree.nodes if n.type == "RGB"); T_ = n.id_data
    for f, c in ((0, (*ROUGE, 1)), (30, (.05, .2, .9, 1))): n.outputs[0].default_value = c; n.outputs[0].keyframe_insert("default_value", frame=f)
    b = r("Fond", -60, 70); cle(b, '["ak_opacite"]', (0, 100.0), (25, 20.0)); d = r("Coupe", 60, 70, "ELLIPSE"); i = eff(d, "trim"); eff(d, "stroke", largeur=50, fond=0, couleur=NOIR); cle(d, f'["fx{i}_fin"]', (0, 0.0), (40, 100.0)); eff(r("Rampe", 170, 70), "ramp", angle=30)
    k, c = dossier("Groupe", r("Un", -160, -70, c=ROUGE), r("Deux", -130, -80, "ELLIPSE", c=(.1, .6, .2))); cle(k, '["ak_opacite"]', (0, 100.0), (30, 40.0)); cle(k, "location", (0, tuple(k.location)), (40, (k.location.x + 1, k.location.y, 0)))
    o = r("Mult", 130, -70, c=(.9, .8, .1)); p = r("Dessous", 110, -80, c=(.2, .7, .9)); t, e = compare("couleurs", [0, 9, 20, 35], moyen=.8); ok("couleur, opacité et tracé partiel en clés", keys(t, 37) and keys(t, 18) and keys(t, 115) == [2] and not e.cooked, (keys(t, 37), keys(t, 18), keys(t, 115), e.cooked))
if quoi == "traces":
    compo(480, 270, W); o = r("Forme", -150, 50, "ELLIPSE", .3, ROUGE); trace.key(o, 0)
    for f, d in ((20, 1.2), (40, -.6)):
        sc.frame_set(f); P = pen_points.read(o.data); P[0]["pts"][0][0].x += d; P[0]["pts"][1][0].y += d / 2; pen_points.write(o.data, P); trace.key(o, f)
    t1 = r("Lettres", 60, 70, "TEXT", .35, NOIR[:3]); t1.data.body = "Nemo"; i = eff(t1, "texte"); text_prets.set_use(t1, i, ["t_y", "t_rot"]); [fx.set_param(t1, i, text_range.SPEC[k], v) for k, v in (("t_y", 80.0), ("t_rot", 40.0), ("t_haut", 60.0))]; fx.rebuild(t1); cle(t1, f'["fx{i}_t_debut"]', (0, 0.0), (30, 100.0)); w = r("Vague", -100, -90, e=.25); i = eff(w, "wave", hauteur=40, largeur=200); cle(w, f'["fx{i}_phase"]', (0, 0.0), (45, 200.0))
    z = r("Coins", 120, -70, e=.25, c=(.2, .7, .4)); eff(z, "corner", rayon=80); sc.frame_set(0); t, e = compare("traces", [0, 10, 20, 31, 44], moyen=.8, gros=.004); ok("tracé animé : des sommets à clés, pas des images", keys(t, 24) and max(keys(t, 24)) <= 6, keys(t, 24)[:8]); ok("texte animé et vague : dits image par image", len(e.cooked) == 1 and "<Solo" in t, e.cooked)
if quoi == "dessin":
    compo(480, 270, W); o = paint.new_layer(C, "Dessin"); lay = o.data.layers[0]; first = lay.frames[0].frame_number
    for n, f in enumerate((first, first + 12, first + 24)):
        d = (lay.frames[0] if not n else lay.frames.new(f)).drawing; d.add_strokes([40, 30])
        for j, s in enumerate(d.strokes):
            m = len(s.points)
            for i, p in enumerate(s.points):
                u = i / (m - 1); p.position = (-1.6 + 3.2 * u, .5 + .4 * math.sin(u * 9 + n), 0) if j == 0 else (n * .8 - .8 + math.cos(u * 6.28) * .4, -.7 + math.sin(u * 6.28) * .3, 0); p.radius = .02 + .08 * math.sin(u * 3.14) if j == 0 else .04; p.opacity = 1; p.vertex_color = (.9, .2, .1, 1) if j else (.05, .1, .3, 1)
            s.cyclic = j == 1
    C.view_layer.update(); t, e = compare("dessin", [0, 8, 16, 30], gros=.004); ok("trois dessins : trois états", len(re.findall(r'name="(?:État|State|状态) \d', t)) == 3)
if quoi == "caches":
    im = np.zeros((60, 80, 4), np.uint8); im[..., 3] = 255; im[:, :, 0] = np.linspace(0, 255, 80)[None]; im[:, :, 1] = np.linspace(0, 255, 60)[:, None]; pixels.png(DR + "/mire.png", im)
    compo(480, 270, W); footage.add_image(C, DR + "/mire.png"); o = C.object; o.name = "Mire"; o.location = (-1.7, .7, 0); cle(o, "rotation_euler", (0, 0.0), (30, .6), i=2)
    def cache(px, py, forme="ELLIPSE", inv=False):
        f, m = r("Fond", px, py, c=(.1, .5, .9)), r("Cache", px + 15, py + 10, forme, .15, (.9, .9, .2)); mattes.give(C, f, m, "ALPHA", inv); return f, m
    f, m = cache(-40, 70); cle(m, "location", (0, tuple(m.location)), (30, (m.location.x - .5, m.location.y, 0))); cache(80, 70, inv=True); cache(180, 70, "TEXT")
    p = r("Expression", -170, -70, e=.15, c=ROUGE); expr_commandes.put(p, "location", "[value[0] + Math.sin(time * 4) * 60, value[1]]"); a = r("Penché", 20, -70, c=(.1, .6, .3)); b = r("Biais", 20, -70, "ELLIPSE", .5, (.9, .8, .1)); b.parent = a; b.location = (0, 0, 0); a.scale = (.4, .15, 1); cle(b, "rotation_euler", (0, 0.0), (40, 2.0), i=2)
    x = r("Dessus", 150, -70, c=(.5, .1, .7)); y = r("Entre", 165, -60, "ELLIPSE", .15, ROUGE); z = r("Lié", 180, -50, e=.6, c=NOIR[:3]); z.parent = x; z.location = (.8, .8, 0)
    t, e = compare("caches", [0, 11, 22, 36], moyen=.8, gros=.003); ok("découpes, image et règle d'ordre", t.count("<ClippingShape") == 3 and "<ImageAsset" in t and "<DrawTarget" in t, (t.count("<ClippingShape"), "<DrawTarget" in t)); ok("expression relevée, avec peu de clés", any("Expression" in v for v in e.cooked.values()) and max(keys(t, 13)) < 14, (e.cooked, keys(t, 13)))
if quoi == "masques":                                     # deux masques dessinés sur chaque calque ; Rive ne sait que garder le dedans ou le dehors d'un tracé
    from bl_ext.user_default.nemo_kit import export_rive_masques
    def deux(px, py, op, premier="ADD", inv=False, nom=None):
        f = r(nom or f"{premier}_{op}", px, py, c=(.1, .5, .9)); a, b = r("a", px - 12, py + 8, e=.12), r("b", px + 14, py - 6, "ELLIPSE", .15); mattes.give(C, f, a, "ALPHA", False, premier, True); mattes.give(C, f, b, "ALPHA", inv, op, True); return f, a, b
    compo(480, 270, W); [deux(px, 75, op) for px, op in zip((-190, -95, 0, 95, 190), ("ADD", "SUB", "INTER", "DIFF", "NONE"))]; f, a, b = deux(-190, -60, "INTER", "SUB"); cle(f, "location", (0, tuple(f.location)), (40, (f.location.x + .3, f.location.y, 0))); deux(-80, -60, "INTER", inv=True); f, a, b = deux(20, -60, "SUB", nom="Tracé qui bouge"); trace.key(b, 0); sc.frame_set(30); P = pen_points.read(b.data)
    for q in P[0]["pts"]:
        for j in range(3): q[j].x -= 1.2
    pen_points.write(b.data, P); trace.key(b, 30); sc.frame_set(0); f, a, b = deux(120, -60, "ADD", nom="Trois"); mattes.give(C, f, r("c", 130, -50, e=.08), "ALPHA", False, "SUB", True); C.view_layer.update()
    t, e = compare("masques", [0, 15, 40], moyen=.8, gros=.003); ok("masques : rien de perdu", not e.lost and not e.cooked, (e.lost, e.cooked)); ok("chaque mode a sa découpe", t.count("<ClippingShape") == 1 + 2 + 2 + 1 + 1 + 2 + 2 + 2 + 2, t.count("<ClippingShape"))
    compo(480, 270, W); f, a, b = deux(-100, 0, "SUB", nom="Enchaînés"); mattes.give(C, f, r("c", -90, 10, e=.08), "ALPHA", False, "ADD", True); g, a, b = deux(100, 0, "SUB", nom="Doux"); b[fx.prop(next(i for i, k, _o in fx.stack(b) if k == "mask"), "doux")] = 40.0; mattes.settle(sc); C.view_layer.update(); d, t, e = ecrit("masques_dits"); ok("ce qui ne passe pas est dit, avec le nom du calque", {k: set(v) for k, v in e.lost.items()} == {export_rive_masques.HARD: {"Enchaînés"}} and [set(v) for v in e.near.values()] == [{"Doux"}] and t.count("<ClippingShape") == 2, (e.lost, e.near))
if quoi == "trois_d":
    comp.setup(sc, 480, 270, 25, 2, W, "3D"); [bpy.data.objects.remove(o) for o in list(sc.objects) if o.type != "CAMERA"]; sc.frame_start = 0; sc.frame_end = 49
    a = r("Loin", -100, 30, c=BLEU); a.location.z = -3; b = r("Près", 60, -20, "ELLIPSE", c=ROUGE); b.location.z = 2; c = r("Tourne", 0, 60, e=.15, c=(.1, .6, .3)); cle(c, "rotation_euler", (0, 0.0), (40, 1.0), i=1)
    for o in (a, b, c): o["ak_3d"] = True
    k = sc.camera; cle(k, "location", (0, tuple(k.location)), (45, (k.location.x + 1.5, k.location.y, k.location.z))); t, e = compare("trois_d", [0, 15, 45], moyen=1.2, gros=.02); ok("la perspective est dite", e.near or e.cooked, (e.cooked, e.near))
if quoi == "importe":                                     # un vrai dessin : dégradés, contours fins, lettres aux tracés qui se recouvrent, cache, calque transparent ; puis des dégradés qui bougent et l'ordre d'un calque à états
    import svg_fabrique; svg_fabrique.ecrire(DR + "/src")
    for n, m, g in (("figma", 1.8, .004), ("illustrator", 1.6, .02)): compo(800, 500, W); bpy.ops.nemo_kit.import_footage("EXEC_DEFAULT", directory=DR + "/src", files=[{"name": n + ".svg"}], how="COMP"); sc.frame_set(1); t, e = compare("importe_" + n, [1], moyen=m, gros=g)
    compo(480, 270, W); a = r("Rampe", -150, 60, e=.3); i = eff(a, "ramp"); cle(a, f'["fx{i}_angle"]', (0, 0.0), (40, 90.0)); b = r("Socle", 80, 50, e=.3, c=(.8, .8, .8)); v = r("Onde", 90, 40, e=.2, c=ROUGE); i = eff(v, "wave", hauteur=40, largeur=200); cle(v, f'["fx{i}_phase"]', (0, 0.0), (45, 200.0)); z = r("Lié", 110, 30, e=.5, c=NOIR[:3]); z.parent = b; z.location = (.6, -.6, 0)
    u = r("Uni", -150, -70); i = eff(u, "fill", couleur=(*ROUGE, 1)); u[f"fx{i}_couleur"] = (*ROUGE, 1); u.keyframe_insert(f'["fx{i}_couleur"]', frame=0); u[f"fx{i}_couleur"] = (0, .6, .2, 1); u.keyframe_insert(f'["fx{i}_couleur"]', frame=30); s = r("Sursaut", 60, -80, e=.12); cle(s, "location", (0, (.6, -.8, 0)), (35, (1.8, -.8, 0)), mode="BACK"); t, e = compare("bouge", [0, 13, 26, 44], moyen=.8, gros=.003); print("DIT", keys(t, 13), keys(t, 37))
if quoi == "compos":                                      # des compos posées dans une autre, avec leurs clés, leur opacité, un cache sur tout un dossier
    from bl_ext.user_default.nemo_kit import comp_layer as cl, folders, layers
    import commun, svg_banc
    def neuve(nom, w, h, fond): s = bpy.data.scenes.new(nom); comp.setup(s, w, h, 25, 2, fond, "2D", 1); C.window.scene = s; return s
    def accorde(): folders.settle(C.scene); layers.sync_stack(C.scene); cl.settle(C.scene); C.view_layer.update()
    compo(480, 270, W); A = C.scene; B = neuve("Logo", 240, 140, W); B.frame_start, B.frame_end = 0, 49; r("Fond posé", 0, 0, forme="SOLID", c=(.9, .8, .2), e=1); o = r("Rond", 100, 40, "ELLIPSE"); eff(o, "stroke", largeur=12, couleur=NOIR); cle(o, "location", (0, (1, .4, 0)), (30, (-1, .4, 0))); r("Mot", -40, -20, "TEXT", .4, (.8, .1, .1)); accorde()
    C.window.scene = A; k = cl.place(C, B); k.location.x = -.8; q = cl.place(C, B); q.location.x, q.location.y = 1.1, .3; cle(q, "rotation_euler", (0, 0.0), (40, .8), i=2); cle(q, "scale", (0, (1, 1, 1)), (40, (.6, .6, 1)))
    accorde(); t, e = compare("compos", [0, 12, 27, 45], moyen=.8, gros=.003); ok("rognées à leur cadre", t.count("<ClippingShape") >= 2 and not e.lost, (t.count("<ClippingShape"), e.lost)); ok("les clés des compos posées restent des clés", not e.cooked and not e.near, (e.cooked, e.near)); k["ak_opacite"] = 50.0; C.view_layer.update(); d, t, e = ecrit("compos_voile"); ok("l'opacité d'une compo posée, que Rive ne sait pas dire en bloc, est signalée", any("opacité d'un dossier en bloc (posée sur chacun de ses calques)" in w for w in e.near), e.near)
    compo(480, 270, W); a, b = r("Va", -150, 40, c=ROUGE), r("Vient", 60, -40, "ELLIPSE"); cle(a, "location", (0, (-1.5, .4, 0)), (40, (1.5, .4, 0))); cle(b, "rotation_euler", (0, 0.0), (30, 1.0), i=2); b.scale = (.3, .15, 1); k, c = dossier("Lent", a, b); folder_time.on(k, sc, [(0, 0), (20, 30), (49, 5)]); compare("remappe", [0, 10, 20, 38], moyen=.8, gros=.003)
    compo(480, 270, W); k, c = dossier("Groupe", r("Un", -60, 20, c=ROUGE), r("Deux", 0, -20, "ELLIPSE", .3, (.1, .6, .2)), r("Trois", 70, 10, e=.15)); m = r("Trou", 10, 0, "ELLIPSE", .3); cle(k, "rotation_euler", (0, 0.0), (40, 1.2), i=2); mattes.give(C, k, m, "ALPHA", False); compare("groupe", [0, 14, 40], moyen=.8, gros=.003)
if quoi == "restes":
    compo(480, 270, W); eff(r("Flou", -150, 60), "blur", rayon=60); eff(r("Ombre", 0, 60, c=ROUGE), "shadow", distance=60); new("ADJUST", "Réglage"); eff(bpy.data.objects["Réglage"], "bright", lum=20); sc.render.use_motion_blur = True; r("Net", 150, 60); d, t, e = ecrit("restes"); s = export_rive.told(e)
    ok("tout ce qui manque est dit", len(e.lost) >= 4 and {"Flou"} <= {n for v in e.lost.values() for n in v}, s); ok("les calques sont là quand même", t.count("<Rectangle") >= 3)
    F = os.path.join(DR, "occupe"); os.makedirs(F, exist_ok=True); open(os.path.join(F, "a.txt"), "w").write("x"); ex = lambda **q: bpy.ops.nemo_kit.rive("EXEC_DEFAULT", riv=False, **q)
    ok("un dossier occupé n'est pas touché", ex(filepath=F) == {"CANCELLED"} and os.listdir(F) == ["a.txt"]); G = os.path.join(DR, "bouton"); shutil.rmtree(G, ignore_errors=True); ok("la commande écrit le projet", ex(filepath=G) == {"FINISHED"} and sorted(os.listdir(G)) == ["rive.yaml", "scene.rml"], sc.get("ak_web_dit")); ok("et peut le réécrire", ex(filepath=G) == {"FINISHED"})
    tool, export_rive.tool = export_rive.tool, lambda: None; bpy.ops.nemo_kit.rive("EXEC_DEFAULT", filepath=G); ok("sans la commande « rive » : dit clairement", ".riv" in sc["ak_web_dit"] and "CLI" in sc["ak_web_dit"], sc["ak_web_dit"][:200]); export_rive.tool = tool
    if os.name == "posix":                                # une fausse commande « rive » : la vraie prend une publication sur le quota d'un compte, jamais dans un essai
        X = os.path.join(DR, "rive_faux"); export_rive.tool = lambda: X
        def faux(corps): open(X, "w").write("#!/bin/sh\n" + corps + "\n"); os.chmod(X, 0o755); bpy.ops.nemo_kit.rive("EXEC_DEFAULT", filepath=G); return sc["ak_web_dit"]
        w = faux('mkdir -p "$1/build"; echo riv > "$1/build/bouton.riv"'); ok("le fichier .riv est fait", ".riv" in w and "build" in w and "CLI" not in w, w[:160])
        L = [faux(f"exit {n}") for n in (3, 7, 8, 9, 10)] + [faux("echo 'scene.rml:3 error truc' >&2; exit 1")]; ok("chaque refus de Rive a sa phrase, l'ancien .riv ne passe pas pour le nouveau", len(set(L)) == 6 and "login" in L[0] and "truc" in L[-1] and not os.path.exists(G + "/build/bouton.riv"), [q[-90:] for q in L]); export_rive.tool = tool
    pick(bpy.data.objects["Net"]); ex(filepath=G, what="PICKED"); ok("calques choisis seulement", open(G + "/scene.rml", encoding="utf-8").read().count("<Rectangle") == 1); compo(480, 270, W); ok("compo vide : on le dit", ex(filepath=G + "2") == {"CANCELLED"} and not os.path.exists(G + "2"))
print("FIN", quoi)
