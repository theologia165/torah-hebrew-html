"""Shared ffmpeg/ffprobe processing for every approved audio source."""
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


TARGET_WPS = 0.79306
MAX_ATEMPO = 1.0
MIN_ATEMPO = 0.25
MAX_DURATION_ERROR = 0.090
MAX_WPS_ERROR = 0.020
MAX_ENCODER_RETRIES = 3


def normalized_atempo(source_wps):
    """Return a slowdown-only factor and whether acceleration was suppressed."""
    if source_wps <= 0:
        raise AudioProcessingError(f'invalid source_wps={source_wps}')
    requested = TARGET_WPS / source_wps
    return min(MAX_ATEMPO, requested), requested > MAX_ATEMPO


class AudioProcessingError(RuntimeError):
    pass


class AudioDurationError(AudioProcessingError):
    """A bounded speed correction failed its measured acceptance criteria."""


def speed_accepted(measured, target, word_count):
    return (math.isfinite(measured) and measured > 0
            and abs(measured - target) <= MAX_DURATION_ERROR
            and word_count / measured <= TARGET_WPS + MAX_WPS_ERROR)


def run_checked(args):
    result = subprocess.run(args, text=True, capture_output=True)
    if result.returncode:
        raise AudioProcessingError(
            f"command failed: {' '.join(map(str, args))}\n{result.stderr}")
    return result


def duration(path):
    result = run_checked([
        'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
        '-of', 'default=nokey=1:noprint_wrappers=1', str(path),
    ])
    return float(result.stdout.strip())


def mean_volume_db(path):
    result = subprocess.run([
        'ffmpeg', '-hide_banner', '-nostats', '-i', str(path),
        '-af', 'volumedetect', '-f', 'null', '-',
    ], text=True, capture_output=True)
    match = re.search(r'mean_volume:\s*(-?[0-9.]+) dB', result.stderr)
    if not match:
        raise AudioProcessingError(f'Could not measure mean volume for {path}')
    return float(match.group(1))


def atempo_chain(factor):
    if factor <= 0:
        raise AudioProcessingError(f'invalid atempo {factor}')
    values = []
    while factor < 0.5:
        values.append(0.5)
        factor /= 0.5
    while factor > 2.0:
        values.append(2.0)
        factor /= 2.0
    values.append(factor)
    return ','.join(f'atempo={value:.9f}' for value in values)


def split_mp3(source, start, end, output):
    run_checked([
        'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', str(source),
        '-af', f'atrim=start={start:.6f}:end={end:.6f},asetpts=PTS-STARTPTS',
        '-c:a', 'libmp3lame', '-q:a', '2', str(output),
    ])


def speed_mp3(source, factor, output):
    run_checked([
        'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', str(source),
        '-af', atempo_chain(factor), '-c:a', 'libmp3lame', '-q:a', '2',
        str(output),
    ])


def encode_normalized_mp3(r1, r2, word_count, r1_duration, factor):
    """Measure actual MP3 duration; recalibrate from unchanged r1 if needed.

    The nominal factor/target remain fixed. The applied encoder factor can
    differ because atempo and MP3 framing do not guarantee exact duration.
    No padding, cutting, acceleration, or successive re-encoding of r2.
    Publish r2 atomically only when both measured gates pass.
    """
    r1, r2 = Path(r1), Path(r2)
    if (not math.isfinite(r1_duration) or r1_duration <= 0
            or word_count <= 0 or not MIN_ATEMPO <= factor <= MAX_ATEMPO):
        raise AudioProcessingError('invalid duration, word count, or nominal atempo')
    if r1.resolve() == r2.resolve():
        raise AudioProcessingError('r1 and r2 must be separate')
    target = r1_duration / factor
    applied = factor
    attempts = []
    with tempfile.TemporaryDirectory(prefix='.speed-', dir=r2.parent) as directory:
        candidate = Path(directory) / 'candidate.mp3'
        for _ in range(1 + MAX_ENCODER_RETRIES):
            if applied == MAX_ATEMPO:
                # A slow-enough MP3 needs no additional encoding.
                shutil.copyfile(r1, candidate)
            else:
                speed_mp3(r1, applied, candidate)
            measured = duration(candidate)
            attempts.append({'encoder_atempo': applied, 'duration': measured})
            if speed_accepted(measured, target, word_count):
                candidate.replace(r2)
                return {
                    'r2_duration': measured,
                    'r2_theoretical_duration': target,
                    'r2_duration_error': abs(measured - target),
                    'r2_wps': word_count / measured,
                    'encoder_atempo': applied,
                    'encoder_attempts': attempts,
                }
            if not math.isfinite(measured) or measured <= 0:
                break
            adjusted = max(MIN_ATEMPO, min(MAX_ATEMPO, applied * measured / target))
            if abs(adjusted - applied) < 1e-9:
                break
            applied = adjusted
    raise AudioDurationError(
        f'normalized MP3 duration/WPS outside acceptance: target={target:.6f}s; '
        f'attempts={attempts}; max duration error={MAX_DURATION_ERROR}s')


