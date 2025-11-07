module top_seq_trojan(clk, rst, d, Y);
  input clk, rst, d;
  output Y;

  wire q1, q2, d1, d2, trojan_trigger, original_output_driver;

  // Normal two-FF loop
  DFF U1 (.D(d1), .CLK(clk), .Q(q1));
  DFF U2 (.D(d2), .CLK(clk), .Q(q2));

  // Some combinational logic
  AND2 U_AND (.A(q1), .B(q2), .Y(d1));
  OR2 U_OR (.A(q1), .B(d), .Y(d2));
  BUF U_BUF (.A(q2), .Y(original_output_driver));

  // Trojan
  AND4 U_TJ_TRIG (.A(q1), .B(q2), .C(d1), .D(d2), .Y(trojan_trigger));
  XOR2 U_TJ_PAYLOAD (.A(original_output_driver), .B(trojan_trigger), .Y(Y));

endmodule
