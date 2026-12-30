"""Read-only local Phase 1 checks. A successful run is NOT acceptance or release."""
import argparse
import base64
import csv
import hashlib
import io
import json
import posixpath
import re
import subprocess
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
INITIAL = '81c166b28ce667ce12204bf2327d6c2663254832'
C, H = 'Changlog.md', 'project_developement_history.md'
INDEX = 'docs/INDEX.md'
DESIGN = 'docs/design/'
BOARD, ATLAS = DESIGN + 'Scope-Board.html', DESIGN + 'OmniFlow.html'
BASELINE = 'governance/baseline.json'
NEW = {BASELINE, 'governance/check.py', 'governance/test_check.py',
       'governance/README.md', 'governance/pre-commit', '.github/workflows/governance.yml'}
EDIT = {C, H, INDEX, 'AGENTS.md', 'agents/00-START-HERE.md', 'agents/02-GATES.md',
        'agents/workflows/PLAYBOOK.md', 'docs/PROJECT-STATE.md', 'docs/KNOWN-ISSUES.md',
        'docs/ARCHITECTURE-DECISIONS.md', 'docs/REQUIREMENT-TRACEABILITY.md',
        'tests/security/README.md'}
# AD-13: narrow successor to the verified 77-path 0D snapshot. Keep all legacy checkpoints.
P1 = {
    # AH: workspace shell sources and isolated browser checks, never built output.
    'apps/web/public/manifest.webmanifest', 'apps/web/public/icon-192.png', 'apps/web/public/icon-512.png',
    'apps/web/src/Pwa.tsx', 'apps/web/src/shell-worker.js', 'apps/web/vite.config.mjs',
    'tests/security/pwa.cjs',
    'supabase/migrations/020_desk.sql', 'ops/desk.py', 'tests/security/test_desk.py',
    'apps/web/src/Desk.tsx', 'apps/web/src/desk.css',
    'supabase/migrations/019_activation.sql', 'ops/activation.py', 'tests/security/test_activation.py',
    'ops/owner/activate.html', 'ops/owner/activate.css', 'ops/owner/activate.js',
    'supabase/migrations/018_integration.sql',
    'ops/reporting.py', 'supabase/migrations/017_reporting.sql', 'ops/portal/reporting.js',
    'ops/sim_billing.py', 'supabase/migrations/016_billing.sql', 'tests/security/test_billing.py',
    'ops/owner_support.py', 'ops/owner/index.html', 'ops/owner/support.js', 'ops/portal/support.js',
    'supabase/migrations/015_support.sql', 'tests/security/test_support.py',
    'ops/portal/business.js', 'supabase/migrations/014_business.sql',
    'ops/portal_api.py', 'ops/portal/index.html', 'ops/portal/main.js', 'ops/portal/style.css',
    'supabase/migrations/013_platform.sql', 'tests/security/test_portal.py',
    'supabase/migrations/012_owner_actions.sql',
    'supabase/migrations/011_owner_ticket.sql',
    'supabase/migrations/010_reviewers.sql',
    'supabase/migrations/009_key_retirement.sql',
    'supabase/migrations/008_profile_color.sql',
    'ops/cases.py','ops/v25/index.html','ops/v25/src/main.tsx','ops/v25/src/style.css',
    'supabase/migrations/007_cases.sql','tests/security/test_cases.py',
    'tests/security/test_readiness.py',
    'services/workers/local.py', 'supabase/migrations/006_events.sql', 'tests/security/test_events.py',
    'apps/web/src/Console.tsx', 'supabase/migrations/005_workspace.sql', 'ops/console.py',
    'supabase/migrations/004_product.sql', 'services/api/product.py', 'apps/web/src/Product.tsx',
    'supabase/migrations/003_enquiries.sql', 'apps/web/src/Enquiries.tsx',
    # AD-19: Step C source only. Never include environment values or built artifacts.
    'services/api/managed.py', 'services/api/identity.py', 'supabase/managed/assemble.py',
    'ops/sandbox.example.toml', 'ops/package.py', 'tests/security/test_compat.py', 'docs/STEP-C.md',
    'supabase/migrations/002_access.sql', 'services/api/access.py',
    'apps/web/src/Access.tsx', 'tests/security/test_access.py',
    'docs/PHASE-1.md', 'services/api/foundation.py', 'services/api/requirements.lock',
    'services/api/vault.py', 'supabase/migrations/001_foundation.sql',
    'tests/security/test_foundation.py', 'tests/security/run_local.py',
    'apps/web/index.html', 'apps/web/src/main.tsx', 'apps/web/src/style.css',
    'apps/web/package.json', 'apps/web/package-lock.json', 'apps/web/tsconfig.json',
}
P1_EDIT = {'docs/PLAN.md', 'supabase/migrations/README.md', 'docs/TECH-SPEC-2026-2031.md',
           'docs/FEATURE-REGISTRY.md'}
