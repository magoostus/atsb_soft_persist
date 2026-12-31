// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// DL32 PLL8 extensions by the ATSB soft persistence fork.
/* DL32 B, opt-in regenerated clock bridge. Included by clock.c.
 * Only one parent controls the sample clock. Both publishers use the same
 * sample timeline and the actual MAC departure timestamp. The v2 domain
 * uses arbitrary timescale, without claims of UTC or traceability.
 * One bridge per LAN pair. This is a constrained multicast profile. */
#ifndef BR_LISTEN_MS
#define BR_LISTEN_MS 3100u
#endif
#ifndef BR_SYNC_MS
#define BR_SYNC_MS 250u
#endif
#ifndef BR_ANN_MS
#define BR_ANN_MS 1000u
#endif
#ifndef BR_GONE_MS
#define BR_GONE_MS SILENCE_MS
#endif
#define BR_PROBE 5u
static struct br_port {
    uint32_t start, v1, ann, timeout, next_sync, next_ann;
    uint16_t seq;
    uint8_t pending, complete, published, up, busy;
    uint64_t stamp;
} br[NET_PORTS];
static uint16_t br_seq[NET_PORTS][2];
static uint8_t parent[10];
static uint32_t last_good;
static uint8_t br_latched;

static void bridge_clear(void)
{
    memset(br,0,sizeof br);
    clk.ref = clk.hold = clk.uplink = clk.v1tx = clk.v2tx = clk.split = br_latched = 0;
}

/* Link events only invalidate the matching port. Avoid clock_reset while
 * we have time to keep. Re-qualify sources before leading a new link. */
static void bridge_net(unsigned i,uint32_t ms)
{
    memset(&br[i],0,sizeof br[i]);
    br[i].start = ms;
    br[i].up = side[i].up;
    clk.v1tx &= ~(1u<<i);
    clk.v2tx &= ~(1u<<i);
    if (p2.valid && i==p2.port) { p2.valid=0; memset(clk.gm,0,8); }
    if (!side[0].up && !side[1].up) away=ms;
    if (side[i].up && !side[i^1].up && ms-away>AWAY_MS && clk.locked) clock_reset();
}

static int br_v1(unsigned i,uint32_t ms)
{
    return side[i].up && br[i].complete && ms-br[i].v1 < BR_GONE_MS;
}
static int br_v2(uint32_t ms)
{
    return p2.valid && p2.have_sync && ms-p2.latest < BR_GONE_MS &&
           ms-p2.ann < p2.timeout && p2.answered && ms-p2.answer <= 4*p2.spacing;
}
static int br_one(uint32_t ms)
{
    if (!br_v1(0,ms)) return br_v1(1,ms) ? 1 : -1;
    return br_v1(1,ms) && lower(&side[1].best,&side[0].best) ? 1 : 0;
}

/* A low-priority local GM. The same quality bytes go into Announce.
 * Never assume that our local oscillator is UTC disciplined. */
static const uint8_t quality_tail[5] = {248,0xfe,0xff,0xff,248};
/* Compare the same tuple we put in Announce. Priority 1 belongs to
 * the v2 election alone. Ties use the GM identity. */
static int br_better(const uint8_t *rank)
{
    int r=(int)rank[0]-dev.priority1;
    if (!r) r=memcmp(rank+1,quality_tail,5);
    return r<0 || (!r && memcmp(rank+6,dev.id,8)<0);
}
static int bridge_announce(const uint8_t *p,uint32_t ms,uint32_t timeout)
{
    if (!br_better(p+47)) return 0;
    struct br_port *b=&br[net.port];
    b->ann=ms; b->timeout=timeout;
    clk.v2tx &= ~(1u<<net.port);
    return 1;
}

static void br16(uint8_t *p,unsigned n) { p[0]=(uint8_t)(n>>8); p[1]=(uint8_t)n; }
static uint8_t *br_head(unsigned k,unsigned n,unsigned seq,unsigned ctl,int log)
{
    uint8_t *p=udp_data();
    memset(p,0,n);
    p[0]=(uint8_t)k; p[1]=2; p[3]=(uint8_t)n;
    memcpy(p+20,dev.id,8); p[29]=(uint8_t)(net.port+1);
    br16(p+30,seq); p[32]=(uint8_t)ctl; p[33]=(uint8_t)log;
    return p;
}
static void br_time(uint8_t *p,uint64_t pos)
{
    uint32_t s,n;
    lead_time(pos,&s,&n);
    br16(p+36,s>>16); br16(p+38,s);
    br16(p+40,n>>16); br16(p+42,n);
}
static int br_send(unsigned port,unsigned n)
{
    udp_group(GROUP_PTP,port,port,n);
    return port==PORT_PTP_EVENT?2:1;
}
static int bridge_reply(const udp_in_t *in)
{
    if (!clk.locked || !(clk.v2tx & (1u<<net.port)) || (in->data[6]&4)) return 0;
    uint8_t *p=br_head(9,54,rd16(in->data+30),3,0);
    br_time(p,in->pos);
    memcpy(p+8,in->data+8,8);
    memcpy(p+44,in->data+20,10);
    return br_send(PORT_PTP_GENERAL,54);
}

