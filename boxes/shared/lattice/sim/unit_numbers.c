/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The Ethernet addresses of all Lattice boxes, by the program's own mode_mac() from the numbers that unit_number_tb.v prints: "<box>-<kind> <unit> <number>" a line, unit 1 of each first.
 * Two units may never have the same address, whatever box, kind of firmware and unit they are. The third byte says the kind only roughly (a DL32 with SoundGrid has that of AoIP), so the
 * last three alone must differ. Between the units that were simulated the numbers are counted on, which those units confirm. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "mode.h"

#define MAX 4096
static struct { uint32_t tail; char who[40]; } all[MAX];

static uint32_t tail_of(unsigned mode, unsigned long long number, char *text)
{
    uint8_t m[6];
    mode_mac(m, mode, (uint32_t)number, (uint32_t)(number >> 32));
    sprintf(text, "%02x:%02x:%02x:%02x:%02x:%02x", m[0], m[1], m[2], m[3], m[4], m[5]);
    return (uint32_t)m[3] << 16 | (uint32_t)m[4] << 8 | m[5];
}

int main(void)
{
    char who[32], base_of[32] = "", text[24];
    unsigned long long number, base = 0;
    int unit, n = 0, wrong = 0, lines = 0;
    while (scanf("%31s %d %llx", who, &unit, &number) == 3) {
        unsigned mode = !strstr(who, "soundgrid") ? 0x3d : strncmp(who, "dl32", 4) ? 0x3b : 0x3d;     /* on 1-8 and 9-16 */
        lines++;
        tail_of(mode, number, text);
        printf("%-16s unit %3d  number %015llx  %s\n", who, unit, number, text);
        if (unit == 1) {
            base = number; strcpy(base_of, who);
            for (int u = 1; u <= 255 && n < MAX; u++, n++) { all[n].tail = tail_of(mode, base + u - 1, text); sprintf(all[n].who, "%s unit %d", who, u); }
        } else if (strcmp(who, base_of) || number != base + unit - 1) { printf("FAILED: %s, unit %d is not counted on from unit 1\n", who, unit); wrong++; }
    }
    for (int i = 0; i < n; i++) for (int k = 0; k < i; k++) if (all[i].tail == all[k].tail && wrong++ < 5) printf("FAILED: the same address: %s and %s\n", all[k].who, all[i].who);
    if (n != 12 * 255 || lines != 36) { printf("FAILED: %d units of %d boxes and kinds expected, %d found\n", 12 * 255, 12, n); wrong++; }
    if (!wrong) printf("OK addresses: %d units, all different\n", n);
    return wrong != 0;
}
