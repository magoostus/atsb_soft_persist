// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// SPDX-License-Identifier: GPL-3.0-only
//! The relay of the analog outputs moves only while the soft mute is on, from every state to every other.

use s32_core::app::MuteState::{self, *};
use s32_core::outputs::{set_outputs, OutputPins};

/// The pins, and what happened to them.
#[derive(Default)]
struct Pins {
    muted: bool,
    relay: bool,
    log: Vec<&'static str>,
}

impl OutputPins for Pins {
    fn soft_mute(&mut self, on: bool) {
        self.muted = on;
        self.log.push(if on { "mute" } else { "open" });
    }
    fn relay(&mut self, on: bool) {
        assert!(on == self.relay || self.muted, "the relay moves only under the soft mute");
        self.relay = on;
        self.log.push(if on { "relay on" } else { "relay off" });
    }
    fn relay_is_on(&mut self) -> bool { self.relay }
    fn settle(&mut self) { self.log.push("20 ms"); }
}

/// The steps to `to`, for a box whose outputs are in the state `from`.
fn steps(from: MuteState, to: MuteState) -> Vec<&'static str> {
    let mut pins = Pins { muted: from != Running, relay: from != MutedNoClock, log: Vec::new() };
    set_outputs(to, &mut pins);
    assert_eq!((pins.muted, pins.relay), (to != Running, to != MutedNoClock));
    pins.log
}

#[test]
fn the_contacts_close_before_the_sound_is_let_through() {
    assert_eq!(steps(MutedNoClock, Running), ["relay on", "20 ms", "open"]);
    assert_eq!(steps(Muted, Running), ["open"], "no wait when the relay is on already");
}

#[test]
fn the_sound_is_off_before_the_contacts_open() {
    assert_eq!(steps(Running, MutedNoClock), ["mute", "20 ms", "relay off"]);
    assert_eq!(steps(Running, Muted), ["mute", "relay on"]);
    assert_eq!(steps(MutedNoClock, Muted), ["mute", "relay on"]);
}
