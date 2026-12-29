# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""Images of ours that must not be written any more, known by their content: a manifest that is taken out says nothing about the file, which
somebody may still have and add as a package of his own."""
from __future__ import annotations

from ..core.fsutil import sha256_bytes
from ..flashing.backends.sdx_protocol import possible_starts

# {SHA-256 of what is sent: its size}. Four images from before 0.14.0 in which the compiler had built one memory wrongly. With one of them a real box
# stayed dark (2026-12-28); the other three have the same fault. Newer versions of all four are built and checked in another way.
_FAULTY_MEMORY = {
    "53f76e73a86ca165bacab87218d336d9c52ead1e1160e87263522f50f8dec483": 556124,
    "1f604e8d3dd35e25e3486da191a02a8ff3755f0c4613f415cf53108ab5a6622e": 593380,
    "fe083d9219a201b449660ba721bd2636442c8e5a2ef97963c192d9e0a95ac033": 556124,
    "1fe9076bf79a0c28ead1047df6dc62ce30c45c226206ec4492500fc2d1c5fb87": 593380}


def why_withdrawn(payload: bytes) -> str:
    """The reason in words for the user, empty if the image was not withdrawn. Something in front of the image or behind it makes it no other one."""
    if any(sha256_bytes(payload[at:at + size]) == digest for at in possible_starts(payload) for digest, size in _FAULTY_MEMORY.items()):
        return "This image was withdrawn: one of its memories was built wrongly, and a real stagebox did not start with such an image. Use a newer version."
    return ""
