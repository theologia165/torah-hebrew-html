"""Build JSON3, send exactly that payload through Actions, verify Notion blocks."""
import json, os, re, sys, time
from pathlib import Path
import requests
from urllib.parse import urlsplit, parse_qsl, unquote
from prepare import digest, save
from compose import validate
from notion_frames import ensure_upload, creation_blocks, finalize_frames
from prepare_notion_html import request_json

def rt(text, url=None):
    return [{'type':'text','text':dict(content=text,**({'link':{'url':url}} if url else {}))}]
def block(kind,text):
    return {'object':'block','type':kind,kind:{'rich_text':rt(text)}}
def paragraph(text): return block('paragraph',text)
def public_citation_url(url):
    """Internal JSON1.1 is research input, never a reader-facing source link."""
    path = unquote(urlsplit(url).path).rstrip('/').lower()
    return None if path.rsplit('/', 1)[-1] == 'json1.1.json' else url

def public_citation_label(label):
    """Remove internal pipeline annotations, preserving the bibliographic label."""
    return re.sub(r'[（(]\s*当該RUN\s*JSON1\.1[^）)]*[）)]', '', label, flags=re.IGNORECASE).strip()

def source_block(sources):
    references=rt('参照：')
    for i,source in enumerate(sources):
        if i: references+=rt(' ／ ')
        references+=rt(public_citation_label(source['label']),public_citation_url(source['url']))
    return {'object':'block','type':'paragraph','paragraph':{'rich_text':references}}
def children(page, token):
    out=[]; cursor=''
    while True:
        d=request_json('GET',f'/blocks/{page}/children?page_size=100'+(f'&start_cursor={cursor}' if cursor else ''),token)
        out+=d['results']
        if not d['has_more']: return out
        cursor=d['next_cursor']

