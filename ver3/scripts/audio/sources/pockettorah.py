"""Primary PocketTorah source adapter and per-verse extractor."""
import json
import hashlib
import os
import math
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from audio.processing import (
    MAX_ATEMPO,
    MIN_ATEMPO,
    AudioDurationError,
    encode_normalized_mp3,
    TARGET_WPS,
    duration,
    normalized_atempo,
    mean_volume_db,
    split_mp3,
)


POCKETTORAH_SHA = '8a23287221dd535966ee9914de9a03e71769a469'
BASE_RAW = f'https://raw.githubusercontent.com/rneiss/PocketTorah/{POCKETTORAH_SHA}'
ALIYAH_URL = f'{BASE_RAW}/data/aliyah.json'
SILENCE_NOISE_DB = -38
SILENCE_MIN_D = 0.08
SIGNAL_WINDOW = 1.25


def normalize_labels(labels, total_words, source_duration, source_meta,
                     audio_sha256, labels_sha256):
    """Apply only byte-pinned source conventions; never infer from a zero."""
    registry = Path(__file__).resolve().parents[3] / 'quality/audio/source-alignments.json'
    profiles = json.loads(registry.read_text(encoding='utf-8'))['profiles']
    matches = [p for p in profiles
               if p['audio_base'] == source_meta['audio_base']
               and p['pockettorah_commit'] == POCKETTORAH_SHA]
    if matches:
        if len(matches) != 1:
            fail('MAPPING: duplicate source-specific label profiles')
        profile = matches[0]
        if (profile['audio_sha256'] != audio_sha256
                or profile['labels_sha256'] != labels_sha256
                or profile['word_count'] != total_words):
            fail('MAPPING: source-specific alignment bytes/word count changed')
        if (profile['convention'] != 'LEADING_ZERO_THEN_WORD_ONSETS'
                or len(labels) != total_words + 1 or labels[0] != 0):
            fail('MAPPING: source-specific label convention mismatch')
        onsets = labels[1:]
        if (not all(a < b for a, b in zip(onsets, onsets[1:]))
                or onsets[0] < 0 or onsets[-1] >= source_duration):
            fail('MAPPING: source-specific onsets are not in the audio')
        source_meta.update(label_alignment=profile['convention'],
                           label_alignment_profile=profile['id'])
        return onsets, source_duration
    if len(labels) == total_words + 1 and labels[-1] <= source_duration + 0.25:
        return labels[:-1], labels[-1]
    return labels[:total_words], source_duration


def fail(message):
    print(f'FAIL: {message}', file=sys.stderr)
    raise SystemExit(1)


def get_bytes(url):
    headers = {'User-Agent': 'asaichi-torah-ver3'}
    # The shared Actions IP can exhaust GitHub's anonymous API quota.
    # Authenticate API requests only; never send this token to audio hosts.
    parsed = urllib.parse.urlparse(url)
    token = os.environ.get('GITHUB_TOKEN')
    if parsed.scheme == 'https' and parsed.netloc == 'api.github.com' and token:
        headers['Authorization'] = f'Bearer {token}'
    request = urllib.request.Request(url, headers=headers)
    return urllib.request.urlopen(request, timeout=60).read()


def detect_silences(path):
    import subprocess
    result = subprocess.run([
        'ffmpeg', '-hide_banner', '-nostats', '-i', str(path),
        '-af', f'silencedetect=noise={SILENCE_NOISE_DB}dB:d={SILENCE_MIN_D}',
        '-f', 'null', '-',
    ], text=True, capture_output=True)
    starts = [
        float(value)
        for value in re.findall(r'silence_start:\s*([0-9.]+)', result.stderr)
    ]
    ends = [
        float(value)
        for value in re.findall(r'silence_end:\s*([0-9.]+)', result.stderr)
    ]
    return [
        (start, ends[index]) for index, start in enumerate(starts)
        if index < len(ends) and ends[index] >= start
    ]


def boundary_meta(candidate, silences):
    nearby = []
    for start, end in silences:
        if end < candidate - SIGNAL_WINDOW or start > candidate + SIGNAL_WINDOW:
            continue
        nearby.append((min(abs(candidate - start), abs(candidate - end)), start, end))
    record = {
        'candidate': candidate,
        'refined': candidate,
        'method': 'next_word_onset',
    }
    if nearby:
        _, start, end = min(nearby, key=lambda item: item[0])
        record['signal'] = {
            'nearest_silence_start': start,
            'nearest_silence_end': end,
            'distance_to_silence_end': candidate - end,
        }
        # Labels mark the next word's onset, but the preceding verse should
        # retain the complete inter-verse pause. Alignment can place the
        # onset slightly before the detected silence, or inside it. In both
        # cases assign the complete pause to the preceding verse and begin
        # the next verse at the silence end.
        if start - SIGNAL_WINDOW <= candidate <= end:
            record['refined'] = end
            record['method'] = 'next_word_onset_refined_to_silence_end'
    return record


