import os,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from concurrent.futures import ThreadPoolExecutor
import threading,hashlib
from fastapi.testclient import TestClient

def go():
    os.environ['PUBLIC_BASE_URL']='https://example.test'
    import app
    store={}
    lock=threading.Lock()
    conflicts=[0]
    def fetch(code,brief,writing):
        with lock:
            return store.get(code,(None,None))
    def save(code,data,etag):
        with lock:
            if etag and conflicts[0]<2:
                conflicts[0]+=1
                raise app.SaveConflict()
            if etag!=store.get(code,(None,None))[1]:
                raise app.SaveConflict()
            store[code]=(data,hashlib.sha256(data).hexdigest())
    app.fetch_room,app.save_room=fetch,save
    def call(path,h={},body=None,code=200):
        with TestClient(app.app) as c:
            r=c.post('/api/'+path,headers=h,json=body) if body is not None else c.get('/api/'+path,headers=h)
        assert r.status_code==code,(path,r.status_code,r.text[:230])
        return r.json()
    def auth(user):
        return {'Authorization':'Bearer '+user['token']}
    def create():
        return call('rooms',body=dict(name='QA isolated',password='qa_password',mode='league'))
    room=create()
    other=create()
    teacher=auth(room)
    print('generated',flush=True)
    def join(i):
        return auth(call('join',body=dict(name='student'+str(i),code=room['code'],pin='3344')))
    with ThreadPoolExecutor(12) as pool:
        players=list(pool.map(join,range(12)))
        assert conflicts[0]==2
        print('joined after concurrent-save retries',flush=True)
        assert call('state',auth(other))['players_count']==0
        assert call('state',teacher)['players_count']==12
        assert len({call('state',h)['player']['id'] for h in players})==12
        assert call('share',teacher)['url'].endswith(room['code'])
        assert call('progression',teacher)['day']==1
        def fill(h):
            return call('orders',h,dict(asset='HBEL',qty=1,side='buy',reason='거래 확인'))
        assert len({r['order_id'] for r in pool.map(fill,players)})==12
        assert len(call('state',teacher)['all_orders'])==12
        print('12 concurrent fills',flush=True)
        call('admin/progression',teacher,dict(expected_day=1,expected_phase='trading',auto_ready=True))
        list(pool.map(lambda p:call('day/complete',{**p,'X-Haru-Expected-Day':'1'},{}),players))
        assert call('progression',teacher)['day']==2
        print('auto advance',flush=True)
        call('admin/progression',teacher,dict(expected_day=2,expected_phase='trading',timer_action='start',minutes=1))
        app.server.progression.time.time=(lambda old: lambda:old()+61)(time.time)
        list(pool.map(lambda p:call('progression',p),players))
        assert call('progression',teacher)['day']==3
        print('timer OK',flush=True)
        for day in range(3,24):
            call('admin/advance',teacher,dict(expected_day=day,expected_phase='trading'))
        s=call('state',players[0])
        assert s['room']['phase']=='finished' and not s['holdings']
        assert call('state',auth(other))['room']['day']==1
        print('24 days, liquidation, privacy OK',flush=True)
        assert call('league-demo')['room']['day']==5
        print('snapshot bytes',len(store[room['code']][0]))

    solo=call('solo',body={})
    single=auth(solo)
    assert solo['state']['room']['mode']=='solo' and solo['state']['ranking']['total']==4
    h={**single,'X-Haru-Expected-Day':'1','X-Haru-Game-Generation':'0'}
    assert call('state',single)['room']['day']==1
    call('join',body=dict(name='outsider',code=solo['state']['room']['code'],pin='3344'),code=400)
    fill(h)
    second_day=call('solo/next',h,{})
    assert second_day['room']['day']==2 and second_day['holdings'][0]['qty']==1
    call('solo/next',h,{},409)
    assert call('state',single)['room']['day']==2 and call('state',auth(other))['room']['day']==1
    print('solo create, order, advance, stale retry, isolation OK',flush=True)

if __name__=='__main__':go()
