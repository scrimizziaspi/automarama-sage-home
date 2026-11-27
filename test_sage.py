import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import sage


class TestSage(unittest.TestCase):
    def test_library(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ,{"SAGE_LIBRARY":tmp}):
            Path(tmp,"notes.txt").write_text("Workbench sensor")
            self.assertEqual(sage.documents("SENSOR"),["notes.txt"])
            self.assertEqual(sage.documents("missing"),[])

    def test_print_refusal(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ,{"SAGE_LIBRARY":tmp}), patch.object(sage,"approve",return_value=False), patch("subprocess.run") as run:
            Path(tmp,"notes.txt").touch()
            sage.print_document("notes.txt","Printer");run.assert_not_called()
            with self.assertRaises(ValueError):sage.print_document(__file__,"Printer")

    def test_device(self):
        env={"SAGE_LIGHTS":"light.desk","SAGE_HA_URL":"https://ha.home","SAGE_HA_TOKEN":"test"}
        with patch.dict(os.environ,env),patch.object(sage,"approve",return_value=True),patch.object(sage,"request_json",side_effect=[[],{"state":"on"}]) as client:
            self.assertEqual(sage.light("light.desk","on"),"on")
            self.assertTrue(client.call_args_list[0].args[0].endswith("/services/light/turn_on"))
            with self.assertRaises(ValueError):sage.light("lock.front","on")

    def test_watch_and_search(self):
        self.assertIn("Sage online",sage.status_html())
        with patch("webbrowser.open"):
            self.assertIn("q=blue+owl",sage.search("blue owl",True))

    def test_model(self):
        with patch.object(sage,"request_json",return_value={"message":{"content":"Ready"}}) as client:
            self.assertEqual(sage.ask("Hello"),"Ready")
            self.assertTrue(client.call_args.args[0].startswith("http://127.0.0.1:"))

    def test_chat_dispatch_and_memory(self):
        history=[]
        with patch.object(sage,"ask",return_value="Ready"),patch.object(sage,"light",return_value="on") as lamp:
            self.assertEqual(sage.reply("turn on the desk light",history),"on")
            lamp.assert_called_once_with("light.desk","on")
            for n in range(10):sage.reply("Hello",history)
            self.assertEqual(len(history),10)

if __name__=="__main__":unittest.main()
