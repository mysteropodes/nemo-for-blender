"""Un partage a ses bornes, sans autre machine : un ordinateur qui n'avance plus rend ses images, un disque presque plein ne se remplit pas, un plan ne garde que ce qui s'ouvre, et rien ne dit où le projet est rangé"""
import sys, os, json, shutil, time, types; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import edit_place, edit_plan as plan, edit_range as er, partage_bac_sur as BS, partage_medias as M, partage_session as PS, rendu_partage as RP, rendu_partage_fils as RF, rendu_partage_invite as RI, rendu_partage_plan as P
vraie, H = time, types.SimpleNamespace(t=1000.0, dort=lambda _s: None)
faux = types.SimpleNamespace(monotonic=lambda: H.t, time=lambda: H.t, sleep=lambda s: H.dort(s))

# ---------------------------------------------------------------- un ordinateur prêté qui n'avance plus
RP.time, RP.prets = faux, lambda s: {1: "B"}
def lot(temps):
    l = RP.Commun.__new__(RP.Commun); l.s, l.r, l.examen, l.plan = None, "x", {}, P.Plan(0, 99); l.gens = {1: {"etat": "pret", "vu": H.t}}
    l.serre = types.SimpleNamespace(done=lambda: False); l.plan.confie(1, 1, H.t)
    if temps: l.plan.temps[RP.MOI] = temps
    return l
def passe(l, t, signe=True):
    """t secondes, un signe de vie toutes les vingt → les secondes au bout desquelles ses images sont reprises"""
    a = H.t
    while H.t - a < t:
        H.t += 20
        if signe: l.gens[1]["vu"] = H.t
        l._presents(None)
        if l.gens[1]["etat"] != "pret": return H.t - a
    return None
l = lot(2.0); d = passe(l, 3000); ok("il donne des nouvelles mais aucune image : elles sont confiées à un autre", d and 600 < d < 700 and l.plan.reste() == 100 and not l.plan.attend(1), d)
l = lot(200.0); d = passe(l, 1900); ok("  des images longues à calculer : on lui laisse le temps", d is None, d); d = passe(l, 900); ok("  mais pas toujours", d is not None, d)
l = lot(0); d = passe(l, 3000); ok("  tant qu'on ne sait pas ce que demande une image, on attend", d is None, d)
l = lot(2.0); d = passe(l, 400, False); ok("sans nouvelles, trois minutes suffisent", d and d <= 200, d)
l = lot(2.0); passe(l, 500); l.gens[1]["rend"] = H.t; d = passe(l, 500); ok("une image reçue, et le compte repart", d is None, d)
l = lot(2.0); l.plan.lache(1); d = passe(l, 3000); ok("rien à faire n'est pas ne rien rendre", d is None, d)

# ---------------------------------------------------------------- le disque de qui prête
d = os.path.join(OUT, "bornes"); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); dits, LIBRE = [], [10 * 2 ** 30]
RI.shutil = types.SimpleNamespace(disk_usage=lambda _d: types.SimpleNamespace(free=LIBRE[0]), rmtree=shutil.rmtree); RI.rangement = types.SimpleNamespace(dossier=lambda n: os.path.join(d, n)); RI.veille = lambda: None
class S:
    dossier, medias = d, M.Medias(d)
    manque, moi, cours = [], 0, None
    def vite(self, m): dits.append(m)
    def envoie(self, m, *_a, **_k): dits.append(m)
s = S(); PS.ouverte = lambda: s; RI.PRETE[0] = s
def demande(libre):
    LIBRE[0] = libre; dits.clear(); m = {"r": "0123456789ab", "liste": [None], "medias": [], "peintes": [["une", ".png"]]}
    try: RI._rendu(s, 0, m, b"x" * 50)
    except OSError: pass
    return RI.ICI[0] if RI.ICI else None
