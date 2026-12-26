"""The 24-day classroom league. Each call creates just one public, settled opening.
Same function for real rooms and simulations. No knowledge of traders or positions.
"""
import random
from math import ceil
from news_reading import TOPICS
from etf_portfolio import index_return

MOODS = {'positive': .68, 'neutral': .50, 'negative': .30}
CHAPTERS = ['예약 열풍', '마감 전 특송', '납품 경쟁', '연말의 마지막 배']
MILESTONES = ['많이 팔면 이익도 클까?', '비용을 빼면 얼마나 남을까?',
              '지난번보다 잘했어도 기대에 못 미칠까?', '올해 안에 이익이 될까?']


def clamp(x, low, high):
    return min(high, max(low, x))


def rng_for(seed, day, channel):
    return random.Random(f'league-v26/{seed}/{day}/{channel}')


def report(aid, day, rev, profit, cash, debt, old=None, first=None, quoted=None):
    def diff(x, base):
        return round(100*(x-base)/max(1, abs(base)), 2)
    def verdict(x):
        return '예상 상회' if x > 1 else '예상 하회' if x < -1 else '예상 부합'
    q = day//6
    old = old or dict(revenue=rev,profit=profit)
    first = first or old
    quoted = quoted or first
    delta = profit - quoted['profit']
    gap = diff(profit, quoted['profit'])
    text = (f"지난번에 남긴 돈은 {old['profit']:,}억, 이번에는 {profit:,}억이에요. "
            f"발표 직전 예상보다 {abs(delta):,}억 {'많아요.' if delta>0 else '적어요.'}" if delta else
            '발표 전 예상과 같아요.')
    return dict(asset=aid, day=max(1,day), quarter=q, revenue=rev, profit=profit,
                margin=round(100*profit/rev,2), cash=cash, debt=debt, expected_revenue=first['revenue'],
                expected_profit=first['profit'], revenue_growth=diff(rev,old['revenue']),
                profit_growth=diff(profit,old['profit']), surprise=diff(profit, first['profit']),
                verdict=verdict(diff(profit, first['profit'])) if day else '기준 실적',
                market_expected_revenue=quoted['revenue'], market_expected_profit=quoted['profit'],
                market_surprise=gap, market_verdict=verdict(gap) if day else '기준 실적',
                market_expectation_day=quoted.get('published_day',1), evidence_ids=[],
                outlook='다음 주문량과 비용 변화를 확인해요.', explanation=text if day else '첫 거래 전 회사 성적이에요.')


def make_story(seed, q, stocks):
    rng = rng_for(seed,q,'cast')
    pool = [('HBEL','NXDV','HBCP','SCNT'),('MORB','COED','PWGR','NXDV'),
            ('DDFF','GRTB','SWWV','FMBR'),('ARLG','NURA','LTAI','NUTS')][q-1]
    a,b = rng.sample(pool,2)
    # Keep the first clue in the product's language.
    product = {'HBEL':'새 휴대폰','NXDV':'새 기기','HBCP':'새 센서','SCNT':'보안 서비스',
               'MORB':'로봇','COED':'냉각기','PWGR':'전력 장비'}
    topic = [f'{product.get(a,"신제품")} 사전 예약',f'{product.get(a,"장비")} 100대 수주',
             '급식 재료 공급권', '연말 화물 운송'][q-1]
    return dict(q=q, title=CHAPTERS[q-1], topic=topic, focus=a, rival=b if q==3 else None,
                target=q*6, question=MILESTONES[q-1])


