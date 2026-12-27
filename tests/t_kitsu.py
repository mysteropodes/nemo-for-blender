"""Le lien avec Kitsu, contre un faux serveur de cette machine : se connecter, ouvrir un plan, envoyer, lire les retours, et ne rien laisser traîner dans le projet.
Les réponses ont la forme de celles d'un vrai serveur (Zou 1.2.1, Kitsu 1.1.1), relevées avec un compte inventé."""
import http.server
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

os.environ["no_proxy"] = os.environ["NO_PROXY"] = "*"
sys.path.insert(0, os.environ["AK_TESTS"])
import bpy
from commun import OUT, compo, ok
from bl_ext.user_default.nemo_kit import kitsu_api as api, kitsu_lu as lu, kitsu_plan as kp, kitsu_session as ks, kitsu_ui, remarques, remarques_compo as rc

C, CLE, MOT, MAIL = bpy.context, "cle-tres-secrete", "mot-tres-secret", "artiste@exemple.test"
VU = {"neuf": True, "casse": False, "recu": b"", "efface": 0, "cles": set()}
TRAIT = {"type": "PSStroke", "originX": "left", "originY": "top", "left": 90.0, "top": 90.0, "width": 100.0, "height": 0, "strokeWidth": 20, "stroke": "#ff3860", "scaleX": 1, "scaleY": 1, "angle": 0, "canvasWidth": 400, "canvasHeight": 200,
         "createdBy": "u2", "strokePoints": [{"x": 100, "y": 100, "pressure": .8}, {"x": 300, "y": 100, "pressure": .4}]}      # « width » s'arrête avant la fin du geste, comme dans Kitsu
CADRE = {"type": "rect", "originX": "left", "originY": "top", "left": 38.0, "top": 18.0, "width": 80, "height": 40, "strokeWidth": 4, "stroke": "rgb(0, 128, 255)", "canvasWidth": 400, "canvasHeight": 200, "createdBy": "u2"}
D = {
    "projects/open": [{"id": "p1", "name": "Film", "fps": "24", "resolution": "640x360"}],
    "persons": [{"id": "u1", "full_name": "Une artiste"}, {"id": "u2", "first_name": "Un", "last_name": "regard"}],
    "task-types": [{"id": "g1", "name": "Animation"}],
    "task-status": [{"id": "e2", "name": "Fini", "is_artist_allowed": False}, {"id": "e3", "name": "En cours"}, {"id": "e1", "name": "À valider", "is_feedback_request": True}, {"id": "e4", "name": "Vieux", "archived": True}],
    "shots/with-tasks": [{"id": "s" + n, "name": "SH0" + n, "sequence_name": "SQ1", "project_id": "p1", "nb_frames": 48, "data": {"fps": f}, "tasks": [{"id": "t" + n, "task_type_id": "g1", "assignees": q}]} for n, f, q in (("10", None, ["u1"]), ("2", "12", []))],
    "tasks/t10/previews": [{"id": "v1", "revision": 1, "created_at": "2026-01-02T10:00:00", "updated_at": "2026-01-02T11:00:00", "annotations": [{"time": .834, "drawing": {"objects": [TRAIT, CADRE]}}]}],
    "tasks/t10/comments": [
        {"id": "c2", "created_at": "2026-01-02T12:00:00", "person_id": "u2", "text": "v1 00:00:00:20 (21) \n\nTrop vite\nv1 00:00:00:05 (6) Trop lent", "previews": [], "checklist": [{"text": "Titre", "checked": True, "frame": 13, "revision": 1}, {"text": "Fond"}],
         "replies": [{"id": "r1", "person_id": "u1", "text": "Vu", "date": "2026-01-02T13:00:00"}]},
        {"id": "c1", "created_at": "2026-01-02T10:00:00", "person": {"full_name": "Une artiste"}, "text": "Premier jet", "previews": [{"id": "v1", "revision": 1}], "checklist": []}]}


