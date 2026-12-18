"""Black-box deque & zlib oracle plus white-box safety monitors."""
from collections import Counter, deque, namedtuple
import csv
from pathlib import Path
import random
import os
import zlib

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, Timer, ReadOnly
from cocotb.utils import get_sim_time

Beat = namedtuple("Beat","data keep last bypass expected")
ZERO = Beat(0,0,0,0,0)
DEPTH = int(os.environ["D"])
MODE = os.environ["MODE"]
NETLIST=MODE.startswith("gates")
SEEDS = [101,211,307,401,503,601,701,809,907,1009]


def packet(payload, bypass=False, corrupt=False):
    assert len(payload)
    expected=zlib.crc32(payload)^int(corrupt)
    for i in range(0,len(payload),4):
        part=payload[i:i+4]
        end=int(i+4>=len(payload))
        # Invalid high lanes carry nonzero padding to expose masking bugs.
        yield Beat(int.from_bytes(part.ljust(4,b"\xa5"),"little"),(1<<len(part))-1,
                   end,int(bypass),expected if end else 0)


class Bench:
    def __init__(self,dut,trace):
        self.dut=dut
        self.trace=trace
        self.q=deque()
        self.c=Counter()
        self.n=0
        self.payload=bytearray()
        self.active=False
        self.bad=False
        self.bypass=False
        self.held=None
        self.blocked=None
        self.last_crc=0

    async def edge(self,beat=None,ready=True,reset=False):
        d=self.dut
        self.n+=1
        await FallingEdge(d.clk)
        d.rst.value=int(reset)
        d.m_ready.value=int(ready)
        d.s_valid.value=int(beat is not None)
        for name,value in zip(Beat._fields,beat or ZERO):
            getattr(d,"s_"+name).value=value
        await Timer(1,unit="ns")
        q=len(self.q)
        assert int(d.count.value)==q
        assert int(d.m_valid.value)==int(q>0 and not reset)
        can_accept=not reset and (q<DEPTH or ready)
        assert int(d.s_ready.value)==int(can_accept)
        push=beat is not None and can_accept
        pop=bool(q and ready and not reset)
        out=None
        if q and not reset:
            out=Beat(*(int(getattr(d,"m_"+k).value) for k in Beat._fields))
            assert out==self.q[0], (self.n,"data or metadata mismatch",out,self.q[0])
        if not reset:
            assert self.held is None or self.held==out, "unstable sink payload"
            assert self.blocked is None or self.blocked==beat, "source withdrew valid"
            self.c["empty"]+=int(q==0)
            self.c["full"]+=int(q==DEPTH)
            self.c["both"]+=int(push and pop)
            self.c["empty_offer"]+=int(q==0 and push and ready)
            self.c["full_replace"]+=int(q==DEPTH and push and pop)
            self.c["stall"]+=int(bool(q) and not ready)
            self.c["backpressure"]+=int(beat is not None and not push)
            self.c["wr_wrap"]+=int(not NETLIST and push and int(d.dut.fifo.wr_ptr.value)==DEPTH-1)
            self.c["rd_wrap"]+=int(not NETLIST and pop and int(d.dut.fifo.rd_ptr.value)==DEPTH-1)
        self.held=out if not ready and not reset else None
        self.blocked=beat if not push and not reset else None
        cv=err=fmt=0
        if reset:
            self.c["mid_reset"]+=int(self.active)
            self.c["flushed"]+=q
            self.q.clear()
            self.active=self.bad=self.bypass=False
            self.payload.clear()
            self.last_crc=0
        if pop:
            self.q.popleft()
            self.c["pop"]+=1
            if not self.active:
                self.bypass=bool(out.bypass)
            if out.keep not in ([1,3,7,15] if out.last else [15]):
                self.bad=True
            for lane,byte in enumerate(out.data.to_bytes(4,"little")):
                if out.keep & (1<<lane):
                    self.payload.append(byte)
            self.active=not out.last
            if out.last:
                fmt=int(self.bad)
                self.c["bad_mask"]+=fmt
                self.c["bypass"]+=int(self.bypass)
                if not self.bypass and not self.bad:
                    cv=1
                    self.last_crc=zlib.crc32(self.payload)
                    err=int(self.last_crc!=out.expected)
                    self.c["checked"]+=1
                    self.c["crc_errors"]+=err
                    self.c["tail"+str(out.keep.bit_count())]+=1
                self.payload.clear()
                self.bad=self.bypass=False
        if push:
            self.q.append(beat)
            self.c["push"]+=1
        await RisingEdge(d.clk)
        await ReadOnly()
        rd="-" if NETLIST else int(d.dut.fifo.rd_ptr.value)
        wr="-" if NETLIST else int(d.dut.fifo.wr_ptr.value)
        if self.trace:
            self.trace.writerow([self.n,int(get_sim_time(unit="ns")),int(reset),q,
                int(beat is not None),int(can_accept),int(push),f"{beat.data:08X}" if beat else "-",
                int(out is not None),int(ready),int(pop),f"{out.data:08X}" if out else "-",
                out.keep if out else 0,out.last if out else 0,rd,wr,int(d.count.value),
                int(d.active.value),int(d.crc_valid.value),f"{int(d.crc_value.value):08X}",
                int(d.crc_error.value),int(d.format_error.value)])
        assert NETLIST or (wr<DEPTH and rd<DEPTH), f"POINTER_RANGE cycle={self.n} wr={wr} rd={rd} DEPTH={DEPTH}"
        assert int(d.count.value)==len(self.q)<=DEPTH
        assert int(d.active.value)==self.active
        assert int(d.crc_valid.value)==cv
        assert int(d.crc_error.value)==err
        assert int(d.format_error.value)==fmt
        assert int(d.crc_value.value)==self.last_crc
        internal=0xffffffff if self.bypass else (~zlib.crc32(self.payload)&0xffffffff)
        assert NETLIST or int(d.dut.crc.state.value)==internal, f"state changed without transfer at {self.n}"
        if reset and not NETLIST:
            assert rd==wr==0
        return push

    async def drain(self):
        while self.q:
            await self.edge()
        await self.edge()
        assert not self.active
        assert self.c["push"]==self.c["pop"]+self.c["flushed"]