def json3(j,c,routes,audio_by_ref,media_status=None,audio_meta_by_ref=None):
    audio_meta_by_ref=audio_meta_by_ref or {}
    validate(j,c); req=j['request']; r=req['passage']; default_ch=r['chapter']
    title=f'{req["sequence"]}｜{r["display"].split("｜")[-1]}{req.get("title_suffix", "")}'
    blocks=[]; verse_handoff=[]
    for text in (r['display'],c['summary']):
        b=block('callout',text); b['callout']['color']='blue_background'; blocks.append(b)
    blocks.append(block('heading_2',c['title']))
    chunks_by_after={chunk['after_ref']:chunk for chunk in c['chunks']}
    for raw,v,route in zip(j['verses'],c['verses'],routes):
        assert route['ref']==raw['ref']
        _,ch,n=raw['ref'].split('.')
        audio=audio_by_ref.get(raw['ref'])
        if audio: assert audio.endswith('_r2.mp3'), 'Only physical per-verse study-speed MP3 is deliverable'
        if route['mode']=='MIDRASH_LAB':
            assert route['url']==f'https://midrashlab.com/torah/{req["sequence"]}#{raw["ref"]}'
        else:
            assert route['mode']=='GITHUB_PAGES', 'Unsupported verse route'
            assert route['url'].startswith('https://theologia165.github.io/torah-hebrew-html/ver3-public/')
        embed={'object':'block','type':'embed','embed':{'url':route['url'],'caption':[]}}
        verse_handoff.append({'ref':raw['ref'],'tokens':[{'token_id':t['id'],'token_index':t['token_index'],'surface':t['surface'],'ja':g['ja']} for t,g in zip(raw['tokens'],v['glosses'])]})
        detail=[]
        for section in v['sections']:
            detail.append(block('heading_3',section['heading']))
            for p in section['body'].split('\n\n'):
                detail.append(paragraph(p))
            if section['sources']:
                detail.append(source_block(section['sources']))
        assert len(detail)<=100, 'Notion toggle children limit exceeded'
        verse_blocks=[block('heading_2',f'{req["book_jp"]} {ch}:{n}')]
        if audio:
            meta=audio_meta_by_ref.get(raw['ref'],{})
            caption=rt(meta['ai_disclosure']) if meta.get('audio_origin')=='OPENAI_TTS' else []
            verse_blocks.append({'object':'block','type':'audio','audio':{'type':'external','external':{'url':audio},'caption':caption}})
        blocks += verse_blocks+[paragraph('私訳：'+v['translation']),block('heading_3','ヘブライ語'),embed,
                   paragraph('簡易な説明：'+v['short_commentary']),
                   {'object':'block','type':'toggle','toggle':{'rich_text':rt('詳しい解説'),'children':detail}}]
        if raw['ref'] in chunks_by_after:
            chunk=chunks_by_after[raw['ref']]
            note_blocks=[block('heading_2',chunk['heading'])]
            note_blocks[0]['heading_2']['color']='blue_background'
            for p in chunk['body'].split('\n\n'):
                b=paragraph(p); b['paragraph']['color']='blue_background'; note_blocks.append(b)
            if chunk['sources']:
                b=source_block(chunk['sources']); b['paragraph']['color']='blue_background'; note_blocks.append(b)
            blocks += note_blocks
    blocks += [block('heading_2','まとめ'),paragraph(c['conclusion'])]
    research_heading=block('heading_2','このアリヤーをさらに学ぶ')
    research_heading['heading_2']['color']='blue_background'
    blocks.append(research_heading)
    for note in c['aliyah_research']:
        detail=[paragraph(p) for p in note['body'].split('\n\n')]
        if note['sources']: detail.append(source_block(note['sources']))
        assert len(detail)<=100, 'Notion aliyah research toggle children limit exceeded'
        toggle={'object':'block','type':'toggle','toggle':{'rich_text':rt(note['heading']),'children':detail,'color':'blue_background'}}
        blocks.append(toggle)
    open_bible_audio=[(ref,meta) for ref,meta in audio_meta_by_ref.items()
                      if meta.get('audio_origin')=='OPEN_BIBLE']
    if open_bible_audio:
        blocks.append(block('heading_3','音声資料'))
        for ref,meta in open_bible_audio:
            _,ch,n=ref.split('.')
            label=(f'音声資料（{req["book_jp"]} {ch}:{n}）：'
                   f'{meta["source_attribution_label"]}, {meta["source_license"]}')
            source=paragraph(label)
            source['paragraph']['rich_text']=rt(label,meta['source_attribution_url'])
            blocks.append(source)
    # Required source attribution lives in a compact reference section, never in the HTML footer.
    b=paragraph('本文資料：Open Scriptures Hebrew Bible / MorphHB (WLC), CC BY 4.0')
    b['paragraph']['rich_text']=rt('本文資料：Open Scriptures Hebrew Bible / MorphHB (WLC), CC BY 4.0','https://github.com/openscriptures/morphhb')
    blocks.append(b)
    assert len(routes)==len(j['verses'])
    return {'schema_version':'3.0-json3','run_id':req['run_id'],'json1_sha256':digest(j),
            'json2_sha256':digest(c),'title':title,'verses':verse_handoff,'media_status':media_status or {},'children':blocks}

def plain(b):
    p=b[b['type']]
    return ''.join(x.get('plain_text',x.get('text',{}).get('content','')) for x in p.get('rich_text',[]))

def non_audio_digest(blocks):
    return digest([{'id':b['id'],'type':b['type'],'payload':b[b['type']]}
                   for b in blocks if b['type']!='audio'])

