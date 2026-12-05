import os,socket
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from scanner import normalize,public_ips,analyze,score,scan,ScanError
from app import app
BAD=b'<html><head><meta name="robots" content="noindex"><meta name="viewport" content="user-scalable=no"></head><body><img src="hero.jpg"><input id="email"><button></button><a href="/contact">Contact</a></body></html>'
GOOD=b'<html lang="en"><head><title>Business</title><meta name="description" content="Local business"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><h1>Business</h1><img src="hero.jpg" alt="Store front"><label for="email">Email</label><input id="email"><button>Submit</button><a href="/contact">Contact</a></body></html>'
def page(html):return {'url':'https://example.com/','status':200,'headers':{'content-type':'text/html'},'body':html,'ms':50}
def test_checks():
    a=analyze(page(BAD)); b=analyze(page(GOOD)); assert score(a)['overall']<score(b)['overall']; assert {x['id'] for x in a if x['status']=='fail'}>={'alt','labels','buttons','zoom','index','lang','title'};assert score(b)['review']>0
@pytest.mark.parametrize('url',['http://127.0.0.1','https://169.254.169.254/','http://localhost','http://example.com:8080','https://x:y@example.com','file:///etc/passwd','http://example.internal/'])
def test_url(url):
    with pytest.raises(ScanError):normalize(url)
def test_normalize():assert normalize('example.com/hello?token=private#section')=='https://example.com/hello'
def test_private_dns():
    with patch('socket.getaddrinfo',return_value=[(socket.AF_INET,0,0,'',('127.0.0.1',443))]):
        with pytest.raises(ScanError):public_ips('example.com',443)
def test_scan():
    with patch('scanner.fetch',side_effect=[page(BAD),ScanError('missing'),ScanError('missing')]):
        r=scan('example.com','Example','locksmith','Florida'); assert len(r['queries'])==3;assert r['summary']['failed']>0

def test_routes():
    with patch.dict(os.environ,{'REPAIR_PASSWORD':'test-password-123456789'}):
        client=TestClient(app); assert client.get('/').status_code==200; assert client.get('/repair').status_code==401; assert client.get('/repair',auth=('admin','test-password-123456789')).status_code==200
        with patch('app.scan',return_value={'version':1}):
            assert client.post('/api/scan',json={'url':'example.com','business':'x','service':'x','area':'x'}).json()['version']==1

def test_repair_evidence():
    checks={c['id']:c for c in analyze(page(b'<html><h1>First heading</h1><h1>Second heading</h1><input name="customer_email" placeholder="Email"><button id="checkout"></button></html>'))}
    assert 'customer_email' in checks['labels']['evidence']
    assert 'checkout' in checks['buttons']['evidence']
    assert 'First heading' in checks['h1']['evidence'] and 'Second heading' in checks['h1']['evidence']

def test_keyless_lighthouse():
    from scanner import lighthouse
    with patch('scanner.public_ips'),patch('scanner.requests.get') as get:
        response=get.return_value; response.status_code=200
        response.json.return_value={'lighthouseResult':{'categories':{'accessibility':{'score':.8,'auditRefs':[{'id':'label'}]}},'audits':{'label':{'score':0,'details':{'items':[{'node':{'selector':'input#email'}}]}},'largest-contentful-paint':{'displayValue':'2.5 s'}}}}
        result=lighthouse('example.com',None)
        params=get.call_args.kwargs['params']
        assert not any(k=='key' for k,v in params)
        assert ('category','best-practices') in params
        assert result['scores']['accessibility']==80 and result['metrics']['largest-contentful-paint']=='2.5 s'
        assert result['issues'][0]['elements'][0]['selector']=='input#email'
        response.status_code=429
        with pytest.raises(ScanError,match='quota'):lighthouse('example.com',None)

def test_reach_queries():
    from scanner import discovery_queries
    assert all('New Port Richey' not in q for q in discovery_queries('website design','New Port Richey','worldwide'))
    assert all('United States' in q for q in discovery_queries('website design','United States','national'))
    assert all('Pasco County' in q for q in discovery_queries('locksmith','Pasco County','regional'))

