from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import show_pc_traffic as pc


class ShowPC(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.local = Path(temp.name)/'Traffic'
        self.config = Path(temp.name)/'config'
        self.config.mkdir()
        (self.config/'configuration.yaml').touch()
        patched = patch.multiple(pc, ROOT=self.local, CONFIG=self.config)
        patched.start()
        self.addCleanup(patched.stop)

    def test_move(self):
        rel = Path('historical-recovery/nested/log.csv')
        source = self.config/'msb-traffic-backups'
        (source/rel.parent).mkdir(parents=True)
        (source/rel).write_bytes(b'abc')
        pc.migrate(False)
        self.assertTrue((source/rel).is_file())
        pc.migrate(True)
        self.assertFalse(source.exists())
        self.assertEqual((self.local/rel).read_bytes(), b'abc')
        self.assertTrue((self.config/'configuration.yaml').exists())

    def test_conflict(self):
        source = self.config/'msb-traffic-backups/manual'
        source.mkdir(parents=True)
        (source/'x').write_text('good')
        pc.migrate(False)
        (self.local/'manual/x').write_text('bad')
        with self.assertRaises(ValueError):
            pc.migrate(True)
        self.assertEqual((source/'x').read_text(),'good')

    def test_custom_package(self):
        pkg = self.config/'packages'
        pkg.mkdir()
        path = pkg/'counter_sd_backup.yaml'
        path.write_text('custom: {}')
        with self.assertRaises(ValueError):
            pc.retire(True)
        self.assertTrue(path.is_file())

    def test_schedule(self):
        with patch.object(pc,'capture') as capture, patch.object(pc,'verify_zip') as verify, patch.object(pc,'save_buckets',return_value=0) as buckets:
            pc.nightly(self.local, lambda: datetime(2027,1,1,0,15))
            capture.assert_not_called()
            buckets.assert_called_once_with(self.local)
            capture.side_effect = [ValueError('test'),None]
            self.assertEqual(pc.nightly(self.local, lambda: datetime(2027,1,1,0,45)),1)
            self.assertEqual(capture.call_count,2)
            self.assertEqual(capture.call_args.args[2],'2026-12-31')
            pc.nightly(self.local, lambda: datetime(2027,1,1,6,5))
            self.assertEqual(capture.call_count,2)
            self.assertEqual(verify.call_count,2)

    def test_season_folder(self):
        self.assertEqual(pc.show_year(datetime(2027,1,1,5,15)),2026)
        with self.assertRaises(ValueError):
            pc.season_root(2026,self.local)
        expected = self.local/'Sesonal Files/2026'
        expected.mkdir(parents=True)
        self.assertEqual(pc.season_root(2026,self.local),expected/'Traffic')
        (self.local/'Seasonal Files/2026').mkdir(parents=True)
        with self.assertRaises(ValueError):
            pc.season_root(2026,self.local)

    def test_new_source_blocks_delete(self):
        source = self.config/'msb-traffic-backups/manual'
        source.mkdir(parents=True)
        (source/'a').write_text('first')
        pc.migrate(False)
        (source/'b').write_text('late')
        with self.assertRaises(OSError):
            pc.migrate(True)
        self.assertTrue((source/'a').exists())
