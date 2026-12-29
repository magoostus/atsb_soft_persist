/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The Behringer S32: a processor of its own beside the FPGA, and a main file and gateware of its own in boxes/behringer-s32/s32flex-plus/aoip.
 * What each line means: docs/lineup.md. One value a line, no expressions: box.mk.txt and lineup.py read this file too. */
#define BOX_FOLDER         "behringer-s32"
#define BOX_NAME           "S32"                           /* the model, and the first part of the name on the network */
#define BOX_SHORT_NAME     "s32"
#define BOX_HOST_NAME      'S', '3', '2'                   /* BOX_NAME, as the bytes in a request of DHCP (AoIP) */
#define BOX_HOST_FOUR      'S', '-', '3', '2'              /* the same in four characters (SoundGrid) */
#define BOX_INPUTS         32                              /* each with a preamp */
#define BOX_OUTPUTS        16
#define BOX_ANALOGUE       16                              /* outputs with an XLR */
#define BOX_DIGITAL        0                               /* outputs behind them, as AES3 pairs */
#define BOX_PREAMPS        "own"
#define BOX_CHAIN          0
#define BOX_STEREO_LINES   8                               /* beside the two lines of 8 channels: two kinds of this box exist (boxes/behringer-s32/README.md) */
#define BOX_PORT           "S32 AoIP port contributors"    /* last line of the web page */
#define BOX_PAGE_AOIP      "behringer-s32/s32flex-plus/aoip/fw/web.txt"    /* what only this box shows on its page */
#define BOX_SAFE_FIRST     16                              /* inputs from here on begin at relay step 0, -3 dB, not at 0 dB: the author of the port wants them so until their preamps have been measured */
#define BOX_AOIP_MINOR     4                               /* its AoIP program is 0.4.0: it keeps its settings and has one network or two, which the others do not (version.h) */
#define BOX_AOIP_PATCH     0
/* What only this box has of the AoIP program: it has room for it, the old boxes have some 20 bytes left. The findings behind them are of Eq-Libre (public issue 3 of ATSB, 2026-12-27),
 * with a WING Rack and its Dante card. */
#define BOX_NO_ANSWER_MS   20000                           /* a leader of the clock that answers no request for the delay for so long is followed without: follow.c */
#define BOX_LIFE_ON_BOTH                                   /* signs of life on both networks, and no second request while B brings the audio: rx_flow.c */
#define BOX_RENAME                                         /* a controller may rename the unit: arc.c */
#define BOX_KEEPS                                          /* what somebody has set outlives the power, in the flash of its processor: s32_save.h of its program */
#define BOX_JOINS_PORTS                                    /* a controller may choose one network on both ports, with a switch between them, in place of two: info_two (info.h) */
#define BOX_COUNTS_ANSWERS                                 /* what becomes of the requests to the leader of the clock is counted, for the console: follow_seen (follow.h) */
#define BOX_MUTE_ALL                                       /* a button that silences the outputs while it is held: web_mute_all() (web_state.h) */