def test_market_routes():
    client=TestClient(app)
    with patch('app.scan',return_value={'version':1}) as mocked:
        assert client.post('/api/scan',json={'url':'example.com','business':'Example','service':'design','reach':'worldwide'}).status_code==200
        mocked.assert_called_once_with('example.com','Example','design','Worldwide','worldwide')
    assert client.post('/api/scan',json={'url':'example.com','business':'Example','service':'design','reach':'local'}).status_code==422

def test_estimate_full_report():
    import json,base64
    from integrations import send_estimate
    report={'url':'https://example.com/','business':'Example','checks':[{'status':'fail','title':'Test','evidence':'e','fix':'f'}],'summary':{'overall':0,'failed':1},'lighthouse':{'scores':{'performance':80}},'ai_discovery':[{'answer':'sample'}],'observations':[{'outcome':'Found'}]}
    with patch.dict(os.environ,{'RESEND_API_KEY':'fake','ESTIMATE_FROM':'test@example.com','ESTIMATE_TO':'owner@example.com'}),patch('integrations.reserve'),patch('integrations.requests.post') as post:
        post.return_value.json.return_value={'id':'test-id'}
        result=send_estimate('Name','customer@example.com','','notes',report,'1234567890123456')
        payload=post.call_args.kwargs['json']; assert result['accepted'];assert payload['to']==['owner@example.com'];assert payload['reply_to']=='customer@example.com';attached=json.loads(base64.b64decode(payload['attachments'][0]['content'])); assert attached.pop('estimate_contact')['email']=='customer@example.com'; assert attached==report

def test_ai_evidence_and_unbiased_query():
    from integrations import discovery
    with patch.dict(os.environ,{'OPENAI_API_KEY':'fake'}),patch('integrations.reserve'),patch('integrations.requests.post') as post:
        post.return_value.json.return_value={'status':'completed','model':'test','output':[{'type':'web_search_call','status':'completed'},{'type':'message','content':[{'type':'output_text','text':'Example Business is listed.','annotations':[{'type':'url_citation','url':'https://www.example.com/','title':'Source'}]}]}]}
        result=discovery('example.com','Example Business','Who offers design nationwide?')
        assert result['domain_cited'] and result['name_mentioned'];assert result['outcome']=='Domain cited'
        payload=post.call_args.kwargs['json'];assert payload['input']=='Who offers design nationwide?';assert 'Example Business' not in str(payload);assert 'example.com' not in str(payload)
        post.return_value.json.return_value['output']=post.return_value.json.return_value['output'][1:]
        with pytest.raises(ScanError): discovery('example.com','Example Business','Who offers design nationwide?')

def test_unconfigured_and_consent():
    client=TestClient(app)
    payload={'name':'Test','email':'test@example.com','report':{},'request_id':'1234567890123456','consent':False}
    assert client.post('/api/estimate',json=payload).status_code==422
    with patch.dict(os.environ,{'RESEND_API_KEY':'','OPENAI_API_KEY':''}):
        config=client.get('/api/config').json();assert not config['estimate'] and not config['ai_search']


