import os,time,secrets,threading
from typing import Literal
from collections import deque
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from fastapi.security import HTTPBasic,HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from scanner import scan,lighthouse,ScanError,discovery_queries
from integrations import send_estimate,discovery,email_ready,ai_ready

ROOT=Path(__file__).parent; app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
security=HTTPBasic(auto_error=False); lock=threading.Lock(); running=threading.BoundedSemaphore(2); calls=deque()

def guard():
    with lock:
        now=time.monotonic()
        while calls and calls[0]<now-60: calls.popleft()
        if len(calls)>=12 or not running.acquire(False): raise HTTPException(429,'Scanner busy. Please try again in a minute.')
        calls.append(now)

def private(credentials:HTTPBasicCredentials|None=Depends(security)):
    password=os.getenv('REPAIR_PASSWORD',''); user=os.getenv('REPAIR_USERNAME','admin')
    if not password or len(password)<16: raise HTTPException(503,'Repair Center is disabled until an administrator sets a password of at least 16 characters.')
    if not credentials or not secrets.compare_digest(credentials.username.encode(),user.encode()) or not secrets.compare_digest(credentials.password.encode(),password.encode()): raise HTTPException(401,'Sign in required',headers={'WWW-Authenticate':'Basic realm="A1 Repair Center"'})

@app.middleware('http')
async def headers(request:Request,call_next):
    if request.url.path.startswith('/api/') and request.method=='POST':
        max_body=524288 if request.url.path=='/api/estimate' else 8192
        try:
            if int(request.headers.get('content-length','0'))>max_body: return JSONResponse({'detail':'Request too large'},status_code=413)
        except ValueError: return JSONResponse({'detail':'Invalid request'},status_code=400)
        if len(await request.body())>max_body: return JSONResponse({'detail':'Request too large'},status_code=413)
    response=await call_next(request)
    response.headers.update({'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' https://a1advertisingdesigns.com; connect-src 'self'; manifest-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",'Cache-Control':'no-store'})
    return response

class ScanRequest(BaseModel):
    url:str=Field(min_length=4,max_length=1800)
    business:str=Field(min_length=1,max_length=120)
    service:str=Field(min_length=1,max_length=120)
    area:str=Field(default='',max_length=120)
    reach:Literal['local','regional','national','worldwide']='local'
class DiscoveryRequest(ScanRequest):
    query:str|None=Field(default=None,max_length=500)
    query_index:int|None=Field(default=None,ge=0,le=2)
class EstimateRequest(BaseModel):
    name:str=Field(min_length=1,max_length=120)
    email:str=Field(min_length=3,max_length=254)
    phone:str=Field(default='',max_length=50)
    message:str=Field(default='',max_length=2000)
    report:dict
    request_id:str=Field(pattern=r'^[a-zA-Z0-9-]{16,80}$')
    website_confirm:str=Field(default='',max_length=200)
    consent:bool

def market(req):
    area=req.area.strip()
    if req.reach=='worldwide': return 'Worldwide'
    if not area: raise HTTPException(422,'Enter your service area or country.')
    return area
class SpeedRequest(BaseModel): url:str=Field(min_length=4,max_length=1800)
class QuickScanRequest(SpeedRequest):
    business:str=Field(default='',max_length=120)
    area:str=Field(default='',max_length=120)

def branded_page(path,stem):
    content=path.read_text(encoding='utf-8')
    links=f'<link rel="icon" href="/static/{stem}.ico"><link rel="apple-touch-icon" href="/static/{stem}-192.png"><link rel="manifest" href="/static/{stem}.webmanifest">'
    return HTMLResponse(content.replace('</head>',links+'</head>',1))

@app.get('/')
def home(): return branded_page(ROOT/'static'/'index.html','mk1-analyzer')
@app.get('/repair')
def repair(_=Depends(private)): return branded_page(ROOT/'repair.html','mk1-repair')
@app.get('/health')
def health(): return {'ok':True,'release':'1.6.1'}
@app.get('/api/config')
def config(): return {'pagespeed':True,'pagespeed_key_configured':bool(os.getenv('PAGESPEED_API_KEY')),'estimate':email_ready(),'ai_search':ai_ready()}
@app.post('/api/scan')
def run_scan(req:ScanRequest):
    guard()
    try: return scan(req.url,req.business,req.service,market(req),req.reach)
    except ScanError as e: raise HTTPException(422,str(e))
    finally: running.release()
@app.post('/api/quick-scan')
def run_quick_scan(req: QuickScanRequest):
    target = req.url.strip()
    try:
        hostname = urlsplit(target if '://' in target else 'https://' + target).hostname
    except ValueError:
        hostname = None
    if not hostname:
        raise HTTPException(422, 'Enter a valid website address.')
    guard()
    try:
        area = req.area.strip()
        return scan(target, req.business.strip() or hostname, 'website services', area, 'local' if area else 'worldwide')
    except ScanError as e:
        raise HTTPException(422, str(e))
    finally:
        running.release()

@app.post('/api/lighthouse')
def run_speed(req:SpeedRequest):
    guard()
    try: return lighthouse(req.url,os.getenv('PAGESPEED_API_KEY'))
    except ScanError as e: raise HTTPException(422,str(e))
    finally: running.release()

@app.post('/api/discovery')
def run_discovery(req:DiscoveryRequest):
    area=market(req)
    query=req.query.strip() if req.query is not None else (discovery_queries(req.service,area,req.reach)[req.query_index] if req.query_index is not None else '')
    if not query: raise HTTPException(422,'Type or dictate a search question first.')
    guard()
    try: return discovery(req.url,req.business,query)
    except ScanError as e: raise HTTPException(422,str(e))
    finally: running.release()
@app.post('/api/estimate')
def estimate(req:EstimateRequest):
    if req.website_confirm or not req.consent: raise HTTPException(422,'Please confirm you want to send the report to A1.')
    guard()
    try: return send_estimate(req.name,req.email,req.phone,req.message,req.report,req.request_id)
    except ScanError as e: raise HTTPException(422,str(e))
    finally: running.release()

class ProfessionalScanRequest(ScanRequest):
    max_pages:int=Field(default=12,ge=4,le=20)
class ProfessionalSpeedRequest(SpeedRequest):
    strategy:Literal['mobile','desktop']='mobile'
@app.post('/api/pro/scan')
def pro_scan(req:ProfessionalScanRequest,_=Depends(private)):
    guard()
    try: return scan(req.url,req.business,req.service,market(req),req.reach,req.max_pages)
    except ScanError as e: raise HTTPException(422,str(e))
    finally: running.release()
@app.post('/api/pro/lighthouse')
def pro_speed(req:ProfessionalSpeedRequest,_=Depends(private)):
    guard()
    try: return lighthouse(req.url,os.getenv('PAGESPEED_API_KEY'),req.strategy)
    except ScanError as e: raise HTTPException(422,str(e))
    finally: running.release()
