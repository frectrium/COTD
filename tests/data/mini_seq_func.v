module mini_seq_func(clk, rst, d, q);
  input clk, rst, d;
  output q;

  wire d1, q1;

  DFF U1 (.D(d), .CLK(clk), .Q(d1));
  DFF U2 (.D(d1), .CLK(clk), .Q(q1));
  DFF U3 (.D(q1), .CLK(clk), .Q(q));

endmodule
