"""Une langue de plus que le français et l'anglais : noms d'effets compris d'une langue à l'autre, texte absent dit en anglais, chinois coupé en lignes, recherche, contrôle d'un dictionnaire"""
GARDE = "Flou|Lueur|Rayon|Opacité|Position"
import json, os, sys; R = os.environ["R"]; sys.path.insert(0, os.environ["AK_TESTS"]); sys.path.append(R + "/langues")
from commun import *
from bl_ext.user_default.nemo_kit import bouches, exprs, expr_commandes, finder, fx, langue, lignes_texte, parcours_bulle, script_host
C = bpy.context; LA, vrai = langue.LANGUE, langue._path


def relit(chemin):
    """Le kit relit ses dictionnaires, celui du chinois étant là-bas"""
    langue._path = chemin; langue.ailleurs.cache_clear(); langue._autres.cache_clear()
    for d in (langue._dicos, langue._back, langue._affiches): d.pop("zh", None)


def faux(l):
    langue.LANGUE, langue.EN = l, l != "fr"


# ---- un petit dictionnaire chinois, comme s'il était livré
F, Q = langue.fr(fx.FX["blur"][0]), langue.fr(fx.FX["blur"][3][0][1])
if LA != "zh":
    P = os.path.join(OUT, "zh.json"); json.dump({"py": {F: "模糊", "Lueur": "发光"}, "js": {}, "noms": {"模糊": F, "模糊度": Q}}, open(P, "w", encoding="utf-8"), ensure_ascii=False)
    relit(lambda l: P if l == "zh" else vrai(l))
    ok("le menu propose les trois langues", [k for k, _n in langue.offertes()] == ["fr_FR", "en_US", "zh_HANS"], langue.offertes())
    faux("zh"); en = langue.dico("en")["py"]
    ok("traduit", langue.dico()["py"][F] == "模糊"); ok("pas encore traduit : en anglais, pas en français", langue.dico()["py"]["Opacité"] == en["Opacité"] != "Opacité", langue.dico()["py"]["Opacité"])
    ok("nom des nœuds retrouvé", (langue.fr("模糊"), langue.fr("模糊度"), langue.fr(en[F])) == (F, Q, F)); ok("nom anglais d'un texte chinois", langue.anglais("发光") == en["Lueur"], langue.anglais("发光"))
    ok("les autres noms, depuis le chinois", langue.ailleurs("模糊")[:2] == (F, en[F]), langue.ailleurs("模糊"))
    n = len(finder.CMDS); finder.CMDS.append(("模糊", "柔化，高斯, 光晕、SVG 导出", "x", {}, 0)); vus = [e[1].partition("  →")[0] for e in finder._entries() if e[1].endswith("→  模糊")]
    ok("recherche : mots chinois courts, virgules chinoises, nom anglais", {"柔化", "高斯", "光晕", "SVG 导出", en[F]} <= set(vus), vus)
    ok("un script trouve la commande par son nom anglais", script_host.menu(en[F]) == script_host.menu("模糊") == 900000 + n, script_host.menu(en[F])); finder.CMDS.pop()
    faux(LA); langue.ailleurs.cache_clear()

# ---- une expression écrite dans une langue marche dans les autres
compo(400, 300); bpy.ops.nemo_kit.add_layer(kind="RECT"); a = C.object; a.name = "A"; bpy.ops.nemo_kit.add_layer(kind="TEXT"); o = C.object; fx.add(C, a, "blur"); i = next(i for i, k, _on in fx.stack(a) if k == "blur"); fx.set_param(a, i, fx.FX["blur"][3][0], 7); C.view_layer.update(); exprs.settle()
for n, l in enumerate(("fr", "en", "zh"), 2):
    e, q = (F, Q) if l == "fr" else (langue.affiche(F, l), langue.affiche(Q, l)); t = f'thisComp.layer("A").effect("{e}")("{q}") * {n}'; bad = expr_commandes.put(o, exprs.TEXT, t); sc.frame_set(n)
    ok(f"expression écrite en {l}", not bad and o.data.body == str(7 * n), (t, bad, o.data.body))
