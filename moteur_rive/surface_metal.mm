// La carte graphique du lecteur sur Mac : Metal
#import <Metal/Metal.h>
#include "surface.hpp"
#include "rive/renderer/metal/render_context_metal_impl.h"

extern "C" void* objc_autoreleasePoolPush(void);
extern "C" void objc_autoreleasePoolPop(void*);

namespace surface {
namespace {
id<MTLDevice> g_device = nil;
id<MTLCommandQueue> g_queue = nil;
std::unique_ptr<rive::gpu::RenderContext> g_context;

rive::gpu::RenderContextMetalImpl* impl() { return g_context->static_impl_cast<rive::gpu::RenderContextMetalImpl>(); }

void flush(rive::gpu::RenderTarget* rt, uint64_t frame, id<MTLCommandBuffer> cb) {
    rive::gpu::RenderContext::FlushResources fr;
    fr.renderTarget = rt;
    fr.externalCommandBuffer = (__bridge void*)cb;
    fr.currentFrameNumber = frame;
    fr.safeFrameNumber = frame > 2 ? frame - 2 : 0;
    g_context->flush(fr);
}

struct Metal : Target {
    id<MTLTexture> texture = nil;
    id<MTLBuffer> back = nil;
    rive::rcp<rive::gpu::RenderTargetMetal> rt;
    int w = 0, h = 0;
    rive::gpu::RenderTarget* target() override { return rt.get(); }
    const uint8_t* read(uint64_t frame) override {
        id<MTLCommandBuffer> cb = [g_queue commandBuffer];
        flush(rt.get(), frame, cb);
        id<MTLBlitCommandEncoder> blit = [cb blitCommandEncoder];
        [blit copyFromTexture:texture sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:MTLSizeMake(w, h, 1)
                     toBuffer:back destinationOffset:0 destinationBytesPerRow:(NSUInteger)w * 4 destinationBytesPerImage:(NSUInteger)w * h * 4];
        [blit endEncoding];
        [cb commit];
        [cb waitUntilCompleted];
        return cb.status == MTLCommandBufferStatusCompleted ? (const uint8_t*)back.contents : nullptr;
    }
};
}  // namespace

rive::gpu::RenderContext* context() { return g_context.get(); }

bool start(std::string& error) {
    if (g_context) return true;
    g_device = MTLCreateSystemDefaultDevice();
    if (!g_device) { error = "no Metal device"; return false; }
    g_queue = [g_device newCommandQueue];
    rive::gpu::RenderContextMetalImpl::ContextOptions o;
    o.shaderCompilationMode = rive::gpu::ShaderCompilationMode::alwaysSynchronous;       // jamais d'image à moitié prête
    g_context = rive::gpu::RenderContextMetalImpl::MakeContext(g_device, o);
    if (!g_context) { error = "the Rive renderer could not start"; return false; }
    impl()->setCommandQueue(g_queue);
    return true;
}

void submit(rive::gpu::RenderTarget* rt, uint64_t frame) {
    id<MTLCommandBuffer> cb = [g_queue commandBuffer];
    flush(rt, frame, cb);
    [cb commit];
}

std::unique_ptr<Target> make(int w, int h) {
    auto t = std::make_unique<Metal>();
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:w height:h mipmapped:NO];
    d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
    d.storageMode = MTLStorageModePrivate;
    t->texture = [g_device newTextureWithDescriptor:d];
    t->back = [g_device newBufferWithLength:(NSUInteger)w * h * 4 options:MTLResourceStorageModeShared];
    if (!t->texture || !t->back) return nullptr;
    t->rt = impl()->makeRenderTarget(MTLPixelFormatRGBA8Unorm, w, h);
    t->rt->setTargetTexture(t->texture);
    t->w = w; t->h = h;
    return t;
}

Scope::Scope() { kept_[0] = objc_autoreleasePoolPush(); }
Scope::~Scope() { objc_autoreleasePoolPop(kept_[0]); }
}  // namespace surface
