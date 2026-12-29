// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// SPDX-License-Identifier: GPL-3.0-only
//! The order in which the soft mute and the relay of the analog outputs move. The relay may only move while the soft mute is on, or its contacts are heard.
//! Apart from the pins themselves, so that the order can be tested without the controller.

use crate::app::MuteState;

/// The two lines of the controller that silence the analog outputs.
pub trait OutputPins {
    fn soft_mute(&mut self, on: bool);
    /// On: the outputs are connected to their sockets.
    fn relay(&mut self, on: bool);
    fn relay_is_on(&mut self) -> bool;
    /// Waits until the soft mute or the contacts of the relay have done their work: 20 ms.
    fn settle(&mut self);
}

/// Brings the outputs to `state`. Opening them takes 20 ms only where the relay was off.
pub fn set_outputs(state: MuteState, pins: &mut impl OutputPins) {
    match state {
        MuteState::Running => {
            if !pins.relay_is_on() {
                pins.relay(true);
                pins.settle();
            }
            pins.soft_mute(false);
        }
        MuteState::Muted => {
            pins.soft_mute(true);
            pins.relay(true);
        }
        MuteState::MutedNoClock => {
            pins.soft_mute(true);
            pins.settle();
            pins.relay(false);
        }
    }
}
