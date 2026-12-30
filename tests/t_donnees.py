"""Un tableau de données (CSV, TSV, JSON) lu dans une expression : nombres et textes, virgule décimale, fichier modifié, renommé, parti ; projet repris dans un autre"""
import json, os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import autre_projet, donnees, expr_complete, exprs, js, projet_liens, projet_lu as P
GARDE = "Bonjour"; DIT = {"mal écrit": ("badly written", "格式有误"), "introuvable : rien.csv": ("not found: rien.csv", "找不到数据表格：rien.csv"), "rien à cette place": ("nothing at this place", "此位置没有内容")}
D = os.path.join(OUT, "donnees"); os.makedirs(D, exist_ok=True)


def ecrit(nom, t, code="utf-8"):
    p = os.path.join(D, nom)
    with open(p, "w", encoding=code, newline="") as f: f.write(t)
    return p


def vaut(code, dims=0):
    r = json.loads(exprs.engine().call("__bake", code, o.name, "OPA" if not dims else dims, dims, 0, 1 / 25, 3, 1, 1 / 25, False))
    return r.get("err") or r["v"][-1]


def importe(p): return bpy.ops.nemo_kit.import_footage(filepath=p) == {"FINISHED"}
compo(); bpy.ops.nemo_kit.add_layer(kind="TEXT"); o = bpy.context.object
ok("moteur JavaScript", js.available())
csv = ecrit("Villes.csv", 'Ville,Score,Note\r\n"Paris, France",12.5,"dit ""oui"""\r\nLyon,-3,01230\r\n\r\nNice,1e3\r\n')
ok("import CSV", importe(csv) and [t.name for t in donnees.tous()] == ["Villes.csv"], [t.name for t in donnees.tous()])
for code, v in {'footage("Villes.csv").sourceData.length': 3, 'footage("villes.CSV").sourceData[0].Score * 2': 25, 'footage("Villes.csv").dataValue([1, 2])': 1000, 'footage("Villes.csv").dataValue(["Score", 1])': -3}.items(): ok(code, vaut(code) == v, vaut(code))
for code, v in {'footage("Villes.csv").sourceData[0].Ville': "Paris, France", 'footage("Villes.csv").sourceData[0].Note': 'dit "oui"', 'footage("Villes.csv").sourceData[1].Note': "01230", 'footage("Villes.csv").sourceData[2].Note + "|"': "|",
                'footage("Villes.csv").sourceData.map(function (r) { return r.Ville; }).join("/")': "Paris, France/Lyon/Nice", 'footage("Villes.csv").sourceText.split("\\n")[2]': "Lyon,-3,01230", 'footage("Villes.csv").name': "Villes.csv"}.items(): ok(code, vaut(code, "text") == v, vaut(code, "text"))
