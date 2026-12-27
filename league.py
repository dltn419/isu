"""Persistent public tape and sealed closing decisions. Called in the room transaction."""
import json
import league_market as market
import league_traders as traders

RESTRICTED = {'LEV2', 'INV2'}


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def initialize(c):
    if 'mode' not in {x[1] for x in c.execute('PRAGMA table_info(rooms)')}:
        c.execute("ALTER TABLE rooms ADD COLUMN mode TEXT NOT NULL DEFAULT 'classic'")
    c.execute("""CREATE TABLE IF NOT EXISTS league_rivals(
        room_id INTEGER NOT NULL, player_id INTEGER NOT NULL, quarter INTEGER NOT NULL,
        rival TEXT NOT NULL, PRIMARY KEY(room_id,player_id,quarter))""")
    c.execute("""CREATE TABLE IF NOT EXISTS league_days(
        room_id INTEGER NOT NULL, day INTEGER NOT NULL, snapshot TEXT NOT NULL,
        books TEXT, results TEXT, PRIMARY KEY(room_id,day))""")


def load(c,rid,day,key):
    if day<1:
        return None
    row=c.execute(f'SELECT {key} FROM league_days WHERE room_id=? AND day=?',(rid,day)).fetchone()
    return json.loads(row[0]) if row and row[0] else None


def publish(c,rid,day,seed,mood,assets):
    prev=load(c,rid,day-1,'snapshot')
    manual=list(c.execute("""SELECT id,sector,impact FROM news
        WHERE room_id=? AND day=? AND active=1 AND pricing_version=1""",(rid,day-1)))
    m=market.tick(prev,assets,seed,day,mood,manual)
    if prev:
        for a in assets:
            k=a['id']
            old=prev['prices'][k]['price']
            p=m['prices'][k]
            new=p['price']
            ids=[h['id'] for h in prev['clues'] if h['asset']==k]
            ids.extend(x['id'] for x in manual if x['sector'] in ('전체',k,a['sector']))
            if day%6==0 and k in m['story']['cases']:
                ids.append(prev['story']['id'])
            drivers=dict(p,news_ids=ids,breaking=False) if a['type']=='stock' else None
            c.execute("""INSERT INTO prices(room_id,day,asset,price,change,open_price,high_price,low_price,drivers)
                VALUES(?,?,?,?,?,?,?,?,?)""",(rid,day,k,new,p['change'],old,max(old,new),min(old,new),
                                              encode(drivers) if drivers else None))
    for n in m.pop('news'):
        when=n['metrics'].get('due',m['story']['target'] if n['kind']=='feature' else day)
        nid=c.execute("""INSERT INTO news(room_id,day,title,body,sector,kind,source,certainty,
            related_assets,metrics,is_breaking,pricing_version,expected_start,expected_end)
            VALUES(?,?,?,?,?,?,'24일 통신',?,?,?,?,3,?,?)""",
            (rid,day,n['title'],n['body'],n['sector'],n['kind'],n['certainty'],encode(n['related']),
             encode(n['metrics']),int(n['flash']),when,when)).lastrowid
        if n['kind']=='feature':
            m['story']['id']=nid
        if n['kind']=='company':
            n['metrics']['id']=nid
    if day%6==1:
        for k,f in m['first'].items():
            old=m['last'][k]
            c.execute("""INSERT INTO forecasts(room_id,asset,quarter,published_day,revenue,profit,base_revenue,base_margin)
                VALUES(?,?,?,?,?,?,?,?)""",(rid,k,f['quarter'],day,f['revenue'],f['profit'],old['revenue'],old['margin']))
    for k,e in m['estimates'].items():
        if e['published_day']==day:
            c.execute('INSERT INTO market_estimates VALUES(?,?,?,?,?,?)',
                      (rid,k,e['quarter'],day,e['revenue'],e['profit']))
    if day==1 or day%6==0:
        for k,v in m['last'].items():
            ids=[x[0] for x in c.execute("""SELECT id FROM news WHERE room_id=? AND day BETWEEN ? AND ?
                AND (sector=? OR (kind='feature' AND related_assets LIKE ?)) ORDER BY day DESC,id DESC LIMIT 6""",
                (rid,day-5,day,k,'%"'+k+'"%'))] if day>1 else []
            row=dict(v,room_id=rid,evidence_ids=encode(ids))
            c.execute(f"INSERT INTO financials({','.join(row)}) VALUES({','.join('?' for _ in row)})",tuple(row.values()))
    c.execute('INSERT INTO league_days(room_id,day,snapshot) VALUES(?,?,?)',(rid,day,encode(m)))


def close(c,r,assets,fee):
    rid,day,start=r['id'],r['day'],r['start_cash']
    market_day=load(c,rid,day,'snapshot')
    books=load(c,rid,day-1,'books') or {k:traders.account(start) for k in traders.BOT_NAMES}
    view=traders.observations(market_day)
    stocks=[a['id'] for a in assets if a['type']=='stock']
    for k,b in books.items():
        traders.close(b,k,view,stocks,fee,start)
    # Freeze the class result before the next opening. The player response only receives own details.
    scores={str(x[0]):x[1] for x in c.execute("""SELECT d.player_id,d.net-coalesce(
        (SELECT SUM(amount) FROM ledgers l WHERE l.player_id=d.player_id AND l.kind='teacher'),0)
        FROM daily_values d WHERE room_id=? AND day=?""",(rid,day))}
    held={pid:{} for pid in scores}
    for x in c.execute("""SELECT player_id,asset,qty FROM holdings h JOIN players p ON p.id=h.player_id
            WHERE p.room_id=? AND qty>0""",(rid,)):
        held[str(x[0])][x[1]]=x[2]
    focus=market_day['story']['focus']
    ready={str(x[0]) for x in c.execute('SELECT player_id FROM day_ready WHERE room_id=? AND day=?',(rid,day))}
    choices={'buy':0,'sell':0,'hold':0,'wait':0,'absent':0}
    actions={str(row[0]):row[1] for row in c.execute("""SELECT player_id,SUM(
        CASE WHEN side='buy' THEN qty ELSE -qty END) FROM orders
        WHERE room_id=? AND asset=? AND status='filled' AND filled_day=? AND is_final_liquidation=0
        GROUP BY player_id""",(rid,focus,day))}
    for pid in scores:
        n=actions.get(pid,0)
        choices['buy' if n>0 else 'sell' if n<0 else 'absent' if pid not in ready and pid not in actions else 'hold' if held[pid].get(focus) else 'wait']+=1
    c.execute('UPDATE league_days SET books=?,results=? WHERE room_id=? AND day=?',
              (encode(books),encode(dict(scores=scores,held=held,choices=choices,asset=focus)),rid,day))


