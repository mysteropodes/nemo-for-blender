"""Tirer la tête de lecture : les images gardées se montrent sans rien recalculer, celles qui manquent se calculent, et le geste finit comme celui de Blender"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import apercu_tete
N, SIGNALE = [], []
bpy.app.handlers.frame_change_post.append(lambda s, *_a: N.append(s.frame_current))
bpy.app.handlers.depsgraph_update_post.append(lambda s, dg: SIGNALE.append([u.id.name for u in dg.updates][:5]))
def monte(): SON.FORT[0] = 0.0; AG.reglages().apercu = True; AG.REPOS = 1e9; simple(50); S().frame_set(0); recadre(); sp = A("VIEW_3D").spaces.active; sp.overlay.show_overlays = sp.show_gizmo = False; bpy.ops.ed.undo_push(message="départ")
def ou(f): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + r.view2d.view_to_region(f, 0, clip=False)[0] + 1, r.y + r.height - T.px(8)
def va(f, **m): return lambda: ev(*ou(f), **m)
def prend(f): return lambda: ev(*ou(f), "LEFTMOUSE", "PRESS")
def lache(f): return lambda: ev(*ou(f), "LEFTMOUSE", "RELEASE")
def echap(f): return lambda: ev(*ou(f), "ESC", "PRESS")
def zero(): N.clear(); SIGNALE.clear()
def montre(f, q=""): return lambda: ok(f"image {f} montrée sans calcul{q}", AL._lit.get("f") == f and AL._lit.get("tex") is not None and not N, (AL._lit.get("f"), S().frame_current, N))
def calcule(f): return lambda: ok(f"image {f} pas gardée : calculée, montrée, et gardée", AL._lit.get("f") == f and AL._lit.get("tex") is not None and AL._lit["tex"] == AG.RESERVE.images[carte_sue()[f]][0], (AL._lit.get("f"), S().frame_current, N))
def carte_sue(): return AC._carte["cles"]
def fini(f, q): return lambda: ok(q, S().frame_current == f and not AL._lit and not AG._vie["lit"] and not W().modal_operators, (S().frame_current, dict(AL._lit), [m.bl_idname for m in W().modal_operators]))
def fige(n): return lambda: (dessine(3), photo(n))
def tetes():
    """Une seule tête de lecture à l'écran, à l'image tirée : les colonnes de la timeline que sa couleur remplit"""
    a = lu("tiree"); k = a.shape[1] / W().width; r = G("DOPESHEET_EDITOR", "WINDOW"); z = a[int(r.y * k):int((r.y + r.height) * k), int(r.x * k):int((r.x + r.width) * k), :3]
    q = np.array(bpy.context.preferences.themes[0].common.anim.playhead)[:3]; X = np.nonzero((np.abs(z - q).max(2) < .06).mean(0) > .6)[0] / k
    V = np.nonzero(((z[..., 1] > .6) & (z[..., 0] < .4) & (z[..., 2] < .55)).mean(0) > .6)[0]; x = r.view2d.view_to_region(30, 0, clip=False)[0]
    ok("une seule tête de lecture, à l'image tirée", len(X) and abs(X - x).max() < 4 and not len(V), (X.tolist()[:8], round(x), V.tolist()[:4]))
# plusieurs dessins de suite sans rendre la main, comme pour une photo, laissent un instant à la copie de Blender le numéro montré : on lit au passage suivant
def immobile(): apercu_tete.rend(); ok("et la compo n'a pas bougé", S().frame_current == 0 and W().view_layer.depsgraph.scene_eval.frame_current == 0, (S().frame_current, W().view_layer.depsgraph.scene_eval.frame_current))
def trou_pareil(): ecart("trou_tire", "trou_vrai", "calculée en route, 20", 1.0)
def rien_refait(): ok("Blender n'a rien recalculé pendant le geste", not SIGNALE and not N, (SIGNALE[:3], N))
def pareil(): ecart("tiree", "vraie", "tirée 30", 1.0)
def heure(): from bl_ext.user_default.nemo_kit import headers; ok("le temps affiché suit", headers._tc_get(S()).endswith(headers.timecode(S(), 30)[-2:]) and headers.timecode(S(), 30) == headers._tc_get(S()), headers._tc_get(S()))
def pas_lecture(): ok("ce n'est pas une lecture", not AL.en_lecture() and AL.tete(S()) == 30)
def annule(): bpy.ops.ed.undo()
def trou():
    p = AG.plan(S()); AG.RESERVE.ote(p[1][20]); AI.rends(AG.RESERVE.partis); zero()
def vitesse():
    """Le coût d'un pas, sur une image gardée et par le calcul de Blender"""
    p = AG.plan(S()); s = S(); f0 = s.frame_current
    t = time.perf_counter(); [AG.plan(s, .02)[1][f] in AG.RESERVE for f in range(5, 45)]; a = (time.perf_counter() - t) / 40
    t = time.perf_counter(); [s.frame_set(f) for f in range(5, 45)]; b = (time.perf_counter() - t) / 40; s.frame_set(f0); print("INFO un pas, en ms : gardée", round(a * 1000, 2), "calculée", round(b * 1000, 2), flush=True)
