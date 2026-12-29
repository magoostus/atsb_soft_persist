/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* mDNS answer for one name. See name.h. A file of its own because that of the SD16, mdns.c, announces an audio unit with its channels: this image has none, and must not show up in the
 * controller of an audio network. The names themselves are read and written by its dns.c. */
#include "name.h"
#include "dns.h"
#include "msg.h"
#include "net.h"
#include "stencil.h"
#include "util.h"

#define NAME      BOX_NAME ".local"
#define UDP_HEAD  8
#define SECONDS   10                     /* how long the answer may be kept: short, because the image never announces the other address that it gets when the cable moves to port B */

int name_question(const uint8_t *f, unsigned len)
{
    if (len < L4 + UDP_HEAD + DNS_HEAD || get16(f + ETH_TYPE) != 0x0008 || f[IP] != 0x45 || f[IP + 9] != PROTO_UDP || be16(f + L4 + 2) != PORT_MDNS) return 0;
    unsigned total = be16(f + IP + 2), n = be16(f + L4 + 4);
    const uint8_t *m = f + L4 + UDP_HEAD;
    if (!net.ip || (f[ETH_SRC] & 1) || total > len - IP || n < UDP_HEAD + DNS_HEAD || n > total - 20 || m[2] >> 7) return 1;
    n -= UDP_HEAD;
    unsigned at = DNS_HEAD, asked = 0;
    for (unsigned q = be16(m + 4); q && !asked; q--) {
        unsigned behind = dns_skip(m, n, at);
        if (!behind || behind + 4 > n) return 1;
        unsigned type = be16(m + behind);
        asked = (type == DNS_A || type == DNS_ANY) && dns_is(m, n, at, NAME);
        at = behind + 4;
    }
    if (!asked) return 1;
    /* One answer: the name, type A, ours alone, its time, the address. */
    static const uint8_t header[] = { STENCIL_NUMBER(2), STENCIL_NUMBER(2), STENCIL_NUMBER(2), 14, 0, 0, 0, 0, 0x84, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0 };
    static const uint8_t record[] = { 10, 0, DNS_A, 0x80, 1, 0, 0, 0, SECONDS, 0, 4, STENCIL_BYTES(4), 0 };
    unsigned l4 = UDP_HEAD + DNS_HEAD + sizeof NAME + 1 + 14;
    net_ip_head(0, GROUP_MDNS, PROTO_UDP, l4, 0x4500);
    stencil_put(header, PORT_MDNS, PORT_MDNS, l4);
    msg.n += dns_put(msg.p + msg.n, NAME);
    stencil_put(record, &net.ip);
    uint8_t *p = (uint8_t *)net.buf + L4;
    unsigned sum = net_sum(p - 8, 8 + l4, (PROTO_UDP << 8) + swap16(l4)) ^ 0xffff;
    put16(p + 6, sum ? sum : 0xffff);
    net_send(net.buf, (L4 + l4 + 3) / 4, net.buf + (L4 + l4 + 3) / 4, L4 + l4);
    return 1;
}