relit(vrai)

# ---- le chinois s'écrit sans espaces
t = "把图层拖到时间轴上，按 ‹P› 显示位置，然后按住 ‹Shift› 移动。（可以撤销）"; L = lignes_texte.lignes(t, 20)
ok("aucune ligne trop longue", max(map(lignes_texte.cells, L)) <= 20 and len(L) > 2, L); ok("rien ne se perd", "".join(L).replace(" ", "") == t.replace(" ", ""), L)
ok("ni virgule en tête, ni parenthèse en queue", not any(x[0] in "，。）" or x[-1] in "（" for x in L), L); s = "Une phrase française se coupe aux espaces, comme avant"; ok("les autres langues comme avant", lignes_texte.lignes(s, 20) == __import__("textwrap").wrap(s, 20))
W = parcours_bulle.wrap(t, 13, 160); ok("visite guidée : rien ne déborde", len(W) > 2 and max(x + n for l in W for _m, _k, x, n in l) <= 160, [round(max(x + n for _m, _k, x, n in l)) for l in W]); ok("les touches restent des touches", [m for l in W for m, k, _x, _n in l if k] == ["P", "Shift"])
W = parcours_bulle.wrap(s, 13, 160); ok("une espace entre deux mots", all(b[2] > a[2] + a[3] for l in W for a, b in zip(l, l[1:])))

# ---- le contrôle d'un dictionnaire
import autre
py, js = autre.faux(); mal = lambda **d: autre.controle({**py, **d.get("py", {})}, {**js, **d.get("js", {})})[0]; k = next(k for k in py if "{0}" in k and "{1}" in k); j = next(k for k in js if '"' in k)
ok("un dictionnaire entier passe", not mal(), mal()[:3]); ok("chaque texte change", sum(a == b for a, b in py.items()) < 80); ok("trou oublié", len(mal(py={k: "复制"})) == 1); ok("touche oubliée", len(mal(py={next(k for k in py if "‹" in k): "复制"})) == 1); ok("trou de trop", len(mal(py={"Opacité": "不透明度 {4}"})) == 1)
s = "{0} élément{1} " + "copié{2}"; ok("le « s » du pluriel français ne suit pas en chinois", autre.pluriels()[s] == {"{1}", "{2}"} and not mal(py={s: "已复制 {0} 项"}) and "pluriel" in str(mal(py={s: "已复制 {0} 项{1}"})), (autre.pluriels().get(s), mal(py={s: "已复制 {0} 项"})))
ok("la bouche du « l » n'est pas une langue parlée", autre.anglais()[0][next(langue.fr(n) for k, n, _s in bouches.ROLES if k == "TONGUE")] == "Tongue up")
ok("deux effets du même nom", "Lueur" in str(mal(py={"Lueur": py["Flou"]})), mal(py={"Lueur": py["Flou"]})); ok("guillemets d'un script", len(mal(js={j: "复制"})) == 1); ok("ce qui manque est listé", len(autre.manque({}, {})) == len(py) + len(js))
from bl_ext.user_default.nemo_kit import projet_filtres, rive_options, tous_ensemble
ok("« Images » : des photos dans le projet, pas des images du temps", projet_filtres.NAMES["IMAGE"] == (langue.dico()["py"]["Images " + "(photo)"] if langue.EN else "Im" + "ages") != langue.dico()["py"]["Im" + "ages"], projet_filtres.NAMES["IMAGE"])
M = ("Gau" + "che", "Droi" + "te"); D_ = [n for _k, n, _i in tous_ensemble.PLACES] + [n for _k, n in rive_options.PLACES]
ok("gauche et droite se disent dans la langue de Blender", all((m in D_) != langue.EN and langue.affiche(m, langue.LANGUE) in D_ for m in M), D_)
print("FIN")
