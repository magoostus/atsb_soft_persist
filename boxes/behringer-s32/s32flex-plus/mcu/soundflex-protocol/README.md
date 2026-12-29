# SoundFlex, the protocol crate, with smaller stream tables

From [soundflex-audio/soundflex](https://github.com/soundflex-audio/soundflex), commit `893f080f1a219583fd6c85015e247a8272e1bf98`, licence [MPL-2.0](LICENSE). Its files stay under that licence.

Only for the SoundGrid program of the Behringer S32 ([`mcu/Cargo.toml`](../Cargo.toml) puts it in the place of the original).

| Changed | Why |
|---|---|
| `src/control.rs`: `MAX_TX_STREAMS` and `MAX_RX_STREAMS` 16 in place of 32 | two tables of 32 streams take 13 KB, and one kind of the S32 has about 20 KB of RAM. The change is that of Eq-Libre, who ran it on such an S32 ([issue 3](https://github.com/riegergogi2001/atsb/issues/3)) |
| `Cargo.toml` | the values of the workspace written out |

All other files of the crate are as they came. Its tests, which count on 32 streams in places, and the other crates of the project are not here. One of those, `soundflex-devices`, is in the same program without a change: cargo gets it from the project at the same commit, which `mcu/Cargo.lock` holds.