ok("moins de 3 Go libres : le projet n'est pas pris, et on dit pourquoi", demande(int(2.9 * 2 ** 30)) is None and dits and "place" in dits[-1]["pourquoi"], dits)
c = demande(4 * 2 ** 30); ok("assez de place : il est pris", c is not None and os.path.isdir(c.d), dits)
LIBRE[0] = 2 ** 30; RI._peinte(s, 0, {"r": c.r, "k": 0}, b"y" * 99) if c else 0; ok("le disque se remplit entre-temps : le travail s'arrête et rend sa place", not RI.ICI and dits[-1]["quoi"] == "rate" and not os.path.exists(c.d), dits)
c = demande(4 * 2 ** 30); RI._peinte(s, 0, {"r": c.r, "k": 0}, b"y" * 99); ok("une image peinte se range", not c.manque and os.path.getsize(c.peintes[0][1]) == 99)
c.t["liste"] = [{"scene": "x"}]; c.a = types.SimpleNamespace(k=0, e={"fait": 0}, ferme=lambda: None); c.a.demande = lambda **_k: setattr(c.a, "k", c.a.k + 1)
for i in range(60): c.a.e["fait"] = max(0, i - 2); RI._suite(s, 0, {"r": c.r, "i": 0, "de": i, "a": i}, None)
ok("des demandes rendues au fur et à mesure passent toutes", c.a.k == 60 and RI.ICI == [c], c.a.k)
for i in range(60): RI._suite(s, 0, {"r": c.r, "i": 0, "de": i, "a": i}, None)
ok("des demandes sans fin arrêtent le travail", not RI.ICI and c.a.k < 90 and dits[-1]["quoi"] == "rate", (c.a.k, dits[-1:]))
RF.time, RF.rendu_2d = faux, types.SimpleNamespace(pour=lambda s: s.session_uid); z = os.path.join(d, RF.SORTIE); os.makedirs(z); w = RF.Ouvrier(d, {"recu": True, "maitre": os.getpid()}, {}); w.scene, w.fin = sc.session_uid, ".png"; attentes = []
def dort(_s):
    L = sorted(f for f in os.listdir(z) if f.startswith("ok_")); attentes.append(len(L))
    if len(attentes) % 5 == 0: os.remove(os.path.join(z, L[0]))
H.dort, le_plus = dort, 0
for f in range(1, 61): sc.frame_set(f); open(os.path.join(z, f"i0_{RF.numero(f)}.png"), "wb").close(); w.image(sc); le_plus = max(le_plus, sum(n.startswith("ok_") for n in os.listdir(z)))
ok("les images qui ne partent pas ne s'entassent pas", le_plus <= RF.AVANCE and len(attentes) >= 5 * 30, (le_plus, len(attentes)))
n = len(attentes); w.t["recu"] = False; [open(os.path.join(z, f"ok_0_{k}.png"), "wb").close() for k in range(900, 960)]; open(os.path.join(z, f"i0_{RF.numero(60)}.png"), "wb").close(); w.image(sc); ok("  sur sa propre machine, rien n'attend", len(attentes) == n)

# ---------------------------------------------------------------- ce qu'on dit, et ce qui part
p = os.path.join(d, "chez moi"); ok("une erreur ne dit pas où c'est rangé", p not in RI._dicible(FileNotFoundError(2, "absent", p)) and p not in RI._dicible(ValueError(p)) and RI._dicible(OSError("plus assez de place sur le disque")) == "plus assez de place sur le disque")
os.makedirs(p); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(p, "projet.blend")); t = bpy.data.texts.new("notes"); t.filepath = os.path.join(p, "notes.txt"); sc.render.filepath = os.path.join(p, "sortie")
f = os.path.join(d, "part.blend"); im = bpy.data.images.new("rangée", 4, 4); im.filepath_raw = os.path.join(p, "rangee.png"); im.file_format = "PNG"; im.save(); im.pack(); im.filepath_raw = os.path.join(p, "rangee.png")
im = bpy.data.images.load(os.path.join(p, "rangee.png")); son = os.path.join(p, "son.wav"); import wave
with wave.open(son, "wb") as q: q.setparams((1, 2, 8000, 0, "NONE", "")); q.writeframes(bytes(16000))
sc.sequence_editor_create().strips.new_sound("son", son, 1, 1); im.use_fake_user = True; avant = [(x.name, x.filepath) for L in (bpy.data.images, bpy.data.sounds) for x in L]
from bl_ext.user_default.nemo_kit import partage_adresses
with M.tout_en_voyage(s.medias.liste()[1]): bpy.ops.wm.save_as_mainfile(filepath=f, copy=True, compress=False, relative_remap=False, check_existing=False)
partage_adresses.efface(f, os.path.join(d, "partage")); import re; b = open(f, "rb").read(); L = [(b[m.start() - 30:m.start() + 60]) for m in re.finditer(rb"hez moi", b)]; ok("le projet qui part ne dit pas où il était : ni les rendus, ni les textes, ni les images, ni les sons", not L, L[:4]); ok("  et ici rien n'a changé", avant == [(x.name, x.filepath) for L in (bpy.data.images, bpy.data.sounds) for x in L] and sc.render.filepath == os.path.join(p, "sortie") and t.filepath == os.path.join(p, "notes.txt"), (sc.render.filepath, t.filepath))
ici = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
if not os.path.isfile(ici): ici = next((os.path.join(r, n) for r, _d, N in os.walk(bpy.utils.system_resource("DATAFILES")) for n in N if n.endswith((".ttf", ".otf", ".woff2"))), "")
def texte():
    c = bpy.data.curves.new("mots", "FONT"); c.font = bpy.data.fonts.load(ici); return c
