// Ce que le lecteur demande à la carte graphique : un moteur de rendu Rive prêt, une image à remplir, ses pixels en retour.
// Une seule des deux versions est construite : surface_metal.mm (Mac) ou surface_gl.cpp (Linux : EGL ; Windows : WGL).
#pragma once
#include "rive/renderer/render_context.hpp"
#include "rive/renderer/render_target.hpp"
#include <cstdint>
#include <memory>
#include <string>

namespace surface {
rive::gpu::RenderContext* context();                    // nullptr tant que start() n'a pas réussi
bool start(std::string& error);                         // une fois par programme ; sans fenêtre

struct Target {                                         // une image RGBA, 8 bits par couche
    virtual ~Target() = default;
    virtual rive::gpu::RenderTarget* target() = 0;
    virtual const uint8_t* read(uint64_t frame) = 0;    // finit le dessin en cours et rend ses pixels, ligne du haut d'abord ; nullptr : échec
};
std::unique_ptr<Target> make(int w, int h);             // nullptr : plus de mémoire pour cette taille
void submit(rive::gpu::RenderTarget*, uint64_t frame);  // envoie ce qui a été dessiné, sans rien relire

class Scope {                                           // la durée d'un appel : le contexte graphique est à ce fil
public:
    Scope();
    ~Scope();
    Scope(const Scope&) = delete;

private:
    void* kept_[3] = {};
};
}  // namespace surface