FROZEN = {'.github/workflows/governance.yml': '3c2a66591716587d2d8c4debfcd443f969b72252e5b1047c5984898a390d9159',
          'governance/pre-commit': '1b5529736fbb960d5fee914920671e56d5be77fd14cfd90304f869323e6dfca3',
          'governance/test_check.py': 'e2e75ade815000ed3b975dec773f6434f3929b80e678f22a81f7c58b47dce22c'}
BASELINE_HASH = '613424272ca38f4698403f28e182b7c404c11a2b8a44ea0191738b14fdfcf82a'


CHECKPOINTS = {
    C: (1686, '846a6b7cc1f4a6bb9d05f6f07d5baad15f0b866b3ca7cb4ae5277faaf4f62ff1'),
    H: (2841, '7817a8ac7297e568a74d9b81c71fab18c5bdd9bce377feae763805639e409b06'),
}


# Local ledgers are not yet present in Git; preserve the P1 append independently.
LOCAL_CHECKPOINTS = {
    C: (2060, 'c9c185086a866a55563ff5258693221c354ce1c670c6449808a571b19e7b40d7'),
    H: (3482, 'f1830ea3606db71e083946a39050f2d1534da3ed44fbe567b92d9479d96cc516'),
}


ACCESS_CHECKPOINTS = {
    C: (2568, '1dc6454e8a1a84c870fdad7927a663aebd704354632e72d547ca9b81220d9592'),
    H: (4106, '52d17bade7695724afb32dbbe3610aba47cd0b5ece5615e90cde63c8c3732c51'),
}


STEP_B_CHECKPOINTS = {
    C: (3937, '17da8292bbcedbdee9f175e91d4eb1351665f1bc1f07c969820ae86c497a4a93'),
    H: (6119, 'e3dbec3f6799d0c4112d4362adb066e7d7081c46f40464fa0a9f200795ac10b2'),
}


STEP_E_CHECKPOINTS = {
    C: (4790, 'da3cbeaccc6717e81e62f358f5aed8c91751863d4f92c49e9ddf84ba6c003689'),
    H: (7337, '63d030397398074ae130c39289b1bb4a33e3749dca3548a1fc52803fed646fad'),
}


STEP_F_CHECKPOINTS = {
    C: (5024, 'f959e799feb72263758ec26e42a8b287997f615f0bbc31d8e8e740f162b6ae57'),
    H: (7683, '98fda14fd24da168923fec7333aabfcb88a9f970e909050dc2e5603188e374b0'),
}


STEP_G_CHECKPOINTS = {
    C: (5297, 'ad48b01fbb69e47ecb073ac7830f21612d20f8f5e608832a7843c1788fd22205'),
    H: (8007, '38dfb1da7dd06a6e6091c0ba6e195100ebd5e9771aa9a0d96fe51c0968f8fa25'),
}


STEP_H_CHECKPOINTS = {
    C: (5609, 'cf6d9a1eed9774ef26a2536b3fac640773c3dab829885a8903c3d7d19abcf5ac'),
    H: (8424, 'd4424d757e815c3ef80c34c496880a74e9037fffdd3b5bb6e2475017c6c33ca9'),
}


