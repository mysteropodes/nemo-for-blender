"""La façon de dessiner de Blender ici, pour en ouvrir un second qui dessine pareil : entre OpenGL et Vulkan, le même dessin diffère de quelques points à ses bords"""
import gpu


def pareille():
    """Les mots de la ligne de commande"""
    try:
        gpu.init()                                      # sans fenêtre, rien n'est encore prêt
    except (AttributeError, RuntimeError, SystemError):
        pass
    return ["--gpu-backend", gpu.platform.backend_type_get().lower()]
