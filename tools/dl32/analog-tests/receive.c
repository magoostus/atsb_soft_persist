/* Appended to the test_rx.c includes and plays() helper by run.sh. */
extern unsigned offsets[8],changes[8];
static unsigned offset(unsigned out)
{
    unsigned actual=rx_playout(out);
    if(actual)assert(actual==offsets[rx_out[out].flow]);
    return actual;
}
int main(void)
{
    world_reset(10);
    unit_t *a=world_unit(0,"Fast",1), *b=world_unit(1,"Group",2), *c=world_unit(2,"Slow",3);
    a->fpp="4,4"; a->latency_ns=250000;
    b->bundle=32; b->group=IPV4(239,255,201,92); b->latency_ns=0;
    c->latency_ns=2000000;
    dev.latency_ns=250000;
    world_run(100);
    assert(!offset(0));
    world_patch(0,"01","Fast"); world_run(1500);
    unsigned first=rx_out[0].flow;
    assert(plays(0,a,1) && offset(0)==12 && rx_flow[first].samples==4);
    world_patch(1,"01","Group"); world_run(1500);
    assert(plays(0,a,1) && plays(1,b,1) && offset(1)==48 && offset(0)==12 && world_group(1+rx_out[1].flow)==b->group);
    world_patch(2,"01","Slow"); world_run(1500);
    assert(plays(2,c,1) && offset(2)==96 && offset(1)==48 && offset(0)==12);
    world_patch(2,0,0);world_run(500);assert(offset(1)==48 && offset(0)==12 && !offset(2));
    world_patch(1,0,0);world_run(500);assert(offset(0)==12 && !offset(1));
    assert(rx_out[0].flow==first && changes[first]==1);
    a->latency_ns=2000000;
    world_patch(3,"02","Fast");world_run(1500);
    assert(plays(3,a,2) && offset(3)==96 && offset(0)==12 && changes[first]==1 && rx_out[3].flow!=first);
    world_patch(3,0,0);world_run(500);a->latency_ns=250000;
    dev.latency_ns=500000;world_run(1500);
    assert(plays(0,a,1) && offset(0)==24 && rx_flow[rx_out[0].flow].samples==8);
    dev.latency_ns=1000000;world_run(1500);
    assert(plays(0,a,1) && offset(0)==48 && rx_flow[rx_out[0].flow].samples==16);
    a->fpp="16,16";dev.latency_ns=250000;world_run(1500);
    assert(plays(0,a,1) && offset(0)==24 && rx_flow[rx_out[0].flow].samples==16);
    dev.latency_ns=5000000;world_run(1500);assert(offset(0)==240);
    printf("OK independent RX 12/48/96 samples, unchanged fast register, different delay from same host, 4/8/16 FPP, 16 FPP floor and 5 ms.\n");
    /* Same transmitter and channel, different advertised minimum each time.
     * All eight places must keep their own offset. A ninth compatible route
     * can still join. An incompatible one is refused without disturbing audio. */
    world_reset(88);
    a=world_unit(0,"Mixer",1);
    a->fpp="16,16";
    dev.latency_ns=1000000;
    for(unsigned i=0;i<8;i++) {
        a->latency_ns=1000000+i*250000;
        world_patch(i,"01","Mixer");world_run(1500);
        assert(plays(i,a,1) && offset(i)==48+12*i);
    }
    assert(world_flows(a)==8);
    world_patch(8,"01","Mixer");world_run(1500);
    assert(plays(8,a,1) && rx_out[7].flow==rx_out[8].flow);
    a->latency_ns=3000000;
    world_patch(9,"01","Mixer");world_run(1500);
    assert(rx_fpp(9)==0 && rx_fpp(0)==16);
    assert(dev.failure[0]==WHY_NO_RX && dev.failure[1]==512 && !dev.failure[2] && dev.failure[3]==1);
    assert(dev.rxmon[0] && rx_out[9].why==WHY_NO_RX);
    for(unsigned i=0;i<8;i++) assert(plays(i,a,1) && offset(i)==48+12*i);
    world_patch(0,0,0);world_run(10000);
    assert(plays(9,a,1) && offset(9)==144);
    puts("PASS full receive table, compatible join, no-slot counter, recovery");
    world_reset(89);
    a=world_unit(0,"Full",1);
    dev.uptime_s=185;
    a->refuse=0x0315;
    world_patch(15,"01","Full");world_run(1500);
    assert(dev.failure[0]==WHY_NO_TX && dev.failure[1]==32768 && dev.failure[2]>=1 &&
           dev.failure[2]<=8 && dev.failure[3]==1 && dev.failure[4]==0x0315 && dev.failed_at==185);
    a->refuse=0;world_run(15000);
    assert(plays(15,a,1) && dev.failure[0]==WHY_NO_TX && dev.failed_at==185);
    puts("PASS sender refusal, output 16, local flow, port, raw result and retained uptime after recovery");
}
