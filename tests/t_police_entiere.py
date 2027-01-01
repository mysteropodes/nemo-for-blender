"""Une police ouverte depuis un fichier : ses lettres en morceaux se refont d'un seul tenant, sans trou sous un effet. Celles d'un projet d'avant ne changent que si on le demande"""
import os, sys, tempfile; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
from bl_ext.user_default.nemo_kit import fx, police_entiere as E, police_unie as P, police_variable as V, polices_google_ui as U, rangement
C, D, N = bpy.context, bpy.data, bpy.ops.nemo_kit
B = open(os.path.join(os.environ["AK_TESTS"], "police_variable.ttf"), "rb").read(); BRUTE = V.Variable(B, []).police(None); UNIE = P.police(BRUTE)
DOS = tempfile.mkdtemp(); rangement.dossier = lambda path="": (os.makedirs(os.path.join(DOS, path), exist_ok=True), os.path.join(DOS, path))[1]
def fichier(n, b): p = os.path.join(tempfile.mkdtemp(), n); open(p, "wb").write(b); return p
brut, unie, var = fichier("Ma police-Regular.ttf", BRUTE), fichier("Unie.ttf", UNIE), fichier("Variable.ttf", B)
def surface(o):
    C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); m = e.to_mesh(); a = sum(p.area for p in m.polygons); e.to_mesh_clear(); return a
def texte(f=None):
    N.add_layer(kind="TEXT"); o = C.object; o.data.body = "T"
    if f is not None: o.data.font = f; fx.rebuild(o)
    return o
def sous_effet(o): fx.add(C, o, "texte"); fx.rebuild(o); return surface(o)
compo(480, 270)

# ---------- une police ouverte par le kit
plein = surface(texte(D.fonts.load(unie))); o = texte(); N.text_font(filepath=brut); f = o.data.font
ok("ouverte depuis un fichier : refaite et rangée dans le projet", U.unie(f) and f.packed_file and os.path.basename(f.filepath) == "Ma police-Regular.ttf", f.filepath)
ok("la même lettre", abs(surface(o) - plein) < plein * 1e-3); t = sous_effet(o); ok("sans trou sous un effet", abs(t - plein) < plein * 2e-3, (plein, t))
n = len(D.fonts); ok("demandée encore : la même, pas une de plus", E.charge(brut) == f and len(D.fonts) == n)
ok("déjà d'un seul tenant : le fichier tel quel", E.charge(unie).filepath == unie); ok("une police variable garde ses axes", E.charge(var).filepath == var and not E.coupee(E.charge(var), "T"))
ok("ce qui n'est pas une police : rien à refaire", E.refaite(b"pas une police") is None)
open(brut, "wb").write(UNIE); os.utime(brut, (1, 1)); ok("le fichier a changé : il est relu", E.charge(brut).filepath == brut); open(brut, "wb").write(BRUTE)

# ---------- un texte d'un projet d'avant
vieille = D.fonts.load(brut, check_existing=False); vieille.name = "La vieille"; a, b = texte(vieille), texte(vieille); t = sous_effet(a); ok("telle quelle, elle a des trous sous un effet", t < plein * .97, (plein, t))
ok("le volet attend de savoir", E.coupee(vieille, "T", voir=False) is None); ok("il le dit quand une lettre du texte est en morceaux", E.coupee(vieille, "T") and E.coupee(vieille, "T", voir=False)); ok("pas pour une lettre d'une pièce, ni un signe absent", not E.coupee(vieille, "I\n漢"))
ok("ni pour la police de Blender, ou une police refaite", not E.coupee(D.fonts.load("<builtin>", check_existing=True), "T") and not E.coupee(f, "T"))
C.view_layer.objects.active = a; r = N.font_whole(name="La vieille"); ok("le bouton la refait dans tous ses textes, et l'ancienne ne sert plus", r == {"FINISHED"} and not D.user_map(subset=[q for q in D.fonts if q.name == "La vieille"]).get(D.fonts.get("La vieille")) and a.data.font == b.data.font and U.unie(a.data.font), (r, a.data.font.name, a.data.font.filepath))
ok("plus de trou", abs(surface(a) - plein) < plein * 2e-3, (plein, surface(a))); ok("une deuxième fois : rien à faire", N.font_whole(name=a.data.font.name) == {"CANCELLED"})

# ---------- rien ne s'écrit sur la machine
def refus(path=""): raise OSError("pas le droit")
rangement.dossier = refus; E._faites.clear(); ok("sans droit d'écrire, la police telle quelle", E.charge(brut).filepath == brut)
print("FIN", flush=True)
