import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from archive_counter_seasons import collect


class Archives(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.roots = {year:Path(tmp.name)/str(year) for year in (2024,2025)}
        self.c = Mock()
        self.c.status.return_value = {'seasonFolder':'/GC/2026'}
        self.c.get.side_effect = self.request
        b = io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:
            z.writestr('ExitLog.csv','data')
        self.data = b.getvalue()

    def request(self, route, **kw):
        folder = self.c.select.call_args.args[0]
        if route == '/download':
            self.assertIn(kw['filename'],('GC2024.zip','GC2025.zip'))
            return io.BytesIO(self.data)
        self.assertEqual(route,'/listFiles')
        rows = {'/':f'GC2024.zip\t{len(self.data)}\t-\nother.zip\t1\t-\n',
                '/GC':'2025/\t(folder)\t-\n2026-TEST/\t(folder)\t-\n',
                '/GC/2025':f'GC2025.zip\t{len(self.data)}\t-\n'}
        return io.BytesIO(f'Files in {folder}:\nName\tSize (bytes)\tLast Write\n{rows[folder]}'.encode())

    def test_rerun_and_conflicting_copy(self):
        for _ in range(2):
            self.assertEqual(collect('Gate',self.c,self.roots,Mock()),{2024,2025})
        path = next(self.roots[2025].rglob('GC2025.zip'))
        path.write_bytes(b'original')
        collect('Gate',self.c,self.roots,Mock())
        self.assertEqual(path.read_bytes(),b'original')
        self.assertEqual(next(path.parent.glob('*-SD-*.zip')).read_bytes(),self.data)
        self.c.select.assert_called_with('/GC/2026')

    def test_bad_zip(self):
        self.data = b'broken'
        with self.assertRaises(zipfile.BadZipFile):
            collect('Gate',self.c,self.roots,Mock())
        self.assertFalse(list(self.roots[2024].rglob('*.*')))
        self.c.select.assert_called_with('/GC/2026')
