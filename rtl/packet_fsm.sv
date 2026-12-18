`timescale 1ns/1ps
// First transferred word fixes bypass mode for the entire packet.
module packet_fsm (
    input wire clk, rst, fire, last, bypass,
    input wire [3:0] keep,
    output reg active,
    output wire skip,
    output wire bad_mask
);
    reg held_bypass, bad_so_far;
    wire legal_tail = keep==4'b0001 || keep==4'b0011 ||
                      keep==4'b0111 || keep==4'b1111;
    assign skip = active ? held_bypass : bypass;
    assign bad_mask = bad_so_far || (last ? !legal_tail : (keep!=4'hf));
    always @(posedge clk) begin
        if (rst) begin
            active <= 0;
            held_bypass <= 0;
            bad_so_far <= 0;
        end else if (fire) begin
            if (!active)
                held_bypass <= bypass;
            active <= !last;
            bad_so_far <= last ? 1'b0 : bad_mask;
        end
    end
endmodule
