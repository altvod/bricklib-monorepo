"""Check the native launcher's configuration and process ownership."""

import os
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import Mock, patch

from tools.integration import native


class NativeLauncherTest(unittest.TestCase):
    """Use disposable launcher state and simulated children."""

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(directory))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        Path("infra/native").mkdir(parents=True)
        self.project = Path("examples/basic/project").resolve()
        self.project.mkdir(parents=True)
        (self.project / "project.yaml").touch()

    def test_source_and_ports(self):
        self.assertEqual(native.configuration(), (self.project, 8765, 8764))
        renamed = self.project.parent.rename("another source").resolve()
        os.environ.update(
            BRICKLIB_SOURCE="../../another source",
            STUDIO_PORT="9100",
            BRICKLIB_PORT="9101",
        )
        self.assertEqual(native.configuration(), (renamed / "project", 9101, 9100))
        os.environ["BRICKLIB_SOURCE"] = str(renamed)
        self.assertEqual(native.configuration()[0], renamed / "project")
        os.environ["STUDIO_PORT"] = "9101"
        with self.assertRaisesRegex(ValueError, "distinct"):
            native.configuration()

    def test_vite_failure_stops_server(self):
        os.environ.update(
            BRICKLIB_TASK_PORT="8766",
            BRICKLIB_DESKTOP_DIR="/desktop",
            BRICKLIB_CYCLES_DEVICE="CPU",
            BRICKLIB_SCATTERING="0",
        )
        server = Mock()
        server.poll.return_value = None
        with (
            patch.object(native.signal, "signal"),
            patch.object(native.socket, "socket"),
            patch.object(native.subprocess, "run") as sync,
            patch.object(
                native.subprocess, "Popen", side_effect=[server, OSError]
            ) as start,
            self.assertRaises(OSError),
        ):
            native.supervise()
        self.assertNotIn("--extra", sync.call_args.args[0])
        env = start.call_args_list[0].kwargs["env"]
        self.assertEqual(env["BRICKLIB_CYCLES_DEVICE"], "CPU")
        self.assertNotIn("BRICKLIB_TASK_PORT", env)
        self.assertNotIn("BRICKLIB_DESKTOP_DIR", env)
        server.terminate.assert_called_once()
        server.wait.assert_called_once()

    def test_lock_prevents_duplicate_launch_and_ignores_stale_status(self):
        native.ROOT.mkdir(parents=True)
        native.STATE.write_text("Studio running")
        with (
            patch("builtins.print") as output,
            patch.object(native.subprocess, "Popen") as start,
        ):
            with (native.ROOT / "lock").open("a") as lock:
                self.assertFalse(native.running(lock))
                native.manage("up")
                start.assert_not_called()
                output.assert_called_with("Studio running")
            native.manage("status")
            output.assert_called_with("Native stack stopped")
