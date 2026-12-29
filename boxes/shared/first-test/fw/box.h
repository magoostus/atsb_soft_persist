/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The boxes that the test image is made for: how the image calls itself, in every place where somebody could take one for the other. All else is the same for them. The Makefile chooses
 * with BOX.
 *
 * Included before all others (shadow.h), so it takes the place of boxes/behringer-sd16/aoip/fw/box.h, whose guard it has. */
#ifndef BOX_H
#define BOX_H

/* BOX_NAME: on the network, in the list of the router and, with .local behind it, in a browser; ../../lattice/check/whose_image.py looks for it in a finished image. BOX_HOST_NAME: the same
 * as the bytes in a request of DHCP. BOX_TITLE: on the page.
 * MODE_BYTE: third byte of our address, on port B with its two lowest bits changed: no other firmware of a box has it, and two test images do not share it.
 * CHAIN_SHOULD: what the page says beside the length of the preamp chain. */
#ifdef BOX_SD8_B
#define BOX_TITLE      "Behringer SD8, revision B"
#define BOX_NAME       "SD8-B-TEST"
#define BOX_HOST_NAME  'S', 'D', '8', '-', 'B', '-', 'T', 'E', 'S', 'T'
#define MODE_BYTE      0x51
#define CHAIN_SHOULD   ", 72 expected"
#elif defined BOX_SD16_B
#define BOX_TITLE      "Behringer SD16, revision B"
#define BOX_NAME       "SD16-B-TEST"
#define BOX_HOST_NAME  'S', 'D', '1', '6', '-', 'B', '-', 'T', 'E', 'S', 'T'
#define MODE_BYTE      0x55
#define CHAIN_SHOULD   ", 144 expected"
#elif defined BOX_DL8_B
#define BOX_TITLE      "Midas DL8"
#define BOX_NAME       "DL8-B-TEST"
#define BOX_HOST_NAME  'D', 'L', '8', '-', 'B', '-', 'T', 'E', 'S', 'T'
#define MODE_BYTE      0x59
#define CHAIN_SHOULD   ", not known what it should be: please report it"
#elif defined BOX_DL32_A
#define BOX_TITLE      "Midas DL32, revision A"
#define BOX_NAME       "DL32-A-TEST"
#define BOX_HOST_NAME  'D', 'L', '3', '2', '-', 'A', '-', 'T', 'E', 'S', 'T'
#define MODE_BYTE      0x35
#define CHAIN_SHOULD   ""
#elif defined BOX_S32_A
#define BOX_TITLE      "Behringer S32, revision A"
#define BOX_NAME       "S32-A-TEST"
#define BOX_HOST_NAME  'S', '3', '2', '-', 'A', '-', 'T', 'E', 'S', 'T'
#define MODE_BYTE      0x31
#define CHAIN_SHOULD   ""
#else
#error "BOX is sd8-b, sd16-b, dl8-b, s32-a or dl32-a"
#endif
#define BOX_NAME_LEN   (sizeof BOX_NAME - 1)
#define BOX_INPUTS     32                /* the shared headers want these four; nothing here uses them */
#define BOX_OUTPUTS    16
#define BOX_ANALOGUE   16
#define BOX_RATES      2

#endif
