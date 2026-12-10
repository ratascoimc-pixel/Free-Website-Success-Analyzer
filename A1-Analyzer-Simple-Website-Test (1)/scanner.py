import http.client, ssl, socket, ipaddress, re, time, json
from urllib.parse import urlsplit, urljoin, urlunsplit, quote, unquote
import hashlib
from datetime import datetime, timezone
from bs4 import BeautifulSoup
import requests

MAX_BYTES = 12_000_000
MAX_PARSE_BYTES = 2_000_000
INLINE_IMAGE = re.compile(rb"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]{4096,}", re.I)

def parse_html(body):
    # Preserve image attributes and markup; discard only large encoded image payloads.
    compact = INLINE_IMAGE.sub(b"data:image/embedded;base64,OMITTED", body)
    if len(compact)>MAX_PARSE_BYTES:
        raise ScanError("HTML markup exceeds the 2 MB parsing budget even after removing large embedded images. A manual review is required.")
    return BeautifulSoup(compact, "html.parser")
class ScanError(Exception): pass

def normalize(value):
    value=value.strip()
    if not re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*://',value): value='https://'+value
    try:
        p=urlsplit(value); host=(p.hostname or '').encode('idna').decode('ascii').lower()
        if p.scheme not in ('http','https') or not host or '.' not in host or p.username or p.password or p.port not in (None,80 if p.scheme=='http' else 443): raise ValueError()
        if len(value)>1800 or '\\' in value or any(ord(c)<33 for c in value): raise ValueError()
        try: address=ipaddress.ip_address(host)
        except ValueError: address=None
        if address is not None: raise ValueError()
        if not re.fullmatch(r'[a-z0-9.-]+',host) or host.endswith(('.local','.localhost','.internal','.test','.invalid')): raise ValueError()
        # Public business sites only. Strip query/fragment to avoid sending secrets.
        return urlunsplit((p.scheme,host,quote(p.path or '/',safe="/%:@!$&'()*+,;=-._~"), '', ''))
    except (ValueError,UnicodeError): raise ScanError('Enter a public HTTP or HTTPS website URL, without credentials or a custom port.')

def public_ips(host,port):
    try: addresses=sorted({x[4][0] for x in socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)})
    except OSError: raise ScanError('The website domain could not be resolved.')
    if not addresses or any(not ipaddress.ip_address(x).is_global or ipaddress.ip_address(x).is_multicast for x in addresses): raise ScanError('Private, reserved and local network addresses are not allowed.')
    return addresses

class PinnedHTTP(http.client.HTTPConnection):
    def __init__(self,host,ip,port,timeout): super().__init__(host,port,timeout=timeout); self.ip=ip
    def connect(self): self.sock=socket.create_connection((self.ip,self.port),self.timeout)
class PinnedHTTPS(PinnedHTTP):
    def connect(self):
        super().connect(); self.sock=ssl.create_default_context().wrap_socket(self.sock,server_hostname=self.host)

def fetch(url,limit=MAX_BYTES,deadline=None,allow_url=None,headers_only=False):
    deadline=deadline or time.monotonic()+18
    for _ in range(5):
        if allow_url and not allow_url(url): raise ScanError("Additional page redirect was outside the permitted scan scope.")
        url=normalize(url); p=urlsplit(url); port=443 if p.scheme=='https' else 80
        ips=public_ips(p.hostname,port)
        remaining=deadline-time.monotonic()
        if remaining<=0: raise ScanError('The website took too long to respond.')
        conn=(PinnedHTTPS if port==443 else PinnedHTTP)(p.hostname,ips[0],port,min(5,remaining))
        started=time.monotonic()
        try:
            conn.request('GET',p.path or '/',headers={'User-Agent':'A1WebsiteSuccessAnalyzer/1.0 (public website audit)','Accept':('*/*' if headers_only else 'text/html,application/xhtml+xml,text/plain,application/xml,text/xml'),'Accept-Encoding':'identity','Connection':'close'})
            r=conn.getresponse(); headers={k.lower():v for k,v in r.getheaders()}
            if r.status in (301,302,303,307,308):
                if not headers.get('location'): raise ScanError('Redirect without destination.')
                url=urljoin(url,headers['location']); continue
            if headers_only:
                return {'url':url,'status':r.status,'headers':headers,'body':b'', 'ms':round((time.monotonic()-started)*1000)}
            data=bytearray()
            while len(data)<=limit:
                if time.monotonic()>deadline: raise ScanError('The website took too long to respond.')
                chunk=r.read1(min(65536,limit+1-len(data)))
                if not chunk: break
                data.extend(chunk)
            if len(data)>limit: raise ScanError(f'The response exceeded the {limit/1_000_000:g} MB download limit. Try a smaller public page or request a manual review.')
            if headers.get('content-encoding','identity').lower() not in ('identity',''): raise ScanError('Unsupported compressed response.')
            return {'url':url,'status':r.status,'headers':headers,'body':bytes(data),'ms':round((time.monotonic()-started)*1000)}
        except (OSError,http.client.HTTPException) as e: raise ScanError('Could not connect to the public website or validate its HTTPS certificate.') from e
        finally: conn.close()
    raise ScanError('Too many redirects.')

