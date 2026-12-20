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

    def test_history(self):
        from recover_counter_history import recover
        from unittest.mock import patch
        self.roots[2026] = self.roots[2025].parent/'2026'
        self.c.status.return_value = {'seasonFolder':'/CC/2026'}
        csv = b'12/31/2025,100\n2025-01-01,1'
        self.c.get.side_effect = lambda route,filename: io.BytesIO(self.data if filename.endswith('.zip') else csv)
        rows = {'/CC':{'2025':None},'/CC/2025':{'EnterLog.csv':len(csv),'TrafficJournal':None},
                '/':{'CC261123.zip':len(self.data)}}
        with patch('recover_counter_history.listing',side_effect=lambda c,f:rows[f]), patch(
                'archive_counter_seasons.listing',return_value=rows['/']):
            for _ in range(2):
                recover('Car',self.c,self.roots,Mock())
            paths = list(self.roots[2025].rglob('*.zip'))
            self.assertEqual(len(paths),1)
            with zipfile.ZipFile(paths[0]) as z:
                self.assertEqual(z.read('SD/EnterLog.csv'),csv)
            self.assertEqual(next(self.roots[2026].rglob('CC261123.zip')).read_bytes(),self.data)
            rows['/CC/2025']['EnterLog.csv'] += 1
            with self.assertRaisesRegex(ValueError,'Incomplete download'):
                recover('Car',self.c,self.roots,Mock())
            self.c.select.assert_called_with('/CC/2026')
            self.assertFalse(list(self.roots[2025].rglob('*.partial')))