async def demonstration(b):
    # Reset, first word, stalled head, middle, tail, stalled tail, checksum.
    a,m,z=packet(b"123456789")
    await b.edge(reset=True)
    await b.edge(a)
    await b.edge(m,False)
    await b.edge(z,True)
    await b.edge()
    await b.edge(None,False)
    await b.edge()
    assert b.last_crc==0xcbf43926
    await b.drain()


async def special_cases(b):
    await demonstration(b)
    for size in range(1,9):
        for w in packet(bytes(range(size)),corrupt=(size==4)):
            await b.edge(w)
    for i,w in enumerate(packet(b"skip-me",bypass=True,corrupt=True)):
        await b.edge(w._replace(bypass=int(i==0)))
    for i,w in enumerate(packet(b"check-me")):
        await b.edge(w._replace(bypass=int(i!=0)))
    await b.edge(Beat(7,0,1,0,0))
    await b.edge(Beat(8,5,1,1,0))
    await b.edge(Beat(9,7,0,0,0))
    await b.edge(Beat(10,1,1,0,0))
    await b.drain()
    assert b.c["bad_mask"]==3 and b.c["crc_errors"]==1


async def random_campaign(b,seed):
    rng=random.Random(seed)
    pending=deque()
    # Force a packet interruption, fill, sustained blocked input and replacement.
    # All are included in the 1000 counted cycles.
    for cycle in range(1000):
        if cycle in (0,4,501):
            pending.clear()
            await b.edge(reset=True)
            continue
        if cycle==1:
            pending.extend(packet(b"x"*24))
        if not pending and (cycle<=DEPTH+12 or rng.random()<.78):
            pending.extend(packet(rng.randbytes(rng.randint(1,47)),rng.random()<.2,rng.random()<.15))
        ready=(cycle<5 or cycle>=DEPTH+9 and (cycle<=DEPTH+12 or rng.random()<.65))
        src=pending[0] if pending else None
        if await b.edge(src,ready):
            pending.popleft()
    counts=b.c.copy()
    counts["end_queued"]=len(b.q)
    counts["pending_beats"]=len(pending)
    assert counts["push"]==counts["pop"]+counts["flushed"]+len(b.q)
    while pending:
        assert await b.edge(pending.popleft(),True)
    await b.drain()
    counts["drain_pops"]=b.c["pop"]-counts["pop"]
    counts["final_count"]=len(b.q)
    assert counts["drain_pops"]==counts["pending_beats"]+counts["end_queued"]
    for k in ["full","empty","both","stall","backpressure","full_replace",
              "rd_wrap","wr_wrap","mid_reset","checked","bypass","crc_errors"]:
        assert counts[k]>0, (seed,k)
    return dict(depth=DEPTH,seed=seed,cycles=1000,**counts)


@cocotb.test()
async def check(dut):
    if MODE=="random":
        rows=[]
        for seed in SEEDS:
            rows.append(await random_campaign(Bench(dut,None),seed))
            dut._log.info("D=%s seed=%s accepted=%s delivered=%s",DEPTH,seed,rows[-1]["push"],rows[-1]["pop"])
        keys=list(dict.fromkeys(k for row in rows for k in row))
        with Path(f"raw/coverage{DEPTH}.csv").open("w",newline="") as fh:
            table=csv.DictWriter(fh,keys,restval=0)
            table.writeheader()
            table.writerows(rows)
    else:
        with Path(f"raw/{MODE}.csv").open("w",newline="") as fh:
            trace=csv.writer(fh)
            trace.writerow("edge time_ns reset before s_valid s_ready push input_hex m_valid m_ready pop output_hex keep last rd_after wr_after after active crc_valid crc_hex crc_error format_error".split())
            b=Bench(dut,trace)
            if NETLIST:
                await special_cases(b)
                for j in range(2*DEPTH+4):
                    w=next(packet(j.to_bytes(4,"little")))
                    assert await b.edge(w, j>=DEPTH)
                await b.drain()
                assert b.c["full_replace"]>=DEPTH
            elif MODE=="demo":
                await demonstration(b)
            elif MODE=="directed":
                await special_cases(b)
            else:
                await b.edge(reset=True)
                for i in (1,2,3):
                    await b.edge(next(packet(bytes([i]))),False)
                if MODE=="repair":
                    await b.drain()


