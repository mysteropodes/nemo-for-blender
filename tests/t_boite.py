"""L'effet Boîte : ses formes, une boîte par ligne, mot ou lettre, celles qu'on choisit, le texte découpé, les modèles, les arrivées et les départs"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import boite_anim as anim, boite_modeles as modeles, boite_pose as pose_, boite_table as t, boite_ui as ui, fx, fx_pile, fx_table, lettres, text_prets, text_suivi
from bl_ext.user_default.nemo_kit.reperes import T
C, A = bpy.context, bpy.ops.nemo_kit
W, H, J, part = 480, 270, (1, .6, 0, 1), set(os.environ.get("PARTIE", "").split(",")) - {""}


def essai(nom):
    def d(f):
        if part and nom not in part:
            return
        try:
            f()
        except Exception:
            traceback.print_exc()
            ok(nom, False, "exception")
    return d


def texte(body="Bon" + "jour", taille=.7, align="CENTER", color=(1, 1, 1)):
    compo(W, H, (0, 0, 0)); sc.frame_end = 60; sc.eevee.taa_render_samples = 4; sc.frame_set(1)
    A.add_layer(kind="TEXT", color=color); o = C.object
    o.data.body, o.data.size, o.data.align_x, o.data.align_y = body, taille, align, "CENTER"
    return o


def boite(o, **v):
    i = fx.add(C, o, "boite")
    regle(o, i, **{**t.START, "mx": 10, "my": 10, "couleur": J, **v})
    return i


def regle(o, i, **v):
    for q in t.PARAMS:
        if q[0] in v:
            x = v[q[0]]; o[fx.prop(i, q[0])] = x if q[2] == t.S else tuple(x) if q[2] == t.C else float(x)
    fx.rebuild(o); C.view_layer.update()


def image(f=1):
    """L'image rendue, le haut en premier, de 0 à 1"""
    sc.frame_set(f); rendu("boite", f)
    i = bpy.data.images.load(os.path.join(OUT, "boite.png"), check_existing=False); i.colorspace_settings.name = "Non-Color"
    a = np.empty(W * H * 4, np.float32); i.pixels.foreach_get(a)
    for x in [x for x in bpy.data.images if x.name.startswith("boite")]: bpy.data.images.remove(x)
    return a.reshape(H, W, 4)[::-1, :, :3]


def jaune(a):
    return (a[..., 0] > .6) & (a[..., 2] < .35)


def blocs(m):
    """[(gauche, haut, droite, bas)] des taches séparées par des colonnes ou des lignes vides"""
    out = []
    def runs(v):
        d = np.flatnonzero(np.diff(np.concatenate([[0], v.astype(int), [0]])))
        return list(zip(d[::2], d[1::2]))
    for y0, y1 in runs(m.any(1)):
        out += [(x0, y0, x1, y1) for x0, x1 in runs(m[y0:y1].any(0)) if x1 - x0 > 2 and y1 - y0 > 2]
    return out


def avertis(o):
    return [w.message for m in o.modifiers for w in getattr(m, "node_warnings", ()) if "Boîte" in m.name or "boîte" in m.name or "Repères" in m.name or "Découpe" in m.name]


def compte_places(o, i):
    """Le centre de chaque boîte dessinée : par ses faces, regroupées selon le numéro qu'elles portent"""
    e = o.evaluated_get(C.evaluated_depsgraph_get()); g = e.evaluated_geometry(); out = {}
    for q in g.instance_references():
        m = getattr(q, "mesh", None)
        if m is None or "ak_bk" not in m.attributes or "ak_bn" not in m.attributes:
            continue
        P = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
        def lu(n):
            a = m.attributes[n]; v = np.empty(len(a.data), np.float32); a.data.foreach_get("value", v); return v
        k, n = lu("ak_bk"), lu("ak_bn")
        for b in np.unique(n[k == 0]):
            out[round(float(b))] = tuple(np.round(P[(k == 0) & (n == b)].mean(0), 3).tolist())
    return [out[k] for k in sorted(out)]


def surface(o, i, f):
    """La surface dessinée à l'image f, transparence comprise, sans rendre l'image"""
    sc.frame_set(f); tout = 0.0
    for q in o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry().instance_references():
        m = getattr(q, "mesh", None)
        if m is None or "ak_bk" not in m.attributes or "ak_bn" not in m.attributes: continue
        def lu(n):
            a = m.attributes[n]; v = np.empty(len(a.data), np.float32); a.data.foreach_get("value", v); return v
        k, al = lu("ak_bk"), lu("ak_a")
        for p in m.polygons:
            v = p.vertices[0]; tout += p.area * al[v] if k[v] < 2.5 else 0
    return tout


