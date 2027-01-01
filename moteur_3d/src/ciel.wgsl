// L'image de l'ambiance, rendue plus floue à chaque niveau : ce que reflète une matière de plus en plus rugueuse.
@group(0) @binding(0) var image: texture_2d<f32>;
@group(0) @binding(1) var tourne: sampler;
@group(0) @binding(2) var<uniform> reglage: vec4f;    // rugosité, largeur de l'image
@vertex fn plein(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f {
    return vec4f(f32(i32(i & 1u) * 4 - 1), f32(i32(i >> 1u) * 4 - 1), 0.0, 1.0);
}
@fragment fn flou(@builtin(position) q: vec4f) -> @location(0) vec4f {
    let uv = q.xy / reglage.zw;
    let a = (0.5 - uv.x) * 6.2831853; let b = (0.5 - uv.y) * 3.1415927;
    let n = vec3f(cos(a) * cos(b), sin(a) * cos(b), sin(b));
    let haut = select(vec3f(0.0, 0.0, 1.0), vec3f(1.0, 0.0, 0.0), abs(n.z) > 0.99);
    let t = normalize(cross(haut, n)); let u = cross(n, t);
    let al = max(reglage.x * reglage.x, 1e-4);
    if (reglage.x == 0.0) { return textureSampleLevel(image, tourne, uv, 0.0); }
    var c = vec3f(0.0); var s = 0.0;
    for (var i = 0u; i < 256u; i++) {
        let x = (f32(i) + 0.5) / 256.0; let f = fract(f32(i) * 0.6180339887) * 6.2831853;
        let ct = max(1.0 + log(x) * al * al * 0.5, 0.0); let st = sqrt(1.0 - ct * ct);
        let h = t * cos(f) * st + u * sin(f) * st + n * ct;
        let l = 2.0 * ct * h - n; let nl = dot(n, l);
        if (ct > 0.0) {
            let d = x / (3.1415927 * al * al) / (4.0 * max(ct, 0.05));
            let niveau = max(0.0, 0.5 * log2(1.0 / (256.0 * d) / (4.0 * 3.1415927 / (reglage.y * reglage.y * 0.5))) + 0.5);
            let p = vec2f(0.5 - atan2(l.y, l.x) / 6.2831853, 0.5 - asin(clamp(l.z, -1.0, 1.0)) / 3.1415927);
            c += textureSampleLevel(image, tourne, p, niveau).rgb * ct; s += ct;
        }
    }
    return vec4f(c / max(s, 1e-4), 1.0);
}
