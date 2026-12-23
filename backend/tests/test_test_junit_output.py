from xml.etree.ElementTree import fromstring

from agentstatebench.cli import main


def test_test_command_can_render_junit_to_stdout(tmp_path, capsys) -> None:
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
                "--format",
                "junit",
            ]
        )
        == 0
    )
    root = fromstring(capsys.readouterr().out)
    assert root.tag == "testsuite"
    assert root.attrib["tests"] == "4"