def analyze(page, robots=None, sitemap=None):
    soup=parse_html(page['body']); h=page['headers']; url=page['url']; checks=[]
    def add(cat,key,title,status,evidence,fix,priority='medium'):
        checks.append(dict(category=cat,id=key,title=title,status=status,evidence=evidence,fix=fix,priority=priority))
    def binary(cat,key,title,ok,evidence,fix,priority='medium'):
        add(cat,key,title,'pass' if ok else 'fail',evidence,fix,priority)
    title=soup.title.get_text(' ',strip=True) if soup.title else ''
    desc=soup.find('meta',attrs={'name':re.compile('^description$',re.I)})
    description=(desc.get('content','').strip() if desc else '')
    h1=soup.find_all('h1'); canon=soup.find('link',rel='canonical')
    binary('SEO','title','Page title',bool(title),title[:180] or 'No title found.','Add a unique title describing the business, service and relevant location.','high')
    binary('SEO','description','Meta description',bool(description),description[:200] or 'No description found.','Write a unique, accurate description for this page.')
    binary('SEO','h1','Main heading',len(h1)==1,f'{len(h1)} H1 headings found. One clear H1 is our recommended convention.'+(' Headings: '+ '; '.join(x.get_text(' ',strip=True)[:120] for x in h1[:8]) if len(h1)>1 else ''),'Use one descriptive main heading; organize sections with H2/H3.')
    add('SEO','canonical','Canonical URL','pass' if canon and canon.get('href') else 'review',str(canon.get('href',''))[:200] if canon else 'No canonical link found. Not always required.','Review duplicate URLs; add an accurate self-referencing canonical if appropriate.')
    directives=' '.join([h.get('x-robots-tag','')]+[x.get('content','') for x in soup.find_all('meta') if x.get('name','').lower() in ('robots','googlebot','bingbot')]).lower()
    binary('SEO','index','Indexing directives','noindex' not in directives and 'none' not in directives,directives[:200] or 'No explicit noindex directive found. Actual indexing not verified.','Remove unintended noindex directives; verify in Google Search Console.','high')
    for obj,key,name in [(robots,'robots','Robots.txt'),(sitemap,'sitemap','XML sitemap')]:
        raw=obj['body'] if obj else b''
        valid=bool(obj and obj['status']==200 and (re.search(rb'(?im)^\s*(user-agent|sitemap)\s*:',raw) if key=='robots' else re.search(rb'<(?:\w+:)?(?:urlset|sitemapindex)\b',raw)))
        add('SEO',key,name,'pass' if valid else 'review',('Found: '+obj['url']) if valid else 'Not confirmed at the tested URL; other locations may exist.','Check robots.txt for accidental crawler blocks and declare a sitemap.' if key=='robots' else 'Locate or generate a valid XML sitemap and submit it in Search Console.')
    ld=soup.find_all('script',type='application/ld+json'); validld=0
    for s in ld:
        try: json.loads(s.get_text()); validld+=1
        except (ValueError,TypeError): pass
    add('AI readiness','schema','Structured data','pass' if validld else 'review',f'{validld} parseable JSON-LD blocks found (semantic accuracy not verified).','Add accurate Organization or LocalBusiness and service structured data where relevant.')
    text=' '.join(soup.stripped_strings); words=len(text.split())
    add('AI readiness','content','Readable business content','review',f'Approximately {words} words in initial HTML.','Verify that services, service area, hours, contact details and useful answers are clear and factually accurate. Check rendered content too.')
    add('AI readiness','identity','Business identity and citations','review','External directory consistency and AI citations are not automatically verified.','Check business listings, official profiles and trustworthy mentions for consistent name and contact information.')
    imgs=soup.find_all('img'); missing=[i for i in imgs if not i.has_attr('alt')]
    add('Accessibility','alt','Image alternatives','fail' if missing else ('pass' if imgs else 'na'),f'{len(missing)} of {len(imgs)} images lack an alt attribute. Empty alt can be correct for decorative images.'+(' Examples: '+', '.join((i.get('src') or '(no src)')[:90] for i in missing[:4]) if missing else ''),'Add meaningful alt text to informative images and empty alt="" to decorative images.','high')
    lang=soup.html.get('lang','') if soup.html else ''
    binary('Accessibility','lang','Document language',bool(lang),lang or 'No language attribute on html.','Set the correct document language, e.g. <html lang="en">.')
    controls=[x for x in soup.find_all(['input','textarea','select']) if x.get('type','').lower() not in ('hidden','submit','reset','button','image')]
    ids={x.get('for') for x in soup.find_all('label') if x.get('for') and x.get_text(strip=True)}
    def named(x): return bool(x.get('aria-label','').strip() or x.get('aria-labelledby','').strip() or (x.get('id') and x.get('id') in ids) or (x.find_parent('label') and x.find_parent('label').get_text(strip=True)))
    def element_hint(x):
        attrs=['id','name','type','placeholder','src']
        parts=[f'{k}={str(x.get(k))[:100]}' for k in attrs if x.get(k)]
        return x.name + (' ('+', '.join(parts)+')' if parts else '')
    def examples(nodes):
        return (' Examples: '+'; '.join(element_hint(x) for x in nodes[:12])) if nodes else ''
    unlabelled=[x for x in controls if not named(x)]
    add('Accessibility','labels','Form labels','fail' if unlabelled else ('pass' if controls else 'na'),f'{len(unlabelled)} of {len(controls)} controls lack an apparent label. Initial HTML only.'+examples(unlabelled),'Associate visible labels with form controls using matching for/id attributes. Verify accessible names.','high')
    badbtn=[x for x in soup.find_all('button') if not (x.get_text(strip=True) or named(x) or x.find('img',alt=True))]
    add('Accessibility','buttons','Button names','fail' if badbtn else ('pass' if soup.find('button') else 'na'),f'{len(badbtn)} buttons lack apparent text or accessible name.'+examples(badbtn),'Give icon-only buttons an accurate accessible name.','high')
    viewport=soup.find('meta',attrs={'name':re.compile('^viewport$',re.I)})
    vp=(viewport.get('content','') if viewport else '').lower().replace(' ','')
    maxzoom=re.search(r'maximum-scale=([0-9.]+)',vp)
    blocks='user-scalable=no' in vp or 'user-scalable=0' in vp
    if maxzoom:
        try: blocks=blocks or float(maxzoom.group(1))<2
        except ValueError: pass
    binary('Accessibility','zoom','Mobile zoom',not blocks,'Zoom restriction detected.' if blocks else 'No explicit zoom restriction found.','Remove restrictive viewport settings and test at 200% zoom.','high')
    add('Accessibility','manual','Manual accessibility tests','review','Keyboard, focus order, contrast, screen readers and form errors need rendered/manual review.','Test against WCAG 2.2 AA, including keyboard, zoom, focus, contrast, assistive technology and complete user journeys.','high')
    binary('Mobile','viewport','Mobile viewport',bool(viewport),'Viewport: '+vp[:160] if vp else 'No viewport metadata.','Add width=device-width, initial-scale=1 and test layout at narrow widths.')
    add('Mobile','layout','Responsive layout','review','Actual layout not rendered by the basic scanner.','Test on mobile and desktop; check overflow, tap targets and readable text.')
    binary('Security','https','Encrypted connection',url.startswith('https://'),url,'Configure HTTPS and redirect HTTP traffic to HTTPS.','high')
    # Assess a deliberately limited, documented header baseline, not overall security.
    hsts=h.get('strict-transport-security','')
    age=re.search(r'(?:^|;)\s*max-age\s*=\s*([0-9]+)\s*(?:;|$)',hsts,re.I)
    hsts_ok=bool(url.startswith('https://') and age and int(age.group(1))>0)
    mime_ok=h.get('x-content-type-options','').strip().lower()=='nosniff'
    csp={}
    for part in h.get('content-security-policy','').split(';'):
        tokens=part.lower().split()
        if tokens: csp.setdefault(tokens[0],tokens[1:])
    def restricted(name):
        return csp.get(name) in (["'none'"],["'self'"])
    csp_ok=restricted('base-uri') and restricted('frame-ancestors') and csp.get('object-src')==["'none'"]
    header_results={'HSTS positive max-age':hsts_ok,'MIME nosniff':mime_ok,'CSP base-uri, frame-ancestors and object-src restrictions':csp_ok}
    evidence='; '.join(f'{name}: {"met" if ok else "not verified"}' for name,ok in header_results.items())
    add('Security','headers','Baseline security headers','pass' if all(header_results.values()) else 'review',evidence+'. Limited header baseline only; not a security or CSP effectiveness audit.','Review missing or nonmatching headers and test browser compatibility; alternative policies require manual review.')
    links=soup.find_all('a',href=True); contact=[a for a in links if re.search(r'contact|book|quote|schedule|call|tel:|mailto:',' '.join([a.get_text(' ',strip=True),a.get('href','')]),re.I)]
    add('Conversion','contact','Contact or booking path','pass' if contact else 'review',f'{len(contact)} apparent contact/booking links in initial HTML.','Add clear contact, phone or quote buttons and manually test that they work.','high')
    add('Conversion','forms','Inquiry journey','review',f'{len(soup.find_all("form"))} forms in initial HTML. No forms submitted.','Manually test form submission, confirmation, validation and actual lead delivery.','high')
    add('Performance','transfer','Initial HTML transfer','review',f'{len(page["body"]):,} bytes; {page["ms"]} ms server fetch. Not full page speed.','Run mobile Lighthouse and prioritize measured rendering bottlenecks.')
    return checks

