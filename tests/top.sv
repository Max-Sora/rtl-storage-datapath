`timescale 1ns/1ps
module top #(parameter integer DEPTH=16);
    reg clk=0, rst=1;
    reg s_valid=0, s_last=0, s_bypass=0, m_ready=0;
    reg [31:0] s_data=0, s_expected=0;
    reg [3:0] s_keep=0;
    wire s_ready,m_valid,m_last,m_bypass,active,crc_valid,crc_error,format_error;
    wire [31:0] m_data,m_expected,crc_value;
    wire [3:0] m_keep;
    wire [$clog2(DEPTH+1)-1:0] count;
`ifdef GENERIC_NETLIST
    storage_path dut(.*);
`else
    storage_path #(.DEPTH(DEPTH)) dut(.*);
`endif
    always #5 clk=~clk;
    initial begin
        string filename;
        if ($value$plusargs("wave=%s",filename)) $dumpfile(filename);
        else $dumpfile("trace.vcd");
        $dumpvars(0,top);
        #2000000 $fatal(1,"simulation watchdog");
    end
endmodule

