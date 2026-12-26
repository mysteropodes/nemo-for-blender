"""Le tri de la console, sans fenêtre."""
GARDE = "Flou gaussien|Flou directionnel|Ombre portée|Teinte et saturation|Déplacement turbulent"
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import console, console_tri as ct
L = [(k, ct.nu(k), [ct.nu(w) for w in a], 0) for k, a in (("Flou gaussien", ["Gaussian Blur"]), ("Flou directionnel", ["Directional Blur"]), ("Ombre portée", ["Drop Shadow"]), ("Teinte et saturation", ["Hue/Saturation"]), ("Déplacement turbulent", ["Turbulent Displace"]))]
haut = lambda q, u={}: [L[i][0] for i in ct.tri(q, L, u)]
ok("début de mot", haut("flou")[:2] == ["Flou gaussien", "Flou directionnel"], haut("flou")); ok("nom anglais", haut("drop")[0] == "Ombre portée"); ok("sans accent", haut("deplacement")[0] == "Déplacement turbulent")
ok("initiales", haut("gb")[0] == "Flou gaussien", haut("gb")); ok("deux mots, dans le désordre", haut("blur dir") == ["Flou directionnel"], haut("blur dir")); ok("lettres sautées", "Flou gaussien" in haut("gssn"), haut("gssn")); ok("rien", haut("zzzz") == [])
ok("ce qui sert remonte", haut("flou", {"Flou directionnel": 9})[0] == "Flou directionnel"); ok("rien tapé : les habitudes", haut("", {"Ombre portée": 3}) == ["Ombre portée"])
ok("initiales des noms chinois", [ct.initiales(t) for t in ("高斯模糊", "重做", "2D 动画", "渲染", "调整图层", "Gaussian Blur", "Échelle", "")] == ["gsmh", "cz", "2ddh", "xr", "tztc", "", "", ""], [ct.initiales(t) for t in ("高斯模糊", "重做", "2D 动画", "渲染", "调整图层", "Gaussian Blur", "Échelle", "")])
from bl_ext.user_default.nemo_kit import langue
e = console.Etat(bpy.context.scene); premier = lambda q: (setattr(e, "tape", q), e.cherche(), e.L[e.R[0]][0] if e.R else "")[2]; flou = console.cle("nemo_kit.fx_add", {"kind": "blur"})
ok("dans chaque langue, le nom anglais mène à l'effet", all(premier(q) == flou for q in ("gaussian blur", "gaussian")), (premier("gaussian blur"), premier("gaussian")))
if langue.LANGUE == "zh": ok("en chinois, ses initiales aussi", premier("gsmh") == flou, premier("gsmh")); ok("et une commande, par son nom anglais", premier("duplicate") == console.cle("nemo_kit.duplicate", {}), premier("duplicate"))
