module mini_and(a, b, y);
  input a, b;
  output y;
  AND2 U1 (.A(a), .B(b), .Y(y));
endmodule
