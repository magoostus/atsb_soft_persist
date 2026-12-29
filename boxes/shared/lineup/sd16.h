/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The Behringer SD16: outputs 1 to 8 are analogue, 9 to 12 digital.
 * What each line means: docs/lineup.md. One value a line, no expressions: box.mk.txt and lineup.py read this file too. */
#define BOX_FOLDER         "behringer-sd16"
#define BOX_NAME           "SD16"                          /* the model, and the first part of the name on the network */
#define BOX_SHORT_NAME     "sd16"
#define BOX_HOST_NAME      'S', 'D', '1', '6'              /* BOX_NAME, as the bytes in a request of DHCP (AoIP) */
#define BOX_HOST_FOUR      'S', 'D', '1', '6'              /* the same in four characters (SoundGrid) */
#define BOX_INPUTS         16                              /* each with a preamp */
#define BOX_OUTPUTS        12
#define BOX_ANALOGUE       8                               /* outputs with an XLR */
#define BOX_DIGITAL        4                               /* outputs behind them, as AES3 pairs */
#define BOX_PREAMPS        "chain"
#define BOX_CHAIN          144
#define BOX_STEREO_LINES   0
#define BOX_PORT           "SD16 port: Rieger Gerg&#337;"  /* last line of the web page */
