//! Ouvrir la carte graphique, et y mettre des images.
use wgpu::util::DeviceExt;

pub struct Carte {
    pub c: wgpu::Device,
    pub f: wgpu::Queue,
    pub nom: String,
}

/// Un demi-nombre, pour les lumières plus fortes que 1
pub fn demi(x: f32) -> u16 {
    let x = x.clamp(0.0, 65000.0);
    if x < 6.1e-5 {
        return (x * 16777216.0) as u16;
    }
    let b = x.to_bits();
    (((b >> 23) - 112) << 10 | (b >> 13) & 0x3ff) as u16
}

impl Carte {
    pub fn ouvre() -> Result<Self, String> {
        let i = wgpu::Instance::new(wgpu::InstanceDescriptor { backends: wgpu::Backends::PRIMARY, ..wgpu::InstanceDescriptor::new_without_display_handle() });
        let a = pollster::block_on(i.request_adapter(&wgpu::RequestAdapterOptions { power_preference: wgpu::PowerPreference::HighPerformance, ..Default::default() })).map_err(|e| format!("pas de carte graphique : {e}"))?;
        let (c, f) = pollster::block_on(a.request_device(&wgpu::DeviceDescriptor { required_limits: a.limits(), ..Default::default() })).map_err(|e| e.to_string())?;
        let q = a.get_info();
        Ok(Self { c, f, nom: format!("{} ({:?})", q.name, q.backend) })
    }

    pub fn tampon(&self, octets: &[u8], usage: wgpu::BufferUsages) -> wgpu::Buffer {
        self.c.create_buffer_init(&wgpu::util::BufferInitDescriptor { label: None, contents: octets, usage })
    }

    /// Une image avec tous ses niveaux, chacun moitié plus petit
    pub fn image(&self, l: u32, h: u32, niveaux: &[Vec<u8>], format: wgpu::TextureFormat) -> wgpu::TextureView {
        let t = self.c.create_texture(&wgpu::TextureDescriptor {
            label: None,
            size: wgpu::Extent3d { width: l, height: h, depth_or_array_layers: 1 },
            mip_level_count: niveaux.len() as u32,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format,
            usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
            view_formats: &[],
        });
        for (n, q) in niveaux.iter().enumerate() {
            let (a, b) = ((l >> n).max(1), (h >> n).max(1));
            self.f.write_texture(
                wgpu::TexelCopyTextureInfo { texture: &t, mip_level: n as u32, origin: wgpu::Origin3d::ZERO, aspect: wgpu::TextureAspect::All },
                q,
                wgpu::TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(q.len() as u32 / b), rows_per_image: None },
                wgpu::Extent3d { width: a, height: b, depth_or_array_layers: 1 },
            );
        }
        t.create_view(&Default::default())
    }
}

/// Les niveaux d'une image de nombres à 4 voies, par moyenne de 4 points
pub fn reduit(l: usize, h: usize, p: Vec<f32>) -> Vec<Vec<f32>> {
    let (mut l, mut h, mut tous) = (l, h, vec![p]);
    while l > 1 || h > 1 {
        let (a, b, q) = ((l / 2).max(1), (h / 2).max(1), tous.last().unwrap());
        let mut n = vec![0f32; a * b * 4];
        for y in 0..b {
            for x in 0..a {
                let (x0, y0) = (x * l / a, y * h / b);
                let (x1, y1) = ((x0 + 1).min(l - 1), (y0 + 1).min(h - 1));
                for k in 0..4 {
                    n[(y * a + x) * 4 + k] = 0.25 * (q[(y0 * l + x0) * 4 + k] + q[(y0 * l + x1) * 4 + k] + q[(y1 * l + x0) * 4 + k] + q[(y1 * l + x1) * 4 + k]);
                }
            }
        }
        tous.push(n);
        (l, h) = (a, b);
    }
    tous
}