def score(checks):
    # Pending checks remain in the denominator. Only documented N/A checks are excluded.
    def stats(items):
        p=sum(c['status']=='pass' for c in items); f=sum(c['status']=='fail' for c in items)
        na=sum(c['status']=='na' for c in items); n=len(items)-na; review=n-p-f
        def percent(x): return (100 if x==n else min(99, int(100*x/n+0.5))) if n else None
        return {'score':percent(p),'passed':p,'failed':f,'review':review,'na':na,'total':len(items),'applicable':n,'completion':percent(p+f),'completed_pass_rate':(100 if not f else min(99,int(100*p/(p+f)+0.5))) if p+f else None}
    result=stats(checks); result['overall']=result.pop('score')
    result['categories']={cat:stats([c for c in checks if c['category']==cat]) for cat in dict.fromkeys(c['category'] for c in checks)}
    return result

def discovery_queries(service,area,reach='local'):
    if reach=='worldwide':
        return [f'Which companies offer {service} online to customers worldwide?',f'What are recommended providers for {service} that work remotely?',f'Where can I find {service} available internationally?']
    if reach=='national':
        return [f'Which companies offer {service} nationwide in {area}?',f'What are recommended providers for {service} across {area}?',f'Where can I find {service} serving customers throughout {area}?']
    if reach=='regional':
        return [f'Who offers {service} across {area}?',f'What are recommended providers for {service} serving {area}?',f'Which companies provide {service} throughout {area}?']
    return [f'Who provides {service} in {area}?',f'What are recommended businesses for {service} in {area}?',f'Where can I find {service} near {area}?']

