// Le lecteur de .riv de Nemo Kit : le moteur officiel de Rive (rive-runtime, licence MIT) derrière quelques fonctions C
// que Python appelle par ctypes. Un lecteur = un fichier ouvert ; une partie = un artboard qui joue une animation ou une
// state machine, toujours vers l'avant. Rendu par le Rive Renderer sur Metal, dans une texture à part de celles de Blender.
// Toutes les fonctions rendent 0 (ou nullptr) en cas d'échec, et rvn_error() dit pourquoi. Un seul fil à la fois : verrou.
#import <Metal/Metal.h>
#include "rive/animation/linear_animation.hpp"
#include "rive/animation/linear_animation_instance.hpp"
#include "rive/animation/state_machine_bool.hpp"
#include "rive/animation/state_machine_input_instance.hpp"
#include "rive/animation/state_machine_instance.hpp"
#include "rive/animation/state_machine_number.hpp"
#include "rive/animation/state_machine_trigger.hpp"
#include "rive/artboard.hpp"
#include "rive/file.hpp"
#include "rive/relative_local_asset_loader.hpp"
#include "rive/renderer/cmd/deferred_replayer.hpp"
#include "rive/renderer/cmd/deferred_session.hpp"
#include "rive/renderer/metal/render_context_metal_impl.h"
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
#include "rive_png_renames.h"
#include "png.h"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#define API extern "C" __attribute__((visibility("default")))

