"""Un calque de texte porte le nom de son contenu tant qu'on ne l'a pas renommé ; renommer un calque, un dossier ou une compo posée fait suivre les expressions"""
GARDE = "Cible"
import bpy, os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
import commun
from commun import *
from bl_ext.user_default.nemo_kit import comp, comp_lien, dossier, expr_commandes, exprs, folders, nommer, noms_texte as N, precomp, renommer, source_text, units
C = bpy.context; NK = bpy.ops.nemo_kit; T = units.T(); up = lambda: C.view_layer.update()
def texte(s=None):
    NK.add_layer(kind="TEXT"); o = C.object
    if s is not None: o.data.body = s; up()
    return o
def choisir(*Q):
    for o in C.scene.objects: o.select_set(False)
    for o in Q: o.select_set(True)
    C.view_layer.objects.active = Q[0]
def dit(o, p): r = exprs.rec(o, p); return r["t"] if r else None
compo(); sc = C.scene
a = texte(); ok("un texte neuf", a.name == "Texte" and N.auto(a), a.name); a.data.body = "Bonjour"; up(); ok("suit son contenu", a.name == "Bonjour", a.name)
a.data.body = "Deux\nlignes  et des   espaces"; up(); ok("retours à la ligne", a.name == "Deux lignes et des espaces", a.name)
a.data.body = "Une phrase très longue qui raconte tout ce qui se passe dans ce plan, du début jusqu'à la fin"; up(); ok("très long : coupé à un mot", a.name.endswith("…") and len(a.name) <= 61 and a.name.startswith("Une phrase très longue"), a.name)
a.data.body = "é" * 300; up(); ok("un seul mot très long", len(a.name) <= 61 and N.auto(a), len(a.name)); a.data.body = "suite"; up(); ok("… et il suit encore", a.name == "suite", a.name)
a.data.body = ""; up(); ok("vide : Texte", a.name == "Texte", a.name); a.data.body = "   \n "; up(); ok("que des blancs : pareil", a.name == "Texte", a.name); a.data.body = "Titre"; up()
q = texte("Prix 3.500"); q.data.body = "Prix 3.600"; up(); n = q.name; up(); ok("finit comme un numéro de copie", n == "Prix 3.600" and q.name == n, q.name); q.data.body = "Prix 3"; up(); ok("… et suit encore", q.name == "Prix 3", q.name)
# à la main
choisir(a); NK.layer_rename(new_name="Mon titre"); a.data.body = "Autre chose"; up(); ok("renommé à la main : garde son nom", a.name == "Mon titre" and not N.auto(a), a.name)
NK.layer_rename(new_name=""); ok("nom vidé : reprend son contenu", a.name == "Autre chose", a.name); a.data.body = "Encore"; up(); ok("… et le suit de nouveau", a.name == "Encore", a.name)
a.name = "Ailleurs"; a.data.body = "Non"; up(); ok("renommé dans un champ de Blender : pareil", a.name == "Ailleurs", a.name); nommer.name(a, ""); ok("remis", a.name == "Non")
# deux textes pareils, copie
b = texte("Non"); ok("même contenu : un numéro", b.name == "Non.001", b.name); b.data.body = "Oui"; up(); ok("le deuxième suit le sien", b.name == "Oui" and a.name == "Non", (a.name, b.name))
choisir(b); NK.duplicate() if hasattr(NK, "duplicate") and "NEMO_KIT_OT_duplicate" in dir(bpy.types) else bpy.ops.object.duplicate(); d = C.object; ok("copie : le même nom, avec un numéro", d != b and d.name == "Oui.001", d.name); d.data.body = "Copie"; up(); ok("la copie suit son propre contenu", d.name == "Copie" and b.name == "Oui", (d.name, b.name))
# anciens projets, imports
cu = bpy.data.curves.new("x", "FONT"); cu.body = "Vieux"; v = bpy.data.objects.new("Nom d'avant", cu); sc.collection.objects.link(v); up(); v.data.body = "Changé"; up(); ok("ancien projet : garde son nom", v.name == "Nom d'avant", v.name)
# expressions
e = texte("Cible"); f = texte("Suiveur"); expr_commandes.put(f, "location", 'thisComp.layer("Cible").position'); e.data.body = 'Dit "oui"'; up(); ok("l'expression cite le nouveau nom", dit(f, "location") == 'thisComp.layer("Dit \\"oui\\"").position', dit(f, "location")); ok("… et marche", not exprs.rec(f, "location").get("err"), exprs.rec(f, "location"))
choisir(e); NK.layer_rename(new_name="Cible 2"); ok("renommé à la main : l'expression suit", dit(f, "location") == 'thisComp.layer("Cible 2").position', dit(f, "location"))
# texte animé
g = texte("Un"); sc.frame_set(1); source_text.key(g, 1); sc.frame_set(20); g.data.body = "Deux"; up(); source_text.edited(g); up(); K = source_text.keys(g); L = []
for i in (1, 10, 20, 30, 5): sc.frame_set(i); up(); L.append((g.data.body, g.name))
ok("animé par clés : le nom ne bouge pas à la lecture", len(K) == 2 and {n for _b, n in L} == {"Un"} and {b_ for b_, _n in L} == {"Un", "Deux"}, L)
sc.frame_set(1); g.data.body = "Premier"; up(); source_text.edited(g); up(); up(); ok("la première clé change : le nom aussi", g.name == "Premier", (g.name, source_text.keys(g)))
h = texte("Compteur"); expr_commandes.put(h, exprs.TEXT, "Math.round(time * 10)"); L = set()
for i in (1, 10, 30): sc.frame_set(i); up(); L.add((h.data.body, h.name))
ok("par une expression : le nom reste", {n for _b, n in L} == {"Compteur"} and len(L) == 3, L)
# dossier
choisir(b, d); NK.folder(do="NEW") if False else NK.folder("EXEC_DEFAULT"); c = dossier.folder_any(C.object) if precomp.is_ctl(C.object) else next(iter(sc.collection.children)); k = precomp.ctl(c); print("DOSSIER", c.name, k and k.name)
expr_commandes.put(f, "location", f'thisComp.layer("{(k or c).name}").position'); NK.folder_rename("EXEC_DEFAULT", old=c.name, name="Titres"); ok("dossier renommé, l'expression suit", c.name == "Titres" and (not k or dit(f, "location") == 'thisComp.layer("Titres").position'), (c.name, dit(f, "location")))
ok("dossier : nom vide refusé", NK.folder_rename("EXEC_DEFAULT", old="Titres", name="  ") == {"CANCELLED"} and c.name == "Titres")
# compo posée : l'origine suit son contenu, ses reflets portent le même nom
from bl_ext.user_default.nemo_kit import comp_layer as cl, layers
def va(s): C.window.scene = s; commun.sc = s
def tri(): s = C.scene; folders.settle(s); layers.sync_stack(s); cl.settle(s); T.refresh_visibility(s); up()
def veille():
    for _ in range(4):
        while cl.follow(): pass
        cl.settle(C.scene); cl.log(); up()