def son(q): return lambda: setattr(S(), "use_audio_scrub", q)
def blender(): ok("avec le son en tirant, c'est le geste de Blender", not AL._lit and S().frame_current == 12, (dict(AL._lit), S().frame_current))
def vide_(): bpy.ops.nemo_kit.apercu_vide(); zero()
def rallume(): AG.reglages().apercu = True; S().frame_set(0)
def eteint(): ok("aperçu éteint : le geste de Blender", not AL._lit and S().frame_current == 12, (dict(AL._lit), S().frame_current))
# ---------- un gros projet : relire les fiches prend bien plus que le temps d'un geste
FICHE = AC.apercu_fiche.fiche
def lente(q):
    def f(*a): C["fiches"] = C.get("fiches", 0) + 1; C["pendant"] = C.get("pendant", 0) + bool(AL._lit.get("tire")); time.sleep(.015); return FICHE(*a)
    def g(): C["fiches"] = 0; AC.apercu_fiche.fiche = f if q else FICHE; AC.ombre(); AC._etat.update(tout=True)
    return g
def ombre(): C["pendant"] = 0; AC.ombre()
def aussitot(f): return lambda: ok(f"gros projet, rien de signalé : l'image {f} vient dès l'appui, sans rien relire", AL._lit.get("f") == f and lue() and not N and not C["pendant"], (AL._lit.get("f"), lue(), C["pendant"]))
def remue(s, *_a):
    """Changer d'image montre et cache des calques : Blender dit alors toute la compo refaite"""
    if C.get("remue"): [o.update_tag() for o in s.objects]
bpy.app.handlers.frame_change_post.append(remue)
def signale(): ok("le lâcher a bien fait tout signaler", any(len(q) > 2 for q in SIGNALE), SIGNALE[:3]); C["pendant"] = 0; zero()
def retouche(): C["vieille"] = AG.RESERVE.images[carte_sue()[8]][0]; o = next(o for o in S().objects if o.type not in {"CAMERA", "LIGHT"}); o.location.x += .1; bpy.context.view_layer.update(); zero()
def perime(f): return lambda: ok("un calque retouché : plus d'image d'avant à l'appui", AL._lit.get("tex") is None or AL._lit["tex"] != C["vieille"], (AL._lit.get("f"), lue()))
def part(f): return lambda: ok(f"gros projet : la tête part tout de suite à l'image {f}, sans rien calculer", AL.tete(S()) == f and AL._lit.get("tire") and not N, (AL.tete(S()), S().frame_current, N))
def lue(): return AL._lit.get("tex") is not None
def dit_fiches(): print("INFO fiches relues", C["fiches"], flush=True); zero()
LENTE = [lente(True), zero, va(8), prend(8), part(8), va(15), rien, part(15), quand(lue, 1, 60), va(8), rien, montre(8, ", gros projet"), va(25), rien, montre(25, ", gros projet"), dit_fiches, va(20), rien, rien, calcule(20), zero, va(22), rien, montre(22, ", gros projet, après un trou"), va(24), rien, montre(24, ", gros projet, encore"), echap(24), rien, rien, fini(12, "Échap, gros projet"), lache(24), quand(lambda: not AC._etat["saut"], 2, 60), retouche, va(8), prend(8), perime(8), echap(8), rien, lache(8), rien, lambda: S().frame_set(12), lente(False), rien, rien, quand(lambda: AG.su(S()) is not None, 1, 100), remplis, rien, va(20), prend(20), va(24), lache(24), retouche, va(8), prend(8), perime(8), echap(8), rien, lache(8), rien, lambda: S().frame_set(12), rien]
# ---------- un viewer en plus sur la même compo
from bl_ext.user_default.nemo_kit import voir, voir_barre as VB, voir_vue as VV
PEINT = VB.peint
def _peint(v, s, r): C.setdefault("peint", []).append(AL.tete(s)); return PEINT(v, s, r)
VB.peint = _peint
PREND = VV.voir_image.prend
def _prend(*a, **q): C.setdefault("calculs", []).append("pendant" if AL._lit.get("tire") else "avant"); return PREND(*a, **q)
VV.voir_image.prend = _prend
def peint(f): return quand(lambda: C.get("peint", [None])[-1] == f, 1, 60)       # la fenêtre dessine quand elle peut : la photo attend que le viewer soit repeint avec cette tête de lecture
def ouvre(): bpy.ops.nemo_kit.voir("INVOKE_DEFAULT", do="NEW")
# relire une photo charge une image : le viewer se refait, on attend qu'il ait fini avant de compter ses calculs
def pret(): return voir.etat and all(v.tex is not None and v.fin and not v.vieux for v in voir.etat.values()) and voir.etat["V1"].fait[1] == S().frame_current
def carre(a, r):
    """Où est le carré orange dans cette partie de la photo, en part de sa largeur"""
    k = a.shape[1] / W().width; z = a[int(r.y * k):int((r.y + r.height) * k), int(r.x * k):int((r.x + r.width) * k)]
    m = (z[..., 0] > .8) & (z[..., 2] < .5) & (z[..., 1] > .4) & (z[..., 1] < .75); return round(float(np.nonzero(m)[1].mean() / z.shape[1]), 3) if m.sum() > 20 else None
