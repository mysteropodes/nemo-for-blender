"""Afficher une compo sur un objet 3D, dans la vraie fenêtre : la fenêtre de réglages, la barre d'avancement, Échap qui arrête sans rien laisser, puis la pose et son annulation"""
import os, shutil, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import comp, compo_objet as K, compo_objet_ui as U, decor_marques, decor_objets as Q
D, N, V = bpy.data, bpy.ops.nemo_kit, {}
DOS = os.path.join(OUT, "compo_objet"); shutil.rmtree(DOS, ignore_errors=True); os.makedirs(DOS)
def dossiers(): return sorted(f for f in os.listdir(DOS) if os.path.isdir(os.path.join(DOS, f)))
def pas(n):
    with vue(): bpy.ops.ed.undo_push(message=n)
def monte():
    c = S(); e = D.scenes.new("Écran"); comp.setup(e, 160, 90, 25, 1, (0, 0, 1), "2D"); e.eevee.taa_render_samples = 1; e.frame_end = e.frame_start + 11
    s = D.scenes.new("Plateau"); s.frame_start, s.frame_end = 0, 11; me = D.meshes.new("Plaque"); me.from_pydata([(-1.6, 0, -.9), (1.6, 0, -.9), (1.6, 0, .9), (-1.6, 0, .9)], [], [(0, 1, 2, 3)]); me.materials.append(D.materials.new("Gris")); o = D.objects.new("Plaque", me); s.collection.objects.link(o)
    q = D.objects.new("Oeil", D.cameras.new("Oeil")); q.location, q.rotation_euler = (0, -8, 0), (1.5708, 0, 0); s.collection.objects.link(q); s.camera = q; V["c"], V["n"] = c, c.name
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(DOS, "travail.blend"))
def ajoute():
    with vue(): N.project_add(key="C:Plateau")
    pas("ajout")
def choisit(): Q.ouvre(decor_marques.du(S()), True); Q.lignes(S()); S().view_layers[0].objects.active = None; [o.select_set(False) for o in S().objects]; Q.choisir(S(), [O("Plaque")]); T.redraw(); pas("choix")
def ouvre():
    with vue(): N.compo_objet("INVOKE_DEFAULT")
def dure(n):
    """Une machine rapide dessine douze images avant qu'on touche Échap : la compo qu'on arrête est longue"""
    def f():
        e = D.scenes["Écran"]; e.frame_end = e.frame_start + n - 1
    return f
def lance(**k):
    def f():
        with vue(): V["r"] = N.compo_objet("EXEC_DEFAULT", True, compo="Écran", place="FACE", fond=True, **k)
    return f
def en_route(): ok("elle se dessine sans bloquer, une part à la fois", V["r"] == {"RUNNING_MODAL"} and 0 < U._etat.get("part", 0) < 1, (V["r"], dict(U._etat)))
def arretee(): ok("Échap : rien n'est posé, et le dossier s'en va", not U._etat and not U._fini and K.portee(O("Plaque")) is None and dossiers() == [], (dict(U._etat), dossiers()))
def posee(): ok("à la fin, l'objet la montre", not U._etat and not U._fini and K.portee(O("Plaque")) is not None and [len(os.listdir(os.path.join(DOS, d))) for d in dossiers()] == [12], (dict(U._etat), dict(U._fini), dossiers())); ok("sans changer de compo ni d'image", S().name == V["n"])
def annule():
    with vue(): bpy.ops.ed.undo()
def reprise(): ok("une annulation la retire, ses images restent sur le disque", K.portee(O("Plaque")) is None and len(dossiers()) == 1, dossiers())
a = (rien, rien, rien)
deroule([esc, monte, rien, ajoute, *a, choisit, *a, shot("compo_objet_volet"), ouvre, *a, shot("compo_objet_fenetre"), esc, *a, dure(600), rien, lance(), quand(lambda: U._etat.get("part", 0) > 0, 1, 600), en_route, esc, quand(lambda: not U._etat, 2, 600), *a, arretee,
         dure(12), rien, lance(), rien, quand(lambda: not U._etat and not U._fini, 4, 3000), *a, posee, shot("compo_objet_pose"), annule, *a, reprise])
