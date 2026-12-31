/* Use the project's controller model for session changes, no software control
 * request to create the initial 4 x 8 multicast groups. Start with either port. */
int main(int argc, char **argv)
{
    static const uint8_t mac[6] = {2,0x53,0x3d,0xa0,0x0b,0xff};
    (void)find; (void)names; (void)said; (void)argv;
    unsigned side=argc>1;
    device_init(mac, OUT_1_8);
    aud_hook=audio;
    dev.rate=&rates[RATE_48];
    our_ip(0,0); our_ip(1,0);
    txflow_boot();
    for(unsigned i=0;i<8;i++) assert(!txflow[i].slots);
    our_ip(side,OUR_IP);txflow_boot();
    memset(req,0,sizeof req); put(0,0x2729,2); put(6,0x1000,2);
    assert(arc(10)==MSG_OK && rd16(sent[0].data+10)==0x0031);
    put(6,0x1001,2); memcpy(req+10,"Stage15",8);
    assert(arc(18)==MSG_OK && !strcmp(dev.name,"Stage15"));
    puts("PASS Controller unit rename capability and ARC write");
    uint32_t dest[4];
    for(unsigned bank=0;bank<4;bank++){
        unsigned i=7-bank;
        assert(hw[i].slots==8 && hw[i].samples==16 && txflow[i].group);
        assert(tx_min_ns(&txflow[i])==1000000);
        assert(txflow[i].plays==1u<<side);
        for(unsigned j=0;j<8;j++) {
            unsigned pos=0,ch=8*bank+j+1;
            assert(hw[i].input[j]==ch && txflow_group_of(ch,&pos)==i+1 && pos==j+1);
        }
        assert(txflow[i].port==4321);
        dest[bank]=txflow[i].ip;
        for(unsigned j=0;j<bank;j++)assert(dest[bank]!=dest[j]);
    }
    assert(8*txflow_bytes(side)==44064000);
    assert(!txflow_bytes(1-side));
    txflow_boot();
    our_ip(side,0);txflow_reset();txflow_boot();assert(!txflow_bytes(side));
    our_ip(0,OUR_IP);txflow_reset();txflow_boot();
    assert(8*txflow_bytes(0)==44064000);
    dev.rate=&rates[0];txflow_reset();txflow_boot();
    for(unsigned bank=0;bank<4;bank++)assert(txflow[7-bank].ip==dest[bank] && hw[7-bank].slots==8);
    dev.rate=&rates[RATE_48];txflow_reset();
    uint8_t ch[8]={25,26,27,28,29,30,31,32};
    assert(TX_SLOTS_ALL==48 && TX_FLOWS==8 && TX_CHANNELS==32);
    const uint32_t host=IPV4(169,254,7,60);
    fpp=3; assert(start(ch,4,host,14336)==0x0301);
    fpp=4;
    for(unsigned i=0;i<3;i++){
        assert(start(ch,4,host,14336+i)==MSG_OK);
        assert(hw[i].samples==4 && hw[i].slots==4 && tx_min_ns(&txflow[i])==250000);
    }
    assert(8*txflow_bytes(0)==79488000);
    assert(start(ch,4,host,14339)==0x0315);
    assert(8*txflow_bytes(0)==79488000);
    for(fpp=8;fpp<=16;fpp*=2){
        for(unsigned i=0;i<4;i++){
            assert(start(ch,4,host,14336+i)==MSG_OK);
            assert(hw[i].samples==fpp && hw[i].slots==4);
            assert(tx_min_ns(&txflow[i])==(fpp==8 ? 500000u : 1000000u));
        }
        assert(8*txflow_bytes(0)==(fpp==8?76896000u:69696000u));
        assert(start(ch,1,host,14340)==0x0315);
        assert(start(ch,5,host,14339)==0x0315);
    }
    fpp=16; txflow_reset();
    for(unsigned i=0;i<2;i++)assert(start(ch,8,host,14336+i)==MSG_OK);
    assert(start(ch,1,host,14338)==0x0315);
    txflow_reset();
    unsigned times[]={250000,500000,1000000,2000000,4000000,5000000,125000};
    for(unsigned i=0;i<7;i++){
        memset(req,0,sizeof req);put(0,0x2809,2);put(6,0x1101,2);
        put(10,0x0101,2);put(12,i%2?0x8301:0x8205,2);put(14,16,2);put(16,times[i],4);
        if(i<6)assert(arc(20)==MSG_OK && dev.latency_ns==times[i]);
        else assert(arc(20)!=MSG_OK && dev.latency_ns==5000000);
    }
    printf("OK 4/8/16 FPP, rejection below 4, 48-slot, flow and bandwidth limits, 6 ARC settings and invalid value.\n");
    assert(end(5)==MSG_OK);
    txflow_reset();txflow_boot();
    assert(!txflow[4].slots && 8*txflow_bytes(0)==33048000);
    assert(start(ch,1,IPV4(169,254,7,60),14336)==MSG_OK);
    assert(make(5,ch,8)==MSG_OK && 8*txflow_bytes(0)==44064000);
    txflow_group_end(0);txflow_reset();txflow_boot();assert(!txflow_bytes(0));
    printf("OK %c first, four 8-channel boot groups, 44.064 Mb/s at 48k, 44.1k reconfigure, reconnect, unicast limit, delete, replace and clear.\n",'A'+side);
}