MAX_PAGES=3
SITE_CHECKS={'robots','sitemap','identity'}
# Public informational pages only; exclude known account, transaction and action paths.
UNSAFE_PATH=re.compile(r'(?:^|/)(?:admin|api|auth|login|log-in|logout|log-out|signin|sign-in|signup|sign-up|register|account|accounts|profile|cart|basket|checkout|payment|pay|order|orders|delete|remove|unsubscribe|confirm|reset|wp-admin|wp-login|private|dashboard|search|download|export|session|booking|book|reserve|reservation)(?:[/._-]|$)',re.I)
def origin(url):
    p=urlsplit(url); return (p.scheme,p.hostname,p.port or (443 if p.scheme=='https' else 80))
def informational(url,base):
    p=urlsplit(url); path=unquote(p.path or '/')
    return origin(url)==origin(base) and not p.query and not p.fragment and not UNSAFE_PATH.search(path) and not re.search(r'\.(?!html?$|aspx?$|php$)[a-z0-9]{1,8}$',path,re.I)
def is_html(page):
    typ=page['headers'].get('content-type','').lower()
    return page['status']==200 and ('html' in typ or (not typ and b'<html' in page['body'][:2000].lower()))
def candidate_pages(page,sitemap):
    soup=parse_html(page['body']); base=page['url']; found={}
    def add(raw,source):
        try:
            absolute=urljoin(base,raw); parsed=urlsplit(absolute)
            if parsed.query or not informational(absolute.split('#')[0],base): return
            url=normalize(absolute)
            if url.rstrip('/')==base.rstrip('/'): return
            found.setdefault(url,source)
        except (ScanError,ValueError): pass
    for a in soup.select('nav a[href], header a[href], main a[href], footer a[href]'):
        add(a['href'],'internal link')
    if sitemap and sitemap['status']==200:
        xml=BeautifulSoup(sitemap['body'],'html.parser')
        if xml.find('urlset'):
            for loc in xml.find_all('loc',limit=150): add(loc.get_text(strip=True),'sitemap')
    # Prefer service/about/contact/shop pages over incidental content.
    def rank(item):
        path=urlsplit(item[0]).path.lower()
        return (0 if re.search(r'service|about|contact|shop|product|pricing',path) else 1, len(path))
    return sorted(found.items(),key=rank)[:100]
