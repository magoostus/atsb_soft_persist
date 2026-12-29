// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// SPDX-License-Identifier: GPL-3.0-only
//! What LV1 patches through the box: all 32 inputs to it, its 28 outputs back, more streams than the tables have, and the outputs that open and close with it.
//! That LV1 numbers the outputs without gaps was seen by Eq-Libre on a real S32.

mod mock;
use mock::*;

use s32_core::app::{MuteState, S32App};
use s32_core::fpga::Port;
use s32_core::gain::{self, GainCurve};
use s32_core::identity::DsproS32;
use s32_core::preamp;
use soundflex_protocol::header::*;

struct Stage {
    app: S32App,
    fpga: MockFpga,
    board: MockBoard,
    cookie: u32,
}

impl Stage {
    /// The box, claimed by LV1 and master of the clock.
    fn new() -> Self {
        let mut s = Self { app: S32App::new_const(), fpga: MockFpga::new(), board: MockBoard::new(), cookie: 10 };
        s.app.init(DsproS32::new(OUR_MAC), OUR_MAC, &mut s.fpga, &mut s.board);
        assert!(!s.fpga.stereo, "closed at the start");
        let step = gain::resolve(GainCurve::LiveSafe, 20, 0).step;
        assert_eq!(s.board.preamp, [preamp::build_image(&[step; 16]); 2], "the first setting of the preamps has 48 V off on all 32");
        s.ask(SVC_DEV, SVC_VER_DEV, OP_DEV_CLAIM, &[]);
        s.lead(48_000);
        s
    }

    /// Makes the box master of the clock at `rate`.
    fn lead(&mut self, rate: u32) {
        let mut master = OUR_MAC.0.to_vec();
        master.extend_from_slice(&[1, 1]);
        master.extend_from_slice(&rate.to_le_bytes());
        master.extend_from_slice(&0u32.to_le_bytes());
        self.ask(SVC_CLOCK, SVC_VER_CLOCK, OP_CLOCK_ANNOUNCE_MASTER, &master);
    }

    fn run(&mut self, ms: u32) {
        for _ in 0..ms {
            self.board.ms += 1;
            self.fpga.tick += 49_152;
            self.app.poll(&mut self.fpga, &mut self.board);
            assert_eq!(self.fpga.stereo, self.board.mute == MuteState::Running, "both kinds of outputs open and close together");
        }
    }

    fn ask(&mut self, svc: u16, ver: u16, op: u8, body: &[u8]) {
        self.cookie += 1;
        self.fpga.tx_sent.clear();
        self.fpga.push_rx(Port::A, make_frame(CTRL_MAC, OUR_MAC, ctrl_hdr(svc, ver, op, self.cookie), body));
        self.run(1);
        find_reply(&self.fpga, self.cookie);
    }

    /// Patches streams of 8 samples a packet, given by the channels in each, and starts them.
    fn patch(&mut self, token: u32, tx: &[u16], rx: &[u16]) {
        let mut b = Vec::new();
        let half = |b: &mut Vec<u8>, values: &[u16]| values.iter().for_each(|v| b.extend_from_slice(&v.to_le_bytes()));
        for v in [1, token, 48_000] {
            b.extend_from_slice(&u32::to_le_bytes(v));
        }
        b.extend_from_slice(&OUR_MAC.0);
        half(&mut b, &[0]);
        b.extend_from_slice(&[0x22; 16]);
        b.extend_from_slice(&1u32.to_le_bytes());
        half(&mut b, &[tx.len() as u16, rx.len() as u16]);
        for (i, &channels) in (0u16..).zip(tx) {
            b.extend_from_slice(&SGS_MAC.0);
            half(&mut b, &[i, 100 + i, 4, 8, 32, 0, channels]);
            half(&mut b, &(0..channels).collect::<Vec<_>>());
            b.resize(b.len().next_multiple_of(4), 0);
        }
        for (i, &channels) in (0u16..).zip(rx) {
            b.extend_from_slice(&SGS_MAC.0);
            half(&mut b, &[200 + i, 4, 8, 48, channels]);
            for ch in 0..channels {
                half(&mut b, &[ch, ch]);
            }
        }
        self.ask(SVC_STREAM, SVC_VER_STREAM, OP_STREAM_SET_CONFIG, &b);
        let mut start = token.to_le_bytes().to_vec();
        start.extend_from_slice(&0u32.to_le_bytes());
        self.ask(SVC_STREAM, SVC_VER_STREAM, OP_STREAM_ACTIVATE_CONFIG, &start);
    }

