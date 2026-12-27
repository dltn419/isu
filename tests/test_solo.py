"""The private league shares market rules, but never classroom control."""
from test_league import auth, game, request, start, state
import server


def at(h,day):
    return {**h,'X-Haru-Expected-Day':str(day),'X-Haru-Game-Generation':'0'}


def test_isolation_and_control(game):
    c=game
    teacher,students=start(c,n=1)
    first=request(c,'solo',{})
    player=auth(first)
    second=auth(request(c,'solo',{}))
    x=first['state']
    assert x['room']['mode']=='solo' and x['role']=='player'
    assert x['room']['start_cash']==x['player']['cash']==100000
    assert x['ranking']['total']==4 and x['ranking']['rank']==1 and x['ranking']['tied']
    assert x['players_count']==1 and 'seed' not in x['room']
    assert {b['id'] for b in x['league']['bots']}=={'haru','moa','flash'}
    assert not any(g['id']=='observer' for g in x['guides'])
    assert not any(a['id']=='LEV2' for a in x['assets'])
    code=x['room']['code']
    assert c.post('/api/join',json=dict(code=code,name='나',pin='1111')).status_code==404
    assert c.post('/api/admin/login',json=dict(code=code,password='1111')).status_code==401
    for h in (teacher,students[0]):
        assert c.post('/api/solo/next',headers=at(h,1)).status_code==403
    assert c.post('/api/day/complete',headers=at(player,1)).status_code==400
    assert c.post('/api/solo/next',headers=player).status_code==422
    assert c.post('/api/solo/next',headers={**at(player,1),'X-Haru-Game-Generation':'1'}).status_code==409
    assert request(c,'solo/next',at(player,1))['room']['day']==2
    assert c.post('/api/solo/next',headers=at(player,1)).status_code==409
    assert state(c,player)['room']['day']==2
    assert state(c,second)['room']['day']==state(c,teacher)['room']['day']==1
    assert state(c,second)['room']['code']!=code
    assert state(c,teacher)['players_count']==1


def test_solo_investing_and_settlement(game):
    c=game
    h=auth(request(c,'solo',{}))
    order=dict(side='buy',qty=1,reason='실적 비교',include_updates=True,client_order_id='solo_test_order')
    assert c.post('/api/orders',headers=at(h,1),json=dict(**order,asset='LEV2')).status_code==400
    result=request(c,'orders',at(h,1),asset='HBEL',**order)
    assert request(c,'orders',at(h,1),asset='HBEL',**order)['order_id']==result['order_id']
    assert result['updates']['ranking']['total']==4
    assert result['updates']['ranking']==state(c,h)['ranking']
    request(c,'rival',at(h,1),quarter=1,rival='moa')
    for day in range(1,24):
        s=request(c,'solo/next',at(h,day))
        assert s['room']['day']==day+1
        assert s['ranking']['rank']==1+sum(b['net']>s['player']['net'] for b in s['league']['bots'])
        if day==1:
            server.init()
            saved=state(c,h)
            assert saved['league']['rival']=='moa' and saved['holdings'][0]['qty']==1
            assert len(saved['orders'])==1 and saved['room']['day']==2
    assert s['room']['phase']=='finished' and s['finale']['settled']
    assert s['holdings']==[] and s['player']['cash']==s['player']['net']==s['values'][-1]['net']
    assert s['player']['fees_paid']>result['fee']
    assert len(s['league']['chapters'])==4
    for chapter in s['league']['chapters']:
        assert chapter['total']==4
        assert chapter['rank']==1+sum(rate>chapter['gain'] for rate in chapter['rates'].values())
    standings=s['finale']['standings']
    assert len(standings)==4
    assert [p['net'] for p in standings]==sorted([s['player']['net']]+[b['history'][23] for b in s['league']['bots']],reverse=True)
    assert next(p for p in standings if p['player_id']==s['player']['id'])['rank']==s['ranking']['rank']
    assert c.post('/api/solo/next',headers=at(h,24)).status_code==409
    assert state(c,h)['finale']['standings']==standings
