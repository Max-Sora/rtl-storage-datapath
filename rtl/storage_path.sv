`timescale 1ns/1ps
module storage_path #(parameter integer DEPTH=16)(
    input wire clk, rst,
    input wire s_valid, s_last, s_bypass,
    input wire [31:0] s_data, s_expected,
    input wire [3:0] s_keep,
    output wire s_ready,
    input wire m_ready,
    output wire m_valid, m_last, m_bypass,
    output wire [31:0] m_data, m_expected,
    output wire [3:0] m_keep,
    output wire [$clog2(DEPTH+1)-1:0] count,
    output wire active, crc_valid, crc_error, format_error,
    output wire [31:0] crc_value
);
    wire [69:0] head;
    assign {m_expected,m_bypass,m_last,m_keep,m_data} = head;
    sync_fifo #(.WIDTH(70),.DEPTH(DEPTH)) fifo(
        .clk(clk), .rst(rst), .in_valid(s_valid), .in_ready(s_ready),
        .in_data({s_expected,s_bypass,s_last,s_keep,s_data}),
        .out_valid(m_valid), .out_ready(m_ready), .out_data(head), .count(count));
    wire fire = m_valid && m_ready;
    wire skip,bad_mask;
    packet_fsm fsm(.clk(clk),.rst(rst),.fire(fire),.last(m_last),
        .bypass(m_bypass),.keep(m_keep),.active(active),.skip(skip),.bad_mask(bad_mask));
    crc32_check crc(.clk(clk),.rst(rst),.fire(fire),.skip(skip),.last(m_last),
        .bad_mask(bad_mask),.keep(m_keep),.data(m_data),.expected(m_expected),
        .crc_valid(crc_valid),.crc_error(crc_error),.format_error(format_error),
        .crc_value(crc_value));
endmodule
