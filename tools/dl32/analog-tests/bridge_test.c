#include <stdlib.h>
/* Drive the exact firmware entry points with production timeouts. */
#define main follower_checks
#include "ptp.c"
#undef main
static unsigned link_id, rate, sync1, sync2, ann, requests, qual;
static unsigned char v1id[8]={0x10,1,2,3,4,5,0,1};
static uint64_t now_ns, at, last_tx, last_fu;
static uint16_t last_seq;
static void rx1(unsigned n,unsigned ms,unsigned udp) {
    udp_in_t in={.data=d,.len=n,.at=udp,.mac=mac,.pos=at};
    assert(!clock_packet(&in,ms));
}
static void upstream(unsigned which,unsigned ms,unsigned bias) {
    net_use(link_id);
    uint64_t t=now_ns+bias;
    if(which==1){
        unsigned n=ptp1_write(d,PTP1_SYNC,v1id,ms/250,t/1000000000,t%1000000000,0);
        d[PTP1_ITS_STRATUM]=0x99;
        rx1(n,ms,319);
        n=ptp1_write(d,PTP1_FOLLOW_UP,v1id,ms/250,t/1000000000,t%1000000000,0);
        rx1(n,ms,320);
    }else{
        if(ms%1000==0 || !p2.valid){make(11,64,ms/1000,0);hear(64,at,ms);}
        make(0,44,ms/250+65334,0);
        d[6]=2;hear(44,at,ms);
        make(8,44,ms/250+65334,0);stamp(d+34,t);hear(44,at,ms);
    }
}
static void drain(unsigned ms,unsigned sources,int replies) {
    for(int j=0;j<=16;j++){
        assert(j<16);
        net_use(0);output=0;
        int r=clock_tick(ms,(uint32_t)(at>>16));
        if(!r) return;
        assert(port==link_id);
        uint64_t departure=at+12345;
        if(r==2) clock_departed(departure,ms);
        net_use(port);
        unsigned seq=rd16(sent+30);
        if(sent[1]==2) {
            assert(rd16(sent+2)==len && sent[4]==0 && !memcmp(sent+20,dev.id,8));
            assert(rd16(sent+28)==port+1 && (output==319)==(r==2));
            switch(sent[0]){
            case 1:
                assert(len==44 && p2.valid && p2.have_sync);
                if(!replies || !(sources&2))break;
                if(clk.ref!=2)qual++;
                make(9,54,seq,0);
                stamp(d+34,now_ns+(uint64_t)(12345.*1e9/rate/65536.));
                memcpy(d+44,sent+20,10);
                hear(54,at,ms);break;
            case 11:
                assert(len==64 && !sent[7] && !memcmp(sent+53,dev.id,8) && rd16(sent+61)==0);
                assert(sent[47]==dev.priority1 && sent[52]==248 && sent[48]==248 && sent[32]==5);ann++;break;
            case 0:
                assert(len==44 && sent[6]==2 && sent[33]==254 && r==2);
                assert(!last_tx);last_tx=departure;last_seq=seq;break;
            case 8:{
                uint32_t sec, ns;
                lead_time(last_tx,&sec,&ns);
                assert(last_tx && seq==last_seq && rd32(sent+36)==sec && rd32(sent+40)==ns && sent[32]==2);
                if(ms>80000 && ms<148000){
                    int64_t diff=(int64_t)((uint64_t)sec*1000000000+ns-now_ns);
                    assert(llabs(diff)<25000);
                }
                last_tx=0;last_fu=ms;sync2++;break;
            }
            default:assert(0);
            }
        }else{
            assert(rd16(sent)==1);
            if(sent[32]==1){
                if(!(sources&1))continue;
                ptp1_msg_t req={0};memcpy(req.source,sent+22,8);req.seq=seq;
                uint64_t t=now_ns+(uint64_t)(12345.*1e9/rate/65536.);
                unsigned n=ptp1_write(d,PTP1_DELAY_RESP,v1id,seq,t/1000000000,t%1000000000,&req);
                rx1(n,ms,320);requests++;
            }else if(sent[32]==2){
                uint64_t t=(uint64_t)rd32(sent+44)*1000000000+rd32(sent+48);
                if(ms>80000 && ms<148000)assert(llabs((int64_t)(t-now_ns))<25000);
                sync1++;
            }else assert(sent[32]==0);
        }
    }
}
static void reply_checks(unsigned ms) {
    net_use(link_id);
    make(1,44,0xabcd,377);
    udp_in_t in={.data=d,.len=44,.at=319,.mac=mac,.pos=at};
    assert(clock_packet(&in,ms)==1);
    assert(len==54 && output==320 && sent[0]==9 && sent[32]==3);
    assert(!memcmp(sent+44,id,10) && rd16(sent+30)==0xabcd && !memcmp(sent+8,d+8,8));
    uint32_t sec,ns;lead_time(at,&sec,&ns);
    assert(rd32(sent+36)==sec && rd32(sent+40)==ns);
    in.len=43;assert(!clock_packet(&in,ms));
    in.len=44;d[4]=3;assert(!clock_packet(&in,ms));d[4]=0;
    memcpy(d+20,dev.id,8);assert(!clock_packet(&in,ms));
    in.len=ptp1_write(d,PTP1_DELAY_REQ,v1id,83,0,0,0);
    assert(clock_packet(&in,ms)==1 && output==320 && !memcmp(sent+50,v1id,8) && rd16(sent+58)==83);
}
static void trial(unsigned hz,unsigned priority,unsigned link,int ppm){
    start(hz,link);dev.ptp2=priority;clock_reset();rate=hz;link_id=link;
    memset(dev.ptpc,0,sizeof dev.ptpc);
    sync1=sync2=ann=requests=qual=last_tx=last_fu=0;
    double local=123456.0;
    unsigned first=0,steps0=0,off0=0,hold=0,initial=priority==3?2:1,other=3-initial;
    for(unsigned ms=1;ms<=151000;ms++){
        local+=(hz*(1.+ppm/1e6)+(double)clk.trim/16384.)/1000.;
        at=(uint64_t)(local*65536.);
        now_ns=epoch+ms*1000000ULL;
        unsigned sources=ms<85000 ? initial : ms<90000?3 : ms<99000?other : ms<111000?0 : ms<121000?initial : ms<131000?3 : ms<141000?2:ms<150000?0:initial;
        int replies=ms<132000 || ms>=139000;
        if(ms%250==0){
            if(sources&1)upstream(1,ms,ms>=150000?2000000000:0);
            if(sources&2)upstream(2,ms,ms>=150000?2000000000:0);
        }
        drain(ms,sources,replies);
        if(!first && clk.locked){first=ms;off0=clk.off;steps0=clk.steps;}
        if(ms>=80000 && ms<150000) {
            assert(first && clk.locked && clk.off==off0 && clk.steps==steps0);
            if(clk.hold)hold++;
        }
        if(ms==84000){
            assert(clk.ref==initial);
            assert(initial==2?(sync1>100 && !sync2):(sync2>100 && ann>25 && !sync1));
        }
        if(ms==89000 || ms==129000)assert(clk.ref==initial && clk.split && !clk.v1tx && !clk.v2tx);
        if(ms==94500)assert(clk.ref==other && !clk.split);
        if(ms==105000){
            assert(clk.hold && !clk.ref && clk.role==CLOCK_LEADER && clk.v1tx && clk.v2tx);
            reply_checks(ms);
        }
        if(ms==119000)assert(clk.ref==initial && !clk.hold);
        if(ms==138000)assert(clk.hold && clk.v1tx && !clk.v2tx);
        if(ms==140750)assert(clk.ref==2 && !clk.hold);
        if(ms==147000)assert(clk.hold && clk.v2tx && clk.v1tx);
    }
    assert(!clk.locked && first<60000 && hold>15000 && qual && requests && last_fu);
    for (unsigned v=0;v<2;v++) {
        unsigned n=v*4+link*2;
        assert(dev.ptpc[n] && dev.ptpc[n+1] && dev.ptpc[n]>=dev.ptpc[n+1]);
        assert(!dev.ptpc[n^2] && !dev.ptpc[(n^2)+1]);
    }
    printf("PASS %u Hz %c %+d ppm, v%u preferred, lock %u ms, v1/v2 pairs %u/%u, %u ms hold, no steps or unlock from 80 to 150 s, 2 s jump gated\n",hz,link+'A',ppm,initial,first,sync1,sync2,hold);
}
static void cold_to_external(unsigned protocol) {
    start(48000,0);dev.ptp2=protocol+1;clock_reset();link_id=0;rate=48000;
    double local=0.0;
    uint32_t shift=0,steps0=0;
    int32_t highest=0;
    for(unsigned ms=1;ms<=59000;ms++){
        local+=(48000.+(double)clk.trim/16384.)/1000.;
        at=(uint64_t)(local*65536.);
        /* Local leader began at second 1 when 3101 ms elapsed. Provide
         * a new aligned reference running 40 microseconds ahead. */
        now_ns=1000000000ULL+(uint64_t)ms*1000000ULL-3101000000ULL+40000;
        unsigned sources=(ms>=5000 && ms<=50000)?protocol:0;
        if(sources && ms%250==0)upstream(protocol,ms,0);
        drain(ms,sources,1);
        if(ms==4500) {
            assert(clk.role==CLOCK_LEADER && clk.locked);
            shift=clk.off;steps0=clk.steps;
        }
        if(ms>=4500)assert(clk.locked && clk.steps==steps0 && clk.off==shift);
        if(clk.trim>highest)highest=clk.trim;
        if(ms==49000){
            assert(clk.ref==protocol && highest>0 && abs(clk.err)<16000);
            printf("PASS local leader to v%u with 40 us phase offset, peak adjustment %.2f ppm, residual %.3f us at 49 s\n",protocol,highest/786.432,clk.err/65536.*1e6/rate);
        }
    }
    assert(clk.hold && clk.role==CLOCK_LEADER);
}

