"""Offline sampler checks. No connection to HA or Google Drive."""
import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

from jinja2 import Environment
import record_traffic as rec


class RecorderTests(unittest.TestCase):
    start = datetime.fromisoformat('2026-12-20T20:50:00-06:00')

    def test_render(self):
        t = self.start
        env = Environment()
        env.filters['to_json'] = json.dumps
        data = {rec.ENTITIES[k]: v for k, v in dict(
            balance='60', admissions='on', cutoff=(t+timedelta(minutes=10)).isoformat(),
            enter_ha_cars_s=str(2/60), exit_ha_cars_s=str(4/60)).items()}
        state = SimpleNamespace(state='100', last_changed=t)
        def states(key):
            return data.get(key, 'unknown')
        states.sensor = SimpleNamespace(msb_car_counter_enter_cars=state,
                                        msb_gate_counter_exit_cars=state)
        render = env.from_string(rec.template()).render
        args = dict(now=lambda: t, states=states, today_at=lambda _: t.replace(hour=21, minute=30),
                    as_datetime=lambda s, _: datetime.fromisoformat(s), as_local=lambda x: x,
                    is_number=lambda s: s.isdigit(), timedelta=timedelta)
        row = json.loads(render(**args))
        self.assertEqual(row['tablet_model'], '9:10 PM')
        self.assertEqual(row['advisory_eta'], 'unknown')
        data[rec.ENTITIES['balance']] = 'unavailable'
        self.assertEqual(json.loads(render(**args))['tablet_model'], 'Check counters')

    def test_windows(self):
        history = {}
        for i in range(16):
            row = rec.enrich(dict(issued=(self.start+timedelta(minutes=i)).isoformat(),
                                  entered=str(5*i), exited=str(i)), history)
        self.assertEqual(row['entered_15m_cars_min'], 5)
        self.assertEqual(row['exited_5m_cars_min'], 1)
        row = rec.enrich(dict(issued=(self.start+timedelta(minutes=16)).isoformat(),
                              entered='0', exited='unavailable'), history)
        self.assertIsNone(row['entered_1m_cars_min'])
        self.assertIsNone(row['exited_5m_cars_min'])
        row = rec.enrich(dict(issued=(self.start+timedelta(minutes=18)).isoformat(),
                              entered='5', exited='17'), history)
        self.assertIsNone(row['entered_1m_cars_min'])

    def test_refresh(self):
        auth = dict(access_token='old', refresh_token='test', client_id='client')
        error = HTTPError(rec.HA, 401, 'expired', {}, None)
        result = io.BytesIO(json.dumps(rec.ENTITIES).encode())
        with patch.object(rec, 'urlopen', side_effect=[error, result]), patch.object(
                rec, 'post', return_value=b'{"access_token":"new"}') as post:
            rec.sample(auth, b'{}')
            self.assertEqual(post.call_args.args[1]['client_id'], 'client')
            self.assertEqual(auth['access_token'], 'new')

    def test_republish(self):
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / 'test.csv'
            for data in (b'first', b'first\nsecond'):
                local.write_bytes(data)
                dest = rec.publish(local, Path(tmp)/'Traffic')
                self.assertEqual(dest.read_bytes(), data)


if __name__ == '__main__':
    unittest.main()