def public(c,r,pid=None):
    rid,day,start=r['id'],r['day'],r['start_cash']
    key=str(pid)
    m=load(c,rid,day,'snapshot')
    closed=day-int(r['phase']=='trading')
    books=load(c,rid,closed,'books') or {k:traders.account(start) for k in traders.BOT_NAMES}
    bots=[]
    for k,b in books.items():
        net=traders.mark(b,traders.observations(m))
        bots.append(dict(id=k,name=traders.BOT_NAMES[k],style=traders.STYLES[k],day=closed,
                         net=net,reason=b['reason'],trades=b['trades'],history=b['history'],fees=b['fees']))
    result=load(c,rid,closed,'results') or {}
    votes=result.get('choices') if len(result.get('scores',{}))>=5 and closed!=24 else None

    rivals={x[0]:x[1] for x in c.execute('SELECT quarter,rival FROM league_rivals WHERE room_id=? AND player_id=?',(rid,pid))}
    chapters=[]
    scores={}
    for d in range(6,day+1,6):
        story=load(c,rid,d,'snapshot')['story']
        final=load(c,rid,d,'results')
        if not final:
            final={'scores':{str(x[0]):x[1] for x in c.execute("""SELECT player_id,net-coalesce(
                (SELECT SUM(amount) FROM ledgers l WHERE l.player_id=daily_values.player_id AND kind='teacher'),0)
                FROM daily_values WHERE room_id=? AND day=?""",(rid,d))}}
        current=final['scores']
        gains={p:100*(v-scores.get(p,start))/max(1,scores.get(p,start)) for p,v in current.items()}
        gain=gains.get(key)
        rank=1+sum(g>gain for g in gains.values()) if gain is not None else None
        prior=load(c,rid,d-1,'results') or {}
        base=prior.get('held',{}).get(key,{})
        def position(items):
            if key in items:return 1+sum(v>items[key] for v in items.values())
        before,after=position(prior.get('scores',{})),position(current)
        effects=[]
        bot_orders=load(c,rid,d-1,'books')
        for k in story['cases']:
            px=[x[0] for x in c.execute('SELECT price FROM prices WHERE room_id=? AND asset=? AND day IN (?,?) ORDER BY day',(rid,k,d-1,d))]
            orders=list(c.execute("""SELECT side,qty,fee,reason FROM orders WHERE player_id=? AND asset=? AND
                filled_day=? AND status='filled' AND is_final_liquidation=0 ORDER BY id""",(pid,k,d-1)))
            delta=sum(x[1] if x[0]=='buy' else -x[1] for x in orders)
            fees=sum(x[2] for x in orders)
            qty=base.get(k,0)
            change=px[1]-px[0]
            effects.append(dict(asset=k,qty=qty,delta=delta,change=change,fees=fees,
                                difference=delta*change-fees,reason=orders[-1][3] if orders else '',
                                bots={b:sum(n for a,n in book['trades'] if a==k) for b,book in bot_orders.items()}))
        ai_rates={}
        for b,book in books.items():
            hist=book['history']
            previous=hist[d-7] if d>6 else start
            value=hist[d-1] if len(hist)>=d else traders.mark(book,traders.observations(m))
            ai_rates[b]=100*(value-previous)/max(1,previous)
        count=len(gains)
        if r['mode']=='solo' and gain is not None:
            rank=standing(gain, list(ai_rates.values()))['rank']
            count=1+len(ai_rates)
            before=after=None
        chapters.append(dict(story=story,rank=rank,gain=gain,total=count,effects=effects,
                             before=before,after=after,rates=ai_rates,rival=rivals.get(d//6),
                             leaders=sorted(gains.values(),reverse=True)[:3] if len(gains)>=5 else []))
        scores=current
    return dict(story=m['story'],clues=m['clues'],bots=bots,closed=closed,votes=votes,
                vote_asset=result.get('asset'),chapters=chapters,rival=rivals.get(m['quarter']))


def standing(net, others):
    return {'rank':1+sum(v>net for v in others),'total':len(others)+1,'tied':net in others,
            'basis':'investment_return'}


def solo_finale(report, bots, start):
    """Combine the settled books for display. AI trades never touch the player's ledger."""
    entries=report['standings']
    for bot in bots:
        profit=bot['net']-start
        entries.append(dict(player_id='ai-'+bot['id'],name=bot['name'],net=bot['net'],
                            profit=profit,return_pct=100*profit/start,fees=bot['fees']))
    entries.sort(key=lambda entry:-entry['net'])
    for entry in entries:
        entry.update(standing(entry['net'],[p['net'] for p in entries if p is not entry]))
