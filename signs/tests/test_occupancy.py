"""Exercise the installed HA occupancy templates against Gate MQTT reports."""
from datetime import datetime, timedelta
from pathlib import Path
import re
import unittest
from zoneinfo import ZoneInfo

from jinja2 import Environment
import yaml

PACKAGE = yaml.safe_load((Path(__file__).resolve().parents[2] /
                          'ha/packages/traffic_analytics.yaml').read_text())
SENSORS = {s['unique_id']: s for g in PACKAGE['template'] for s in g.get('sensor', [])}
CENTRAL = ZoneInfo('America/Chicago')


class OccupancyTests(unittest.TestCase):
    def setUp(self):
        self.clock = datetime(2026, 11, 27, 17, 1, tzinfo=CENTRAL)
        self.state = {
            'binary_sensor.msb_show_open': 'on',
            'binary_sensor.msb_gate_counter_online': 'on',
            'sensor.msb_gate_occupancy_sample_time': '2026-11-27 17:00:58',
            'sensor.msb_gate_occupancy_session': 'READY',
            'sensor.msb_gate_occupancy_raw': '0',
            'input_datetime.msb_signs_public_start_date': '2026-11-27',
            'input_datetime.msb_show_end_date': '2026-12-31',
            'input_datetime.msb_show_down_date': '2026-12-24',
            'input_datetime.msb_show_start_time': '17:00:00',
        }
        self.fresh_counts()
        self.state['sensor.msb_gate_entrance_stamp'] = 'legacy'
        self.env = Environment()
        self.env.filters['regex_match'] = lambda s, pattern: re.match(pattern, s) is not None
        self.env.globals.update(is_number=lambda v: re.fullmatch(r'-?[0-9]+', v) is not None, now=lambda: self.clock, strptime=self.parse,
                                states=lambda e: self.state.get(e, 'unknown'),
                                is_state=lambda e, v: self.state.get(e) == v)

    def fresh_counts(self, entered=573, exited=None):
        date = self.clock.strftime('%Y%m%d')
        wall = int(self.clock.timestamp() + self.clock.utcoffset().total_seconds())
        self.state['sensor.msb_audit_official_entries'] = f'{date},{entered},{wall}'
        if exited is not None:
            self.state['sensor.msb_audit_official_exits'] = f'{date},{exited},{wall}'

    def test_sunday_dropout_and_recovery(self):
        self.clock = self.clock.replace(day=29, hour=19, minute=27, second=37)
        self.fresh_counts(exited=545)
        self.state['sensor.msb_audit_official_entries'] = '20261129,573,1795980432'
        self.state['sensor.msb_gate_occupancy_raw'] = 'unknown'
        self.assertEqual(self.reading(), '28')
        self.assertEqual(self.state['sensor.msb_occupancy_source'], 'Calculated')
        self.state['sensor.msb_gate_occupancy_raw'] = '28'
        self.state['sensor.msb_gate_occupancy_sample_time'] = '2026-11-29 19:27:37'
        self.assertEqual(self.reading(), '28')
        self.assertEqual(self.state['sensor.msb_occupancy_source'], 'Gate')
        self.state['sensor.msb_gate_entrance_stamp'] = '1795979000'
        self.assertEqual(self.reading(), '28')
        self.assertEqual(self.state['sensor.msb_occupancy_source'], 'Calculated')
        self.clock += timedelta(minutes=3)
        self.assertEqual(self.reading(), 'unavailable')
        self.fresh_counts()
        self.assertEqual(self.reading(), 'unavailable')
        self.state['sensor.msb_audit_official_exits'] = '20261128,545,1795980432'
        self.assertEqual(self.reading(), 'unavailable')

    @staticmethod
    def parse(value, fmt, fallback):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            return fallback

    def reading(self):
        self.state['sensor.msb_gate_occupancy_diagnostic'] = self.render_sensor('msb_gate_occupancy_diagnostic')
        return self.render_sensor('msb_in_park_cars_canonical')

    def test_off_show_receiver_readback(self):
        self.state['binary_sensor.msb_show_open'] = 'off'
        self.state['sensor.msb_gate_occupancy_session'] = 'TEST'
        for value in ('-3', '0', '12'):
            self.state['sensor.msb_gate_occupancy_raw'] = value
            self.assertEqual(self.reading(), 'unavailable')
            self.assertEqual(self.state['sensor.msb_gate_occupancy_diagnostic'], value)
        self.clock += timedelta(minutes=3)
        self.assertEqual(self.render_sensor('msb_gate_occupancy_diagnostic'), 'unavailable')

    def render_sensor(self, uid):
        spec = SENSORS[uid]
        if uid == 'msb_in_park_cars_canonical':
            self.state['sensor.msb_occupancy_source'] = self.render_sensor('msb_occupancy_source')
        if 'availability' in spec and self.env.from_string(spec['availability']).render().strip() != 'True':
            return 'unavailable'
        return self.env.from_string(spec['state']).render().strip()

    def test_valid_zero_and_signed_readings(self):
        for value in ('0', '18', '-2'):
            self.state['sensor.msb_gate_occupancy_raw'] = value
            self.assertEqual(self.reading(), value)

    def test_bad_and_offline_inputs(self):
        for key, value in [('sensor.msb_gate_occupancy_raw', v)
                           for v in ('unknown', 'unavailable', '', 'invalid', '2.5')] + [
                ('sensor.msb_gate_occupancy_session', 'TEST'),
                ('sensor.msb_gate_occupancy_sample_time', 'rtc-not-ready'),
                ('sensor.msb_gate_occupancy_sample_time', '2026-11-27 16:59:59'),
                ('sensor.msb_gate_occupancy_sample_time', '2026-11-27 17:01:06'),
                ('binary_sensor.msb_gate_counter_online', 'off')]:
            with self.subTest(key=key, value=value):
                original = self.state[key]
                self.state[key] = value
                self.assertEqual(self.reading(), 'unavailable')
                self.state[key] = original

    def test_stale_retained_sample_and_recovery(self):
        self.clock += timedelta(minutes=3)
        self.assertEqual(self.reading(), 'unavailable')
        self.fresh_counts()
        self.state['sensor.msb_gate_occupancy_sample_time'] = '2026-11-27 17:04:00'
        self.assertEqual(self.reading(), '0')

    def test_last_car_leaves_after_admissions_and_official_logging_close(self):
        self.clock = self.clock.replace(hour=20, minute=59)
        self.fresh_counts(entered=102, exited=101)
        dated = self.state['sensor.msb_audit_official_exits']
        # Three equipment exits preceded the official window after a lead reset.
        self.state['sensor.msb_gate_live_exit_sample'] = dated.replace(',101,', ',104,')
        baseline, = [g for g in PACKAGE['template'] if 'msb_show_exit_baseline' in
                     [s['unique_id'] for s in g.get('sensor', [])]]
        guard = self.env.from_string(baseline['conditions'][0]['value_template'])
        self.assertEqual(guard.render().strip(), 'True')
        self.state['sensor.msb_show_exit_baseline'] = self.env.from_string(
            baseline['sensor'][0]['state']).render().strip()
        self.state['binary_sensor.msb_show_open'] = 'off'
        self.state['sensor.msb_gate_counter_exit_cars'] = '104'
        self.assertEqual(self.reading(), '1')
        self.clock += timedelta(hours=1)
        self.assertEqual(self.reading(), 'unavailable')
        self.fresh_counts(entered=102, exited=101)
        dated = self.state['sensor.msb_audit_official_exits']
        self.state['sensor.msb_gate_live_exit_sample'] = dated.replace(',101,', ',104,')
        self.assertEqual(self.reading(), '1')
        self.state['sensor.msb_gate_counter_exit_cars'] = '105'
        self.assertEqual(self.reading(), '0')
        self.state['sensor.msb_show_exit_baseline'] = '20261126,3'
        self.assertEqual(self.reading(), 'unavailable')

    def test_closed_reset_preseason_and_extension(self):
        for day, hour, minute, opened, expected in [
                (25, 17, 0, 'on', 'unavailable'), (27, 16, 59, 'off', 'unavailable'),
                (27, 21, 10, 'on', '0'), (27, 21, 20, 'off', 'unavailable')]:
            self.clock = self.clock.replace(day=day, hour=hour, minute=minute)
            self.fresh_counts()
            self.state['binary_sensor.msb_show_open'] = opened
            self.state['sensor.msb_gate_occupancy_sample_time'] = self.clock.strftime('%Y-%m-%d %H:%M:%S')
            self.assertEqual(self.reading(), expected)

    def test_null_heartbeat_and_snapshot(self):
        mqtt_sensor = next(s for s in PACKAGE['mqtt']['sensor'] if s['unique_id'] == 'msb_gate_occupancy_sample_time')
        t = self.env.from_string(mqtt_sensor['value_template'])
        self.assertEqual(t.render(value_json={'now': '2026-11-27 17:01:00', 'inpark': None}), 'unknown')
        self.assertEqual(t.render(value_json={'now': '2026-11-27 17:01:00', 'inpark': 0}), '2026-11-27 17:01:00')
        attribute = SENSORS['msb_traffic_status_snapshot']['attributes']['in_park_cars']
        self.assertEqual(self.env.from_string(attribute).render(), 'None')

    def test_opening_night_analytics_with_unavailable_diagnostic(self):
        self.clock = self.clock.replace(hour=17, minute=30, second=42)
        self.fresh_counts()
        self.state.update({
            'sensor.msb_gate_occupancy_diagnostic': 'unavailable',
            'sensor.msb_gate_occupancy_raw': '100',
            'sensor.msb_gate_occupancy_sample_time': '2026-11-27 17:30:38',
            'binary_sensor.msb_gate_counter_gate_counter_online': 'on',
            'binary_sensor.msb_gatecounter_analytics_active': 'on',
            # Controlled rates exercise the estimates. They are not field measurements.
            'sensor.msb_exit_rate_cars_min': '4',
            'sensor.msb_enter_rate_cars_min': '5',
            'sensor.msb_flow_delta_cars_min': '1',
        })
        chain = [
            ('msb_in_park_cars_canonical', '100'),
            ('msb_in_park_cars_band', 'medium'),
            ('msb_travel_time_estimate_min', '25.0'),
            ('msb_travel_time_band', 'busy'),
            ('msb_traffic_pressure', 'medium'),
            ('msb_traffic_status', 'light'),
            ('msb_traffic_status_snapshot', 'light'),
        ]
        for delay in (0, 121):
            self.clock += timedelta(seconds=delay)
            for uid, fresh_value in chain:
                value = self.render_sensor(uid)
                self.assertEqual(value, fresh_value if delay == 0 else 'unavailable', uid)
                self.state['sensor.' + uid] = value

    def test_public_traffic_thresholds(self):
        for cars, expected in [(0, 'light'), (99, 'light'), (100, 'light'), (101, 'moderate'),
                               (129, 'moderate'), (145, 'moderate'), (146, 'busy'), (220, 'busy'),
                               (-1, 'unavailable'), ('unknown', 'unavailable')]:
            with self.subTest(cars=cars):
                self.state['sensor.msb_in_park_cars_canonical'] = str(cars)
                self.assertEqual(self.render_sensor('msb_traffic_status'), expected)

    def test_negative_opening_night_balance_is_visible_but_cannot_rate_traffic(self):
        self.state['sensor.msb_gate_occupancy_raw'] = '-60'
        self.state['sensor.msb_in_park_cars_canonical'] = self.reading()
        self.assertEqual(self.state['sensor.msb_in_park_cars_canonical'], '-60')
        for uid in ('msb_travel_time_estimate_min', 'msb_traffic_status',
                    'msb_travel_time_band', 'msb_in_park_cars_band',
                    'msb_traffic_status_snapshot', 'msb_traffic_status_json'):
            self.assertEqual(self.render_sensor(uid), 'unavailable', uid)
