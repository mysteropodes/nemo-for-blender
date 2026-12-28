//! Ramener l'image de la carte. Un seul tampon, gardé d'une image à l'autre.
//! D'après `compositor_readback.rs` de Nemo, sans son compte de la mémoire.

use std::sync::mpsc;
use vello::wgpu;

pub struct Retour {
    tampon: wgpu::Buffer,
    ligne: usize,
    pas: u32,
    taille: wgpu::Extent3d,
}

impl Retour {
    pub fn nouveau(carte: &wgpu::Device, largeur: u32, hauteur: u32) -> Self {
        let ligne = largeur * 4;
        let pas = ligne.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
        let tampon = carte.create_buffer(&wgpu::BufferDescriptor {
            label: Some("nemo-2d-retour"),
            size: u64::from(pas) * u64::from(hauteur),
            usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
            mapped_at_creation: false,
        });
        Self { tampon, ligne: ligne as usize, pas, taille: wgpu::Extent3d { width: largeur, height: hauteur, depth_or_array_layers: 1 } }
    }

    pub fn rapporte(&self, carte: &wgpu::Device, file: &wgpu::Queue, texture: &wgpu::Texture, sortie: &mut [u8]) -> Result<(), String> {
        let mut ordres = carte.create_command_encoder(&Default::default());
        ordres.copy_texture_to_buffer(
            texture.as_image_copy(),
            wgpu::TexelCopyBufferInfo {
                buffer: &self.tampon,
                layout: wgpu::TexelCopyBufferLayout { offset: 0, bytes_per_row: Some(self.pas), rows_per_image: None },
            },
            self.taille,
        );
        file.submit(Some(ordres.finish()));
        let (dit, entend) = mpsc::channel();
        self.tampon.slice(..).map_async(wgpu::MapMode::Read, move |r| {
            let _ = dit.send(r);
        });
        carte.poll(wgpu::PollType::wait_indefinitely()).map_err(|e| format!("attente de l'image : {e}"))?;
        entend.recv().map_err(|e| format!("image perdue : {e}"))?.map_err(|e| format!("image illisible : {e}"))?;
        {
            let lu = self.tampon.slice(..).get_mapped_range();
            if self.pas as usize == self.ligne {
                sortie.copy_from_slice(&lu);
            } else {
                for (l, s) in lu.chunks_exact(self.pas as usize).zip(sortie.chunks_exact_mut(self.ligne)) {
                    s.copy_from_slice(&l[..self.ligne]);
                }
            }
        }
        self.tampon.unmap();
        Ok(())
    }
}
