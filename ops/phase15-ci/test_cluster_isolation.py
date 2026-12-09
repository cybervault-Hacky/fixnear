"""Simulation of CI isolation with a pre-existing 16/main. NOT a PG acceptance test."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAKE = r"""#!/usr/bin/env python3
import os, pathlib, socket, subprocess, sys
name = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
log = pathlib.Path(os.environ['FAKE_PG_LOG'])
with log.open('a') as out:
    out.write(name + ' ' + ' '.join(args) + '\n')
if name == 'pg_lsclusters':
    print('16 main 5432 online postgres /var/lib/postgresql/16/main /var/log/postgresql/system.log')
elif name == 'pgrep':
    print('424242')  # pre-existing daemon: bootstrap must never call this
elif name == 'initdb':
    data = pathlib.Path(args[args.index('-D') + 1])
    (data / 'PG_VERSION').write_text('16')
    (data / 'postgresql.conf').write_text('')
    if os.environ.get('FAKE_INITDB_FAIL') == '1': sys.exit(1)
elif name == 'pg_ctl':
    data = pathlib.Path(args[args.index('-D') + 1])
    if 'start' in args:
        root = data.parent
        p = subprocess.Popen(['bash','-c', 'exec -a "postgres -D ' + str(data) + '" sleep 120'], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        (data / 'postmaster.pid').write_text(str(p.pid) + '\n')
        s = socket.socket(socket.AF_UNIX)
        s.bind(str(root / '.s.PGSQL.5432'))
        s.close()
    elif 'status' in args:
        pid = int((data / 'postmaster.pid').read_text().splitlines()[0])
        try: os.kill(pid, 0)
        except ProcessLookupError: sys.exit(1)
    elif 'stop' in args:
        pid = int((data / 'postmaster.pid').read_text().splitlines()[0])
        os.kill(pid, 15)
elif name == 'psql':
    root = pathlib.Path(args[args.index('-h') + 1])
    query = args[-1]
    if query == 'SHOW data_directory': print('/var/lib/postgresql/16/main' if os.environ.get('FAKE_PSQL_WRONG_CLUSTER') else root / 'data')
    elif query == 'SHOW unix_socket_directories': print(root)
    elif query == 'SHOW listen_addresses': print('')
    else: sys.exit(1)
    assert root.name.startswith('fixnear-phase15-')
elif name == 'createdb':
    assert args[-1] == 'fixnear_test_phase15'
    assert pathlib.Path(args[args.index('-h') + 1]).name.startswith('fixnear-phase15-')
elif name == 'pg_isready':
    assert pathlib.Path(args[args.index('-h') + 1]).name.startswith('fixnear-phase15-')
"""


class IsolationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix="fixnear-isolation-test-", dir="/tmp"
        )
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.bin = root / "bin"
        self.bin.mkdir()
        self.log = root / "calls.log"
        self.system = root / "system-cluster" / "16" / "main"
        self.system.mkdir(parents=True)
        (self.system / "sentinel").write_text("pre-existing cluster: do not touch")
        for name in (
            "initdb",
            "pg_ctl",
            "createdb",
            "pg_dump",
            "pg_restore",
            "psql",
            "pg_isready",
            "pg_lsclusters",
            "pgrep",
        ):
            tool = self.bin / name
            tool.write_text(FAKE)
            tool.chmod(0o700)
        self.env = {
            **os.environ,
            "CI": "false",
            "RUNNER_TEMP": str(root),
            "GITHUB_ENV": str(root / "github-env"),
            "PHASE15_ISOLATION_TEST": "1",
            "PHASE15_TEST_PG_BIN": str(self.bin),
            "FAKE_PG_LOG": str(self.log),
            "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
        }

    def command(self, script, **extra):
        return subprocess.run(
            ["bash", str(HERE / script)],
            check=False,
            env={**self.env, **extra},
            capture_output=True,
            text=True,
            timeout=30,
        )

    def assert_system_untouched(self):
        self.assertEqual(
            (self.system / "sentinel").read_text(), "pre-existing cluster: do not touch"
        )
        calls = self.log.read_text() if self.log.exists() else ""
        self.assertNotIn("pg_lsclusters", calls)
        self.assertNotIn("pgrep", calls)
        self.assertNotIn("system-cluster", calls)

    def test_preexisting_cluster_remains_untouched_through_lifecycle(self):
        started = self.command("start-postgres.sh")
        self.assertEqual(started.returncode, 0, started.stderr)
        root = Path((Path(self.temp.name) / "fixnear-phase15-root").read_text().strip())
        self.assertEqual(root.stat().st_uid, os.getuid())
        self.assertIn(f"host={root}", Path(self.env["GITHUB_ENV"]).read_text())
        self.assertTrue((root / ".s.PGSQL.5432").is_socket())
        self.assert_system_untouched()
        stopped = self.command("stop-postgres.sh")
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertFalse(root.exists())
        self.assert_system_untouched()

    def test_partial_init_cleanup_does_not_touch_system_cluster(self):
        started = self.command("start-postgres.sh", FAKE_INITDB_FAIL="1")
        self.assertNotEqual(started.returncode, 0)
        root = Path((Path(self.temp.name) / "fixnear-phase15-root").read_text().strip())
        stopped = self.command("stop-postgres.sh")
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertFalse(root.exists())
        self.assert_system_untouched()

    def test_wrong_connection_identity_fails_closed_and_preserves_system(self):
        started = self.command("start-postgres.sh", FAKE_PSQL_WRONG_CLUSTER="1")
        self.assertNotEqual(started.returncode, 0)
        self.assertIn("not this private socket-only cluster", started.stderr)
        root = Path((Path(self.temp.name) / "fixnear-phase15-root").read_text().strip())
        self.assertEqual(self.command("stop-postgres.sh").returncode, 0)
        self.assertFalse(root.exists())
        self.assert_system_untouched()

    def test_changed_postmaster_identity_fails_closed(self):
        started = self.command("start-postgres.sh")
        self.assertEqual(started.returncode, 0, started.stderr)
        root = Path((Path(self.temp.name) / "fixnear-phase15-root").read_text().strip())
        identity = root / "postmaster.identity"
        original = identity.read_text()
        identity.write_text("424242\n")
        refused = self.command("stop-postgres.sh")
        self.assertNotEqual(refused.returncode, 0)
        self.assertTrue(root.exists())
        self.assert_system_untouched()
        identity.write_text(original)
        self.assertEqual(self.command("stop-postgres.sh").returncode, 0)

    def test_changed_directory_identity_fails_closed(self):
        started = self.command("start-postgres.sh")
        self.assertEqual(started.returncode, 0, started.stderr)
        root = Path((Path(self.temp.name) / "fixnear-phase15-root").read_text().strip())
        identity = root / "data.identity"
        original = identity.read_text()
        identity.write_text("invalid-device:inode\n")
        refused = self.command("stop-postgres.sh")
        self.assertNotEqual(refused.returncode, 0)
        self.assertTrue(root.exists())
        self.assert_system_untouched()
        identity.write_text(original)
        self.assertEqual(self.command("stop-postgres.sh").returncode, 0)
        self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
