"""Les suites d'images : PNG, EXR, TIFF ou JPEG, avec leur profondeur. L'export direct et la file de rendu y lisent les mêmes choix."""

# clé : (nom, explication, format de Blender, profondeur, transparence, fin du fichier). Les clés sont écrites dans les projets : ne jamais les changer
SORTES = {"PNG8": ("PNG 8 bits", "Le plus courant, fond transparent", "PNG", "8", True, ".png"), "PNG16": ("PNG 16 bits", "Dégradés sans marches, fond transparent", "PNG", "16", True, ".png"),
          "EXR16": ("EXR 16 bits", "Pour l'étalonnage et le compositing : garde ce qui dépasse le blanc, en couleurs linéaires, avec la transparence", "OPEN_EXR", "16", True, ".exr"),
          "EXR32": ("EXR 32 bits", "Comme l'EXR 16 bits, en précision complète ; très lourd", "OPEN_EXR", "32", True, ".exr"),
          "TIFF16": ("TIFF 16 bits", "Sans perte, fond transparent", "TIFF", "16", True, ".tif"), "JPEG": ("JPEG", "Léger, avec le fond de la compo", "JPEG", "8", False, ".jpg")}
PASSAGE = {"FOND8": ("", "", "PNG", "8", False, ".png")}         # jamais au choix : une image avec le fond de la compo, en route vers un film (rendu_partage.py)
CHOIX = [(k, n, d, i) for i, (k, (n, d, *_r)) in enumerate(SORTES.items())]
FINS = {".png", ".exr", ".tif", ".tiff", ".jpg", ".jpeg"}
GARDE = ("exr_codec", "tiff_codec", "quality")          # ce que cet export change en plus dans la compo, à lui rendre ensuite


def transparent(k):
    return (SORTES | PASSAGE)[k][4]


def regle(im, k):
    """Les réglages d'image d'un rendu Blender, pour cette sorte de suite"""
    _n, _d, sorte, bits, alpha, _fin = (SORTES | PASSAGE)[k]
    im.media_type = "IMAGE"
    im.file_format, im.color_mode = sorte, "RGBA" if alpha else "RGB"
    if sorte != "JPEG":
        im.color_depth = bits
    if sorte == "OPEN_EXR":
        im.exr_codec = "ZIP"
    elif sorte == "TIFF":
        im.tiff_codec = "DEFLATE"
    elif sorte == "JPEG":
        im.quality = 95


def d_apres(fin):
    """La sorte de suite que demande une fin de fichier"""
    return {".exr": "EXR16", ".tif": "TIFF16", ".tiff": "TIFF16", ".jpg": "JPEG", ".jpeg": "JPEG"}.get(fin, "PNG8")