tri = 'd = footage("Villes.csv").sourceData; d.shift(); d[0].Score = d[0].Score * 2; d[0].Score'
ok("changer le tableau dans l'expression : il est neuf a chaque image", vaut(tri) == -6, vaut(tri))
importe(ecrit("fr.csv", "Mois;Ventes;Ventes;\nJanvier;3,5;7;x\n", "cp1252")); ok("tableur francais : points-virgules et virgule decimale", vaut('r = footage("fr.csv").sourceData[0]; r.Ventes + r["Ventes 2"]') == 10.5, vaut('footage("fr.csv").sourceData[0].Ventes'))
ok("colonne sans nom", vaut('footage("fr.csv").sourceData[0]["Colonne 4"]', "text") == "x")
importe(ecrit("acc.tsv", "Clé\tTexte\né\t1,5\n", "utf-16")); ok("TSV en UTF-16", vaut('footage("acc.tsv").sourceData[0]["Clé"] + footage("acc.tsv").sourceData[0].Texte', "text") == "é1.5", vaut('footage("acc.tsv").sourceText', "text"))
importe(ecrit("infos.json", '{"titre": "Bonjour", "points": [[1, 2], [30, 40]], "__proto__": {"x": 1}}'))
ok("JSON", vaut('footage("infos.json").sourceData.points[1]', 2) == [30, 40] and vaut('footage("infos.json").dataValue([1, 0, 1])') == 2 and vaut('footage("infos.json").dataValue(["titre"])', "text") == "Bonjour", vaut('footage("infos.json").dataValue([1, 0, 1])'))
ok("JSON lu avec JSON.parse par l'expression elle-meme", vaut('JSON.parse(footage("infos.json").sourceText).points[0][1]') == 2)
importe(ecrit("faux.json", "alert(1)")); ok("rien n'est execute", "mal écrit" in str(vaut('footage("faux.json").sourceData')), vaut('footage("faux.json").sourceData'))
ok("un tableau absent le dit", "introuvable : rien.csv" in str(vaut('footage("rien.csv").sourceData')), vaut('footage("rien.csv").sourceData'))
ok("une case absente le dit", "rien à cette place" in str(vaut('footage("Villes.csv").dataValue([9, 9])')), vaut('footage("Villes.csv").dataValue([9, 9])'))
ok("sa propre variable « footage »", vaut("footage = 5; footage") == 5 and vaut('footage("Villes.csv").sourceData.length') == 3)
os.makedirs(os.path.join(D, "b"), exist_ok=True); ecrit("b/Villes.csv", "a\n1\n")
print("PREVU Le projet a déjà un tableau nommé"); print("PREVU The project already has"); ok("deux tableaux du meme nom : le second est refuse", not importe(os.path.join(D, "b", "Villes.csv")) and len(donnees.tous()) == 5)

# ---- une vraie expression, qui suit le fichier
exprs.engine(); from bl_ext.user_default.nemo_kit import expr_commandes, expr_notes
def pose(p, t): R = expr_notes.recs(o); R[p] = {"t": t, "on": True, "v": 9, "base": exprs.base(o, p)}; expr_notes._save(o, R); exprs.settle()
pose(expr_notes.TEXT, 'footage("Villes.csv").sourceData[1].Ville')
def corps(): exprs.settle(); return exprs.post(o, expr_notes.TEXT, 1)
ok("un texte vient du tableau", corps() == "Lyon", corps())
t = donnees.trouve("Villes.csv"); ok("fichier intact : rien ne bouge", not donnees.relit(t))
ecrit("Villes.csv", "Ville,Score\nA,1\nBrest,2\n"); ok("fichier change : le texte aussi", donnees.relit(t) and corps() == "Brest", corps())
x = P.find("M:" + csv); ok("panneau Projet : un element, et qui s'en sert", x and x.kind == "DATA" and P.known(True)[0].get(x.key) == [(sc.name, o.name)], x and P.known(True)[0].get(x.key))
n = projet_liens.replace(x, ecrit("Autres.csv", "Ville\nA\nLille\n")); ok("remplace par un autre fichier : l'expression suit le nom", n == (1, "") and corps() == "Lille" and 'footage("Autres.csv")' in expr_notes.rec(o, expr_notes.TEXT)["t"], (n, corps()))
os.remove(os.path.join(D, "Autres.csv")); blend = os.path.join(D, "p.blend"); bpy.ops.wm.save_as_mainfile(filepath=blend)
nom, scn = o.name, sc.name
bpy.ops.wm.open_mainfile(filepath=blend); o = bpy.data.objects[nom]; ok("projet rouvert, fichier parti : le tableau est dans le projet", corps() == "Lille", corps())
ok("completion", [q[0] for q in expr_complete.suggest('footage("', 9, lambda k, *_a: ["Autres.csv"] if k == "file" else [])[1]] == ["Autres.csv"])
bpy.ops.wm.read_homefile(use_empty=False); import commun; sc = commun.sc = bpy.context.scene; compo()
autre_projet.layers(bpy.context, blend, scn); o = next(q for q in bpy.context.scene.objects if q.type == "FONT")
ok("calque repris dans un autre projet : son tableau vient avec, et lui seul", corps() == "Lille" and [donnees.nom(t) for t in donnees.tous()] == ["Autres.csv"], (corps(), [donnees.nom(t) for t in donnees.tous()]))