def compte(o, i):
    return len(compte_places(o, i))


@essai("formes")
def _():
    o = texte(); i = boite(o)
    a = image(); B = blocs(jaune(a) | (a.min(2) > .5)); ok("une seule boite", len(B) == 1, B)
    x0, y0, x1, y1 = B[0]
    T_ = np.argwhere(a.min(2) > .5); ok("dix pixels de marge a gauche et a droite", abs(T_[:, 1].min() - x0 - 10) <= 1.5 and abs(x1 - 1 - T_[:, 1].max() - 10) <= 1.5, (x0, x1, T_[:, 1].min(), T_[:, 1].max()))
    plein = int(jaune(a).sum()); L = {}
    for f, nom in enumerate(t.FORMES):
        regle(o, i, forme=f, rond=12, pointe=14); L[nom] = int(jaune(image()).sum()); ok(f"forme {f}", L[nom] > plein * .5 and not avertis(o), (L[nom], plein, avertis(o)))
    ok("les formes different", len(set(L.values())) >= 12, L)
    regle(o, i, forme=0, rond=0, trait=6, tcouleur=J, opacite=0); m = jaune(image()); ok("contour seul : vide au milieu", 0 < m.sum() < plein * .4 and not m[y0 + 4:y0 + 7, x0 + 20:x1 - 20].any(), int(m.sum()))
    for k in range(8):
        regle(o, i, tou=k); ok(f"trace {k}", jaune(image()).any() and not avertis(o), avertis(o))


@essai("decoupage")
def _():
    o = texte("Un deux\ntrois", .5); i = boite(o, mx=2, my=2)
    for par, n in ((1, 2), (2, 3), (3, 11)):
        regle(o, i, par=par, mx=1 if par == 3 else 2, my=0, forme=0); P = compte(o, i); ok(f"{t.LISTS['par'][par]}", P == n, (P, n))
    regle(o, i, par=2, lesquels="2"); ok("le deuxieme mot", compte(o, i) == 1)
    regle(o, i, par=2, lesquels="trois, Un"); ok("deux mots par leur nom", compte(o, i) == 2, pose_.mask(o, i))
    setattr(o, f"ak_t{i}", "2-3"); C.view_layer.update(); ok("tape dans le champ de la carte", getattr(o, f"ak_t{i}") == o[fx.prop(i, "lesquels")] == "2-3" and compte(o, i) == 2, (getattr(o, f"ak_t{i}"), compte(o, i)))
    regle(o, i, par=2, lesquels="1-2", reunir=1); ok("voisins reunis", compte(o, i) == 1)
    regle(o, i, par=2, lesquels="", reunir=1); ok("reunis par ligne seulement", compte(o, i) == 2)
    regle(o, i, par=2, lesquels="-1", reunir=0); o.data.body = "Un deux trois quatre cinq"; C.view_layer.update(); pose_.follow(o); C.view_layer.update()
    a = image(); B = blocs(jaune(a)); X = np.argwhere(a.max(2) > .5)[:, 1]; ok("le dernier mot suit le texte", len(compte_places(o, i)) == 1 and compte_places(o, i)[0][0] > .3, compte_places(o, i))


@essai("choix")
def _():
    b = "Bonjour, le monde bonjour"
    for par, s, veut in ((2, "2", {1}), (2, "2-3", {1, 2}), (2, "2-", {1, 2, 3}), (2, "-1", {3}), (2, "1, -1", {0, 3}), (2, "bonjour", {0, 3}), (2, "le monde", {1, 2}), (2, "", None), (0, "2", None), (2, "rien", set()),
                         (3, "9", {9}), (3, "o", {1, 4, 13, 19, 22}), (1, "1", {0})):
        ok(f"choix {par} {s!r}", pose_.chosen(b, par, s) == veut, pose_.chosen(b, par, s))
    ok("ecrit des rangs", ui.spelled({1, 2, 3, 6, 8, 9}) == "1-3, 6, 8-9", ui.spelled({1, 2, 3, 6, 8, 9}))


