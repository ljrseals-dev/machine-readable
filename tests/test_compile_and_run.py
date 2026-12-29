#!/usr/bin/env python3
"""Tests for the Machine Thought driver. Run: python3 -m unittest discover tests -v

Uses real FTLC if MT_TEST_FTLC=ftlc is set, otherwise a g++ shim (so the logic is testable anywhere).
"""
import json, os, shutil, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import machine_thought_ftlc as mt  # noqa: E402

class FakeOpenAI(BaseHTTPRequestHandler):
    seen = {}
    reply = "```cpp\n#include <cstdio>\nint main(){ puts(\"7\"); }\n```"
    def do_POST(self):
        FakeOpenAI.seen = {"path": self.path, "auth": self.headers.get("Authorization"),
                           "body": json.loads(self.rfile.read(int(self.headers["Content-Length"])))}
        data = json.dumps({"choices": [{"message": {"role": "assistant", "content": FakeOpenAI.reply}}]}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def log_message(self, *a): pass


SUM = '#include <cstdio>\nint main(){ printf("%d\\n", 40 + 2); }\n'


class T(unittest.TestCase):
    def setUp(self):
        self.cache = tempfile.mkdtemp()
        os.environ["MACHINE_THOUGHT_CACHE"] = self.cache
        os.environ["FTLC"] = os.environ.get("MT_TEST_FTLC") or str(ROOT / "tests" / "ftlc_shim.py")
        mt._version_of.cache_clear()

    def tearDown(self):
        shutil.rmtree(self.cache, ignore_errors=True)

    def test_simple_addition(self):
        r = mt.compile_and_run(SUM)
        self.assertTrue(r["ok"], r)
        self.assertEqual((r["stdout"], r["exit"], r["stage"]), ("42", 0, "run"))

    def test_compile_error_has_uniform_keys(self):
        r = mt.compile_and_run("int main() { this is not valid C++ }")
        self.assertFalse(r["ok"]); self.assertEqual(r["stage"], "compile")
        self.assertTrue(r["stderr"])
        for k in ("stdout", "stderr", "exit", "error", "cached", "diagnostics", "truncated"):
            self.assertIn(k, r)

    def test_cache_hit_and_flag_sensitivity(self):
        a = mt.compile_and_run(SUM); b = mt.compile_and_run(SUM)
        self.assertFalse(a["cached"]); self.assertTrue(b["cached"])
        c = mt.compile_and_run(SUM, optimize=False)
        self.assertFalse(c["cached"])          # different flags -> different binary
        self.assertNotEqual(a["exe"], c["exe"])

    def test_policy_blocks_system(self):
        r = mt.compile_and_run('#include <cstdlib>\nint main(){ std::system("id"); }')
        self.assertEqual(r["stage"], "policy"); self.assertIn("system", r["error"])

    def test_policy_ignores_strings_and_comments(self):
        r = mt.compile_and_run('#include <cstdio>\nint main(){ puts("system fork"); /* popen */ }')
        self.assertTrue(r["ok"], r); self.assertEqual(r["stdout"], "system fork")

    def test_policy_blocks_local_include_and_pasting(self):
        self.assertTrue(mt.policy_violations('#include "/etc/passwd"\nint main(){}'))
        self.assertTrue(mt.policy_violations("#define C(a,b) a##b\nint main(){}"))

    def test_timeout(self):
        r = mt.compile_and_run("int main(){ for(;;){} }", timeout=0.5)
        self.assertFalse(r["ok"]); self.assertIsNotNone(r["error"])

    def test_output_is_capped(self):
        r = mt.compile_and_run('#include <cstdio>\nint main(){ for(;;) putchar(65); }', timeout=3)
        self.assertFalse(r["ok"]); self.assertTrue(r["truncated"])
        self.assertLessEqual(len(r["stdout"]), mt.MAX_OUTPUT)

    def test_previous_result_cannot_inject_code(self):
        evil = "x\n#include <cstdlib>\nint f(){ return system(\"id\"); }\n// "
        r = mt.think("step\nint evil;", previous_result=evil)
        self.assertTrue(r["ok"], r); self.assertEqual(r["stdout"], "500000500000")
        self.assertNotIn("\n#include <cstdlib>", r["source"])

    def test_extract_code(self):
        self.assertEqual(mt.extract_code("hi\n```cpp\nint main(){}\n```\nbye"), "int main(){}")
        self.assertEqual(mt.extract_code("```\nvoid x();\n```\n```c++\nint main(){}\n```"), "int main(){}")
        self.assertIsNone(mt.extract_code("no code here"))

    def test_think_retries_with_feedback(self):
        prompts = []
        replies = iter(["```cpp\nint main(){ oops }\n```", "```cpp\n" + SUM + "```"])
        def gen(prompt, system):
            prompts.append(prompt); return next(replies)
        r = mt.think("add", generate=gen)
        self.assertTrue(r["ok"], r); self.assertEqual((r["stdout"], r["attempts"]), ("42", 2))
        self.assertIn("previous attempt failed", prompts[1])

    def test_think_reports_generator_failure(self):
        def gen(prompt, system): raise ConnectionError("down")
        r = mt.think("x", generate=gen)
        self.assertEqual(r["stage"], "generate"); self.assertIn("down", r["error"])

    def test_template_kernel_runs(self):
        r = mt.compile_and_run(mt.make_thought_kernel("demo"))
        self.assertTrue(r["ok"], r); self.assertEqual(r["stdout"], "42")

    def test_examples_compile_and_run(self):
        for f in sorted((ROOT / "examples").glob("*.cpp")):
            r = mt.compile_and_run(f.read_text())
            self.assertIn(r["stage"], ("run",), (f.name, r))
            self.assertTrue(r["stdout"], f.name)

    def test_openai_backend_end_to_end(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenAI)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}/v1"
        gen = mt.openai_generate("my-model", base_url=base, api_key="k123")
        r = mt.think("seven", generate=gen)
        srv.shutdown()
        self.assertTrue(r["ok"], r); self.assertEqual(r["stdout"], "7")
        self.assertEqual(FakeOpenAI.seen["path"], "/v1/chat/completions")
        self.assertEqual(FakeOpenAI.seen["auth"], "Bearer k123")
        self.assertEqual(FakeOpenAI.seen["body"]["model"], "my-model")
        self.assertEqual(FakeOpenAI.seen["body"]["messages"][0]["role"], "system")

    def test_openai_rejects_bad_base_url(self):
        with self.assertRaises(ValueError):
            mt.openai_generate("m", base_url="file:///etc/passwd")

    def test_make_generator(self):
        self.assertTrue(callable(mt.make_generator("ollama")))
        self.assertTrue(callable(mt.make_generator("openai")))
        with self.assertRaises(ValueError):
            mt.make_generator("nope")

    def test_cli_entry_point_exists(self):
        self.assertTrue(callable(mt.main))


if __name__ == "__main__":
    unittest.main()
