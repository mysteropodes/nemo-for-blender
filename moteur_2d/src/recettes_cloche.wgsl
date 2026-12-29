// Une cloche, dans un sens puis dans l'autre, sur une matière déjà multipliée par son opacité.

struct Cloche {
    sens: vec2<f32>,
    ecart: f32,             // en points
    tendu: f32,             // 1 : les bords se prolongent ; 0 : rien au-dehors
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
    let n = i32(ceil(r.ecart * 3.5));
    var s = vec4(0.0);
    var t = 0.0;
    for (var k = -n; k <= n; k += 1) {
        let w = exp(-0.5 * f32(k * k) / (r.ecart * r.ecart));
        t += w;
        let q = i + vec2<i32>(r.sens) * k;
        let c = clamp(q, vec2(0), fin);
        if r.tendu > 0.5 || all(c == q) { s += w * max(textureLoad(avant, c, 0), vec4(0.0)); }
    }
    return s / t;
}
