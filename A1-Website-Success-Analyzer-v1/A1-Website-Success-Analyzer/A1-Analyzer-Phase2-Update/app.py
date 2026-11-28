import os,time,secrets,threading
from collections import deque
from pathlib import Path
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBasic,HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from scanner import scan,lighthouse,ScanError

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
        try:
            if int(request.headers.get('content-length','0'))>8192: return JSONResponse({'detail':'Request too large'},status_code=413)
        except ValueError: return JSONResponse({'detail':'Invalid request'},status_code=400)
        if len(await request.body())>8192: return JSONResponse({'detail':'Request too large'},status_code=413)
    response=await call_next(request)
    response.headers.update({'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' https://a1advertisingdesigns.com; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",'Cache-Control':'no-store'})
    return response

class ScanRequest(BaseModel):
    url:str=Field(min_length=4,max_length=1800)
    business:str=Field(min_length=1,max_length=120)
    service:str=Field(min_length=1,max_length=120)
    area:str=Field(min_length=1,max_length=120)
class SpeedRequest(BaseModel): url:str=Field(min_length=4,max_length=1800)
@app.get('/')
def home(): return FileResponse(ROOT/'static'/'index.html')
@app.get('/repair')
def repair(_=Depends(private)): return FileResponse(ROOT/'repair.html')
@app.get('/health')
def health(): return {'ok':True}
@app.get('/api/config')
def config(): return {'pagespeed':True,'pagespeed_key_configured':bool(os.getenv('PAGESPEED_API_KEY'))}
@app.post('/api/scan')
def run_scan(req:ScanRequest):
    guard()
    try: return scan(req.url,req.business,req.service,req.area)
    except ScanError as e: raise HTTPException(422,str(e))
    finally: running.release()
@app.post('/api/lighthouse')
def run_speed(req:SpeedRequest):
    guard()
    try: return lighthouse(req.url,os.getenv('PAGESPEED_API_KEY'))
    except ScanError as e: raise HTTPException(422,str(e))
    finally: running.release()