class Faux(http.server.BaseHTTPRequestHandler):
    def _rend(self, d, code=200):
        b = json.dumps(d).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _tout(self):
        corps, q = self.rfile.read(int(self.headers.get("Content-Length") or 0)), self.path.split("?")[0].removeprefix("/api/")
        VU["cles"].add(self.headers.get("Authorization"))
        if self.path.startswith("/ailleurs/"):
            VU["fuite"] = self.headers.get("Authorization")
        if q == "":
            return self._rend({"api": "Zou", "version": "1.2.1"})
        if q == "auth/app-login/token":
            d = json.loads(corps)
            return self._rend({"message": "?"}, 404) if not VU["neuf"] else self._rend({"access_token": CLE, "user": {"id": "u1", "role": "user", "full_name": "Une artiste"}}) if d["code"] == "bon" and len(d["code_verifier"]) >= 43 else self._rend({}, 400)
        if q == "auth/login":
            d = json.loads(corps)
            return self._rend({"access_token": CLE, "user": {"id": "u1", "role": "user", "full_name": "Une artiste"}} if (d["email"], d["password"]) == (MAIL, MOT) else {}, 200 if d["password"] == MOT else 400)
        if self.headers.get("Authorization") != "Bearer " + CLE:
            return self._rend({"message": "non"}, 401)
        if q == "data/loin":
            self.send_response(302)
            self.send_header("Location", f"http://localhost:{self.server.server_port}/ailleurs/")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if self.command == "DELETE":
            VU["efface"] += 1
            return self._rend(None)
        if q == "actions/tasks/t10/comment":
            VU["mot"] = json.loads(corps)
            return self._rend({"id": "c9"})
        if q.endswith("/add-preview"):
            return self._rend({"id": "v2", "revision": 2})
        if q == "pictures/preview-files/v2":
            VU["recu"], VU["type"] = corps, self.headers["Content-Type"]
            return self._rend({"message": "plein"}, 500) if VU["casse"] else self._rend({})
        return self._rend(D[q[5:]]) if q[5:] in D else self._rend({}, 404)
    do_GET = do_POST = do_DELETE = _tout

    def log_message(self, *_a):
        pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Faux)
threading.Thread(target=web.serve_forever, daemon=True).start()
OU = f"127.0.0.1:{web.server_port}"
P = ks.prefs()


def refus(f):
    try:
        f()
    except api.Refus as e:
        return str(e) or "?"
    return ""


def tour(n=20):
    """Sans fenêtre, les minuteurs de Blender ne tournent pas : on le fait à leur place"""
    t = time.time()
    while ks.pris() and time.time() - t < n:
        ks._poll()
        time.sleep(.02)


def adresses():
    ok("adresse remise au propre", [api.adresse(t) for t in (" kitsu.studio.com/ ", "https://k.fr/productions/12?a=1", "localhost:80", "http://k.fr")] == ["https://kitsu.studio.com", "https://k.fr", "http://localhost:80", "http://k.fr"])
    ok("adresse refusée", all(refus(lambda t=t: api.adresse(t)) for t in ("", "ftp://k.fr", "https://moi:mot@k.fr", "https://", "http://k.fr:99999")))
    ok("http ailleurs que chez soi est signalé", api.claire("http://k.fr") and not api.claire("https://k.fr") and not api.claire("http://localhost:80"))


def navigateur():
    s = api.Serveur(api.adresse(OU))
    ok("le serveur sait passer par le navigateur", s.par_navigateur())
    VU["neuf"] = False
    ok("un ancien ne sait pas", not s.par_navigateur())
    VU["neuf"] = True
    p, r = api.Porte(s), {}
    port, page = p.http.server_port, p.page()
    ok("la page demande avec un défi, jamais avec le secret", p.secret not in page and "code_challenge=" in page and page.startswith(f"http://{OU}/app-login?"))
    f = threading.Thread(target=lambda: r.update(s=p.attend()))
    f.start()
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/?code=vole&state=faux", timeout=5)
        passe = True
    except urllib.error.HTTPError as e:
        passe = e.code != 404
    ok("un code qui n'a pas notre marque ne passe pas", not passe and not r)
    urllib.request.urlopen(f"http://127.0.0.1:{port}/?code=bon&state={p.marque}", timeout=5).read()
    f.join(10)
    ok("le bon ouvre la session", r.get("s") is s and s.cle == CLE)
    ok("la clé ne se montre pas", CLE not in repr(s))
    ok("la clé ne suit pas une redirection vers un autre serveur", refus(lambda: s.demande("data/loin")) != "" and "fuite" not in VU, VU.get("fuite"))
    p = api.Porte(s)
    p.ferme = True
    ok("on peut renoncer", refus(p.attend) != "")