def robot_policy(robots):
    if robots is None or robots['status']>=500 or robots['status'] in (401,403,429): return None
    if robots['status'] in (404,410): return lambda u:True
    if robots['status']!=200: return None
    # Select matching groups; longest matching path wins, with allow on ties.
    groups=[]; agents=[]; rules=[]; has_rules=False
    for line in robots['body'].decode('utf-8','replace').splitlines():
        key,sep,value=line.split('#',1)[0].partition(':'); key=key.strip().lower(); value=value.strip()
        if not sep: continue
        if key=='user-agent':
            if has_rules: groups.append((agents,rules)); agents=[]; rules=[]; has_rules=False
            if value: agents.append(value.lower())
        elif key in ('allow','disallow') and agents:
            has_rules=True
            if value.startswith('/'):
                # Decode both sides consistently. No query strings are crawled.
                pattern=unquote(value); anchor=pattern.endswith('$'); pattern=pattern[:-1] if anchor else pattern
                rx='^'+'.*'.join(re.escape(part) for part in pattern.split('*'))+('$' if anchor else '')
                rules.append((len(pattern.replace('*','')),key=='allow',re.compile(rx)))
    if agents: groups.append((agents,rules))
    agent='a1websitesuccessanalyzer'
    specific=[(max(len(a) for a in aa if a!='*' and a in agent),rr) for aa,rr in groups if any(a!='*' and a in agent for a in aa)]
    if specific:
        best=max(n for n,_ in specific); applicable=[r for n,rr in specific if n==best for r in rr]
    else: applicable=[r for aa,rr in groups if '*' in aa for r in rr]
    def allowed(url):
        path=unquote(urlsplit(url).path or '/'); matched=[(length,allow) for length,allow,rx in applicable if rx.search(path)]
        return max(matched)[1] if matched else True
    return allowed

ASSET_PATH = re.compile(r'\.(?:avif|gif|ico|jpe?g|png|svg|webp|pdf|docx?|xlsx?|pptx?|zip|csv)$', re.I)

