"""Two-phase Actions entry point. The ChatGPT handoff is a committed JSON1.1."""
import json, os, shutil, subprocess, sys
from pathlib import Path
from prepare import validate_request
from completion_gate import inspect_completion
from handoff import (no_action, pipeline_failure, ready_for_email,
                     waiting_for_cover, waiting_for_json2, write_handoff)

def cmd(*args): subprocess.run(args,check=True)
def commit_run(run,message):
    if not os.getenv('GITHUB_ACTIONS'): return
    cmd('git','config','user.name','github-actions[bot]')
    cmd('git','config','user.email','41898282+github-actions[bot]@users.noreply.github.com')
    cmd('git','add',str(run))
    if subprocess.run(['git','diff','--cached','--quiet']).returncode:
        cmd('git','commit','-m',message)
        cmd('git','push','origin','HEAD:asaichi-torah-ver3')

def publish_pages(run,routes):
    assert all(r['mode']=='GITHUB_PAGES' for r in routes), 'Ver.3 requires Pages for every verse'
    pending=routes
    if not pending: return
    import requests
    checkout=Path('/tmp/torah-ver3-pages')
    cmd('git','fetch','origin','main')
    cmd('git','worktree','add',str(checkout),'origin/main')
    j=json.loads((run/'json1.json').read_text())
    destination=checkout/'ver3-public'/run.name; destination.mkdir(parents=True,exist_ok=True)
    for r in pending:
        _,ch,n=r['ref'].split('.')
        filename=f'{j["request"]["passage"]["book"].lower()}-{ch}-{n}.html'
        source=run/'html'/filename; target=destination/filename
        if target.exists(): assert target.read_bytes()==source.read_bytes(), 'Immutable Pages conflict'
        else: target.write_bytes(source.read_bytes())
        r['url']=f'https://theologia165.github.io/torah-hebrew-html/ver3-public/{run.name}/{filename}'
    cmd('git','-C',str(checkout),'add','ver3-public')
    if subprocess.run(['git','-C',str(checkout),'diff','--cached','--quiet']).returncode:
        cmd('git','-C',str(checkout),'commit','-m','Publish all Ver.3 verse HTML to GitHub Pages')
        cmd('git','-C',str(checkout),'push','origin','HEAD:main')
    # GITHUB_TOKEN pushes do not trigger branch-based Pages builds automatically.
    response=requests.post('https://api.github.com/repos/theologia165/torah-hebrew-html/pages/builds',
        headers={'Authorization':'Bearer '+os.environ['GITHUB_TOKEN'],
                 'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'},timeout=30)
    response.raise_for_status()
    import time
    for r in pending:
        _,ch,n=r['ref'].split('.')
        expected=(destination/f'{j["request"]["passage"]["book"].lower()}-{ch}-{n}.html').read_bytes()
        for attempt in range(30):
            try:
                response=requests.get(r['url'],timeout=30)
                if response.ok and response.content==expected: break
            except requests.RequestException:
                pass
            time.sleep(10)
        else: raise ValueError('Pages HTML not yet published: '+r['ref'])
    (run/'html-route.json').write_text(json.dumps(routes,ensure_ascii=False,indent=2)+'\n')

