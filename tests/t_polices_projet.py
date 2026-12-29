"""Les polices du projet : une police dont le fichier a disparu se voit, se retrouve, se remplace partout, lettres à part comprises"""
import sys, os, shutil; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import lettres, polices_projet as P, sysfonts
A = bpy.ops.nemo_kit
trois, vues = [], set()                                 # trois familles différentes de la machine, que Blender sait lire (pas celles des emojis en couleurs)


def lisible(p):
    try: bpy.data.fonts.remove(bpy.data.fonts.load(p))
    except RuntimeError: return False
    return True


for L in sysfonts.index().values():
    for _s, p, _c in L:
        q = sysfonts.sfnt(p) if p.lower().endswith((".ttf", ".otf")) else None
        if q and q[0].split()[0] not in vues and len(trois) < 3 and lisible(p): vues.add(q[0].split()[0]); trois.append(p)
copies = [os.path.join(OUT, f"essai_police_{n}{os.path.splitext(p)[1]}") for n, p in enumerate(trois)]
for p, q in zip(trois, copies): shutil.copy(p, q)
compo(320, 180); F = [bpy.data.fonts.load(p) for p in copies]; noms = [f.name for f in F]


def texte(nom, corps, f):
    A.add_layer(kind="TEXT"); o = bpy.context.object; o.name = nom; o.data.body = corps
    if f: o.data.font = f
    return o


a, b, c, d = texte("a", "Nemo", F[0]), texte("b", "Kit", F[0]), texte("c", "Lettres", None), texte("d", "Autre", F[1])
c.data[f"{lettres.FACE}1"] = F[0]
qui = {f.name: [o.name for o in L] for f, L, _m in P.toutes()}
ok("qui écrit avec quoi, lettres à part comprises", qui[noms[0]] == ["a", "b", "c"] and qui[noms[1]] == ["d"] and noms[2] not in qui and len(qui) == 3 and [L for n, L in qui.items() if n not in noms] == [["c"]], qui); ok("aucune ne manque", not P.manquantes())
bpy.ops.wm.save_as_mainfile(filepath=OUT + "/polices.blend", compress=False)
for q in copies: os.remove(q)
bpy.ops.wm.open_mainfile(filepath=OUT + "/polices.blend"); O = lambda n: bpy.data.objects[n]
L = P.toutes(); ok("fichiers disparus : elles manquent, en tête de liste, sous leur nom", [q[2] for q in L] == [True, True, False] and {q[0].name for q in L[:2]} == set(noms[:2]), [(q[0].name, q[2]) for q in L])
vieille = bpy.data.fonts[noms[0]]; p = P.pareille(vieille); ok("la même police, installée sur la machine", p and sysfonts.sfnt(p)[:2] == sysfonts.sfnt(trois[0])[:2], (noms[0], p, trois[0]))
r = A.font_swap(old=noms[1], name=O("c").data.font.name); ok("remplacée par une autre du projet", r == {"FINISHED"} and O("d").data.font == O("c").data.font)
r = A.fonts_found(); f = O("a").data.font
ok("cherchée sur la machine : tous ses calques la retrouvent, lettres comprises", r == {"FINISHED"} and not P.absente(f) and f == O("b").data.font == O("c").data[f"{lettres.FACE}1"], [(o, O(o).data.font.name) for o in "abc"]); ok("plus rien ne manque, et elle garde son nom", not P.manquantes() and f.name == noms[0], f.name)
r = A.font_swap(old=f.name, filepath=trois[2]); g = O("a").data.font; ok("remplacée par un fichier", r == {"FINISHED"} and g != f and os.path.samefile(bpy.path.abspath(g.filepath), trois[2]) and O("c").data[f"{lettres.FACE}1"] == g)
O("d").data.body_format[0].use_bold = True; O("d").data.font_bold = g; ok("une lettre en gras compte aussi", next(len(L) for q, L, _m in P.toutes() if q == g) == 4); O("d").data.body_format[0].use_bold = False
A.font_layers(name=g.name); ok("ses calques se sélectionnent", {o.name for o in bpy.context.selected_objects} == {"a", "b", "c"}, [o.name for o in bpy.context.selected_objects])
ok("« normale » ne compte pas dans un nom", P._nu("Une Police Regular") == P._nu("UnePolice"))
