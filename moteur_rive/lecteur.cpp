// Le lecteur de .riv de Nemo Kit : le moteur officiel de Rive (rive-runtime, licence MIT) derrière quelques fonctions C
// que Python appelle par ctypes. Un lecteur = un fichier ouvert ; une partie = un artboard qui joue une animation ou une
// state machine, toujours vers l'avant. Rendu par le Rive Renderer dans une texture à part de celles de Blender : la carte
// graphique elle-même est dans surface_metal.mm (Mac) ou surface_gl.cpp (Linux, Windows).
// Toutes les fonctions rendent 0 (ou nullptr) en cas d'échec, et rvn_error() dit pourquoi. Un seul fil à la fois : verrou.
#include "surface.hpp"
#include "rive/animation/linear_animation.hpp"
#include "rive/animation/linear_animation_instance.hpp"
#include "rive/animation/state_machine_bool.hpp"
#include "rive/animation/state_machine_input_instance.hpp"
#include "rive/animation/state_machine_instance.hpp"
#include "rive/animation/state_machine_number.hpp"
#include "rive/animation/state_machine_trigger.hpp"
#include "rive/animation/state_machine.hpp"
#include "rive/animation/state_machine_listener.hpp"
#include "rive/shapes/paint/shape_paint.hpp"
#include "rive/artboard.hpp"
#include "rive/file.hpp"
#include "rive/relative_local_asset_loader.hpp"
#include "rive/renderer/cmd/deferred_replayer.hpp"
#include "rive/renderer/cmd/deferred_session.hpp"
#include "rive/renderer/ore/ore_context.hpp"
#include "rive/renderer/render_canvas.hpp"
#include "rive/renderer/render_context.hpp"
#include "rive/renderer/render_context_impl.hpp"
#include "rive/renderer/rive_renderer.hpp"
#include "rive/scene.hpp"
#include "rive/viewmodel/runtime/viewmodel_instance_boolean_runtime.hpp"
#include "rive/viewmodel/runtime/viewmodel_instance_color_runtime.hpp"
#include "rive/viewmodel/runtime/viewmodel_instance_enum_runtime.hpp"
#include "rive/viewmodel/runtime/viewmodel_instance_number_runtime.hpp"
#include "rive/viewmodel/runtime/viewmodel_instance_runtime.hpp"
#include "rive/viewmodel/runtime/viewmodel_instance_string_runtime.hpp"
#include "rive/viewmodel/runtime/viewmodel_instance_trigger_runtime.hpp"
#include "rive/viewmodel/runtime/viewmodel_runtime.hpp"
#include "rive/viewmodel/viewmodel.hpp"
#include "rive_png_renames.h"
#include "png.h"
#include <cstdio>
#include <cstring>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

