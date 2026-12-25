"""Le tri de la console, sans fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import console, console_tri as ct
L = [(k, ct.nu(k), [ct.nu(w) for w in a], 0) for k, a in (("Flou gaussien", ["Gaussian Blur"]), ("Flou directionnel", ["Directional Blur"]), ("Ombre portée", ["Drop Shadow"]), ("Teinte et saturation", ["Hue/Saturation"]), ("Déplacement turbulent", ["Turbulent Displace"]))]
haut = lambda q, u={}: [L[i][0] for i in ct.tri(q, L, u)]
ok("début de mot", haut("flou")[:2] == ["Flou gaussien", "Flou directionnel"], haut("flou")); ok("nom anglais", haut("drop")[0] == "Ombre portée"); ok("sans accent", haut("deplacement")[0] == "Déplacement turbulent")
ok("initiales", haut("gb")[0] == "Flou gaussien", haut("gb")); ok("deux mots, dans le désordre", haut("blur dir") == ["Flou directionnel"], haut("blur dir")); ok("lettres sautées", "Flou gaussien" in haut("gssn"), haut("gssn")); ok("rien", haut("zzzz") == [])
ok("ce qui sert remonte", haut("flou", {"Flou directionnel": 9})[0] == "Flou directionnel"); ok("rien tapé : les habitudes", haut("", {"Ombre portée": 3}) == ["Ombre portée"])
