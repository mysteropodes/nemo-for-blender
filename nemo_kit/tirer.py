"""Tirer à la souris dans une vue : le même déroulé pour les outils qui bougent des poignées (os, points d'un tracé)."""
FAR = 4                                                 # en deçà, c'est un clic


class Pull:
    """À mélanger à une commande qui range self.x, self.y et self.moved, et qui dit quoi faire : pull (la souris bouge), drop (lâchée), undo (Échap)"""

    def modal(self, context, event):
        kind, down, out = event.type, event.value == "PRESS", None
        if kind == "MOUSEMOVE":
            here = event.mouse_region_x, event.mouse_region_y
            self.seen(here)
            far = max(abs(here[0] - self.x), abs(here[1] - self.y)) >= FAR
            if not (self.moved or far):
                return {"RUNNING_MODAL"}
            self.moved = True
            self.pull(context, event, *here)
        elif down and kind in ("ESC", "RIGHTMOUSE"):
            self.undo(context)
            out = "CANCELLED"
        elif kind == "LEFTMOUSE" and not down:
            self.drop(context)
            out = "FINISHED"
        else:
            return {"RUNNING_MODAL"}
        context.area.tag_redraw()
        return {out or "RUNNING_MODAL"}
