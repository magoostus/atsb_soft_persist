#include "device.h"
#include "clock.h"
#include "info.h"
#include "msg.h"
#include "net.h"
#include "side.h"
#include "hal.h"
#include "platform.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static void inspect(unsigned type,unsigned ms) {
 uint8_t frame[40]={255,255,0,40}; frame[24]=7;frame[25]=42;frame[27]=type+0u;
 udp_in_t in=from(IPV4(169,254,1,7),PORT_INFO,PORT_INFO,frame,sizeof frame);
 assert(!info_request(&in,ms));
 for(unsigned q=0;q<6;q++){
  sent_n=0;assert(info_tick(ms));
  const uint8_t *d=sent[0].data;
  if(rd16(d)==0xfffe){
    assert(rd16(d+48)==52 && rd16(d+64)==2);
    continue;
  }
  if(rd16(d+26)!=(type==0x13?0x11:0x20))continue;
  printf("time=%u via=%u used=%u status=%u advertised=%u type=%02x len=%u data=",ms,net.port,side_b_used,side_state(1),!!side_told,rd16(d+26),sent[0].len);
  for(unsigned j=0;j<sent[0].len;j++)printf("%02x",d[j]);
  puts("");return;
 }
 assert(0);
}
int main(void){
 uint8_t mac[6]={2,0x53,0x3d,0xa0,0x0b,0xff};device_init(mac, OUT_1_8);dev.rate=&rates[RATE_48];
 our_ip(0,IPV4(169,254,1,9));our_ip(1,IPV4(172,31,2,5));clk.role=CLOCK_FOLLOWER;clk.locked=1;
 for(unsigned ms=0;ms<=15200;ms++){
    if(ms==8000)our_ip(1,0);
    if(ms==9000)our_ip(1,IPV4(172,31,2,5));
    if(ms==13200)our_ip(0,0);
    if(ms==14200)our_ip(0,IPV4(169,254,1,9));
    unsigned links=(ms>=8000 && ms<9000?1:ms>=13200 && ms<14200?2:3);
    side_step(links|(ms==4000?ST_RX_B:0),ms>=14700,ms);
    if(ms==3500||ms==7100||ms==8200||ms==9400||ms==12800||ms==13600||ms==15100) {
       for(unsigned i=!net.ips[0];i<=side_b_used;i++){net_use(i);inspect(0x13,ms);inspect(0x21,ms);}net_use(0);
    }
 }
}
