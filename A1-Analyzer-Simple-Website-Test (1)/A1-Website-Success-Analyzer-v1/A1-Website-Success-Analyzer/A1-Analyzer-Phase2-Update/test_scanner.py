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
