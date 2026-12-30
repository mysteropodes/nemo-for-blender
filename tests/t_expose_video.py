"""Sans fenêtre : une vidéo échangée sur les exemplaires d'un modèle. Chacun lit la sienne à sa cadence, au bon moment ; le modèle ne bouge pas, et tout revient"""
import os, sys, shutil, subprocess; sys.path.insert(0, os.environ["AK_TESTS"])
from expose_commun import *
from bl_ext.user_default.nemo_kit import expose_video as ev, sound
from bl_ext.user_default.nemo_kit.fx_noeuds import image_node
def film(nom, w, h, fps, s, c, son=True):
    """Une vidéo qui passe d'une couleur à l'autre, image par image"""
    p, n = os.path.join(OUT, nom), int(fps * s); L = np.linspace(np.array(c[0], "f8"), np.array(c[1], "f8"), n).round().astype("u1"); q = b"".join(np.tile(v, (h, w, 1)).tobytes() for v in L)
    subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", *(["-f", "lavfi", "-i", f"sine=440:d={s}"] if son else []), "-c:v", "mjpeg", "-q:v", "2", *(["-c:a", "pcm_s16le"] if son else []), p], input=q, check=True); return p
a_ = film("a.mov", 160, 90, 25, 2, ((255, 0, 0), (0, 0, 255))); b_ = film("b.mov", 160, 90, 50, 1, ((0, 255, 0), (255, 255, 0))); c_ = film("c.mov", 90, 160, 25, 3, ((255, 0, 255), (0, 255, 255)), False); d_ = film("d.mov", 160, 90, 25, 3, ((255, 0, 255), (0, 255, 255)), False)
def pose(p, f=6): C.scene.frame_set(f); o = footage.add_image(C, p); o.name = "Film"; tri(); return o
def image(p, s=False): i, _ = footage.load(p, s); i.source = "SEQUENCE" if s else i.source; return i
def modele(p, prepare=None):
    s = neuve("Modele", 320, 180); o = pose(p); prepare and prepare(o); tri(); e = expo(s, (o, "IMG", None), nom="Film"); return s, o, e
def temoin(p, prepare=None): s = neuve("Temoin", 320, 180); o = pose(p); prepare and prepare(o); tri(); return s
def montre(s, F=(3, 6, 12, 20, 30)): va(s); return [px("v%d" % f, f) for f in F]
def meme(A_, B_): return [ecart(p, q)[1] for p, q in zip(A_, B_)]
def signature(k): return [(x.name, m[comp_lu.SEEN][1] == __import__("bl_ext.user_default.nemo_kit.comp_empreinte", fromlist=["sign"]).sign(m, True)) for m, x in comp_lien.links(comp_lu.comp_of(k), cl.scan(C.scene, k)).items() if comp_lu.HABIT not in m]
def etat(o): n = image_node(o); return n.image.filepath, [(k, o[k]) for k in ev.LU + ev.POSE if k in o]
def porte(k): return next(m for m in membres(k).values() if m.type == "MESH")
def du(s): return next(q for q in s.objects if q.type == "MESH" and image_node(q))
def sortie(s):
    h = neuve("Finale", 320, 180); k = cl.place(C, s); tri(); return h, k

def video():
    s, o, e = modele(a_); ok("une vidéo s'expose", e is not None and e.genre == "IMG", ex.why_not(o, "IMG")); avant = etat(o); h, k = sortie(s); nu = montre(h); r = temoin(b_); juste = montre(r); va(h)
    met(k, e, image(b_)); m = porte(k); ok("sa cadence et sa longueur", (m["ak_n"], m["ak_fps"], m["ak_first"]) == (50, 50.0, 1), etat(m)); d = meme(montre(h), juste); ok("mêmes images que posée à la main", max(d) == 0, d)
    g = px("fin", 45)[90, 160]; ok("plus courte : tient sur sa dernière image", g[0] > 240 and g[1] > 240 and g[2] < 15, g); ok("le modèle n'a pas bougé", etat(o) == avant, etat(o)); ok("son : celui de la nouvelle", m.get("ak_son", "").endswith("b.mov"), m.get("ak_son")); sound.settle(h); L = [x.sound.filepath for x in h.sequence_editor.strips_all if x.type == "SOUND"]; ok("une seule bande, la bonne", len(L) == 1 and L[0].endswith("b.mov"), L)
    ok("rien à refaire ensuite", not cl.settle(h) and not cl.settle(h)); k2 = cl.place(C, s); next(c for c in h.collection.children_recursive if precomp.ctl(c) == k2).ak_hide = True; tri(); ok("l'autre exemplaire garde celle du modèle", etat(porte(k2)) == avant, etat(porte(k2)))
    met(k, e, image(c_)); m = porte(k); ok("sans son, muette", "ak_son" not in m); v = [m.data.vertices[i].co for i in range(4)]; w_, h_ = m.dimensions.x, m.dimensions.y; ok("en hauteur : entière, sans se déformer", abs(h_ / w_ - 160 / 90) < .01 and h_ <= o.dimensions.y + 1e-4, (w_, h_))
    m["ak_start"] = 11.0; m.update_tag(); tri(); o, m = du(s), porte(k); ok("glissée ici : le modèle suit, l'échange reste", o["ak_start"] == 11.0 and etat(m)[0].endswith("c.mov") and porte(k2)["ak_start"] == 11.0, (etat(o), etat(m))); o["ak_start"] = 6.0; o.update_tag(); tri()
    p = os.path.join(OUT, "v.blend"); T.pick(C, [k]); n = len(D.images); met(k, e, image(b_)); d = meme(montre(h), juste); ok("changée encore une fois", max(d) == 0, d)
    X = bpy.ops.nemo_kit; T.pick(C, [k]); X.variante("EXEC_DEFAULT", do="KEEP", name="B"); eh.reset(k, e) if hasattr(eh, "reset") else X.expose_line(do="RESET", num=e.num); tri(); d = meme(montre(h), nu); m = porte(k); ok("retour à l'original", max(d) == 0 and etat(m) == avant and all(q for _n, q in signature(k)), (d, etat(m), signature(k)))
    ok("rien ne reste sur lui", ev.A_LUI not in m and ev.SON_TEMPS not in m); T.pick(C, [k]); X.variante(do="WEAR", i=0); tri(); d = meme(montre(h), juste); ok("la variante la remet", max(d) == 0, d)
    bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); h = D.scenes["Finale"]; va(h); ok("rouvert : rien à refaire", not cl.settle(h)); d = meme(montre(h), juste); ok("rouvert : pareil", max(d) == 0, d)
