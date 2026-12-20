"""Synthetic closing scenarios. Execute with python tools/test_replay_clearance.py."""
import unittest
from datetime import datetime, timedelta

from replay_clearance import CST, as_datetime, history, load_templates, render


class ClearanceTest(unittest.TestCase):
    templates = load_templates()
    end = datetime(2026, 12, 19, 21, tzinfo=CST)

    def evaluate(self, minutes=0, n=60, incoming=2, outgoing=4, age=0,
                 entry_age=900, extension=0, **options):
        now = self.end + timedelta(minutes=minutes)
        return render(self.templates, now, self.end + timedelta(minutes=extension),
                      100+n, 100, now-timedelta(seconds=entry_age),
                      now-timedelta(seconds=age), incoming/60,
                      outgoing/60 if outgoing is not None else None, **options)

    def test_net_flow(self):
        # 60 - 2*10 = 40 at close, then ten minutes to drain.
        self.assertEqual(as_datetime(self.evaluate(-10, entry_age=30)[1]),
                         self.end + timedelta(minutes=10))
        self.assertEqual(float(self.evaluate(-10)[2]), 15)  # stale entry fallback

    def test_extension_does_not_move_lights_out(self):
        self.assertEqual(self.evaluate(extension=20)[3], "Review LOR extension")
        self.assertEqual(self.evaluate(n=120)[3], "Review LOR extension")

    def test_recent_arrival(self):
        self.assertEqual(as_datetime(self.evaluate(n=13, entry_age=75)[1]),
                         self.end + timedelta(minutes=11, seconds=45))

    def test_bad_inputs(self):
        for options in [dict(healthy=False), dict(outgoing=0), dict(age=121),
                        dict(outgoing=None), dict(force="on"), dict(n=-2), dict(n=0)]:
            _, eta, margin, lor, igloo = self.evaluate(**options)
            self.assertEqual((eta, margin, lor), ("unknown", "unknown", "Verify manually"))
            self.assertTrue(igloo.startswith("Hold"))
        self.assertIn("radio", self.evaluate(n=0)[4])
        self.assertIn("drive through", self.evaluate(n=-1)[4])

    def test_quiet_gate(self):
        self.assertEqual(self.evaluate(1, age=60)[1], self.evaluate()[1])
        self.assertIn("stragglers", self.evaluate(1, age=60, n=1)[4])

    def test_no_future_data(self):
        times = [self.end + timedelta(seconds=s) for s in (-300, -1, 0, 1)]
        self.assertEqual(history(times, self.end), (3, self.end, 2/300))

    def test_before_window(self):
        self.assertEqual(self.evaluate(-31)[3:], ["Idle", "Idle"])


if __name__ == "__main__":
    unittest.main()