/* Keep v1 up throughout. A better v2 GM arrives, departs and returns.
 * On equal timebases the change must not step the sample timeline. */
static void v2_first(unsigned link) {
    start(48000,link);dev.ptp2=3;clock_reset();rate=48000;link_id=link;
    sync1=sync2=ann=requests=qual=last_tx=last_fu=0;
    unsigned steps=0;
    for(unsigned ms=1;ms<125000;ms++){
        unsigned sources=ms<66000 || (ms>=79000 && ms<93000) ? 1 : 3;
        at=((uint64_t)ms*48+123456)<<16;
        now_ns=epoch+ms*1000000ULL;
        if(ms==103000)dev.priority1=64;
        if(ms==115000)dev.priority1=248;
        if(!(ms%250)){
            upstream(1,ms,0);
            if(sources&2)upstream(2,ms,0);
        }
        drain(ms,sources,1);
        if(ms==65000) {
            assert(clk.ref==1 && clk.locked && !clk.v1tx && clk.v2tx==(1u<<link) && sync2 && ann);
            steps=clk.steps;
        }
        if(ms>=65000) assert(clk.locked && clk.steps==steps && !dev.preferred);
        if(ms==74000 || ms==99000 || ms==123000)
            assert(clk.ref==2 && clk.split && !clk.v2tx && !clk.v1tx);
        if(ms==88000 || ms==112000)
            assert(clk.ref==1 && !clk.split && clk.v2tx==(1u<<link) && !clk.v1tx);
    }
    printf("PASS %c v2-first, v1 in/v2 out, v2 GM joins, leaves, returns, local Priority 1 64 wins then 248 yields, v1 preference unchanged, no clock steps with aligned sources\n",link+'A');
}

