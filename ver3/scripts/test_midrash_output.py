"""Offline regression for the 3.1 cutover. No API calls or production writes."""
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
import hashlib, json, tempfile
from midrash_output import CUTOVER, direct_output, export_reading

def test():
    assert not direct_output({},CUTOVER-timedelta(seconds=1))
    assert direct_output({},CUTOVER)
    assert direct_output({'output':'midrashlab'},CUTOVER-timedelta(days=1))
    rid='142-fixture'
    image=b'validated-by-r2-cover-fetch'
    key=f'covers/{rid}/cover.jpg'
    with tempfile.TemporaryDirectory() as td:
        run=Path(td)/rid
        run.mkdir()
        req={'run_id':rid,'sequence':'142'}
        receipt=dict(status='PASS',run_id=rid,object_key=key,sha256=hashlib.sha256(image).hexdigest())
        (run/'cover-ready.json').write_text(json.dumps(receipt))
        media=dict(missing_audio_refs=[],audio_implemented_count=1,audio_failures=[],
                   ai_generated_audio_refs=[],open_bible_audio_refs=[])
        payload=dict(run_id=rid,json1_sha256='1'*64,json2_sha256='2'*64,verses=[{'ref':'Exod.31.18'}],media_status=media)
        with patch('r2_cover.fetch',return_value=image):
            export_reading(run,req,payload,{})
            export_reading(run,req,payload,{})
            record=json.loads((run/'delivery.json').read_text())
            assert record['status']=='PASS' and record['website_status']=='AWAITING_IMPORT'
            assert record['page_url']=='https://midrashlab.com/torah/142'
        with patch('r2_cover.fetch',return_value=b'wrong'):
            try: export_reading(run,req,payload,{})
            except ValueError as error: assert 'image differs' in str(error)
            else: raise AssertionError('accepted wrong cover')

if __name__=='__main__':
    test()