namespace {
std::mutex g_lock;
std::string g_error;
id<MTLDevice> g_device = nil;
id<MTLCommandQueue> g_queue = nil;
std::unique_ptr<rive::gpu::RenderContext> g_ctx;
uint64_t g_frame = 0;
const double kStep = 1.0 / 60.0;                        // le pas du lecteur de Rive : scripts et state machines voient les mêmes avances

bool fail(const std::string& s) { g_error = s; return false; }

bool gpu() {
    if (g_ctx) return true;
    g_device = MTLCreateSystemDefaultDevice();
    if (!g_device) return fail("no Metal device");
    g_queue = [g_device newCommandQueue];
    rive::gpu::RenderContextMetalImpl::ContextOptions o;
    o.shaderCompilationMode = rive::gpu::ShaderCompilationMode::alwaysSynchronous;       // jamais d'image à moitié prête
    g_ctx = rive::gpu::RenderContextMetalImpl::MakeContext(g_device, o);
    if (!g_ctx) return fail("the Rive renderer could not start");
    g_ctx->static_impl_cast<rive::gpu::RenderContextMetalImpl>()->setCommandQueue(g_queue);
    return true;
}

void submit(rive::gpu::RenderTarget* rt, id<MTLCommandBuffer> cb) {
    rive::gpu::RenderContext::FlushResources fr;
    fr.renderTarget = rt;
    fr.externalCommandBuffer = (__bridge void*)cb;
    fr.currentFrameNumber = ++g_frame;
    fr.safeFrameNumber = g_frame > 2 ? g_frame - 2 : 0;
    g_ctx->flush(fr);
}

// Rejoue une image enregistrée : d'abord les canevas des scripts, puis leurs passes GPU, puis l'écran
class Sink : public rive::cmd::DeferredFrameSink {
public:
    Sink(rive::gpu::RenderTarget* t, int w, int h) : target_(t), w_(w), h_(h) {}
    rive::Factory* factory() override { return g_ctx.get(); }
    rive::gpu::RenderContext* renderContext() override { return g_ctx.get(); }
    rive::Renderer* beginScreenFrame(uint64_t) override {
        begin(w_, h_, kept_ ? rive::gpu::LoadAction::preserveRenderTarget : rive::gpu::LoadAction::clear, 0);
        screen_ = std::make_unique<rive::RiveRenderer>(g_ctx.get());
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
        inner_ = std::make_unique<rive::RiveRenderer>(g_ctx.get());
        return inner_.get();
    }
    void endCanvasContent() override {
        if (!canvas_) return;
        id<MTLCommandBuffer> cb = [g_queue commandBuffer];
        submit(canvas_->renderTarget(), cb);
        [cb commit];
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
    bool settled = false;
    id<MTLTexture> texture = nil;
    id<MTLBuffer> back = nil;
    rive::rcp<rive::gpu::RenderTargetMetal> target;
    int w = 0, h = 0;
    std::vector<uint8_t> pixels;                                                         // RGBA, alpha non multiplié, ligne du haut d'abord
    std::string text;
    void drop() { scene.reset(); vm = nullptr; vmi = nullptr; board.reset(); settled = false; }
    ~Reader() { drop(); file = nullptr; replayer.reset(); session.reset(); }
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
        else if (d.type == rive::DataType::color) { if (auto* p = vm->propertyColor(d.name)) prop(o, path, "color", number((double)(uint32_t)p->value())); }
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

// kind : 0 = ce que le fichier joue par défaut, 1 = l'animation n, 2 = la state machine n
bool begin(Reader& r, int board, int kind, int n) {
    r.drop();
    if (board < 0 || board >= (int)r.file->artboardCount()) return fail("no such artboard");
    r.board = r.file->artboardAt((size_t)board);
    if (!r.board) return fail("the artboard cannot be played");
    if (kind == 1) { if (n >= 0 && n < (int)r.board->animationCount()) r.scene = r.board->animationAt((size_t)n); }
    else if (kind == 2) { if (n >= 0 && n < (int)r.board->stateMachineCount()) r.scene = r.board->stateMachineAt((size_t)n); }
    else r.scene = r.board->defaultScene();
    if (!r.scene) return fail("nothing to play");
    r.vmi = r.file->createDefaultViewModelInstance(r.board.get());
    if (r.vmi) {
        r.scene->bindViewModelInstance(r.vmi);
        r.vm = rive::make_rcp<rive::ViewModelInstanceRuntime>(r.vmi);
    }
    return true;
}

bool surface(Reader& r, int w, int h) {
    if (r.texture && r.w == w && r.h == h) return true;
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:w height:h mipmapped:NO];
    d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
    d.storageMode = MTLStorageModePrivate;
    r.texture = [g_device newTextureWithDescriptor:d];
    r.back = [g_device newBufferWithLength:(NSUInteger)w * h * 4 options:MTLResourceStorageModeShared];
    if (!r.texture || !r.back) return fail("no GPU memory for this size");
    r.target = g_ctx->static_impl_cast<rive::gpu::RenderContextMetalImpl>()->makeRenderTarget(MTLPixelFormatRGBA8Unorm, w, h);
    r.target->setTargetTexture(r.texture);
    r.w = w; r.h = h;
    r.pixels.resize((size_t)w * h * 4);
    return true;
}

bool draw(Reader& r, int w, int h) {
    if (!surface(r, w, h)) return false;
    if (!r.settled) { r.scene->advanceAndApply(0); r.settled = true; }                   // les valeurs changées arrivent au dessin
    Sink sink(r.target.get(), w, h);
    r.session->oreContext().setTarget(rive::ore::Context::TargetDesc::color8((uint32_t)w, (uint32_t)h, false));
    r.session->recordOreReplayMarker();
    {
        auto rr = r.session->makeScreenRenderer();
        rr->save();
        rr->align(rive::Fit::contain, rive::Alignment::center, rive::AABB(0, 0, (float)w, (float)h), r.board->bounds());
        r.board->drawInternal(rr.get());
        rr->restore();
    }
    r.replayer->replayFrame(*r.session, sink);
    r.session->resetFrame();
    if (!sink.open()) sink.beginScreenFrame(0);
    id<MTLCommandBuffer> cb = [g_queue commandBuffer];
    submit(r.target.get(), cb);
    id<MTLBlitCommandEncoder> blit = [cb blitCommandEncoder];
    [blit copyFromTexture:r.texture sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:MTLSizeMake(w, h, 1)
                 toBuffer:r.back destinationOffset:0 destinationBytesPerRow:(NSUInteger)w * 4 destinationBytesPerImage:(NSUInteger)w * h * 4];
    [blit endEncoding];
    [cb commit];
    [cb waitUntilCompleted];
    if (cb.status != MTLCommandBufferStatusCompleted) return fail("the image could not be read back");
    const uint8_t* s = (const uint8_t*)r.back.contents;
    uint8_t* d = r.pixels.data();
    for (size_t i = 0, n = (size_t)w * h; i < n; ++i, s += 4, d += 4) {
        const unsigned a = s[3];
        if (a == 255) memcpy(d, s, 4);
        else if (!a) memset(d, 0, 4);
        else { for (int c = 0; c < 3; ++c) { const unsigned v = (s[c] * 255u + a / 2) / a; d[c] = (uint8_t)(v > 255 ? 255 : v); } d[3] = (uint8_t)a; }
    }
    return true;
}

bool save(const Reader& r, const char* path) {                                           // sans exceptions ni setjmp : l'écriture simplifiée de libpng
    FILE* f = fopen(path, "wb");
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

API int rvn_version() { return 1; }
API const char* rvn_error() { return g_error.c_str(); }

API void* rvn_open(const char* path) {
    std::lock_guard<std::mutex> k(g_lock);
    @autoreleasepool {
        if (!gpu()) return nullptr;
        std::ifstream f(path, std::ios::binary);
        std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        if (bytes.empty()) { fail(std::string("cannot read ") + path); return nullptr; }
        auto* ore = g_ctx->getOreContext();
        if (!ore) { fail("no GPU context for scripts"); return nullptr; }
        auto r = std::make_unique<Reader>();
        r->session = std::make_unique<rive::cmd::DeferredSession>(rive::ore::ReplayCaps::from(*ore));
        r->session->bindRenderContext(g_ctx.get());
        r->replayer = std::make_unique<rive::cmd::DeferredReplayer>();
        rive::ImportResult res = rive::ImportResult::success;
        r->file = rive::File::import(bytes, r->session.get(), &res, rive::make_rcp<rive::RelativeLocalAssetLoader>(std::string(path)));
        if (!r->file) { fail(std::string("not a readable .riv: ") + path); return nullptr; }
        return r.release();
    }
}
API void rvn_close(void* h) { std::lock_guard<std::mutex> k(g_lock); @autoreleasepool { delete (Reader*)h; } }

// Ce que contient le fichier : artboards, animations, state machines avec leurs entrées, réglages du ViewModel (JSON)
API const char* rvn_describe(void* h) {
    std::lock_guard<std::mutex> k(g_lock);
    @autoreleasepool {
        Reader& r = *(Reader*)h;
        std::string o = "[";
        for (size_t b = 0; b < r.file->artboardCount(); ++b) {
            if (!begin(r, (int)b, 0, 0) && !r.board) continue;
            if (o.back() != '[') o += ",";
            o += "{\"index\":" + std::to_string(b) + ",\"name\":" + quoted(r.file->artboardNameAt(b)) + ",\"w\":" + number(r.board->width()) + ",\"h\":" + number(r.board->height()) + ",\"animations\":[";
            for (size_t i = 0; i < r.board->animationCount(); ++i) {
                auto* a = r.board->animation(i);
                o += std::string(i ? "," : "") + "{\"name\":" + quoted(a->name()) + ",\"seconds\":" + number(a->durationSeconds()) + "}";
            }
            o += "],\"machines\":[";
            for (size_t i = 0; i < r.board->stateMachineCount(); ++i) {
                o += std::string(i ? "," : "") + "{\"name\":" + quoted(r.board->stateMachineNameAt(i)) + ",\"inputs\":[";
                if (auto m = r.board->stateMachineAt(i))
                    for (size_t n = 0; n < m->inputCount(); ++n) {
                        auto* in = m->input(n);
                        if (in->inputCoreType() == rive::StateMachineBoolBase::typeKey) prop(o, in->name(), "boolean", ((rive::SMIBool*)in)->value() ? "true" : "false");
                        else if (in->inputCoreType() == rive::StateMachineNumberBase::typeKey) prop(o, in->name(), "number", number(((rive::SMINumber*)in)->value()));
                        else if (in->inputCoreType() == rive::StateMachineTriggerBase::typeKey) prop(o, in->name(), "trigger", "0");
                    }
                o += "]}";
            }
            o += "],\"default\":" + quoted(r.scene ? r.scene->name() : "") + ",\"values\":[";
            if (r.vm) values(r.vm.get(), "", 0, o);
            o += "]}";
        }
        r.drop();
        r.text = o + "]";
        return r.text.c_str();
    }
}

API int rvn_begin(void* h, int board, int kind, int n) { std::lock_guard<std::mutex> k(g_lock); @autoreleasepool { return begin(*(Reader*)h, board, kind, n); } }

// where : 0 = une entrée de la state machine, 1 = un réglage du ViewModel. Une valeur de trigger non nulle le déclenche une fois
API int rvn_set(void* h, int where, const char* name, const char* type, double v, const char* text) {
    std::lock_guard<std::mutex> k(g_lock);
    @autoreleasepool {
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
}

API int rvn_advance(void* h, double seconds) {
    std::lock_guard<std::mutex> k(g_lock);
    @autoreleasepool {
        Reader& r = *(Reader*)h;
        if (!r.scene) return fail("nothing is playing");
        for (double left = seconds; left > 1e-9; left -= kStep) r.scene->advanceAndApply((float)(left > kStep ? kStep : left));
        if (seconds > 1e-9) r.settled = true;
        return 1;
    }
}

// Dessine l'image courante ; path = où l'écrire en PNG (nullptr : ne pas l'écrire), out = où copier les pixels (nullptr : pas de copie)
API int rvn_draw(void* h, int w, int hh, const char* path, uint8_t* out) {
    std::lock_guard<std::mutex> k(g_lock);
    @autoreleasepool {
        Reader& r = *(Reader*)h;
        if (!r.scene) return fail("nothing is playing");
        if (w < 1 || hh < 1 || w > 16384 || hh > 16384) return fail("bad size");
        if (!draw(r, w, hh)) return 0;
        if (out) memcpy(out, r.pixels.data(), r.pixels.size());
        return !path || save(r, path);
    }
}