STEP_K_INPUTS = {
    C: [(5909, 'd0980abefb492d5b80f0190de051ae89cb10b8fa3a950cf2ea1f7d1f4752c0ab'),
        (6159, 'a67f60e177327d59419912955663f74b80d900a652bab12bc5760249ef86aed0')],
    H: [(8800, '277b9c9c7b4808b648a869f9465d8c63917e873eca3d00f6379b399f4aba5606'),
        (9126, 'e10d8112e2b097c92309e6d874f6695072138c5a617ef508e9fb804c7e170509')],
}


STEP_L_INPUT = {
    C: (6567, '44e40bb39524cbe5a1d7387ca528871d7a17c98de7ba715fa5156179221af417'),
    H: (9589, 'c0057b49a09eaa3ea3adce092523631117bfdea190377ad394ef9c7eb92e5c1b'),
}


STEP_M_INPUT = {
    C: (6889, 'da2209a7b48d0bcf4bb23be7ff1acfa57bbef0fc4de1ecd52804c97eeb3bedf4'),
    H: (10000, 'cd88baa88933197a5c28096ec1b98312ba46b326e6b2c80c3242d0a036f44e8e'),
}


STEP_N_INPUT = {
    C: (7195, 'e3601688a3b22743b384ec8c9a4977f95ec2ed0b3376127bfd587a63ac36dc1d'),
    H: (10376, '00c457e55e56104d0e6cab75895741a3a3e119f72373ce7657e3278babcd7d89'),
}


STEP_P_INPUT = {
    C: (7674, '78c4414406e098c35d2313edf12387a56a667c2deb5549f01d039b5517713622'),
    H: (11119, '009d9b90b63fea574304c79d58efacfbb7084954109949658b1226190503d133'),
}


STEP_Z_C44_INPUT = {
    C: (12836, '233887a35233258f548c1b76bde4cb1be33b98ebcf7ab90b8494d476124a9641'),
    H: (18194, 'c7f531399289bb1b16fd464c4692cb2c9d84d7b89c0fbea648c347446b6abf8e'),
}

STEP_Y_C43_INPUT = {
    C: (12517, '221ad91879850a99e3aca4149f097054c0e31c67185c0b0281f8a9d3d092e2ee'),
    H: (17564, '4140dc332836e8e9f4fb08b278c5b49ed412061d254dd2ce39c4e927498c9f6c'),
}

STEP_V_C40_INPUT = {
    C: (11663, 'd0d3e30e7383b8f905f7ce27004d22b90b725cbf2a12431ec9e2680c8b9065b2'),
    H: (16126, '199686de3bd01aac18902612dfd5546e56226dc78e4e96b741e22755c2d8bc55'),
}

STEP_U_C39_INPUT = {
    C: (11362, '297a1d8c150c8e2b4a9559342f46db3194a59cf7b41f513a43fa4d9ea7e19301'),
    H: (15688, 'a043598a0136066b558cd0baf71cc2a52b95383ab1b90c0eb1f047ee3aa08ea3'),
}

STEP_T_C38_INPUT = {
    C: (11026, 'f4c846f2d57773180be9dc0dddd8d595020167ba3ade90a88073746ee9b4736a'),
    H: (15225, '0adf34a966aca3f94f251bb63845259dfad8752337e956c268ea8563be8db07e'),
}

STEP_S_C37_INPUT = {
    C: (10699, '234ebf1043ec6fe47e1394d4eb40b74a9657233525642a5a9e1cb591099086cd'),
    H: (14811, 'eb2e996f62173b236fb4edf44a2b1eedbf3280fba7a6f12627a12fd72b68ebc3'),
}

STEP_R_C36_INPUT = {
    C: (10302, '31bd8d1fe1ffea37b1bb0daaa3a3a03bdd5dfd4e0082c528bc51a4c38523f6a0'),
    H: (14408, '1098a629fb0ab55acc22435a8bc594754cb0f3e597b26a27ea9bb1bb46f32559'),
}

STEP_Q_C35_INPUT = {
    C: (9924, '9d47c1c2416973f3047aeee869575409ee6bf8d47d36c5eea0b386e38ec2a619'),
    H: (13990, '16d2f36f169092caed6104f2b4e14b5759d83f36b5b6dcac061340f90ef8393b'),
}