int main(void){
    setbuf(stdout,0);
    for(int i=0;i<2;i++)for(int j=0;j<2;j++)trial(i?48000:44100,2+j,i^j,i?54:-66);
    v2_first(0); v2_first(1);
    cold_to_external(1);cold_to_external(2);
    start(48000,0);dev.ptp2=3;clock_reset();
    link_id=0;rate=48000;
    for(unsigned ms=0;ms<=10000;ms++){
        at=(uint64_t)(ms+1)*48<<16;
        now_ns=epoch+ms*1000000ULL;
        if(ms%250==0)upstream(2,ms,0);
        drain(ms,2,0);
        assert(!clk.locked && !clk.v1tx && !clk.v2tx && clk.role==CLOCK_SEARCH);
    }
    puts("PASS no false cold start during 10 s of Announce and Sync without delay replies");
    start(48000,0);dev.ptp2=3;clock_reset();
    clock_net(1,1,0);
    for(unsigned ms=0;ms<=3500;ms++){
        for(int j=0;j<12;j++){
            int r=clock_tick(ms,ms*48);
            if(!r)break;
            if(r==2)clock_departed((uint64_t)ms*48<<16,ms);
        }
        if(ms<3100)assert(!clk.locked);
    }
    assert(clk.role==CLOCK_LEADER && !clk.hold && clk.v2tx==3 && clk.v1tx==3);
    clock_net(0,0,3501);clock_tick(3501,3501*48);
    assert(clk.locked && clk.v2tx==2 && clk.v1tx==2);
    puts("PASS dual-port cold election, independent TX masks and link removal");
}