def bulletin(a, prior, base, rng, mood, day):
    """Publish an uncertain field estimate. Costs can rise even when demand grows."""
    base_r, base_p = base['revenue'],base['profit']
    kind = rng.randrange(5)
    positive = rng.random() < MOODS[mood]
    size = rng.randint(3,14)
    # Sales, unit margin and fixed launch cost have separate economic effects.
    order_pct = size if positive else -size
    # A lot costs one virtual 100 million at the baseline price. Discounts and
    # price increases change the total even if the number of lots is unchanged.
    lots=round(base_r*(100+order_pct)/100)
    price_index=rng.choice([95,97,99,100,100,101,103,105])
    unit = rng.choice([-1,1]) * rng.randint(3,20)/10
    overhead = round(base_r*rng.uniform(.002,.010)) if kind in (0,3) else 0
    r = round(lots*price_index/100)
    sales = round(100*(r/base_r-1),2)
    p = round(r*(base_p/base_r+unit/100))-overhead
    odds = rng.choice([50,65,80,90])
    topic = TOPICS[a['id']][kind]
    title = topic + (' · 추가 주문' if positive else ' · 주문 감소')
    if kind in (2,4):
        title=topic+(' · 물량 확대' if positive else ' · 물량 축소')
    why = ('할인 판매로 한 건당 덜 남아요.' if positive and price_index<100 else '원가 부담으로 한 건당 덜 남아요.') if unit<0 else '공정을 개선해 한 건당 더 남아요.'
    if overhead:
        why += f' 준비비 {overhead}억도 포함했어요.'
    return dict(asset=a['id'], title=title, reason=why, day=day, due=day+1,
                revenue=r, profit=p, cost=r-p, odds=odds, overhead=overhead,
                order_pct=order_pct,price_pct=price_index-100,
                expected=base_p, expected_sales=base_r, revenue_pct=sales,
                margin_pp=round(100*(p/r-base_p/base_r),2), status='target',
                previous=prior['profit'])


def surprise_effect(p,estimate):
    return clamp(round(100*(p-estimate)/max(1,abs(estimate)),2)*.42,-10,10)


