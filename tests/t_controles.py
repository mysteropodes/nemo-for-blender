"""Contrôles pour expressions : le type que reçoit l'expression, clés, saisies refusées, recalcul, copies, relecture. NEMO_KIT_JS=<QuickJS> compare les deux moteurs."""
import os, sys, json, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, units, fx, fx_pile, fx_clip, js, expr_complete, expr_field, presets, scripts, skin, tl_valeurs, tl_data
GARDE = "Cible"
T = units.T(); C = bpy.context; ops = bpy.ops.nemo_kit; LIB = os.environ.get("NEMO_KIT_JS")
def neuf(kind="RECT", nom="A"): ops.add_layer(kind=kind); o = C.object; o.name = nom; C.view_layer.update(); return o
def q_(k, n=0): return fx.FX[k][3][n]
def num(o, k): return next(i for i, s, _on in fx.stack(o) if s == k)
def met(o, k, v, n=0): e = fx.set_param(o, num(o, k), q_(k, n), v); C.view_layer.update(); exprs.settle(); return e
def dit(o, t, f=1):
    """Ce que vaut l'expression, en texte"""
    e = expr_commandes.put(o, exprs.TEXT, t); sc.frame_set(f); return e or o.data.body
def typ(o, t, f=1): return dit(o, f'var q = {t}, v = q && q.__prop ? q.value : q; (typeof v == "function" ? "calque " + v.name : Array.isArray(v) ? "tableau " + JSON.stringify(v) : typeof v + " " + JSON.stringify(v))', f)
SORTES = ("slider", "angle", "color", "check", "point", "layer", "point3", "menu", "integer", "string", "array", "object", "matrix")
TYPES = {"slider": "number 12.5", "angle": "number 90", "color": "tableau [1,0,0,1]", "check": "number 1", "point": "tableau [960,540]", "layer": "calque Cible", "point3": "tableau [960,540,-20]", "menu": "number 2", "integer": "number 7",
         "string": 'string "Été, « ok »"', "array": 'tableau [1,"deux",[3,4],true,null]', "object": 'object {"nom":"Zoé","n":-2.5,"l":[1,2]}', "matrix": "tableau [[1,2],[3,4.5]]"}
def moteur(sorte):
    if sorte == "mac": os.environ.pop("NEMO_KIT_JS", None)
    elif LIB: os.environ["NEMO_KIT_JS"] = LIB
    js._lib = None; exprs._engine = None; exprs._data.clear(); exprs._loaded()
def deux():
    """13 contrôles : un calque n'en porte que 12"""
    compo(1920, 1080); sc.frame_start, sc.frame_end = 1, 50; b = neuf("NULL", "Cible"); c, d = neuf("TEXT", "C"), neuf("TEXT", "D")
    for k in SORTES: fx.add(C, d if k == "slider" else c, k)
    met(d, "slider", 12.5); met(c, "angle", 90); met(c, "check", 1); met(c, "layer", b); met(c, "point3", -20, 2); met(c, "menu", 2); met(c, "integer", 6.6)
    met(c, "string", "Été, « ok »"); r = [met(c, "array", '[1, "deux", [3, 4], true, null, ]'), met(c, "object", "{nom: 'Zoé', n: -2.5, /* rien */ l: [1, 2]}"), met(c, "matrix", "[[1, 2], [3, 4.5]]")]
    ok("saisie en écriture JavaScript acceptée", r == [None] * 3, r); return b, c, d
