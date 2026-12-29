"""Fabriquer une version légère, dans un second Blender sans fenêtre ni kit : la vidéo se réduit image par image, dans un fichier où chacune se lit seule.
Appelé avec : source, sortie, largeur, hauteur, images, espace de couleur, et où écrire l'avancement"""
import os
import sys
import bpy


def vide(n):
    return next((e.identifier for e in bpy.types.ColorManagedSequencerColorspaceSettings.bl_rna.properties["name"].enum_items if e.identifier == n), None)


def transparente(p):
    """Une vidéo qui a une couche de transparence se copie avec elle"""
    i = bpy.data.images.load(p)
    d = i.depth in {32, 64, 128}
    bpy.data.images.remove(i)
    return d


def fait(src, out, w, h, n, suivi):
    s = bpy.context.scene
    r, c = s.render, bpy.data.movieclips.load(src)
    r.fps, r.fps_base = max(1, round(c.fps)), max(1, round(c.fps)) / c.fps
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100       # avant la bande, qui se règle dessus en arrivant
    s.sequence_editor_create()
    q = s.sequence_editor.strips.new_movie("v", src, 1, 1, fit_method="STRETCH")
    if vide("sRGB"):                                    # les nombres passent tels quels : l'image garde la façon de lire de la vraie
        s.sequencer_colorspace_settings.name = q.colorspace_settings.name = "sRGB"
    s.display_settings.display_device, s.view_settings.view_transform = "sRGB", "Standard"
    s.view_settings.look, s.view_settings.exposure, s.view_settings.gamma = "None", 0, 1
    q.blend_type, q.use_deinterlace = "REPLACE", False
    s.frame_start, s.frame_end = 1, n
    r.image_settings.media_type, r.image_settings.file_format = "VIDEO", "FFMPEG"
    f, clair = r.ffmpeg, transparente(src)
    f.format, f.codec, f.audio_codec = "QUICKTIME", "PNG" if clair else "H264", "NONE"
    if clair:
        r.image_settings.color_mode, r.film_transparent = "RGBA", True
    else:
        f.gopsize, f.constant_rate_factor, f.ffmpeg_preset, f.use_max_b_frames = 1, "HIGH", "REALTIME", False
    r.use_file_extension, r.filepath = False, out

    def note(*_a):
        with open(suivi, "w", encoding="utf-8") as g:
            g.write(str(s.frame_current))
    bpy.app.handlers.render_write.append(note)
    bpy.ops.render.render(animation=True)
    i = bpy.data.images.load(out)
    if not os.path.isfile(out) or i.frame_duration != n:        # une image de plus ou de moins décalerait tout
        print("Error: la copie a", i.frame_duration, "images au lieu de", n)
        sys.exit(1)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    fait(a[0], a[1], int(a[2]), int(a[3]), int(a[4]), a[5])
