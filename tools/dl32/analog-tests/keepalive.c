/* Copyright (c) 2026 ATSB contributors
 * Keepalives are enabled from startup. The test uses the same board flags.
 * Measure network model arrival gaps, not analog performance. */
#define main test_suite_main
#include "test_rx_two.c"
#undef main
#ifndef BOX_LIFE_ON_BOTH
#error "A+B unicast keepalives must be permanent on the DL32"
#endif
int main(void)
{
    const unsigned rates[] = {48000,44100};
    for (unsigned hz=0; hz<2; hz++) for (unsigned model=0; model<3; model++) {
        world_hz=rates[hz];
        unsigned longest=0;
        for (unsigned seed=60;seed<80;seed++) {
            unit_t *a=begin(seed);
            if (!model) { a->anew=400; a->patience=800; }
            if (model==2) a->life_on_a=1;
            world_patch(0,"01","Mixer");
            world_run(3000+(seed-60)*37);
            assert(plays(0,a,1) && rx_ways(0)==3);
            assert(world.alive_b && world.alive_signs > world.alive_b);
            unsigned attempts=dev.rxmon[2];
            world.gap=0;
            world_cable(SIDE_A,0);
            world_run(15000);
            if (world.gap>longest) longest=world.gap;
            assert(!world.wrong && plays(0,a,1));
            if (model!=2) assert(dev.rxmon[2]==attempts);
            world_cable(SIDE_A,1);
            world_run(5000);
            assert(plays(0,a,1) && rx_ways(0)==3);
        }
        if (model!=2) assert(!longest);
        printf("%u Hz %s A+B max gap %u ms, 20 scenes\n",world_hz,
            !model?"restarts on request":model==1?"normal":"needs new start",longest);
    }
    return 0;
}
