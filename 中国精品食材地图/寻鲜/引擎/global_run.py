"""Run one unfiltered lookup using the desktop settings. Save usage only, never balances or keys."""
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import time
from urllib.request import build_opener, Request, ProxyHandler

from desktop import columns_snapshot
from providers import ApiError, NoRedirect
from settings import Settings
from sources import CST

OUT=Path(__file__).resolve().parents[3]/'output'/'全局检索'
PRICING='https://api-docs.deepseek.com/zh-cn/quick_start/pricing/'
TOOLS='https://api-docs.deepseek.com/zh-cn/guides/search/'


def balance(profile):
    req=Request('https://api.deepseek.com/user/balance',headers={'Authorization':'Bearer '+profile['key']})
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=12) as res:
        response=json.load(res)
    return {b['currency']:Decimal(b['total_balance']) for b in response['balance_infos']}


from usage import estimate

def main():
    s=Settings()
    profile=next(p for p in s.config['profiles'] if p['id']==s.config['routes']['chat'])
    if (profile['kind']!='deepseek' or profile['model']!='deepseek-flash' or not s.config['enabled']
        or set(s.config['routes'].values())!={profile['id']}):
        raise ApiError('请先绑定 DeepSeek Flash，并确认当前三项服务。')
    columns=columns_snapshot()
    before=balance(profile)
    if 'CNY' not in before:
        raise ApiError('当前用量表按人民币记录，请检查账户币种。')
    started=datetime.now(CST)
    day=started.date()
    req=dict(schema='xunxian-request-1',section='pick',path=[],query='全部食材',year=str(day.year),
             asOf=str(day),month=day.month,market='江浙沪',tags=[],mode='综合匹配',requirements={},need=[])
    output=OUT/started.strftime('%Y%m%d-%H%M%S')
    output.mkdir(parents=True,exist_ok=False)
    print(output,flush=True)
    gateway=s._gateway({role:profile for role in s.config['routes']})
    s._gateway=lambda bindings:gateway
    entry=dict(started=started.isoformat(timespec='seconds'),model=profile['model'],request=req,pricing=PRICING,tools=TOOLS)
    try:
        answer=s.lookup(dict(revision=s.config['revision'],confirmed=True,fullCatalog=True,request=req),columns,lambda t:print(t,flush=True))
        latest=s.history[-1]
        visible=answer['board']['lookups'][-1]
        if latest.get('catalogue'):
            from layer_publish import audit
            entry.update(audit(latest))
        entry.update(status='完成',stats=latest['stats'],sources=len(visible['sources']),updated=visible['updated'],
                     products=len(answer['board']['products']),errors=latest['errors'],
                     queries=[{k:q[k] for k in ('query','hits','error')} for q in latest.get('catalogue',{}).get('terms',latest['queries'])])
    except ApiError as err:
        entry.update(status='未完成',error=str(err))
    finally:
        entry['finished']=datetime.now(CST).isoformat(timespec='seconds')
        entry['calls']=gateway.calls
        peak=day.weekday()<5 and (9<=started.hour<12 or 14<=started.hour<18)
        entry['period']='工作日高峰' if peak else '空闲时段'
        entry['usage']=estimate(gateway.calls,peak)
        path=output/'用量.json'
        path.write_text(json.dumps(entry,ensure_ascii=False,indent=2),encoding='utf8')
        time.sleep(3)
        for attempt in range(3):
            try:
                delta=before['CNY']-balance(profile)['CNY']
                entry['balanceChangeCNY']=str(delta)
                if abs(delta-Decimal(entry['usage']['estimatedCNY']))<Decimal('0.01'):
                    break
            except OSError:
                pass
            if attempt<2:
                time.sleep(5)
        path.write_text(json.dumps(entry,ensure_ascii=False,indent=2),encoding='utf8')
        print({k:v for k,v in entry.items() if k not in ('calls','request','queries','pricing','tools')},flush=True)

if __name__=='__main__':
    main()