def verified_verse_boundaries(data, source_meta, source_duration, boundaries):
    """Use a reviewed source-specific cut list, never a global label offset."""
    registry = Path(__file__).resolve().parents[3] / 'quality/audio/verse-boundaries.json'
    if not registry.exists():
        return boundaries
    profiles = json.loads(registry.read_text(encoding='utf-8'))['profiles']
    matches = [p for p in profiles if p['audio_base'] == source_meta['audio_base']
               and p['pockettorah_commit'] == POCKETTORAH_SHA]
    if not matches:
        return boundaries
    if len(matches) != 1:
        fail('MAPPING: duplicate source-specific verse boundary profiles')
    profile = matches[0]
    refs = [f"{int(v.get('chapter', data['passage']['chapter']))}:{int(v['verse'])}"
            for v in data['verses']]
    if (any(profile[key] != source_meta[key] for key in ('audio_sha256', 'labels_sha256'))
            or profile['word_count'] != sum(len(v['words']) for v in data['verses'])
            or profile['verse_word_counts'] != [len(v['words']) for v in data['verses']]
            or profile['expected_refs'] != refs):
        fail('MAPPING: source-specific verse boundary identity changed')
    cuts = profile['boundaries']
    if (len(cuts) != len(refs) + 1
            or any(not isinstance(t, (int, float)) or isinstance(t, bool)
                   or not math.isfinite(t) for t in cuts)
            or cuts[0] < 0 or cuts[-1] > source_duration + 0.001
            or not all(a < b for a, b in zip(cuts, cuts[1:]))):
        fail('SIGNAL: invalid source-specific verse boundaries')
    source_meta['verse_boundary_profile'] = profile['id']
    return [{**prior, 'refined': cut,
             'method': 'verified_source_specific_verse_boundary',
             'profile_id': profile['id']} for prior, cut in zip(boundaries, cuts)]


def source_range(data):
    """Translate the verified Yitro numbering differences.
    
    PocketTorah uses Jewish Exod20:13 for four short prohibitions and
    20:14 for coveting; MorphHB/WLC splits these into 20:13-17.
    Verse identities and cuts stay WLC; only source-file lookup changes.
    """
    p = data['passage']
    begin = f"{int(p['chapter'])}:{int(p['start_verse'])}"
    end = f"{int(p.get('end_chapter', p['chapter']))}:{int(p['end_verse'])}"
    if (p['book'], begin, end) == ('Exodus', '20:18', '20:26'):
        actual = [(int(v.get('chapter', p['chapter'])), int(v['verse']))
                  for v in data['verses']]
        if (actual != [(20, v) for v in range(18, 27)]
                or any(not v['words'] for v in data['verses'])):
            fail('MAPPING: Yitro-7 WLC verse identity/coverage changed')
        # Actual label/word compatibility is still checked by build().
        return '20:15', '20:23', {
            'id': 'YITRO_7_JEWISH_TO_WLC',
            'wlc_begin': begin, 'wlc_end': end,
            'pockettorah_begin': '20:15', 'pockettorah_end': '20:23',
            'wlc_verse_count': 9,
            'word_count': sum(len(v['words']) for v in data['verses']),
        }
    if (p['book'], begin, end) != ('Exodus', '19:20', '20:17'):
        return begin, end, None
    expected = [(19, v) for v in range(20, 26)] + [(20, v) for v in range(1, 18)]
    actual = [(int(v.get('chapter', p['chapter'])), int(v['verse']))
              for v in data['verses']]
    counts = [16, 15, 10, 20, 19, 6, 7, 9, 7, 16, 21, 6,
              17, 5, 6, 18, 26, 15, 2, 2, 2, 5, 15]
    if actual != expected or [len(v['words']) for v in data['verses']] != counts:
        fail('MAPPING: Yitro-6 WLC verse identity/word counts changed')
    return '19:20', '20:14', {
        'id': 'YITRO_6_JEWISH_TO_WLC',
        'wlc_begin': begin, 'wlc_end': end,
        'pockettorah_begin': '19:20', 'pockettorah_end': '20:14',
        'wlc_verse_count': 23, 'word_count': 265,
    }


