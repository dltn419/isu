"""Replay isolated league markets, using the same public facts, fees and fills as the live rivals."""
import os,sys,tempfile,statistics as stats,csv,json,math
from pathlib import Path
from multiprocessing import Pool
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
temp=tempfile.TemporaryDirectory()
os.environ['HARU_DB']=str(Path(temp.name)/'calibration.db')
os.environ.pop('HARU_RESET_PLAY_ONCE',None)
import server
import league_market as market
import league_traders as traders
stocks=[a['id'] for a in server.ASSETS if a['type']=='stock']
policies=['haru','child','sales','flash','moa','headline','MKT','LEV2','blind','simple','matched','focus','volume','chase']

def trial(t):
    i,seed,mood=t
    start=100000
    books={k:traders.account(start) for k in policies}
    m=None
    inverse=0
    for day in range(1,25):
        m=market.tick(m,server.ASSETS,seed,day,'neutral' if day==1 else mood)
        view=traders.observations(m)
        inverse+=sum(c['revenue_pct']*c['margin_pp']<0 for c in view['clues'])
        for k,b in books.items():
            traders.close(b,k,view,stocks,server.trading_fee,start,i)
    assert all(b['net']==b['cash'] and not b['positions'] for b in books.values())
    return dict(mood=mood,seed=seed,inverse=inverse,**{k:b['cash'] for k,b in books.items()})

def describe(rows):
    n=len(rows)
    def pair(a,b):
        w=sum(r[a]>r[b] for r in rows)
        ties=sum(r[a]==r[b] for r in rows)
        p=w/n
        z=1.96
        d=1+z*z/n
        mid=(p+z*z/(2*n))/d
        dx=z*((p*(1-p)+z*z/(4*n))/n)**.5/d
        return [w,ties,n-w-ties,round(100*(mid-dx),2),round(100*(mid+dx),2)]
    pairs={'focus':['volume','chase'],'haru': ['sales','flash','headline','MKT','LEV2','moa','child','blind','volume','chase'],'matched':['simple','blind'],'child':['blind','sales','flash','headline','MKT','LEV2']}
    groups=['haru','sales','flash','moa','headline','MKT']
    return {'games':n,'opposed_pct':round(100*sum(r['inverse'] for r in rows)/(n*80),2),
            'medians':{k:round((stats.median(r[k] for r in rows)-100000)/1000,2) for k in policies},
            'losses':{k:sum(r[k]<100000 for r in rows) for k in policies},
            'pairs':{a+'-'+b:pair(a,b) for a in pairs for b in pairs[a]},
            'outright_first':{k:sum(all(r[k]>r[j] for j in groups if j!=k) for r in rows) for k in groups}}
if __name__=='__main__':
    n=int(sys.argv[1])
    prefix=sys.argv[2]
    offset=int(sys.argv[3]) if len(sys.argv)>3 else 9300201
    jobs=[(i,offset+8147*(3*i+j),m) for j,m in enumerate(market.MOODS) for i in range(n)]
    with Pool(min(os.cpu_count() or 1,6)) as pool:
        rows=list(pool.imap(trial,jobs,chunksize=8))
    groups={m:describe([r for r in rows if r['mood']==m]) for m in market.MOODS}
    groups['overall']=describe(rows)
    print(json.dumps(groups,indent=1))
    with open(prefix+'.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n'); w.writeheader();w.writerows(rows)
    Path(prefix+'.json').write_text(json.dumps(groups,indent=1)+'\n')
