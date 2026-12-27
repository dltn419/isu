"""Exercise independent ASGI writers using just their shared CAS and transient cache."""
import asyncio, hashlib, json, os, secrets, sys, threading, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
import order_batch


class Cache:
    def __init__(self):
        self.entries={}
        self.offline=False

    async def set(self, key, data, options):
        if self.offline:
            raise TimeoutError
        self.entries[key]=data

    async def get(self, key):
        return self.entries.get(key)


class SeparateProcesses:
    def __len__(self):return 1
    def __getitem__(self,_):return threading.Lock()


def run():
    os.environ['BLOB_READ_WRITE_TOKEN']=secrets.token_hex(16)
    assert order_batch._prefix('AABBCC','W/"abc"') == order_batch._prefix('AABBCC','abc')
    cache=order_batch.CACHE=Cache()
    app.GROUPABLE=set()
    app.WRITERS=SeparateProcesses()
    store={}
    lock=threading.Lock()
    saves=[]
    def fetch(code,brief,writing):
        with lock:
            return store.get(code,(None,None))
    def save(code,data,etag):
        with lock:
            if etag!=store.get(code,(None,None))[1]:
                raise app.SaveConflict()
            store[code]=(data,hashlib.sha256(data).hexdigest())
            saves.append(code)
    app.fetch_room,app.save_room=fetch,save

    def call(endpoint,body=None,token=None,expected=200):
        with TestClient(app.app) as client:
            url='/api/'+endpoint
            h={'Authorization':'Bearer '+token} if token else {}
            request=client.get(url,headers=h) if body is None else client.post(url,headers=h,json=body)
            assert request.status_code==expected, (endpoint,request.status_code,request.text[:100])
            return request.json()

    room=call('rooms',dict(name='batch QA',password='password',mode='league'))
    users=[call('join',dict(code=room['code'],pin='1111',name=f'P{i}'))['token'] for i in range(6)]
    keys=[secrets.token_hex(16) for i in users]
    def order(i,qty=1):
        body=dict(asset='HBEL',side='buy',qty=qty,reason=f'개별 판단 {i}',client_order_id=keys[i],
                  expected_price=10000,expected_day=1,include_updates=True)
        return call('orders', body, users[i], 200 if qty==1 else 409)
    def simultaneous():
        gate=threading.Barrier(6)
        def submit(i):
            gate.wait()
            return order(i)
        with ThreadPoolExecutor(6) as pool:
            return list(pool.map(submit,range(6)))
    saves.clear()
    first=simultaneous()
    assert len({r['order_id'] for r in first})==6
    assert len(saves)<=2, len(saves)
    print('Six servers, successful snapshot writes:',len(saves),flush=True)
    for i,result in enumerate(first):
        assert result['updates']['player']['cash']==89998
        assert result['updates']['ranking']['rank']==1
        assert result['updates']['player']['name']==f'P{i}'
        assert result['updates']['notes'][0]['thesis']==f'개별 판단 {i}'
        assert result['updates']['orders'][0]['id']==result['order_id']
        assert users[i] not in json.dumps(cache.entries)
    saves.clear()
    replay=simultaneous()
    assert not saves
    assert [r['order_id'] for r in first]==[r['order_id'] for r in replay]
    order(0,2)
    assert not saves
    assert len(call('state',token=room['token'])['all_orders'])==6
    prefix='test'
    asyncio.run(order_batch._post(prefix+'1',{'qty':1}))
    cache.entries[prefix+'1'][0]['order']['qty']=100
    assert asyncio.run(order_batch._get(prefix,1)) is None
    cache.offline=True
    keys[:]=[secrets.token_hex(16) for i in users]
    assert len({r['order_id'] for r in simultaneous()})==6
    assert len(call('state',token=room['token'])['all_orders'])==12
    assert all(call('state', token=t)['player']['cash']==79996 for t in users)
    print('Cache failure / tamper, account isolation and retry receipts OK')

if __name__=='__main__':
    run()