namespace {
std::mutex g_lock;
std::string g_error;
uint64_t g_frame = 0;
const double kStep = 1.0 / 60.0;                        // le pas du lecteur de Rive : scripts et state machines voient les mêmes avances

bool fail(const std::string& s) { g_error = s; return false; }
#define g_ctx (surface::context())

// Un appel : un seul fil, la carte graphique prête pour lui, l'erreur d'avant oubliée
struct Call {
    std::lock_guard<std::mutex> lock{g_lock};
    surface::Scope scope;
};

// Rejoue une image enregistrée : d'abord les canevas des scripts, puis leurs passes GPU, puis l'écran
class Sink : public rive::cmd::DeferredFrameSink {
public:
    Sink(rive::gpu::RenderTarget* t, int w, int h) : target_(t), w_(w), h_(h) {}
    void clear(uint32_t c) { clear_ = c; }
    rive::Factory* factory() override { return g_ctx; }
    rive::gpu::RenderContext* renderContext() override { return g_ctx; }
    rive::Renderer* beginScreenFrame(uint64_t) override {
        begin(w_, h_, kept_ ? rive::gpu::LoadAction::preserveRenderTarget : rive::gpu::LoadAction::clear, clear_);
        screen_ = std::make_unique<rive::RiveRenderer>(g_ctx);
        return screen_.get();
    }
    void beginOreFrame() override {
        if (auto* ore = g_ctx->getOreContext()) {
            rive::ore::Context::FrameDescriptor fd{};
            fd.currentFrameNumber = g_frame + 1;
            fd.safeFrameNumber = g_frame > 2 ? g_frame - 2 : 0;
            ore->beginFrame(fd);
        }
    }
    void endOreFrame() override { if (auto* ore = g_ctx->getOreContext()) { ore->finishOpenPassesFrom(0); ore->endFrame(); } }
    void afterOreFrame() override { g_ctx->impl()->scrubStateAfterOre(); }
    rive::gpu::RenderTarget* targetRenderTarget() override { return target_; }
    void setTargetPreserved(bool p) override { kept_ = p; }
    rive::Renderer* beginCanvasContent(rive::gpu::RenderCanvas* c, uint32_t clear) override {
        canvas_ = c;
        begin((int)c->width(), (int)c->height(), rive::gpu::LoadAction::clear, clear);
        inner_ = std::make_unique<rive::RiveRenderer>(g_ctx);
        return inner_.get();
    }
    void endCanvasContent() override {
        if (!canvas_) return;
        surface::submit(canvas_->renderTarget(), ++g_frame);
        inner_.reset();
        canvas_ = nullptr;
    }
    bool open() const { return screen_ != nullptr; }

private:
    void begin(int w, int h, rive::gpu::LoadAction a, uint32_t clear) {
        rive::gpu::RenderContext::FrameDescriptor fd;
        fd.renderTargetWidth = (uint32_t)w;
        fd.renderTargetHeight = (uint32_t)h;
        fd.loadAction = a;
        fd.clearColor = clear;
        g_ctx->beginFrame(fd);
    }
    rive::gpu::RenderTarget* target_;
    int w_, h_;
    uint32_t clear_ = 0;
    bool kept_ = false;
    std::unique_ptr<rive::RiveRenderer> screen_, inner_;
    rive::gpu::RenderCanvas* canvas_ = nullptr;
};

struct Reader {
    std::unique_ptr<rive::cmd::DeferredSession> session;                                 // avant le fichier : détruite après lui
    std::unique_ptr<rive::cmd::DeferredReplayer> replayer;
    rive::rcp<rive::File> file;
    std::unique_ptr<rive::ArtboardInstance> board;                                       // la partie en cours
    std::unique_ptr<rive::Scene> scene;
    rive::rcp<rive::ViewModelInstance> vmi;
    rive::rcp<rive::ViewModelInstanceRuntime> vm;
    bool settled = false, alone = false;                                                 // alone : une animation sans state machine, qui suit les réglages du ViewModel
    std::unique_ptr<surface::Target> target;
    int w = 0, h = 0;
    rive::Fit fit = rive::Fit::contain;                                                  // le cadre : comment l'artboard remplit l'image, et la taille de celle-ci à l'échelle 1
    float ax = 0, ay = 0, zoom = 1, fw = 0, fh = 0;                                      // fw à 0 : pas de cadre, l'artboard tient entier dans l'image
    bool bare = false;                                                                   // sans le fond de l'artboard
    std::vector<uint8_t> pixels;                                                         // RGBA, alpha non multiplié, ligne du haut d'abord
    std::string text;
    void drop() { scene.reset(); vm = nullptr; vmi = nullptr; board.reset(); settled = false; }
    ~Reader() { drop(); file = nullptr; replayer.reset(); session.reset(); target.reset(); }
};

std::string quoted(const std::string& s) {
    std::string o = "\"";
    for (unsigned char c : s) {
        if (c == '"' || c == '\\') { o += '\\'; o += (char)c; }
        else if (c < 32) { char b[8]; snprintf(b, sizeof b, "\\u%04x", c); o += b; }
        else o += (char)c;
    }
    return o + "\"";
}
std::string number(double v) { char b[40]; snprintf(b, sizeof b, "%.9g", v == v ? v : 0.0); return b; }

void prop(std::string& o, const std::string& path, const char* type, const std::string& value, const std::string& more = "") {
    if (o.back() != '[') o += ",";
    o += "{\"path\":" + quoted(path) + ",\"type\":\"" + type + "\",\"value\":" + value + more + "}";
}

// Les réglages du ViewModel, dans l'ordre du fichier, sous-modèles compris
void values(rive::ViewModelInstanceRuntime* vm, const std::string& prefix, int depth, std::string& o) {
    for (const auto& d : vm->properties()) {
        const std::string path = prefix + d.name;
        if (d.type == rive::DataType::number) { if (auto* p = vm->propertyNumber(d.name)) prop(o, path, "number", number(p->value())); }
        else if (d.type == rive::DataType::boolean) { if (auto* p = vm->propertyBoolean(d.name)) prop(o, path, "boolean", p->value() ? "true" : "false"); }
        else if (d.type == rive::DataType::color) { if (auto* p = vm->propertyColor(d.name)) prop(o, path, "color", std::to_string((uint32_t)p->value())); }
        else if (d.type == rive::DataType::string) { if (auto* p = vm->propertyString(d.name)) prop(o, path, "string", quoted(p->value())); }
        else if (d.type == rive::DataType::trigger) prop(o, path, "trigger", "0");
        else if (d.type == rive::DataType::enumType) {
            if (auto* p = vm->propertyEnum(d.name)) {
                std::string items = ",\"items\":[";
                for (const auto& v : p->values()) { if (items.back() != '[') items += ","; items += quoted(v); }
                prop(o, path, "enum", number(p->valueIndex()), items + "]");
            }
        }
        else if (d.type == rive::DataType::viewModel && depth < 3) { if (auto c = vm->propertyViewModel(d.name)) values(c.get(), path + "/", depth + 1, o); }
    }
}

// Ce que le cadre change à l'artboard lui-même : sa taille quand il se remet en page, son fond quand on n'en veut pas
void dress(Reader& r) {
    if (r.fw > 0 && r.fit == rive::Fit::layout) { r.board->width(r.fw / r.zoom); r.board->height(r.fh / r.zoom); }
    if (r.bare) for (auto* c : r.board->children()) if (c->is<rive::ShapePaint>()) c->as<rive::ShapePaint>()->isVisible(false);
}

// De l'artboard au cadre, à l'échelle 1
rive::Mat2D placed(const Reader& r) {
    return rive::computeAlignment(r.fit == rive::Fit::layout ? rive::Fit::fill : r.fit, rive::Alignment(r.ax, r.ay), rive::AABB(0, 0, r.fw, r.fh), r.board->bounds());
}

// kind : 0 = ce que le fichier joue par défaut, 1 = l'animation n, 2 = la state machine n. instance : celle du ViewModel, loop : 0 une fois,
// 1 en boucle, 2 aller-retour ; -1 : comme le fichier. instance -2 : celle du fichier aussi, et une animation seule suit ses réglages (avant la version 2,
// elle les ignorait ; -1 garde l'image des anciens projets)
bool begin(Reader& r, int board, int kind, int n, int instance, int loop) {
    r.drop();
    if (board < 0 || board >= (int)r.file->artboardCount()) return fail("no such artboard");
    r.board = r.file->artboardAt((size_t)board);
    if (!r.board) return fail("the artboard cannot be played");
    dress(r);
    if (kind == 1) {
        if (n >= 0 && n < (int)r.board->animationCount()) {
            auto a = r.board->animationAt((size_t)n);
            if (a && loop >= 0) a->loopValue(loop);
            r.scene = std::move(a);
        }
    }
    else if (kind == 2) { if (n >= 0 && n < (int)r.board->stateMachineCount()) r.scene = r.board->stateMachineAt((size_t)n); }
    else r.scene = r.board->defaultScene();
    if (!r.scene) return fail("nothing to play");
    if (instance >= 0) {
        auto* m = r.file->defaultArtboardViewModel(r.board.get());
        if (m && instance < (int)m->instanceCount()) if (auto i = m->createInstanceFromIndex((size_t)instance)) r.vmi = i->instance();
    }
    if (!r.vmi) r.vmi = r.file->createDefaultViewModelInstance(r.board.get());
    if (r.vmi) {
        r.alone = instance != -1 && (kind == 1 || (kind == 0 && !r.board->stateMachineCount()));       // pas de state machine : c'est l'artboard qui les écoute
        if (r.alone) r.board->bindViewModelInstance(r.vmi);
        else r.scene->bindViewModelInstance(r.vmi);
        r.vm = rive::make_rcp<rive::ViewModelInstanceRuntime>(r.vmi);
    }
    return true;
}

void step(Reader& r, double seconds) {
    if (r.alone) r.board->updateDataBinds(false);
    r.scene->advanceAndApply((float)seconds);
}

bool sized(Reader& r, int w, int h) {
    if (r.target && r.w == w && r.h == h) return true;
    r.target.reset();
    r.target = surface::make(w, h);
    if (!r.target) return fail("no GPU memory for this size");
    r.w = w; r.h = h;
    r.pixels.resize((size_t)w * h * 4);
    return true;
}

bool draw(Reader& r, int w, int h) {
    if (!sized(r, w, h)) return false;
    if (!r.settled) { step(r, 0); r.settled = true; }                                    // les valeurs changées arrivent au dessin
    Sink sink(r.target->target(), w, h);
    r.session->oreContext().setTarget(rive::ore::Context::TargetDesc::color8((uint32_t)w, (uint32_t)h, false));
    r.session->recordOreReplayMarker();
    {
        auto rr = r.session->makeScreenRenderer();
        rr->save();
        if (r.fw > 0) {
            rr->transform(rive::Mat2D(w / r.fw, 0, 0, h / r.fh, 0, 0));
            rr->transform(placed(r));
        }
        else rr->align(rive::Fit::contain, rive::Alignment::center, rive::AABB(0, 0, (float)w, (float)h), r.board->bounds());
        r.board->drawInternal(rr.get());
        rr->restore();
    }
    r.replayer->replayFrame(*r.session, sink);
    r.session->resetFrame();
    if (!sink.open()) sink.beginScreenFrame(0);
    const uint8_t* s = r.target->read(++g_frame);
    if (!s) return fail("the image could not be read back");
    uint8_t* d = r.pixels.data();
    for (size_t i = 0, n = (size_t)w * h; i < n; ++i, s += 4, d += 4) {
        const unsigned a = s[3];
        if (a == 255) memcpy(d, s, 4);
        else if (!a) memset(d, 0, 4);
        else { for (int c = 0; c < 3; ++c) { const unsigned v = (s[c] * 255u + a / 2) / a; d[c] = (uint8_t)(v > 255 ? 255 : v); } d[3] = (uint8_t)a; }
    }
    return true;
}

// Un chemin vient de Python en UTF-8 : Windows le veut autrement
FILE* opened(const char* path, const char* how) {
#ifdef _WIN32
    wchar_t p[4096], m[8];
    if (!MultiByteToWideChar(CP_UTF8, 0, path, -1, p, 4096) || !MultiByteToWideChar(CP_UTF8, 0, how, -1, m, 8)) return nullptr;
    return _wfopen(p, m);
#else
    return fopen(path, how);
#endif
}

std::vector<uint8_t> bytes_of(const char* path) {
    std::vector<uint8_t> out;
    if (FILE* f = opened(path, "rb")) {
        uint8_t b[65536];
        for (size_t n; (n = fread(b, 1, sizeof b, f)) > 0;) out.insert(out.end(), b, b + n);
        fclose(f);
    }
    return out;
}

// La state machine réagit-elle à la souris ?
bool mouse(const rive::StateMachine* m) {
    using T = rive::ListenerType;
    const T all[] = {T::enter, T::exit, T::down, T::up, T::move, T::click, T::dragStart, T::drag};
    for (size_t i = 0; m && i < m->listenerCount(); ++i) if (auto* l = m->listener(i)) if (l->hasListeners(rive::Span<const T>(all, 8))) return true;
    return false;
}

bool save(const Reader& r, const char* path) {                                           // sans exceptions ni setjmp : l'écriture simplifiée de libpng
    FILE* f = opened(path, "wb");
    if (!f) return fail(std::string("cannot write ") + path);
    png_structp p = png_create_write_struct(PNG_LIBPNG_VER_STRING, nullptr, nullptr, nullptr);
    png_infop i = p ? png_create_info_struct(p) : nullptr;
    if (!i || setjmp(png_jmpbuf(p))) { png_destroy_write_struct(&p, &i); fclose(f); remove(path); return fail(std::string("cannot write ") + path); }
    png_init_io(p, f);
    png_set_compression_level(p, 1);                                                     // vite : ces images se recalculent
    png_set_filter(p, 0, PNG_FILTER_SUB);
    png_set_IHDR(p, i, (png_uint_32)r.w, (png_uint_32)r.h, 8, PNG_COLOR_TYPE_RGBA, PNG_INTERLACE_NONE, PNG_COMPRESSION_TYPE_DEFAULT, PNG_FILTER_TYPE_DEFAULT);
    png_write_info(p, i);
    for (int y = 0; y < r.h; ++y) png_write_row(p, (png_const_bytep)(r.pixels.data() + (size_t)y * r.w * 4));
    png_write_end(p, nullptr);
    png_destroy_write_struct(&p, &i);
    return fclose(f) == 0 || fail(std::string("cannot write ") + path);
}
}  // namespace

