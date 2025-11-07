module mini_mux(d0, d1, s, y);
  input d0, d1, s;
  output y;
  MUX2 U1 (.D0(d0), .D1(d1), .S(s), .Y(y));
endmodule
