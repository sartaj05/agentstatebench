from agentstatebench.cli import main


def test_test_command_quiet_suppresses_normal_output(tmp_path, capsys) -> None:
    config_path = tmp_path / "benchmark.json"
    report_path = tmp_path / "report.json"
    assert main(["init", str(config_path)]) == 0
    capsys.readouterr()

    assert (
        main(
            [
                "test",
                str(config_path),
                "--output",
                str(report_path),
                "--quiet",
            ]
        )
        == 0
    )

    assert capsys.readouterr().out == ""
    assert report_path.exists()
