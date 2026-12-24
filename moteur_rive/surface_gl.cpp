// La carte graphique du lecteur sur Linux (EGL) et Windows (WGL) : OpenGL, sans fenêtre visible. Les bibliothèques du système
// s'ouvrent à la main : sur une machine qui n'en a pas, le lecteur le dit au lieu d'empêcher Blender de le charger.
#include "surface.hpp"
#include "rive/renderer/gl/gles3.hpp"
#include "rive/renderer/gl/render_context_gl_impl.hpp"
#include "rive/renderer/gl/render_target_gl.hpp"
#include <cstring>
#include <vector>
#ifdef _WIN32
#define NOMINMAX
#include <windows.h>
#include <condition_variable>
#include <mutex>
#include <thread>
#else
#include "glad/egl.h"
#include <dlfcn.h>
#endif

namespace surface {
namespace {
std::unique_ptr<rive::gpu::RenderContext> g_context;
bool g_made = false;                                    // le contexte OpenGL existe
rive::gpu::RenderContextGLImpl* impl() { return g_context->static_impl_cast<rive::gpu::RenderContextGLImpl>(); }

#ifdef _WIN32
#define GET(name) decltype(&::name) p_##name = nullptr
HMODULE g_gl = nullptr;
GET(wglCreateContext); GET(wglMakeCurrent); GET(wglDeleteContext); GET(wglGetProcAddress); GET(wglGetCurrentContext); GET(wglGetCurrentDC);
HWND g_window = nullptr;
HDC g_dc = nullptr;
HGLRC g_rc = nullptr;

GLADapiproc proc(const char* n) {
    auto f = (void*)p_wglGetProcAddress(n);
    if (f == nullptr || f == (void*)1 || f == (void*)2 || f == (void*)3 || f == (void*)-1) f = (void*)GetProcAddress(g_gl, n);
    return (GLADapiproc)f;
}
bool build(std::string& error) {
    g_gl = LoadLibraryA("opengl32.dll");
    if (!g_gl) { error = "no OpenGL on this machine"; return false; }
#define FIND(name) p_##name = (decltype(p_##name))(void*)GetProcAddress(g_gl, #name)
    FIND(wglCreateContext); FIND(wglMakeCurrent); FIND(wglDeleteContext); FIND(wglGetProcAddress); FIND(wglGetCurrentContext); FIND(wglGetCurrentDC);
    WNDCLASSA c{};
    c.style = CS_OWNDC;
    c.lpfnWndProc = DefWindowProcA;
    c.hInstance = GetModuleHandleA(nullptr);
    c.lpszClassName = "NemoKitRive";
    RegisterClassA(&c);
    g_window = CreateWindowExA(0, c.lpszClassName, "", WS_POPUP, 0, 0, 8, 8, nullptr, nullptr, c.hInstance, nullptr);      // jamais montrée
    g_dc = g_window ? GetDC(g_window) : nullptr;
    PIXELFORMATDESCRIPTOR d{};
    d.nSize = sizeof d; d.nVersion = 1; d.dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER; d.iPixelType = PFD_TYPE_RGBA; d.cColorBits = 32;
    const int f = g_dc ? ChoosePixelFormat(g_dc, &d) : 0;
    if (!f || !SetPixelFormat(g_dc, f, &d)) { error = "OpenGL could not start"; return false; }
    HGLRC first = p_wglCreateContext(g_dc);
    if (!first || !p_wglMakeCurrent(g_dc, first)) { error = "OpenGL could not start"; return false; }
    using Make = HGLRC(WINAPI*)(HDC, HGLRC, const int*);
    auto make = (Make)(void*)p_wglGetProcAddress("wglCreateContextAttribsARB");
    const int core[] = {0x2091, 4, 0x2092, 2, 0x9126, 1, 0};                             // version 4.2 au moins, profil « core »
    g_rc = make ? make(g_dc, nullptr, core) : nullptr;
    p_wglMakeCurrent(nullptr, nullptr);
    p_wglDeleteContext(first);
    if (!g_rc) { error = "this graphics card has no OpenGL 4.2"; return false; }
    return true;
}

// Une fenêtre disparaît avec le fil qui l'a créée : celle-ci a le sien, qui attend jusqu'à la fin du programme
bool open(std::string& error) {
    std::mutex m;
    std::condition_variable c;
    int state = 0;
    std::thread([&] {
        const bool good = build(error);
        {
            std::lock_guard<std::mutex> k(m);
            state = good ? 1 : 2;
            c.notify_one();
        }
        MSG e;
        while (good && GetMessageA(&e, nullptr, 0, 0) > 0) DispatchMessageA(&e);
    }).detach();
    std::unique_lock<std::mutex> k(m);
    c.wait(k, [&] { return state != 0; });
    return state == 1;
}
#else
using Devices = EGLBoolean (*)(EGLint, EGLDeviceEXT*, EGLint*);                          // deux extensions que glad ne décrit pas
using Platform = EGLDisplay (*)(EGLenum, void*, const EGLint*);
const EGLenum kDevice = 0x313F, kSurfaceless = 0x31DD;                                    // EGL_PLATFORM_DEVICE_EXT, EGL_PLATFORM_SURFACELESS_MESA
void *g_egl = nullptr;
EGLDisplay g_display = EGL_NO_DISPLAY;
EGLContext g_rc = EGL_NO_CONTEXT;
PFNEGLGETPROCADDRESSPROC p_get = nullptr;
PFNEGLMAKECURRENTPROC p_current = nullptr;
PFNEGLGETCURRENTCONTEXTPROC p_context = nullptr;
PFNEGLGETCURRENTDISPLAYPROC p_display = nullptr;
PFNEGLGETCURRENTSURFACEPROC p_surface = nullptr;
PFNEGLBINDAPIPROC p_api = nullptr;
PFNEGLQUERYAPIPROC p_asked = nullptr;

GLADapiproc proc(const char* n) { return (GLADapiproc)p_get(n); }
template <class F> bool find(F& f, const char* n) { f = (F)dlsym(g_egl, n); return f != nullptr; }

bool open(std::string& error) {
    g_egl = dlopen("libEGL.so.1", RTLD_LAZY | RTLD_LOCAL);
    PFNEGLINITIALIZEPROC init;
    PFNEGLCHOOSECONFIGPROC choose;
    PFNEGLCREATECONTEXTPROC create;
    PFNEGLGETDISPLAYPROC display;
    if (!g_egl || !find(p_get, "eglGetProcAddress") || !find(p_current, "eglMakeCurrent") || !find(p_context, "eglGetCurrentContext") || !find(p_display, "eglGetCurrentDisplay")
        || !find(p_surface, "eglGetCurrentSurface") || !find(p_api, "eglBindAPI") || !find(p_asked, "eglQueryAPI") || !find(init, "eglInitialize") || !find(choose, "eglChooseConfig")
        || !find(create, "eglCreateContext") || !find(display, "eglGetDisplay")) { error = "no EGL on this machine"; return false; }
    std::vector<EGLDisplay> all;                                                         // une carte d'abord, sans passer par l'écran ; puis Mesa sans écran ; puis l'écran
    auto devices = (Devices)p_get("eglQueryDevicesEXT");
    auto platform = (Platform)p_get("eglGetPlatformDisplayEXT");
    if (devices && platform) {
        EGLDeviceEXT D[16];
        EGLint n = 0;
        if (devices(16, D, &n)) for (EGLint i = 0; i < n; ++i) all.push_back(platform(kDevice, D[i], nullptr));
    }
    if (platform) all.push_back(platform(kSurfaceless, nullptr, nullptr));
    all.push_back(display(EGL_DEFAULT_DISPLAY));
    for (EGLDisplay d : all) {
        EGLint a, b, n = 0;
        if (d == EGL_NO_DISPLAY || !init(d, &a, &b)) continue;
        const EGLint want[] = {EGL_SURFACE_TYPE, 0, EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT, EGL_NONE};
        EGLConfig c = nullptr;
        if (!p_api(EGL_OPENGL_API) || !choose(d, want, &c, 1, &n) || !n) continue;
        const EGLint core[] = {EGL_CONTEXT_MAJOR_VERSION, 4, EGL_CONTEXT_MINOR_VERSION, 2, EGL_CONTEXT_OPENGL_PROFILE_MASK, EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT, EGL_NONE};
        EGLContext x = create(d, c, EGL_NO_CONTEXT, core);
        if (x == EGL_NO_CONTEXT) continue;
        const EGLContext was = p_context();
        const EGLDisplay there = p_display();
        const EGLSurface drawn = p_surface(EGL_DRAW);
        if (!p_current(d, EGL_NO_SURFACE, EGL_NO_SURFACE, x)) continue;
        g_display = d; g_rc = x;
        p_current(was ? there : d, drawn, drawn, was);                                   // celui de Blender revient tout de suite
        return true;
    }
    error = "this machine has no OpenGL 4.2";
    return false;
}
#endif

void flush(rive::gpu::RenderTarget* rt, uint64_t frame) {
    rive::gpu::RenderContext::FlushResources fr;
    fr.renderTarget = rt;
    fr.currentFrameNumber = frame;
    fr.safeFrameNumber = frame > 2 ? frame - 2 : 0;
    g_context->flush(fr);
}

struct Texture : Target {
    GLuint texture = 0, frame_buffer = 0;
    rive::rcp<rive::gpu::TextureRenderTargetGL> rt;
    int w = 0, h = 0;
    std::vector<uint8_t> rows, pixels;
    ~Texture() override {
        rt = nullptr;
        glDeleteFramebuffers(1, &frame_buffer);
        glDeleteTextures(1, &texture);
        impl()->invalidateGLState();
    }
    rive::gpu::RenderTarget* target() override { return rt.get(); }
    const uint8_t* read(uint64_t frame) override {
        flush(rt.get(), frame);
        impl()->unbindGLInternalResources();
        glBindFramebuffer(GL_FRAMEBUFFER, frame_buffer);
        glBindBuffer(GL_PIXEL_PACK_BUFFER, 0);
        glPixelStorei(GL_PACK_ALIGNMENT, 1);
        glPixelStorei(GL_PACK_ROW_LENGTH, 0);
        while (glGetError() != GL_NO_ERROR) {}
        glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, rows.data());
        const bool good = glGetError() == GL_NO_ERROR;
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        impl()->invalidateGLState();
        const size_t line = (size_t)w * 4;                                               // OpenGL rend la ligne du bas d'abord
        for (int y = 0; y < h; ++y) memcpy(pixels.data() + line * y, rows.data() + line * (h - 1 - y), line);
        return good ? pixels.data() : nullptr;
    }
};
}  // namespace

