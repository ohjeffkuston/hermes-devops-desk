import json
import contextlib
import io
import os
import subprocess
import sys
import unittest
from unittest.mock import MagicMock, patch

import desk

HERE = desk.HOME
VALID = {"summary":"Invalid cache mode", "findings":[{"claim":"invalid setting",
         "status":"observed","evidence_ids":["E2"]}], "next_checks":["Trace env"],
         "proposed_action":"Human reviews config","verification":["Watch restarts"]}

def reply(report):
    return {"choices":[{"message":{"content":json.dumps(report)}}]}

class DeskTests(unittest.TestCase):
    def test_fixtures_cover_modes_and_paired_case(self):
        cases = [desk.load_case(p) for p in (HERE / "cases").glob("*.json")]
        self.assertEqual({x["mode"] for x in cases}, desk.MODES)
        self.assertEqual(sum(x["mode"] == "kubernetes" for x in cases), 2)

    def test_valid_report(self):
        self.assertEqual(desk.read_response(reply(VALID), {"E2"}), VALID)

    def test_invented_citation_rejected(self):
        with self.assertRaisesRegex(ValueError, "invented"):
            desk.read_response(reply(VALID), {"E3"})

    def test_tool_response_rejected(self):
        with self.assertRaisesRegex(ValueError, "not tool calls"):
            desk.read_response({"choices":[{"message":{"content":"{}", "tool_calls":[{}]}}]}, {"E1"})

    def test_provider_has_no_tools_and_no_redirect(self):
        case = desk.load_case(HERE / "cases" / "k8s-config.json")
        req = desk.request_for(case, "https://provider.example/v1", "fake-key", "test-model")
        body = json.loads(req.data)
        self.assertNotIn("tools", body)
        self.assertNotIn("tool_choice", body)
        self.assertIsNone(desk.NoRedirect().redirect_request(None, None, 307, "", {}, "https://other.example"))
        with self.assertRaises(ValueError):
            desk.request_for(case, "http://provider.example/v1", "key", "model")

    def test_preview_entry_point(self):
        run = subprocess.run([sys.executable, str(HERE / "desk.py"), str(HERE / "cases" / "k8s-config.json"), "--preview"],
                             capture_output=True, text=True, check=True)
        self.assertIn("unsupported CACHE_MODE", json.loads(run.stdout)[1]["content"])

    def test_send_entry_point_with_mock_provider(self):
        mock_opener = MagicMock()
        mock_opener.open.return_value.__enter__.return_value.read.return_value = json.dumps(reply(VALID)).encode()
        env = {"DEVOPS_BASE_URL":"https://provider.example/v1", "DEVOPS_API_KEY":"fake-key", "DEVOPS_MODEL":"stub"}
        stdout = io.StringIO()
        with patch.dict(os.environ, env), patch.object(sys, "argv", ["desk", str(HERE / "cases" / "k8s-config.json"), "--send"]), patch.object(desk.urllib.request, "build_opener", return_value=mock_opener), contextlib.redirect_stdout(stdout):
            self.assertEqual(desk.main(), 0)
        self.assertEqual(json.loads(stdout.getvalue()), VALID)
        self.assertEqual(mock_opener.open.call_count, 1)

if __name__ == "__main__":
    unittest.main()
