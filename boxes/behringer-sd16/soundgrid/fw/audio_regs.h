/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* Registers of the audio block (rtl/audio/audio.v) whose number or layout depends on its size: the block of 16 inputs and 4 transmit streams, or the wide one of 32 and 8 (BOX_WIDE,
 * box.h). All others have the same number in both and are named by it where they are used. */
#ifndef AUDIO_REGS_H
#define AUDIO_REGS_H
#include "box.h"

#if BOX_WIDE
#define AR_TX             40             /* transmit stream 0: on, and its channels */
#define AR_TX_ON          0x40u
#define AR_TX_COUNT       63u
#define AR_TX_MAP(t, i)   (64 + 8 * (t) + (i))         /* channels 4i + 1 to 4i + 4 of transmit stream t, a byte each: the input, AR_SILENT without one */
#define AR_TX_WORDS       8
#define AR_SILENT         0x80u
#define AR_COUNT          48             /* registers that fw/audio.c keeps; the maps have places of their own */
#define AR_RX_SIZE        16             /* register 18: where the packet sizes of the received streams begin */
#define AR_PLACES         128            /* of the reception map, register 12: {stream, position} */
#define AR_FAR            7              /* its bit for the outputs from 9 on, 4 + this */
#define AR_STREAM         9              /* and where its stream begins */
#else
#define AR_TX             8
#define AR_TX_ON          0x20u
#define AR_TX_COUNT       31u
#define AR_COUNT          27
#define AR_RX_SIZE        8
#define AR_PLACES         64
#define AR_FAR            6
#define AR_STREAM         8
#endif

#endif