API int rvn_version() { return 2; }
API const char* rvn_error() { return g_error.c_str(); }

API void* rvn_open(const char* path) {
    {
        std::lock_guard<std::mutex> k(g_lock);
        if (!surface::start(g_error)) return nullptr;
    }
    Call call;
    const auto bytes = bytes_of(path);
    if (bytes.empty()) { fail(std::string("cannot read ") + path); return nullptr; }
    auto* ore = g_ctx->getOreContext();
    if (!ore) { fail("no GPU context for scripts"); return nullptr; }
    auto r = std::make_unique<Reader>();
    r->session = std::make_unique<rive::cmd::DeferredSession>(rive::ore::ReplayCaps::from(*ore));
    r->session->bindRenderContext(g_ctx);
    r->replayer = std::make_unique<rive::cmd::DeferredReplayer>();
    rive::ImportResult res = rive::ImportResult::success;
    r->file = rive::File::import(bytes, r->session.get(), &res, rive::make_rcp<rive::RelativeLocalAssetLoader>(std::string(path)));
    if (!r->file) { fail(std::string("not a readable .riv: ") + path); return nullptr; }
    return r.release();
}
API void rvn_close(void* h) { Call call; delete (Reader*)h; }

// Ce que contient le fichier : artboards, animations, state machines avec leurs entrées, instances et réglages du ViewModel (JSON)
API const char* rvn_describe(void* h) {
    Call call;
    Reader& r = *(Reader*)h;
    r.fw = 0; r.bare = false;
    std::string o = "[";
    for (size_t b = 0; b < r.file->artboardCount(); ++b) {
        if (!begin(r, (int)b, 0, 0, -1, -1) && !r.board) continue;
        if (o.back() != '[') o += ",";
        o += "{\"index\":" + std::to_string(b) + ",\"name\":" + quoted(r.file->artboardNameAt(b)) + ",\"w\":" + number(r.board->width()) + ",\"h\":" + number(r.board->height()) + ",\"animations\":[";
        for (size_t i = 0; i < r.board->animationCount(); ++i) {
            auto* a = r.board->animation(i);
            o += std::string(i ? "," : "") + "{\"name\":" + quoted(a->name()) + ",\"seconds\":" + number(a->durationSeconds()) + ",\"loop\":" + std::to_string(a->loopValue()) + "}";
        }
        o += "],\"machines\":[";
        for (size_t i = 0; i < r.board->stateMachineCount(); ++i) {
            o += std::string(i ? "," : "") + "{\"name\":" + quoted(r.board->stateMachineNameAt(i)) + ",\"mouse\":" + (mouse(r.board->stateMachine(i)) ? "true" : "false") + ",\"inputs\":[";
            if (auto m = r.board->stateMachineAt(i))
                for (size_t n = 0; n < m->inputCount(); ++n) {
                    auto* in = m->input(n);
                    if (in->inputCoreType() == rive::StateMachineBoolBase::typeKey) prop(o, in->name(), "boolean", ((rive::SMIBool*)in)->value() ? "true" : "false");
                    else if (in->inputCoreType() == rive::StateMachineNumberBase::typeKey) prop(o, in->name(), "number", number(((rive::SMINumber*)in)->value()));
                    else if (in->inputCoreType() == rive::StateMachineTriggerBase::typeKey) prop(o, in->name(), "trigger", "0");
                }
            o += "]}";
        }
        o += "],\"instances\":[";
        if (auto* m = r.file->defaultArtboardViewModel(r.board.get()))
            for (const auto& n : m->instanceNames()) o += std::string(o.back() == '[' ? "" : ",") + quoted(n);
        o += "],\"default\":" + quoted(r.scene ? r.scene->name() : "") + ",\"values\":[";
        if (r.vm) values(r.vm.get(), "", 0, o);
        o += "]}";
    }
    r.drop();
    r.text = o + "]";
    return r.text.c_str();
}