@essai("cache")
def _():
    o = texte(color=(0, .2, 1)); i = boite(o); a = image(); bleu = lambda a: (a[..., 2] > .5) & (a[..., 0] < .4); tout = int(bleu(a).sum()); fx.save(o, [[i, "boite", False]]); fx.rebuild(o); seul = int(bleu(image()).sum()); fx.save(o, [[i, "boite", True]]); x0, y0, x1, y1 = blocs(jaune(a) | bleu(a))[0]
    regle(o, i, cache=1, ouvre=50, entree=0); a = image(); m = (x0 + x1) // 2; ok("visible dans la boite seulement", bleu(a)[:, :m - 2].sum() > tout * .3 and not bleu(a)[:, m + 3:].any(), (int(bleu(a).sum()), tout))
    regle(o, i, cache=2, ouvre=100); a = image(); ok("troue la boite", not bleu(a).any() and jaune(a).sum() > 100 and (a.max(2) < .1)[y0 + 2:y1 - 2, x0 + 2:x1 - 2].sum() > tout * .8, (int((a.max(2) < .1)[y0:y1, x0:x1].sum()), tout))
    regle(o, i, cache=3, ouvre=50, lcouleur=(1, 0, 0, 1), couleur=(0, 1, 0, 1)); a = image(); r = (a[..., 0] > .5) & (a[..., 1] < .4) & (a[..., 2] < .4); ok("change de couleur dedans", r[:, :m].sum() > tout * .3 and bleu(a)[:, m:].sum() > tout * .3 and not r[:, m + 3:].any(), (int(r.sum()), int(bleu(a).sum())))
    regle(o, i, cache=4, ouvre=50, couleur=J); a = image(); ok("bloc : le texte attend", not bleu(a).any() and jaune(a).any())
    regle(o, i, ouvre=100, ferme=50); a = image(); ok("bloc : le texte se decouvre", bleu(a)[:, :m - 2].sum() > tout * .3 and not bleu(a)[:, m + 3:].any(), int(bleu(a).sum()))
    regle(o, i, ferme=100); a = image(); ok("bloc parti : tout le texte", abs(int(bleu(a).sum()) - seul) < seul * .02 and not jaune(a).any(), (int(bleu(a).sum()), seul)); ok("sans avertissement", not avertis(o), avertis(o))


@essai("modeles")
def _():
    o = texte(); i = fx.add(C, o, "boite"); fx.rebuild(o); L = {}
    ok("un modele au depart", o[fx.prop(i, "modele")] == "simple" and o[fx.prop(i, "mx")] > 5, o[fx.prop(i, "mx")])
    for k in modeles.MODELS:
        ui.model(o, i, k); C.view_layer.update(); L[k] = avertis(o)
    ok("chaque modele se pose sans avertissement", not any(L.values()), {k: v for k, v in L.items() if v})
    ok("chaque modele a son image", all(os.path.exists(f"{ui.HERE}/{n:02}.webp") for n in range(len(modeles.MODELS))))
    ui.model(o, i, "simple"); a = o[fx.prop(i, "mx")]; o.data.size *= 2; ui.model(o, i, "simple"); ok("deux fois plus grand, deux fois plus de marge", abs(o[fx.prop(i, "mx")] - 2 * a) <= 1, (a, o[fx.prop(i, "mx")]))
    regle(o, i, par=2, lesquels="1"); ui.model(o, i, "pilule"); ok("un modele garde les mots choisis", o[fx.prop(i, "lesquels")] == "1" and o[fx.prop(i, "par")] == 2)
    o.keyframe_insert(fx_pile.path(i, "mx"), frame=1); v = o[fx.prop(i, "mx")]; ui.model(o, i, "ruban"); ok("un reglage qui a des cles reste", o[fx.prop(i, "mx")] == v)
    o2 = texte(color=(0, 0, 0)); j = fx.add(C, o2, "boite"); c = o2[fx.prop(j, "couleur")]; ok("texte fonce : boite claire", modeles.light(c), tuple(c))


@essai("arrivees")
def _():
    for out in (False, True):
        for k, nom in anim.names(out):
            o = texte("Un mot ou deux", .4, color=(0, .2, 1)); i = boite(o, mx=3, my=3, trait=2 if k == "8" else 0); sc.frame_set(5)
            (anim.leave if out else anim.arrive)(C, o, i, k); f = [q.co.x for c in T().curves_of(o) if f"fx{i}_" in c.data_path for q in c.keyframe_points]
            if k == "FRAPPE":
                ok("frappe : un animateur en plus", any(q[1] == "texte" for q in fx.stack(o)) and o[fx.prop(i, "mesure")] == 1); continue
            ok(f"{'depart' if out else 'arrivee'} {k} : des cles a partir de la tete", f and min(f) == 5 and sc.frame_current == 5, f)
            a, b = surface(o, i, 5), surface(o, i, int(max(f)) + 1); vide, plein = (b, a) if out or k == "PASSE" else (a, b)
            ok(f"{'depart' if out else 'arrivee'} {k} : vide puis plein" if not out else f"depart {k} : plein puis vide", vide < 1e-4 and (b < 1e-4 and surface(o, i, 21) > .2 if k == "PASSE" else plein > .05), (a, b))
            if not out and k == "0":
                anim.arrive(C, o, i, "3"); ok("une autre arrivee remplace la premiere", len([q for c in T().curves_of(o) if f"fx{i}_ouvre" in c.data_path for q in c.keyframe_points]) == 2 and o[fx.prop(i, "entree")] == 3)