c = texte(); m = M.Medias(d); m.fichiers = {"0" * 16: {os.path.basename(ici): os.path.join(d, "jamais venue.ttf")}}; m.attendue(c.font.filepath); m.polices(); m.polices_d_ici(); ok("une police annoncée et jamais venue n'est pas cherchée ailleurs sur cette machine", c.font.filepath == "<builtin>", c.font.filepath)
g = os.path.join(d, os.path.basename(ici)); shutil.copy(ici, g); c = texte(); m.fichiers = {"0" * 16: {os.path.basename(ici): g}}; m.attendue(c.font.filepath); m.polices(); m.polices_d_ici(); ok("  venue, elle sert", c.font.filepath == g, c.font.filepath)

# ---------------------------------------------------------------- le bac à sable
def refuse(b, i="e1"):
    try: BS.propre({"o": [[{"id": i, "x": 0, "y": 0}, b]], "x": []}); return False
    except ValueError: return True
im = ["p", "I", "peinte"]; ok("un montage montre une compo, rien d'autre", refuse(im) and refuse(["m", "0" * 16, "a.png", "I", "FILE"]) and not refuse(["c", "0" * 12]) and not refuse(None)); ok("  une carte montre un média", not refuse(im, "k1"))
er.ecris({**plan.vide(), "edits": [{"id": "e1", "x": 0, "y": 0}, {"id": "e2", "x": 9, "y": 0}], "cartes": [{"id": "k3", "x": 0, "y": 0}], "n": 3})
t = er.groupe(True); t["p_e1"] = sc; t["p_e2"] = t["p_k3"] = bpy.data.images.new("peinte", 4, 4); er.propre(); q = er.lis(); ok("un projet où un montage montre une image s'ouvre : ce montage-là s'en va", [o["id"] for o in q["edits"]] == ["e1"] and [o["id"] for o in q["cartes"]] == ["k3"], q)
Z = [{"id": f"z{i}", "n": "", "x": i, "y": i, "w": 9000 - 2 * i, "h": 9000 - 2 * i, "compo": 1} for i in range(1, 901)]; q = BS.plan_sur(json.dumps({**plan.vide(), "zones": Z})); ok("un plan reçu n'a qu'un nombre raisonnable de zones", len(q["zones"]) == BS.ZONES, len(q["zones"]))
for z_ in (Z[:BS.ZONES], Z[:BS.ZONES][::-1]):
    p = plan.Plan({**plan.vide(), "zones": z_}, {}, {}, {}); t0 = vraie.time(); v = edit_place.Vue(); r = v.zones(p); dt = vraie.time() - t0; ok("toutes ces zones l'une dans l'autre se placent vite", dt < 1.5 and len(r) == BS.ZONES, dt)
p = plan.Plan({**plan.vide(), "zones": Z[:12]}, {}, {}, {}); ok("  à la même place qu'une par une", all(v.zones(p)[z_["id"]] == v.zone(p, z_) for z_ in Z[:12]))
print("FIN")
