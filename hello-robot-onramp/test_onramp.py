"""断点与验收回归。通过本地临时目录和模拟 GPUFree 运行，不发起 SSH。"""
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from onramp import Cloud, Course, cloud_lab, h1_script, h2_script, save_json, validate_h1, validate_h2


class SimulatedCloud:
    def __init__(self, log, interrupted=False, code="0"):
        self.log = log
        self.requests = 0
        self.interrupted = interrupted
        self.code = code
        self.pulls = []
        self.settings = Cloud("example.test", "22", "student", "/course/G2", "/models", "/isaac/python.sh")

    def ssh_target(self):
        return self.settings.ssh_target()

    def run(self, script, timeout):
        self.requests += 1
        # cloud_lab uses the real script builder. Verify the generated command also parses as Bash.
        subprocess.run(["bash", "-n"], input=script, text=True, check=True)
        if self.interrupted:
            raise subprocess.TimeoutExpired("simulated SSH", timeout)
        return subprocess.CompletedProcess(["ssh"], 0, "", "")

    def pull(self, remote_path, local_path):
        self.pulls.append(remote_path)
        data = {"exit_code": self.code, "run.log": self.log, "server.log": "server started",
                "vlm_decision.json": json.dumps({"target": "blue"})}
        if remote_path.name == "target_observation_board.jpg":
            from PIL import Image

            Image.new("RGB", (10, 10), "blue").save(local_path)
        else:
            local_path.write_text(data[remote_path.name], encoding="utf-8")

    def __getattr__(self, name):
        return getattr(self.settings, name)


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="onramp-test-"))
        self.questions = {"q7": ["Q7（单选）", "A. 第一个选项\nB. 第二个选项", ["B"], "重试", "通过"]}
        self.course = Course(self.directory, self.questions)
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def test_unanswered_and_wrong_quiz_do_not_mark_pass(self):
        self.assertFalse(self.course.quiz("q7"))
        self.assertFalse(self.course.quiz("q7", "A"))
        self.assertFalse(Course(self.directory, self.questions).quiz_done("q7"))
        self.assertTrue(self.course.quiz("q7", "b"))
        self.assertTrue(Course(self.directory, self.questions).quiz_done("q7"))

    def test_legacy_quiz_and_audit_preserved(self):
        legacy = self.directory / "progress.json"
        save_json(legacy, {"quiz": {"q7": True}, "handson": {"H2_vla_pi05": True}})
        original = legacy.read_bytes()
        resumed = Course(self.directory, self.questions)
        self.assertTrue(resumed.quiz_done("q7"))
        self.assertIsNone(resumed.last_pass("H2_vla_pi05"))
        self.assertEqual(legacy.read_bytes(), original)

    def test_resume_after_interrupt_and_cache_without_ssh(self):
        client = SimulatedCloud("[完成] 第2次重规划后完成green单物块入盒\n", interrupted=True)
        with self.assertRaisesRegex(RuntimeError, "fetch"):
            cloud_lab(self.course, client, "H2_vla_pi05", "run", target="green")
        self.assertIsNone(self.course.last_pass("H2_vla_pi05"))
        resumed = Course(self.directory, self.questions)
        run, _ = cloud_lab(resumed, client, "H2_vla_pi05", "fetch", target="green")
        first_pulls = len(client.pulls)
        self.assertGreater(first_pulls, 0)
        self.assertEqual(client.requests, 1)
        self.assertEqual(cloud_lab(resumed, client, "H2_vla_pi05", "view", target="green")[0], run)
        self.assertEqual(cloud_lab(resumed, client, "H2_vla_pi05", "run", target="green")[0], run)
        self.assertEqual(cloud_lab(resumed, client, "H2_vla_pi05", "fetch", target="green")[0], run)
        self.assertEqual(len(client.pulls), first_pulls)
        self.assertEqual(client.requests, 1)

    def test_inference_failure_with_exit_zero_is_never_a_pass(self):
        client = SimulatedCloud("[结束] 达到最大重规划次数，red单物块入盒未完成\n")
        with self.assertRaisesRegex(RuntimeError, "尚未通过"):
            cloud_lab(self.course, client, "H2_vla_pi05", "run", target="red")
        self.assertIsNone(self.course.last_pass("H2_vla_pi05"))
        self.assertEqual(len(self.course.runs("H2_vla_pi05")), 1)
        with self.assertRaisesRegex(RuntimeError, "尚未通过"):
            cloud_lab(self.course, client, "H2_vla_pi05", "retry", target="red")
        self.assertEqual(len(self.course.runs("H2_vla_pi05")), 2)
        self.assertIsNone(self.course.last_pass("H2_vla_pi05"))

    def test_missing_or_corrupted_evidence_disables_cache(self):
        run = self.course.new_run("H0_connect", {})
        log = run / "connection.log"
        log.write_text("preflight", encoding="utf-8")
        self.course.finish(run, "verified", [log])
        self.assertIsNotNone(self.course.last_pass("H0_connect"))
        log.write_text("damaged copy", encoding="utf-8")
        self.assertIsNone(self.course.last_pass("H0_connect"))

    def test_target_and_success_have_independent_checks(self):
        validate_h1("[完成] success=True，G2 最终位姿", {"target": "blue"}, "blue")
        with self.assertRaises(RuntimeError):
            validate_h1("[完成] success=True，G2 最终位姿", {"target": "red"}, "blue")
        with self.assertRaises(RuntimeError):
            validate_h1("[完成] success=False，G2 最终位姿", {"target": "blue"}, "blue")
        with self.assertRaises(RuntimeError):
            validate_h2("[完成] 第2次重规划后完成green单物块入盒", "red")

    def test_h1_evidence_comes_from_the_same_new_run(self):
        client = SimulatedCloud("[完成] success=True，G2 最终位姿\n")
        result = cloud_lab(self.course, client, "H1_vlm_nav", "run",
                           target="blue", instruction="请导航到蓝色物体")
        self.assertEqual(client.requests, 1)
        self.assertTrue(any(name.endswith(".jpg") for name in result[1]["files"]))
        self.assertTrue(all(f"hello-robot-onramp-{result[0].name}" in str(path) for path in client.pulls))

    def test_inner_remote_commands_parse(self):
        client = SimulatedCloud("")
        output = Path("/tmp/onramp sample")
        request = {"target": "blue", "instruction": """带引号的目标：'蓝色' "物块" """}
        for command in (h1_script(client, output, request), h2_script(client, output, request)):
            subprocess.run(["bash", "-n"], input=command, text=True, check=True)

    def test_incomplete_request_does_not_hide_existing_runs(self):
        run = self.course.new_run("H2_vla_pi05", {"target": "green"})
        newer = run.with_name(run.name + "-partial")
        newer.mkdir()
        self.assertEqual(self.course.matching_run("H2_vla_pi05", {"target": "green"}), run)


if __name__ == "__main__":
    unittest.main()
