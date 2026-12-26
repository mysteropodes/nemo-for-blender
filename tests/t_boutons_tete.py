"""Les boutons des en-têtes répondent au clic : tirer une fenêtre par son en-tête ne doit prendre que le vide. Un double-clic n'agrandit pas quand il tombe sur un bouton"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import dock_geste, docking

R = {}
C = bpy.context
U = lambda: C.preferences.system.ui_scale


def droite(x, y=None):
    """Un point de l'en-tête de la timeline, compté depuis son bord droit"""
    r = G("DOPESHEET_EDITOR", "HEADER")
    return r.x + r.width - x * U(), r.y + r.height / 2


def gauche(x):
    r = G("DOPESHEET_EDITOR", "HEADER")
    return r.x + x * U(), r.y + r.height / 2


def appuie(ou, x):
    return [geste(lambda: presse(*ou(x))), rien, rien, rien]


def deux(ou, x):
    """Un vrai double-clic, sur place"""
    def g():
        a, b = ou(x)
        return [lambda: ev(a + 2, b), lambda: ev(a, b), lambda: (clic(a, b), clic(a, b))]
    return [geste(g), rien, rien, rien]


def monde():
    S().frame_end = 100
    S().frame_set(10)
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="RECT")
    R.update(shy=S().ak_shy_on, rec=S().ak_key_all, flou=S().render.use_motion_blur)


def change(nom, k, lit):
    return lambda: ok(nom, lit() != R[k], lit())


def tire_tete(ou, x):
    """Prendre l'en-tête là et le tirer vers la compo ; Échap avant de lâcher"""
    def g():
        a, b = ou(x)
        v = G("VIEW_3D", "WINDOW")
        X, Y = v.x + v.width / 2, v.y + v.height / 2
        return [lambda: ev(a + 2, b), lambda: ev(a, b), lambda: ev(a, b, "LEFTMOUSE", "PRESS"), *[lambda q=q: ev(a + (X - a) * q / 3, b + (Y - b) * q / 3) for q in (1, 2, 3)], rien,
                lambda: R.update(tenu=dock_geste.vise.get("nom")), lambda: ev(X, Y, "ESC", "PRESS"), lambda: ev(X, Y, "LEFTMOUSE", "RELEASE")]
    return [lambda: R.update(tenu=None), geste(g), rien, rien]


def en_haut():
    docking._now.update(bar="TOP")
    docking._bar()


def outil():
    with vue():
        return bpy.context.workspace.tools.from_space_view3d_mode("OBJECT").idname


def forme(x):
    """Un point de la barre rangée en haut. Le bouton Main est le deuxième après le nom de la compo, vers 173 ; quelques points de plus selon la machine"""
    r = G("VIEW_3D", "HEADER")
    return r.x + x * U(), r.y + r.height / 2


def essaie(x):
    return [geste(lambda: presse(*forme(x)) if outil() == R["o"] else [rien]), rien, rien]


deroule([esc, monde, rien, rien, rien, shot("tete"),
         *tire_tete(gauche, 3), lambda: ok("les points se tirent", bool(R["tenu"]), R["tenu"]),
         *tire_tete(gauche, 700), lambda: ok("le vide se tire", bool(R["tenu"]), R["tenu"]),
         *appuie(gauche, 473), lambda: ok("image suivante", S().frame_current == 11, S().frame_current),
         *appuie(gauche, 433), lambda: ok("image d'avant", S().frame_current == 10, S().frame_current),
         *appuie(droite, 103), change("le fantôme", "shy", lambda: S().ak_shy_on),
         *appuie(droite, 123), change("clés automatiques", "rec", lambda: S().ak_key_all),
         *appuie(droite, 83), change("flou de mouvement", "flou", lambda: S().render.use_motion_blur),
         *deux(gauche, 473), lambda: ok("double-clic sur un bouton : rien ne s'agrandit", not W().screen.show_fullscreen and S().frame_current > 10, (W().screen.show_fullscreen, S().frame_current)),
         *tire_tete(droite, 103), lambda: ok("un bouton ne se tire pas", not R["tenu"], R["tenu"]),
         en_haut, rien, rien, rien, rien, rien, shot("haut"), lambda: R.update(o=outil()), *essaie(173), *essaie(189), *essaie(205), lambda: ok("barre d'outils en haut : le bouton Main", outil() != R["o"], (outil(), R["o"], U(), G("VIEW_3D", "HEADER").width))])