@essai("reste")
def _():
    o = texte("Let" + "tres"); sc.frame_set(1); text_prets.animate(C, o, "DROP"); i = boite(o, mesure=2, par=3, mx=2, my=2); y = compte_places(o, i); sc.frame_set(6); C.view_layer.update(); z = compte_places(o, i); ok("la boite suit sa lettre", len(z) >= 2 and len({q[1] for q in z}) >= 2, z)
    o = texte("Lettres"); text_prets.animate(C, o, "POP"); i = boite(o, mesure=1); sc.frame_set(6); C.view_layer.update(); w = jaune(image(6)).any(0).sum(); v = jaune(image(50)).any(0).sum(); ok("les lettres visibles : la boite grandit avec elles", 20 < w < v - 20, (int(w), int(v)))
    o = texte("Styles"); lettres.dress(o, (0, 1), color=(1, .1, .1), size=160); boite(o, par=3); ok("styles : une boite par lettre", compte(o, 1) == 6 and not avertis(o), (compte(o, 1), avertis(o)))
    o = texte("Un T\nTu U", .5, "LEFT"); i = boite(o, par=1, mx=6, my=0); a = image(); L = [np.flatnonzero(r)[0] for r in jaune(a) if r.any()]; ok("deux lignes : le meme bord gauche", max(L) - min(L) <= 1, (min(L), max(L)))
    A.add_layer(kind="ELLIPSE"); e = C.object; o = texte("Sur un trace", .4); bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); e = C.object; e.hide_render = True; text_suivi.attach(C, o, e); boite(o, par=2, mx=2, my=2); P = compte_places(o, fx.stack(o)[-1][0]); ok("sur un trace : une boite par mot, le long du trace", len(P) == 3 and len({q[1] for q in P}) == 3 and not avertis(o), P)
    for kind in ("shadow", "glow", "stroke", "extrude", "shatter", "tint", "quatre", "wave", "blur", "echo"):
        o = texte(); boite(o, cache=1, ouvre=80, par=2); fx.add(C, o, kind); fx.rebuild(o); C.view_layer.update(); ok(f"avec {kind}", image().max() > .3 and not avertis(o), avertis(o))
    for b in ("", "   ", "\n\n", "a"):
        o = texte(b); [boite(o, par=p, cache=c) for p, c in ((0, 0), (2, 1), (3, 3))]; ok(f"texte {b!r}", not avertis(o), avertis(o))
    A.add_layer(kind="RECT"); ok("pas sur une forme", not fx_pile.fits(C.object, "boite") and not A.box.poll()); ok("dans la liste des effets", "boite" in fx_table.FX)


@essai("bouton")
def _():
    from bl_ext.user_default.nemo_kit import fx_choisis; fx_choisis.put("boite", "simple")
    o = texte("Un deux trois"); T().pick(C, [o]); A.box(); ok("le bouton pose une boite", [q[1] for q in fx.stack(o)] == ["boite"] and compte(o, 1) == 1); A.box(); ok("et une deuxieme", len(fx.stack(o)) == 2)
    o = texte("Un deux trois"); T().pick(C, [o]); bpy.ops.object.mode_set(mode="EDIT")
    for q in range(20): bpy.ops.font.move(type="PREVIOUS_CHARACTER")
    for q in range(3): bpy.ops.font.move(type="NEXT_CHARACTER")
    for q in range(4): bpy.ops.font.move_select(type="NEXT_CHARACTER")
    A.box(); i = fx.stack(o)[0][0]; ok("sur le mot choisi", o.mode == "OBJECT" and o[fx.prop(i, "par")] == 2 and o[fx.prop(i, "lesquels")] == "2" and compte(o, i) == 1, (o.mode, o[fx.prop(i, "par")], o[fx.prop(i, "lesquels")]))
    ok("sans matiere d'essai", len(o.data.materials) == 1 and not lettres.on(o), len(o.data.materials))
    bpy.ops.object.mode_set(mode="EDIT")
    for q in range(20): bpy.ops.font.move(type="PREVIOUS_CHARACTER")
    for q in range(2): bpy.ops.font.move_select(type="NEXT_CHARACTER")
    A.box(i=i); ok("la meme boite sur un autre mot", len(fx.stack(o)) == 1 and o[fx.prop(i, "lesquels")] == "1", o[fx.prop(i, "lesquels")])
    n = len(modeles.MODELS); setattr(C.window_manager, f"ak_boite_{i}", "ruban"); ok("la grille change le modele", o[fx.prop(i, "modele")] == "ruban" and getattr(C.window_manager, f"ak_boite_{i}") == "ruban")


