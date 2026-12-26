#!/usr/bin/env python3
"""Offline duration regressions, including the original 141 r1 bytes."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audio import processing as p
from audio.policy import choose_fallback


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'runs/141-20261225-r1/audio/141_31_9_r1.mp3'
FIXTURE_SHA256 = 'da459bf40658f71ddecb8dcbe488e7a71dbaf4f96de310a0dc30fa6f956f4475'


class SpeedCorrectionTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.r1 = self.root / 'r1.mp3'
        self.r2 = self.root / 'r2.mp3'

    def mocked_encode(self, source, factor, path):
        self.assertEqual(source, self.r1)
        self.assertGreaterEqual(factor, p.MIN_ATEMPO)
        self.assertLessEqual(factor, p.MAX_ATEMPO)
        path.write_bytes(b'candidate')

    def test_141_exact_duration_shortfall_is_recalibrated(self):
        self.r1.write_bytes(b'original')
        d1 = 6.138776
        factor = p.normalized_atempo(10/d1)[0]
        with patch.object(p, 'speed_mp3', side_effect=self.mocked_encode) as speed, \
                patch.object(p, 'duration', side_effect=[12.486531, 12.617143]):
            result = p.encode_normalized_mp3(self.r1, self.r2, 10, d1, factor)
        self.assertEqual(speed.call_count, 2)
        self.assertAlmostEqual(result['encoder_atempo'], 0.48209838610916916)
        self.assertAlmostEqual(result['r2_duration_error'], 0.007756572743550905)
        self.assertAlmostEqual(result['r2_theoretical_duration'], 12.60938642725645)
        self.assertEqual(self.r1.read_bytes(), b'original')
        self.assertEqual(self.r2.read_bytes(), b'candidate')

    def test_long_output_recalibrates_without_acceleration(self):
        self.r1.write_bytes(b'original')
        d1 = 6.0
        factor = 0.5
        with patch.object(p, 'speed_mp3', side_effect=self.mocked_encode) as speed, \
                patch.object(p, 'duration', side_effect=[12.18, 12.02]):
            result = p.encode_normalized_mp3(self.r1, self.r2, 9, d1, factor)
        self.assertEqual(speed.call_count, 2)
        self.assertGreater(result['encoder_atempo'], factor)
        self.assertLessEqual(result['encoder_atempo'], 1)

    def test_no_convergence_keeps_old_bytes_and_does_not_authorize_fallback(self):
        self.r1.write_bytes(b'original')
        self.r2.write_bytes(b'prior')
        with patch.object(p, 'speed_mp3', side_effect=self.mocked_encode) as speed, \
                patch.object(p, 'duration', return_value=11.8):
            with self.assertRaises(p.AudioDurationError):
                p.encode_normalized_mp3(self.r1, self.r2, 9, 6, 0.5)
        self.assertEqual(speed.call_count, 1 + p.MAX_ENCODER_RETRIES)
        self.assertEqual(self.r1.read_bytes(), b'original')
        self.assertEqual(self.r2.read_bytes(), b'prior')
        self.assertFalse(list(self.root.glob('.speed-*')))
        decision = choose_fallback('Exodus.31.9',
            {'FAILURE_CODE': 'POCKETTORAH_DURATION_OUT_OF_TOLERANCE'}, {},
            {'eligible_pockettorah_failure_codes': ['POCKETTORAH_SOURCE_TRUNCATED']})
        self.assertIsNone(decision['selected_source'])

    def test_naturally_slow_mp3_is_copied_without_reencoding(self):
        self.r1.write_bytes(b'original')
        with patch.object(p, 'speed_mp3') as speed, patch.object(p, 'duration', return_value=12):
            result = p.encode_normalized_mp3(self.r1, self.r2, 7, 12, 1.)
        speed.assert_not_called()
        self.assertEqual(result['encoder_atempo'], 1)
        self.assertEqual(self.r2.read_bytes(), self.r1.read_bytes())

    def test_actual_141_audio_and_independent_verifier(self):
        self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
                         FIXTURE_SHA256)
        shutil.copyfile(FIXTURE, self.r1)
        d1 = p.duration(self.r1)
        words = {'words': [{} for _ in range(10)]}
        record = p.make_audio_record('Exodus.31.9', words, self.r1, self.r2, 'POCKETTORAH')
        self.assertAlmostEqual(d1, 6.138776, places=5)
        self.assertTrue(p.speed_accepted(p.duration(self.r2), d1/record['atempo'], 10))
        self.assertEqual(hashlib.sha256(self.r1.read_bytes()).hexdigest(), FIXTURE_SHA256)
        print('141 offline original:', record['encoder_attempts'], 'duration error',
              record['r2_duration_error'])
        manifest = {'status':'PASS','qa':{'MAPPING_CONFIRMED':True,
                    'SIGNAL_CHECKED':True,'MODEL_AUDIO_CHECKED':False},
                    'passage':{'chapter':31,'start_verse':9,'end_verse':9},
                    'expected_refs':['31:9'],'verses':[record], 'failed_verses':[]}
        path = self.root / 'audio_manifest.json'
        path.write_text(json.dumps(manifest))
        command = [sys.executable, str(Path(__file__).with_name('verify_audio.py')),
                   str(self.root)]
        verified = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        # A valid record should never be re-encoded during a cached retry.
        with patch.object(p, 'speed_mp3') as speed:
            self.assertFalse(p.retry_cached_speed(self.root, record))
            speed.assert_not_called()
        # The verifier must not accept falsified manifest speed statistics.
        record['r2_wps'] = 0.1
        path.write_text(json.dumps(manifest))
        verified = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(verified.returncode, 0)
        self.assertIn('WPS manifest drift', verified.stderr)

    def test_cached_141_record_is_repaired_from_r1(self):
        self.r1.write_bytes(b'original')
        self.r2.write_bytes(b'bad r2')
        initial = 0.486841769456
        record = dict(r1=self.r1.name, r2=self.r2.name, word_count=10,
                      r1_duration=6.138776, r2_duration=12.486531,
                      atempo=initial, r2_wps=10/12.486531,
                      r2_theoretical_duration=6.138776/initial,
                      r2_duration_error=0.12285542725645016)
        with patch.object(p, 'speed_mp3', side_effect=self.mocked_encode), \
                patch.object(p, 'duration', side_effect=[6.138776,12.486531,12.486531,12.617143]):
            self.assertTrue(p.retry_cached_speed(self.root, record))
        self.assertEqual(record['atempo'], initial)
        self.assertLess(record['r2_duration_error'], p.MAX_DURATION_ERROR)
        self.assertEqual(self.r1.read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
