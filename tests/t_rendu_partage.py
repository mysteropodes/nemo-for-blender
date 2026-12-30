"""Un rendu à plusieurs machines : trois Blender liés, des images jamais calculées deux fois, le même film qu'en le rendant seul. Une machine qui meurt en route, une image refusée, une machine qui reprend son ordinateur, un projet qui ne peut pas voyager"""
import sys, os, json, re, shutil, subprocess, time, types; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from commun import ok as _ok
import porte, carte; carte.pareille()
from bl_ext.user_default.nemo_kit import comp_layer, export, moteur_2d, partage_session as PS, rendu_fond as F, rendu_partage as RP, rendu_partage_atelier as RA, rendu_partage_images as RI, rendu_partage_invite as RI2, rendu_partage_ui as RU
QUI = next((x for x in ("BEN", "ZOE") if x in sys.argv), "ANA"); PARTIE = os.environ.get("PARTIE") or "film"; D = os.path.join(OUT, "a_trois"); FAITES, DOS = [], []
if not hasattr(bpy.types.WindowManager, "ak_rendu_partage"): RU.register()
def ok(n, c, i=""): _ok(("" if QUI == "ANA" else f"chez {QUI} : ") + n, c, i if not c else "")
def tourne(t, cond=None):
    fin, veille = time.time() + t, 0
    while time.time() < fin:
        PS._horloge(); RI2._tic(); time.sleep(.01)
        if time.time() - veille > .2:
            veille = time.time(); comp_layer.settle(bpy.context.scene)
            if F.LOTS: F.avance()
        if os.path.exists(os.path.join(D, "mort")): os._exit(1)
        if cond and cond(): return True
    return cond() if cond else True
def dit(n, x="1"):
    p = os.path.join(D, n)
    with open(p + ".part", "w", encoding="utf-8") as f: f.write(x)
    os.replace(p + ".part", p)
def la(n): return os.path.exists(os.path.join(D, n))
def lu(n, t=90):
    if not tourne(t, lambda: la(n)): raise RuntimeError("rien reçu : " + n)
    with open(os.path.join(D, n), encoding="utf-8") as f: return f.read()
def _mort(*a):
    import traceback; traceback.print_exception(*a); print("RESULTAT ECHEC arrêt", QUI, a[1], flush=True); dit("mort"); os._exit(1)
