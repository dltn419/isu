"""Serverless entry point for the classroom. Docker still serves server:app.

A private object holds one room's SQLite database. Each request uses a new
private working directory. The version precondition on every save guards
concurrent orders even across different processes. Replay only on a definite
precondition rejection, never on an ambiguous network failure.
"""
import asyncio
import os
from pathlib import Path
import random
import secrets
import re
import tempfile
import threading
import time
import zlib
from collections import OrderedDict
from concurrent.futures import Future

import httpx
import logging
logging.getLogger('httpx').setLevel(logging.WARNING)
from starlette.requests import Request
from starlette.responses import JSONResponse

os.environ['HARU_DB']=':memory:'
os.environ['HARU_REQUEST_CLOCK']='1'
import server
import order_batch
from server import app

PUBLIC={'/api/health','/api/demo','/api/league-demo','/api/spectator','/api/docs','/api/docs/oauth2-redirect'}
LOGIN={'/api/admin/login','/api/join'}
CREATE={'/api/rooms','/api/solo'}
CLIENT=httpx.Client(trust_env=False,timeout=httpx.Timeout(12.0,connect=5.0),
                    limits=httpx.Limits(max_connections=48,max_keepalive_connections=20,keepalive_expiry=35.))
RECENT=OrderedDict()
BATCHES={}
# Use the private, uncached object's strong ETag as the optimistic write
# precondition. Older validators fall back to metadata after a failed CAS.
VALIDATOR='"{}"'
GROUPABLE={'/api/join','/api/orders','/api/day/complete','/api/rival'}
MUTEX=threading.Lock()
WRITERS=[threading.Lock() for _ in range(64)]


class SaveConflict(Exception):
    pass


class RoomChanged(Exception):
    # A follower already fetched this version. Use it as the next attempt's
    # input rather than issuing a redundant network call.
    pass


class StoreError(Exception):
    pass


def remember(code,payload,etag):
    with MUTEX:
        RECENT[code]=(payload,etag,time.monotonic())
        RECENT.move_to_end(code)
        while len(RECENT)>12:
            RECENT.popitem(last=False)


def credentials():
    key=os.getenv('BLOB_READ_WRITE_TOKEN','')
    store=key.removeprefix('vercel_blob_rw_').split('_',1)[0]
    if not key.startswith('vercel_blob_rw_') or not re.fullmatch('[A-Za-z0-9]+',store):
        raise StoreError('configuration')
    return store.lower(),{'Authorization':'Bearer '+key}


def object_key(code):
    return 'rooms/v1/'+code+'.bin'


def object_version(code):
    _,headers=credentials()
    headers['x-api-version']='13'
    result=CLIENT.get('https://vercel.com/api/blob',params={'url':object_key(code)},headers=headers)
    if result.status_code==404:
        return None
    if result.status_code!=200 or not result.json().get('etag'):
        raise StoreError('metadata',result.status_code)
    return result.json()['etag']


def fetch_room(code,brief=False,writing=False):
    global VALIDATOR
    store,headers=credentials()
    with MUTEX:
        cached=RECENT.get(code)
    # A CDN HTTP validator can differ from the storage API's write validator.
    # Obtain the authoritative precondition BEFORE reading the uncached body.
    # Writers always read the current version, including on a CAS retry.
    # Learn how this store represents a strong HTTP ETag. Every optimized
    # path still uses if-match. Ambiguous validators keep the full check.
    style=VALIDATOR
    version=object_version(code) if writing and not style else None
    if writing and not style and not version:
        return None,None
    if cached:
        if writing and cached[1]==version:
            return cached[:2]
        if brief and time.monotonic()-cached[2]<1.45:
            return cached[:2]
        if not writing:
            headers['If-None-Match']=cached[1]
    url=f'https://{store}.private.blob.vercel-storage.com/{object_key(code)}'
    result=CLIENT.get(url,params={'cache':'0'},headers=headers)
    if result.status_code==404:
        return None,None
    if result.status_code==304 and cached:
        remember(code,*cached[:2])
        return cached[:2]
    etag=result.headers.get('etag')
    if result.status_code!=200 or not etag:
        raise StoreError('get',result.status_code)
    if writing:
        strong=etag.removeprefix('W/').strip('"')
        if style:
            version=style.format(strong)
        elif strong==version.strip('"'):
            if version==strong:
                VALIDATOR='{}'
            elif version=='"'+strong+'"':
                VALIDATOR='"{}"'
        elif object_version(code)!=version:
            raise SaveConflict()
        etag=version
    remember(code,result.content,etag)
    return result.content,etag