// Le cadre de ce qui sera joué ensuite. w, h : la taille de l'image à l'échelle 1 (0 : l'artboard tient entier dans l'image) ; fit : 0 étirer,
// 1 contenir, 2 couvrir, 5 taille réelle, 7 remettre en page ; ax, ay : de -1 à 1 ; zoom : celui de la mise en page ; bare : sans le fond de l'artboard
API int rvn_frame(void* h, double w, double hh, int fit, double ax, double ay, double zoom, int bare) {
    Call call;
    Reader& r = *(Reader*)h;
    if (fit < 0 || fit > (int)rive::Fit::layout || w < 0 || hh < 0 || zoom <= 0) return fail("bad frame");
    r.fw = hh > 0 ? (float)w : 0; r.fh = (float)hh; r.fit = (rive::Fit)fit;
    r.ax = (float)ax; r.ay = (float)ay; r.zoom = (float)zoom; r.bare = bare != 0;
    return 1;
}

API int rvn_play(void* h, int board, int kind, int n, int instance, int loop) { Call call; return begin(*(Reader*)h, board, kind, n, instance, loop); }
API int rvn_begin(void* h, int board, int kind, int n) { return rvn_play(h, board, kind, n, -1, -1); }

// Les réglages du ViewModel tels qu'ils sont maintenant (JSON) : leurs valeurs de départ dépendent de l'instance
API const char* rvn_values(void* h) {
    Call call;
    Reader& r = *(Reader*)h;
    r.text = "[";
    if (r.vm) values(r.vm.get(), "", 0, r.text);
    r.text += "]";
    return r.text.c_str();
}