def resolve_source(data):
    aliyah = json.loads(get_bytes(ALIYAH_URL).decode('utf-8-sig'))
    passage = data['passage']
    start_chapter = int(passage['chapter'])
    end_chapter = int(passage.get('end_chapter', start_chapter))
    begin, end, numbering = source_range(data)
    matches = []
    for parasha in aliyah['parshiot']['parsha']:
        if not parasha.get('_verse', '').startswith(passage['book'] + ' '):
            continue
        for item in parasha.get('fullkriyah', {}).get('aliyah', []):
            if (item.get('_begin') == begin and item.get('_end') == end
                    and item.get('_num') != 'M'):
                matches.append((parasha['_id'], item['_num']))
    if len(matches) != 1:
        fail(
            f'PocketTorah aliyah mapping expected 1 match for '
            f'{begin}-{end}, got {matches}')
    parasha, aliyah_number = matches[0]
    if numbering:
        expected_aliyah = '6' if numbering['id'] == 'YITRO_6_JEWISH_TO_WLC' else '7'
        if (parasha, aliyah_number) != ('Yitro', expected_aliyah):
            fail('MAPPING: Yitro numbering resolved to a different source')
    base = f'{parasha}-{aliyah_number}'
    audio_base = re.sub(r"[\s'’]+", '', base)
    tree = json.loads(get_bytes(
        'https://api.github.com/repos/rneiss/PocketTorah/git/trees/'
        f'{POCKETTORAH_SHA}?recursive=1'))
    wanted = f'data/torah/labels/{base}.txt'
    exact = [
        item['path'] for item in tree['tree']
        if item['path'].casefold() == wanted.casefold()
    ]
    if len(exact) != 1:
        fail(f'Labels filename resolution expected 1 match for {wanted}, got {exact}')
    labels_base = Path(exact[0]).stem
    return {
        **({'verse_numbering_mapping': numbering} if numbering else {}),
        'parsha': parasha,
        'aliyah': aliyah_number,
        'base': base,
        'audio_base': audio_base,
        'labels_base': labels_base,
        'audio_url': (
            f'{BASE_RAW}/data/audio/'
            f'{urllib.parse.quote(audio_base, safe="")}.mp3'),
        'labels_url': (
            f'{BASE_RAW}/data/torah/labels/'
            f'{urllib.parse.quote(labels_base, safe="")}.txt'),
    }


def _failed_record(chapter, verse, word_count, mapping_status, signal_status,
                   highest_stage, failure_code, reason):
    return {
        'chapter': chapter,
        'verse': verse,
        'ref': f'{chapter}:{verse}',
        'word_count': word_count,
        'MAPPING_STATUS': mapping_status,
        'SIGNAL_STATUS': signal_status,
        'MODEL_AUDIO_STATUS': 'NOT_RUN',
        'HIGHEST_VERIFIED_STAGE': highest_stage,
        'DELIVERY_STATUS': 'NOT_IMPLEMENTED_FAILED',
        'FAILURE_CODE': failure_code,
        'LIMITATION_REASON': reason,
    }


