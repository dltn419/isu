"""Public-policy competitors and replay accounting. No hidden market state."""
from bond_income import rounded
import random

BOT_NAMES={'haru':'하루','moa':'모아','flash':'번개'}
STYLES={'haru':'이익과 일정','moa':'분산 투자','flash':'상승 추격'}
LAST=24


def account(start):
    return dict(cash=start, net=start, positions={}, fees=0, history=[], deposit=0, reason='', trades=[])


def observations(market):
    """Pass just today's prices and the two kinds of visible decision cards."""
    story=market['story']
    return dict(day=market['day'],prices={k:(v['price'],v['change']) for k,v in market['prices'].items()},
                clues=market['clues'],cases=story.get('cases',{}) if market['day']%6==5 else {})


def selection(policy, view, stocks, simulation_id=0):
    """Return weights as integer percentages. Equal-position controls use 45% twice."""
    day=view['day']
    if day==LAST:
        return {},'마지막 종가로 전부 정산했어요.'
    if policy=='moa':
        return ({'MKT':50,'GOV':20,'GOLD':10},'시장 전체와 국채, 금, 예금에 나눠요.') if day==1 else (None,'처음 나눠 둔 자산을 그대로 지켜요.')
    if policy in ('MKT','LEV2'):
        return ({policy:100},'처음 매수') if day==1 else (None,'보유')
    if policy in ('flash','chase'):
        if day==1:
            return {},'첫 가격 변화를 기다려요.'
        keys=sorted(stocks,key=lambda k:-view['prices'][k][1])[:2]
        if policy=='chase':return {keys[0]:100},'상승률 1위 한 종목을 따라가요.'
        return {k:45 for k in keys if view['prices'][k][1]>0},'오늘 가장 많이 오른 두 종목의 흐름을 따라가요.'
    choices=view['clues']
    if view['cases']:
        cases=view['cases']
        if policy in ('haru','matched','simple','blind'):
            keys=[k for k,c in cases.items() if c['chances']>2]
            return {k:45 for k in keys}, ('네 경우 중 세 경우에 시장 예상을 넘겨요.' if keys else '예상을 넘길 가능성이 절반 이하라 기다려요.')
        return {},'추가 매출 전망을 기다려요.'
    if not choices:
        return {},'새 전망을 기다려요.'
    def benefit(h):
        # Expected profit revision, adjusted for the chance of a reversal.
        return (h['profit']-h['expected'])/max(1,h['expected'])*(2*h['odds']-100)
    if policy=='blind':
        rows=random.Random(f'blind/{day}/{simulation_id}').sample(choices,2)
    elif policy=='matched':
        rows=sorted(choices,key=benefit,reverse=True)[:2]
    elif policy=='simple':
        rows=sorted(choices,key=lambda h:-h['revenue_pct'])[:2]
    elif policy=='haru':
        rows=[h for h in sorted(choices,key=benefit,reverse=True) if benefit(h)>0][:2]
    elif policy=='sales':
        rows=[h for h in sorted(choices,key=lambda h:-h['revenue_pct']) if h['revenue_pct']>0][:2]
    elif policy=='child':
        rows=[h for h in choices if h['profit']>h['expected'] and h['odds']>=65][:2]
    elif policy in ('focus','volume'):
        key=max(choices,key=benefit if policy=='focus' else lambda h:h['revenue_pct'])
        return {key['asset']:100},'한 종목에 집중해요.'
    elif policy=='headline':
        rows=[h for h in choices if h['revenue_pct']>0 and h['margin_pp']>0]
        key=max(rows,key=lambda h:h['revenue_pct']+10*h['margin_pp'],default=None)
        return ({key['asset']:100} if key else {}),'매출과 이익률이 함께 오른 최대 호재 한 곳을 골라요.'
    else:
        raise ValueError(policy)
    reason='내일 확인할 회사 중 예상보다 더 남을 가능성과 차이가 큰 곳을 골라요.' if rows else '지금은 예상보다 더 남을 근거가 약해요.'
    return {h['asset']:45 for h in rows},reason


def mark(book, view):
    return book['cash']+book['deposit']+book.get('accrued',0)+sum(view['prices'][k][0]*n for k,n in book['positions'].items())


def close(book, policy, view, stocks, fee, start, simulation_id=0):
    """One fill per change, integer quantities, identical fee and coupon dates to the room."""
    day=view['day']
    weights, reason=selection(policy,view,stocks,simulation_id)
    book.update(reason=reason,trades=[])
    pos=book['positions']
    if policy=='moa' and day==1:
        book['deposit']=start//50000*10000
        book['cash']-=book['deposit']
    if day==LAST:
        book['cash']+=round(book['deposit']*1.10)
        book['deposit']=0
    if policy=='moa' and day>1:
        assert pos.get('GOV',0)==book['bonds']
    # Pay the final coupon on the portfolio held through the last interval.
    if weights is not None:
        total=mark(book,view)
        goals={}
        for k,w in weights.items():
            p=view['prices'][k][0]
            budget=total*w//100
            n=min(100000,budget//p)
            while n and n*p+fee(n*p)>budget:
                n-=1
            if n:
                goals[k]=n
        for k in list(pos):
            n=pos[k]-goals.get(k,0)
            if n>0:
                gross=n*view['prices'][k][0]
                f=fee(gross)
                book['cash']+=gross-f
                book['fees']+=f
                pos[k]-=n
                if pos[k]==0:
                    del pos[k]
                book['trades'].append([k,-n])
        for k,goal in goals.items():
            p=view['prices'][k][0]
            n=goal-pos.get(k,0)
            while n>0 and n*p+fee(n*p)>book['cash']:
                n-=1
            if n>0:
                f=fee(n*p)
                book['cash']-=n*p+f
                book['fees']+=f
                pos[k]=pos.get(k,0)+n
                book['trades'].append([k,n])
    if policy=='moa':
        if day==1:
            book['bonds']=pos.get('GOV',0)
        coupons=rounded(10000*1200*book['bonds']*day)
        book['accrued']=coupons-book.get('paid',0)
        if day%3==0:
            book['cash']+=book['accrued']
            book.update(paid=coupons,accrued=0)
    book['net']=mark(book,view)
    assert book['cash']>=0
    book['history'].append(book['net'])
    return book