def reference_checks(pages, responses, policy, professional, paused=False):
    """Check unique public destinations referenced by the scanned HTML."""
    base = pages[0]['url']
    targets = {}
    excluded = 0

    def allowed(url):
        parsed = urlsplit(url)
        return (
            policy is not None and origin(url) == origin(base)
            and not parsed.query and not parsed.fragment
            and not UNSAFE_PATH.search(unquote(parsed.path))
            and policy(url)
        )

    for page in pages:
        soup = parse_html(page['body'])
        base_tag = soup.find('base', href=True)
        page_base = page['url']
        if base_tag:
            try:
                page_base = urljoin(page_base, base_tag['href'])
            except ValueError:
                continue
        for element in soup.select('a[href], img[src]'):
            image = element.name == 'img'
            raw = element['src' if image else 'href'].strip()
            if not raw or raw.startswith('#'):
                continue
            try:
                absolute = urljoin(page_base, raw)
                parts = urlsplit(absolute)
                if parts.scheme not in ('http', 'https'):
                    continue
                if parts.query:
                    excluded += 1
                    continue
                url = normalize(absolute)
                asset = image or element.has_attr('download') or bool(ASSET_PATH.search(parts.path))
                if not allowed(url) or (not asset and not informational(url, base)):
                    excluded += 1
                    continue
            except (ValueError, ScanError):
                excluded += 1
                continue
            label = (element.get('alt', '') if image else element.get('aria-label') or element.get_text(' ', strip=True)).strip()[:100]
            references = targets.setdefault(url, {})
            if page['url'] not in references or label and not references[page['url']]:
                references[page['url']] = label

    checks = []
    requests_left = 40 if professional else 12
    deadline = time.monotonic() + (15 if professional else 6)
    responsive_ids = []
    tested = 0
    for target, sources in targets.items():
        response = responses.get(target)
        if response is None and not paused and requests_left and time.monotonic() < deadline:
            requests_left -= 1
            try:
                response = fetch(target, deadline=deadline, allow_url=allowed, headers_only=True)
            except ScanError:
                continue
        if response is None:
            continue
        code = response['status']
        if code in (429, 503):
            paused = True
        if code not in (404, 410) and not 200 <= code < 300:
            continue
        tested += 1
        check_id = 'reference:' + hashlib.sha256(target.encode()).hexdigest()[:24]
        if 200 <= code < 300:
            responsive_ids.append(check_id)
            continue
        references = '; '.join(
            f'{source} ({label})' if label else source for source, label in sources.items()
        )
        checks.append({
            'id': check_id,
            'category': 'Website troubleshooting', 'title': 'Broken link or missing resource',
            'status': 'fail', 'priority': 'high',
            'scope': 'site', 'page_url': target,
            'evidence': f'HTTP {code} for {target}. Referenced on {len(sources)} scanned page(s): {references}.',
            'fix': 'Update the link or file reference on the listed pages, restore the missing resource, or redirect to the intended replacement. Run the same scan again.',
        })

    unchecked = len(targets) - tested
    status = 'review' if unchecked or excluded or policy is None or not targets else 'pass'
    checks.append({
        'id': 'reference-coverage', 'category': 'Website troubleshooting',
        'title': 'Link and resource test coverage', 'status': status, 'priority': 'medium',
        'scope': 'site', 'page_url': base,
        'evidence': f'{tested} of {len(targets)} eligible destinations returned a usable result, including {len(checks)} confirmed missing. '
                    f'{unchecked} eligible destinations remain unverified. {excluded} references were outside the automated scope. '
                    'Scope: public same-origin URLs in sampled HTML. External links, query-string links, private and transactional paths, and browser-only links need manual review.',
        'fix': 'Check unverified customer links and media in a browser. Test the exact ad URL, then follow the phone, booking or inquiry path on mobile.',
    })
    return checks, responsive_ids