// where : 0 = une entrée de la state machine, 1 = un réglage du ViewModel. Une valeur de trigger non nulle le déclenche une fois
API int rvn_set(void* h, int where, const char* name, const char* type, double v, const char* text) {
    Call call;
    Reader& r = *(Reader*)h;
    const std::string n(name), t(type);
    r.settled = false;
    if (where == 0 && r.scene) {
        if (t == "number") { if (auto* p = r.scene->getNumber(n)) return p->value((float)v), 1; }
        else if (t == "boolean") { if (auto* p = r.scene->getBool(n)) return p->value(v != 0), 1; }
        else if (t == "trigger") { if (auto* p = r.scene->getTrigger(n)) { if (v != 0) p->fire(); return 1; } }
    } else if (r.vm) {
        if (t == "number") { if (auto* p = r.vm->propertyNumber(n)) return p->value((float)v), 1; }
        else if (t == "boolean") { if (auto* p = r.vm->propertyBoolean(n)) return p->value(v != 0), 1; }
        else if (t == "color") { if (auto* p = r.vm->propertyColor(n)) return p->value((int)(uint32_t)v), 1; }
        else if (t == "enum") { if (auto* p = r.vm->propertyEnum(n)) return p->valueIndex((uint32_t)v), 1; }
        else if (t == "string") { if (auto* p = r.vm->propertyString(n)) return p->value(std::string(text ? text : "")), 1; }
        else if (t == "trigger") { if (auto* p = r.vm->propertyTrigger(n)) { if (v != 0) p->trigger(); return 1; } }
    }
    return fail("no such setting: " + n);
}

