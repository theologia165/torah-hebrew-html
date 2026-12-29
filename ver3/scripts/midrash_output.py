"""Midrash Lab 3.1 snapshot. Website publication is verified by sync-torah."""
import hashlib
import json
from datetime import datetime, timezone, timedelta
from prepare import digest, save

JST = timezone(timedelta(hours=9))
CUTOVER = datetime(2026,12,31,22,tzinfo=JST)

def direct_output(request, now=None):
    return (request.get('output') == 'midrashlab' or
            (now or datetime.now(JST)) >= CUTOVER)

def export_reading(run, req, payload, previous):
    from r2_cover import key, fetch
    from audio.manifest import write_json_atomic
    seq = req['sequence']
    rid = req['run_id']
    if not (rid == run.name == payload['run_id'] and rid.startswith(seq+'-')):
        raise ValueError('reading identity mismatch')
    receipt = json.loads((run/'cover-ready.json').read_text())
    if (receipt.get('status')!='PASS' or receipt.get('run_id')!=rid
            or receipt.get('object_key')!=key(rid)):
        raise ValueError('missing verified cover')
    image = fetch(rid,wait_seconds=60)
    sha = hashlib.sha256(image).hexdigest()
    if sha != receipt['sha256']:
        raise ValueError('R2 image differs from reviewed cover')
    target = run/'json3.json'
    # A failed secondary Notion write may have staged an immutable JSON3 already.
    if target.exists():
        old=json.loads(target.read_text())
        if any(old.get(k)!=payload[k] for k in ('run_id','json1_sha256','json2_sha256','verses')):
            raise ValueError('snapshot conflict')
        if old != payload:
            if not previous.get('page_id') and not (run/'original-routes.json').exists():
                raise ValueError('unexpected JSON3 change')
            save(run/'pre-cutover-json3.json',old)
            write_json_atomic(target,payload)
    else:
        save(target,payload)
    media = payload['media_status']
    missing = media['missing_audio_refs']
    if previous.get('page_id') and previous.get('destination')!='midrashlab':
        save(run/'legacy-delivery.json',previous)
    record = dict(run_id=rid, destination='midrashlab', scope='IMPORT_PACKAGE',
        status='PARTIAL' if missing else 'PASS', page_id='torah-'+seq,
        page_url='https://midrashlab.com/torah/'+seq,
        website_status='AWAITING_IMPORT', verse_count=len(payload['verses']),
        json3_sha256=digest(payload), HTML_IMPLEMENTED_COUNT=len(payload['verses']),
        AUDIO_IMPLEMENTED_COUNT=media['audio_implemented_count'],
        missing_audio_refs=missing, missing_html_refs=[],
        failure_details=media['audio_failures'],
        ai_generated_audio_refs=media['ai_generated_audio_refs'],
        open_bible_audio_refs=media['open_bible_audio_refs'],
        cover=dict(status='PASS',r2_object_key=key(rid),sha256=sha,byte_size=len(image)))
    if 'audio_boundary' in previous:
        record['audio_boundary']=previous['audio_boundary']
    write_json_atomic(run/'delivery.json',record)
    print('Midrash Lab package:',record['status'],rid,'site import still required')
