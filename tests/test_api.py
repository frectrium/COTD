from __future__ import annotations

from pathlib import Path

from scoapseq import run_cotd_analysis


def test_api_func_trojan():
    verilog_file = Path(__file__).parent / "data" / "mini_trojan_seq.v"
    results = run_cotd_analysis(verilog_file.read_text(), mode="func-fixed")
    assert "U_TJ_TRIG" in results["trojan_gates"]