static int br_publish(unsigned i,uint32_t ms)
{
    struct br_port *b=&br[i];
    if (b->pending) {
        b->pending=0;
        br_time(br_head(8,44,b->seq,2,-2),b->stamp);
        return br_send(PORT_PTP_GENERAL,44);
    }
    if ((int32_t)(ms-b->next_ann)>=0) {
        b->next_ann=ms+BR_ANN_MS;
        uint8_t *p=br_head(11,64,++br_seq[i][1],5,0);
        p[47]=dev.priority1; memcpy(p+48,quality_tail,5); memcpy(p+53,dev.id,8);
        p[63]=clk.ref==1?0x90:0xa0;
        return br_send(PORT_PTP_GENERAL,64);
    }
    if ((int32_t)(ms-b->next_sync)<0) return 0;
    b->next_sync=ms+BR_SYNC_MS;
    b->seq=++br_seq[i][0];
    br_head(0,44,b->seq,0,-2)[6]=2;
    went=(uint8_t)(3+i);
    return br_send(PORT_PTP_EVENT,44);
}
static void bridge_departed(uint64_t pos)
{
    if (went==BR_PROBE) return;
    struct br_port *b=&br[went-3];
    b->pending=1; b->stamp=pos;
}

/* Switch only on a complete Sync. A parent from another epoch gets
 * normal gated acquisition. A small phase error uses the existing PI. */
static void bridge_sync(ptp1_msg_t *m,uint64_t at,uint32_t ms,unsigned version)
{
    int one=br_one(ms);
    int two=br_v2(ms);
    if (version==1) {
        if (one!=(int)net.port || (two && using_v2==3)) return;
    } else if (!two || (one>=0 && using_v2==2)) return;
    unsigned idlen=version==1?8:10;
    const uint8_t *id=version==1?m->source:p2.port_id;
    if (clk.ref!=version || src!=net.port || memcmp(parent,id,idlen)) {
        int steady=0;
        if (clk.locked) {
            uint32_t s,n;
            lead_time(at,&s,&n);
            int32_t dt=(int32_t)(m->sec-s);
            int32_t dn=(int32_t)m->ns-(int32_t)n;
            if (dt>=-1 && dt<=1) {
                dn+=dt*1000000000;
                steady=dn>=-150000 && dn<=150000;
            }
        }
        if (steady) {
            follow.off=clk.off; follow.sec=clk.sec; follow.sec_pos=clk.sec_pos;
            follow_resume(&follow,ms);
        } else {
            follow_reset(&follow); steps=0;
            clk.locked=br_latched=0;
        }
        memcpy(parent,id,idlen);
        src=net.port; clk.ref=(uint8_t)version; clk.uplink=(uint8_t)(src+1);
        clk.hold=0;
    }
    last_good=ms;
    follow_msg(&follow,m,at,ms);
    if (version==2) p2_take(); else take();
    br_latched=clk.locked;
}

static int bridge_packet(const udp_in_t *in,uint32_t ms)
{
    unsigned i=net.port;
    struct side *s=&side[i];
    struct br_port *b=&br[i];
    if (!s->up || in->len<2) return 0;
    if (!b->up) bridge_net(i,ms);
    if ((in->data[1]&15)==2) return p2_packet(in,ms);
    ptp1_msg_t m;
    uint8_t us[8];
    clock_us(us);
    ptp1_parse(in->data,in->len,us,&m);
    if (m.kind==PTP1_DELAY_REQ) return in->at==PORT_PTP_EVENT && s->leads && clk.locked ? lead_answer(&m,in->pos) : 0;
    if (m.kind==PTP1_DELAY_RESP) {
        if (in->at==PORT_PTP_GENERAL && clk.ref==1 && src==i) follow_msg(&follow,&m,in->pos,ms);
        return 0;
    }
    if (m.kind==PTP1_SYNC) {
        if (in->at!=PORT_PTP_EVENT) return 0;
        uint8_t rank[8];
        our_rank(rank);
        if (!memcmp(m.rank+2,dev.mac,6) || m.rank[1]==255 || memcmp(m.rank,rank,8)>=0) return 0;
        int same=s->there && !memcmp(m.source,s->best.source,8);
        if (!same && s->there && ms-s->heard<GONE_MS && !lower(&m.order,&s->best)) return 0;
        if (!same) b->complete=0;
        s->best=m.order; s->there=1; s->at=in->pos; s->seq=(uint16_t)m.seq;
        s->heard=ms; s->leads=0;
        b->busy=m.two_step;
        if (m.two_step) return 0;
    } else if (m.kind==PTP1_FOLLOW_UP && b->busy && ms-s->heard<BR_GONE_MS && m.seq==s->seq && !memcmp(m.source,s->best.source,8)) {
        b->busy=0; m.kind=PTP1_SYNC; m.two_step=0;
    } else return 0;
    b->v1=ms; b->complete=1;
    bridge_sync(&m,s->at,ms,1);
    return 0;
}

