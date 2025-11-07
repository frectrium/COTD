module test_aoai (i1, i2, i3, i4, i5, o);
  input i1, i2, i3, i4, i5;
  output o;
  aoai1112s3 U1 (.DIN1(i1), .DIN2(i2), .DIN3(i3), .DIN4(i4), .DIN5(i5), .Q(o));
endmodule