def fixe():
    i = D.images.new("Aplat", 160, 90); i.generated_color = (1, 1, 1, 1); p = os.path.join(OUT, "blanc.png"); i.filepath_raw = p; i.file_format = "PNG"; i.save(); D.images.remove(i)
    s, o, e = modele(p); h, k = sortie(s); nu = montre(h, (3, 20)); r = temoin(b_); r_ = montre(r, (6, 12, 30)); va(h); met(k, e, image(b_)); m = porte(k); m0 = m.get("ak_start"); d = meme(montre(h, (6, 12, 30)), r_) if m0 == 6 else (etat(m),); ok("une vidéo à la place d'une image", m0 is not None and "ak_son" not in m, etat(m)); print("ecarts", d)
    met(k, e, image(c_)); eh.give(k, e, image(p)); tri(); d = meme(montre(h, (3, 20)), nu); ok("et l'image revient", max(d) == 0 and "ak_n" not in porte(k), (d, etat(porte(k))))
    s2, o2, e2 = modele(a_); h2, k2 = sortie(s2); avant = etat(o2); met(k2, e2, image(p)); d = [tuple(a[90, 160, :3]) for a in montre(h2, (6, 30))]; ok("une image à la place d'une vidéo", all(min(q) > 250 for q in d) and "ak_son" not in porte(k2), d); T.pick(C, [k2]); bpy.ops.nemo_kit.expose_line(do="RESET", num=e2.num); tri(); ok("la vidéo revient", etat(porte(k2)) == avant, etat(porte(k2)))
def geste():
    s, o, e = modele(a_); h, k = sortie(s); r = temoin(b_); juste = montre(r); va(h); m = porte(k); w = footage.swap(m, b_, h); tri(); ok("rien n'est remonté", m == porte(k) and o == du(s)); d = meme(montre(h), juste); ok("remplacée sur place : c'est celle de l'exemplaire", not w and eh.changed(k, e) and etat(o)[0].endswith("a.mov") and max(d) == 0, (w, etat(o), etat(m), d))
    T.pick(C, [k]); bpy.ops.nemo_kit.expose_line(do="PUSH", num=e.num); tri(); o = du(s); ok("envoyée au modèle", etat(o)[0].endswith("b.mov") and (o["ak_n"], o["ak_fps"]) == (50, 50.0) and not eh.changed(k, e) and ev.A_LUI not in porte(k), etat(o)); d = meme(montre(h), juste); ok("même image après l'envoi", max(d) == 0, d); va(s); d = meme(montre(s), juste); ok("le modèle aussi", max(d) == 0, d)
    va(h); T.pick(C, [k]); r = bpy.ops.nemo_kit.expose_image(num=e.num, filepath=c_); tri(); ok("par le bouton", r == {"FINISHED"} and etat(porte(k))[0].endswith("c.mov")); from bl_ext.user_default.nemo_kit import expose_copies as ec; i = ec.image("b.mov", OUT); ok("par le tableau", i is not None and i.source == "MOVIE")
def suite():
    q = os.path.join(OUT, "suite"); os.makedirs(q, exist_ok=True); subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-i", c_, "-start_number", "10", os.path.join(q, "i_%03d.png")], check=True)
    s, o, e = modele(a_); h, k = sortie(s); T.pick(C, [k]); bpy.ops.nemo_kit.expose_image(num=e.num, filepath=os.path.join(q, "i_010.png"), sequence=True); tri(); m = porte(k); ok("une suite d'images", (m["ak_first"], m["ak_n"], m["ak_fps"]) == (10, 75, 25.0), etat(m)); a = montre(h, (6, 30)); met(k, e, image(c_)); d = [ecart(x, y)[0] for x, y in zip(a, montre(h, (6, 30)))]; ok("les mêmes images que le film", max(d) <= 6, d)
def temps():
    from bl_ext.user_default.nemo_kit import remap as R, video_branche
    def pret(o): R.on(o, C.scene, [(6, 0.0), (26, 1.6), (46, .4)]); video_branche.bind(o, C.scene)
    s, o, e = modele(a_, pret); h, k = sortie(s); r = temoin(d_, pret); va(r); ok("temps remappé", "ak_remap" in o); d0 = montre(r); va(h); met(k, e, image(d_)); d = meme(montre(h), d0); ok("le temps remappé du modèle s'applique à la nouvelle", max(d) == 0, d)
    va(s); T.pick(C, [o]); fx.add(C, o, "blur"); tri(); va(r); T.pick(C, [du(r)]); fx.add(C, C.object, "blur"); tri(); d0 = montre(r); d = meme(montre(h), d0); ok("avec un effet", max(d) == 0, d)
    s3 = neuve("Haut", 320, 180); k3 = cl.place(C, h); tri(); d = meme(montre(s3), d0); ok("dans une compo de plus", max(d) == 0, d)
lance(globals(), (video, fixe, geste, suite, temps))