def build(data, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    passage = data['passage']
    default_chapter = int(passage['chapter'])
    cross_chapter = int(
        passage.get('end_chapter', default_chapter)) != default_chapter
    source_meta = resolve_source(data)
    source = output / f"{source_meta['audio_base']}_source.mp3"
    source_bytes = get_bytes(source_meta['audio_url'])
    labels_bytes = get_bytes(source_meta['labels_url'])
    source.write_bytes(source_bytes)
    source_meta.update(audio_sha256=hashlib.sha256(source_bytes).hexdigest(),
                       labels_sha256=hashlib.sha256(labels_bytes).hexdigest())
    labels = [
        float(value) for value in labels_bytes
        .decode('utf-8-sig').strip().split(',') if value.strip()
    ]
    word_counts = [len(verse['words']) for verse in data['verses']]
    total_words = sum(word_counts)
    original_label_count = len(labels)
    # This one recording sings two words under a single marker. Do not
    # interpolate or expose an invented onset. Only verse cuts are used.
    shared = (source_meta['audio_base'] == 'Tetzaveh-3'
              and POCKETTORAH_SHA == '8a23287221dd535966ee9914de9a03e71769a469'
              and source_meta['audio_sha256'] == 'e1fb3e4c3326bafb0d0d99b8e7294d6d85cbd1869f2a58ef03db59970354157d'
              and source_meta['labels_sha256'] == 'f45411ede6f20b555222e951677723d5d0ff29bbfc145b24175bbec5f1f6edf8'
              and total_words == 182 and len(labels) == 181)
    if shared:
        source_meta['label_alignment'] = 'SHARED_ANCHOR_28_43_O_VEGISHTAM'
        labels = labels[:168] + [labels[167]] + labels[168:]
    if len(labels) not in (total_words, total_words + 1):
        # An unresolved label mapping is not a physical-source defect. Do
        # not guess an offset or trigger replacement speech. Account for
        # every unavailable verse so healthy independent media can proceed.
        reason = (f'MAPPING: label count {len(labels)} incompatible with '
                  f'word count {total_words}; word correspondence unresolved')
        failed = [
            _failed_record(
                int(v.get('chapter', default_chapter)), int(v['verse']),
                len(v['words']), 'FAILED', 'NOT_RUN', 'NONE',
                'POCKETTORAH_LABEL_COUNT_MISMATCH', reason)
            for v in data['verses']
        ]
        manifest = {
            'schema_version': 'audio-1.3', 'status': 'PARTIAL',
            'sequence': data['sequence'], 'passage': passage,
            'expected_refs': [v['ref'] for v in failed],
            'source': {
                **source_meta, 'pockettorah_commit': POCKETTORAH_SHA,
                'source_file': source.name, 'source_duration': duration(source),
                'label_count': original_label_count, 'word_count': total_words,
                'out_of_audio_label_count': None,
                'mapping_error': reason,
            },
            'qa': {
                'MAPPING_CONFIRMED': False, 'SIGNAL_CHECKED': False,
                'MODEL_AUDIO_CHECKED': False,
                'AUDIO_DELIVERY_COMPLETE': False,
                'AUDIO_VERIFICATION_COMPLETE': False,
                'target_wps': TARGET_WPS, 'max_atempo': MAX_ATEMPO,
                'speed_policy': 'SLOWDOWN_ONLY_NO_ACCELERATION',
            },
            'verses': [], 'failed_verses': failed,
        }
        from audio.manifest import write_json_atomic
        write_json_atomic(output / 'audio_manifest.json', manifest)
        print(f'PARTIAL: {reason}; no verse audio generated')
        return manifest
    source_duration = duration(source)
    word_onsets, explicit_end = normalize_labels(
        labels, total_words, source_duration, source_meta,
        source_meta['audio_sha256'], source_meta['labels_sha256'])

    # A label beyond the physical MP3 is a stable source defect.  It is not a
    # boundary or atempo problem and is the only kind of defect eligible for
    # automatic fallback without further evidence.
    outside = [
        (index + 1, onset) for index, onset in enumerate(word_onsets)
        if onset > source_duration
    ]
    if len(word_onsets) != total_words:
        fail('MAPPING: could not normalize PocketTorah label count')

    silences = detect_silences(source)
    cumulative = [0]
    for count in word_counts:
        cumulative.append(cumulative[-1] + count)
    boundaries = []
    for index in range(len(data['verses']) + 1):
        if index == 0:
            boundaries.append({
                'candidate': word_onsets[0],
                'refined': word_onsets[0],
                'method': 'first_word_onset',
            })
        elif index == len(data['verses']):
            boundaries.append({
                'candidate': explicit_end,
                'refined': explicit_end,
                'method': 'source_end',
            })
        else:
            boundaries.append(boundary_meta(
                word_onsets[cumulative[index]], silences))
    boundaries = verified_verse_boundaries(data, source_meta, source_duration, boundaries)
    if shared and source_meta.get('verse_boundary_profile') != 'TETZAVEH_3_136_20261221':
        fail('MAPPING: required reviewed Tetzaveh verse cuts unavailable')
    for index in range(1, len(boundaries)):
        if boundaries[index]['refined'] <= boundaries[index - 1]['refined']:
            fail(f'SIGNAL: non-monotonic boundary {index}')

    sequence = data['sequence']
    records = []
    failed = []
    for index, verse_data in enumerate(data['verses']):
        chapter = int(verse_data.get('chapter', default_chapter))
        verse = int(verse_data['verse'])
        start = boundaries[index]['refined']
        end = boundaries[index + 1]['refined']
        stem = (
            f'{sequence}_{chapter}_{verse}' if cross_chapter
            else f'{sequence}_{verse}')
        r1 = output / f'{stem}_r1.mp3'
        r2 = output / f'{stem}_r2.mp3'
        word_start, word_end = cumulative[index], cumulative[index + 1]
        verse_outside = [
            (token_index + 1, word_onsets[token_index])
            for token_index in range(word_start, word_end)
            if token_index < len(word_onsets)
            and word_onsets[token_index] > source_duration
        ]
        if verse_outside:
            first_index, first_time = verse_outside[0]
            reason = (
                f'PocketTorah source truncated: label word '
                f'{first_index}/{total_words} onset={first_time:.6f}s exceeds '
                f'audio duration={source_duration:.6f}s; '
                f'verse_out_of_audio_labels={len(verse_outside)}')
            for path in (r1, r2):
                path.unlink(missing_ok=True)
            failed.append(_failed_record(
                chapter, verse, len(verse_data['words']), 'FAILED', 'NOT_RUN',
                'NONE', 'POCKETTORAH_SOURCE_TRUNCATED', reason))
            continue
        if end - start < 0.4:
            reason = f'boundary duration too short: {end - start:.6f}s'
            for path in (r1, r2):
                path.unlink(missing_ok=True)
            failed.append(_failed_record(
                chapter, verse, len(verse_data['words']), 'FAILED', 'NOT_RUN',
                'NONE', 'POCKETTORAH_BOUNDARY_TOO_SHORT', reason))
            continue

        split_mp3(source, start, end, r1)
        r1_duration = duration(r1)
        source_wps = len(verse_data['words']) / r1_duration
        factor, speed_cap_applied = normalized_atempo(source_wps)
        if not MIN_ATEMPO <= factor <= MAX_ATEMPO:
            for path in (r1, r2):
                path.unlink(missing_ok=True)
            failed.append(_failed_record(
                chapter, verse, len(verse_data['words']), 'PASS', 'FAILED',
                'MAPPING_CONFIRMED', 'POCKETTORAH_ATEMPO_OUT_OF_RANGE',
                f'unreasonable slowdown factor={factor:.6f}'))
            continue
        mean_db = mean_volume_db(r1)
        if mean_db < -55.0:
            fail(f'SIGNAL: verse {chapter}:{verse} mean volume too low')
        try:
            speed = encode_normalized_mp3(r1, r2, len(verse_data['words']), r1_duration, factor)
        except AudioDurationError as error:
            # Preserve r1 as evidence. Do not publish an invalid r2 or
            # authorize a new source for an encoder failure.
            r2.unlink(missing_ok=True)
            failed.append(_failed_record(
                chapter, verse, len(verse_data['words']), 'PASS', 'FAILED',
                'MAPPING_CONFIRMED', 'POCKETTORAH_DURATION_OUT_OF_TOLERANCE', str(error)))
            continue
        records.append({
            'chapter': chapter,
            'verse': verse,
            'ref': f'{chapter}:{verse}',
            'word_count': len(verse_data['words']),
            'boundary_start': start,
            'boundary_end': end,
            'boundary_start_meta': boundaries[index],
            'boundary_end_meta': boundaries[index + 1],
            'r1': r1.name,
            'r1_duration': r1_duration,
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
            'audio_origin': 'POCKETTORAH',
        })

    expected_refs = [
        f"{int(verse.get('chapter', default_chapter))}:{int(verse['verse'])}"
        for verse in data['verses']
    ]
    status = 'PARTIAL' if failed else 'PASS'
    manifest = {
        'schema_version': 'audio-1.3',
        'status': status,
        'sequence': sequence,
        'passage': passage,
        'expected_refs': expected_refs,
        'source': {
            **source_meta,
            'pockettorah_commit': POCKETTORAH_SHA,
            'source_file': source.name,
            'source_duration': source_duration,
            'label_count': original_label_count,
            'word_count': total_words,
            'out_of_audio_label_count': len(outside),
        },
        'qa': {
            'MAPPING_CONFIRMED': not failed,
            'SIGNAL_CHECKED': not failed,
            'MODEL_AUDIO_CHECKED': False,
            'AUDIO_DELIVERY_COMPLETE': not failed,
            'AUDIO_VERIFICATION_COMPLETE': False,
            'target_wps': TARGET_WPS,
            'max_atempo': MAX_ATEMPO,
            'speed_policy': 'SLOWDOWN_ONLY_NO_ACCELERATION',
            'boundary_rule': (
                'PocketTorah next-word onset is refined to the end of a '
                'detected inter-verse silence when the onset is inside the '
                'interval or within the alignment window immediately before '
                'silence; otherwise the onset remains the boundary. '
                'Audio speed is slowdown-only with max_atempo=1.0.'),
        },
        'verses': records,
        'failed_verses': failed,
    }
    (output / 'audio_manifest.json').write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + '\n',
        encoding='utf-8')
    print(
        f'{status}: AUDIO build implemented={len(records)} failed={len(failed)} '
        f'words={total_words} source={source_meta["base"]} '
        f'target_wps={TARGET_WPS} model_audio=PENDING')
    return manifest


def main():
    if len(sys.argv) != 3:
        fail('usage: build_audio.py <enriched.json> <audio-output-dir>')
    data = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    build(data, Path(sys.argv[2]))


if __name__ == '__main__':
    main()

