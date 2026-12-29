// Une cloche, dans un sens puis dans l'autre, sur une matière déjà multipliée par son opacité.

struct Cloche {
    sens: vec2<f32>,
    ecart: f32,             // en points
    tendu: f32,             // 1 : les bords se prolongent ; 0 : rien au-dehors
    large: vec4<f32>,       // x : l'écart de la deuxième cloche ; 0 : une seule
}

@group(0) @binding(0) var avant: texture_2d<f32>;
@group(0) @binding(1) var<uniform> r: Cloche;

@vertex
fn partout(@builtin(vertex_index) n: u32) -> @builtin(position) vec4<f32> {
    return vec4(f32((n << 1u) & 2u) * 2.0 - 1.0, f32(n & 2u) * 2.0 - 1.0, 0.0, 1.0);
}

@fragment
fn cloche(@builtin(position) p: vec4<f32>) -> @location(0) vec4<f32> {
    let i = vec2<i32>(p.xy);
    if r.ecart <= 0.0 { return max(textureLoad(avant, i, 0), vec4(0.0)); }
    let fin = vec2<i32>(textureDimensions(avant)) - 1;
    let n = i32(ceil(max(r.ecart * 3.5, r.large.x * 3.0)));
    var s = vec4(0.0);
    var t = 0.0;
    var d = 0.0;
    var b = 0.0;            // un bord où l'image s'arrête s'adoucit moins loin que le dedans, et sa couleur baisse un peu : voir photos.wgsl
    var bt = 0.0;
    for (var k = -n; k <= n; k += 1) {
        var w = exp(-0.5 * f32(k * k) / (r.ecart * r.ecart));
        if r.large.x > 0.0 { w = w / r.ecart + exp(-0.5 * f32(k * k) / (r.large.x * r.large.x)) / r.large.x; }
        t += w;
        let v = exp(-0.5 * f32(k * k) / (2.25 * r.ecart * r.ecart));
        bt += v;
        let q = i + vec2<i32>(r.sens) * k;
        let c = clamp(q, vec2(0), fin);
        if r.tendu > 0.5 || all(c == q) {
            d += w;
            b += v;
            s += w * max(textureLoad(avant, c, 0), vec4(0.0));
        }
    }
    if r.large.x <= 0.0 { return s / t; }
    if d <= 0.0 { return vec4(0.0); }
    s *= b / bt / d;
    return vec4(s.rgb * (0.7 + 0.3 * b / bt), s.a);
}
