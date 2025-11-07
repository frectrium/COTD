module top(
    input d_in,
    input clk,
    output q_out
);

    DFFSR dff_1 (
        .D(d_in),
        .CLK(clk),
        .S(1'b0),
        .R(1'b0),
        .Q(q_out)
    );

endmodule
