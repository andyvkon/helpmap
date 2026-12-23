"""Offline test of owner activation control flow using only temp paths and fake commands.

Never invoke actual systemd, sudo/runuser, git, curl or any live service. The script
under test is copied and root-path constants rewritten; actual SQLite maintenance
runs as this test process on disposable, empty data. No personal data.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SHA="a"*40
SERVICE="helpmap-staging.service"
PURGE="helpmap-staging-partnership-purge"
FAKE_COMMAND=r"""#!/bin/sh
set -eu
name=$(basename "$0")
printf '%s %s\n' "$name" "$*" >> "$QA_LOG"
case "$name" in
 systemctl)
  case "$1" in
   show) case "$*" in *User*) echo helpmap-staging;; *WorkingDirectory*) echo "$QA_APP";; *) exit 10;; esac;;
   start) [ "$QA_FAIL" != timer ] ;;
   restart) [ "$2" = helpmap-staging.service ];;
   daemon-reload|is-active|enable|list-timers) :;;
   *) exit 11;;
  esac;;
 git) if [ "$QA_FAIL" = wrongsha ];then printf '%040d\n' 0;else echo "$QA_SHA";fi;;
 systemd-analyze) [ "$1" = verify ];;
 curl)
  case "$*" in
   *127.0.0.1:8001/api/v2/partnerships/status*) [ "$QA_FAIL" != availability ];;
   *127.0.0.1:8001/api/v2/admin/partnerships*) if [ "$QA_FAIL" = auth ];then echo 200;else echo 401;fi;;
   *127.0.0.1:8001/api/v2/statistics*) :;;
   *) exit 12;;
  esac;;
 install)
  # Real temp filesystem permissions; remove only simulated UID/GID flags.
  if [ "$#" = 8 ];then test "$5" = helpmap-staging;test "$7" = helpmap-staging; /usr/bin/install "$1" "$2" "$3" "$8"
  elif [ "$#" = 4 ];then /usr/bin/install "$@"
  else exit 13;fi;;
 stat) mode=$(/usr/bin/stat -c '%a' "$3"); echo "$mode helpmap-staging helpmap-staging";;
 runuser)
  test "$1" = -u;test "$2" = helpmap-staging;test "$3" = --;shift 3
  exec "$@";;
 sleep) :;;
 *) exit 14;;
esac
"""

class ActivationRehearsal(unittest.TestCase):
    def run_fixture(self,scenario="",existing=False):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name);app=root/"staging"/"app";private=root/"staging"/"partnership-private"
        app.mkdir(parents=True);(app/"app").mkdir()
        shutil.copy2(ROOT/"app/partnership_store.py",app/"app")
        shutil.copy2(ROOT/"app/partnerships.py",app/"app")
        directory=root/"units";directory.mkdir();commands=root/"commands";commands.mkdir()
        log=root/"calls";log.touch()
        for name in ("systemctl","git","systemd-analyze","curl","install","stat","runuser","sleep"):
            path=commands/name;path.write_text(FAKE_COMMAND);path.chmod(0o700)
        if existing:private.mkdir(mode=0o700)
        source=(ROOT/"scripts/activate_partnership_staging.sh").read_text()
        source=source.replace('/srv/helpmap-staging',str(root/"staging")).replace('/etc/systemd/system',str(directory))
        source=source.replace('[[ "$EUID" == 0 ]]','[[ "${QA_DISPOSABLE_ONLY:-}" == yes ]]')
        source=source.replace('/usr/bin/python3',sys.executable)
        assert "/srv/helpmap-staging" not in source and "/etc/systemd/system" not in source
        script=root/"rehearsal.sh";script.write_text(source)
        env={**os.environ,"PATH":str(commands)+":/usr/bin:/bin","QA_LOG":str(log),"QA_FAIL":scenario,"QA_APP":str(app),"QA_SHA":SHA,"QA_DISPOSABLE_ONLY":"yes"}
        proc=subprocess.run(["/bin/bash",str(script),SHA],env=env,text=True,capture_output=True,timeout=15)
        return proc,private,directory,log.read_text()

    def test_success_empty_backup_retention_before_service(self):
        result,private,units,log=self.run_fixture()
        self.assertEqual(result.returncode,0,result.stderr+result.stdout+log)
        self.assertTrue((private/"inbox.sqlite").is_file())
        self.assertEqual((private/"inbox.sqlite").stat().st_mode&0o777,0o600)
        self.assertTrue((private/"before-activation-empty.sqlite").is_file())
        self.assertIn("Empty backup, retention timer",result.stdout)
        self.assertLess(log.index("systemctl start "+PURGE+".service"),log.index("systemctl restart "+SERVICE))
        self.assertIn("systemctl enable --now "+PURGE+".timer",log)
        self.assertIn("api/v2/partnerships/status",log)
        self.assertTrue((units/(SERVICE+".d")/"90-partnership-private.conf").is_file())
        self.assertNotIn("helpmap.service",log)

    def test_wrong_sha_no_private_storage_and_preexisting_refusal(self):
        result,private,units,log=self.run_fixture("wrongsha")
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(private.exists())
        self.assertFalse(list(units.iterdir()))
        result,private,units,log=self.run_fixture(existing=True)
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(list(private.iterdir()))
        self.assertFalse(list(units.iterdir()))

    def test_retention_failure_prevents_service_change(self):
        result,private,units,log=self.run_fixture("timer")
        self.assertNotEqual(result.returncode,0)
        self.assertTrue((private/"inbox.sqlite").exists())
        self.assertFalse((units/(SERVICE+".d")).exists())
        self.assertNotIn("systemctl restart",log)

    def test_availability_or_auth_failure_restores_environment(self):
        for scenario in ("availability","auth"):
            with self.subTest(scenario=scenario):
                result,private,units,log=self.run_fixture(scenario)
                self.assertNotEqual(result.returncode,0)
                self.assertFalse((units/(SERVICE+".d")/"90-partnership-private.conf").exists())
                self.assertTrue((private/"disabled-partnership-activation.conf").exists())
                self.assertTrue((private/"inbox.sqlite").exists())
                self.assertEqual(log.count("systemctl restart "+SERVICE),2)
                self.assertIn("systemctl enable --now "+PURGE+".timer",log)

if __name__=="__main__":unittest.main()
