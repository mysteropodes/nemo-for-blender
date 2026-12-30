"""Les mêmes retouches que t_apercu_faux, quand c'est le moteur 2D qui dessine (sans texte animé ni dossier remappé, qu'il laisse à Blender) : aucune image gardée n'est fausse, et après chaque retouche son image est celle de Blender. PARTIE=1/8 à 8/8, un f à la fin avec modes de fusion"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
import ecran; vrai_lance, ecran.lance = ecran.lance, lambda etapes, *a, **k: ETAPES.extend(etapes)
ETAPES = []
exec(open(os.path.join(os.path.dirname(__file__), "t_apercu_faux.py"), encoding="utf-8").read().replace('source_text.key(t, 0, "Un"); source_text.key(t, 20, "Deux")', 'pass').replace('folder_time.on(O("Dossier"), S(), [(0, 0), (39, 10)])', 'setattr(O("Dossier"), "scale", (.8, .8, 1))').replace('source_text.key(O("Titre"), 20, "Trois")', 'setattr(O("Titre").data, "body", "Trois")'))
from bl_ext.user_default.nemo_kit import apercu_moteur as AM, moteur_2d
C.update(la=moteur_2d.bibliotheque() is not None, par=[], blender=[], moteur=0); PREND, REMPLIS, VERDICT, REGARDE = AM.prend, remplis, verdict, F[9]
def _prend(*a):
    t = PREND(*a); C["par"].append(t is not None); return t
AM.prend = _prend
def lumiere(a):
    """Blender lisse un bord en lumière, avant l'écran : entre une lueur blanche et un calque jaune, un dixième de point de blanc se lit 105 sur 255. En lumière, le frémissement d'un bord s'annule quel que soit son contraste"""
    a = a / 255; return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
def ouvert(): return not C["la"] or any(m is not None for m in AM._moteurs.values()) or AM._la["panne"]
def allume(): C["la"] and (AM.seance(S(), True), AM._moteur(S()))
def remplis(n=16, F=None):
    """Une série comme au repos : la compo s'ouvre dans le moteur, puis se referme"""
    AM.seance(S(), True)
    try: return REMPLIS(n, F)
    finally: AM.ferme()
def verdict(q, F, n=16):
    AM.seance(S(), True); C["par"] = []
    try:
        b = VERDICT(q, F, n); m = prises([REGARDE], ech(n)); tout = C["par"] and all(C["par"])
    finally: AM.ferme()
    if not (C["la"] and tout and m): C["blender"].append((q, AM.raison(S()))); return b
    C["moteur"] += 1; AG.reglages().apercu_moteur = False
    try: v = prises([REGARDE], 4 if logiciel() else n)[REGARDE]
    finally: AG.reglages().apercu_moteur = True
    m = m[REGARDE]; d = np.abs(m - v).max(2); net = float(np.abs(flou((m - v) / 255)).max() * 255); lum = float(np.abs(flou(lumiere(m) - lumiere(v))).max() * 255); bon = d.mean() < 3 and lum < (32 if logiciel() else 24) and net < 60
    if not bon: garde_image(f"{q}_moteur", m); garde_image(f"{q}_blender", v)
    ok("celle de Blender, " + q, bon, ("moyen", round(float(d.mean()), 2), "max", int(d.max()), "lissé", round(net, 1), "en lumière", round(lum, 1))); return b
def bilan(): print("INFO par le moteur", C["moteur"], "| par Blender", C["blender"], flush=True); ok("le moteur a dessiné après au moins une retouche", not C["la"] or C["moteur"] > 0, C["blender"])
i = ETAPES.index(pret); vrai_lance([*ETAPES[:i], allume, quand(ouvert, 1, 60), pret, *[e for f in ETAPES[i + 1:] for e in ((f, allume, quand(ouvert, 1, 60)) if f is calme else (f,))], bilan], .12)      # une autre taille : le moteur se rouvre, on l'attend