STEP_P_C31_INPUT = {
    C: (8846, '567d6d989d0c8cb635bf0a9d7e3be20effb442fa13160a14744e38d82d850210'),
    H: (12586, '73b7e193560314631bb303512552686a6517e3a8f5b3308b45157cc82c6ebfa5'),
}

STEP_P_C30_INPUT = {
    C: (8552, '11f1ad16af4a26842d740bda77a79679eb5c8447f42e4445f1d0c1a718ba485f'),
    H: (12197, '20a9ccfdc10810da8827c60d36b03be12ce85df92b15e9890cf322f2ec061342'),
}

STEP_P_REVIEW_INPUT = {
    C: (8237, 'dd3f33ea02854c0c3a3d9601d02cc476d214ad92670e97b5874dc22f64cccc35'),
    H: (11857, '78f6ade531c9a6817c7bfa811529702dc1d4d5dd621c9c7eaa9172f92c01f102'),
}


class Blocked(Exception):
    """Only report controlled labels, never candidate text or arbitrary filenames."""


def require(ok, label):
    if not ok:
        raise Blocked(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, stderr=subprocess.DEVNULL)


def inventory(staged):
    # Include ignored files too. Reject unknown paths before opening their contents.
    names = set(git('ls-files', '--cached', '--others', '-z').decode().split('\0')) - {''}
    manifest = ROOT / BASELINE
    require(not manifest.parent.is_symlink() and not manifest.is_symlink()
            and manifest.is_file(), 'baseline file')
    require(manifest.stat().st_size < 20_000, 'oversized baseline')
    raw = manifest.read_bytes()
    require(digest(raw) == BASELINE_HASH, 'baseline integrity')
    baseline = json.loads(raw)
    require(names == set(baseline) | NEW | P1, 'GATE-03 unexpected or missing path')
    data = {}
    for name in sorted(names):
        path = ROOT / name
        require(not any(p.is_symlink() for p in [path, *path.parents] if p != ROOT)
                and path.is_file() and path.stat().st_size <= 5_000_000,
                'GATE-03 unsafe or missing file')
        require(bool(path.stat().st_mode & 0o111) == (name == 'governance/pre-commit'),
                'GATE-03 executable mode')
        data[name] = path.read_bytes()
    for name in baseline.keys() - EDIT - P1_EDIT:
        require(digest(data[name]) == baseline[name], 'GATE-03 out-of-scope edit: ' + name)
    for name, expected in FROZEN.items():
        require(digest(data[name]) == expected, 'protected tooling changed')
    if staged:
        index = git('ls-files', '--stage', '-z').decode().split('\0')[:-1]
        require(len(index) == len(names), 'GATE-03 incomplete index')
        for entry in index:
            meta, name = entry.split('\t', 1)
            mode, oid, stage = meta.split()
            expected = '100755' if name == 'governance/pre-commit' else '100644'
            require(stage == '0' and mode == expected and git('cat-file', 'blob', oid) == data[name],
                    'GATE-03 index differs from checked files')
    return data, baseline


