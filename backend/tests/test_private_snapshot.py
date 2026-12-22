from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


spec = spec_from_file_location('private_snapshot', Path(__file__).resolve().parents[2] / 'scripts/private_snapshot.py')
snapshot = module_from_spec(spec)
spec.loader.exec_module(snapshot)


class Backups(unittest.TestCase):
    def test_check_archive_restore_and_detect_corruption(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source = base / 'source'
            source.mkdir()
            (source / 'paper.pdf').write_bytes(b'synthetic')
            dump = base / 'fake.dump'
            dump.write_bytes(b'PGDMP-fixture')
            target = base / 'backup'
            snapshot.create(source, dump, target)
            with patch.object(snapshot.subprocess, 'run') as aws:
                snapshot.archive(target, 's3://example-private/backups')
                self.assertEqual(aws.call_count, 3)
                self.assertIn('manifest.json', aws.call_args.args[0][3])
            dest = base / 'restored'
            snapshot.restore(target, dest)
            self.assertEqual((dest / 'data/paper.pdf').read_bytes(), b'synthetic')
            with self.assertRaises(ValueError):
                snapshot.restore(target, dest)
            (target / 'data/paper.pdf').write_bytes(b'corrupt')
            with self.assertRaises(ValueError):
                snapshot.restore(target, base / 'broken')