def main():
    request=Path('ver3/request.json'); r=json.loads(request.read_text()); validate_request(r)
    assert r['mode'] in ('prepare','publish','acceptance')
    run=Path('ver3/runs')/r['run_id']; run.mkdir(parents=True,exist_ok=True)
    last_successful_stage='REQUEST_VALIDATED'
    state_path=run/'delivery.json'
    from audio.repair import resume_allowed, execute as execute_audio_repair
    if resume_allowed(run):
        execute_audio_repair(run,commit_run)
        return
    completed_delivery=False
    completion_gate=None
    if state_path.exists() and json.loads(state_path.read_text()).get('status')=='PASS':
        delivery=json.loads(state_path.read_text())
        payload=json.loads((run/'json3.json').read_text())
        actual_audio=sum(1 for b in payload['children'] if b['type']=='audio')
        declared_audio=payload.get('media_status',{}).get('audio_implemented_count',actual_audio)
        audited_audio=delivery.get('AUDIO_IMPLEMENTED_COUNT',actual_audio)
        if actual_audio!=declared_audio or actual_audio!=audited_audio:
            print(f'REOPEN_FALSE_PASS: JSON3 audio blocks={actual_audio} media_status={declared_audio} delivery={audited_audio}')
            delivery.update(status='PARTIAL',operation='REOPEN_FALSE_PASS_AUDIO_AUDIT')
            state_path.write_text(json.dumps(delivery,ensure_ascii=False,indent=2)+'\n')
        else:
            completion_gate=inspect_completion(run)
            completed_delivery=completion_gate['complete']
            if not completed_delivery:
                cmd(sys.executable,'ver3/scripts/test_contracts.py',str(run))
                ready_for_email(run,delivery,completion_gate)
                commit_run(run,'Request missing Ver.3 email and state finalization')
                print('WAITING_FOR_FINALIZATION: '+','.join(completion_gate['reasons']))
                return
    if completed_delivery:
        # Explicit media-only repair: regenerate per-verse audio and update only
        # existing Notion audio blocks. Text, HTML embeds, cover, email, and
        # production state remain unchanged.
        from audio.repair import pending as audio_repair_pending, execute as execute_audio_repair
        if audio_repair_pending(run):
            execute_audio_repair(run, commit_run)
            return
        # A separately requested display-only research restyle is the sole permitted post-PASS mutation.
        restyle_request=run/'research-style-refresh.json'
        restyle_done=run/'research-style-refresh.done.json'
        if restyle_request.exists() and not restyle_done.exists():
            cmd(sys.executable,'ver3/scripts/restyle_research.py',str(run))
            restyle_done.write_text(json.dumps({'status':'PASS','operation':'DISPLAY_ONLY_RESTYLE'})+'\\n')
            no_action(run)
            commit_run(run,'Restyle research callouts on existing Notion page')
            print('PASS: display-only research restyle completed')
            return
        # Completed pages can include user-approved edits. Never replay the old JSON3.
        cmd(sys.executable,'ver3/scripts/test_contracts.py',str(run))
        no_action(run)
        commit_run(run,'Record completed Ver.3 Work handoff')
        print('SKIP_COMPLETED_DELIVERY: contract tests passed; existing Notion page unchanged')
        return
    try:
        cmd(sys.executable,'ver3/scripts/prepare.py',str(request))
        last_successful_stage='JSON1_JSON1_1_EXPORTED'
        commit_run(run,'Export Neon JSON1 and ChatGPT JSON1.1')
        if r['mode']=='acceptance':
            cmd(sys.executable,'ver3/scripts/test_contracts.py',str(run))
            # Full-aliyah source -> independent per-verse MP3, using DB token counts.
            j=json.loads((run/'json1.json').read_text())
            audio_input={'sequence':r['sequence'],'passage':r['passage'],'verses':[
              {'chapter':int(v['ref'].split('.')[1]),'verse':int(v['ref'].split('.')[2]),'words':[t for t,w in zip(v['tokens'],v['layout']['words']) if w.get('read_aloud',True)]} for v in j['verses']]}
            tmp=Path('/tmp/ver3-audio-input.json'); tmp.write_text(json.dumps(audio_input))
            cmd(sys.executable,'ver3/scripts/build_audio.py',str(tmp),'/tmp/ver3-audio')
            cmd(sys.executable,'ver3/scripts/verify_audio.py','/tmp/ver3-audio')
            manifest=json.loads(Path('/tmp/ver3-audio/audio_manifest.json').read_text())
            (run/'audio-acceptance.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
            write_handoff(run,phase='ACCEPTANCE',status='PASS',next_action='NONE',
                stage_spec='ver3/spec/work-entry.md',required_inputs=(run/'audio-acceptance.json',),
                details={'reason':'Acceptance mode never publishes Notion or Gmail.'})
            print('PASS: acceptance only; no Notion page or email created')
            return
        if not (run/'json2.json').exists():
            waiting_for_json2(run)
            print('WAITING_FOR_JSON2: ChatGPT must read '+str(run/'json1.1.json')); return
        cmd(sys.executable,'ver3/scripts/compose.py',str(run))
        last_successful_stage='JSON2_COMPOSED'
        audio=run/'audio'
        if not (audio/'audio_manifest.json').exists():
            cmd(sys.executable,'ver3/scripts/build_audio.py',str(run/'audio-input.json'),str(audio))
            # Keep r1 and r2, omit the large continuous source from GitHub artifacts.
            for p in audio.glob('*_source.mp3'): p.unlink()
        manifest=json.loads((audio/'audio_manifest.json').read_text())
        if manifest.get('failed_verses') or (run/'ai-audio-request.json').exists():
            # Audio is an independent medium. A fallback failure must remain
            # fully audited, but must not suppress delivery of valid text,
            # HTML, cover, or the other verse recordings.
            fallback=subprocess.run(
                [sys.executable,'ver3/scripts/resolve_audio.py',str(run)],
                text=True,capture_output=True)
            if fallback.stdout: print(fallback.stdout,end='')
            if fallback.stderr: print(fallback.stderr,end='',file=sys.stderr)
            if fallback.returncode:
                manifest=json.loads((audio/'audio_manifest.json').read_text())
                error={
                  'source':'AUDIO_FALLBACK_PIPELINE','status':'FAILED',
                  'returncode':fallback.returncode,
                  'message':fallback.stderr[-2000:] or fallback.stdout[-2000:]
                }
                manifest['audio_fallback_pipeline_error']=error
                for failed in manifest.get('failed_verses',[]):
                    failed['FALLBACK_STATUS']='FAILED'
                    failed.setdefault('FALLBACK_ATTEMPTS',[]).append(error)
                (audio/'audio_manifest.json').write_text(
                    json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
                print('PARTIAL: fallback pipeline failed; continuing media delivery')
        # Reload after fallback, so an old manifest cannot overwrite newly
        # resolved verses. Only unpublished cached output can be recalibrated.
        from audio.processing import AudioDurationError, retry_cached_speed
        from audio.manifest import write_json_atomic
        manifest_path = audio/'audio_manifest.json'
        manifest = json.loads(manifest_path.read_text())
        exhausted = []
        for v in manifest['verses']:
            try:
                if retry_cached_speed(audio, v):
                    write_json_atomic(manifest_path, manifest)
                    print('Retimed', v['ref'], v['r2_duration'], 'target',
                          v['r2_theoretical_duration'])
            except AudioDurationError as error:
                if r['mode'] != 'publish':
                    raise
                exhausted.append({'ref': v['ref'], 'findings': ['CACHED_DURATION_RETRY_EXHAUSTED']})
                print(f'Unresolved cached duration for {v["ref"]}: {error}', file=sys.stderr)
        from audio_quality import inspect_audio
        from audio.quality import quarantine
        if exhausted:
            # Preserve the evidence and reverify every retained verse below.
            quarantine(run, {'blocking_refs': [row['ref'] for row in exhausted],
                             'verses': exhausted})
        quality = inspect_audio(run)
        if quality['machine_status'] != 'PASS':
            raise RuntimeError('Audio machine inspection failed; see audio-quality.json')
        # A playable but imperfect normal recording is retained and disclosed.
        # Historical/explicit strict repair policy remains unchanged.
        if quality['blocking_refs'] and r['mode']!='publish':
            quarantine(run, quality)
            cmd(sys.executable,'ver3/scripts/verify_audio.py',str(audio))
            quality = inspect_audio(run)
        last_successful_stage='AUDIO_VERIFIED_FOR_IMPLEMENTED_REFS'
        if r['mode']=='publish':
            from audio.boundary_flow import process as process_boundaries
            if not process_boundaries(run, commit_run):
                print('WAITING_FOR_WORK: review audio boundaries; unresolved audio may still be delivered')
                return
            # Candidates change only selected audio; retain a fresh machine
            # report without promoting boundary observations to full-content QA.
            quality = inspect_audio(run)
            if quality['machine_status'] != 'PASS':
                raise RuntimeError('Selected audio failed machine inspection')
        commit_run(run,'Build verified Ver.3 HTML and per-verse audio')
        if r['mode']=='publish':
            # Work receives only this short-lived presigned URL; it uploads no image binary to GitHub.
            from r2_cover import ticket, ticket_is_current
            cover_ticket=run/'cover-upload.json'
            cover_ready=run/'cover-ready.json'
            if not cover_ready.exists() and not ticket_is_current(cover_ticket):
                ticket(r['run_id'],cover_ticket)
                waiting_for_cover(run,'ISSUED_CURRENT')
                commit_run(run,'Issue short-lived R2 cover upload ticket')
                print('WAITING_FOR_R2_COVER_UPLOAD: Work must PUT the QA-passed JPEG and commit cover-ready.json'); return
            if not cover_ready.exists():
                waiting_for_cover(run,'CURRENT')
                print('WAITING_FOR_R2_COVER_READY: R2 upload completed but Work has not committed readiness'); return
            from midrash_output import direct_output
            if direct_output(r):
                cmd(sys.executable,'ver3/scripts/deliver.py',str(run),'--midrash')
            else:
                # During transition try the legacy output once, without making it a prerequisite.
                try:
                    subprocess.run([sys.executable,'ver3/scripts/deliver.py',str(run)],
                                   check=True,timeout=480)
                except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
                    print('Legacy output incomplete; revalidate the same RUN for Midrash Lab')
                    cmd(sys.executable,'ver3/scripts/deliver.py',str(run),'--midrash')
            last_successful_stage='DELIVERY_PACKAGE_AUDITED'
            delivery=json.loads(state_path.read_text(encoding='utf-8'))
            ready_for_email(run,delivery)
    except Exception as error:
        pipeline_failure(run,error,last_successful_stage)
        raise
    finally:
        commit_run(run,'Record Ver.3 handoff and delivery audit')

if __name__=='__main__': main()
