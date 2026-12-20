import tempfile
import unittest
from pathlib import Path
from tools.move_msb_recovery import transfer


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / 'local'
        self.ha = Path(temp.name) / 'server'
        self.rel = Path('CarCounter/CarCounter-2026-12-19-222446-551226.zip')
        (self.src / self.rel.parent).mkdir(parents=True)
        (self.src / self.rel).write_bytes(b'zip')
        (self.src / 'folder/empty').mkdir(parents=True)
        (self.src / 'folder/.bin').write_bytes(b'original')

    def test_copy_then_move(self):
        transfer(self.src, self.ha)
        self.assertTrue(self.src.exists())
        transfer(self.src, self.ha, True)
        self.assertFalse(self.src.exists())
        self.assertEqual((self.ha / 'manual' / self.rel).read_bytes(), b'zip')
        archive = self.ha / 'historical-recovery'
        self.assertEqual((archive / self.rel).read_bytes(), b'zip')
        self.assertTrue((archive / 'folder/empty').is_dir())
        self.assertEqual((archive / 'folder/.bin').read_bytes(), b'original')

    def test_conflict_keeps_all_sources(self):
        transfer(self.src, self.ha)
        target = self.ha / 'manual' / self.rel
        target.write_bytes(b'bad')
        with self.assertRaises(ValueError):
            transfer(self.src, self.ha, True)
        self.assertEqual(target.read_bytes(), b'bad')
        self.assertEqual((self.src / self.rel).read_bytes(), b'zip')
        self.assertEqual((self.src / 'folder/.bin').read_bytes(), b'original')
