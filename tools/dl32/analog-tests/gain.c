#include "sg.h"
#include "sg_gain.h"
#include "sg_mute.h"
#include <stdio.h>
#include <assert.h>
static unsigned levels[48], dirty, writes;
static int taken=1;
void con_putc(char c){(void)c;}
void sg_level(unsigned ch,unsigned level){
    assert(ch<48);
    if(ch<32) { assert(level==0 || level==8192); writes++; }
    levels[ch]=level;
}
void sg_preamp_changed(void){dirty++;}
int sg_preamp_taken(void){return taken;}
static unsigned st[32];
static void verify(void){
    uint32_t w[15]; sg_preamp_msg(w);
    for(unsigned j=0;j<32;j++){
        unsigned msg=(w[2+j/4]>>(8*(j%4)))&255;
        assert(msg==(st[j]|((sg_phantom()>>j&1)<<7)));
        assert(sg_gain_relay(j)==st[j] && sg_gain_asked(j)==st[j]*5+1);
    }
}
int main(void){
    unsigned ms=0;
    for(unsigned c=0;c<32;c++){st[c]=1;levels[c]=8192;}
    verify();
    for(unsigned c=0;c<32;c++){
        for(unsigned i=0;i<=126;i++){
            unsigned before=dirty;
            sg_gain_want(c,i); sg_mute_tick(ms);sg_gain_tick(ms++);
            if(i<=96 && i%5==1) st[c]=(i-1)/5; else assert(dirty==before);
            verify();
        }
    }
    assert(writes==0);
    puts("All 4064 internal gain requests tested, 640 physical codes, zero input level writes.");
    for(unsigned c=0;c<32;c++){
        for(int on=1;on>=0;on--){
            sg_phantom_set(c,on);
            verify(); taken=0;
            for(int j=0;j<30;j++){sg_mute_tick(ms++);assert(levels[c]==0);}
            st[c]=on ? 0 : 19;
            sg_gain_want(c,st[c]*5+1);verify();taken=1;
            for(int j=0;j<1000;j++){sg_mute_tick(ms++);assert(levels[c]==0);}
            sg_mute_tick(ms++);assert(levels[c]==8192);
        }
    }
    assert(!sg_phantom() && writes==128);
    puts("All 32 channels muted on both 48 V transitions and restored unity after gain changes during mute.");
}