def save_audio_only_json3(run, payload, repair):
    """Permit only current-RUN audio URL changes, retaining the old JSON3."""
    import copy
    import re
    from audio.manifest import write_json_atomic
    run=Path(run)
    path=run/'json3.json'
    prior=json.loads(path.read_text(encoding='utf-8'))
    if prior==payload:
        return
    old,new=copy.deepcopy(prior),copy.deepcopy(payload)
    prefix=('https://raw.githubusercontent.com/theologia165/torah-hebrew-html/'
            f'asaichi-torah-ver3/ver3/runs/{run.name}/audio/')
    for value in (old,new):
        assert value.get('run_id')==run.name, 'Audio-only JSON3 run mismatch'
        for b in value['children']:
            if b['type']=='audio':
                url=b['audio']['external']['url']
                assert url.startswith(prefix) and url.endswith('_r2.mp3'), 'Audio-only JSON3 URL scope mismatch'
                b['audio']['external']['url']='CURRENT_RUN_AUDIO_URL'
    assert old==new, 'Audio-only JSON3 update changes non-audio content or metadata'
    repair_id=repair.get('repair_id') or 'legacy-'+digest(repair)[:12]
    assert re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}',repair_id), 'Invalid repair identity'
    desk=run/'audio-repairs'/repair_id
    desk.mkdir(parents=True,exist_ok=True)
    save(desk/'json3-before.json',prior)
    write_json_atomic(path,payload)

def citation_link_identity(link):
    """Notion percent-encodes reserved characters inside query values.

    Keep destination, path, fragment, query pair order and duplicates exact.
    Split before decoding so encoded data cannot become a URL delimiter.
    """
    p=urlsplit(link['url'])
    return (p.scheme,p.netloc,p.path,tuple(parse_qsl(p.query,keep_blank_values=True)),p.fragment)

def verify(expected,actual,token):
    assert len(expected)==len(actual), 'Notion block count/order mismatch'
    for e,a in zip(expected,actual):
        t=e['type']; assert a['type']==t, f'Notion type mismatch: {t}'
        if t in ('paragraph','heading_2','heading_3','callout','toggle'):
            assert plain(e)==plain(a), f'Notion text differs: {plain(e)[:60]}'
            expected_links=[x['text'].get('link') for x in e[t].get('rich_text',[]) if x.get('text',{}).get('link')]
            actual_links=[x['text'].get('link') for x in a[t].get('rich_text',[]) if x.get('text',{}).get('link')]
            assert [citation_link_identity(x) for x in expected_links]==[citation_link_identity(x) for x in actual_links], ('Citation links differ: '
                f'text={plain(e)!r}; expected={expected_links!r}; actual={actual_links!r}')
        if e[t].get('color') is not None:
            assert e[t]['color']==a[t].get('color'), f'Notion color differs: {plain(e)[:60]}'
        if t in ('toggle','callout') and e[t].get('children'):
            verify(e[t]['children'],children(a['id'],token),token)
        if t=='embed': assert not a[t].get('caption'), 'Unexpected embed caption'
        if t=='audio':
            assert e[t]['external']['url']==a[t].get('external',{}).get('url')
            assert plain({'type':'paragraph','paragraph':{'rich_text':e[t].get('caption',[])}})==plain({'type':'paragraph','paragraph':{'rich_text':a[t].get('caption',[])}}), 'Audio disclosure caption differs'
        if t=='embed':
            if 'url' in e[t]: assert e[t]['url']==a[t].get('url')
            else:
                upload=e[t]['file_upload']['id']
                # Notion may expose a hosted URL after resolving file_upload.
                hosted=a[t].get('url') or a[t].get('file',{}).get('url')
                if not hosted: assert a[t].get('file_upload',{}).get('id')==upload
                else:
                    response=requests.get(hosted,timeout=45); response.raise_for_status()
                    expected_html=UPLOAD_HTML[upload]
                    assert response.content==expected_html, 'Attached HTML content mismatch'

UPLOAD_HTML={}

def assert_audio_audit(payload, expected_count):
    """Keep delivery counters tied to the media blocks actually in JSON3."""
    actual=sum(1 for b in payload['children'] if b['type']=='audio')
    declared=payload.get('media_status',{}).get('audio_implemented_count',actual)
    assert actual==declared==expected_count, (
        f'JSON3 audio audit mismatch: blocks={actual} declared={declared} expected={expected_count}')
    return actual