def scan(url,business,service,area,reach='local',max_pages=MAX_PAGES):
    max_pages=max(1,min(20,max_pages))
    professional=max_pages>MAX_PAGES
    page=fetch(url)
    if not is_html(page):
        if page["status"] in (401,403):
            raise ScanError(f'Website access denied (HTTP {page["status"]}). Open the address in your browser and confirm the public URL. The host may restrict automated scans; try an authorized public address or request a manual review. No audit score was calculated.')
        if page["status"] == 429:
            raise ScanError('The website is rate-limiting requests (HTTP 429). Try again later. No audit score was calculated.')
        raise ScanError(f'Expected a public HTML page; server returned HTTP {page["status"]}.')
    base=urljoin(page['url'],'/'); robots=sitemap=None
    deadline=time.monotonic()+12
    try: robots=fetch(urljoin(base,'robots.txt'),256000,deadline)
    except ScanError: pass
    target=urljoin(base,'sitemap.xml')
    if robots:
        m=re.search(rb'(?im)^\s*sitemap:\s*(\S+)',robots['body'])
        if m:
            candidate=m.group(1).decode('utf-8','replace')
            if urlsplit(candidate).hostname==urlsplit(base).hostname: target=candidate
    try: sitemap=fetch(target,512000,deadline)
    except ScanError: pass
    checks=[]; pages=[]; scanned_pages=[]; responses={page["url"]:page}
    def include(p,primary=False):
        cs=analyze(p,robots,sitemap)
        if not primary: cs=[c for c in cs if c['id'] not in SITE_CHECKS]
        for c in cs:
            c['check_id']=c['id']; c['page_url']=p['url']
            if c['id'] in SITE_CHECKS: c['scope']='site'
            else: c['scope']='page'
            if not primary: c['id']=hashlib.sha256(p['url'].encode()).hexdigest()[:16]+':'+c['id']
        scanned_pages.append(p)
        checks.extend(cs); pages.append({'url':p['url'],'status':'scanned','primary':primary,'summary':score(cs)})
    include(page,True)
    candidates=candidate_pages(page,sitemap); policy=robot_policy(robots); extra_deadline=time.monotonic()+(45 if professional else 12)
    def allowed(u): return informational(u,page['url']) and policy is not None and policy(u)
    attempted=0; seen={page['url'].rstrip('/')}; eligible=[(u,source) for u,source in candidates if allowed(u)]; skipped=len(candidates)-len(eligible)
    known={u.rstrip('/') for u,_ in candidates}|{page['url'].rstrip('/')}
    broken=[]; paused=False
    for candidate,source in eligible:
        if attempted>=max_pages-1 or time.monotonic()>=extra_deadline: break
        attempted+=1
        try:
            result=fetch(candidate,MAX_BYTES,extra_deadline,allow_url=allowed)
            responses[candidate]=result
            responses.setdefault(result["url"],result)
            if result["status"] in (429,503): paused=True
            if not is_html(result):
                if result['status'] in (404,410): broken.append({'url':candidate,'status':result['status'],'source':source})
                raise ScanError(f'No public HTML response (HTTP {result["status"]}).')
            if result['url'].rstrip('/') in seen: raise ScanError('Redirected to a page already scanned.')
            seen.add(result['url'].rstrip('/')); include(result)
            if professional:
                for next_url,_ in candidate_pages(result,None):
                    key=next_url.rstrip('/')
                    if key in known or len(known)>=300: continue
                    known.add(key)
                    if allowed(next_url): eligible.append((next_url,result['url']))
                    else: skipped+=1
        except ScanError as e:
            pages.append({'url':candidate,'status':'unavailable','primary':False,'reason':str(e)})
        if paused: break
    scanned=sum(p['status']=='scanned' for p in pages)
    coverage={'scanned':scanned,'attempted':1+attempted,'limit':max_pages,'discovered_candidates':len(known)-1 if professional else len(candidates),'skipped_by_policy':skipped,'selection':('Bounded recursive crawl of eligible same-origin links and sitemap; up to '+str(max_pages)+' pages. No login, checkout or form submissions.' if professional else 'Submitted page plus up to two eligible same-origin public pages from internal links or the sitemap. No login, checkout or form submissions.'),'site_total_known':False}
    if policy is None: coverage['additional_scan_note']='Additional pages were not requested because robots.txt permission could not be established.'
    elif not candidates: coverage['additional_scan_note']='No eligible linked or sitemap pages were found in the initial HTML.'
    diagnostics={}
    if professional:
        duplicates=[]
        for key in ('title','description'):
            groups={}
            for c in checks:
                if c['check_id']==key and c['status']=='pass': groups.setdefault(c['evidence'].strip().casefold(),[]).append(c['page_url'])
            duplicates.extend({'check':key,'urls':urls,'value':value} for value,urls in groups.items() if len(urls)>1)
        diagnostics={'broken_internal_pages':broken,'duplicate_metadata':duplicates,'eligible_not_attempted':max(0,len(eligible)-attempted),'note':'Supplemental diagnostics; only attempted public page links checked. Not a complete crawl or all-link test.'}
    if professional:
        for duplicate in duplicates:
            urls = sorted(duplicate['urls'])
            key = duplicate['check']
            checks.append({
                'id': 'duplicate:' + key + ':' + hashlib.sha256('\n'.join(urls).encode()).hexdigest()[:24],
                'category': 'Website troubleshooting', 'title': f'Duplicate page {key}',
                'status': 'fail', 'priority': 'medium', 'scope': 'site', 'page_url': page['url'],
                'evidence': f'The same {key} was found on {len(urls)} scanned pages: ' + '; '.join(urls),
                'fix': f'Give each distinct page a {key} describing its content, or review whether duplicate pages should be consolidated.',
            })
    references, responsive_ids = reference_checks(scanned_pages,responses,policy,professional,paused)
    checks.extend(references)
    for check in checks:
        check.setdefault('check_id', check['id'])
    diagnostics['responding_reference_ids'] = responsive_ids
    return dict(version=2,diagnostics=diagnostics,scoring_method="applicable-pass-v1",reach=reach,url=page['url'],business=business,service=service,area=area,created=datetime.now(timezone.utc).isoformat(),checks=checks,summary=score(checks),pages=pages,coverage=coverage,scope='Limited public-page sample, initial HTML only; site crawl files checked once. Not a full-site audit. Lighthouse can resolve the sampled page performance check; AI discovery remains separate. No form submission.',queries=discovery_queries(service,area,reach))

