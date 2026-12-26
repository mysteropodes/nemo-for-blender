"""Tirer le bord entre deux zones de l'espace Motion. Blender s'en charge dès qu'il le veut bien ; mais contre une colonne, il élargirait le volet dans sa zone, ou couperait la zone en deux. Là, c'est ce geste qui pousse le bord."""
import bpy
from . import docking, largeurs

PRISE = 4                                               # points d'interface, de chaque côté du bord
ECART = 12                                              # entre deux zones voisines, Blender laisse moins que ça


def trouve(screen, x, y, u):
    """(axe, zone d'avant, écart) du bord qui passe sous ce point, ou None. axe : 0 pour un bord debout, 1 pour un bord couché"""
    B = [(a, (a.x, a.y), (a.x + a.width, a.y + a.height)) for a in screen.areas]
    out, p = [], (x, y)
    for axe in (0, 1):
        n = 1 - axe
        for a, a0, a1 in B:
            for _b, b0, b1 in B:
                e = b0[axe] - a1[axe]
                if 0 <= e < ECART * u and a1[axe] - PRISE * u <= p[axe] < b0[axe] + PRISE * u and max(a0[n], b0[n]) <= p[n] < min(a1[n], b1[n]):
                    out.append((abs(p[axe] - a1[axe] - e / 2), axe, a, e))
    return min(out, key=lambda q: q[0])[1:] if out else None


def tire(context, event):
    """Commence à tirer le bord qui est sous la souris. Faux s'il n'y en a pas"""
    if trouve(context.screen, event.mouse_x, event.mouse_y, context.preferences.system.ui_scale) is None:
        return False
    try:
        if "RUNNING_MODAL" in bpy.ops.screen.area_move("INVOKE_DEFAULT"):
            return True
    except RuntimeError:                                # Blender a déjà donné le clic à ce que la zone contient
        pass
    return "RUNNING_MODAL" in bpy.ops.nemo_kit.pane_edge("INVOKE_DEFAULT")


class AK_OT_pane_edge(bpy.types.Operator):
    "Élargir ou réduire une zone"
    bl_idname = "nemo_kit.pane_edge"
    bl_label = "Tirer un bord"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return context.screen is not None and docking._chez_nous()

    def invoke(self, context, event):
        q = trouve(context.screen, event.mouse_x, event.mouse_y, context.preferences.system.ui_scale)
        if q is None:
            return {"PASS_THROUGH"}
        self.axe, self.zone, self.ecart = q
        self.p = (event.mouse_x, event.mouse_y)
        self.depart = self.but = self.vu = self.ici()
        self.attend, self.fini = 0, False
        self.horloge = context.window_manager.event_timer_add(.01, window=context.window)
        context.window.cursor_modal_set("MOVE_X" if self.axe == 0 else "MOVE_Y")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def ici(self):
        """Où est le bord en ce moment"""
        a = self.zone
        return a.x + a.width if self.axe == 0 else a.y + a.height

    def pousse(self, context):
        """Amène le bord vers la souris. Vrai quand il n'ira pas plus loin. La zone ne dit sa nouvelle taille qu'au dessin suivant : on l'attend avant de pousser encore"""
        n = self.ici()
        if n != self.vu:
            self.vu, self.attend = n, 0
        if n == self.but or self.attend > 8:            # une zone ne descend pas sous sa plus petite taille
            return True
        if self.attend == 0:
            m = n + self.ecart / 2
            largeurs.pousse(context.window, *((m, self.p[1]) if self.axe == 0 else (self.p[0], m)), self.but - n)
        self.attend += 1
        return False

    def modal(self, context, event):
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"} and not self.fini:
            but = self.depart + (event.mouse_x - self.p[0], event.mouse_y - self.p[1])[self.axe]
            if but != self.but:
                self.but, self.attend = but, 0 if self.attend > 8 else self.attend
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self.but, self.fini, self.attend = self.depart, True, 0
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            self.fini = True
        elif event.type == "TIMER" and self.pousse(context) and self.fini:
            self.cancel(context)
            return {"FINISHED"}
        return {"RUNNING_MODAL"}

    def cancel(self, context):
        context.window_manager.event_timer_remove(self.horloge)
        context.window.cursor_modal_restore()


def register():
    bpy.utils.register_class(AK_OT_pane_edge)


def unregister():
    bpy.utils.unregister_class(AK_OT_pane_edge)
