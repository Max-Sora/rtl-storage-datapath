# RTL Storage Datapath & CRC-32

**RTL simulation.** A 32-bit streaming path preserved packet order and CRC-32 through backpressure and resets. All 20,475 words accepted over 30,000 randomized cycles were accounted for.

[Visual case study](https://soramax.xyz/hardware/rtl/) · [Reproduce](#reproduce) · [Results](#results) · [All hardware projects](https://soramax.xyz/hardware/)

[![Eight rising edges showing two stalled cycles and a CRC-valid pulse at 75 ns.](docs/images/packet.svg)](docs/images/packet.svg)

*At 35 and 65 ns the receiver held ready low. Only the three green columns advanced the checksum.*

## Can a stalled receiver count a word twice?

The receiver can hold a word on the bus for several cycles. A transfer occurs only when valid and ready are both high. A 70-bit FIFO keeps each 32-bit payload together with its byte mask, packet boundary, bypass bit and expected CRC. The packet state machine and checker share that transfer condition.

In [storage_path](rtl/storage_path.sv), the output handshake drives both [packet state](rtl/packet_fsm.sv) and [CRC accumulation](rtl/crc32_check.sv). The [scoreboard](tests/stream_tb.py) checks the head word under stalls and treats reset as an explicit flush.

[![SystemVerilog port and module diagram with sync_fifo feeding packet_fsm and crc32_check.](docs/images/datapath.svg)](docs/images/datapath.svg)

*Trace fire from the FIFO output to both blocks. A stall leaves the packet state unchanged.*

The directed test sends the ASCII digits 123456789 in three words. The final word contains one valid byte and three nonzero filler bytes. Counting a stalled word or including the filler would change the CRC. The checker returned 0xCBF43926 at 75 ns.

## Results

Each seed ran 1,000 counted cycles with stalls, simultaneous transfers and resets. The drain phase was separate. The ECP5-45F routing run used speed grade 6, seed 17 and automatic pin assignment.

| FIFO depth | Accepted / delivered | Internal margin |
| --- | --- | --- |
| 3 | 6,511 / 6,442 | 4.099 ns |
| 16 | 6,710 / 6,381 | 3.336 ns |
| 64 | 7,254 / 5,965 | 0.157 ns |

[Clock edges](raw/demo.csv) · [Counters](reports/totals.csv) · [Routed paths](reports/paths.csv)

Across three depths and ten seeds, a Python deque checked order and zlib checked completed packets. The counted windows balanced exactly. Of 20,475 accepted words, 18,788 transferred, 858 were flushed and 829 remained queued. Each stream drained afterward. Directed tests also ran on generic synthesized netlists.

## Reproduce

On Windows x64, extract [OSS CAD Suite 2026-12-14](https://github.com/YosysHQ/oss-cad-suite-build/releases/tag/2026-12-14) into .tools/oss-cad-suite or set OSS_CAD_SUITE to its root. The runner uses Icarus 14.0 devel and cocotb 2.0.1. Expect five PASS runs, CRC 0xCBF43926, waves/demo16.vcd and raw/coverage*.csv. This reruns RTL only. Gate and routing results are historical.

From the repository root, use an activated Python 3.11.9 environment and Node.js 24.22.0.

~~~sh
python -m pip install -r requirements.txt
python verify.py
node figures.mjs
~~~

[Verification](verify.py) prints results to the terminal. The [plot script](figures.mjs) rebuilds the SVG figures in [docs/images](docs/images).

## What remains open

Single-clock SystemVerilog stream with a FIFO and checksum logic. The FPGA results cover internal timing only.

The routed ECP5 model had 0.157 ns of estimated internal margin at a 50 MHz target in the deepest configuration. Constrain actual pins and external delays before board testing. The exercise covers a datapath only, with no SSD controller or NVMe firmware.