def save_room(code,payload,etag):
    store,headers=credentials()
    headers.update({'x-api-version':'13','x-vercel-blob-access':'private',
                    'x-content-type':'application/octet-stream','x-add-random-suffix':'0',
                    'x-allow-overwrite':'1' if etag else '0','x-content-length':str(len(payload))})
    if etag:
        headers['x-if-match']=etag
    result=CLIENT.put('https://vercel.com/api/blob/',params={'pathname':object_key(code)},
                      headers=headers,content=payload)
    if result.status_code in (409,412):
        with MUTEX:
            RECENT.pop(code,None)
        raise SaveConflict()
    if result.status_code not in (200,201):
        raise StoreError('put',result.status_code)
    new_tag=result.json().get('etag')
    if new_tag:
        remember(code,payload,new_tag)
    else:
        with MUTEX:
            RECENT.pop(code,None)


def prepare(db,payload,authorization):
    if payload is None:
        server.init()
        return False
    db.write_bytes(zlib.decompress(payload))
    if not authorization:
        return False
    # Expired timers advance on the next authenticated poll. Concurrent polls
    # must successfully store their change before reporting a new day.
    token=authorization.removeprefix('Bearer ').strip()
    with server.conn() as c:
        due=c.execute("""SELECT 1 FROM sessions s JOIN room_progression p ON s.room_id=p.room_id
            JOIN rooms r ON r.id=s.room_id WHERE s.token_hash=? AND p.timer_enabled=1
            AND p.deadline<=? AND r.phase='trading'""",(server.digest(token),time.time())).fetchone()
    if due:
        server.tick_progression()
    return bool(due)


def pack(db,expected):
    with server.conn() as c:
        code=c.execute('SELECT code FROM rooms').fetchone()[0]
        if expected and code!=expected:
            raise StoreError('routing')
        c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    return code,zlib.compress(db.read_bytes(),3)


def error(message,status=503):
    return JSONResponse({'detail':message},status_code=status,headers={'Cache-Control':'no-store'})


