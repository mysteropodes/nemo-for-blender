"""L'aperçu calculé par le moteur 2D : ses images sont celles de la vue, rien ne reste changé dans le projet, et une compo qu'il refuse va à Blender. PARTIE : simple, lourd, formes"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import apercu_cadre, apercu_moteur as AM, finesse, moteur_2d
PART = os.environ.get("PARTIE") or "simple"; F = {"simple": [0, 30, 60], "lourd": [0, 40], "formes": [0, 30, 60]}[PART]
def etat():
    """Tout ce que lire une compo pourrait laisser derrière soi"""
    s = S(); return s.frame_current, s.camera and s.camera.name, [(o.name, o.hide_viewport, o.hide_render, o.hide_get(), o.data.name if o.data else "", [(m.name, m.show_viewport, m.show_render) for m in o.modifiers]) for o in s.objects], len(bpy.data.objects), len(bpy.data.meshes)
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9; {"simple": simple, "lourd": lourd, "formes": formes}[PART](); C["la"] = moteur_2d.bibliotheque() is not None
    S().render.preview_pixel_size = "1"; print("INFO moteur", moteur_2d.bibliotheque(), "écran", bpy.context.preferences.system.pixel_size, flush=True); recadre()      # pleine taille, quel que soit l'écran
def paire():
    """Une image de taille paire, quelle que soit la fenêtre : sa moitié se compare alors point par point (demie). Impaire, la référence serait adoucie deux fois"""
    r = AI.place(S())[3].region_3d
    for _i in range(80):
        if not any(n % 2 for n in apercu_cadre.mesure(S(), AI.place(S()))[2]): break
        r.view_camera_zoom -= .05; r.update(); dessine(1)
def posee():
    """La fenêtre a-t-elle fini de prendre sa place ? Sous Windows, elle s'agrandit parfois plusieurs secondes après le départ : l'image suivante n'aurait plus la même taille"""
    r = G("VIEW_3D", "WINDOW"); q = (W().width, W().height, r.width, r.height); pareil = C.get("taille") == q; C["taille"] = q
    if not pareil: recadre(); paire()
    return pareil
def neuf():
    s = S(); ok("une compo neuve est au moteur, s'il existe ici", AM.permis(s) == C["la"], (AM.raison(s), finesse.MARQUE in s))
    if C["la"]: AM.seance(s, True); AM._compo(s); AM.ferme()
def ouvert(): return not C["la"] or any(m is not None for m in AM._moteurs.values()) or AM._la["panne"]
def pose(): ok("ouvert, sans encore d'image : fermer Blender ici ne passera pas pour une panne", not os.path.exists(AM._temoin()))
def quitte():
    from bl_ext.user_default.nemo_kit import apercu_barre
    if C["la"]: AM._pose(); apercu_barre._quitte(); ok("Blender fermé pendant que le moteur s'ouvre : ce n'est pas une panne", not os.path.exists(AM._temoin()))
def compte(): f = AM.prend; C["par"] = []; AM.prend = lambda *a: (lambda t: (C["par"].append(t is not None), t)[1])(f(*a))
def remplit():
    prises(F[:1]); C["par"] = []                        # la première image finit ce que le kit avait remis à plus tard
    a = etat(); v = AC.version(); k = carte(); t = time.perf_counter(); n = remplis(F=F); t = time.perf_counter() - t; b = etat(); print("INFO TEMPS", PART, round(t * 1000 / max(1, len(C["par"]))), "ms par image, ouverture", {k: round(q * 1000) for k, q in AM._couts.items()}, flush=True)
    ok("toutes les images viennent du moteur", not C["la"] or C["par"] and all(C["par"]), (AM.raison(S()), C["par"], AM._la["panne"])); ok("le projet est comme avant", a == b, [q for q in zip(a[2], b[2]) if q[0] != q[1]][:3] if a[2:3] != b[2:3] else (a[0], b[0], a[3:], b[3:]))
    ok("les images gardées restent bonnes", bonnes(AG.plan(S())) == n and carte() == k, (bonnes(AG.plan(S())), n, v, AC.version())); ok("le témoin est rangé", not os.path.exists(AM._temoin()))
