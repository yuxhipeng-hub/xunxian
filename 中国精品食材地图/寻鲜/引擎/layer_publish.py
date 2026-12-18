"""Replay the paid scan offline. Only balance reconciliation contacts the provider."""
import json,re,sys
from collections import Counter
from datetime import datetime
from decimal import Decimal
from catalog_scan import now,Vault,full_api
from settings import Settings
from layer_project import assemble
from global_run import OUT,PRICING,TOOLS,balance
from desktop import columns_snapshot
from buyer_data import snapshot
from providers import ApiError

def replay(tag):
    s=Settings()
    private=Vault(s.vault.path/tag)
    state=private.read('run')
    if not state or not state.get('verified'):raise ApiError('批次尚未完成。')
    def indexed(name):return {int(k):v for k,v in private.read(name).items()}
    entries=[private.read(str(i)) for i in range(state['jobs'])]+private.read('extra')
    return assemble(entries,indexed('selected'),indexed('predictions'),private.read('premium'),state['started'])

def audit(r,delta=None):
    c=r['catalogue']
    data=dict(started=c['started'],finished=r['generated'],model=r['model'],scope=r['scope'],pricing=PRICING,tools=TOOLS,
              counts=c['counts'],usage=c['usage'],screening=r['screening'],supplierStats=r['stats'],
              queries=c['terms'],calls=r['calls'],errors=r['errors'],
              attempts=dict(Counter(x['kind'] for x in r['calls'])),failed=dict(Counter(x['kind'] for x in r['calls'] if not x['ok'])),
              note='费用按已确认成功的模型和工具请求计算。超时抓取无法确认服务端是否计费，账户差额仅供核对。')
    if delta:
        data['balance']=delta
        c['balanceChangeCNY']=delta['changeCNY']
    return data

def publish(tag):
    s=Settings()
    v=Vault(s.vault.path/tag)
    report=replay(tag)
    c=report['catalogue']
    if any(x['generated']>report['generated'] for x in s.history):raise ApiError('已有较新的检索结果，停止覆盖。')
    assert len(c['coverage'])==327 and c['counts']['items']==327
    assert all(x['id'] and x['hits'] and not x['error'] for x in c['coverage'])
    assert len(set(x['id'] for x in c['coverage']))==327
    delta=v.read('reconciled')
    if not delta and v.read('baseline') is not None:
        try:
            amount=Decimal(v.read('baseline'))-balance(full_api(s).bindings['chat'])['CNY']
            delta=dict(checked=now(),changeCNY=str(amount),note='账户余额差额可能含同期其他交易或延迟结算，单轮金额以服务商账单为准。')
            if abs(amount-Decimal(c['usage']['estimatedCNY']))<=Decimal('.01'):v.write('reconciled',delta)
        except (OSError,KeyError,ApiError):pass
    usage=audit(report,delta)
    assert not any(p['key'] and p['key'] in json.dumps(report,ensure_ascii=False) for p in s.config['profiles'])
    history=s.merged(report)
    b,_=snapshot(columns_snapshot(),s.last,history=history)
    assert len(b['products'])>=327
    assert len(b['lookups'][-1]['sources'])==c['counts']['extracts']
    print(c['counts'],c['usage'],len(b['products']),delta,flush=True)
    out=OUT/tag
    out.mkdir(exist_ok=True,parents=True)
    for filename,obj in [('用量',usage),('分区覆盖',c['coverage'])]:
        (out/(filename+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    if Settings().history!=s.history:raise ApiError('历史已变化，保留新数据。')
    s.vault.write('board',history)
    assert len(Settings().history[-1]['catalogue']['products'])==327

if __name__=='__main__' and len(sys.argv)==2 and re.fullmatch(r'\d{8}-\d{6}',sys.argv[1]):publish(sys.argv[1])