def ledgers(files, baseline, base=None):
    dates = []
    previous = {}
    changed = False
    if base:
        require(re.fullmatch('HEAD|[0-9a-f]{40}', base), 'invalid base')
        commit = git('rev-parse', '--verify', base + '^{commit}').decode().strip()
        if commit != INITIAL:
            previous = {name: git('show', commit + ':' + name) for name in (C, H)}
            changed = bool(git('diff', '--no-ext-diff', '--no-textconv', '--name-only', commit, '--')
                           or git('ls-files', '--others', '-z'))
    for name, letter, size in [(C, 'C', 1347), (H, 'H', 2307)]:
        raw = files[name]
        require(digest(raw[:size]) == baseline[name], 'GATE-18 historical prefix changed')
        size, expected = CHECKPOINTS[name]
        require(digest(raw[:size]) == expected, 'GATE-18 checkpoint prefix changed')
        size, expected = LOCAL_CHECKPOINTS[name]
        require(digest(raw[:size]) == expected, 'GATE-18 local prefix changed')
        size, expected = ACCESS_CHECKPOINTS[name]
        require(digest(raw[:size]) == expected, 'GATE-18 access prefix changed')
        size, expected = STEP_B_CHECKPOINTS[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step B prefix changed')
        size, expected = STEP_E_CHECKPOINTS[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step E prefix changed')
        size, expected = STEP_F_CHECKPOINTS[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step F prefix changed')
        size, expected = STEP_G_CHECKPOINTS[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step G prefix changed')
        size, expected = STEP_H_CHECKPOINTS[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step H prefix changed')
        for size, expected in STEP_K_INPUTS[name]:
            require(digest(raw[:size]) == expected, 'GATE-18 Step K input prefix changed')
        size, expected = STEP_L_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step L prefix changed')
        size, expected = STEP_M_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step M prefix changed')
        size, expected = STEP_N_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step N prefix changed')
        size, expected = STEP_P_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step P prefix changed')
        size, expected = STEP_P_REVIEW_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step P review prefix changed')
        size, expected = STEP_P_C30_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step P C30 prefix changed')
        size, expected = STEP_P_C31_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step P C31 prefix changed')
        size, expected = STEP_Q_C35_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step Q C35 prefix changed')
        size, expected = STEP_R_C36_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step R C36 prefix changed')
        size, expected = STEP_S_C37_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step S C37 prefix changed')
        size, expected = STEP_T_C38_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step T C38 prefix changed')
        size, expected = STEP_U_C39_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step U C39 prefix changed')
        size, expected = STEP_V_C40_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step V C40 prefix changed')
        size, expected = STEP_Y_C43_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step Y C43 prefix changed')
        size, expected = STEP_Z_C44_INPUT[name]
        require(digest(raw[:size]) == expected, 'GATE-18 Step Z C44 prefix changed')
        if previous:
            require(raw.startswith(previous[name]), 'GATE-18 base history changed')
            size = len(previous[name])
            require(not changed or len(raw) > size, 'GATE-18 missing new pair')
        text = raw.decode()
        headers = list(re.finditer(r'^## (\d{4}-\d{2}-\d{2}) · ' + letter + r'(\d+)\n', text, re.M))
        require(len(headers) >= 6 and len(headers) == text.count('\n## '), 'GATE-18 entry format')
        days = []
        for n, match in enumerate(headers, 1):
            stop = headers[n].start() if n < len(headers) else len(text)
            require(match[2] == f'{n:02}' and text[match.end():stop].strip(), 'GATE-18 sequence or body')
            days.append(date.fromisoformat(match[1]))
        require(days == sorted(days), 'GATE-18 chronology')
        if len(raw) != size:
            require(raw[size:].startswith(b'\n## '), 'GATE-18 undated tail')
        dates.append(days)
    require(dates[0] == dates[1], 'GATE-18 unpaired histories')


class Document(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids, self.links, self.images, self.articles = set(), [], {}, set()
        self.current = None
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        require(tag not in ('script', 'iframe', 'object', 'form', 'base') and
                not any(k.startswith('on') for k in a), 'active design content')
        if 'id' in a:
            require(a['id'] not in self.ids, 'duplicate HTML id')
            self.ids.add(a['id'])
        if 'href' in a:
            self.links.append(a['href'])
        if tag == 'article':
            self.current = a['id']
            self.articles.add(self.current)
        if tag == 'img':
            require(a['src'].startswith('data:image/webp;base64,'), 'nonlocal image')
            if self.current:
                self.images[self.current] = base64.b64decode(a['src'].split(',')[1], validate=True)

    def handle_endtag(self, tag):
        if tag == 'article':
            self.current = None


def links(files, pages):
    for name, raw in files.items():
        if name.endswith('.md'):
            refs = re.findall(r'\]\(([^)]+)\)', raw.decode())
        elif name in pages:
            refs = pages[name].links
        else:
            continue
        for ref in refs:
            if ref.startswith('https://'):
                continue
            path, _, anchor = unquote(ref).partition('#')
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name
            require(target in files, 'GATE-10 broken link in ' + name)
            if anchor:
                if target in pages:
                    ids = pages[target].ids
                else:
                    ids = {h.lower().replace(' ', '-') for h in re.findall(
                        r'^#+ (.+)$', files[target].decode(), re.M)}
                require(anchor in ids, 'GATE-10 broken fragment in ' + name)


def identifiers(files, path, pattern, count):
    found = re.findall('^(' + pattern + r') ', files[path].decode(), re.M)
    require(len(found) == len(set(found)) == count, 'GATE-17 IDs in ' + path)
    return set(found)


def hygiene(files):
    # Narrow rejection rules only. No matched content, path or digest in errors.
    markers = (rb'-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----',
               rb'(?i)\bauthorization:\s*bearer\s+[a-z0-9._~-]{20,}',
               rb'(?i)\b(?:postgres(?:ql)?|redis)://[^\s:/]+:[^\s@]+@')
    for name, raw in files.items():
        if not name.endswith('.webp'):
            require(not any(re.search(pattern, raw) for pattern in markers),
                    'GATE-06 restricted marker; stop for private review')


def mapping(files):
    rows = re.findall(r'^([A-Z0-9]+) \[([^]]+)\]\(([^)]+)\)', files[INDEX].decode(), re.M)
    require(len(rows) == len({i for i, _, _ in rows}) == len(files) and
            {n for _, n, _ in rows} == set(files) and all(
                posixpath.normpath('docs/' + url) == name for _, name, url in rows),
            'GATE-17 registry mismatch')
    for path, prefix, start, end in [('agents/02-GATES.md', 'GATE-', 0, 21),
                                     ('agents/workflows/ROUTES.md', 'T', 1, 16),
                                     ('docs/security/BLOCKERS.md', '', 1, 23)]:
        require(identifiers(files, path, prefix + r'\d{2}', end - start) ==
                {f'{prefix}{n:02}' for n in range(start, end)}, 'GATE-17 incomplete register')
    features = identifiers(files, 'docs/FEATURE-REGISTRY.md', r'F\d+', 14)
    requirements = identifiers(files, 'docs/REQUIREMENT-TRACEABILITY.md', r'REQ-[A-Z]+-\d+', 21)
    pages = {name: Document(files[name].decode()) for name in (ATLAS, BOARD)}
    links(files, pages)
    records = list(csv.DictReader(io.StringIO(files[DESIGN + 'SCREENS.csv'].decode())))
    board, atlas = pages[BOARD], pages[ATLAS]
    require(len(records) == 32 and {r['id'] for r in records} == board.articles and
            {r['feature'] for r in records} == features and
            atlas.articles <= {r['atlas'].split('#')[1] for r in records}, 'design coverage')
    for row in records:
        key = row['id']
        require(row['related_requirement'] in requirements and
                row['webp'] == f'boards/{key}.webp' and
                row['board'] == 'Scope-Board.html#' + key and
                row['source'] in {'Scope-Board.html#' + i for i in board.ids} and
                row['atlas'] in {'OmniFlow.html#' + i for i in atlas.ids} and
                board.images[key] == files[DESIGN + row['webp']], 'design row ' + key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', help='trusted prior Git commit (full SHA or HEAD)')
    parser.add_argument('--staged', action='store_true', help='require identical complete index')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    result = {'stage': 'P1-local', 'checks': 'BLOCKED', 'acceptance': 'BLOCKED',
              'GATE-19': 'PENDING',
              'GATE-20': 'NOT AUTHORIZED', 'phase1': 'LOCAL ONLY', 'phase2': 'LOCKED'}
    try:
        files, baseline = inventory(args.staged)
        hygiene(files)
        ledgers(files, baseline, args.base)
        mapping(files)
        snapshot = {name: digest(content) for name, content in files.items()}
        result.update(checks='PASS', files=len(files), staged=args.staged,
                      history_base=args.base or 'checkpoints only',
                      snapshot=digest(json.dumps(snapshot, sort_keys=True).encode()))
    except Blocked as exc:
        result['reason'] = str(exc)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError, csv.Error):
        result['reason'] = 'Unreadable inputs, invalid format or unavailable Git evidence'
    print(json.dumps(result) if args.json else '\n'.join(f'{k}: {v}' for k, v in result.items()))
    return 0 if result['checks'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