CAS = {'typeof effect("Texte")(1)': "string", 'effect("Texte")(1).length': "11", 'effect("Texte")(1).value.toUpperCase()': "ÉTÉ, « OK »", 'effect("Texte")(1) === "Été, « ok »" ? "oui" : "non"': "oui", 'effect("Texte")(1) + 1': "Été, « ok »1",
       'effect("Tableau")(1).length': "5", 'effect("Tableau")(1)[2][1]': "4", 'let s = 0; for (const x of effect("Tableau")(1).slice(2, 3).flat()) s += x; s': "7", 'effect("Tableau")(1).value.length': "5", 'Array.isArray(effect("Tableau")(1)) ? 1 : 0': "1",
       'effect("Objet JS")(1).nom': "Zoé", 'effect("Objet JS")("Objet JS").value.l[1]': "2", 'const {n, l} = effect("Objet JS")(1); n + l[0]': "-1.5", 'Object.keys(effect("Objet JS")(1))': "nom,n,l", 'JSON.stringify(effect("Objet JS")(1))': '{"nom":"Zoé","n":-2.5,"l":[1,2]}',
       'effect("Matrice")(1)[1][1]': "4.5", 'effect("Matrice")(1).map(r => r[0]).join("/")': "1/3", 'let m = effect("Matrice")(1); m[0][0] = 9; effect("Matrice")(1)[0][0]': "1",
       'switch (effect("Liste déroulante")(1)) { case 1: "un"; break; case 2: "deux"; break; default: "autre" }': "deux", 'effect("Liste déroulante")("Menu") === 2 ? "a" : "b"': "a", '["x", "y", "z"][effect("Dropdown Menu Control")("Menu") - 1]': "y",
       'if (effect("Case à cocher")(1)) "vrai"; else "faux"': "vrai", '!effect("Case à cocher")(1) ? "faux" : "vrai"': "vrai", 'effect("Case à cocher")(1) && effect("Nombre entier")(1) > 6 ? "a" : "b"': "a", 'effect("Checkbox Control")("Checkbox") == true ? 1 : 0': "1",
       'Number.isInteger(effect("Nombre entier")(1).value) ? "entier" : "non"': "entier", 'effect("Nombre entier")("Nombre entier") / 2': "3.5", 'effect("Point 3D")("Point 3D") + [1, 1, 1]': "961,541,-19", 'effect("Point 3D")("Point Z")': "-20", 'effect("3D Point Control")("3D Point")[2]': "-20",
       'effect("Point")("Point") * 2': "1920,1080", 'effect("Point")("Point X")': "960", 'const [x, y] = effect("Point Control")("Point"); x - y': "420", 'length(effect("Point 3D")(1), [960, 540, 0])': "20", 'toComp(effect("Point")(1)).length': "2",
       'effect("Calque")(1).name': "Cible", 'effect("Couleur")(1).length': "4", 'thisComp.layer("D").effect("Curseur")(1) * 2': "25", 'effect("Tableau")(1).valueAtTime(0)[0]': "1"}
def types():
    R = {}
    for m in (["mac"] if sys.platform == "darwin" else []) + (["quick"] if LIB else []):
        moteur(m); b, c, d = deux(); t = {k: typ(c, f'thisComp.layer("{"D" if k == "slider" else "C"}").effect("{fx.FX[k][0]}")(1)') for k in SORTES}; mal = {k: (t[k], v) for k, v in TYPES.items() if t[k] != v}
        ok(f"{m} : les 13 types", not mal, mal); r = {e: dit(c, e) for e in CAS}; mal = {e: (r[e], v) for e, v in CAS.items() if r[e] != v}; ok(f"{m} : {len(CAS)} lectures", not mal, mal); R[m] = t, r
    if len(R) > 1: ok("les deux moteurs donnent pareil", R["mac"] == R["quick"])
    if LIB: moteur("mac")
