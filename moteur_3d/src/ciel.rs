//! L'ambiance : ce qu'elle éclaire (neuf nombres par couleur) et ce qu'elle reflète (une image par rugosité).
use crate::carte::{demi, reduit, Carte};
use std::f32::consts::PI;

const LARGE: u32 = 1024;
/// La rugosité de chaque niveau, flous de Blender cumulés : il part à chaque fois du niveau d'avant
const ETAGES: [f32; 5] = [0.0, 0.108, 0.281, 0.467, 0.658];
const F16: wgpu::TextureFormat = wgpu::TextureFormat::Rgba16Float;

pub struct Ciel {
    pub vue: wgpu::TextureView,
    /// la lumière reçue d'une surface mate : partout, puis selon y, z et x
    pub sh: [[f32; 4]; 4],
    /// direction et largeur, puis couleur
    pub soleil: [f32; 8],
}

/// Ce que reçoit une surface mate, et le soleil tiré de ce qui dépasse ce seuil
fn recu(l: usize, h: usize, p: &mut [f32], seuil: f32) -> ([[f32; 4]; 4], [f32; 8]) {
    let (mut s, mut d4, mut c) = ([[0f32; 4]; 4], [0f32; 4], [0f32; 3]);
    for y in 0..h {
        let b = (0.5 - (y as f32 + 0.5) / h as f32) * PI;
        let aire = b.cos() * (PI / h as f32) * (2.0 * PI / l as f32);
        for x in 0..l {
            let a = (0.5 - (x as f32 + 0.5) / l as f32) * 2.0 * PI;
            let d = [a.cos() * b.cos(), a.sin() * b.cos(), b.sin()];
            let q = &mut p[(y * l + x) * 4..][..3];
            let fort = q[0].max(q[1]).max(q[2]);
            if fort > seuil {
                let mut long = 0.0;
                for k in 0..3 {
                    let trop = q[k] * (1.0 - seuil / fort);
                    q[k] -= trop;
                    c[k] += trop * aire;
                    long += trop * trop;
                }
                let w = aire * long.sqrt();
                for k in 0..3 {
                    d4[k] += d[k] * w;
                }
                d4[3] += w;
            }
            for (i, base) in [1.0, d[1], d[2], d[0]].iter().enumerate() {
                for k in 0..3 {
                    s[i][k] += q[k] * base * aire * if i == 0 { 0.079_577 } else { 0.159_155 };
                }
            }
        }
    }
    let m = [d4[0], d4[1], d4[2]].map(|v| v / d4[3].max(1e-20));
    let long = m.iter().map(|v| v * v).sum::<f32>().sqrt();
    let cos = 2.0 * long - 1.0;
    let large = (1.0 / (cos * cos).max(1e-9) - 1.0).max(0.0).sqrt().clamp(0.001, 20.0);
    let n = m.map(|v| v / long.max(1e-9));
    (s, [n[0], n[1], n[2], large, c[0], c[1], c[2], 0.0])
}

