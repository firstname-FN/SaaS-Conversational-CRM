"""Negative cases against copies in memory. Never write to the real ledgers."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('checker', Path(__file__).with_name('check.py'))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class PolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, cls.baseline = check.inventory(False)

    def test_complete_candidate(self):
        check.mapping(self.files)
        check.ledgers(self.files, self.baseline)

    def test_forbidden_paths(self):
        current = check.git('ls-files', '--cached', '--others', '-z')
        for extra in (b'apps/web/index.ts', b'supabase/migrations/change.sql', b'.env', b'new.md'):
            with patch.object(check, 'git', return_value=current + extra + b'\0'):
                with self.assertRaisesRegex(check.Blocked, 'GATE-03'):
                    check.inventory(False)

    def test_partial_staging(self):
        names = check.git('ls-files', '--cached', '--others', '-z')
        with patch.object(check, 'git', side_effect=[names, b'']):
            with self.assertRaisesRegex(check.Blocked, 'incomplete index'):
                check.inventory(True)

    def test_index_content_and_mode(self):
        names = check.git('ls-files', '--cached', '--others', '-z')
        index = b''
        blobs = {}
        for n, (path, data) in enumerate(self.files.items()):
            mode = '100755' if path == 'governance/pre-commit' else '100644'
            blobs[str(n)] = data
            index += f'{mode} {n} 0\t{path}\0'.encode()

        def fake_git(*args):
            if args[0] == 'cat-file':
                return blobs[args[-1]]
            return index if '--stage' in args else names

        with patch.object(check, 'git', side_effect=fake_git):
            check.inventory(True)
            with self.assertRaisesRegex(check.Blocked, 'index differs'):
                with patch.dict(blobs, {'0': b'unreviewed'}):
                    check.inventory(True)
            index = index.replace(b'100755', b'100644')
            with self.assertRaisesRegex(check.Blocked, 'index differs'):
                check.inventory(True)

    def test_marker_is_not_echoed(self):
        fake = b'Authorization: Bearer ' + b'X' * 30
        with self.assertRaisesRegex(check.Blocked, 'GATE-06') as exc:
            check.hygiene({'example.md': fake})
        self.assertNotIn('XXX', str(exc.exception))

    def test_protected_art(self):
        read = Path.read_bytes
        with patch.object(Path, 'read_bytes', lambda p: b'changed' if p.name == 'V01.webp' else read(p)):
            with self.assertRaisesRegex(check.Blocked, 'out-of-scope'):
                check.inventory(False)

    def test_history_rewrite_and_truncation(self):
        for name in (check.C, check.H):
            for bad in (b'', b'!' + self.files[name][1:]):
                with self.assertRaisesRegex(check.Blocked, 'prefix'):
                    check.ledgers({**self.files, name: bad}, self.baseline)

    def test_paired_additions(self):
        changed = dict(self.files)
        for name, letter in [(check.C, 'C'), (check.H, 'H')]:
            n = self.files[name].count(b'\n## ') + 1
            changed[name] += f'\n## 2099-01-01 · {letter}{n:02}\nSynthetic entry.\n'.encode()
            if name == check.C:
                with self.assertRaisesRegex(check.Blocked, 'unpaired'):
                    check.ledgers(changed, self.baseline)
        check.ledgers(changed, self.baseline)
        for bad in ('\n## 2099-01-01 · C01\nDuplicate\n'.encode(), b'\n## malformed\n'):
            with self.assertRaises(check.Blocked):
                check.ledgers({**changed, check.C: changed[check.C] + bad}, self.baseline)

    def test_prior_revision_required(self):
        responses = [b'a' * 40, self.files[check.C], self.files[check.H], b'edited.md']
        with patch.object(check, 'git', side_effect=responses):
            with self.assertRaisesRegex(check.Blocked, 'missing new pair'):
                check.ledgers(self.files, self.baseline, 'HEAD')
        responses[1] += b'previous entry\n'
        with patch.object(check, 'git', side_effect=responses):
            with self.assertRaisesRegex(check.Blocked, 'base history'):
                check.ledgers(self.files, self.baseline, 'HEAD')

    def test_duplicate_registry(self):
        bad = self.files[check.INDEX].replace(b'K [docs/security/', b'A [docs/security/', 1)
        with self.assertRaisesRegex(check.Blocked, 'registry'):
            check.mapping({**self.files, check.INDEX: bad})

    def test_missing_fragment(self):
        bad = self.files['AGENTS.md'] + b'\n[example](docs/design/OmniFlow.html#absent)\n'
        with self.assertRaisesRegex(check.Blocked, 'fragment'):
            check.mapping({**self.files, 'AGENTS.md': bad})

    def test_unmapped_visual(self):
        with self.assertRaisesRegex(check.Blocked, 'design row'):
            check.mapping({**self.files, 'docs/design/boards/V01.webp': b'changed'})

    def test_missing_gate(self):
        name = 'agents/02-GATES.md'
        with self.assertRaisesRegex(check.Blocked, 'IDs'):
            check.mapping({**self.files, name: self.files[name].replace(b'GATE-19', b'GATE-20')})


if __name__ == '__main__':
    unittest.main(verbosity=2)