/* A standby probe cannot update the servo. Matching E2E replies qualify
 * the v2 parent before it can take over from a working reference. */
static int br_request(uint32_t ms)
{
    if (p2.valid && p2.have_sync && ms-p2.latest<BR_GONE_MS && clk.ref!=2 &&
        ms-p2.asked>=p2.spacing) {
        net_use(p2.port);
        dev.ptpc[4+2*p2.port]++;
        br_head(1,44,++v2_request,1,127);
        p2.asked=ms; p2.probe=1; went=BR_PROBE;
        return br_send(PORT_PTP_EVENT,44);
    }
    if (!clk.ref || (clk.ref==2 && ms-follow.asked<p2.spacing) || !follow_tick(&follow,ms)) return 0;
    net_use(src); went=0;
    delay_asked(clk.ref==2);
    if (clk.ref==2) {
        follow.req_seq=++v2_request;
        br_head(1,44,follow.req_seq,1,127);
        return br_send(PORT_PTP_EVENT,44);
    }
    uint8_t us[8];
    clock_us(us);
    return br_send(PORT_PTP_EVENT,ptp1_write(udp_data(),PTP1_DELAY_REQ,us,follow.req_seq,0,0,0));
}

static int bridge_tick(uint32_t ms,uint32_t st)
{
    int ready=0, occupied=0;
    /* Let a previous parent age out normally if we now outrank it.
     * Its existing Announce timeout still guards publication. */
    if (p2.valid && !br_better(p2.rank)) p2.valid=0;
    if (!p2.valid) { clk.v2port=0; memset(clk.gm,0,8); }
    for (unsigned i=0;i<NET_PORTS;i++) if (side[i].up) {
        if (!br[i].up) bridge_net(i,ms);
        if (ms-br[i].start>=BR_LISTEN_MS) ready=1;
        if ((side[i].there && ms-side[i].heard<BR_GONE_MS) || ms-br[i].ann<br[i].timeout)
            occupied=1;
    }
    if (p2.valid && ms-p2.ann>=p2.timeout) { p2.valid=0; memset(clk.gm,0,8); }
    if (clk.ref && (ms-last_good>=BR_GONE_MS || !side[src].up ||
        (clk.ref==2 && (!br_v2(ms) || p2.port!=src || memcmp(parent,p2.port_id,10))))) {
        clk.uplink=clk.ref=0;
        clk.role=CLOCK_SEARCH;
        if (!br_latched) clk.locked=0;
    }
    /* Acquisition can outlast the listening period. A visible but as yet
     * unqualified source must not start a new epoch. Only an established
     * clock can coast through such a gap. */
    if (!clk.ref && clk.role!=CLOCK_LEADER && ((ready && !occupied) || br_latched)) {
        if (!clk.locked) {
            clk.sec=1; clk.sec_pos=dev.rate->hz; clk.off=clk.sec_pos-st;
            clk.steps++; follow_reset(&follow); steps=0;
        }
        clk.hold=br_latched;
        clk.trim=follow.trim=follow.integ>>10;
        clk.delay=clk.err=0;
        clk.role=CLOCK_LEADER; clk.locked=1;
        memcpy(clk.leader,dev.mac,6); clk.leader[6]=0; clk.leader[7]=1;
    }
    if (clk.role==CLOCK_LEADER) while ((int32_t)(st+clk.off-clk.sec_pos)>=(int32_t)dev.rate->hz) {
        clk.sec++; clk.sec_pos+=dev.rate->hz;
    }
    clk.split=clk.v1tx=clk.v2tx=0;
    for (unsigned i=0;i<NET_PORTS;i++) {
        struct side *s=&side[i];
        struct br_port *b=&br[i];
        int v1=s->there && ms-s->heard<BR_GONE_MS;
        int v2=ms-b->ann<b->timeout;
        if (!s->up) continue;
        if ((clk.ref!=2 && v2) || (clk.ref!=1 && v1)) clk.split=1;
        int can=clk.locked && ms-b->start>=BR_LISTEN_MS;
        if (!can || v1 || (clk.ref==1 && src==i)) s->leads=0;
        else {
            if (!s->leads) lead_begin(i,ms);
            clk.v1tx|=1u<<i;
        }
        if (!can || v2 || clk.ref==2) b->published=0;
        else {
            if (!b->published) {
                b->published=1; b->pending=0; b->next_sync=b->next_ann=ms;
            }
            clk.v2tx|=1u<<i;
        }
    }
    int r=br_request(ms);
    for (unsigned i=0;i<NET_PORTS && !r;i++) {
        net_use(i);
        if (side[i].leads) { r=lead_tick(ms,st); if (r) went=(uint8_t)(1+i); }
        if (!r && (clk.v2tx & (1u<<i))) r=br_publish(i,ms);
    }
    net_use(SIDE_A);
    return r;
}
