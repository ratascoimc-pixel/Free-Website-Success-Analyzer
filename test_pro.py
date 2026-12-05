import os
from unittest.mock import patch
from fastapi.testclient import TestClient
from scanner import score, scan
from app import app

def test_completed_pass_rate():
    s=score([{'category':'SEO','status':x} for x in ['pass']*48+['review']*13+['na']*2])
    assert (s['overall'],s['completion'],s['completed_pass_rate'])==(79,79,100)
    assert score([{'category':'SEO','status':'review'}])['completed_pass_rate'] is None
    assert score([{'category':'SEO','status':'fail'}])['completed_pass_rate']==0

def test_private_routes_require_auth():
    with patch.dict(os.environ,{'REPAIR_PASSWORD':'long-test-password-123','REPAIR_USERNAME':'admin'}):
        with TestClient(app) as c:
            payload={'url':'https://example.com/','business':'Example','service':'Design','area':'US','reach':'national','max_pages':12}
            assert c.post('/api/pro/scan',json=payload).status_code==401
            assert c.post('/api/pro/lighthouse',json={'url':payload['url']}).status_code==401
            with patch('app.scan',return_value={'example':True}) as m:
                r=c.post('/api/pro/scan',json=payload,auth=('admin','long-test-password-123'))
                assert r.status_code==200 and m.call_args.args[-1]==12
            assert c.post('/api/pro/scan',json={**payload,'max_pages':21},auth=('admin','long-test-password-123')).status_code==422

def test_recursive_crawl():
    base='https://example.com/'
    def fetch(u,*args,**kwargs):
        path=u.removeprefix(base)
        if path=='robots.txt':return {'url':u,'status':200,'headers':{},'body':b'User-agent: *\nDisallow: /private','ms':1}
        if path=='sitemap.xml':return {'url':u,'status':404,'headers':{},'body':b'','ms':1}
        if path=='missing':return {'url':u,'status':404,'headers':{},'body':b'','ms':1}
        links={'':'<a href="/about">About</a>','about':'<a href="/contact">Contact</a><a href="/missing">Missing</a><a href="/private">Private</a>','contact':'<a href="/services">Services</a>'}.get(path,'')
        return {'url':u,'status':200,'headers':{'content-type':'text/html'},'body':f'<html><head><title>Duplicate</title><meta name="description" content="Same"></head><body><main><h1>Hi</h1>{links}</main></body></html>'.encode(),'ms':1}
    with patch('scanner.fetch',side_effect=fetch):
        r=scan(base,'Example','Design','US','national',12)
    assert r['coverage']['scanned']==4
    assert r['diagnostics']['broken_internal_pages'][0]['status']==404
    assert r['diagnostics']['duplicate_metadata']
    assert all('/private' not in p['url'] for p in r['pages'])


def test_reference_findings_group_sources_and_distinguish_unverified():
    from scanner import reference_checks

    base = 'https://example.com/'
    second = base + 'services'
    pages = [
        {'url': base, 'body': b'<a href="/gone">Book now</a><img src="/missing.png" alt="Shop"><a href="/rates.pdf" download>Rates</a><a href="/search?q=private">Search</a>'},
        {'url': second, 'body': b'<a href="/gone">Booking</a><a href="/busy">Help</a><a href="https://other.example.org/">External</a>'},
    ]
    codes = {'gone': 404, 'missing.png': 410, 'rates.pdf': 200, 'busy': 403}

    def fetch(url, **kwargs):
        assert kwargs['headers_only'] and kwargs['allow_url'](url)
        return {'status': codes[url.removeprefix(base)]}

    with patch('scanner.fetch', side_effect=fetch) as mocked:
        checks, responsive = reference_checks(pages, {}, lambda _: True, False)
    assert mocked.call_count == 4
    assert len(responsive) == 1
    assert len(checks) == 3
    assert 'Book now' in checks[0]['evidence'] and 'Booking' in checks[0]['evidence']
    assert 'HTTP 410' in checks[1]['evidence']
    assert checks[2]['status'] == 'review'
    assert '1 eligible destinations remain unverified' in checks[2]['evidence']

    with patch('scanner.fetch', return_value={'status': 200}):
        _, followup = reference_checks(pages, {}, lambda _: True, False)
    assert checks[0]['id'] in followup