// La souris, en points du cadre : 0 = elle bouge, 1 = le bouton s'enfonce, 2 = il se relève, 3 = elle sort
API int rvn_pointer(void* h, int what, double x, double y) {
    Call call;
    Reader& r = *(Reader*)h;
    if (!r.scene) return fail("nothing is playing");
    if (!r.settled) { step(r, 0); r.settled = true; }                                    // une zone sensible se cherche là où elle est vraiment
    const rive::Vec2D p = (r.fw > 0 ? placed(r).invertOrIdentity() : rive::Mat2D()) * rive::Vec2D((float)x, (float)y);
    if (what == 0) r.scene->pointerMove(p);
    else if (what == 1) r.scene->pointerDown(p);
    else if (what == 2) r.scene->pointerUp(p);
    else r.scene->pointerExit(p);
    r.settled = false;
    return 1;
}

API int rvn_advance(void* h, double seconds) {
    Call call;
    Reader& r = *(Reader*)h;
    if (!r.scene) return fail("nothing is playing");
    for (double left = seconds; left > 1e-9; left -= kStep) step(r, left > kStep ? kStep : left);
    if (seconds > 1e-9) r.settled = true;
    return 1;
}

// Dessine l'image courante ; path = où l'écrire en PNG (nullptr : ne pas l'écrire), out = où copier les pixels (nullptr : pas de copie)
API int rvn_draw(void* h, int w, int hh, const char* path, uint8_t* out) {
    Call call;
    Reader& r = *(Reader*)h;
    if (!r.scene) return fail("nothing is playing");
    if (w < 1 || hh < 1 || w > 16384 || hh > 16384) return fail("bad size");
    if (!draw(r, w, hh)) return 0;
    if (out) memcpy(out, r.pixels.data(), r.pixels.size());
    return !path || save(r, path);
}
