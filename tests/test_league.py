"""Exercise the full HTTP order path alongside independent replay books."""
from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
import league_market
import league_traders as traders


def auth(user):
    return {'Authorization':'Bearer '+user['token']}


def request(client,url,header,**data):
    result=client.post('/api/'+url,headers=header,json=data)
    assert result.status_code==200,result.text
    return result.json()


@pytest.fixture
def game(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'DB',tmp_path/'league.db')
    server.init()
    return TestClient(server.app)


def start(c,mode='league',n=5):
    r=request(c,'rooms',{},name='연구실',password='test_only',mode=mode)
    return auth(r),[auth(request(c,'join',{},name=f'익명{p}',pin='5555',code=r['code'])) for p in range(n)]


def state(c,h):
    return c.get('/api/state',headers=h).json()


@pytest.mark.parametrize('mood',['positive','neutral','negative'])
def test_live_replay_equivalence(game,mood):
    c=game
    policies=['haru','child','sales','flash','moa','headline','matched','blind','simple','focus','volume','chase','MKT','LEV2']
    teacher,students=start(c,mode='open',n=len(policies))
    request(c,'admin/mood',teacher,mood=mood)
    with server.conn() as db:
        seed=db.execute('SELECT seed FROM rooms').fetchone()[0]
    market=None
    books={k:traders.account(100000) for k in policies}
    stocks=[a['id'] for a in server.ASSETS if a['type']=='stock']
    for day in range(1,25):
        market=league_market.tick(market,server.ASSETS,seed,day,'neutral' if day==1 else mood)
        x=state(c,students[0])
        assert x['room']['day']==day
        assert 'seed' not in x['room'] and 'books' not in x['league']
        assert x['league']['closed']==(day-1 if day<24 else 24)
        assert [(h['asset'],h['profit']) for h in market['clues']]==[(h['asset'],h['profit']) for h in x['league']['clues']]
        for a in x['assets']:
            assert a['price']==market['prices'][a['id']]['price']
        if day%6==5:
            assert 'win' not in x['league']['story']
        if day%6==0:
            assert len(x['league']['chapters'])==day//6
            assert x['league']['story']['win']==market['story']['win']
            assert len(x['reports'])==20*(1+day//6)
        for p,h in zip(policies,students):
            b=traders.close(books[p],p,traders.observations(market),stocks,server.trading_fee,100000)
            if day==24:
                result=state(c,h)
                assert result['room']['phase']=='finished' and result['holdings']==[]
                assert result['player']['cash']==b['cash']==b['net']
                assert result['player']['fees_paid']==b['fees']
                if p in traders.BOT_NAMES:
                    bot=next(bot for bot in result['league']['bots'] if bot['id']==p)
                    assert bot['net']==b['cash'] and bot['history']==b['history']
                continue
            if day==1 and p=='moa':
                request(c,'deposits',h,principal=20000,term=24)
            for aid,amount in b['trades']:
                request(c,'orders',h,asset=aid,qty=abs(amount),side='buy' if amount>0 else 'sell',reason='비교 시험')
        if day<24:
            request(c,'admin/advance',teacher,expected_day=day,expected_phase='trading')
        if day==10:
            server.init()  # Re-open after a simulated service restart.
    assert c.post('/api/orders',headers=students[0],json={'asset':'HBEL','qty':1,'side':'buy','reason':'끝남'}).status_code==400


def test_privacy_modes_and_replay(game):
    c=game
    t,players=start(c)
    student=players[0]
    x=state(c,student)
    assert not any(a['id'] in {'LEV2','INV2'} for a in x['assets'])
    order=dict(asset='LEV2',qty=1,side='buy',reason='개인 판단')
    assert c.post('/api/orders',headers=student,json=order).status_code==400
    _,advanced=start(c,'open',1)
    request(c,'orders',advanced[0],**order)
    request(c,'orders',student,**dict(order,asset=x['league']['story']['focus']))
    request(c,'rival',student,rival='flash',quarter=1)
    assert state(c,student)['league']['rival']=='flash'
    other=state(c,players[1])
    assert other['league']['rival'] is None
    assert other['league']['votes'] is None and not other['market_activity']['items']
    assert '개인 판단' not in str(other) and '익명0' not in str(other)
    request(c,'admin/close',t)
    assert state(c,players[1])['league']['votes']==dict(buy=1,sell=0,hold=0,wait=0,absent=4)
    request(c,'admin/next',t)
    assert state(c,players[1])['league']['closed']==1
    request(c,'admin/reset',t,confirmation='초기화',expected_day=2,expected_generation=0)
    x=state(c,student)
    assert x['room']['mode']=='league' and x['league']['closed']==0 and not x['orders']
    assert state(c,advanced[0])['orders'][0]['asset']=='LEV2'
    assert c.get('/api/league-demo').json()['room']['day']==5
    with server.conn() as db:
        assert db.execute('SELECT count(*) FROM rooms').fetchone()[0]==2