    fn enabled(&self) -> (usize, usize) {
        (self.fpga.tx_streams.iter().filter(|s| s.enable).count(), self.fpga.rx_streams.iter().filter(|s| s.enable).count())
    }
}

#[test]
fn all_inputs_and_all_outputs_and_the_mute() {
    let mut s = Stage::new();
    s.patch(0x1001, &[32], &[28]);
    let (tx, rx) = (s.fpga.tx_streams[0], s.fpga.rx_streams[0]);
    assert!(tx.enable && rx.enable);
    assert_eq!((tx.ch_count, rx.ch_count), (32, 28));
    assert!((0..32).all(|ch| tx.ch_map[ch] == ch as u8), "inputs 1 to 32");
    assert!((0..28).all(|ch| rx.ch_map[ch] == ch as u8), "16 line outputs, 8 AES/EBU, 4 of the phones");
    assert_eq!(s.app.stats.rejected_streams, 0);

    s.run(400);
    assert_eq!((s.board.mute, s.fpga.stereo), (MuteState::Muted, false), "not before half a second");
    s.run(2000);
    assert_eq!((s.board.mute, s.fpga.stereo), (MuteState::Running, true));
}

/// The tables hold 16 streams for each direction, the gateware plays 8 of them. A patch with more is not taken, and the one of before goes on.
#[test]
fn sixteen_streams_are_taken_and_a_patch_with_more_is_left_out() {
    let mut s = Stage::new();
    s.patch(0x1001, &[2; 16], &[1; 16]);
    assert_eq!(s.fpga.shadow_token, 0x1001);
    assert_eq!(s.enabled(), (8, 8));
    assert_eq!(s.app.stats.rejected_streams, 8);
    s.run(2000);
    for (tx, rx) in [(17, 1), (1, 17)] {
        s.patch(0x1002, &vec![1; tx], &vec![1; rx]);
        s.run(100);
        assert_eq!((s.fpga.shadow_token, s.enabled(), s.board.mute), (0x1001, (8, 8), MuteState::Running));
    }
    s.patch(0x1003, &[32], &[28]);
    assert_eq!((s.fpga.shadow_token, s.enabled()), (0x1003, (1, 1)));
}

/// With the outputs open, the converters go into reset only after the mute pins, the relay and the stereo lines have closed them, and stay there for 20 ms after that.
#[test]
fn another_rate_closes_the_outputs_before_the_converters_go_into_reset() {
    let mut s = Stage::new();
    s.patch(0x1001, &[32], &[28]);
    s.run(2000);
    assert_eq!(s.board.mute, MuteState::Running);
    s.board.log = s.fpga.log.clone();
    s.fpga.log.borrow_mut().clear();
    s.lead(96_000);
    assert_eq!(s.fpga.log.take(), ["stereo lines closed", "pins MutedNoClock", "converters in reset", "clocks 96000"]);
    s.run(19);
    assert!(s.fpga.log.borrow().is_empty(), "the reset lasts 20 ms after the mute");
    s.run(1);
    assert_eq!(s.fpga.log.take(), ["converters run"]);
    s.run(450);
    assert!(s.fpga.log.borrow().is_empty(), "silent for half a second");
    s.run(50);
    assert_eq!(s.fpga.log.take(), ["stereo lines closed", "pins Running", "stereo lines open"]);
}