def lighthouse(url,key,strategy='mobile'):
    url=normalize(url); public_ips(urlsplit(url).hostname,443 if url.startswith('https:') else 80)
    params=[('url',url),('strategy',strategy),('category','performance'),('category','accessibility'),('category','seo'),('category','best-practices')]
    if key: params.append(('key',key))
    try:
        r=requests.get('https://www.googleapis.com/pagespeedonline/v5/runPagespeed',params=params,timeout=(5,95)); 
        if r.status_code==429:
            raise ScanError('Google PageSpeed quota or rate limit reached. '+('Try again later; the administrator should check the configured API project quota.' if key else 'Try again later or ask the administrator to configure a dedicated API key.'))
        if r.status_code in (401,403):
            raise ScanError('Google PageSpeed access denied. The administrator should check API enablement, key restrictions and quota. You can use the direct PageSpeed Insights link below.')
        r.raise_for_status(); data=r.json()['lighthouseResult']
        if data.get('runtimeError'): raise ValueError()
        scores={k:round(v['score']*100) if v.get('score') is not None else None for k,v in data['categories'].items()}
        selected={a['id'] for c in data['categories'].values() for a in c.get('auditRefs',[])}
        issues=[{'id':k,'title':a.get('title',k),'description':a.get('description','')[:700],'score':a.get('score')} for k,a in data['audits'].items() if k in selected and isinstance(a.get('score'),(int,float)) and a['score']<0.9 and a.get('scoreDisplayMode') not in ('manual','informative','notApplicable')][:40]
        metrics={k:data['audits'][k].get('displayValue') for k in ('first-contentful-paint','largest-contentful-paint','speed-index','total-blocking-time','cumulative-layout-shift') if k in data['audits'] and data['audits'][k].get('displayValue')}
        for issue in issues:
            items=data['audits'][issue['id']].get('details',{}).get('items',[])
            issue['elements']=[{k:str(n[k])[:250] for k in ('selector','snippet','nodeLabel') if n.get(k)} for item in items[:10] if isinstance(item,dict) and isinstance(n:=item.get('node'),dict)]
            if issue['id']=='errors-in-console':
                issue['details']=[{k:str(item[k])[:350] for k in ('source','description','url','line','column') if k in item} for item in items[:10] if isinstance(item,dict)]
        return {'strategy':strategy,'scores':scores,'issues':issues,'metrics':metrics,'metric_values':{k:data['audits'][k]['numericValue'] for k in ('largest-contentful-paint','total-blocking-time','cumulative-layout-shift') if k in data['audits'] and isinstance(data['audits'][k].get('numericValue'),(int,float))},'requested_url':url,'url':data.get('finalDisplayedUrl',url),'created':datetime.now(timezone.utc).isoformat()}
    except (requests.RequestException,ValueError,KeyError,TypeError): raise ScanError('PageSpeed could not complete this test. Try again later; verify API configuration and quota.')
