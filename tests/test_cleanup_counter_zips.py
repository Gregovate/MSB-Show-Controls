import io
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import cleanup_counter_zips as cleanup


class Cleanup(unittest.TestCase):
    def setUp(self):
        self.c = Mock()
        self.c.status.return_value = dict(seasonFolder='/CC/2026', firmware='2026.12.18.6',
            countsReady=True, journalHealth='OK', journalArchive='IDLE')
        self.name, _, _, size, self.sha = cleanup.FILES['Car'][0]
        self.rows = {self.name:size, 'EnterLog.csv':4821, 'CC':None}
        self.c.get.side_effect = [io.BytesIO(), io.BytesIO(b'File deleted successfully: /CC261123.zip')]
        for key, result in [('verify', None), ('listing', self.rows), ('read_file', (size,self.sha))]:
            p = patch.object(cleanup,key,return_value=result)
            setattr(self,key,p.start())
            self.addCleanup(p.stop)

    def check(self, apply):
        cleanup.run('Car', self.c, {2026:Path('test')}, Mock(), apply)

    def test_preview(self):
        self.check(False)
        self.c.get.assert_called_once_with('/download',filename=self.name)
        self.c.select.assert_called_with('/CC/2026')

    def test_change(self):
        self.read_file.return_value = (542207,'different')
        with self.assertRaises(ValueError):
            self.check(True)
        self.c.get.assert_called_once_with('/download',filename=self.name)
        self.c.select.assert_called_with('/CC/2026')

    def test_apply(self):
        self.listing.side_effect = [self.rows,self.rows,{'EnterLog.csv':4821,'CC':None}]
        self.check(True)
        self.c.get.assert_called_with('/delete',filename=self.name)
        self.c.select.assert_called_with('/CC/2026')

    def test_busy(self):
        self.c.status.return_value['journalArchive'] = 'BUSY'
        with self.assertRaises(RuntimeError):
            self.check(True)
        self.c.get.assert_not_called()
