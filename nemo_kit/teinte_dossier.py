"""La couleur d'un dossier dans la timeline : son étiquette de Blender, ou une couleur choisie comme pour un calque"""
import bpy


class _Tints:
    """Étiquette de couleur d'une collection → sa couleur dans le thème de Blender"""

    def get(self, tag, default=None):
        n = tag[6:] if tag.startswith("COLOR_") else ""
        L = bpy.context.preferences.themes[0].collection_color
        return tuple(L[int(n) - 1].color[:3]) if n.isdigit() and 0 < int(n) <= len(L) else default


FOLDER_TINTS = _Tints()


def folder_tint(c, default=None):
    """La couleur d'un dossier : celle qu'on lui a choisie, sinon l'étiquette de sa collection"""
    return tuple(c.ak_teinte) if c.ak_teinte_choisie else FOLDER_TINTS.get(c.color_tag, default)


def folder_tag(c):
    """Son étiquette en un mot, pour voir si elle a changé"""
    return c.color_tag + ("#" + "".join(f"{round(v * 255):02X}" for v in c.ak_teinte) if c.ak_teinte_choisie else "")


def same_tint(new, old):
    new.color_tag, new.ak_teinte, new.ak_teinte_choisie = old.color_tag, old.ak_teinte, old.ak_teinte_choisie
