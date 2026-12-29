// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// SPDX-License-Identifier: GPL-3.0-only
//! Shows on a lamp that the loader works. A change of the mode takes half a minute, and a box that is dark for so long gets switched off, which destroys both bitstreams.

use crate::{SectorFlash, SECTOR};

/// The external flash with a lamp: on from the start, and the other way round at every sector that is written.
pub struct ShownFlash<F, L> {
    flash: F,
    lamp: L,
    on: bool,
}

impl<F: SectorFlash, L: FnMut(bool)> ShownFlash<F, L> {
    /// Switches the lamp on at once: the checks before the first write take seconds too.
    pub fn new(flash: F, mut lamp: L) -> Self {
        lamp(true);
        Self { flash, lamp, on: true }
    }
}

impl<F: SectorFlash, L: FnMut(bool)> SectorFlash for ShownFlash<F, L> {
    fn read_sector(&mut self, sector: u32, buf: &mut [u8; SECTOR]) {
        self.flash.read_sector(sector, buf);
    }

    fn write_sector(&mut self, sector: u32, buf: &[u8; SECTOR]) -> bool {
        self.on = !self.on;
        (self.lamp)(self.on);
        self.flash.write_sector(sector, buf)
    }
}