B = bpy.data.scenes.new("Logo"); comp.setup(B, 480, 270, 25, 2, (0, 0, 0), "2D", 1); va(B); m = texte("Marque"); tri(); va(sc); k = cl.place(C, B); tri(); M = lambda: [comp_lien.title(x) for x in cl.every(cl.scan(C.scene, k))]
ok("compo posée : même nom dedans", M() == ["Marque"], M()); r = cl.every(cl.scan(sc, k))[0]; r.data.body = "Slogan"; r.update_tag(); up(); veille(); ok("retouché dedans : l'origine et le reflet suivent", m.data.body == "Slogan" and m.name == "Slogan" and M() == ["Slogan"], (m.data.body, m.name, M()))
c = precomp.folder(k, sc); expr_commandes.put(f, "location", f'thisComp.layer("{k.name}").position'); nommer.name(c, "Logo final"); veille(); ok("compo posée renommée, l'expression suit", comp_lien.title(c) == "Logo final" and exprs.rec(f, "location")["t"] == f'thisComp.layer("{k.name}").position' and not exprs.rec(f, "location").get("err"), (c.name, k.name, exprs.rec(f, "location")["t"], [s.name for s in bpy.data.scenes]))
ok("la compo du projet garde le sien", "Logo" in bpy.data.scenes)
