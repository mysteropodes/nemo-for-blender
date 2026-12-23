/* Le moteur JavaScript de Nemo Kit hors du Mac : une petite porte vers QuickJS-ng, appelée par nemo_kit/js.py avec ctypes.
   Tout passe en UTF-8. Un moteur ne sert que depuis le fil qui l'a créé. */
#include <stdlib.h>
#include <string.h>
#include "quickjs/quickjs.h"

#ifdef _WIN32
#include <windows.h>
#define PILE (768 << 10)       /* le fil principal de Blender n'a que 2 Mo sous Windows */
#define API __declspec(dllexport)
static double now(void) { return GetTickCount64() / 1000.0; }
#else
#include <time.h>
#define PILE (1 << 20)
#define API __attribute__((visibility("default")))
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
#endif

typedef void (*Host)(const char *text, size_t n);

typedef struct {
    JSRuntime *rt;
    JSContext *cx;
    Host host;
    double limit, end;
    int depth, late;
    char *out, *stack, *reply;
    size_t out_n, reply_n;
} NJ;

static int tick(JSRuntime *rt, void *p) {
    NJ *e = p;
    if (e->end > 0 && now() > e->end)
        e->late = 1;
    return e->late;
}

/* __host0(texte) : la réponse est déposée par nj_reply pendant l'appel. Le temps passé dans Python ne compte pas dans la limite */
static JSValue ask(JSContext *cx, JSValueConst self, int argc, JSValueConst *argv) {
    NJ *e = JS_GetContextOpaque(cx);
    size_t n;
    const char *s = JS_ToCStringLen(cx, &n, argc ? argv[0] : JS_UNDEFINED);
    if (!s)
        return JS_EXCEPTION;
    double t = now();
    free(e->reply);
    e->reply = NULL;
    e->reply_n = 0;
    e->host(s, n);
    JS_FreeCString(cx, s);
    if (e->end > 0)
        e->end += now() - t;
    return JS_NewStringLen(cx, e->reply ? e->reply : "", e->reply_n);
}

static char *copy(const char *s, size_t n) {
    char *d = malloc(n + 1);
    if (d) {
        memcpy(d, s, n);
        d[n] = 0;
    }
    return d;
}

API void nj_free(NJ *e) {
    if (!e)
        return;
    if (e->cx)
        JS_FreeContext(e->cx);
    if (e->rt)
        JS_FreeRuntime(e->rt);
    free(e->out);
    free(e->stack);
    free(e->reply);
    free(e);
}

API NJ *nj_new(Host host, double limit) {
    NJ *e = calloc(1, sizeof(NJ));
    if (!e)
        return NULL;
    e->host = host;
    e->limit = limit;
    e->rt = JS_NewRuntime();
    e->cx = e->rt ? JS_NewContext(e->rt) : NULL;
    if (!e->cx) {
        nj_free(e);
        return NULL;
    }
    JS_SetMaxStackSize(e->rt, PILE);
    JS_SetInterruptHandler(e->rt, tick, e);
    JS_SetContextOpaque(e->cx, e);
    JSValue g = JS_GetGlobalObject(e->cx);
    JS_SetPropertyStr(e->cx, g, "__host0", JS_NewCFunction(e->cx, ask, "__host0", 1));
    JS_FreeValue(e->cx, g);
    return e;
}

API void nj_limit(NJ *e, double s) { e->limit = s; }

API void nj_reply(NJ *e, const char *s, size_t n) {
    free(e->reply);
    e->reply = copy(s, n);
    e->reply_n = e->reply ? n : 0;
}

/* 0 : le résultat est dans nj_text. 1 : erreur, son texte dans nj_text et sa pile dans nj_stack. 2 : trop long. src finit par un zéro */
API int nj_run(NJ *e, const char *src, size_t n, const char *name) {
    JSContext *cx = e->cx, *cj;
    double end = e->end;
    int r = 0;
    if (!e->depth)
        JS_UpdateStackTop(e->rt);
    e->end = e->limit > 0 ? now() + e->limit : 0;
    e->depth++;
    JSValue v = JS_Eval(cx, src, n, name && *name ? name : "nemo", JS_EVAL_TYPE_GLOBAL);
    if (e->depth == 1 && !JS_IsException(v)) {
        int k;
        while ((k = JS_ExecutePendingJob(e->rt, &cj)) != 0)
            if (k < 0) {
                if (e->late)
                    break;
                JS_FreeValue(cj, JS_GetException(cj));
            }
    }
    free(e->stack);
    e->stack = NULL;
    if (JS_IsException(v)) {
        r = 1;
        v = JS_GetException(cx);
        if (JS_IsObject(v)) {
            JSValue q = JS_GetPropertyStr(cx, v, "stack");
            const char *s = JS_IsString(q) ? JS_ToCString(cx, q) : NULL;
            if (s) {
                e->stack = copy(s, strlen(s));
                JS_FreeCString(cx, s);
            }
            JS_FreeValue(cx, q);
        }
    }
    size_t m = 0;
    const char *t = e->late ? NULL : JS_ToCStringLen(cx, &m, v);
    free(e->out);
    e->out = copy(t ? t : "", t ? m : 0);
    e->out_n = e->out && t ? m : 0;
    if (t)
        JS_FreeCString(cx, t);
    JS_FreeValue(cx, v);
    JS_FreeValue(cx, JS_GetException(cx));
    if (e->late)
        r = 2;
    e->end = end;
    if (!--e->depth)
        e->late = 0;
    return r;
}

API const char *nj_text(NJ *e, size_t *n) {
    *n = e->out_n;
    return e->out;
}

API const char *nj_stack(NJ *e) { return e->stack ? e->stack : ""; }

API const char *nj_version(void) { return JS_GetVersion(); }
