module test_mxi (a, b, s, o);
  input a, b, s;
  output o;
  mxi21s3 U1 (.DIN1(a), .DIN2(b), .SIN(s), .Q(o));
endmodule
