`timescale 1ns/1ps
// CRC-32/ISO-HDLC: reflected, least significant byte first.
module crc32_check (
    input wire clk, rst, fire, skip, last, bad_mask,
    input wire [3:0] keep,
    input wire [31:0] data, expected,
    output reg crc_valid, crc_error, format_error,
    output reg [31:0] crc_value
);
    localparam [31:0] INIT = 32'hffff_ffff;
    reg [31:0] state;
    function automatic [31:0] update;
        input [31:0] prev;
        input [31:0] word;
        input [3:0] mask;
        integer i,j;
        reg [31:0] temp;
        begin
            temp = prev;
            for (i=0; i<4; i=i+1)
                if (mask[i]) begin
                    temp = temp ^ {24'd0,word[8*i +: 8]};
                    for (j=0; j<8; j=j+1)
                        temp = (temp >> 1) ^ (temp[0] ? 32'hedb8_8320 : 32'd0);
                end
            update = temp;
        end
    endfunction
    wire [31:0] next_crc = update(state,data,keep);
    always @(posedge clk) begin
        if (rst) begin
            state <= INIT;
            crc_valid <= 0;
            crc_error <= 0;
            format_error <= 0;
            crc_value <= 0;
        end else begin
            crc_valid <= 0;
            crc_error <= 0;
            format_error <= 0;
            if (fire) begin
                if (last) begin
                    state <= INIT;
                    format_error <= bad_mask;
                    if (!skip && !bad_mask) begin
                        crc_valid <= 1;
                        crc_value <= ~next_crc;
                        crc_error <= ((~next_crc) != expected);
                    end
                end else if (!skip)
                    state <= next_crc;
            end
        end
    end
endmodule