def refus():
    b, c, d = deux(); dit(c, 'effect("Tableau")(1).length')
    for k, t in (("array", "{a: 1}"), ("array", "[1, 2"), ("array", "[1,, 2]"), ("array", "[1 + 1]"), ("array", "[alert(1)]"), ("array", ""), ("array", "[1]) + (2"), ("object", "[1]"), ("object", "{a: b}"), ("object", "{get a() { return 1 }}"), ("object", "{a: function () {}}"), ("matrix", "[1, 2]"), ("matrix", "[[1, 2], [3]]"), ("matrix", '[["a"]]'), ("array", "[1e999]")):
        i = num(c, k); p = fx.prop(i, q_(k)[0]); was = c[p]; e = met(c, k, t); ok(f"refusé : {k} {t}", e and "undefined" not in e and "Error" not in e and c[p] == was and getattr(c, f"ak_t{i}") == t, e)
    ok("l'expression garde la dernière bonne valeur", dit(c, 'effect("Tableau")(1).length') == "5"); i = num(c, "array"); setattr(c, f"ak_t{i}", "[7, 8]"); C.view_layer.update(); exprs.settle(); sc.frame_set(2); ok("corrigé dans le champ : recalculé seul", c.data.body == "2" and not fx.bad.get((c.name, i)), (c.data.body, fx.bad))
    e = met(c, "object", '{"__proto__": 1, "a b": 2, value: 3}'); ok("noms bizarres", e is None and dit(c, 'var o = effect("Objet JS")(1); o["a b"] + "|" + o.value + "|" + Object.keys(o).length') == "2|3|3", (e, c.data.body))
def suivi():
    b, c, d = deux()
    for k, v, t, attendu in (("string", "neuf", 'effect("Texte")(1)', "neuf"), ("array", "[5]", 'effect("Tableau")(1)[0]', "5"), ("object", "{a: 4}", 'effect("Objet JS")(1).a', "4"), ("matrix", "[[8]]", 'effect("Matrice")(1)[0][0]', "8"), ("integer", 3, 'effect("Nombre entier")(1)', "3"), ("menu", 3, 'effect("Liste déroulante")(1)', "3"), ("point3", 11, 'effect("Point 3D")(1)[0]', "11")):
        expr_commandes.put(d, exprs.TEXT, 'thisComp.layer("C").' + t); met(c, k, v); sc.frame_set(3); ok(f"recalcul depuis un autre calque : {k}", d.data.body == attendu, d.data.body)
    i = num(c, "matrix"); met(c, "matrix", "[[1, 2.123456789], [3, 4]]"); G = [0.0] * 25; G = list(getattr(c, f"ak_m{i}")); G[5] = 7.25; setattr(c, f"ak_m{i}", G); ok("grille : une case change, les autres gardent leur précision", exprs.data(c[fx.prop(i, "matrice")]) == [[1, 2.123456789], [7.25, 4]], c[fx.prop(i, "matrice")])
    T.pick(C, [c]); ops.fx_matrix(i=i, cols=1); ops.fx_matrix(i=i, rows=1); ops.fx_matrix(i=i, rows=-1); ok("grille : colonne en plus", exprs.data(c[fx.prop(i, "matrice")]) == [[1, 2.123456789, 0], [7.25, 4, 0]], c[fx.prop(i, "matrice")])
    i = num(c, "menu"); ops.fx_items(do="OPEN", i=i); c.ak_e0 = "Rouge"; ops.fx_items(do="ADD", i=i); ops.fx_items(do="UP", i=i, j=1); ok("éléments : renommer, ajouter, monter", fx.items(c, i)[:2] == ["Élément 2", "Rouge"] and len(fx.items(c, i)) == 4, fx.items(c, i))
    met(c, "menu", 9); ok("choix borné au nombre d'éléments", c[fx.prop(i, "choix")] == 4, c[fx.prop(i, "choix")]); ops.fx_items(do="REMOVE", i=i, j=3); ok("élément enlevé : le choix suit", c[fx.prop(i, "choix")] == 3); p = fx.path(i, "choix"); ok("timeline : le nom de l'élément", tl_valeurs.value_cells(c, p) == [(None, "Élément 3")], tl_valeurs.value_cells(c, p))