def coupe():
    """Les mêmes images par Blender : à un bord près, les mêmes points"""
    k = carte(); g = {f: pixels(AG.RESERVE.prend(k[f])) for f in F}; AG.reglages().apercu_moteur = False; C["par"] = []; q = carte(); ok("éteint, les images changent de nom", not C["la"] or not set(k.values()) & set(q.values()))
    b = prises(F, 4 if logiciel() else 16); ok("éteint, Blender dessine", b and not any(C["par"]), C["par"])
    C["grande"] = b[F[1]]
    for f in F:
        d = np.abs(g[f] - b[f]).max(2); net = float(np.abs(flou((g[f] - b[f]) / 255)).max() * 255); garde_image(f"moteur_{f}", g[f]); garde_image(f"blender_{f}", b[f]); ok(f"image {f} : celle de Blender", g[f].shape == b[f].shape and d.mean() < 3 and net < (32 if logiciel() else 24), ("moyen", round(float(d.mean()), 2), "max", int(d.max()), "lissé", round(net, 1)))
def rallume():
    AG.reglages().apercu_moteur = True; C["par"] = []; prises(F[:1]); ok("rallumé, le moteur reprend", not C["la"] or C["par"] == [True], C["par"])
def demie():
    """En demi-résolution, le moteur réduit l'image de l'export ; Blender, lui, dessine directement en petit, avec des bords plus doux. L'image du moteur est celle de la grande, réduite"""
    if not C["la"]: return
    S().render.preview_pixel_size = "2"; C["par"] = []; p = prises(F[1:2])[F[1]]; g = C["grande"]; h, l = p.shape[0], p.shape[1]
    ok("demi-résolution : deux fois plus petite, et du moteur", C["par"] == [True] and abs(g.shape[0] - 2 * h) < 2 and abs(g.shape[1] - 2 * l) < 2, (C["par"], g.shape, p.shape))
    g = (lambda q: (q[0::2, 0::2] + q[1::2, 0::2] + q[0::2, 1::2] + q[1::2, 1::2]) / 4)(np.pad(g.astype(np.float32), ((0, 2), (0, 2), (0, 0)), "edge")[:2 * h, :2 * l])
    d = np.abs(p - g).max(2); garde_image("demie", p); ok("demi-résolution : la grande image de Blender, réduite", d.mean() < 3, ("moyen", round(float(d.mean()), 2), "max", int(d.max())))
    S().render.preview_pixel_size = "1"
def tombe():
    if not C["la"]: return
    open(AM._temoin(), "w", encoding="utf-8").write(AM._version()); AM._la["panne"] = None; ok("un autre Blender qui ouvre le sien ne dit rien", AM.permis(S())); os.remove(AM._temoin())
    p = AM._temoin(2 ** 22 + 7); open(p, "w", encoding="utf-8").write(AM._version()); AM._la["panne"] = None; ok("un moteur qui a fait tomber Blender ne se rouvre pas", not AM.permis(S())); AG.reglages().apercu_moteur = True; ok("sauf si on le redemande", AM.permis(S()) and not os.path.exists(p))
def refuse():
    s = S(); s.camera.data.dof.use_dof = True; ok("un flou de profondeur reste à Blender", AM.nom(s) == ""); s.camera.data.dof.use_dof = False
    if C["la"]: AM._la["neuf"] = True; t = AM.tl_vue.guides; AM.tl_vue.guides = lambda _s: {0: 0}; prises(F[:1]); AM.tl_vue.guides = t; ok("une compo refusée ne laisse pas de témoin", not os.path.exists(AM._temoin()))
    m = s.pop(finesse.MARQUE); ok("un projet plus ancien reste à Blender", AM.nom(s) == ""); s[finesse.MARQUE] = m
def vieille(): AG.vide(); calme()
fin = [rien] * 2
lance([monte, *fin, quand(posee, 25, 200), neuf, quand(ouvert, 1, 40), pose, compte, calme, remplit, *(comparaison(F[1], "moteur " + PART) if PART == "simple" else []), paire, coupe, *fin, rallume, demie, *fin, tombe, refuse, *fin, quitte], .15)
