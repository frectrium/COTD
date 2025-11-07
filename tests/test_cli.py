from __future__ import annotations

from click.testing import CliRunner

from scoapseq.cli import main


def test_cli_func_clean():
    runner = CliRunner()
    result = runner.invoke(
        main,
        ["tests/data/mini_seq_func.v", "--mode", "func-fixed"],
    )
    assert result.exit_code == 0
    assert "No Trojan gates identified" in result.output


def test_cli_func_trojan():
    runner = CliRunner()
    result = runner.invoke(
        main,
        ["tests/data/mini_trojan_seq.v", "--mode", "func-fixed"],
    )
    assert result.exit_code == 0
    assert "U_TJ_TRIG" in result.output
    assert "U_TJ_PAYLOAD" in result.output
