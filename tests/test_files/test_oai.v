module test_oai (i1, i2, i3, i4, i5, i6, o1, o2);
  input i1, i2, i3, i4, i5, i6;
  output o1, o2;
  oai33s3 U1 (.DIN1(i1), .DIN2(i2), .DIN3(i3), .DIN4(i4), .DIN5(i5), .DIN6(i6), .Q(o1));
  oai321s1 U2 (.DIN1(i1), .DIN2(i2), .DIN3(i3), .DIN4(i4), .DIN5(i5), .DIN6(i6), .Q(o2));
endmodule