def envoi():
    s, f = api.Serveur("http://" + OU, CLE), os.path.join(OUT, "k.mp4")
    contenu, vus = os.urandom(700_000), []
    with open(f, "wb") as h:
        h.write(contenu)
    ok("la version part", s.envoie("t10", "e1", "Voilà", f, vus.append) == 2 and VU["mot"] == {"task_status_id": "e1", "comment": "Voilà"})
    bord = VU["type"].split("boundary=")[1].encode()
    ok("la vidéo arrive entière", VU["recu"].split(b"\r\n\r\n", 1)[1] == contenu + b"\r\n--" + bord + b"--\r\n" and vus[-1] == 1 and vus == sorted(vus), len(VU["recu"]))
    VU["casse"], n = True, VU["efface"]
    ok("si elle ne passe pas, le commentaire est repris", "500" in refus(lambda: s.envoie("t10", "e1", "", f)) and VU["efface"] == n + 1)
    VU["casse"] = False


def lecture():
    L = {r["id"]: r for r in lu.remarques(D["tasks/t10/comments"], D["tasks/t10/previews"], {"u1": "Une artiste", "u2": "Un regard"}, 24, 101)}
    ok("chaque remarque à son image", {k: r["image"] for k, r in L.items()} == {"c1/0": None, "c2/0": 121, "c2/1": 106, "c2/case0": 113, "c2/case1": None, "v1/20": 121}, {k: r["image"] for k, r in L.items()})
    ok("les mots, sans la marque", (L["c2/0"]["texte"], L["c2/1"]["texte"]) == ("Trop vite", "Trop lent"))
    ok("auteur, réponse, case cochée", L["c2/0"]["auteur"] == "Un regard" and L["c2/0"]["reponses"][0]["texte"] == "Vu" and L["c2/case0"]["fait"] and not L["c2/case1"].get("fait"))
    a, b = L["v1/20"]["traits"]
    proche = lambda P, Q: len(P) == len(Q) and all(abs(x - y) < 1e-6 for x, y in zip(P, Q))
    ok("le trait à la main est à sa place, jusqu'au bout", proche(a["points"], (.25, .5, .75, .5)) and a["teinte"] == "FF3860" and abs(a["epais"] - .03) < 1e-6, a)
    ok("le cadre aussi", proche(b["points"][:4], (.1, .1, .3, .1)) and b["teinte"] == "0080FF", b)
    ok("un quart de tour", proche(lu.traits({"type": "line", "left": 50, "top": 10, "width": 40, "height": 0, "strokeWidth": 0, "angle": 90, "x1": -20, "y1": 0, "x2": 20, "y2": 0, "canvasWidth": 100, "canvasHeight": 100})[0]["points"], (.5, .1, .5, .5)))
    ok("un dessin abîmé ne casse rien", [lu.traits(o) for o in ({}, {"type": "path", "path": "M0", "canvasWidth": 5, "canvasHeight": 5}, {"type": "PSStroke", "strokePoints": [None], "canvasWidth": 5, "canvasHeight": 5})] == [[], [], []])


