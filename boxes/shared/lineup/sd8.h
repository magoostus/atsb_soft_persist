/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The Behringer SD8: the main board of the SD16 with one ADC and 8 preamps (boxes/behringer-sd8/docs). Digital outputs are not offered: they would leave through the ULTRANET sockets, which nobody has measured on an SD8.
 * What each line means: docs/lineup.md. One value a line, no expressions: box.mk.txt and lineup.py read this file too. */
#define BOX_FOLDER         "behringer-sd8"
#define BOX_NAME           "SD8"                           /* the model, and the first part of the name on the network */
#define BOX_SHORT_NAME     "sd8"
#define BOX_HOST_NAME      'S', 'D', '8'                   /* BOX_NAME, as the bytes in a request of DHCP (AoIP) */
#define BOX_HOST_FOUR      'S', 'D', '-', '8'              /* the same in four characters (SoundGrid) */
#define BOX_INPUTS         8                               /* each with a preamp */
#define BOX_OUTPUTS        8
#define BOX_ANALOGUE       8                               /* outputs with an XLR */
#define BOX_DIGITAL        0                               /* outputs behind them, as AES3 pairs */
#define BOX_PREAMPS        "chain"
#define BOX_CHAIN          72
#define BOX_STEREO_LINES   0
#define BOX_PORT           "SD8 port: Rieger Gerg&#337;"   /* last line of the web page */
#define BOX_PAGE_DIGITAL   4                               /* its page counts the digital outputs of the gateware, and its own part passes over them */
#define BOX_PAGE_AOIP      "behringer-sd8/aoip/web.txt"    /* what only this box shows on its page */
#define BOX_PAGE_SOUNDGRID "behringer-sd8/soundgrid/web.txt"
