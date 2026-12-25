"""Export SVG : chaque cas rendu par Blender, dessiné par Chrome, superposé. Une partie par lancement"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from svg_banc import *
from bl_ext.user_default.nemo_kit import build2d, comp, export_svg, footage, import_svg, mattes, paint, pixels, precomp, svg2d
import math, xml.etree.ElementTree as ET
from contextlib import contextmanager
W, BLEU, NOIR, quoi = (1, 1, 1), (.1, .4, .9), (0, 0, 0, 1), os.environ.get("PARTIE", "")
def r(nom, px, py, k=None, forme="RECT", e=.2, c=BLEU, **q):
    o = new(forme, nom, px, py, c); o.scale = (e, e, 1)
    if k: eff(o, k, **q)
    return o
def pick(*L):
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; C.view_layer.objects.active = L[0]
def dossier(nom, *L):
    pick(*L); bpy.ops.nemo_kit.folder("EXEC_DEFAULT", do="NEW"); k = next(o for o in sc.objects if "ak_ctl" in o and not o.get("vu")); k["vu"] = 1; c = precomp.folder(k); c.name = nom; return k, c
def lu(t): return ET.fromstring(t.encode())
N = "{http://www.w3.org/2000/svg}"
def ids(t): return [e.get("id") for e in lu(t).iter() if e.get("id")]
def propre(nom, t):
    I = ids(t); ok(nom + " : XML juste, identifiants valides et uniques", len(I) == len(set(I)) and all(re.fullmatch(r"[^\W\d][\w.\-]*", i) for i in I), I); ok(nom + " : ni CSS ni script", "<style" not in t and "class=" not in t and all(s in ("isolation:isolate",) or s.startswith("mix-blend-mode:") for s in re.findall(r'style="([^"]*)"', t)))
def tracés(t): return re.findall(r' d="([^"]+)"', t)

if quoi == "formes":
    compo(480, 270, W); r("Carré rouge", -150, 60, c=(1, .05, .02)); b = r("Rond bleu", 0, 40, "stroke", "ELLIPSE", largeur=20, couleur=NOIR); b.scale = (.3, .2, 1); b.rotation_euler.z = .4; c = new("SOLID", "Solide", 140, 60, (.1, .8, .1)); c.scale = (.2, .3, 1)
    t = r("Titre", 0, -60, forme="TEXT", e=.6, c=(0, 0, 0)); g = new("GRADIENT", "Dégradé", -160, -80); g.scale = (.2, .2, 1); t, e = compare("simple"); propre("simple", t)
    I = [i for i in ids(t) if i in ("Carré_rouge", "Rond_bleu", "Solide", "Titre", "Dégradé")]; ok("un groupe par calque, du bas vers le haut", I == ["Carré_rouge", "Rond_bleu", "Solide", "Titre", "Dégradé"], I); ok("vrai nom gardé à côté", 'data-name="Carré rouge"' in t)
    d = next(q for q in tracés(t) if "C" in q); ok("un cercle : quatre vraies courbes", d.count("C") == 4 and "L" not in d, d); ok("rien en image", not e.drawn and not e.lost, (e.drawn, e.lost)); ok("fond de la compo", '<rect id="Arrière-plan"' in t or '<rect id="Background"' in t)
    compo(480, 270, W); r("coins", -190, 80, "corner", rayon=80); r("elargi", -90, 80, "offset", quantite=30, forme="ELLIPSE"); r("pince", 10, 80, "pucker", quantite=60); r("scie", 110, 80, "zigzag", taille=20, cretes=4); r("turb", -190, -60, "turb", quantite=80, taille=200); r("vague", -90, -60, "wave", hauteur=40, largeur=200)
    r("spirale", 10, -60, "twirl", angle=120, rayon=300); r("gonfle", 110, -60, "bulge", hauteur=60, rayon=300); q = r("rep", 180, 20, "repeat", n=4, x=60, y=80, rot=15, ech=90, e=.1); t, e = compare("deformes"); ok("formes déformées : du vecteur", not e.drawn and not e.lost, (e.drawn, e.lost)); ok("coins arrondis : quatre arcs, pas une ligne brisée", (lambda d: 4 <= d.count("C") <= 8 and d.count("L") <= 5)(tracés(t)[0]), tracés(t)[0])
    from bl_ext.user_default.nemo_kit import lettres; compo(480, 270, W); o = r("styles", 0, 0, forme="TEXT", e=.8, c=(0, 0, 0)); o.data.body = "Styles"; lettres.dress(o, (0, 1, 2), color=(1, .1, .1), size=160); lettres.dress(o, (4,), color=(.1, .4, 1), size=60); fx.rebuild(o); C.view_layer.update()
    t, e = compare("styles", moyen=1.2, gros=.006); ok("plusieurs styles : des tracés, trois couleurs, rien en image", not e.drawn and len(set(re.findall(r'fill="(#[0-9a-f]+)"', t))) >= 3, (e.drawn, set(re.findall(r'fill="(#[0-9a-f]+)"', t))))
    compo(480, 270, W); t = r("lettres", -110, 80, forme="TEXT", e=.45); t.data.body = "Lettres"; eff(t, "texte", t_haut=60, t_y=80, t_opacite=20, t_rot=40); o = r("copies", 60, 90, "repeat", e=.08, n=8, x=130, rangs=3, pas_y=130); pick(o); bpy.ops.nemo_kit.fx_add(kind="effector"); i = fx.stack(o)[-1][0]
    for k, v in (("rayon", 40), ("opacite", 50), ("rot", 20)): fx.set_param(o, i, next(p for p in fx.FX["effector"][3] if p[0] == k), v)
    o[fx.prop(i, "zone")].location = (1.2, .7, 0); o = r("trainée", 0, -40, forme="ELLIPSE", e=.1); o.keyframe_insert("location", frame=0); o.location.x = 1.8; o.keyframe_insert("location", frame=20); eff(o, "echo", n=5, delai=3); eff(r("masqué", -160, -70, forme="ELLIPSE"), "mask", opacite=60); sc.frame_set(18)
    a = r("os", -40, -80); a.modifiers.new("Onde", "WAVE").height = 0; compare("copies", moyen=1.2, gros=.006)
if quoi == "traits":
    compo(480, 270, W); B = (0, 0, .5, 1)
    def tri(nom, x, y, ferme=True, **q):
        o = new("RECT", nom, x, y, (.9, .6, .1)); cu = o.data; cu.splines.clear(); s = cu.splines.new("BEZIER"); s.bezier_points.add(2)
        for p, (u, v) in zip(s.bezier_points, ((-40, -30), (40, -30), (0, 40))): p.co = (u / 100, v / 100, 0); p.handle_left_type = p.handle_right_type = "VECTOR"
        s.use_cyclic_u = ferme; eff(o, "stroke", **q); return o
    tri("rond", -180, 60, largeur=14, couleur=B); tri("vif", -80, 60, largeur=14, joint=1, couleur=B); tri("biseau", 20, 60, largeur=14, joint=2, couleur=B); tri("tirets", 120, 60, largeur=8, tiret=16, vide=12, tdecal=5, couleur=B); tri("ouvert", -180, -60, False, largeur=14, bout=1, couleur=B, fond=0)
    tri("carré", -80, -60, False, largeur=14, bout=2, joint=1, couleur=B, fond=0); tri("part", 20, -60, largeur=10, debut=20, fin=70, couleur=B); tri("deg", 120, -60, largeur=14, grad=1, couleur=(1, 0, 0, 1), couleur2=(0, 0, 1, 1), gangle=40)
    t, e = compare("contours"); ok("de vrais contours SVG", t.count("stroke-width=") == 8 and "stroke-dasharray=" in t and 'stroke-linejoin="bevel"' in t and 'stroke-linecap="square"' in t and not e.drawn, t.count("stroke-width="))
    compo(480, 270, W); r("eff", -60, 70, "stroke", "ELLIPSE", largeur=60, effd=40, efff=40, couleur=B); r("dedans", 50, 70, "stroke", largeur=50, place=1, joint=1, couleur=B); r("dehors", 160, 70, "stroke", largeur=50, place=2, couleur=B); r("onde", -180, -60, "stroke", "ELLIPSE", largeur=60, onde=80, ondel=200, couleur=B)
    eff(r("deux", -60, -60, "stroke", largeur=30, couleur=B), "stroke", largeur=80, couleur=(1, 0, 0, 1)); eff(r("trim", 50, -60, "trim", debut=10, fin=60, decal=30), "stroke", largeur=40, couleur=B); eff(r("coin+trait", 160, -60, "corner", rayon=100), "stroke", largeur=40, couleur=B); eff(r("texte", -180, 70, "stroke", "TEXT", e=.3, largeur=20, couleur=B), "trim", fin=100); compare("contours_2", gros=.002)
if quoi == "couleurs":
    compo(480, 270, W); r("deg", -180, 70, "ramp", angle=30); r("deg mêlé", -60, 70, "ramp", angle=90, melange=50); r("uni", 50, 70, "fill", couleur=(1, .5, 0, 1), opacite=60); eff(r("neg", 160, 70, "invert"), "stroke", largeur=30, couleur=NOIR); r("teinte", -180, -60, "hue", teinte=120, sat=-30)
    eff(r("nivs", -60, -60, "levels", ib=30, iw=200, gamma=1.4), "stroke", largeur=30, couleur=(.3, .3, .3, 1)); r("ombre", 50, -60, "shadow", "ELLIPSE", distance=60, lissage=60); t, e = compare("couleurs"); ok("seule l'ombre est une image, et c'est dit", t.count("<image") == 1 and list(e.drawn.values()) == [["ombre"]], e.drawn)
    compo(480, 270, (.05, .05, .1)); r("flou", -160, 60, "blur", rayon=60); r("lueur", 0, 60, "glow", rayon=100, force=100, couleur=(1, .3, 0, 1)); eff(r("les deux", 160, 60, "glow", rayon=100, couleur=(.2, .3, 1, 1)), "shadow", couleur=(1, 1, 1, 1), distance=90, lissage=30); r("volet", -160, -60, "wipe", fin=40, angle=45, doux=20); r("extr", 0, -60, "extrude"); r("txt", 150, -60, "shadow", "TEXT", e=.3, lissage=5, distance=20)
    t, e = compare("images", moyen=1); ok("les effets de pixels sont dits", len(e.drawn) >= 4, export_svg.told(e.drawn, e.lost))
if quoi == "degrades":                                    # une seule opacité ne peut pas rendre la teinte exacte d'un bleu à demi transparent : l'écart moyen y est plus grand
    P = os.path.join(D, "foyer.svg"); open(P, "w").write('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 270" width="480" height="270"><defs><radialGradient id="a" cx=".5" cy=".5" r=".5" fx=".25" fy=".4"><stop offset="0" stop-color="#ff0"/><stop offset=".5" stop-color="#f0a"/><stop offset="1" stop-color="#003"/></radialGradient>
<radialGradient id="b" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="1" gradientTransform="matrix(60 20 -10 30 240 70)" spreadMethod="repeat"><stop offset="0" stop-color="#0af"/><stop offset="1" stop-color="#fff"/></radialGradient><linearGradient id="c" x1="0" y1="0" x2=".3" y2=".2" spreadMethod="reflect"><stop offset=".2" stop-color="#0a0"/><stop offset=".2" stop-color="#fa0"/><stop offset="1" stop-color="#a00"/></linearGradient>
<linearGradient id="d"><stop offset="0" stop-color="#000" stop-opacity="1"/><stop offset="1" stop-color="#00f" stop-opacity="0"/></linearGradient></defs><circle id="foyer" cx="80" cy="70" r="60" fill="url(#a)"/><rect id="ovale" x="170" y="10" width="140" height="120" fill="url(#b)"/><ellipse id="miroir" cx="390" cy="70" rx="70" ry="50" fill="url(#c)"/><rect id="fondu" x="20" y="150" width="200" height="100" fill="url(#d)"/>
<path id="trou" fill-rule="evenodd" d="M260 150h90v90h-90zM280 170v50h50v-50z" fill="teal"/><path id="plein" d="M370 150h90v90h-90zM390 170h50v50h-50z" fill="navy" fill-opacity=".5"/></svg>''')
    compo(480, 270, W); bpy.ops.nemo_kit.import_footage("EXEC_DEFAULT", directory=D, files=[{"name": "foyer.svg"}], how="COMP"); sc.frame_set(1); t, e = compare("degrades", moyen=3); ok("de vrais dégradés", t.count("<radialGradient") == 2 and t.count("<linearGradient") == 2 and 'spreadMethod="repeat"' in t and 'fx="' in t and not e.drawn, e.drawn)
if quoi == "caches":
    compo(480, 270, W)
    def cache(px, py, src="ELLIPSE", mode="ALPHA", inv=False, k=None, **q):
        f, m = r("fond", px, py, c=(.1, .5, .9)), r("masque", px + 15, py + 10, k, src, e=.15, c=(.9, .9, .2), **q); mattes.give(C, f, m, mode, inv); return f, m
    cache(-180, 70); cache(-60, 70, inv=True); cache(60, 70, mode="LUMA"); cache(180, 70, "TEXT"); cache(-180, -60, k="blur", rayon=60); f, m = cache(-60, -60); m["ak_opacite"] = 50.0; cache(60, -60, k="stroke", largeur=40); f, m = cache(180, -60); mattes.give(C, f, r("m2", 200, -60, e=.15))
    avant = [(o.name, o.hide_viewport, o.hide_render, o.hide_get(), [(q.name, q.show_viewport, q.show_render) for q in o.modifiers]) for o in sc.objects]; nb = [len(getattr(bpy.data, k)) for k in "scenes objects meshes images cameras node_groups materials".split()]; t, e = compare("caches"); propre("caches", t)
    ok("découpe quand c'est net, masque sinon", t.count("<clipPath") == 3 and t.count("<mask") == 6, (t.count("<clipPath"), t.count("<mask"))); ok("rien n'a bougé dans la compo", avant == [(o.name, o.hide_viewport, o.hide_render, o.hide_get(), [(q.name, q.show_viewport, q.show_render) for q in o.modifiers]) for o in sc.objects])
    svg("caches"); n2 = [len(getattr(bpy.data, k)) for k in ("scenes", "objects", "meshes", "cameras", "node_groups", "materials")]; svg("caches"); ok("rien ne reste derrière", n2 == [len(getattr(bpy.data, k)) for k in ("scenes", "objects", "meshes", "cameras", "node_groups", "materials")] and len(bpy.data.scenes) == nb[0], n2)
if quoi == "masques":                                     # deux masques dessinés sur chaque calque, dans les cinq modes
    def deux(px, py, op, doux=0, premier="ADD", inv=False, op1=100, op2=100, f=None):
        f = f or r(f"{op}_{px}", px, py, c=(.1, .5, .9)); a, b = r("a", px - 12, py + 8, e=.12), r("b", px + 14, py - 6, forme="ELLIPSE", e=.15)
        mattes.give(C, f, a, "ALPHA", False, premier, True); mattes.give(C, f, b, "ALPHA", inv, op, True)
        for x, z in ((a, op1), (b, op2)): x["ak_opacite"] = float(z); x[fx.prop(next(i for i, k, _o in fx.stack(x) if k == "mask"), "doux")] = float(doux)
        mattes.settle(sc); return f
    compo(480, 270, W); [deux(px, 75, op) for px, op in zip((-190, -95, 0, 95, 190), ("ADD", "SUB", "INTER", "DIFF", "NONE"))]; deux(-190, -60, "INTER", premier="SUB"); deux(-95, -60, "ADD", inv=True); deux(0, -60, "ADD", op1=50, op2=40); f = deux(95, -60, "SUB"); mattes.give(C, f, r("rogne", 95, -40, e=.15))
    k, c = dossier("groupe", r("g1", 180, -60, c=(1, 0, 0)), r("g2", 200, -80, c=(0, .6, 0))); deux(190, -60, "DIFF", f=k); C.view_layer.update(); t, e = compare("masques"); propre("masques", t); ok("masques nets : rien en image, rien de perdu", not e.drawn and not e.lost, (e.drawn, e.lost))
    compo(480, 270, W); [deux(px, 50, op, 60) for px, op in zip((-190, -95, 0, 95, 190), ("ADD", "SUB", "INTER", "DIFF", "NONE"))]; C.view_layer.update(); compare("masques_doux", moyen=1.2, gros=.002)
if quoi == "dossiers":
    im = np.zeros((60, 80, 4), np.uint8); im[..., 3] = 255; im[:, :, 0] = np.linspace(0, 255, 80)[None]; im[:, :, 1] = np.linspace(0, 255, 60)[:, None]; im[20:30, 20:60] = (255, 255, 255, 0); pixels.png(D + "/mire.png", im)
    compo(480, 270, W); footage.add_image(C, D + "/mire.png"); o = C.object; o.name = "mire"; o.location = (-1.6, .7, 0); o.rotation_euler.z = .2; k, c = dossier("demi", r("d1", -20, 80, c=(1, 0, 0)), r("d2", 90, 80, c=(0, 0, 1))); k["ak_opacite"] = 50.0
    k, c = dossier("recouvre", r("e1", -160, -60, c=(1, 0, 0)), r("e2", -120, -80, c=(0, 0, 1))); k["ak_opacite"] = 50.0; k.location.x += .1; k.rotation_euler.z = .2; m = r("mq", 20, -70, forme="ELLIPSE", e=.15); k, c = dossier("masqué", r("m1", 0, -60, c=(1, 0, 0)), r("m2", 40, -80, c=(0, 0, 1))); mattes.give(C, k, m)
    r("dessous", 170, -20, c=(.9, .4, .1)); k, c = dossier("produit", r("n1", 150, -60, c=(.8, .8, .1)), r("n2", 190, -80, c=(.3, .8, .9))); c.ak_mode = "MULTIPLY"; r("oeil", 0, 0, c=(0, 0, 0)).ak_visible = False; o = r("durée", 0, 0, c=(0, 0, 0)); o.ak_duree, o.ak_entree, o.ak_sortie = True, 50, 60
    C.view_layer.update(); t, e = compare("dossiers", moyen=.8, gros=.001); propre("dossiers", t); g = {x.get("id"): [y.get("id") for y in x.iter(N + "g") if y is not x and y.get("id")] for x in lu(t).iter(N + "g") if x.get("id")}; ok("dossiers = groupes imbriqués", g.get("demi") == ["d1", "d2"] and g.get("masqué") == ["m1", "m2"], g); ok("œil fermé et hors durée : absents", "oeil" not in g and "durée" not in g)
    ok("image du disque reprise telle quelle", base64.b64encode(open(D + "/mire.png", "rb").read()).decode() in t) if (base64 := __import__("base64")) else None
    compo(480, 270, (.9, .8, .6))
    for i, (m, x, y) in enumerate([("MULTIPLY", -190, 70), ("SCREEN", -90, 70), ("OVERLAY", 10, 70), ("COLOR_DODGE", 110, 70), ("DIFFERENCE", 200, 70), ("HUE", -190, -60), ("LUMINOSITY", -90, -60), ("SOFT_LIGHT", 10, -60), ("DARKEN", 200, -60)]):
        r("b%d" % i, x - 10, y + 10, c=(.8, .2, .1), e=.15); r(m.lower(), x + 10, y - 10, forme="ELLIPSE", c=(.2, .6, .9), e=.15).active_material.ak_mode = m
    compare("fusion"); o = r("add", 110, -60); o.active_material.ak_mode = "ADD"; t, e = svg("add"); ok("Addition : remplacée, et dite", len(e.lost) == 1 and "mix-blend-mode:screen" in t, e.lost)
if quoi == "trois_d":
    # la caméra du kit, de face : dans un profil neuf, celle de la scène de Blender restait et regardait de biais, par derrière
    [bpy.data.objects.remove(o) for o in list(sc.objects)]; comp.setup(sc, 480, 270, 25, 4, W, "3D"); [bpy.data.objects.remove(o) for o in list(sc.objects) if o.type != "CAMERA"]; a = r("p1", -120, 40, "stroke", largeur=40, couleur=NOIR); a.rotation_euler = (.3, .9, .1); b = r("p2", 0, 0, forme="ELLIPSE", c=(.9, .2, .1)); b.location.z = 2; b.rotation_euler.x = .8
    t = r("p3", 80, -40, forme="TEXT", e=.4, c=(0, 0, 0)); t.rotation_euler = (-.5, -.7, .2); g = new("GRADIENT", "p4", -100, -80); g.scale = (.2, .2, 1); g.rotation_euler.y = .9
    for o in (a, b, t, g): o["ak_3d"] = True
    sc.camera.location.x += .3; C.view_layer.update(); t, e = compare("camera"); ok("perspective : du vecteur, rangé par distance", not e.drawn and "matrix" in t and [i for i in ids(t) if i in ("p2", "p3")] == ["p3", "p2"], e.drawn)
    compo(480, 270, W); p = r("parent", -140, 0, c=(.8, .3, .3)); f = r("enfant", -60, 0, forme="ELLIPSE", e=.15, c=(1, .1, .1)); C.view_layer.update(); f.parent = p; f.matrix_parent_inverse = p.matrix_world.inverted(); p.rotation_euler.z = .5; p.scale = (.3, .1, 1); n = new("NULL", "nul"); q = r("sous nul", 100, 0); q.parent = n; n.rotation_euler.z = .3; n.location.x = .5; sc.camera.location.y = -.2; C.view_layer.update(); compare("parents")
if quoi == "dessin":
    compo(480, 270, W); sc.frame_start = 1; sc.frame_set(1); o = paint.new_layer(C, "Dessin"); dr = o.data.layers[0].frames[0].drawing; dr.add_strokes([60, 60, 40]); o.rotation_euler.z = .2; o.location.x = .2
    for j, s in enumerate(dr.strokes):
        n = len(s.points)
        for i, p in enumerate(s.points):
            u = i / (n - 1); p.position = (-2 + 4 * u, (.9 - .9 * j) + .4 * math.sin(u * 9), 0) if j < 2 else (-.5 + math.cos(u * 6.28) * .4, -.9 + math.sin(u * 6.28) * .3, 0); p.radius = .02 + .08 * math.sin(u * 3.14) if j == 0 else .04; p.opacity = 1; p.vertex_color = (.9, .2, .1, 1) if j == 1 else (.05, .1, .3, 1)
        s.cyclic = j == 2
    C.view_layer.update(); t, e = compare("dessin"); ok("trait régulier : un contour ; trait à la pression : une forme", t.count("stroke-width=") == 2 and t.count("<path") == 3 and not e.drawn, t.count("stroke-width="))
    import svg_fabrique; svg_fabrique.ecrire(D + "/src"); compo(800, 500, W); sc.frame_start = 1; sc.frame_set(1); bpy.ops.nemo_kit.import_footage("EXEC_DEFAULT", directory=D + "/src", files=[{"name": "figma.svg"}], how="DRAWING"); compare("dessin_importe", moyen=1, gros=.01)
if quoi == "retour":
    compo(480, 270, W); r('Carré é&<">', -150, 60, "stroke", largeur=30, couleur=NOIR); r('Carré é&<">.x', -50, 60, "corner", rayon=80); r("Titre un", 80, 60, forme="TEXT", e=.4); g = new("GRADIENT", "Grad", -150, -60); g.scale = (.2, .2, 1); b = r("B", 40, -80, c=(0, 0, 1)); b["ak_opacite"] = 50.0; k, c = dossier("Mon dossier", r("A", 0, -60, c=(1, 0, 0)), b)
    f = r("coupé", 160, -60, c=(.1, .6, .2)); mattes.give(C, f, r("ciseau", 170, -60, forme="ELLIPSE", e=.15)); r("tirets", 190, 60, "stroke", e=.1, largeur=30, tiret=60, couleur=(1, 0, 0, 1), fond=0); rendu("svg/tour", 1); t, e = svg("tour", back=False, exact=True); propre("tour", t); compo(480, 270, W); [bpy.data.collections.remove(c) for c in list(bpy.data.collections)]
    p = D + "/tour.svg"; st = pixels.Store(p); d = import_svg.read(p, st); q = build2d.build(C, d, st); rendu("svg/tour_revenu", 1); a, b = (pixels.read_png(D + x)[..., :3] * 255 for x in ("/tour.png", "/tour_revenu.png")); g = np.maximum(loin(a, b), loin(b, a)); ok("aller-retour : la même image", g.mean() < .3 and (g > 24).mean() < .0005, f"écart {g.mean():.3f}/255, pixels faux {100 * (g > 24).mean():.3f} %")
    L = {o.name.split(" (")[0] for o in sc.objects if o.get("ak_calque")}; ok("aller-retour : les mêmes calques, les mêmes noms", {'Carré é&<">', 'Carré é&<">.x', "Titre un", "Grad", "A", "B", "coupé", "tirets"} <= L and any(c.name == "Mon dossier" for c in bpy.data.collections), L); o = sc.objects['Carré é&<">.x']; ok("coins arrondis revenus en huit points au plus", len(o.data.splines[0].bezier_points) <= 8, len(o.data.splines[0].bezier_points)); ok("contour revenu en contour", any(k == "stroke" for _i, k, _o in fx.stack(sc.objects['Carré é&<">'])))
if quoi == "options":
    pixels.png(D + "/mire2.png", np.full((20, 20, 4), 200, np.uint8)); compo(480, 270, W); sc.frame_start, sc.frame_end = 1, 10; a = r("a", -100, 0); a.keyframe_insert("location", frame=1); a.location.x = 1; a.keyframe_insert("location", frame=5); b = r("b", 50, 40, c=(1, 0, 0)); b["ak_opacite"] = 50.0; t = r("Mots", 0, -80, forme="TEXT", e=.4); t.data.body = "Un & deux\nlignes"; POLICE = next((p for p in ("/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") if os.path.exists(p)), ""); t.data.font = bpy.data.fonts.load(POLICE); footage.add_image(C, D + "/mire2.png"); C.object.name = "photo"; sc.frame_set(1); ex = lambda **q: bpy.ops.nemo_kit.svg("EXEC_DEFAULT", True, filepath=D + "/o.svg", **q); F = lambda n="o.svg": open(D + "/" + n, encoding="utf-8").read()
    ok("fichier écrit", ex(what="ALL", frame="COMP", back=False, text=False, link=False, exact=False, fine=False, suite=False) == {"FINISHED"} and lu(F()).get("viewBox") == "0 0 480 270", sc.get("ak_web_dit")); pick(b); ex(what="PICKED", frame="FIT", exact=True); t0 = F(); ok("calques choisis, cadre ajusté, opacité gardée", ids(t0) == ["b"] and lu(t0).get("viewBox") == "250 55 80 80" and 'opacity="0.5"' in t0, t0[:300])
    pick(a); bpy.ops.object.select_all(action="DESELECT"); C.view_layer.objects.active = None; ok("rien de choisi : on le dit", ex(what="PICKED") == {"CANCELLED"}); ex(what="ALL", frame="COMP", text=True, link=True, exact=False); t0 = F(); T_ = lu(t0).find(f".//{N}text"); ok("texte modifiable", T_ is not None and [x.text for x in T_] == ["Un & deux", "lignes"], t0[-900:]); ok("image liée, chemin relatif", 'xlink:href="mire2.png"' in t0, re.findall('href="[^"]{0,60}', t0))
    compare("texte_modifiable", text=True, moyen=1, gros=.01)
    sc.frame_set(3); sc.use_preview_range = True; sc.frame_preview_start, sc.frame_preview_end = 2, 5; ex(suite=True, text=False, link=False); L = sorted(f for f in os.listdir(D) if re.fullmatch(r"o_\d+\.svg", f)); ok("suite d'images sur la zone de travail", len(L) == 4 and sc.frame_current == 3 and len({F(f) for f in L}) == 4, (L, sc.frame_current)); print(sc["ak_web_dit"])
    ok("dossier absent : une phrase, pas une erreur", bpy.ops.nemo_kit.svg("EXEC_DEFAULT", True, filepath=D + "/nulle/part/x.svg", suite=False, link=False) == {"CANCELLED"})
    def casse(o): raise RuntimeError("essai")
    m = r("mq", 0, 0); f = r("fd", 0, 0); mattes.give(C, f, m); C.view_layer.update(); etat = lambda: [(o.name, o.hide_viewport, [q.show_viewport for q in o.modifiers]) for o in sc.objects]; av = etat(); vrai, export_svg.Svg.plan = export_svg.Svg.plan, lambda s, o: casse(o)
    try: svg("rate")
    except RuntimeError: pass
    export_svg.Svg.plan = vrai; ok("si l'export échoue, la compo est remise comme avant", av == etat()); bpy.data.objects.remove(f); bpy.data.objects.remove(m)
    vu = []; export_svg.put = lambda c, t: vu.append(t); pick(b); bpy.ops.nemo_kit.svg("EXEC_DEFAULT", True, to="CLIP"); ok("copier en SVG : le calque choisi, sans fond, au plus près", vu and ids(vu[0]) == ["b"] and lu(vu[0]).get("width") == "80", vu and vu[0][:200]); svg2d._seen["mark"] = svg2d._mark(vu[0]); ok("Coller, dans le kit, rend toujours nos calques", svg2d.paste(C, vu[0]) is None)
    for o in list(sc.objects):
        if o.type != "CAMERA": bpy.data.objects.remove(o)
    ok("rien à exporter : on le dit", ex(what="ALL", suite=False) == {"CANCELLED"})
if quoi == "restes":
    compo(480, 270, W); k, c = dossier("ombré", r("a", -170, 60, c=(1, .2, .1)), r("b", -130, 40, forme="ELLIPSE")); eff(k, "shadow", distance=20, lissage=20); f = r("cumul", 0, 60); mattes.give(C, f, r("c1", -20, 60, forme="ELLIPSE", e=.1)); mattes.give(C, f, r("c2", 20, 60, forme="ELLIPSE", e=.1), op="ADD")
    f = r("par dossier", 130, 60, c=(.2, .6, .2)); k, c = dossier("source", r("s1", 110, 60, forme="ELLIPSE", e=.1), r("s2", 150, 60, e=.08)); mattes.give(C, f, c); f = r("troué", -150, -70, c=(.6, .2, .7)); mattes.give(C, f, r("t1", -170, -70, forme="ELLIPSE", e=.1), "ALPHA", True); mattes.give(C, f, r("t2", -130, -70, forme="ELLIPSE", e=.1), "ALPHA", True)
    o = r("fondu", 0, -70, "shadow", distance=30, lissage=20); o["ak_opacite"] = 50.0; C.view_layer.update(); t, e = compare("restes", moyen=1, gros=.002); propre("restes", t); ok("effets d'un dossier : en image, et dit", any("dossier" in q or "folder" in q for q in e.drawn), e.drawn)
    compo(480, 270, (.05, .05, .1)); o = r("lueur fondue", 0, 0, "glow", rayon=60, couleur=(1, .3, .1, 1)); o["ak_opacite"] = 50.0; compare("lueur_fondue", moyen=3, gros=.06)      # l'opacité est calculée pour le fond de la compo, pas pour la lueur vue au travers : le rouge y est un peu plus faible (40/255 au pire)
    n = new("ADJUST", "réglage"); eff(n, "blur", rayon=20); t, e = svg("reglage"); ok("calque d'effets : non repris, et dit", len(e.lost) == 1 and "réglage" in str(e.lost), e.lost)
if quoi == "vitesse":
    import random
    for genre in ("simple", "effets"):
        compo(1920, 1080, W); random.seed(1); base = [r("base%d" % i, 0, 0, forme=f, e=.1, c=(random.random(), random.random(), random.random())) for i, f in enumerate(("RECT", "ELLIPSE", "TEXT"))]; eff(base[0], "stroke", largeur=20)
        if genre == "effets": eff(base[1], "turb", quantite=60); eff(base[2], "shadow", lissage=20)
        for i in range(297): o = base[i % 3].copy(); o.data = o.data.copy(); sc.collection.objects.link(o); o.location = (random.uniform(-9, 9), random.uniform(-5, 5), 0); o.name = "Calque %03d" % i
        C.view_layer.update(); t0 = time.time(); t, e = svg("trois_cents_" + genre); dt = time.time() - t0; ok(f"300 calques ({genre}) : tous là", e.count == 300, e.count); vite(f"300 calques ({genre})", dt < (3 if genre == "simple" else 30), f"{dt:.2f} s, {len(t) // 1000} Ko")
print("FIN")
if quoi == "effets_08":                                   # arrivés avec la 0.8 : du vecteur quand une forme peut le dire, une image sinon
    compo(480, 270, W); r("arc", -180, 60, "warp", force=60); r("drapeau", -60, 60, "warp", style=7, force=60); r("courbé", 60, 60, "bend", force=90); r("cercle", 180, 60, "polar", e=.12); r("gris", -180, -60, "bw"); r("vif", -60, -60, "vib", vib=100); r("remplacé", 60, -60, "swap", c1=(.1, .4, .9, 1), c2=(1, .3, 0, 1)); r("anneau", 180, -60, "warp", "ELLIPSE", style=14, force=80)
    t, e = compare("effets_08"); ok("formes et couleurs de la 0.8 : du vecteur", not e.drawn and not e.lost, (e.drawn, e.lost))
    compo(480, 270, W); r("miroir", -180, 60, "mirror", angle=30); r("fleur", -60, 60, "kaleido"); r("iris", 60, 60, "iris", rayon=60); r("transformé", 180, 60, "transfo", rot=20, opacite=60); r("radial", -180, -60, "rramp"); r("hachures", -60, -60, "hatch"); r("pavés", 60, -60, "blocks", fin=40); t, e = compare("effets_08_images", moyen=1.2, gros=.02); ok("les autres sont dessinés en image, et c'est dit", len(e.drawn) >= 6, (e.drawn, e.lost))
if quoi == "compos":                                      # une compo posée dans une autre
    from bl_ext.user_default.nemo_kit import comp_layer as cl, folders, layers
    def neuve(nom, w, h, fond): s = bpy.data.scenes.new(nom); comp.setup(s, w, h, 25, 2, fond, "2D", 1); C.window.scene = s; return s
    def accorde(): folders.settle(C.scene); layers.sync_stack(C.scene); cl.settle(C.scene); C.view_layer.update()
    compo(480, 270, W); A = C.scene; B = neuve("Logo", 240, 140, W); r("Fond posé", 0, 0, forme="SOLID", c=(.9, .8, .2), e=1); r("Rond", 100, 40, "stroke", "ELLIPSE", largeur=12, couleur=NOIR); r("Mot", -40, -20, forme="TEXT", e=.4, c=(.8, .1, .1)); accorde()
    import commun, svg_banc; commun.sc = svg_banc.sc = B; compare("compo_seule", moyen=1, gros=.002); commun.sc = svg_banc.sc = A
    C.window.scene = A; k = cl.place(C, B); k.location.x = -.8; q = cl.place(C, B); q.location.x, q.location.y, q.rotation_euler.z = 1.1, .3, .3; accorde(); t, e = compare("compos", gros=.001)      # deux fois le lissage du trait noir, que la compo seule montre déjà
    I = ids(t); ok("noms des calques d'origine, sans numéro de Blender", {"Rond", "Mot"} <= set(I) and ".00" not in "".join(re.findall(r'data-name="([^"]*)"', t)) and not any(".00" in i for i in I), I); ok("rognée à son cadre, en vecteur", t.count("<clipPath") >= 2 and not e.drawn and not e.lost, (t.count("<clipPath"), e.drawn, e.lost)); propre("compos", t)
    k.ak_par_camera = True; accorde(); t, e = compare("compos_filmee", moyen=1, gros=.003); ok("montrée par sa caméra : une image, l'autre reste en vecteur", t.count("<image") == 1 and any("caméra" in w for w in e.drawn) and "Rond" in ids(t), (t.count("<image"), e.drawn))
