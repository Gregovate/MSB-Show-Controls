import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from inspect_counter_sd import inspect


class InventoryTest(unittest.TestCase):
    def test_bounded_and_restored(self):
        for wrong in (False, True):
            device = Mock()
            device.status.return_value = dict(device='espGateCounter', seasonFolder='/GC/2026')
            device.json.return_value = dict(device='espGateCounter')
            def reply(route):
                self.assertEqual(route, '/listFiles')
                folder = device.select.call_args.args[0]
                if wrong:
                    folder = '/other'
                return io.BytesIO((f'Files in {folder}:\nName\tSize (bytes)\tLast Write\n'
                                   '2026-TEST/\t(folder)\t-\nTrafficJournal/\t(folder)\t-\n'
                                   'old.zip\t123\tunknown\n').encode())
            device.get.side_effect = reply
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                if wrong:
                    with self.assertRaises(ValueError):
                        inspect('Gate',device)
                else:
                    inspect('Gate',device)
                    self.assertIn('review cutover archive',out.getvalue())
                    self.assertIn('review root ZIP',out.getvalue())
                    self.assertEqual(device.get.call_count,3)
            device.select.assert_called_with('/GC/2026')
