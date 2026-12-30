#include "device.h"
#include "clock.h"
#include "info.h"
#include "msg.h"
#include "net.h"
#include "side.h"
#include "platform.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static void emit(unsigned id, unsigned mask, unsigned ext, unsigned pref, unsigned expected, unsigned networks) {
    uint8_t frame[40]={0xff,0xff,0,40};
    frame[24]=7; frame[25]=0x2a; frame[27]=(uint8_t)id;
    frame[33]=(uint8_t)mask; frame[35]=(uint8_t)ext; frame[36]=(uint8_t)pref;
    udp_in_t in=from(IPV4(169,254,7,50),PORT_INFO,PORT_INFO,frame,sizeof frame);
    assert(!info_request(&in,2000));
    for (unsigned i=0;i<8;i++){
        sent_n=0; assert(info_tick(2000));
        const uint8_t *d=sent[0].data;
        if(rd16(d+26)!=id-1)continue;
        assert(rd16(d+2)==sent[0].len);
        if (id==0x21){
            unsigned e=24+rd16(d+70);
            assert(e==80 && sent[0].len==(dev.ptp2?268:204));
            assert(d[39]==(dev.ptp2==1?255:254));
            assert(d[143]==2 && d[159]==3);
            assert((rd16(d+148)&2)==(networks==2?0:2));
            if(dev.ptp2){
                assert(rd16(d+24)==0x0739 && rd16(d+124)==4);
                assert(d[89]==0 && (rd16(d+90)&0x800));
                assert(d[248]==dev.priority1 && d[247]==248 && d[249]==248);
                assert(rd16(d+196)==4 && rd16(d+200)==228 && rd16(d+202)==4);
                for(unsigned i=0;i<4;i++){
                    const uint8_t *r=d+132+i*16;
                    assert(r[3]==i+1 && r[4]==1+i/2 && r[6]==1);
                    assert(rd16(d+254+4*i)==i%2);
                    assert((r[1]&2)==((i%2 && networks==1)?2:0));
                }
                assert(d[177]==(dev.ptp2==1?9:6) && d[193]==(networks==1?3:dev.ptp2==1?7:6));
                assert(!memcmp(d+220,dev.ptp2==1?clk.gm:dev.id,8));
            } else assert(rd16(d+198)==0 && rd16(d+202)==1);
            assert(rd16(d+36)==0 && d[38]==expected && dev.preferred==expected);
            assert(rd16(d+e)==0x0214 && !(rd16(d+e+10)&0x1000));
            assert(rd16(d+e+30)==1);
        } else assert(rd32(d+84)==128 && rd32(d+52)==0x50cb);
        for(unsigned k=0;k<sent[0].len;k++)printf("%02x",d[k]);
        puts("");return;
    }
    assert(0);
}
int main(void){
    uint8_t mac[6]={2,0x53,0x3d,0xa0,0x0b,0xff};
    device_init(mac, OUT_1_8); dev.rate=&rates[RATE_48]; our_ip(0,IPV4(169,254,7,9));
    for(unsigned n=1;n<=2;n++){
        our_ip(1,n==2?IPV4(172,31,2,5):0); side_told=net.ips[1];
        for (unsigned mode=0;mode<=3;mode++) {
            dev.ptp2=mode;
            clk.locked=1; clk.role=CLOCK_FOLLOWER;
            clk.ref=mode>=2?1:0; clk.v2port=1;
            memcpy(clk.gm,"testtime",8);
            clk.v2tx=mode>=2?(n==2?3:1):0;
            emit(0x61,0,0,0,0,n);
            emit(0x21,0,0,0,0,n);
            emit(0x21,1,1,1,0,n);
            emit(0x21,2,0,1,1,n);
            emit(0x21,1,1,0,1,n);
            emit(0x21,3,1,0,0,n);
            assert(dev.ptp2==mode);
        }
    }
}