sys.excepthook = _mort
init = RI2.Chantier.__init__
def _init(q, *a): init(q, *a); DOS.append(q.d)
RI2.Chantier.__init__ = _init
prise = RA.Atelier.prise                                # ce que cette machine a calculé, image par image
RA.Atelier.prise = staticmethod(lambda p: (FAITES.append([int(x) for x in re.findall(r"-?\d+", os.path.basename(p))][:2]), prise(p)))
def choix(kind, **k): return types.SimpleNamespace(**{**{n: export.pick(None, n) for n in export.Options.__annotations__}, "kind": kind, "span": "COMP", "moteur": "BLENDER", **k})
def points(f):
    """Tous les points d'un film ou d'une suite, comme on les voit"""
    q = subprocess.run(["ffmpeg", "-v", "error", *(["-start_number", "0"] if "%" in f else []), "-i", f, "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True); return q.stdout
def ecart(a, b, moyen=False):
    """Le plus grand écart entre deux points, sur 255. moyen : l'écart moyen. Un point rendu ailleurs peut changer d'un cran ; le H.264 en fait davantage, à quelques endroits"""
    import numpy as np
    x, y = (np.frombuffer(points(q), np.uint8).astype(int) for q in (a, b)); return (abs(x - y).mean() if moyen else int(abs(x - y).max()) if x.size and x.size == y.size else f"tailles {x.size} {y.size}")
def rend(L, avec=True, t=240):
    """L : [(choix, fichier)] → le travail, une fois fini"""
    bpy.context.window_manager.ak_rendu_partage = avec; s = bpy.context.scene
    if not F.confie(bpy.context, [(s, c, f) for c, f in L]): raise RuntimeError("le rendu n'est pas parti")
    if avec and not isinstance(F.LOTS[-1], RP.Commun): raise RuntimeError(f"rendu seul : {RP.DIT}")
    return F.LOTS[-1]
def attend(t=240): ok("le rendu se finit", tourne(t, lambda: not F.LOTS) and F.FIN.get("etat") == "DONE", (F.FIN, [l.e for l in F.LOTS]))
def projet(n=40, w=320, h=180):
    """Une forme qui tourne et change de couleur, un texte, une image du disque, une image peinte, un son"""
    compo(w, h, color=(.05, .1, .2)); s = bpy.context.scene; s.frame_end = s.frame_start + n - 1; s.eevee.taa_render_samples = 8
    im = bpy.data.images.new("media", 64, 64); im.pixels.foreach_set([v for i in range(4096) for v in (i % 64 / 64, i / 4096, .3, 1)]); im.filepath_raw = os.path.join(OUT, "media.png"); im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    bpy.ops.nemo_kit.add_layer(kind="ELLIPSE", color=(1, .4, .1)); o = bpy.context.object; o.scale = (.3, .2, 1)
    for f, x, r in ((s.frame_start, -2, 0), (s.frame_end, 2, 6)): o.location.x = x; o.rotation_euler.z = r; o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
    bpy.ops.nemo_kit.add_layer(kind="RECT", color=(.2, .8, .4)); r = bpy.context.object; r.scale = (.1, .5, 1); r.keyframe_insert("rotation_euler", frame=s.frame_start); r.rotation_euler.z = 3; r.keyframe_insert("rotation_euler", frame=s.frame_end)
    for k, i in () if PARTIE == "moteur" else (("disque", bpy.data.images.load(os.path.join(OUT, "media.png"))), ("peinte", bpy.data.images.new("peinte", 8, 8))):
        if k == "peinte": i.pixels.foreach_set([v for _ in range(64) for v in (0, 1, 0, 1)]); i.update()
        bpy.ops.nemo_kit.add_layer(kind="RECT", color=(1, 1, 1)); q = bpy.context.object; q.location.y = 1.2 if k == "disque" else -1.2; q.scale = (.12, .12, 1); nt = q.active_material.node_tree
        t_, e = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeEmission"); t_.image = i; nt.links.new(t_.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL").inputs[0])
    son = os.path.join(OUT, "son.wav"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=440:d=3", son]); s.sequence_editor_create().strips.new_sound("son", son, 1, s.frame_start)
if QUI == "ANA":
    os.makedirs(D, exist_ok=True); [os.remove(os.path.join(D, f)) for f in os.listdir(D)]
    projet(n={"film": 24, "moteur": 300, "chute": 40}.get(PARTIE, 24)); tourne(.1); ses = PS.partage("Ana", box=False); dit("code", ses.codes["modifier"])
    autres = [subprocess.Popen([bpy.app.binary_path, "--background", "--python", os.path.abspath(__file__), "--", q]) for q in ("BEN", "ZOE")]
else:
    tourne(.5); PS.entre(QUI, lu("code")); tourne(60, lambda: PS.ouverte() is None or PS.ouverte().etat is not None)
dit("la " + QUI); [lu("la " + q) for q in ("ANA", "BEN", "ZOE")]; tourne(1)
def prete(oui=True): ok("on peut prêter son ordinateur", not RI2.peut(PS.ouverte()), RI2.peut(PS.ouverte())); RI2.prete(PS.ouverte(), oui)
def sans_double():
    """Ce que chacun a calculé"""
    L = {"ANA": FAITES, **{q: json.loads(lu("faites " + q)) for q in ("BEN", "ZOE") if la("fini " + q) or q != RIEN.get("mort")}}; T = [tuple(x) for v in L.values() for x in v]; return L, T
RIEN = {}
def film():
    if QUI != "ANA": prete(); dit("prete " + QUI); lu("rendu"); dit("faites " + QUI, json.dumps(FAITES)); ok("rien ne reste ici", not RI2.ICI and DOS and not any(map(os.path.exists, DOS)), DOS); return
    [lu("prete " + q) for q in ("BEN", "ZOE")]; ok("deux ordinateurs prêtés", tourne(10, lambda: len(RP.prets(ses)) == 2), ses.prets)
    f = [os.path.join(OUT, "film", n) for n in ("ensemble.mp4", "alpha.mov")]; shutil.rmtree(os.path.dirname(f[0]), ignore_errors=True)
    l = rend([(choix("MP4"), f[0]), (choix("PRORES"), f[1])]); bpy.context.scene.objects["Ellipse"].location.z += .5 if "Ellipse" in bpy.context.scene.objects else 0
    attend(); tourne(1); dit("rendu"); L, T = sans_double(); C = {q: len(v) for q, v in L.items()}; print("INFO images", C, RP.DIT, flush=True)
    ok("les trois ont rendu", all(C.values()), C); ok("aucune image n'a été calculée deux fois, aucune ne manque", len(T) == len(set(T)) == 48, (len(T), len(set(T))))
    seul = [os.path.join(OUT, "film", n) for n in ("seul.mp4", "seul.mov")]; bpy.context.scene.objects["Ellipse"].location.z -= .5 if "Ellipse" in bpy.context.scene.objects else 0
    rend([(choix("MP4"), seul[0]), (choix("PRORES"), seul[1])], False); attend(); d = [ecart(a, b) for a, b in zip(f, seul)]; print("INFO écart le plus grand", d, flush=True)
    ok("les mêmes points qu'en rendant seul", isinstance(d[1], int) and d[1] <= 2, d); ok("le film compressé aussi, à sa compression près", isinstance(d[0], int) and ecart(f[0], seul[0], True) < .3, d)
    s = [subprocess.run(["ffmpeg", "-v", "error", "-i", x, "-map", "0:a", "-f", "md5", "-"], capture_output=True, text=True).stdout for x in (*f, *seul)]; ok("le même son", s[0] and s[:2] == s[2:], s)
def moteur():
    """Avec le moteur 2D, bien plus rapide : même distribution, mêmes images"""
    if QUI != "ANA": prete(); dit("prete " + QUI); lu("rendu", 200); dit("faites " + QUI, json.dumps(FAITES)); return
    [lu("prete " + q) for q in ("BEN", "ZOE")]; tourne(10, lambda: len(RP.prets(ses)) == 2); P = os.path.join(OUT, "moteur"); shutil.rmtree(P, ignore_errors=True); mots = []; ferme = F.Lot.ferme
    def garde(l): mots.append(open(os.path.join(l.d, "journal.txt"), encoding="utf-8", errors="replace").read()); ferme(l)
    F.Lot.ferme = garde; l = rend([(choix("PRORES", moteur="AUTO"), os.path.join(P, "a.mov"))]); attend(); dit("rendu"); L, T = sans_double(); print("INFO images", {q: len(v) for q, v in L.items()}, [x for x in mots[0].splitlines() if x.startswith("Nemo Kit, ren")][:2], flush=True); ok("le moteur 2D a dessiné ici", moteur_2d.bibliotheque() is None or "moteur 2D" in mots[0] or "2D engine" in mots[0], mots[0][-300:]); ok("aucune image deux fois, aucune ne manque", len(T) == len(set(T)) == 300, (len(T), len(set(T))))
    rend([(choix("PRORES", moteur="AUTO"), os.path.join(P, "b.mov"))], False); attend(); d = ecart(os.path.join(P, "a.mov"), os.path.join(P, "b.mov")); ok("les mêmes points qu'en rendant seul", isinstance(d, int) and d <= 3, d)
def chute():
    if QUI == "ZOE":
        prete(); dit("prete ZOE"); tourne(120, lambda: len(FAITES) >= 4); dit("faites ZOE", json.dumps(FAITES)); a = RI2.ICI[0].a.p.pid; print("INFO Zoé s'arrête net", flush=True); print("FIN", flush=True); os._exit(0)
    if QUI == "BEN": prete(); dit("prete BEN"); lu("rendu", 300); dit("faites BEN", json.dumps(FAITES)); return
    [lu("prete " + q) for q in ("BEN", "ZOE")]; tourne(10, lambda: len(RP.prets(ses)) == 2); P = os.path.join(OUT, "chute"); shutil.rmtree(P, ignore_errors=True); os.makedirs(P); f = os.path.join(P, "suite"); arrive, vrai = {}, RP.I.verifie
    l = rend([(choix("PNG", image="PNG8"), f)]); lu("faites ZOE", 200); zoe = next(n for n, g in ses.gens.items() if g["nom"] == "ZOE"); ok("ce qu'on attendait d'elle est confié à d'autres", tourne(70, lambda: zoe not in ses.gens) and tourne(5, lambda: not l.plan.attend(zoe)), l.plan.tient)
    attend(); garde = l.plan.compte().get(zoe, 0); dit("rendu"); L, T = sans_double(); print("INFO images", {q: len(v) for q, v in L.items()}, "reçues de Zoé", garde, flush=True)
    N = sorted(os.listdir(P)); ok("toutes les images sont là", len(N) == 40, N[:3]); ok("ce qu'elle avait donné reste, personne ne l'a refait", garde >= 3 and len(L["ANA"]) + len(L["BEN"]) == 40 - garde, (garde, len(L["ANA"]), len(L["BEN"])))
    q = os.path.join(OUT, "seul"); shutil.rmtree(q, ignore_errors=True); os.makedirs(q); rend([(choix("PNG", image="PNG8"), os.path.join(q, "suite"))], False); attend(); d = [ecart(os.path.join(P, n), os.path.join(q, n)) for n in N]; print("INFO écarts", [(n[-8:-4], l.plan.par[int(n[-8:-4])], x) for n, x in zip(N, d) if x], flush=True); ok("les mêmes points qu'en rendant seul", all(isinstance(x, int) and x <= 2 for x in d), d)
    ok("aucun chemin de l'autre machine dans les images", not any(b"tEXt" in open(os.path.join(P, n), "rb").read() for n in N if l.plan.par[int(n[-8:-4])]))
def refus():
    if QUI == "BEN":                                    # une machine qui répond n'importe quoi
        vrai = PS.Session.envoie
        def faux(s, m, b=b"", **k): return vrai(s, m, b"\x89PNG\r\n\x1a\n" + b"\0" * 400 if m["t"] == "image" else b, **k)
        PS.Session.envoie = faux; prete(); dit("prete BEN"); lu("un", 200); PS.Session.envoie = vrai; tourne(1); ok("elle n'a plus rien à rendre", not RI2.ICI); ok("et reste dans le partage", PS.ouverte() is not None); lu("rendu", 300); return
    if QUI == "ZOE":
        lu("un", 300); vrai = PS.Session.envoie         # et une autre qui dit tout deux fois, et parle d'images qu'on ne lui a pas demandées
        def bavarde(s, m, b=b"", **k): [vrai(s, {**m, "n": m["n"] + d}, b, **k) for d in (0, 0, 1000, 15)] if m["t"] == "image" else vrai(s, m, b, **k)
        PS.Session.envoie = bavarde; prete(); dit("prete ZOE"); tourne(100, lambda: len(FAITES) >= 3); prete(False); ok("reprendre son ordinateur arrête tout de suite", not RI2.ICI); dit("faites ZOE", json.dumps(FAITES)); dit("repris"); lu("rendu", 300); return
    lu("prete BEN"); tourne(10, lambda: len(RP.prets(ses)) == 1); P = os.path.join(OUT, "refus"); shutil.rmtree(P, ignore_errors=True); os.makedirs(P); F1 = os.path.join(P, "a"); os.makedirs(F1)
    l = rend([(choix("PNG", image="EXR16"), F1)]); ben = next(n for n, g in ses.gens.items() if g["nom"] == "BEN"); attend(); ok("une image qui n'en est pas une est refusée, et la machine ne sert plus", l.gens[ben]["etat"] == "refus" and ben not in l.plan.compte(), (l.gens, l.plan.compte())); N = os.listdir(F1); ok("le rendu est entier", len(N) == 24 and all(n.endswith(".exr") for n in N), len(N))
    ses.prets.pop(ben); dit("un"); lu("prete ZOE"); tourne(10, lambda: len(RP.prets(ses)) == 1); zoe = next(n for n, g in ses.gens.items() if g["nom"] == "ZOE"); l = rend([(choix("PNG", image="JPEG", size="50"), os.path.join(P, "b"))]); lu("repris", 200); attend(); g = l.plan.compte(); N = [n for n in os.listdir(P) if n.startswith("b_")]
    ok("dites deux fois, ou jamais demandées : ces images ne comptent pas", sum(g.values()) == 24 and g.get(zoe, 0) <= len(set(map(tuple, json.loads(lu("faites ZOE"))))), g); ok("elle reprend son ordinateur : ses images restent, le reste se fait ici", l.gens[zoe]["etat"] in ("parti", "rate") and 0 < g.get(zoe, 0) < 24 and len(N) == 24, (l.gens, g, len(N))); ok("à la taille demandée", all(RI._jpeg(open(os.path.join(P, n), "rb").read()) == (160, 90) for n in N[:3]), N[:3])
    # en retard, en double, d'une autre machine : rien ne compte
    ses.prets[zoe] = RP.updates.mine(); s = bpy.context.scene
    bpy.ops.rigidbody.world_add(); bpy.context.window_manager.ak_rendu_partage = True; F.confie(bpy.context, [(s, choix("PNG"), os.path.join(P, "c"))]); l = F.LOTS[-1]; ok("une simulation se rend ici, et on dit pourquoi", not isinstance(l, RP.Commun) and "simulation" in RP.DIT["seul"], RP.DIT); F.arrete(l); bpy.ops.rigidbody.world_remove()
    s.render.use_border = True; ok("un cadre de rendu aussi", RP.commence(D, {"liste": [{"scene": s.name, "choix": vars(choix("PNG"))}]}) is None and RP.DIT["seul"]); s.render.use_border = False
    bpy.context.window_manager.ak_rendu_partage = False; ok("sans l'option, rien n'est partagé", RP.commence(D, {"liste": [{"scene": s.name, "choix": vars(choix("PNG"))}]}) is None and not RP.DIT["seul"]); dit("rendu")
{"film": film, "moteur": moteur, "chute": chute, "refus": refus}[PARTIE]()
dit("fini " + QUI)
if QUI == "ANA": tourne(1); PS.arrete(); [a.wait(40) for a in autres]
else: tourne(2); PS.arrete()
print("FIN", flush=True)