def tick(prev, assets, seed, day, mood='neutral', manual=()):
    """Produce the prices, headlines and public facts available before trading today."""
    assert 1<=day<=24 and (not prev and day==1 or prev and prev['day']==day-1)
    stocks={a['id']:a for a in assets if a['type']=='stock'}
    q, step = ceil(day/6), (day-1)%6+1
    news=[]
    def publish(aid,title,body,kind='company',certainty='현장 소식',metrics=None,related=None,flash=False):
        news.append(dict(sector=aid,title=title,body=body,kind=kind,certainty=certainty,
                         metrics=metrics or {},related=related or [aid],flash=flash))
    if day==1:
        rng=rng_for(seed,0,'base')
        old={}
        for k,a in stocks.items():
            rev=round(a['initial']*rng.uniform(.8,1.9))
            old[k]=report(k,0,rev,round(rev*rng.uniform(.07,.17)),round(rev*.42),round(rev*rng.uniform(.12,.83)))
    else:
        old=prev['last']
    if step==1:
        rng=rng_for(seed,q,'plan')
        story=make_story(seed,q,stocks)
        first={}
        for k,v in old.items():
            r=round(v['revenue']*rng.uniform(.97,1.08))
            margin=clamp(.65*v['margin']+.35*11+rng.uniform(-1,1),5,21)
            carry=0
            if q==3 and k==prev['story']['focus']:
                carry=10 if prev['story']['win'] else 40
                publish(k,stocks[k]['name']+' · 다음 분기 물량 확인',
                        f'지난 분기에서 넘어온 {carry}대를 이번 분기 기본 예상에 더했어요. 새로 생긴 주문은 아니에요.',
                        'followup','이월 반영')
            first[k]=dict(asset=k,quarter=q,published_day=day,revenue=r+carry*5,
                          profit=round(r*margin/100)+carry)
        estimates=first.copy()
    else:
        first=prev['first']
        estimates=prev['estimates'].copy()
        story=prev['story'].copy()
    focus=story['focus']
    rival=story['rival']
    name=stocks[focus]['name']
    actors=[focus]+([rival] if rival else [])
    changes={}
    # Resolve yesterday's interviews. Their outcome is unknown before this open.
    for h in (prev or {}).get('clues',[]):
        k=h['asset']
        rng=rng_for(seed,day,'confirm/'+k)
        ok=rng.randrange(100)<h['odds']
        scale=rng.uniform(.7,1.2) if ok else -rng.uniform(.2,.85)
        base=estimates[k]
        r=round(base['revenue']+scale*(h['revenue']-base['revenue']))
        p=round(base['profit']+scale*(h['profit']-base['profit']))
        estimates[k]=dict(asset=k,quarter=q,published_day=day,revenue=r,profit=p)
        # The profit revision drives the price. The old estimate will not be paid again.
        revision=(p-base['profit'])/max(1,base['profit'])
        changes[k]=clamp(revision*22,-8,8)
        label='전망에 가까워졌어요' if ok else '전망과 달라졌어요'
        publish(k,f"{stocks[k]['name']} · {label}",
                f"어제 살펴본 {h['title'].split(' · ')[0]} 소식이에요.\n"
                f"시장이 예상한 이익이 {base['profit']:,}억에서 {p:,}억으로 바뀌었어요.\n오늘 가격에 반영됐어요.",
                'followup','예상 수정',dict(status='confirmed',profit=p,revenue=r,expected=base['profit'],
                revenue_pct=round((r/base['revenue']-1)*100,1),margin_pp=round(100*(p/r-base['profit']/base['revenue']),2)))
    clues=[]
    if step<=4:
        # One field estimate per firm per quarter, five firms each day.
        order=list(stocks)
        rng_for(seed,q,'press').shuffle(order)
        for k in order[(step-1)*5:step*5]:
            h=bulletin(stocks[k],old[k],first[k],rng_for(seed,day,'news/'+k),mood,day)
            clues.append(h)
            publish(k,stocks[k]['name']+' · '+h['title'],
                    f"주문량 {h['order_pct']:+d}%, 판매 단가 {h['price_pct']:+d}%예요.\n"
                    f"현장 예상은 판매액 {h['revenue']:,}억, 비용 {h['cost']:,}억이에요.\n"
                    f"남는 돈은 {h['profit']:,}억으로 봐요. 시장 예상은 {h['expected']:,}억이에요.\n"
                    f"{h['reason']}\n전망대로 될 가능성은 {h['odds']}%예요. 내일 확인해요.",
                    certainty='전망·미확정',metrics=h)
    if step<=4:
        partner=stocks[rival]['name'] if rival else ''
        stages=[
            ['신제품을 처음 공개했어요. 예약 수가 모두 판매로 이어질까요?', '예약 신청을 받아요. 취소할 수도 있어요.', '입금이 끝나야 판매로 잡혀요.','예약 명단이 나왔어요. 내일 취소 건수를 확인해요.'],
            ['새 장비 공급 계약에 도전해요.', '최종 협상 중이에요. 납품일도 중요해요.', '100대 계약을 따냈어요! 10대는 다음 분기로 넘어가요.', '60대 도착! 특송 30대는 검사를 거쳐야 해요.'],
            [f'{partner}와 한 자리를 두고 경쟁해요.', '납품가는 비슷해요. 제때 도착할 수 있을까요?', '심사는 신선도와 배송 기록을 함께 봐요.', '한 곳은 납품가를 낮췄고, 다른 곳은 원래 가격을 지켰어요.'],
            ['올해 마지막 물량을 맡았어요.', '연말 배송 마감일이 다가와요.', '접수한 물량이 부두에 모였어요.', '항구에 도착했어요. 올해 안에 선적해야 매출이 돼요.']]
        story['lead']=stages[q-1][step-1]
        story['hint']=f'{6*q-1}일차에 결정적인 단서가 공개돼요.'
    if step==5:
        rng=rng_for(seed,q,'evidence')
        threshold=rng.choice([1,2,3])
        clocks=[5,20,30,40]
        start=1080-clocks[threshold]
        hint=[f'예약 120건 중 {threshold*10+45}건 입금 완료. 추가 입금이 5·15·25·35건 중 하나일 때 총 90건 이상이면 성공해요.',
              f'검사 시작은 {start//60}시 {start%60:02d}분. 18시까지 {1080-start}분 남았어요. 검사는 15·25·35·45분 중 하나예요.',
              f"{name}은 납품가를 낮췄어요. 마지막 심사표 4장 중 {threshold}장이 {name}, 나머지는 {stocks[rival]['name'] if rival else ''}의 손을 들었어요. 한 장을 뽑아 결정해요.",
              f'출항까지 {clocks[threshold]}분 남았어요. 짐을 싣는 데 15·25·35·45분 중 하나가 걸려요.'][q-1]
        story.update(lead=['예약이 실제 주문으로 바뀔까요?','특송 30대가 마감 전에 검사를 마칠까요?',
                           '어느 회사가 계약을 따낼까요?', '마지막 배에 화물을 실을 수 있을까요?'][q-1],
                     hint=hint+' 네 경우의 가능성은 같아요.', chances=threshold, cases={})
        for k in actors:
            p=estimates[k]['profit']
            gap=round(max(1,p)*rng.uniform(.13,.23))
            if q==3 and k==focus:
                gap=max(1,round(gap*.7))  # A discount leaves less profit per contract.
            story['cases'][k]=dict(expected=p,win=p+gap,miss=p-gap,up=surprise_effect(p+gap,p),down=surprise_effect(p-gap,p),chances=threshold if k==focus else 4-threshold)
    last=old
    earnings={}
    if step==6:
        draw=rng_for(seed,q,'outcome').randrange(4)
        win=draw<story['chances']
        duration=[15,25,35,45][draw]
        outcome=[f"총 {min(120,story['chances']*10+45+[35,25,15,5][draw])}건 입금 · "+('목표 달성' if win else '목표 미달'),
                 f"검사에 {duration}분 · "+('90대 납품 완료' if win else '60대 납품, 특송은 다음 분기'),
                 (name if win or not rival else stocks[rival]['name'])+' 납품권 획득',
                 f'선적에 {duration}분 · '+('출항 성공' if win else '올해 배를 놓쳤어요')][q-1]
        story.update(win=win,lead=outcome,hint='결과와 실적은 오늘 가격에 반영됐어요.')
        last={}
        for k,a in stocks.items():
            est=estimates[k]
            rng=rng_for(seed,day,'accounts/'+k)
            if k in actors:
                won=win if k==focus else not win
                p=story['cases'][k]['win' if won else 'miss']
                rev=round(est['revenue']*(1.06 if won else .94))
            else:
                rev=round(est['revenue']*rng.uniform(.976,1.024))
                p=round(est['profit']*rng.uniform(.94,1.06))
            cash=max(1,round(old[k]['cash']+.46*p-.025*rev))
            debt=max(0,round(old[k]['debt']-.08*p))
            last[k]=report(k,day,rev,p,cash,debt,old[k],first[k],est)
            earnings[k]=surprise_effect(p,est['profit'])
        publish('전체',f'{q}분기 · 20개 기업 성적표 공개','시장 예상과 실제 남은 돈을 비교해 보세요. 발표는 이미 오늘 가격에 반영됐어요.',
                'earnings','실적 확정',related=list(stocks))
    publish(focus,name+' · '+story['topic'], story['lead']+'\n'+story['hint'],
            kind='feature',certainty='결과 발표' if step==6 else '현장 취재',related=actors,flash=step==6)
    prices=opening(prev,assets,seed,day,changes,earnings,manual)
    return dict(day=day,quarter=q,story=story,prices=prices,clues=clues,news=news,last=last,
                first=first,estimates=estimates)


