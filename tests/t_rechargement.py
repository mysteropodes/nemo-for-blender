"""Un fichier modifié sur le disque se recharge tout seul : image, suite, vidéo ignorée tant qu'elle s'écrit, document SVG, son, tableau de données"""
import os, sys, wave; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import documents, donnees, footage, pixels, preferences, rechargement as R
from bl_ext.user_default.nemo_kit.fx_noeuds import image_node
D = os.path.join(OUT, "recharge"); os.makedirs(D, exist_ok=True); T0 = [1_700_000_000]


def date(p): T0[0] += 5; os.utime(p, (T0[0], T0[0])); return p
def png(nom, c, w=64):
    a = np.zeros((36, w, 3), np.uint8); a[...] = c; p = os.path.join(D, nom); pixels.png(p, a); return date(p)
def svg(c):
    p = os.path.join(D, "logo.svg"); open(p, "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" width="80" height="40"><rect width="80" height="40" fill="{c}"/></svg>'); return date(p)
def son(n):
    p = os.path.join(D, "s.wav")
    with wave.open(p, "wb") as w: w.setparams((1, 2, 8000, 0, "NONE", "")); w.writeframes(b"\0\1" * n)
    return date(p)
def regarde(): L = R.liste(); R._regarde([(p, any(k == "SEQUENCE" for k, _x in q)) for p, q in L.items()]); return [os.path.basename(p) for p in R.passe(R._fil["vu"], L)]


compo(480, 270); a = footage.add_image(bpy.context, png("a.png", (255, 0, 0))); a.location.x = -1.5
b, _s = documents.footage(bpy.context, svg("#00ff00")); b.location.x = 1.5
os.makedirs(os.path.join(D, "x"), exist_ok=True)
c = footage.add_image(bpy.context, [png(f"x/{i:04d}.png", (0, 0, 40 * i)) for i in range(1, 5)][0], True); c.location.y = 1
s = footage.add_sound(bpy.context, son(800)); csv = os.path.join(D, "t.csv"); open(csv, "w").write("a\n1\n"); date(csv); t = donnees.garde(csv)
def vois(n): r = rendu(n); return r(240 - 150, 135), r(240 + 150, 135)
v = vois("un"); ok("depart : rouge et vert", proche(v[0], (255, 0, 0, 255), 6) and proche(v[1], (0, 255, 0, 255), 6), v)
ok("rien n'a bouge : rien ne se recharge", [regarde() for _ in range(3)] == [[]] * 3)
png("a.png", (0, 0, 255)); ok("image changee : on attend un regard de plus", regarde() == []); ok("puis elle se recharge, une fois", regarde() == ["a.png"] and regarde() == [])
svg("#ffff00"); regarde(); ok("document", regarde() == ["logo.svg"] and regarde() == [])
v = vois("deux"); ok("bleu et jaune, a la meme place", proche(v[0], (0, 0, 255, 255), 6) and proche(v[1], (255, 255, 0, 255), 6), v)
png("a.png", (9, 9, 9)); regarde(); png("a.png", (0, 255, 255)); ok("fichier encore en train de s'ecrire : on attend", regarde() == []); ok("fini : on le lit", regarde() == ["a.png"])
png("x/0003.png", (200, 0, 0)); regarde(); ok("une image au milieu d'une suite", regarde() == ["0001.png"])
son(4000); regarde(); ok("son", regarde() == ["s.wav"] and bpy.data.sounds, [x.filepath for x in bpy.data.sounds])
open(csv, "w").write("a\n2\n"); date(csv); regarde(); ok("tableau de donnees", regarde() == ["t.csv"] and t.as_string() == "a\n2\n", t.as_string())
date(csv); regarde(); ok("tableau enregistre sans changement : rien a refaire", regarde() == [])
p = os.path.join(D, "a.png"); os.rename(p, p + ".b"); ok("fichier parti : l'image reste", (r := [regarde(), regarde()]) == [[], []] and image_node(a).image.size[0] == 64, (r, tuple(image_node(a).image.size))); os.rename(p + ".b", p); ok("et revient", regarde() == [] == regarde())
png("a.png", (255, 0, 255), 128); regarde(); ok("autre taille", regarde() == ["a.png"] and image_node(a).image.size[0] == 128, tuple(image_node(a).image.size))
f = os.path.join(D, "p.blend"); open(csv, "w").write("a\n3\n"); bpy.ops.wm.save_as_mainfile(filepath=f); date(csv); png("a.png", (1, 2, 3)); svg("#111111"); bpy.ops.wm.open_mainfile(filepath=f)
r = [regarde(), regarde()]; ok("projet rouvert : le document garde son image, le tableau se met a jour", r == [[], ["t.csv"]], r)
