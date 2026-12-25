"""Plusieurs masques dessinés sur un calque : chaque mode comparé, pixel à pixel, à un calcul fait à la main sur un rectangle et un disque qui se recouvrent"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests"); os.environ.setdefault("AK_OUT", os.environ.get("OUT", "/tmp"))
import bpy, numpy as np, tempfile
from mathutils import Matrix, Vector
from commun import *
from bl_ext.user_default.nemo_kit import caches, dossier, folders, fx, fx_pile, masques, mattes, pen, pen_points, precomp, reperes, tl_data
from bl_ext.user_default.nemo_kit.footage import add_image
C, W, H = bpy.context, 480, 270
class R:
    def report(self, *a): R.dit = a[1]
Y, X = np.mgrid[0:H, 0:W].astype(np.float64); X, Y = X + .5 - W / 2, Y + .5 - H / 2      # le milieu de chaque pixel, depuis le centre de la compo
def ecran(v): v = np.clip(v, 0, 1); return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)
def lin(v): return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)
def vue(nom, f=1):
    sc.frame_set(f); s = sc.render.image_settings; s.media_type = "IMAGE"; s.file_format, s.color_mode, s.color_depth = "PNG", "RGB", "16"
    sc.render.filepath = os.path.join(OUT, nom + ".png"); bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(sc.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"
    a = np.empty(W * H * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i); return lin(a.reshape(H, W, 4)[..., 0].astype(np.float64))
def neuf():
    compo(W, H); sc.view_settings.view_transform = "Standard"; sc.render.filter_size = .5; sc.eevee.taa_render_samples = 16
# ---------- les deux formes, et leur distance au bord en pixels : plus de zéro dedans
RECT, DISQUE = (-130, -70, 30, 60), (45, 5, 75)
def rect(q=RECT, ext=0):
    x0, y0, x1, y1 = q; dx, dy = np.maximum(x0 - X, X - x1), np.maximum(y0 - Y, Y - y1)
    return np.where((dx <= 0) & (dy <= 0), -np.maximum(dx, dy), -np.hypot(np.maximum(dx, 0), np.maximum(dy, 0))) + ext
def disque(q=DISQUE, ext=0): return q[2] + ext - np.hypot(X - q[0], Y - q[1])
def fondu(d, doux):
    """Ce que vaut un masque à cette distance de son bord : 0 ou 1 s'il est net, sinon une pente douce de « doux » pixels de chaque côté"""
    if not doux: return (d > 0).astype(float)
    r = doux + 1.2; t = np.clip((d + r) / (2 * r), 0, 1); return t * t * (3 - 2 * t)
MIX = {"ADD": lambda a, b: a + b - a * b, "SUB": lambda a, b: a * (1 - b), "INTER": lambda a, b: a * b, "DIFF": lambda a, b: a + b - 2 * a * b, "NONE": lambda a, b: a}
SEUL = {"ADD": lambda b: b, "SUB": lambda b: 1 - b, "INTER": lambda b: b, "DIFF": lambda b: b}
# ---------- poser un masque comme la plume
def trace(o, pts):
    x = pen_points.new_layer(C, o); from bl_ext.user_default.nemo_kit import groupes_3d
    groupes_3d.attache(x, o); m = o.matrix_world.inverted()
    pen_points.write(x.data, [{"closed": True, "pts": [[(m @ Vector((*v, 0))) for v in p] + [False] for p in pts]}])
    pen.cut(R(), C, o, x); return x