rive::gpu::RenderContext* context() { return g_context.get(); }

bool start(std::string& error) {
    if (g_context) return true;
    if (g_made || !open(error)) { if (error.empty()) error = "OpenGL could not start"; return false; }
    g_made = true;
    Scope scope;
    if (!gladLoadCustomLoader((GLADloadfunc)proc)) { error = "OpenGL functions are missing"; return false; }
    rive::gpu::RenderContextGLImpl::ContextOptions o;
    o.shaderCompilationMode = rive::gpu::ShaderCompilationMode::alwaysSynchronous;       // jamais d'image à moitié prête
    g_context = rive::gpu::RenderContextGLImpl::MakeContext(o);
    if (!g_context) { error = "the Rive renderer could not start on this graphics card"; return false; }
    return true;
}

void submit(rive::gpu::RenderTarget* rt, uint64_t frame) { flush(rt, frame); }

std::unique_ptr<Target> make(int w, int h) {
    auto t = std::make_unique<Texture>();
    t->w = w; t->h = h;
    while (glGetError() != GL_NO_ERROR) {}
    glGenTextures(1, &t->texture);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, t->texture);
    glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, w, h);
    glBindTexture(GL_TEXTURE_2D, 0);
    glGenFramebuffers(1, &t->frame_buffer);
    glBindFramebuffer(GL_FRAMEBUFFER, t->frame_buffer);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t->texture, 0);
    const bool good = glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE && glGetError() == GL_NO_ERROR;
    glBindFramebuffer(GL_FRAMEBUFFER, 0);
    impl()->invalidateGLState();
    if (!good) return nullptr;
    t->rt = rive::make_rcp<rive::gpu::TextureRenderTargetGL>((uint32_t)w, (uint32_t)h);
    t->rt->setTargetTexture(t->texture);
    t->rows.resize((size_t)w * h * 4);
    t->pixels.resize(t->rows.size());
    return t;
}

// Blender a peut-être son propre contexte sur ce fil : on le lui rend
#ifdef _WIN32
Scope::Scope() {
    if (!g_made) return;
    kept_[0] = (void*)p_wglGetCurrentDC();
    kept_[1] = (void*)p_wglGetCurrentContext();
    p_wglMakeCurrent(g_dc, g_rc);
}
Scope::~Scope() { if (g_made) p_wglMakeCurrent((HDC)kept_[0], (HGLRC)kept_[1]); }
#else
Scope::Scope() {
    if (!g_made) return;
    kept_[0] = (void*)p_context();
    kept_[1] = (void*)p_display();
    kept_[2] = (void*)p_surface(EGL_DRAW);
    p_api(EGL_OPENGL_API);
    p_current(g_display, EGL_NO_SURFACE, EGL_NO_SURFACE, g_rc);
}
Scope::~Scope() {
    if (!g_made) return;
    if (kept_[0]) p_current((EGLDisplay)kept_[1], (EGLSurface)kept_[2], (EGLSurface)kept_[2], (EGLContext)kept_[0]);
    else p_current(g_display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
}
#endif
}  // namespace surface
