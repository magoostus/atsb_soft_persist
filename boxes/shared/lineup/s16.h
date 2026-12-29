/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The Behringer S16: the manufacturer gives it both FPGA images of the DL16, byte for byte, and a controller program of its own, which stays in: so it is that box here, with another name.
 * What each line means: docs/lineup.md. One value a line, no expressions: box.mk.txt and lineup.py read this file too. */
#define BOX_FOLDER         "behringer-s16"
#define BOX_NAME           "S16"                           /* the model, and the first part of the name on the network */
#define BOX_SHORT_NAME     "s16"
#define BOX_HOST_NAME      'S', '1', '6'                   /* BOX_NAME, as the bytes in a request of DHCP (AoIP) */
#define BOX_HOST_FOUR      'S', '-', '1', '6'              /* the same in four characters (SoundGrid) */
#define BOX_INPUTS         16                              /* each with a preamp */
#define BOX_OUTPUTS        8
#define BOX_ANALOGUE       8                               /* outputs with an XLR */
#define BOX_DIGITAL        0                               /* outputs behind them, as AES3 pairs */
#define BOX_PREAMPS        "line"
#define BOX_CHAIN          0                               /* no chain at the FPGA: it passes a serial line of the controller on */
#define BOX_STEREO_LINES   0
#define BOX_BUS_VERSION    "80030002"                      /* register 0x10, by which the controller knows the gateware: both original images answer it */
#define BOX_PORT           "S16 port: Rieger Gerg&#337;"   /* last line of the web page */