def main():
    run=Path(sys.argv[1])
    direct=sys.argv[2:]==['--midrash']
    if not direct:
        token=os.environ['NOTION_TOKEN']; parent=os.environ['NOTION_PARENT_PAGE_ID']
    j=json.loads((run/'json1.json').read_text()); c=json.loads((run/'json2.json').read_text()); validate(j,c)
    req=dict(j['request']);
    if len(sys.argv)>2 and not direct:
        repair=json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'))
        req.update(repair)
    seq=req['sequence']; routes=[]; audio_by_ref={}; audio_meta_by_ref={}
    state_path=run/'delivery.json'
    state=json.loads(state_path.read_text()) if state_path.exists() else {'status':'PENDING','run_id':req['run_id']}
    if (run/'audio-boundary/state.json').exists() and not req.get('audio_only_repair'):
        from audio.boundary_flow import delivery_summary
        state['audio_boundary'] = delivery_summary(run)
    def checkpoint(): state_path.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
    if state.get('status')=='PASS' and not req.get('audio_only_repair'):
        # A delivery PASS is reusable only when the stored JSON3 itself has
        # exactly the number of audio blocks recorded in delivery.json.  This
        # prevents a stale partial JSON3 from turning an audio-manifest PASS
        # into a false delivery PASS on retry.
        prior_payload=json.loads((run/'json3.json').read_text())
        actual_audio=sum(1 for b in prior_payload['children'] if b['type']=='audio')
        declared_audio=prior_payload.get('media_status',{}).get('audio_implemented_count',actual_audio)
        audited_audio=state.get('AUDIO_IMPLEMENTED_COUNT',actual_audio)
        if actual_audio==declared_audio==audited_audio:
            print('SKIP_COMPLETED_DELIVERY: existing page preserved'); return
        print(f'REPAIR_FALSE_PASS: JSON3 audio blocks={actual_audio} media_status={declared_audio} delivery={audited_audio}')
        state.update(status='PARTIAL',operation='REPAIR_FALSE_PASS_AUDIO_AUDIT')
        checkpoint()
    if state.get('page_id') and not direct:
        prior_payload=json.loads((run/'json3.json').read_text())
        assert all('url' in b['embed'] and b['embed']['url'].startswith('https://theologia165.github.io/torah-hebrew-html/ver3-public/')
                   for b in prior_payload['children'] if b['type']=='embed'), 'LEGACY_PARTIAL_DELIVERY: reconcile attachments explicitly before resume'
    try:
        # Page ID is persisted before append; a retry resumes this exact run instead of duplicating it.
        if not direct and not state.get('page_id'):
            wanted=f'{seq}｜{req["passage"]["display"].split("｜")[-1]}{req.get("title_suffix", "")}'
            existing=[b for b in children(parent,token) if b['type']=='child_page' and b['child_page']['title']==wanted]
            target=req.get('update_page_id')
            if target:
                assert len(existing)==1 and existing[0]['id'].replace('-','')==target.replace('-',''), 'UPDATE_TARGET_MISMATCH'
            else:
                assert not existing, 'SKIP_EXISTING_PAGE: reconcile prior production run; do not duplicate'
        if direct:
            assert req['mode']=='publish' and req['run_id']==run.name
            assert not req.get('update_page_id') and not req.get('audio_only_repair')
            routes=[{'ref':ref, 'mode':'MIDRASH_LAB',
                     'url':f'https://midrashlab.com/torah/{seq}#{ref}'} for ref in req['refs']]
        elif req.get('audio_only_repair'):
            routes=json.loads((run/'original-routes.json').read_text())
            assert [route['ref'] for route in routes]==req['refs'], 'Existing HTML routes differ'
        else:
            routes=[{'ref':v['ref'],'mode':'GITHUB_PAGES'} for v in j['verses']]
            from runner import publish_pages
            publish_pages(run,routes)
        manifest=json.loads((run/'audio/audio_manifest.json').read_text())
        prefix=req['refs'][0].split('.')[0]
        for v in manifest['verses']:
            url=f'https://raw.githubusercontent.com/theologia165/torah-hebrew-html/asaichi-torah-ver3/{run.as_posix()}/audio/{v["r2"]}'
            response=requests.get(url,timeout=45); response.raise_for_status()
            assert response.content==(run/'audio'/v['r2']).read_bytes(), 'Published audio differs'
            full_ref=f'{prefix}.{v["chapter"]}.{v["verse"]}'
            audio_by_ref[full_ref]=url
            audio_meta_by_ref[full_ref]=v
        missing_audio_refs=[f'{prefix}.{v["chapter"]}.{v["verse"]}' for v in manifest.get('failed_verses',[])]
        assert set(audio_by_ref)|set(missing_audio_refs)==set(req['refs']), 'Audio PASS/FAILED refs do not cover request'
        media_status={'audio_status':manifest.get('status','PASS'),'audio_implemented_count':len(audio_by_ref),
          'audio_expected_count':len(req['refs']),'missing_audio_refs':missing_audio_refs,
          'audio_failures':manifest.get('failed_verses',[]),'html_status':'PASS','html_implemented_count':len(routes),
          'missing_html_refs':[],'pages_status':'NATIVE_MIDRASH' if direct else 'PASS',
          'ai_generated_audio_refs':[ref for ref,v in audio_meta_by_ref.items() if v.get('audio_origin')=='OPENAI_TTS'],
          'open_bible_audio_refs':[ref for ref,v in audio_meta_by_ref.items() if v.get('audio_origin')=='OPEN_BIBLE']}
        payload=json3(j,c,routes,audio_by_ref,media_status,audio_meta_by_ref)
        assert_audio_audit(payload,len(audio_by_ref))
        if direct:
            from midrash_output import export_reading
            export_reading(run,req,payload,state)
            return
        if req.get('update_page_id'):
            # Explicit update: preserve the page and all non-media blocks.
            page_id=req['update_page_id']
            page=request_json('GET',f'/pages/{page_id}',token)
            assert page['parent'].get('page_id','').replace('-','')==parent.replace('-',''), 'Wrong update parent'
            assert ''.join(t.get('plain_text',t.get('text',{}).get('content','')) for t in page['properties']['title']['title'])==payload['title'], 'Wrong update title'
            got=children(page_id,token)
            non_audio_before=non_audio_digest(got)
            assert len(got)==len(payload['children']), 'Existing page structure differs'
            for expected,actual in zip(payload['children'],got):
                assert expected['type']==actual['type'], 'Existing block type differs'
                if expected['type'] not in ('audio','embed'):
                    verify([expected],[actual],token)
            if req.get('audio_only_repair'):
                save_audio_only_json3(run,payload,req)
            else:
                save(run/'json3.json',payload)
            save(run/'original-routes.json',routes)
            snapshot=run/'previous-media.json'
            if not snapshot.exists():
                save(snapshot,{'page_id':page_id,'blocks':[{'id':b['id'],'type':b['type'],b['type']:b[b['type']]} for b in got if b['type'] in ('audio','embed')]})
            page_url=state.get('page_url') if req.get('audio_only_repair') else page['url']
            state.update(page_id=page_id,page_url=page_url,status='UPDATING'); checkpoint()
            from runner import commit_run
            commit_run(run,'Checkpoint authorized existing-page media update before Notion writes')
            for expected,actual in zip(payload['children'],got):
                kind=expected['type']
                if kind == 'audio' or (kind == 'embed' and not req.get('audio_only_repair')):
                    update={k:v for k,v in expected[kind].items() if k!='type'}
                    request_json('PATCH',f'/blocks/{actual["id"]}',token,json={kind:update})
            after=children(page_id,token)
            verify(payload['children'],after,token)
            if req.get('audio_only_repair'):
                assert non_audio_digest(after)==non_audio_before, 'Audio-only repair changed a non-audio block'
                state.update(NON_AUDIO_BLOCKS_UNCHANGED=True,
                             non_audio_before_sha256=non_audio_before,
                             non_audio_after_sha256=non_audio_digest(after))
            state.pop('error',None)
            delivery_status='PARTIAL' if missing_audio_refs else 'PASS'
            state.update(status=delivery_status,verse_count=len(j['verses']),json3_sha256=digest(payload),operation=req.get('operation','UPDATE_EXISTING_PAGE'),
              NOTION_PAGE_CREATED=True,TEXT_DELIVERED=True,HTML_IMPLEMENTED_COUNT=len(routes),AUDIO_IMPLEMENTED_COUNT=len(audio_by_ref),
              missing_audio_refs=missing_audio_refs,missing_html_refs=[],failure_details=manifest.get('failed_verses',[]),
              ai_generated_audio_refs=media_status['ai_generated_audio_refs'],
              open_bible_audio_refs=media_status['open_bible_audio_refs']); checkpoint()
            if not req.get('audio_only_repair'):
                from r2_cover import apply as apply_cover
                apply_cover(req['run_id'],page_id,state_path)
            print(f'PASS: updated existing page; all text, citations and {len(routes)} Pages embeds verified')
            return
        # A PARTIAL page may receive only newly repaired media.  Insert the
        # missing top-level block(s) in place, then verify the full new JSON3.
        if state.get('page_id') and json.loads((run/'json3.json').read_text())['children']!=payload['children']:
            prior=json.loads((run/'json3.json').read_text())
            got=children(state['page_id'],token)
            old, new = prior['children'], payload['children']
            # A partial page may lack audio at several distinct headings.
            # Validate the complete preimage (including any earlier insertions)
            # before the first write. Never replace an existing block.
            assert [x for x in old if x['type']!='audio'] == [x for x in new if x['type']!='audio'], 'Non-audio change'
            expected, inserts = [], []
            previous = 0
            for block_item in new:
                if previous < len(old) and old[previous] == block_item:
                    previous += 1
                else:
                    assert block_item['type']=='audio' and expected and expected[-1]['type']=='heading_2', 'Unexpected partial edit'
                    if len(expected) >= len(got) or got[len(expected)]['type'] != 'audio':
                        inserts.append((len(expected)-1, block_item))
                        continue
                expected.append(block_item)
            assert previous == len(old), 'Existing audio changed'
            verify(expected,got,token)
            insert_url=f'https://api.notion.com/v1/blocks/{state["page_id"]}/children'
            insert_headers={'Authorization':f'Bearer {token}','Notion-Version':'2022-06-28','Content-Type':'application/json'}
            for anchor, item in reversed(inserts):
                insert_body={'after':got[anchor]['id'],'children':[item]}
                inserted=requests.patch(insert_url,headers=insert_headers,json=insert_body,timeout=45)
                if inserted.status_code==429:
                    time.sleep(min(float(inserted.headers.get('Retry-After','2')),4.0))
                    inserted=requests.patch(insert_url,headers=insert_headers,json=insert_body,timeout=45)
                if inserted.status_code>=300:
                    raise RuntimeError(f'Notion positional audio repair: {inserted.status_code}')
                time.sleep(0.4)
            verify(new,children(state['page_id'],token),token)
            assert_audio_audit(payload,len(audio_by_ref))
            # JSON3 is a delivery artifact and legitimately changes when a
            # PARTIAL page receives repaired media. Preserve the old snapshot,
            # then replace only the canonical delivery payload.
            snapshot=run/'json3.partial-before-audio-repair.json'
            if not snapshot.exists(): save(snapshot,prior)
            (run/'json3.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
            delivery_status='PARTIAL' if missing_audio_refs else 'PASS'
            state.pop('error',None)
            state.update(status=delivery_status,verse_count=len(j['verses']),json3_sha256=digest(payload),
              operation='REPAIR_PARTIAL_AUDIO',NOTION_PAGE_CREATED=True,TEXT_DELIVERED=True,
              HTML_IMPLEMENTED_COUNT=len(routes),AUDIO_IMPLEMENTED_COUNT=len(audio_by_ref),
              missing_audio_refs=missing_audio_refs,missing_html_refs=[],failure_details=manifest.get('failed_verses',[]),
              ai_generated_audio_refs=media_status['ai_generated_audio_refs'],
              open_bible_audio_refs=media_status['open_bible_audio_refs'])
            checkpoint()
            print(f'{delivery_status}: inserted repaired audio into existing Notion page and verified all blocks')
            return
        # A resumed page must use its original JSON3 and original attachments.
        if state.get('page_id'):
            payload=json.loads((run/'json3.json').read_text())
            assert payload['json1_sha256']==digest(j) and payload['json2_sha256']==digest(c)
            prior=json.loads((run/'original-routes.json').read_text())
            for r in prior:
                if r['mode']=='NOTION_ATTACHMENT':
                    _,ch,n=r['ref'].split('.')
                    UPLOAD_HTML[r['file_upload_id']]=(run/'html'/f'{req["passage"]["book"].lower()}-{ch}-{n}.html').read_bytes()
        else:
            save(run/'json3.json',payload); save(run/'original-routes.json',routes)
            page=request_json('POST','/pages',token,json={'parent':{'page_id':parent},'properties':{'title':{'type':'title','title':rt(payload['title'])}}})
            state.update(page_id=page['id'],page_url=page['url'],status='CREATED'); checkpoint()
            from runner import commit_run
            commit_run(run,'Checkpoint Ver.3 Notion page identity')
        page_id=state['page_id']; got=children(page_id,token)
        # A previous attempt may have stopped after creating an HTML-backed frame.
        finalize_frames(payload['children'],got,token)
        got=children(page_id,token)
        verify(payload['children'][:len(got)],got,token)
        remaining=payload['children'][len(got):]
        if any(b['type']=='embed' for b in remaining):
            uid=state.get('frame_upload_id') or ensure_upload(token,run)
            state.update(frame_upload_id=uid,frame_method='SHARED_DUMMY_THEN_PAGES')
            checkpoint()
        else:
            uid=None
        while remaining:
            chunk,remaining=remaining[:100],remaining[100:]
            request_json('PATCH',f'/blocks/{page_id}/children',token,json={'children':creation_blocks(chunk,uid)})
            finalize_frames(payload['children'],children(page_id,token),token)
        verify(payload['children'],children(page_id,token),token)
        assert_audio_audit(payload,len(audio_by_ref))
        delivery_status='PARTIAL' if missing_audio_refs else 'PASS'
        state.update(status=delivery_status,verse_count=len(j['verses']),json3_sha256=digest(payload),
          NOTION_PAGE_CREATED=True,TEXT_DELIVERED=True,HTML_IMPLEMENTED_COUNT=len(routes),AUDIO_IMPLEMENTED_COUNT=len(audio_by_ref),
          missing_audio_refs=missing_audio_refs,missing_html_refs=[],failure_details=manifest.get('failed_verses',[]),
          ai_generated_audio_refs=media_status['ai_generated_audio_refs'],
          open_bible_audio_refs=media_status['open_bible_audio_refs']); checkpoint()
        from r2_cover import apply as apply_cover
        apply_cover(req['run_id'],page_id,state_path)
        print(f'{delivery_status}: JSON3 delivered and every available Notion block/text/link/media verified; missing_audio={missing_audio_refs}')
    except Exception as e:
        state.update(status='FAIL',error=str(e)); checkpoint(); raise

if __name__=='__main__': main()
