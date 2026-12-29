/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The Behringer S32 of the old revision, Xilinx FPGA. The manufacturer gives it the FPGA image of the old DL32, byte for byte, and a controller program of its own, which stays in: so it is
 * that box here, with another name. The new revision, whose controller runs a program of ours, is s32.h. What each line means: docs/lineup.md. One value a line, no expressions. */
#define BOX_FOLDER         "behringer-s32"
#define BOX_NAME           "S32"                           /* the model, and the first part of the name on the network */
#define BOX_SHORT_NAME     "s32a"                          /* not that of the new revision: the name of the program in the image, and of the build */
#define BOX_REVISION       "A"                             /* only this one */
#define BOX_HOST_NAME      'S', '3', '2'                   /* BOX_NAME, as the bytes in a request of DHCP (AoIP) */
#define BOX_HOST_FOUR      'S', '-', '3', '2'              /* the same in four characters (SoundGrid) */
#define BOX_INPUTS         32                              /* each with a preamp */
#define BOX_OUTPUTS        16
#define BOX_ANALOGUE       16                              /* outputs with an XLR */
#define BOX_DIGITAL        0                               /* outputs behind them, as AES3 pairs */
#define BOX_PREAMPS        "controller"
#define BOX_CHAIN          0                               /* no chain at the FPGA: the controller sets gain and 48 V when our message asks for it */
#define BOX_STEREO_LINES   8                               /* beside the two lines of 8 channels: two kinds of output board exist, and nobody knows which one a box has */
#define BOX_NO_SWITCH                                      /* no OUT switch: nothing in the original image listens to its two bits of register 0x0E, which are 0 */
#define BOX_FAULT_MUTES                                    /* bit 0 of the status word mutes the box, bit 2 keeps the controller from our messages: led.c, mcu_bus.v */
#define BOX_BUS_VERSION    "80010002"                      /* register 0x10, by which the controller knows the gateware: both original images answer it */
#define BOX_PORT           "S32 port: Rieger Gerg&#337;"   /* last line of the web page */