def cles():
    b, c, d = deux()
    def K(k, n, *V):
        p = fx.path(num(c, k), q_(k, n)[0])
        for f, v in V: sc.frame_set(f); met(c, k, v, n); T.key_if_animated(C, c, p, None) if T.curves_for(c, p) else tl_data.add_key(c, p, None, f)
        return p
    p = K("integer", 0, (1, 0), (11, 5)); V = [float(dit(c, 'effect("Nombre entier")(1)', f)) for f in range(1, 12)]; ok("entier animé : jamais de virgule", V == [0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5] and type(c[p[2:-2]]) is int, V)
    S = [(sc.frame_set(f), c[p[2:-2]])[1] for f in range(1, 12)]; ok("entier : le champ montre ce que lit l'expression", S == V, S)
    K("menu", 0, (1, 1), (11, 3)); V = [dit(c, 'effect("Liste déroulante")(1)', f) for f in (1, 6, 10, 11)]; ok("liste animée : tient jusqu'à la clé", V == ["1", "1", "1", "3"], V)
    K("check", 0, (1, 1), (11, 0)); V = [dit(c, 'effect("Case à cocher")(1)', f) for f in (1, 6, 10, 11)]; ok("case animée : 0 ou 1, rien entre", V == ["1", "1", "1", "0"], V)
    K("point3", 2, (1, 0), (11, 100)); ok("point 3D animé, et ses clés lues d'un bloc", dit(c, 'effect("Point 3D")(1)', 6) == "960,540,50" and dit(c, 'var p = effect("Point 3D")(1); p.numKeys + "|" + p.key(2).value + "|" + p.valueAtTime(0)[2] + "|" + (p.velocityAtTime(.2)[2] > 100)') == "2|960,540,100|0|true", c.data.body)
    ok("lignes de la timeline", {fx_pile.spec(c, p)[2][0] for p in fx_pile.paths(c)} == {"degres", "teinte_c", "case", "px", "py", "pz", "choix", "entier"}, [p for p in fx_pile.paths(c)])
    e = expr_commandes.put(d, fx.path(1, "curseur"), "time * 3"); i = num(c, "integer"); p = fx.path(i, "entier"); from bl_ext.user_default.nemo_kit.courbes import _drop; _drop(c, p); e = expr_commandes.put(c, p, "2.6 + time"); sc.frame_set(1); ok("expression sur l'entier : arrondie, même résultat partout", e is None and c[p[2:-2]] == 3 and dit(d, 'thisComp.layer("C").effect("Nombre entier")(1)') == "3", (e, c[p[2:-2]], d.data.body)); exprs.remove(c, p); ok("expression retirée : reste un entier", type(c[p[2:-2]]) is int, repr(c[p[2:-2]]))
def survie():
    global sc
    b, c, d = deux(); E = {k: typ(c, f'thisComp.layer("C").effect("{fx.FX[k][0]}")(1)') for k in SORTES[1:]}
    def pareil(nom, o): r = {k: typ(d, f'thisComp.layer("{o.name}").effect("{fx.FX[k][0]}")(1)') for k in SORTES[1:]}; m = {k: (r[k], v) for k, v in E.items() if r[k] != v}; ok(nom, not m, m)
    T.pick(C, [c]); ops.duplicate(); x = C.object; pareil("dupliquer le calque", x); fx.set_param(x, num(x, "array"), q_("array"), "[0]"); ok("la copie est indépendante", c[fx.prop(num(c, "array"), "tableau")] != "[0]")
    y = neuf("NULL", "Y"); T.pick(C, [c]); C.view_layer.objects.active = c; [fx_clip.pick(("FX", c.name, i, k), n > 0) for n, (i, k, _on) in enumerate(fx.stack(c))]; fx_clip.copy(C); T.pick(C, [y]); n, lost = fx_clip.paste(C); C.view_layer.update(); pareil("copier-coller les effets", y); ok("rien de perdu, un entier reste un entier", not lost and type(y[fx.prop(num(y, "integer"), "entier")]) is int, lost)
    exprs.remove(c, exprs.TEXT); z = neuf("NULL", "Z"); perdu = presets.apply(C, z, json.loads(json.dumps(presets.read(c, "NONE"))), 1); C.view_layer.update(); fx.set_param(z, num(z, "layer"), q_("layer"), b); pareil("préréglage enregistré puis posé", z)
    n = len(fx.stack(z)); T.pick(C, [z]); ops.fx_edit(do="RESET", i=num(z, "matrix")); ok("réinitialiser", exprs.data(z[fx.prop(num(z, "matrix"), "matrice")]) == [[1, 0, 0], [0, 1, 0], [0, 0, 1]])
    p = OUT + "/controles.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False); bpy.ops.wm.open_mainfile(filepath=p); sc = bpy.context.scene; import commun; commun.sc = sc; d, c = bpy.data.objects["D"], bpy.data.objects["C"]; pareil("enregistrer, rouvrir", c); ok("rouvert : entier et éléments", type(c[fx.prop(num(c, "integer"), "entier")]) is int and len(fx.items(c, num(c, "menu"))) == 3)
    ed = bpy.ops.ed; ed.undo_push(message="avant"); T.pick(bpy.context, [c]); i = num(c, "object"); fx.set_param(c, i, q_("object"), "{b: 1}"); ed.undo_push(message="objet"); ed.undo(); c = bpy.data.objects["C"]; ok("annuler rend l'ancien objet", "Zoé" in c[fx.prop(i, "objet")], c[fx.prop(i, "objet")])