def opening(prev,assets,seed,day,changes,earnings,manual):
    if not prev:
        return {a['id']:dict(price=a['initial'],change=0.) for a in assets}
    rng=rng_for(seed,day,'tape')
    common=rng.gauss(0,.87)+rng_for(seed,(day-2)//6,'cycle').gauss(0,.38)
    sectors={s:rng.gauss(0,.77) for s in sorted(set(a['sector'] for a in assets if a['type']=='stock'))}
    prices={}
    parts={}
    for a in assets:
        k=a['id']
        prevprice=prev['prices'][k]['price']
        kind=a['type']
        n=e=0
        if kind=='stock':
            risk=a['risk']
            n=changes.get(k,0)+sum(m['impact'] for m in manual if m['sector'] in (k,a['sector'],'전체'))
            e=earnings.get(k,0)
            cap={'stable':9,'growth':13,'high':17}[risk]
            ret=.55+common+sectors[a['sector']]+rng.gauss(0,{'stable':.72,'growth':1.32,'high':2.15}[risk])+n+e
        elif kind=='bond':
            cap={'GOV':5,'CORP':8,'JUNK':12}[k]
            ret=rng.gauss(0,{'GOV':.65,'CORP':1.3,'JUNK':2}[k])-common*.15
        elif kind=='gold':
            ret,cap=rng.gauss(0,1.7)-common*.25,10
        else:
            mult=a['etf_composition']['multiplier']
            ret=mult*index_return(parts,assets,a['sector'])+rng.gauss(0,.06)-.01*abs(mult)
            cap=40 if abs(mult)>1 else 12
        price=max(1,round(prevprice*(1+clamp(ret,-cap,cap)/100)))
        move=100*(price/prevprice-1)
        parts[k]=(price,move)
        prices[k]=dict(price=price,change=round(move,4),news=n,earnings=e,other=move-n-e)
    return prices