class RoomStorage:
    def __init__(self,app):
        self.app=app

    async def __call__(self,scope,receive,send):
        path=scope.get('path','').rstrip('/')
        if scope['type']!='http' or not path.startswith('/api/') or path in PUBLIC:
            return await self.app(scope,receive,send)
        request=Request(scope,receive)
        body=await request.body()
        auth=request.headers.get('authorization','')
        creating=path in CREATE and request.method=='POST'
        code=None
        if not creating:
            if path in LOGIN:
                try:
                    code=str((await request.json())['code']).strip().upper()
                except (ValueError,TypeError,KeyError):
                    return await error('방 코드를 확인하세요.',400)(scope,receive,send)
            else:
                code=auth.removeprefix('Bearer ').strip().split('.',1)[0]
            if not re.fullmatch('[A-F0-9]{6}',code) and not (path not in LOGIN and re.fullmatch('S[A-F0-9]{24}',code)):
                return await error('방 코드를 확인하세요.' if path in LOGIN else '로그인이 필요합니다.',
                                   400 if path in LOGIN else 401)(scope,receive,send)
        # Requests already waiting in this process can share one conditional
        # save. Each request still authenticates and executes independently.
        started=time.monotonic()
        groupable=path in GROUPABLE and request.method=='POST' and not code.startswith('S')
        key=(code,path)
        ticket=Future()
        scope['haru_request_id']=secrets.token_hex(16)
        item=(scope,body,auth,ticket)
        with MUTEX:
            leader=not groupable or key not in BATCHES
            if leader:
                group=[item]
                if groupable:
                    BATCHES[key]=group
            else:
                BATCHES[key].append(item)
        if leader:
            # A late order may still join earlier requests through the shared
            # mailbox. Don't trap it behind another worker's network round trip.
            serial=code and path!='/api/orders' and request.method in {'POST','PATCH'}
            lock=WRITERS[hash(code)%len(WRITERS)] if serial else None
            acquired=False
            try:
                if groupable:
                    await asyncio.sleep(.037 if path=='/api/orders' else .085)
                if lock:
                    while not lock.acquire(blocking=False):
                        await asyncio.sleep(.015)
                    acquired=True
                with MUTEX:
                    if BATCHES.get(key) is group:
                        BATCHES.pop(key)
                results=await self.execute(group,code,path)
                for (_,_,_,pending),outcome in zip(group,results,strict=True):
                    pending.set_result(outcome)
            except BaseException:
                with MUTEX:
                    if BATCHES.get(key) is group:
                        BATCHES.pop(key)
                for _,_,_,pending in group:
                    if not pending.done():
                        pending.set_result(error('처리 결과를 새로고침해서 확인해 주세요.'))
                raise
            finally:
                if acquired:
                    lock.release()
        result=await asyncio.shield(asyncio.wrap_future(ticket))
        if isinstance(result,JSONResponse):
            return await result(scope,receive,send)
        elapsed=(time.monotonic()-started)*1000
        for message in result:
            if message['type']=='http.response.start':
                message['headers'].append((b'server-timing',f'room;dur={elapsed:.1f}'.encode()))
            await send(message)

    async def execute(self,group,code,path):
        global VALIDATOR
        current=None
        for attempt in range(14):
            try:
                return await self.run(group,code,path,attempt,current)
            except RoomChanged as e:
                current=e.args
            except SaveConflict:
                current=None
                if attempt==3:
                    VALIDATOR=None
                await asyncio.sleep(random.uniform(.005,.025) if path=='/api/orders'
                                    else random.uniform(.025,min(.85,.09*(attempt+1))))
            except (httpx.HTTPError,StoreError) as e:
                print('Room storage',e.args if isinstance(e,StoreError) else type(e).__name__,flush=True)
                return [error('저장소 연결에 실패했어요. 새로고침해서 거래 내역을 확인하세요.')] * len(group)
        return [error('다른 주문을 처리 중이에요. 다시 시도하세요.',409)] * len(group)

    async def invoke(self,scope,body):
        messages=[]
        sent=False
        async def receive():
            nonlocal sent
            if sent:
                return {'type':'http.disconnect'}
            sent=True
            return {'type':'http.request','body':body,'more_body':False}
        async def collect(message):
            if message['type']=='http.response.start':
                message['headers']=list(message['headers'])+[(b'cache-control',b'no-store')]
            messages.append(message)
        await self.app(scope,receive,collect)
        return messages

    async def run(self,group,code,path,attempt,current=None):
        payload,etag=None,None
        started=time.monotonic()
        writing=group[0][0]['method'] in {'POST','PATCH'}
        trading=path=='/api/orders' and writing
        if code:
            payload,etag=current or await asyncio.to_thread(fetch_room,code,path=='/api/progression' and not attempt,
                                                   writing or attempt>0)
            if payload is None:
                return [error('게임방을 찾을 수 없습니다.' if path in LOGIN else '로그인이 필요합니다.',
                             404 if path in LOGIN else 401)] * len(group)
        fetched=time.monotonic()
        with tempfile.TemporaryDirectory(prefix='haru-') as folder:
            db=Path(folder)/'game.db'
            marker=server._preview_db.set(db)
            try:
                auth=group[0][2] if path not in LOGIN else ''
                advanced=await asyncio.to_thread(prepare,db,payload,auth)
                if advanced and not writing and not attempt:
                    raise SaveConflict()
                results=[]
                batch={'orders':[]}
                for scope,body,_,_ in group:
                    batch['request_id']=scope['haru_request_id']
                    context=server._order_batch.set(batch if trading else None)
                    try:
                        results.append(await self.invoke(scope,body))
                    finally:
                        server._order_batch.reset(context)
                validated=time.monotonic()
                merged=0
                if trading and not advanced and batch['orders'] and not code.startswith('S'):
                    peers,following=await order_batch.gather(code,etag,batch['orders'],attempt)
                    if following:
                        # Read the durable object directly. Never infer a fill
                        # from a cache notification, timeout or other process.
                        deadline=time.monotonic()+2.25
                        await asyncio.sleep(.88)
                        while True:
                            # Use the same strong write validator for both reads.
                            # A weak HTTP response tag can have a W/ prefix.
                            new_payload,new_etag=await asyncio.to_thread(fetch_room,code,False,True)
                            if new_etag!=etag:
                                raise RoomChanged(new_payload,new_etag)
                            if time.monotonic()>=deadline:
                                break
                            await asyncio.sleep(.095)
                    if peers:
                        merged=await asyncio.to_thread(order_batch.apply,peers)
                saving=time.monotonic()
                # When another worker already stored all our order IDs, the
                # current snapshot contains our receipts. No second PUT.
                changed=bool(batch['orders']) if trading else writing and any(r[0]['status']<300 for r in results)
                if advanced or changed:
                    if trading and merged+len(batch['orders'])>1:
                        await asyncio.to_thread(order_batch.align_ranks,results)
                    saved_code,data=await asyncio.to_thread(pack,db,code)
                    await asyncio.to_thread(save_room,saved_code,data,etag)
                if trading:
                    metrics=(f'fetch;dur={(fetched-started)*1000:.1f}, game;dur={(validated-fetched)*1000:.1f}, '
                             f'gather;dur={(saving-validated)*1000:.1f}, save;dur={(time.monotonic()-saving)*1000:.1f}, '
                             f'tries;desc="{attempt+1}", batch;desc="{len(batch["orders"])+merged}"')
                    for messages in results:
                        messages[0]['headers'].append((b'server-timing',metrics.encode()))
                return results
            finally:
                server._preview_db.reset(marker)


app.add_middleware(RoomStorage)
