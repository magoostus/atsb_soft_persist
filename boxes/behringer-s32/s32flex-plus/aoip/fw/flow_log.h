/* Copyright (c) 2026 S32 AoIP port contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * What we say and hear about audio flows, for GET /l: only in a program made with `make fw LOG=1`, to see what a genuine unit with two networks does. By Eq-Libre, who found with it that a WING begins a
 * flow anew at a repeated request (public issue 3 of ATSB).
 *
 * The answer: 32 bits records ever, 32 bits ms now, then the records, the oldest first, all little-endian:
 *   0 length, all of it | 1 flags: 1 sent by us, 2 on port B | 2 our UDP port | 4 ms | 8 length of the datagram | 10 last two bytes of the other address | 12 data, cut */
#ifndef FLOW_LOG_H
#define FLOW_LOG_H
#include <stdint.h>

#define LOG_PART 192                     /* bytes of the answer in a segment */
/* A datagram that has come or goes, over the network in `net`. Only those about flows are kept, a sign of life only when it is the first one or late. */
void log_packet(int sent, unsigned port, uint32_t ip, const uint8_t *data, unsigned len, uint32_t ms);
/* Length of the answer. Part 0 settles which records it has. */
unsigned log_length(unsigned part, uint32_t ms);
/* Writes part `part` of it at `d` and returns its length. */
unsigned log_part(unsigned part, uint8_t *d);

#endif