u = lambda x, y: (x / 100, y / 100)
def mrect(o, q=RECT): x0, y0, x1, y1 = q; return trace(o, [[u(*p)] * 3 for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
def mdisque(o, q=DISQUE):
    x, y, r = q; k = r * .5519150245
    return trace(o, [[u(x + a, y + b), u(x + a + b * k / r, y + b - a * k / r), u(x + a - b * k / r, y + b + a * k / r)] for a, b in ((r, 0), (0, r), (-r, 0), (0, -r))])
def regle(x, doux=None, ext=None, op=None):
    i = masques.effect(x)
    for k, v in (("doux", doux), ("ext", ext)):
        if v is not None: x[fx_pile.prop(i, k)] = float(v)
    if op is not None: tl_data.ensure_opacity(x); x["ak_opacite"] = float(op)
    x.update_tag(); mattes.settle(sc)
def juge(nom, base, M, bords, tol=.012, seuil=2.0):
    """Loin des bords (« seuil » pixels), l'image doit valoir exactement base × M ; tout près, un pixel est à cheval"""
    a, veut = vue(nom), base * M
    loin = np.ones_like(X, bool)
    for d in bords: loin &= np.abs(d) > seuil
    e = np.abs(a - veut); pire, moyen = float(e[loin].max()), float(e.mean()); vu_ = float(np.abs(ecran(a) - ecran(veut))[loin].max()); y, x = np.unravel_index(np.argmax(np.where(loin, e, 0)), e.shape)
    ok(nom, pire <= tol and moyen <= tol / 2, f"écart le plus grand {pire:.4f}, moyen {moyen:.5f}, à l'écran {255 * vu_:.0f}/255, sur {int(loin.sum())} pixels" + (f" ; en {x},{y} : {a[y, x]:.3f} au lieu de {veut[y, x]:.3f}" if pire > tol else ""))
    return a
def photo(w=440, h=240):
    f = os.path.join(tempfile.mkdtemp(), "blanc.png"); i = bpy.data.images.new("blanc", w, h); i.pixels.foreach_set(np.ones(w * h * 4, np.float32)); i.filepath_raw = f; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
    add_image(C, f); return C.object
def forme(w=440, h=240, kind="RECT"):
    bpy.ops.nemo_kit.add_layer(kind=kind, color=(1, 1, 1)); o = C.object; C.view_layer.update(); o.data.transform(Matrix.Diagonal((w / (o.dimensions.x * 100), h / (o.dimensions.y * 100), 1, 1))); C.view_layer.update(); return o
def essai(sorte, fait, doux, modes=("ADD", "SUB", "INTER", "DIFF", "NONE")):
    """Les cinq modes du second masque, puis l'inverse, l'opacité et le premier masque en Soustraire"""
    neuf(); o = fait(); C.view_layer.update(); base = vue(f"{sorte}_sans"); mot, tol = ("doux", .03) if doux else ("net", .012)
    a, b = mrect(o), mdisque(o); regle(a, doux); regle(b, doux); L = caches.drawn(o)
    A, B, bords = fondu(rect(), doux), fondu(disque(), doux), [] if doux else [rect(), disque()]
    for k in modes:
        L[1][1].op = k; juge(f"{sorte}_{mot}_{k}", base, MIX[k](A, B), bords, tol)
    if len(modes) < 5: return o, a, b, base
    bords = bords + [np.minimum(220 - np.abs(X), 120 - np.abs(Y))]      # hors des masques, c'est le bord du calque (440 × 240) qu'on voit, où un pixel est à cheval
    L[1][1].op, L[1][1].invert = "ADD", True; juge(f"{sorte}_{mot}_ADD_inverse", base, MIX["ADD"](A, 1 - B), bords, tol)
    L[1][1].op = "INTER"; juge(f"{sorte}_{mot}_INTER_inverse", base, A * (1 - B), bords, tol); L[1][1].invert = False
    regle(b, op=40); L[1][1].op = "SUB"; juge(f"{sorte}_{mot}_SUB_a_40", base, A * (1 - .4 * B), bords, tol)
    L[1][1].op = "ADD"; regle(a, op=50); juge(f"{sorte}_{mot}_ADD_50_et_40", base, .5 * A + .4 * B - .2 * A * B, bords, tol); regle(a, op=100); regle(b, op=100)
    L[0][1].op = "SUB"; juge(f"{sorte}_{mot}_premier_SUB", base, MIX["ADD"](1 - A, B), bords, tol)
    L[1][1].op = "SUB"; juge(f"{sorte}_{mot}_tous_SUB", base, (1 - A) * (1 - B), bords, tol); L[0][1].op = "ADD"
    masques.move(o, caches.drawn(o)[1][0], -1); mattes.settle(sc); q = caches.drawn(o); ok(f"{sorte} : l'ordre change", q[0][1].obj == b and q[1][1].obj == a)
    q[0][1].op, q[1][1].op = "ADD", "SUB"; juge(f"{sorte}_{mot}_ordre", base, B * (1 - A), bords, tol)
    q[1][1].vu = False; juge(f"{sorte}_{mot}_oeil_ferme", base, B, bords, tol); q[0][1].vu = False; juge(f"{sorte}_{mot}_tous_fermes", base, np.ones_like(A), bords, tol)
    q[0][1].vu = q[1][1].vu = True
    return o, a, b, base
sorte = os.environ.get("PARTIE", "")
if sorte in {"image", "forme"}:
    for doux in (0, 24):
        o, a, b, base = essai(sorte, photo if sorte == "image" else forme, doux)
    L = caches.drawn(o); L[0][1].op = L[1][1].op = "ADD"; regle(a, 0); L[1][1].op = "SUB"; juge(f"{sorte}_net_et_doux", base, fondu(disque(), 24) * (1 - fondu(rect(), 0)), [rect()], .03)
    regle(a, 0); regle(b, 0, 20); juge(f"{sorte}_net_extension_20", base, fondu(disque(ext=20), 0) * (1 - fondu(rect(), 0)), [rect(), disque(ext=20)], .012)
    regle(b, 24, 20); juge(f"{sorte}_doux_extension_20", base, fondu(disque(ext=20), 24) * (1 - fondu(rect(), 0)), [rect()], .035); regle(b, 0, -20); juge(f"{sorte}_net_extension_moins_20", base, fondu(disque(ext=-20), 0) * (1 - fondu(rect(), 0)), [rect(), disque(ext=-20)], .012)
# ---------- une vidéo, un texte, un dossier, une compo posée : ce que le calque montre, multiplié par les masques
def video(): bpy.ops.nemo_kit.import_footage("EXEC_DEFAULT", directory=os.environ["S"] + "/ech/", files=[{"name": "h264.mp4"}]); return C.object
def texte():
    bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body = "NEMO\nKIT"; C.view_layer.update(); k = 400 / (o.dimensions.x * 100); o.data.size *= k; C.view_layer.update(); return o
def dossier_():
    a, b = forme(200, 200), forme(180, 120); a.location.x, b.location.x = -1, 1.05; n = next(n for n in b.active_material.node_tree.nodes if n.type == "RGB"); n.outputs[0].default_value = (.3, .3, .3, 1)
    c = folders.new(C, [a, b]); folders.settle(sc); C.view_layer.update(); return precomp.ctl(c)
def posee():
    global sc
    from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, layers
    import commun
    A = C.scene; B = bpy.data.scenes.new("Posée"); comp.setup(B, 400, 220, 25, 2, (0, 0, 0), "2D", 1); C.window.scene = B; a, b = forme(300, 160), forme(120, 200); b.location.x = 1.2
    folders.settle(B); layers.sync_stack(B); C.window.scene = A; k = cl.place(C, B); folders.settle(A); layers.sync_stack(A); cl.settle(A); C.view_layer.update(); return k
if sorte in {"video", "texte", "dossier", "posee"}:
    fait = {"video": video, "texte": texte, "dossier": dossier_, "posee": posee}[sorte]
    neuf(); o = fait(); C.view_layer.update()
    for doux in (0, 24):
        for i, _q in reversed(caches.drawn(o)): masques.drop(o, i)
        mattes.settle(sc); base = vue(f"{sorte}_sans", 12); ok(f"{sorte} : l'image de départ n'est pas vide", base.max() > .2 and (base > .02).mean() > .1, (float(base.max()), float((base > .02).mean())))
        a, b = mrect(o), mdisque(o); regle(a, doux); regle(b, doux); L = caches.drawn(o); A, B = fondu(rect(), doux), fondu(disque(), doux); mot = "doux" if doux else "net"; garde = vue
        vue = lambda nom, f=12: garde(nom, 12)
        dur = np.zeros_like(base, bool); d = np.abs(np.diff(base, axis=0, prepend=base[:1])) + np.abs(np.diff(base, axis=1, prepend=base[:, :1])); d = d > .02       # les bords du calque lui-même, où un pixel est à cheval
        for i in (-1, 0, 1):
            for j in (-1, 0, 1): dur |= np.roll(d, (i, j), (0, 1))
        bords, tol = ([] if doux else [rect(), disque()]) + [np.where(dur, 0, 99)], .035 if doux else .012
        # un dossier ou une compo posée se découpe calque par calque : là où deux de ses calques se recouvrent, un bord doux laisse voir celui de dessous
        double = (np.abs(X - 105) < 46) & (np.abs(Y) < 81) if sorte == "posee" and doux else np.zeros_like(dur)
        for k in MIX: L[1][1].op = k; juge(f"{sorte}_{mot}_{k}", base, MIX[k](A, B), bords + [np.where(double, 0, 99)], tol)
        vue = garde
    if sorte == "posee":                                  # « Par sa caméra », la compo est une seule image : juste partout
        L[1][1].op = "ADD"; a, veut = vue("posee_deux_calques", 12), MIX["ADD"](A, B); print(f"MESURE bord doux sur deux calques qui se recouvrent : écart le plus grand {float(np.abs(a - veut)[double & ~dur].max()):.3f}", flush=True)
        o.ak_par_camera = True; C.view_layer.update(); vue = lambda nom, f=12: garde(nom, 12)
        for k in MIX: L[1][1].op = k; mattes.settle(sc); juge(f"posee_par_sa_camera_{k}", base, MIX[k](A, B), bords, tol)
        vue = garde
if sorte == "vie":
    neuf(); o = photo(); a, b = mrect(o), mdisque(o); L = caches.drawn(o); L[1][1].op = "SUB"; base = np.ones_like(X); base[:15] = base[-15:] = 0; base[:, :20] = base[:, -20:] = 0; cadre = np.minimum.reduce([220 - np.abs(X), 120 - np.abs(Y)]); A, B = fondu(rect(), 0), fondu(disque(), 0); bords = [rect(), disque(), cadre]
    juge("vie_depart", base, A * (1 - B), bords); ok("deux masques, nommés d'office", [q.nom for _i, q in caches.drawn(o)] == ["Masque 1", "Masque 2"], [q.nom for _i, q in caches.drawn(o)]); ok("leurs formes ne sont pas des calques", not {a, b} & set(reperes.T().layers(C)))
    # ----- le calque bouge, tourne et grandit : ses masques le suivent
    o.location.x += .4; C.view_layer.update(); w = vue("vie_bouge"); v = np.roll(A * (1 - B) * base, 40, 1); loin = np.minimum.reduce([np.abs(np.roll(q, 40, 1)) for q in bords]) > 2; ok("le calque bouge, ses masques avec lui", float(np.abs(w - v)[loin].max()) < .012, float(np.abs(w - v)[loin].max())); o.location.x -= .4
    # ----- un double du calque a ses propres masques
    reperes.T().pick(C, [o]); bpy.ops.nemo_kit.duplicate(); n = C.object; mattes.settle(sc); F = {q.obj for _i, q in caches.drawn(n)}; ok("calque dupliqué : deux formes à lui", n != o and len(F) == 2 and not F & {a, b} and all(x.parent == n for x in F) and [q.op for _i, q in caches.drawn(n)] == ["ADD", "SUB"], (n.name, [x.name for x in F]))
    o.ak_visible = False; reperes.T().refresh_visibility(sc); juge("vie_double", base, A * (1 - B), bords); vieux = {a.name, b.name}; bpy.data.objects.remove(o); mattes.settle(sc); ok("calque supprimé : ses masques partent avec lui, pas ceux du double", not vieux & set(bpy.data.objects.keys()) and len([x for x in bpy.data.objects if caches.DRAWN in x]) == 2, [x.name for x in bpy.data.objects]); juge("vie_double_seul", base, A * (1 - B), bords)
    # ----- dupliquer un masque, en enlever un
    o = n; i = caches.drawn(o)[0][0]; masques.copy(o, i); mattes.settle(sc); L = caches.drawn(o); ok("masque dupliqué juste après, et choisi", len(L) == 3 and L[1][1].nom == "Masque 3" and masques.chosen(o)[1] == L[1][1] and L[1][1].obj != L[0][1].obj, [q.nom for _i, q in L])
    juge("vie_masque_double", base, A * (1 - B), bords); m = len(bpy.data.objects); masques.drop(o, L[1][0]); mattes.settle(sc); ok("masque supprimé, son tracé aussi", len(caches.drawn(o)) == 2 and len(bpy.data.objects) == m - 1 and masques.chosen(o)[1] is not None); juge("vie_masque_enleve", base, A * (1 - B), bords)
    # ----- tout s'anime : contour progressif, opacité, tracé
    from bl_ext.user_default.nemo_kit import trace as tr
    a, b = (q.obj for _i, q in caches.drawn(o)); p = fx_pile.path(masques.effect(b), "doux"); tl_data.ensure_opacity(a)
    for f, d, z in ((1, 0.0, 100.0), (21, 24.0, 50.0)): b[p[2:-2]] = d; b.keyframe_insert(p, frame=f); a["ak_opacite"] = z; a.keyframe_insert('["ak_opacite"]', frame=f)
    for x, q in ((a, p), (b, p)):
        for fc in reperes.T().curves_of(x): [setattr(k, "interpolation", "LINEAR") for k in fc.keyframe_points]
    sc.frame_set(1); tr.key(b, 1); sc.frame_set(21); P = pen_points.read(b.data)
    for q in P[0]["pts"]:
        for j in range(3): q[j].x -= .6
    pen_points.write(b.data, P); tr.key(b, 21); mattes.settle(sc)
    def anime(nom):
        for f, d, z, dx in ((1, 0, 1, 0), (21, 24, .5, -60), (11, 12, .75, -30)):
            garde = globals()["vue"]; globals()["vue"] = lambda n, _f=1, f=f: garde(n, f); juge(f"{nom}_image_{f}", base, z * A * (1 - fondu(disque((45 + dx, 5, 75)), d)), [rect(), cadre] + ([] if d else [disque((45, 5, 75))]), .035 if d else .02); globals()["vue"] = garde
    anime("vie_anime")
    # ----- enregistré, rouvert
    f = os.path.join(OUT, "vie.blend"); bpy.ops.wm.save_as_mainfile(filepath=f, copy=True); bpy.ops.wm.open_mainfile(filepath=f); sc = bpy.context.scene; C = bpy.context; o = next(x for x in sc.objects if len(x.ak_mattes)); mattes.settle(sc); L = caches.drawn(o)
    ok("rouvert : noms, modes et masque choisi", [q.nom for _i, q in L] == ["Masque 1", "Masque 2"] and [q.op for _i, q in L] == ["ADD", "SUB"] and masques.chosen(o)[1] is not None, [(q.nom, q.op) for _i, q in L]); anime("vie_rouvert")
    # ----- un cache ordinaire en plus : il se croise avec l'ensemble des masques
    [reperes.T().curves_of(x) for x in (o,)]; sc.frame_set(1); m = forme(200, 240); m.location.x = -1; mattes.give(C, o, m); D = fondu(np.minimum(np.abs(X + 100) * -1 + 100, 120 - np.abs(Y)), 0); juge("vie_masques_et_cache", base, A * (1 - B) * D, bords + [100 - np.abs(X + 100)], .02)
if sorte == "script":                                     # un script pose deux masques, règle leur mode avant puis après le tracé
    from bl_ext.user_default.nemo_kit import scripts
    neuf(); o = photo(); base = vue("script_sans"); x0, y0, x1, y1 = RECT; pts = lambda L: str([[x + 220, 120 - y] for x, y in L]); P1, P2 = pts(((x0, y1), (x1, y1), (x1, y0), (x0, y0))), pts(((-20, 90), (100, 90), (100, -20), (-20, -20)))
    r = scripts.launch(OUT + "/masques.jsx", code=f"""var l = app.project.activeItem.layer(1), g = l.property("Masks"), T = [{P1}, {P2}];
    for (var i = 0; i < 2; i++) {{ var m = g.addProperty("Mask"), s = new Shape(); s.vertices = T[i]; s.closed = true; if (i) m.maskMode = MaskMode.INTERSECT; m.property("maskShape").setValue(s); if (i) m.maskMode = MaskMode.SUBTRACT; }}
    if (g.property(2).maskMode != MaskMode.SUBTRACT) throw Error("mode perdu"); g.property(1).property("Mask Opacity").setValue(50);""")
    L = [q for _i, q in caches.drawn(o)]; ok("script : deux masques, le second en Soustraire", [q.op for q in L] == ["ADD", "SUB"] and not getattr(r, "error", None), ([q.op for q in L], getattr(r, "error", None))); mattes.settle(sc); A, B = fondu(rect(), 0), fondu(rect((-20, -20, 100, 90)), 0); juge("script_net", base, .5 * A * (1 - B), [rect(), rect((-20, -20, 100, 90))])
