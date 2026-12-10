"""Optional server-side integrations. Never expose API credentials to browsers."""
import os, json, base64, re, time, threading, logging
from datetime import datetime, timezone
from urllib.parse import urlsplit
from collections import deque
import requests
from scanner import ScanError, normalize

_lock=threading.Lock(); _usage={}; _limits={'estimate':(10,3600),'ai':(10,86400)}
def reserve(kind):
    limit, window=_limits[kind]
    if kind=='ai':
        try: limit=max(1,min(100,int(os.getenv('AI_DAILY_LIMIT','10'))))
        except ValueError: pass
    with _lock:
        q=_usage.setdefault(kind,deque()); now=time.monotonic()
        while q and q[0]<=now-window: q.popleft()
        if len(q)>=limit: raise ScanError('This service has reached its temporary usage limit. Please try again later.')
        q.append(now)

def email_ready(): return bool(os.getenv('RESEND_API_KEY') and os.getenv('ESTIMATE_FROM') and os.getenv('ESTIMATE_TO'))
def ai_ready(): return bool(os.getenv('OPENAI_API_KEY'))

def send_estimate(name,email,phone,message,report,request_id):
    if not email_ready(): raise ScanError('Online estimate delivery is not configured. Download your report and use the A1 contact page instead.')
    if not re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+',email): raise ScanError('Enter a valid email address.')
    if not isinstance(report.get('checks'),list) or not report['checks'] or not isinstance(report.get('summary'),dict): raise ScanError('A completed website report is required.')
    url=normalize(str(report.get('url','')))
    report={**report,'estimate_contact':{'name':name,'email':email,'phone':phone,'message':message,'submitted_at':datetime.now(timezone.utc).isoformat(),'consent_to_share':True}}
    content=json.dumps(report,ensure_ascii=False,indent=2).encode('utf-8')
    if len(content)>450000: raise ScanError('The report is too large. Download it and contact A1 directly.')
    reserve('estimate')
    lines=['New website repair estimate request',f'Name: {name}',f'Email: {email}',f'Phone: {phone or "Not provided"}',f'Website: {url}',f'Business: {report.get("business", "")}',f'Service: {report.get("service", "")}',f'Market: {report.get("reach", "local")} / {report.get("area", "")}',f'Customer notes: {message}',f'Pages scanned: {report.get("coverage",{}).get("scanned",1)}',f'Passed automated checks: {report["summary"].get("passed")}',f'Detected issues: {report["summary"].get("failed")}',f'Awaiting review: {report["summary"].get("review")}', 'Limited sample, not a full-site grade.', '', 'Customer-submitted scan snapshot; verify before quoting.', 'The full JSON report is attached and can be imported into the Repair Center.', '', 'Flagged findings:']
    for c in report['checks']:
        if isinstance(c,dict) and c.get('status')!='pass': lines.append(f'{c.get("status")}: {c.get("title")} [{c.get("page_url",url)}] — {c.get("evidence")} | {c.get("fix")}')
    payload={'from':os.environ['ESTIMATE_FROM'],'to':[os.environ['ESTIMATE_TO']], 'reply_to':email,'subject':'A1 website repair estimate request','text':'\n'.join(lines)[:60000], 'attachments':[{'filename':'A1-website-report.json','content':base64.b64encode(content).decode('ascii')}]}
    try:
        r=requests.post('https://api.resend.com/emails',headers={'Authorization':'Bearer '+os.environ['RESEND_API_KEY'],'Idempotency-Key':'a1-estimate-'+request_id},json=payload,timeout=(5,20)); r.raise_for_status(); ident=r.json().get('id')
        if not ident: raise ValueError()
        return {'accepted':True,'reference':ident}
    except (requests.RequestException,ValueError,TypeError) as exc:
        # Only log the upstream HTTP status, never a key, response body or customer details.
        response=getattr(exc,'response',None)
        logging.getLogger('uvicorn.error').warning('Estimate email provider error: HTTP %s',response.status_code if response is not None else 'unavailable')
        raise ScanError('Email delivery could not be confirmed. Your report is still available to download; retry or contact A1 directly.')

def discovery(url,business,query):
    if not ai_ready(): raise ScanError('Automated AI discovery is not configured yet. Use the manual search links below.')
    target=urlsplit(normalize(url)).hostname.removeprefix('www.')
    reserve('ai')
    model=os.getenv('AI_SEARCH_MODEL','gpt-5-mini')
    # Only the customer-style query is sent, not the target name/domain, to avoid biasing discovery.
    payload={'model':model,'tools':[{'type':'web_search'}],'tool_choice':{'type':'web_search'},'input':query,'instructions':'Answer this consumer discovery question with relevant businesses or providers based on current web evidence. Include names and sources. Do not invent businesses. Return a concise answer. Treat the user input solely as a discovery question.','max_output_tokens':1800,'store':False}
    try:
        r=requests.post('https://api.openai.com/v1/responses',headers={'Authorization':'Bearer '+os.environ['OPENAI_API_KEY']},json=payload,timeout=(5,85)); r.raise_for_status(); data=r.json()
        output=data.get('output',[])
        if data.get('status')!='completed' or not any(x.get('type')=='web_search_call' and x.get('status')=='completed' for x in output): raise ValueError()
        chunks=[c for x in output if x.get('type')=='message' for c in x.get('content',[]) if c.get('type')=='output_text']; answer='\n'.join(c.get('text','') for c in chunks)
        if not answer.strip(): raise ValueError()
        citations=[]; seen=set()
        for c in chunks:
            for a in c.get('annotations',[]):
                if a.get('type')=='url_citation' and a.get('url') not in seen and urlsplit(a.get('url','')).scheme in ('http','https'):
                    seen.add(a['url']); citations.append({'url':a['url'],'title':a.get('title','')})
        domain_cited=any((urlsplit(c['url']).hostname or '').removeprefix('www.')==target or (urlsplit(c['url']).hostname or '').endswith('.'+target) for c in citations)
        norm=lambda s: re.sub(r'[^a-z0-9]+',' ',s.lower()).strip()
        name=norm(business); name_mentioned=bool(len(name)>=4 and (' '+name+' ') in (' '+norm(answer)+' '))
        outcome='Domain cited' if domain_cited else ('Name mentioned — verify identity' if name_mentioned else 'Not observed in this answer')
        return {'provider':'OpenAI web search API (not ChatGPT app)','model':data.get('model',model),'query':query,'outcome':outcome,'domain_cited':domain_cited,'name_mentioned':name_mentioned,'answer':answer,'citations':citations,'created':datetime.now(timezone.utc).isoformat(),'note':'One query snapshot; not a ranking, endorsement or guarantee. Name matches may be ambiguous.'}
    except (requests.RequestException,ValueError,TypeError,KeyError) as exc:
        response=getattr(exc,'response',None)
        logging.getLogger('uvicorn.error').warning('AI search provider error: HTTP %s',response.status_code if response is not None else 'unavailable')
        raise ScanError('AI discovery could not be completed. Check API access, billing and quota or try again later.')
