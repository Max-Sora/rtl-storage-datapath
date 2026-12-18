`timescale 1ns/1ps
// Synchronous state, asynchronous head read. DEPTH >= 2.
module sync_fifo #(
    parameter integer WIDTH = 32,
    parameter integer DEPTH = 16
)(
    input wire clk, rst,
    input wire in_valid,
    output wire in_ready,
    input wire [WIDTH-1:0] in_data,
    output wire out_valid,
    input wire out_ready,
    output wire [WIDTH-1:0] out_data,
    output reg [$clog2(DEPTH+1)-1:0] count
);
    localparam integer PW = $clog2(DEPTH);
    localparam integer CW = $clog2(DEPTH+1);
    localparam [PW-1:0] LAST = PW'(DEPTH-1);
    localparam [CW-1:0] FULL = CW'(DEPTH);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [PW-1:0] rd_ptr, wr_ptr;
    assign out_valid = !rst && (count != 0);
    assign out_data = mem[rd_ptr];
    wire pop = out_valid && out_ready;
    // Accept a replacement on a full pop. The sink samples the OLD head.
    assign in_ready = !rst && ((count != FULL) || pop);
    wire push = in_valid && in_ready;

    always @(posedge clk) begin
        if (rst) begin
            count <= 0;
            rd_ptr <= 0;
            wr_ptr <= 0;
        end else begin
            if (push) begin
                mem[wr_ptr] <= in_data;
                wr_ptr <= (wr_ptr == LAST) ? 0 : wr_ptr + 1'b1;
            end
            if (pop)
                rd_ptr <= (rd_ptr == LAST) ? 0 : rd_ptr + 1'b1;
            case ({push,pop})
                2'b10: count <= count + 1'b1;
                2'b01: count <= count - 1'b1;
                default: count <= count;
            endcase
        end
    end
endmodule
