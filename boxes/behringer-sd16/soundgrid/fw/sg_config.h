/* Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
 * SD16 port: Rieger Gergő */
/* Entries of the stored stream.set_config and the rule that says which streams the audio block takes. The same
 * rule serves the per-stream results of the reply (sg.c) and the programming (sg_config.c), so that LV1 is
 * never told something else than what is sent. */
#ifndef SG_CONFIG_H
#define SG_CONFIG_H
#include "sg.h"

/* Bytes 14 and 15 of a transmitted entry and 12 and 13 of a received one: how many samples the receiver waits before it plays, the network buffer
 * of the other side less 4 packets. Seen with LV1 16.5 and the driver of a Mac at 96 kHz: buffer 288 gives 160, 512 gives 384, 1024 gives 896.
 * WavesProtocol calls it stream_flags. A stream that asks for more than we announce (sg_tables.c) gets the result 0x0b and stays out of
 * the tables, as on the D. It plays all the same. */
#define SG_WAIT_MAX        496

/* Walks through the entries of the stored set_config: the transmitted streams first, then the received ones. cfg_next_*() give the
 * address of the entry in `e` and its number of channels in `n`; they return 0 when there are none left or if it is malformed. */
struct cfg_it {
    const uint8_t *b; unsigned len, off;      /* the body, its length, the place of the next entry */
    unsigned ntx, nrx, i;                     /* streams that it sends, that it receives; entries read so far */
};
void cfg_begin(const sg_t *s, struct cfg_it *it);
int cfg_next_tx(struct cfg_it *it, const uint8_t **e, unsigned *n);
int cfg_next_rx(struct cfg_it *it, const uint8_t **e, unsigned *n);
void cfg_skip_tx(struct cfg_it *it);

/* What has been taken so far of the transmit streams, in the order of the set_config. */
struct tx_rule {
    const uint8_t *dst;         /* above 50 kHz, and with 32 inputs at every rate: the receiver that comes first, the LV1 server; 0: no such limit */
    unsigned taken, channels;
    int line, slots;            /* with `dst`: bytes in 32 samples and transmit streams that are left for others */
#if BOX_WIDE
    int room;                   /* with `dst`: bytes that are left for `dst` itself, whose 32 inputs may not fit either */
#endif
};
/* Starts the walk through the transmit streams of the stored set_config: nothing taken yet, and above 50 kHz the room of
 * the server and of the clock streams set aside, wherever they stand in the list. */
void tx_begin(const sg_t *s, struct tx_rule *r);
/* Whether the next transmit stream `e` (`n` channels) is taken; counts it if so. */
int tx_take(struct tx_rule *r, const uint8_t *e, unsigned n);
/* Whether the received stream `e` is taken, after `taken` others: a place left and a packet size that the audio block
 * knows. The caller counts. */
int rx_accepted(const uint8_t *e, unsigned taken);
/* How many samples the outputs play behind the clock with the stored set_config: what LV1 asks for, within what works. */
unsigned sg_play_wait(const sg_t *s);

#endif