def retry_cached_speed(audio_dir, record):
    """Reconcile a previously generated, unpublished bad-duration r2.

    Check the existing measurements and nominal target first. Other manifest
    integrity problems remain for the independent verifier to reject.
    """
    if (record['r2_duration_error'] <= MAX_DURATION_ERROR
            and record['r2_wps'] <= TARGET_WPS + MAX_WPS_ERROR):
        return False
    r1 = Path(audio_dir) / record['r1']
    r2 = Path(audio_dir) / record['r2']
    actual_r1, actual_r2 = duration(r1), duration(r2)
    factor = record['atempo']
    if (not MIN_ATEMPO <= factor <= MAX_ATEMPO
            or abs(actual_r1 - record['r1_duration']) > 0.01
            or abs(actual_r2 - record['r2_duration']) > 0.01
            or abs(actual_r1 / factor - record['r2_theoretical_duration']) > 0.01):
        return False
    record.update(encode_normalized_mp3(
        r1, r2, record['word_count'], record['r1_duration'], factor))
    return True


def make_audio_record(ref, verse_data, r1, r2, origin, disclosure='',
                      source_meta=None):
    """Normalize a standalone fallback source and return one manifest record."""
    d1 = duration(r1)
    word_count = len(verse_data['words'])
    source_wps = word_count / d1
    factor, speed_cap_applied = normalized_atempo(source_wps)
    if not MIN_ATEMPO <= factor <= MAX_ATEMPO:
        raise AudioProcessingError(
            f'{origin} produced unreasonable atempo={factor:.6f}')
    mean_db = mean_volume_db(r1)
    if mean_db < -55.0:
        raise AudioProcessingError(
            f'{origin} mean volume too low: {mean_db:.1f} dB')
    speed = encode_normalized_mp3(r1, r2, word_count, d1, factor)
    _, chapter, verse = ref.split('.')
    record = {
        'chapter': int(chapter),
        'verse': int(verse),
        'ref': f'{int(chapter)}:{int(verse)}',
        'word_count': word_count,
        'boundary_start': 0.0,
        'boundary_end': d1,
        'boundary_start_meta': {
            'candidate': 0.0,
            'refined': 0.0,
            'method': f'standalone_{origin.lower()}_source_start',
        },
        'boundary_end_meta': {
            'candidate': d1,
            'refined': d1,
            'method': f'standalone_{origin.lower()}_source_end',
        },
        'boundary_scope': f'STANDALONE_{origin}',
        'r1': r1.name,
        'r1_duration': d1,
        'source_wps': source_wps,
        'target_wps': TARGET_WPS,
        'max_atempo': MAX_ATEMPO,
        'requested_atempo': TARGET_WPS / source_wps,
        'atempo': factor,
        'speed_cap_applied': speed_cap_applied,
        'r2': r2.name,
        **speed,
        'mean_volume_db': mean_db,
        'MAPPING_STATUS': 'PASS',
        'SIGNAL_STATUS': 'PASS',
        'MODEL_AUDIO_STATUS': 'NOT_RUN',
        'HIGHEST_VERIFIED_STAGE': 'SIGNAL_CHECKED',
        'DELIVERY_STATUS': 'READY',
        'LIMITATION_REASON': '',
        'audio_origin': origin,
    }
    if disclosure:
        record['ai_disclosure'] = disclosure
    if source_meta:
        record.update(source_meta)
    return record