def note_(q):
    """Sur Mac, une photo peut montrer toute la fenêtre avec un dessin de retard, même après plusieurs dessins : on dessine et on relit, trois fois (comme ecran.photo). Le relevé garde les trois, viewer et vue : en retard, ils le sont ensemble"""
    def f():
        L = C.setdefault("photos", {})[q] = []
        for _ in range(3): dessine(2); photo("viewer"); a = lu("viewer"); L.append((carre(a, next(r for k, _w, _a, r in voir.zones() if k == "V1")), carre(a, G("VIEW_3D", "WINDOW"))))
        C[q] = L[-1][0]
    return f
def suit(): v = voir.etat["V1"]; print("INFO viewer en plus : peint avec la tête à", C["peint"][-6:], "image tirée", AL._lit.get("f"), "compo", S().frame_current, "gardée ici", VB.gardee(v, S()) is not None, "gardées", len(AG.RESERVE.partis) if hasattr(AG.RESERVE, "partis") else None, flush=True); ok("le viewer en plus suit pendant le geste, sans rien calculer", None not in (C["v5"], C["v30"]) and C["v30"] - C["v5"] > .1 and v.fait[1] == 5 and VV._vie["compte"] == C["n"], (C["v5"], C["v30"], v.fait[1], VV._vie["compte"], C["n"], C["calculs"][-3:], C["photos"]))
def damier(q): return lambda: setattr(voir.etat["V1"], "damier", q)
def sien(): ok("avec sa transparence, il garde son image", VB.gardee(voir.etat["V1"], S()) is None)
def rattrape(): ok("relâchée, il finit à la même place", None not in (C["v30"], C["fin"]) and abs(C["fin"] - C["v30"]) < .01 and voir.etat["V1"].fait[1] == 30, (C["v30"], C["fin"], voir.etat["V1"].fait[1]))
V_ = [lambda: S().frame_set(5), rien, ouvre, *[rien] * 5, quand(pret, 1, 200), remplis, rien, quand(pret, 3, 200), note_("v5"), rien, quand(pret, 3, 200), lambda: C.__setitem__("n", VV._vie["compte"]), va(6), prend(6), rien, va(30), rien, rien, peint(30), note_("v30"), suit, damier(True), sien, damier(False), lache(30), rien, rien, quand(pret, 1, 200), note_("fin"), rattrape]
i = LENTE.index(dit_fiches); LENTE[i + 1:i + 1] = [echap(25), rien, rien, ombre, va(8), prend(8), aussitot(8), va(25), rien, aussitot(25), lambda: C.update(remue=True), lache(25), rien, signale, va(8), prend(8), aussitot(8), va(30), rien, aussitot(30), lache(30), rien, va(30), prend(30), rien, lache(30), rien, zero, va(8), prend(8), aussitot(8), echap(8), rien, lache(30), lambda: C.update(remue=False), lambda: S().frame_set(12), rien, va(25), prend(25), quand(lue, 1, 60), zero]
lance([monte, *[rien] * 5, remplis, rien, rien, zero, va(5), prend(5), rien, montre(5), va(12), rien, montre(12), va(30), rien, montre(30), heure, pas_lecture, fige("tiree"), rien, immobile, rien_refait, lache(30), rien, rien, rien, fini(30, "lâchée, la compo est à l'image choisie"), fige("vraie"), pareil, tetes,
       annule, rien, rien, fini(0, "un seul Annuler pour le geste"), remplis, rien, zero, va(8), prend(8), rien, va(25), rien, montre(25), echap(25), rien, rien, fini(0, "Échap rend l'image d'avant"), lache(25), rien,
       trou, va(18), prend(18), rien, montre(18), va(20), rien, rien, calcule(20), fige("trou_tire"), lache(20), rien, rien, rien, fini(20, "lâchée sur une image calculée en route"), fige("trou_vrai"), trou_pareil, lambda: S().frame_set(0), rien, remplis, trou, va(18), prend(18), rien, va(20), rien, rien, calcule(20), zero, va(22), rien, montre(22, " après un trou"), echap(22), rien, rien, fini(0, "Échap après un calcul rend aussi l'image d'avant"), lache(22), rien, vitesse,
       son(True), va(12), prend(12), rien, blender, lache(12), rien, rien, fini(12, "relâchée"), son(False), rien, *LENTE, vide_, quand(lambda: AG.su(S()) is not None, 1, 60), va(15), prend(15), rien, rien, calcule(15), lache(15), rien, rien, fini(15, "relâchée, barre vide au départ"), lambda: setattr(AG.reglages(), "apercu", False), va(12), prend(12), rien, eteint, lache(12), rien, rien, fini(12, "relâchée, sans aperçu"), rallume, *V_], .1)