def test_sample_scope_and_completion():
    from scanner import MAX_PAGES
    homepage=page(GOOD+b'<nav><a href="/services">Services</a><a href="/contact">Contact</a><a href="/about">About</a><a href="/checkout">Checkout</a><a href="https://outside.example.org/">External</a><a href="/remove?item=1">Remove</a></nav>')
    robots={**page(b'User-agent: *\nAllow: /\nDisallow: /about\n'),'url':'https://example.com/robots.txt'}
    sitemap={**page(b'<urlset><url><loc>https://example.com/contact</loc></url></urlset>'),'url':'https://example.com/sitemap.xml'}
    servicepage={**page(BAD),'url':'https://example.com/services'}
    contactpage={**page(GOOD),'url':'https://example.com/contact'}
    hero={**page(b''),'url':'https://example.com/hero.jpg'}
    lookup={x['url']:x for x in [homepage,robots,sitemap,servicepage,contactpage,hero]}
    with patch('scanner.fetch',side_effect=lambda u,*a,**kw:lookup[normalize(u)]) as f:
        r=scan('example.com','Example','design','Worldwide','worldwide')
    assert r['version']==2 and r['coverage']['scanned']==3==MAX_PAGES
    assert r['coverage']['site_total_known'] is False and r['coverage']['skipped_by_policy']==1
    assert len(set(c['id'] for c in r['checks']))==len(r['checks'])
    assert len([c for c in r['checks'] if c['check_id']=='robots'])==1
    assert any(c['status']=='fail' and c['page_url']==servicepage['url'] for c in r['checks'])
    assert r['summary']['total']==len(r['checks'])
    assert r['summary']['completion']==round(100*(r['summary']['passed']+r['summary']['failed'])/r['summary']['applicable'])
    assert len(f.call_args_list)==6

def test_unavailable_page_is_not_pass():
    home=page(GOOD+b'<nav><a href="/contact">Contact</a></nav>')
    robots={**page(b'User-agent: *\nAllow: /'),'url':'https://example.com/robots.txt'}
    with patch('scanner.fetch',side_effect=[home,robots,ScanError('missing'),ScanError('timeout'),page(b''),ScanError('timeout')]):
        r=scan('example.com','Example','design','US','national')
    assert r['coverage']['scanned']==1 and r['coverage']['attempted']==2
    assert r['pages'][1]['status']=='unavailable'
    assert r['summary']['failed']==0 and r['summary']['completion']<100

def test_robots_unavailable_skips_extra():
    home=page(GOOD+b'<nav><a href="/about">About</a></nav>')
    with patch('scanner.fetch',side_effect=[home,ScanError('missing'),ScanError('missing')]) as f:
        r=scan('example.com','Example','design','US','national')
    assert r['coverage']['scanned']==1 and r['coverage']['skipped_by_policy']==1 and f.call_count==3

def test_extra_redirect_restriction():
    from scanner import fetch
    with patch('scanner.public_ips') as dns:
        with pytest.raises(ScanError,match='scope'):fetch('https://outside.example.org/',allow_url=lambda u:False)
        dns.assert_not_called()

def test_large_inline_image():
    from scanner import parse_html, MAX_BYTES
    body=b'<html><img alt="Book cover" src="data:image/png;base64,'+b'A'*7_400_000+b'"><h1>Books</h1></html>'
    assert len(body)<MAX_BYTES
    parsed=parse_html(body)
    assert parsed.img['alt']=='Book cover' and parsed.h1.text=='Books'
    assert parsed.img['src']=='data:image/embedded;base64,OMITTED'
    checks={c['id']:c for c in analyze(page(body))}
    assert f'{len(body):,}' in checks['transfer']['evidence']

def test_parse_budget():
    from scanner import parse_html
    with pytest.raises(ScanError,match='parsing budget'):parse_html(b'<p>'+b'x'*2_000_001+b'</p>')

@pytest.mark.parametrize('status,code,expected',[(401,'invalid_api_key','API key'),(429,'insufficient_quota','billing'),(429,'rate_limit_exceeded','rate limit'),(400,'invalid_value','configuration'),(403,'other','permissions')])
def test_ai_error_messages(status,code,expected):
    import requests
    from integrations import discovery
    response=requests.Response();response.status_code=status;response._content=('{"error":{"code":"'+code+'"}}').encode()
    with patch.dict(os.environ,{'OPENAI_API_KEY':'fake'}),patch('integrations.reserve'),patch('integrations.requests.post',return_value=response):
        with pytest.raises(ScanError,match=expected):discovery('example.com','Example','Who offers design?')

def test_incomplete_discovery():
    from integrations import discovery
    with patch.dict(os.environ,{'OPENAI_API_KEY':'fake'}),patch('integrations.reserve'),patch('integrations.requests.post') as post:
        post.return_value.json.return_value={'status':'incomplete','incomplete_details':{'reason':'max_output_tokens'},'output':[]}
        with pytest.raises(ScanError,match='incomplete'):discovery('example.com','Example','Who offers design?')

