"""Build review artifacts offline in a NEW directory outside this repository. Never deploys."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
API = ('foundation.py', 'managed.py', 'identity.py', 'access.py', 'vault.py', 'product.py', 'requirements.lock')
SHELL = ('manifest.webmanifest', 'icon-192.png', 'icon-512.png')
WEB = ('vite.config.mjs', 'src/shell-worker.js', 'src/Pwa.tsx', 'index.html', 'package.json', 'package-lock.json', 'tsconfig.json',
       'src/main.tsx', 'src/Access.tsx', 'src/Enquiries.tsx', 'src/Product.tsx', 'src/Console.tsx', 'src/style.css', 'src/Desk.tsx', 'src/desk.css')


def build_web(work, *, operator=False):
    (work/'src').mkdir()
    files = WEB if not operator else ('index.html','package.json','package-lock.json','tsconfig.json',
                                       'src/main.tsx','src/style.css')
    for name in files:
        source = 'ops/v25' if operator and (name.startswith('src/') or name=='index.html') else 'apps/web'
        shutil.copyfile(ROOT/source/name, work/name)
    if not operator:
        (work/'public').mkdir()
        for name in SHELL:
            shutil.copyfile(ROOT/'apps/web/public'/name, work/'public'/name)
    # Do not pass ambient Vite variables, registry tokens or server settings to the build.
    env = {'PATH': os.environ['PATH'], 'HOME': str(work), 'NODE_ENV': 'production',
           'npm_config_cache': os.environ.get('npm_config_cache', str(Path.home()/'.npm')),
           'npm_config_offline': 'true', 'npm_config_ignore_scripts': 'true'}
    subprocess.run(['npm', 'ci', '--include=dev', '--offline', '--ignore-scripts', '--no-audit', '--no-fund'],
                   cwd=work, env=env, check=True)
    subprocess.run(['npm', 'run', 'build'], cwd=work, env=env, check=True)
    extras = set() if operator else {*SHELL, 'sw.js'}
    public = {}
    for path in (work/'dist').rglob('*'):
        if path.is_symlink():
            raise ValueError('Unexpected build link')
        if not path.is_file():
            continue
        name = path.relative_to(work/'dist').as_posix()
        if name not in extras and name != 'index.html' and not re.fullmatch(r'assets/index-[\w-]+\.(css|js)', name):
            raise ValueError('Unexpected public artifact')
        public['web/'+name] = path.read_bytes()
    extra_paths = {'web/'+name for name in extras}
    if not extra_paths <= public.keys() or sorted(Path(name).suffix for name in public.keys() - extra_paths) != ['.css', '.html', '.js']:
        raise ValueError('Incomplete public assets')
    return public


def function_layout(files):
    # Offline FastAPI framework candidate, not an enabled hosting project. Only
    # compiled assets live under public/. No deployment CLI, provider or secrets.
    layout = {name.removeprefix('api/'): files[name] for name in files if name.endswith('.py')}
    layout.update({'public/' + name.removeprefix('web/'): data for name, data in files.items()
                   if name.startswith('web/')})
    layout['requirements.txt'] = files['api/requirements.lock']
    layout['.python-version'] = b'3.12\n'
    layout['index.py'] = b'''from pathlib import Path
from foundation import create

# No trust bindings. Never infer managed mode from environment variables.
app = create(static=Path(__file__).resolve().parent / 'public')
'''
    # CDN-served files may bypass ASGI middleware. Apply the same restrictions there.
    headers = {
        'Cache-Control': 'no-store',
        'Content-Security-Policy': "default-src 'self'; frame-ancestors 'none'; object-src 'none'; "
                                   "base-uri 'none'; form-action 'none'",
        'Referrer-Policy': 'no-referrer',
        'X-Content-Type-Options': 'nosniff',
    }
    config = {'framework': 'fastapi', 'functions': {'index.py': {'maxDuration': 30}},
              'headers': [{'source': '/(.*)', 'headers': [{'key': k, 'value': v} for k,v in headers.items()]}]}
    layout['vercel.json'] = (json.dumps(config, sort_keys=True, indent=2)+'\n').encode()
    return layout


def archive_members(path, files):
    with tarfile.open(path, 'x', format=tarfile.USTAR_FORMAT) as archive:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, BytesIO(data))
    return {name:sha256(data).hexdigest() for name,data in files.items()}


def inventory():
    check = subprocess.check_output([sys.executable, '-I', '-B', 'governance/check.py',
                                     '--base', 'HEAD', '--json'], cwd=ROOT)
    return json.loads(check)['snapshot']


def package(output):
    output = output.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        raise ValueError('Choose a new directory outside the checkout')
    snapshot = inventory()
    with tempfile.TemporaryDirectory(prefix='of-bundle-') as temp:
        files = build_web(Path(temp))
    for name in API:
        files['api/'+name] = (ROOT/'services/api'/name).read_bytes()
    # Reuse only the approved database driver's exact pin, not the API stack.
    driver, = (line for line in files['api/requirements.lock'].splitlines() if line.startswith(b'asyncpg=='))
    worker = {'local.py': (ROOT/'services/workers/local.py').read_bytes(),
              'requirements.lock': driver + b'\n'}
    migration = subprocess.check_output([sys.executable, '-I', '-B', 'supabase/managed/assemble.py'], cwd=ROOT)
    template = (ROOT/'ops/sandbox.example.toml').read_bytes()
    if inventory() != snapshot:
        raise RuntimeError('Inventory changed during assembly')
    output.mkdir(mode=0o700)
    members = archive_members(output/'application.tar', files)
    worker_members = archive_members(output/'worker.tar', worker)
    function_members = archive_members(output/'function.tar', function_layout(files))
    (output/'managed-v9.sql').write_bytes(migration)
    (output/'sandbox.example.toml').write_bytes(template)
    manifest = {'inventory': snapshot, 'schema': 'managed-v9', 'release_authorized': False,
                'members': members, 'function_members': function_members, 'worker_members': worker_members,
                'artifacts': {path.name:sha256(path.read_bytes()).hexdigest() for path in output.iterdir()}}
    (output/'manifest.json').write_text(json.dumps(manifest, sort_keys=True, indent=2)+'\n')


def operator_assets(output):
    # Separate review build: never add an operator route to either CRM archive.
    output = output.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        raise ValueError('Choose a new directory outside the checkout')
    with tempfile.TemporaryDirectory(prefix='of-operator-') as work:
        files = build_web(Path(work),operator=True)
    output.mkdir(mode=0o700)
    for name,data in files.items():
        path = output/name.removeprefix('web/')
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)


if __name__ == '__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--operator':
        inventory()
        operator_assets(Path(sys.argv[2]))
        raise SystemExit(0)
    if len(sys.argv) != 2:
        raise SystemExit('package.py NEW_OUTPUT_DIRECTORY')
    package(Path(sys.argv[1]))
