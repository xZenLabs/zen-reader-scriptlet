import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class LauncherTest(unittest.TestCase):
    def test_framework_recovery(self):
        source = (Path(__file__).resolve().parents[1] / "ZenReader.sh").read_text()
        cases = [
            # KUAL installed, KOReader restores UI, exit code, shutdown signal
            (False, False, 0, False),
            (False, False, 7, False),
            (False, False, 0, True),
            (False, True, 0, False),
            (False, True, 7, False),
            (True, False, 0, False),
            (True, False, 7, False),
            (True, False, 0, True),
            (True, True, 0, False),
            (True, True, 7, False),
        ]
        for kual, restored, exit_code, send_term in cases:
            with self.subTest(kual=kual, restored=restored,
                              exit_code=exit_code, send_term=send_term):
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    (root / "koreader").mkdir()
                    (root / "upstart").mkdir()
                    if kual:
                        (root / "extensions/kual").mkdir(parents=True)
                    scripts = {
                        "koreader/koreader.sh": """#!/bin/sh
printf 'koreader %s\n' "$*" >> "$MOCK_ROOT/events"
if [ "$MOCK_SEND_TERM" = 1 ]; then
    [ "$PPID" != "$MOCK_TEST_PID" ] || exit 99
    kill -TERM "$PPID"
fi
if [ "$MOCK_RESTORED" = 1 ]; then
    touch "$MOCK_ROOT/running"
fi
exit "$MOCK_EXIT"
""",
                        "status": """#!/bin/sh
[ "$1" = lab126_gui ] || exit 1
if [ -f "$MOCK_ROOT/running" ]; then
    echo 'lab126_gui start/running, process 123'
else
    echo 'lab126_gui stop/waiting'
fi
""",
                        "start": """#!/bin/sh
printf 'start %s\n' "$*" >> "$MOCK_ROOT/events"
touch "$MOCK_ROOT/running"
""",
                    }
                    for name, content in scripts.items():
                        path = root / name
                        path.write_text(content)
                        path.chmod(0o755)
                    launcher = root / "ZenReader.sh"
                    launcher.write_text(source.replace("/mnt/us", directory)
                                        .replace("/etc/upstart", str(root / "upstart")))
                    result = subprocess.run(
                        ["sh", str(launcher)], capture_output=True, text=True,
                        timeout=5, env={**os.environ,
                                       "PATH": directory + os.pathsep + os.environ["PATH"],
                                       "MOCK_ROOT": directory,
                                       "MOCK_RESTORED": str(int(restored)),
                                       "MOCK_EXIT": str(exit_code),
                                       "MOCK_SEND_TERM": str(int(send_term)),
                                       "MOCK_TEST_PID": str(os.getpid())},
                    )
                    self.assertEqual(result.returncode, exit_code, result.stderr)
                    args = "--kual --framework_stop" if kual else "--framework_stop"
                    events = ["koreader " + args]
                    if not restored:
                        events.append("start lab126_gui")
                    self.assertEqual((root / "events").read_text().splitlines(), events)
                    self.assertTrue((root / "running").exists())


if __name__ == "__main__":
    unittest.main()
