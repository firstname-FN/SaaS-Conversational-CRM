"""Run only in a disposable, unprivileged environment. Never uses a supplied database."""
import getpass
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

activation = len(sys.argv) >= 3 and sys.argv[2] == "--activation"
pilot = len(sys.argv) == 3 and sys.argv[2] in ('--probe','--pilot','--soak','--scale')
if activation and len(sys.argv) not in (3,5):
    raise SystemExit("--activation [TOOL_DIR DIST]")
if not activation and not pilot and len(sys.argv) != 2 and not (len(sys.argv) == 5 and sys.argv[2] == '--browser'):
    raise SystemExit('run_local.py PG_BIN [--browser TOOL_DIR DIST | --probe | --pilot | --soak | --scale]')
BINS = Path(sys.argv[1]).resolve()
ROOT = Path(__file__).resolve().parents[2]
if os.geteuid() == 0 or sys.version_info < (3, 12):
    raise SystemExit('Requires a non-root Python 3.12+ process')
for key in list(os.environ):
    if key.startswith('PG'):
        del os.environ[key]


def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)


with tempfile.TemporaryDirectory(prefix='of-pg-') as temp:
    root = Path(temp)
    data = root / 'cluster'
    run(BINS / 'initdb', '-D', data, '--auth-local=peer', '--auth-host=reject',
        '--no-locale', '--encoding=UTF8', '--no-sync')
    user = getpass.getuser()
    (data / 'pg_ident.conf').write_text(''.join(
        f'suite {user} {name}\n' for name in (user, 'of_api', 'of_identity', 'of_worker', 'of_case_api', 'of_case_auth',
                                                    'of_platform_api', 'of_platform_auth', 'of_sim_receipt')))
    (data / 'pg_hba.conf').write_text('local all all peer map=suite\n')
    with (data / 'postgresql.conf').open('a') as conf:
        conf.write(f"\nlisten_addresses=''\nunix_socket_directories='{temp}'\nunix_socket_permissions=0700\n")
    for mode in ['initial', 'restored']:
        if mode == 'restored':
            data = shutil.copytree(data, root / 'restored')
        ctl = [BINS / 'pg_ctl', '-D', data, '-w', '-t', '15']
        run(*ctl, '-l', root / 'postgres.log', 'start')
        try:
            run(sys.executable, '-B', ROOT / 'tests/security/test_foundation.py', temp, mode)
            if mode == "restored":
                if activation:
                    run(sys.executable, '-B', ROOT / 'tests/security/test_activation.py', temp, *sys.argv[3:])
                    run(sys.executable, '-B', ROOT / 'tests/security/test_desk.py', temp, *sys.argv[3:])
                    continue
                if pilot:
                    run(sys.executable, '-B', ROOT / 'tests/security/test_readiness.py', temp, sys.argv[2])
                    continue
                operator = []
                if len(sys.argv)==5:
                    run(sys.executable, '-I', '-B', ROOT / 'ops/package.py', '--operator', root / 'operator')
                    operator = [sys.argv[3],root / 'operator']
                run(sys.executable, '-B', ROOT / 'tests/security/test_portal.py', temp, *operator[:1])
                run(sys.executable, '-B', ROOT / 'tests/security/test_billing.py', temp, *operator[:1])
                run(sys.executable, '-B', ROOT / 'tests/security/test_support.py', temp, *operator[:1])
                run(sys.executable, '-B', ROOT / 'tests/security/test_cases.py', temp, *operator)
                run(sys.executable, "-B", ROOT / "tests/security/test_events.py", temp)
                run(sys.executable, "-B", ROOT / "tests/security/test_access.py", temp, *sys.argv[2:])
        finally:
            run(*ctl, '-m', 'fast', 'stop')
print('PASS: local migration, runtime policy, API, vault and cold-copy recovery')