/// seuil : au-delà, la lumière de l'image devient celle d'un soleil
pub fn fait(q: &Carte, l: u32, h: u32, p: &[f32], seuil: f32) -> Ciel {
    let mut p = p.to_vec();
    let (sh, soleil) = recu(l as usize, h as usize, &mut p, seuil);
    let tous = reduit(l as usize, h as usize, p);
    let octets: Vec<Vec<u8>> = tous.iter().map(|n| n.iter().flat_map(|v| demi(*v).to_ne_bytes()).collect()).collect();
    let source = q.image(l, h, &octets, F16);
    let t = q.c.create_texture(&wgpu::TextureDescriptor {
        label: None,
        size: wgpu::Extent3d { width: LARGE, height: LARGE / 2, depth_or_array_layers: 1 },
        mip_level_count: ETAGES.len() as u32,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: F16,
        usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::RENDER_ATTACHMENT,
        view_formats: &[],
    });
    let m = q.c.create_shader_module(wgpu::ShaderModuleDescriptor { label: None, source: wgpu::ShaderSource::Wgsl(include_str!("ciel.wgsl").into()) });
    let pipe = q.c.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
        label: None,
        layout: None,
        vertex: wgpu::VertexState { module: &m, entry_point: None, compilation_options: Default::default(), buffers: &[] },
        primitive: Default::default(),
        depth_stencil: None,
        multisample: Default::default(),
        fragment: Some(wgpu::FragmentState { module: &m, entry_point: None, compilation_options: Default::default(), targets: &[Some(F16.into())] }),
        multiview_mask: None,
        cache: None,
    });
    let s = tourne(q);
    let mut e = q.c.create_command_encoder(&Default::default());
    for (n, rugueux) in ETAGES.into_iter().enumerate() {
        let v = t.create_view(&wgpu::TextureViewDescriptor { base_mip_level: n as u32, mip_level_count: Some(1), ..Default::default() });
        let r = [rugueux, l as f32, (LARGE >> n) as f32, (LARGE / 2 >> n) as f32];
        let b = q.tampon(&r.iter().flat_map(|x| x.to_ne_bytes()).collect::<Vec<_>>(), wgpu::BufferUsages::UNIFORM);
        let g = q.c.create_bind_group(&wgpu::BindGroupDescriptor {
            label: None,
            layout: &pipe.get_bind_group_layout(0),
            entries: &[
                wgpu::BindGroupEntry { binding: 0, resource: wgpu::BindingResource::TextureView(&source) },
                wgpu::BindGroupEntry { binding: 1, resource: wgpu::BindingResource::Sampler(&s) },
                wgpu::BindGroupEntry { binding: 2, resource: b.as_entire_binding() },
            ],
        });
        let mut p = e.begin_render_pass(&wgpu::RenderPassDescriptor {
            color_attachments: &[Some(wgpu::RenderPassColorAttachment { view: &v, depth_slice: None, resolve_target: None, ops: Default::default() })],
            ..Default::default()
        });
        p.set_pipeline(&pipe);
        p.set_bind_group(0, &g, &[]);
        p.draw(0..3, 0..1);
    }
    q.f.submit(Some(e.finish()));
    Ciel { vue: t.create_view(&Default::default()), sh, soleil }
}

/// Une image enroulée sur elle-même de gauche à droite
pub fn tourne(q: &Carte) -> wgpu::Sampler {
    q.c.create_sampler(&wgpu::SamplerDescriptor {
        address_mode_u: wgpu::AddressMode::Repeat,
        mag_filter: wgpu::FilterMode::Linear,
        min_filter: wgpu::FilterMode::Linear,
        mipmap_filter: wgpu::MipmapFilterMode::Linear,
        ..Default::default()
    })
}

/// La part de lumière que rend une surface brillante, selon l'angle et la rugosité
pub fn table(q: &Carte) -> wgpu::TextureView {
    const N: usize = 64;
    let mut out = Vec::with_capacity(N * N * 8);
    for y in 0..N {
        let a = (y as f32 / 63.0).powi(2).max(1e-3);
        for x in 0..N {
            let nv = (x as f32 / 63.0).max(1e-3);
            let v = [(1.0 - nv * nv).sqrt(), nv];
            let (mut s, mut t) = (0f32, 0f32);
            for i in 0..512 {
                let (e, f) = ((i as f32 + 0.5) / 512.0, (i as f32 * 0.618_034).fract() * 2.0 * PI);
                let c = ((1.0 - e) / (1.0 + (a * a - 1.0) * e)).sqrt();
                let hx = f.cos() * (1.0 - c * c).sqrt();
                let vh = (v[0] * hx + v[1] * c).max(0.0);
                let nl = 2.0 * vh * c - v[1];
                if nl > 0.0 {
                    let g = 2.0 * nl * nv / (nl * (nv * nv * (1.0 - a * a) + a * a).sqrt() + nv * (nl * nl * (1.0 - a * a) + a * a).sqrt());
                    let w = g * vh / (c * nv);
                    let fr = (1.0 - vh).powi(5);
                    s += w * (1.0 - fr);
                    t += w * fr;
                }
            }
            for k in [s / 512.0, t / 512.0, 0.0, 0.0] {
                out.extend(demi(k).to_ne_bytes());
            }
        }
    }
    q.image(N as u32, N as u32, &[out], F16)
}