def dans_blender():
    compo()
    P.kitsu, P.kitsu_serveur, P.kitsu_miennes = True, OU, True
    w = C.window_manager
    w.ak_kitsu_mail, w.ak_kitsu_mot = MAIL, "faux"
    d = dict(kitsu_ui._tape)
    ks.par_mot(d["mail"], d["mot"], "")
    tour()
    ok("mauvais mot de passe : dit, et pas de session", ks.J["rate"] != "" and not ks.ouvert(), ks.J["rate"])
    w.ak_kitsu_mot = MOT
    d = dict(kitsu_ui._tape)
    ks.par_mot(d["mail"], d["mot"], "")
    kitsu_ui._tape.clear()
    tour()
    ok("connecté", ks.ouvert() and not ks.J["rate"], ks.J["rate"])
    ok("mes tâches, puis toutes, dans l'ordre des nombres", [q[2] for q in ks.taches()] == ["SQ1 / SH010 · Animation"] and not setattr(P, "kitsu_miennes", False) and [q[1]["name"] for q in ks.taches()] == ["SH02", "SH010"], [q[2] for q in ks.taches()])
    ok("les états permis, l'avis d'abord", [e["name"] for e in ks.etats()] == ["À valider", "En cours"], [e["name"] for e in ks.etats()])
    n = len(bpy.data.scenes)
    bpy.ops.nemo_kit.kitsu_plan(i="t10")
    tour()
    s = C.scene
    r = s.render
    ok("le plan devient une compo", (len(bpy.data.scenes), r.resolution_x, r.resolution_y, r.fps / r.fps_base, s.frame_end - s.frame_start + 1) == (n + 1, 640, 360, 24, 48), (s.name, r.resolution_x, r.fps, s.frame_start, s.frame_end))
    L = remarques.visibles(rc.de(s))
    ok("ses retours y sont", len(L) == 6 and {x["source"] for x in L} == {"kitsu"} and sum(len(x["traits"]) for x in L) == 2, len(L))
    bpy.ops.nemo_kit.kitsu_plan(i="t10")
    tour()
    ok("la rouvrir n'en fait pas une autre", len(bpy.data.scenes) == n + 1 and C.scene == s and len(remarques.visibles(rc.de(s))) == 6)
    s.frame_end += 5
    ok("un écart se voit", len(kp.ecart(s, ks.plan("t10")[1], ks.projet())) == 1)
    f = os.path.join(OUT, "kitsu.blend")
    bpy.ops.wm.save_as_mainfile(filepath=f, copy=True, compress=False)
    with open(f, "rb") as h:
        b = h.read()
    ok("rien de la session dans le projet", not any(q.encode() in b for q in (CLE, MOT, MAIL, OU)) and b"Trop vite" in b)
    ok("ni dans les préférences", not any(q in str({k: getattr(P, k) for k in P.bl_rna.properties.keys()}) for q in (CLE, MOT, MAIL)))
    garde, D["tasks/t10/previews"] = D["tasks/t10/previews"], {"message": "panne"}
    ks.retours(s)
    tour()
    ok("une lecture ratée n'efface aucun retour", ks.J["rate"] != "" and len(remarques.visibles(rc.de(s))) == 6, ks.J["rate"])
    D["tasks/t10/previews"], ks.S["serveur"].cle = garde, "perdue"
    ks.retours(s)
    tour()
    ok("une déconnexion non plus", not ks.ouvert() and len(remarques.visibles(rc.de(s))) == 6)
    ks.par_mot(MAIL, MOT, "")
    tour()
    C2, V = D["tasks/t10/comments"][0], D["tasks/t10/previews"][0]
    mots, dessins = C2["text"], V["annotations"]
    C2["text"], V["annotations"], V["updated_at"] = "v1 00:00:00:20 (21) \n\nTrop vite", [], "2026-01-02T14:00:00"
    chez_l_autre = rc.de(s)
    ks.retours(s)
    tour()
    ici = {r["id"] for r in remarques.visibles(rc.de(s))}
    ok("une remarque et un dessin retirés dans Kitsu disparaissent ici", ici == {"c1/0", "c2/0", "c2/case0", "c2/case1"}, ici)
    ok("et chez l'autre, qui avait gardé les anciens", {r["id"] for r in remarques.visibles(remarques.reunis(chez_l_autre, rc.de(s)))} == ici)
    C2["text"], V["annotations"], V["updated_at"] = mots, dessins, "2026-01-02T15:00:00"
    ks.retours(s)
    tour()
    ok("un dessin refait au même endroit revient, ici et chez l'autre", all("v1/20" in {r["id"] for r in remarques.visibles(L)} for L in (rc.de(s), remarques.reunis(rc.de(s), chez_l_autre))))
    kp.delie(s)
    ok("délier", kp.lien(s) is None)
    ks.S["serveur"].cle = "périmée"
    ks.relit()
    tour()
    ok("session périmée : il faut se reconnecter", not ks.ouvert() and ks.J["rate"] != "")
    ks.sort()


for f in (adresses, navigateur, envoi, lecture, dans_blender):
    try:
        f()
    except Exception:
        import traceback
        traceback.print_exc()
        ok(f.__name__, False)
allume = kitsu_ui.AK_PT_kitsu.eteint()
P.kitsu, P.kitsu_serveur, P.kitsu_miennes = False, "", True
ok("éteint dans les préférences, le menu Fenêtre ne le propose pas ; allumé, si", kitsu_ui.AK_PT_kitsu.eteint() and not allume)
web.shutdown()