@essai("dehors")
def _():
    from bl_ext.user_default.nemo_kit import explode, export_rive, export_svg, presets
    import json, tempfile
    D = tempfile.mkdtemp(); S = C.scene
    def morceaux(par, by, body="Un deux\ntrois", formes=False, **v): o = texte(body, .5); boite(o, par=par, **v); return explode.text(C, o, by, formes, False)
    garde = lambda L: [[(int(q[fx.prop(i, "par")]), q[fx.prop(i, "lesquels")]) for i, _k, _on in fx.stack(q)] for q in L]
    L = morceaux(2, "WORD"); ok("decompose en mots : chacun garde sa boite", garde(L) == [[(0, "")]] * 3 and [compte(q, 1) for q in L] == [1, 1, 1], garde(L))
    L = morceaux(2, "WORD", lesquels="2, trois"); ok("les mots choisis seulement", garde(L) == [[], [(0, "")], [(0, "")]], garde(L))
    L = morceaux(2, "WORD", grad=3, couleur=(1, 0, 0, 1), couleur2=(0, 0, 1, 1)); ok("chacun sa couleur", [tuple(q[fx.prop(1, "couleur")])[:3] for q in L] == [(1, 0, 0), (0, 0, 1), (1, 0, 0)])
    L = morceaux(3, "WORD", lesquels="2-4"); ok("mots, boites par lettre : le choix suit", garde(L) == [[(3, "2")], [(3, "1, 2")], []], garde(L))
    ok("une boite pour tout le texte n'est a aucun morceau", garde(morceaux(0, "WORD")) == [[], [], []]); L = morceaux(1, "LINE"); ok("en lignes", garde(L) == [[(0, "")]] * 2, garde(L))
    L = morceaux(2, "LETTER", formes=True); ok("en formes : sans boite", garde(L) == [[]] * len(L) and len(L) == 11, len(L))
    o = texte("Un deux"); i = boite(o, par=2, forme=8); a = image(); T().pick(C, [o]); bpy.ops.object.duplicate(); q = C.object; o.hide_render = True; ok("le double garde sa boite", q != o and np.abs(image() - a).max() < .02); q.data.body = "Un deux trois"; fx.rebuild(q); ok("et change seul", (compte(q, i), compte(o, i)) == (3, 2), (compte(q, i), compte(o, i)))
    d = presets.read(o); z = texte("Un deux"); presets.apply(C, z, json.loads(json.dumps(d)), 1); C.view_layer.update(); ok("un prereglage repose la boite", [k for _i, k, _on in fx.stack(z)] == ["boite"] and compte(z, 1) == 2, fx.stack(z)); A.add_layer(kind="RECT"); presets.apply(C, C.object, d, 1); ok("mais pas sur une forme", fx.stack(C.object) == [], fx.stack(C.object))
    o = texte("Un deux"); boite(o, par=2); T().pick(C, [o]); r = A.svg("EXEC_DEFAULT", filepath=D + "/a.svg"); s = open(D + "/a.svg", encoding="utf-8").read(); ok("svg : ecrit, avec sa boite", r == {"FINISHED"} and ("<image" in s or "ffcb" in s.lower() or "ffc" in s.lower()), s[:300])
    r = A.web("EXEC_DEFAULT", kind="LOTTIE", filepath=D + "/a.json"); ok("lottie : dit ce qui manque", r == {"FINISHED"} and "Boîte" in S["ak_web_dit"], S.get("ak_web_dit")); e, n = export_rive.export(C, D + "/rive"); ok("rive : ecrit, et dit ce qui devient image", n > 0, export_rive.told(e)); print("RIVE", export_rive.told(e))


print("FINI", flush=True)