def anciens():
    """Un point posé par une version d'avant : effect("Point")(1) y reste X seul"""
    compo(1920, 1080); c = neuf("TEXT", "C"); i = fx.add(C, c, "point"); del c[fx.prop(i, "groupe")]; ok("ancien projet : (1) et (2) inchangés", (dit(c, 'effect("Point")(1)'), dit(c, 'effect("Point")(2)'), dit(c, 'effect("Point")("Point")')) == ("960", "540", "960,540"))
    fx_clip.pick(("FX", c.name, i, "point")); T.pick(C, [c]); fx_clip.pick(("FX", c.name, i, "point")); fx_clip.copy(C); y = neuf("TEXT", "Y"); fx_clip.paste(C); ok("copié ailleurs : pareil", dit(y, 'effect("Point")(1)') == "960", y.data.body)
def complete():
    b, c, d = deux(); noms = lambda k, l=None, e=None: expr_field.Edit.names(type("F", (), {"o": c})(), k, l, e); S = lambda t: [q[0] for q in expr_complete.suggest(t, len(t), noms)[1]]
    ok("complétion : effets", {"Liste déroulante", "Nombre entier", "Point 3D", "Tableau", "Objet JS", "Matrice", "Texte"} <= set(S('effect("')), S('effect("')); ok("complétion : réglages", S('effect("Point 3D")("') == ["Point 3D", "Point X", "Point Y", "Point Z"] and S('effect("Liste déroulante")("') == ["Menu"], (S('effect("Point 3D")("'), S('effect("Liste déroulante")("')))
    ok("complétion : dans l'objet, ses noms", S('effect("Objet JS")(1).') == ["nom", "n", "l"] and S('var o = effect("Objet JS")(1); o.') == ["nom", "n", "l"], (S('effect("Objet JS")(1).'), S('var o = effect("Objet JS")(1); o.')))
    ok("complétion : texte, tableau, calque", "toUpperCase(" in S('effect("Texte")(1).') and "map(" not in S('effect("Texte")(1).') and "map(" in S('effect("Matrice")(1).') and "transform" in S('effect("Calque")(1).') and "wiggle(" in S('effect("Nombre entier")(1).'))
def script():
    compo(1920, 1080); c = neuf("RECT", "C"); r = scripts.launch(OUT + "/essai.jsx", code="""var l = app.project.activeItem.layer(1), e = l.property("Effects").addProperty("ADBE Dropdown Control"); e.property(1).setPropertyParameters(["Un", "Deux", "Trois"]); e.property(1).setValue(3);
var p = l.property("Effects").addProperty("ADBE Point3D Control"); p.property(1).setValue([1, 2, 3]); if (p.property(1).value[2] != 3) throw Error("point " + p.property(1).value);""")
    ok("script d'After : liste et point 3D", fx.items(c, 1) == ["Un", "Deux", "Trois"] and c[fx.prop(1, "choix")] == 3 and c[fx.prop(2, "pz")] == 3, (r, fx.stack(c)))
for f in (types, refus, suivi, cles, anciens, complete, script, survie):
    try: f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
print("FIN")
