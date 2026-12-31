/* Standalone wire-format peer for the shipping clock code. No network I/O. */
#include "clock.c"
#include "lead.c"
#include <assert.h>
#include <stdio.h>
#include <math.h>

device_t dev;
struct net net = {.dev=&dev};
static uint8_t sent[128], d[128], mac[6]={2,0,3,4,5,6};
static uint8_t id[10]={0,1,2,255,254,3,4,5,0,7};
static unsigned output, len, port, counts;
uint8_t *udp_data(void){return sent;}
void udp_group(uint32_t group,unsigned at,unsigned from,unsigned n){
    assert(group==GROUP_PTP && from==at);
    output=at; len=n; port=net.port; counts++;
}
static void be(uint8_t *p, uint64_t v,unsigned n){while(n){p[--n]=(uint8_t)v;v>>=8;}}
static void stamp(uint8_t *p,uint64_t ns){be(p,ns/1000000000,6);be(p+6,ns%1000000000,4);}
static uint64_t epoch=1794000000000000000ULL;
static void make(unsigned k,unsigned n,unsigned seq,int corr){
    memset(d,0,sizeof d);
    d[0]=(uint8_t)k; d[1]=2; d[3]=(uint8_t)n;
    memcpy(d+20,id,10); be(d+30,seq,2);
    be(d+8,(uint64_t)(int64_t)corr*65536u,8);
    if(k==11){d[47]=128; d[48]=6; d[49]=0x21; d[52]=128;memcpy(d+53,id,8);}
}
static void hear(unsigned n,uint64_t pos,unsigned ms){
    udp_in_t in={.data=d,.len=n,.at=d[0]?320:319,.mac=mac,.pos=pos};
    assert(!clock_packet(&in,ms));
}
static void start(unsigned rate,unsigned link){
    dev.rate=rate_find(rate); assert(dev.rate);
    dev.ptp2=1; dev.priority1=248; memcpy(dev.id,"testunit",8); memcpy(dev.mac,"MACMAC",6);
    clock_reset();clock_net(0,0,0);clock_net(1,0,0);clock_net(link,1,0);net_use(link);
    counts=0;
}
static void run(unsigned hz,int two,int ppm,unsigned link){
    start(hz,link);
    memset(dev.ptpc,0,sizeof dev.ptpc);
    double local=123456.0, err=0, worst=0;
    unsigned first=0, seq=65460;
    for(unsigned ms=1;ms<=125000;ms++){
        local+=(hz*(1.+ppm/1e6)+(double)clk.trim/16384.)/1000.;
        uint64_t here=(uint64_t)(local*65536.);
        net_use(link);
        if(ms%1000==1){make(11,64,ms/1000,0);hear(64,here,ms);}
        if(ms%250==0) {
            uint64_t ns=epoch+ms*1000000ULL;
            uint64_t arrived=here+(uint64_t)(hz*65536.*(ms%9750==0?0.000079:0.000009));
            make(0,44,seq,2000);
            if(two)d[6]=2;else stamp(d+34,ns-2000);
            hear(44,arrived,ms);
            if(two){
                make(8,44,seq+1,3000);hear(44,here,ms);
                assert(p2.pending);
                make(8,44,seq,3000);stamp(d+34,ns-5000);hear(44,here,ms);assert(!p2.pending);
            }
            seq++;
        }
        net_use(0); output=0;
        int r=clock_tick(ms,(uint32_t)local);
        assert(clk.role!=CLOCK_LEADER);
        if(r) {
            assert(r==2 && output==319 && len==44 && port==link && sent[0]==1 && sent[1]==2 && !sent[4]);
            assert(rd16(sent+2)==44 && !memcmp(sent+20,dev.id,8) && rd16(sent+28)==link+1);
            assert(sent[32]==1 && sent[33]==127);
            clock_departed(here,ms);
            net_use(link);
            make(9,54,rd16(sent+30),4000);
            stamp(d+34,epoch+ms*1000000ULL+13000);
            memcpy(d+44,sent+20,10);d[53]^=1;hear(54,here,ms);assert(follow.has_req);
            unsigned counter=4+2*link;
            assert(dev.ptpc[counter]==dev.ptpc[counter+1]+1);
            d[53]^=1;hear(54,here,ms);assert(!follow.has_req);
            assert(dev.ptpc[counter]==dev.ptpc[counter+1]);
            hear(54,here,ms); /* duplicate does not increment */
            assert(dev.ptpc[counter]==dev.ptpc[counter+1] && !dev.ptpc[counter^2]);
        }
        if(clk.locked && !first)first=ms;
        if(ms>80000){
            assert(clk.locked);
            uint32_t sec=(uint32_t)(epoch/1000000000ULL);
            uint64_t wanted=((uint64_t)(uint32_t)(sec*hz)<<16)+(uint64_t)ms*hz*65536/1000;
            int32_t diff=(int32_t)(wanted-here-((uint64_t)clk.off<<16));
            err=fabs(diff/65536.*1e6/hz);if(err>worst)worst=err;
        }
    }
    printf("PTPv2 %u Hz, %d step, %+d ppm link %c, %u requests, lock %u ms, worst after 80 s %.3f us\n",hz,two+1,ppm,65+link,counts,first,worst);
    assert(first && counts>100 && worst<15. && !memcmp(clk.gm,id,8));
    /* Leave Announce active. In one trial lose Follow_Up and in another
     * lose Delay_Resp, keeping the other clock messages flowing. */
    if(hz==48000){
        for(unsigned ms=125001; ms<=129250 && clk.locked; ms++){
            local+=(hz*(1.+ppm/1e6)+(double)clk.trim/16384.)/1000.;
            uint64_t here=(uint64_t)(local*65536.);
            net_use(link);
            if(ms%1000==1){make(11,64,ms/1000,0);hear(64,here,ms);}
            if(ms%250==0){
                make(0,44,seq++,0);d[6]=two?2:0;
                stamp(d+34,epoch+ms*1000000ULL);
                hear(44,here+(uint64_t)(hz*65536.*.000009),ms);
            }
            net_use(0);
            if(clock_tick(ms,(unsigned)local)==2)clock_departed(here,ms);
            if(!clk.locked){
                assert(ms>=128000u);
                printf("PASS loss of %s with Announce present, audio closed at %u ms\n",two?"Follow_Up":"Delay_Resp",ms);
            }
        }
        assert(!clk.locked);
    }
    /* A silent grandmaster must not turn the follower into a leader. */
    assert(!clock_tick(129001,(unsigned)local));assert(!clk.locked && clk.role==CLOCK_SEARCH);
    assert(!clock_tick(180000,(unsigned)local));assert(!clk.locked && !side[link].leads);
}
int main(void){
    setbuf(stdout,NULL);
    start(48000,0);
    for (unsigned i=0;i<4;i++) {
        follow_t servo={.has_src=1,.has_req=1,.req_seq=3};
        ptp1_msg_t resp={.kind=PTP1_DELAY_RESP,.seq=3,.sec=1};
        dev.request_pair=2*i;
        follow_msg(&servo,&resp,0,10); /* acquisition */
        assert(dev.acquiring[i]==1 && !dev.rejected[i] && !servo.b.n);
        servo.state=2; /* TRACK */
        servo.has_req=1;
        follow_msg(&servo,&resp,0,11); /* one second out of range */
        follow_msg(&servo,&resp,0,12); /* duplicate */
        assert(dev.rejected[i]==1 && !servo.b.n && dev.ptpc[2*i+1]==2);
        servo.has_req=1;resp.sec=0;
        follow_msg(&servo,&resp,0,13);
        assert(servo.b.n==1 && dev.rejected[i]==1 && dev.acquiring[i]==1);
        dev.rejected[i]=65535;servo.has_req=1;resp.sec=1;
        follow_msg(&servo,&resp,0,14);
        assert(!dev.rejected[i]);
    }
    puts("PASS v1/v2 A+B counters, acquisition, outliers, duplicates, accepted replies and wrap");
    start(48000,0);
    make(11,64,2,0);
    for(unsigned i=0;i<64;i++)hear(i,500000,2000);
    assert(!p2.valid);
    d[4]=1;hear(64,500000,2000);assert(!p2.valid);
    d[4]=0;d[1]=1;hear(64,500000,2000);assert(!p2.valid);
    d[1]=2;hear(64,500000,2000);assert(p2.valid);
    d[20]=5;d[53]=5;d[47]=200;hear(64,500000,2010);assert(clk.gm[0]==0);
    d[47]=120;hear(64,500000,2020);assert(clk.gm[0]==5);
    make(0,44,3,0);hear(44,500000,2030);assert(!p2.have_sync);
    clock_net(0,0,2031);assert(!p2.valid && !clk.locked);
    puts("PASS truncated packets, domain, version, leader ordering, wrong source and cable loss");
    for(int i=0;i<2;i++)for(int t=0;t<2;t++)run(i?48000:44100,t,t?-65:80,t);
    dev.ptp2=0;net_use(0);
    clock_tick(181000,0);clock_tick(187000,0);assert(clk.role==CLOCK_LEADER);
    dev.ptp2=1;assert(!clock_tick(187100,0));assert(!clk.locked && clk.role==CLOCK_SEARCH);
    puts("PASS PTPv1 re-entry, switch to PTPv2 forces reacquisition");
    return 0;
}
