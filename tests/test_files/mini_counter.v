module mini_counter(clk, rst, q1, q2);
  input clk, rst;
  output q1, q2;

  wire d1, d2;

  DFF U1 (.D(d1), .CLK(clk), .Q(q1));
  DFF U2 (.D(d2), .CLK(clk), .Q(q2));

  INV U3 (.A(q2), .Y(d1));
  BUF U4 (.A(q1), .Y(d2));

endmodule