def test_forbidden_scan():
    with patch('scanner.fetch',return_value={**page(BAD),'status':403}):
        with pytest.raises(ScanError,match='access denied'):
            scan('example.com','Example','design','US','national')

def test_ai_transient_retry():
    import requests
    from integrations import discovery
    bad=requests.Response();bad.status_code=503
    good=requests.Response();good.status_code=200
    good._content=b'{"status":"completed","output":[{"type":"web_search_call","status":"completed"},{"type":"message","content":[{"type":"output_text","text":"Example Business","annotations":[]}]}]}'
    with patch.dict(os.environ,{'OPENAI_API_KEY':'fake'}),patch('integrations.reserve'),patch('integrations.time.sleep'),patch('integrations.requests.post',side_effect=[bad,good]) as post:
        assert discovery('example.com','Example Business','Who offers design?')['name_mentioned']
        assert post.call_count==2

@pytest.mark.parametrize('query',['Who can rekey my house in Hudson, Florida?','  Which local locksmith repairs commercial doors?  '])
def test_custom_discovery_route(query):
    with patch('app.guard'),patch('app.running') as running,patch('app.discovery',return_value={'query':query.strip()}) as find:
        response=TestClient(app).post('/api/discovery',json={'url':'example.com','business':'Example','service':'locksmith','area':'Hudson, Florida','reach':'local','query':query})
        assert response.status_code==200
        find.assert_called_once_with('example.com','Example',query.strip())
        running.release.assert_called_once()

@pytest.mark.parametrize('extra',[{}, {'query':'   '},{'query':'a'*501}])
def test_custom_discovery_invalid(extra):
    with patch('app.discovery') as find:
        response=TestClient(app).post('/api/discovery',json={'url':'example.com','business':'Example','service':'locksmith','area':'Hudson','reach':'local',**extra})
        assert response.status_code==422
        find.assert_not_called()

def test_legacy_discovery_index():
    from scanner import discovery_queries
    with patch('app.guard'),patch('app.running'),patch('app.discovery',return_value={}) as find:
        response=TestClient(app).post('/api/discovery',json={'url':'example.com','business':'Example','service':'locksmith','area':'Hudson','reach':'local','query_index':1})
        assert response.status_code==200
        find.assert_called_once_with('example.com','Example',discovery_queries('locksmith','Hudson','local')[1])


def test_applicable_score():
    checks=[{'category':'SEO','status':x} for x in ['pass','review','na']]
    assert score(checks)['overall']==50 and score(checks)['completion']==50
    checks[1]['status']='fail'
    assert score(checks)['overall']==50 and score(checks)['completion']==100
    checks[1]['status']='pass'
    assert score(checks)['overall']==100
    assert score([{'category':'SEO','status':'na'}])['overall'] is None
    assert score([{'category':'SEO','status':'pass'}]*300+[{'category':'SEO','status':'review'}])['overall']==99


def test_header_baseline():
    p=page(GOOD)
    p['headers'].update({'strict-transport-security':'max-age=31536000; includeSubDomains','content-security-policy':"base-uri 'self'; object-src 'none'; frame-ancestors 'self'",'x-content-type-options':'nosniff'})
    def result(): return next(x for x in analyze(p) if x['id']=='headers')
    assert result()['status']=='pass'
    p['headers']['strict-transport-security']='max-age=0'
    assert result()['status']=='review'
    p['headers']['strict-transport-security']='max-age=31536000'
    p['headers']['content-security-policy']="base-uri *; object-src 'none'; frame-ancestors 'self'"
    assert result()['status']=='review'
    p['headers']['content-security-policy']="base-uri 'self'; object-src 'none'; frame-ancestors 'self'"
    p['headers']['x-content-type-options']='invalid'
    assert result()['status']=='review'
    p['headers']['x-content-type-options']='nosniff'
    p['headers']['content-security-policy-report-only']=p['headers'].pop('content-security-policy')
    assert result()['status']=='review'
