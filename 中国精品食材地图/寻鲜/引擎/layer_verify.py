"""Independent verification of supplier leads collected by the catalogue run."""
from datetime import datetime
from urllib.parse import urlsplit
import explore,premium
from catalog_scan import now,log,CST,Vault,full_api
from providers import ApiError
from workbench_search import Focus

def global_request(day):
    return dict(schema='xunxian-request-1',section='pick',query='全部食材',path=[],market='江浙沪',tags=[],mode='综合匹配',year=str(day.year),month=day.month,asOf=str(day),requirements={})

def verify(api,entries,day,progress):
    docs,logs,errors,claims,rejected=[],[],[],[],[]
    cached={j['query']:j for j in entries if j['layer']=='核样'}
    class Reads:
        def search(self,q):
            return [dict(url=d['url'],title=d['title'],date=d['date'],content=d['text'],authority=d['authority'],site_name=d['site']) for d in cached[q]['docs']]
    scope=Focus(global_request(day),[],day)
    fresh=explore.gather(Reads(),list(cached),docs,logs,day,False)
    ids=explore.choose(api,fresh,'精品水果 产地 核样',18,logs,errors)
    progress(f'单独核对 {len(ids)} 篇果园原文')
    pages=explore.read_selected(api,docs,ids,day)
    predictions=explore.extract(api,'精品水果 产地 核样',pages,errors)
    for item in predictions:
        i=item['id']
        try:claims.append(explore.verify(item,docs[i-1],pages[i],day))
        except ValueError as exc:rejected.append(dict(id=i,reason=str(exc)))
    for d in docs:d.pop('_body',None)
    data=dict(schema='web-1',task='全部食材 · 分层检索',model=api.model,asOf=str(day),generated=now(),
            docs=docs,queries=logs,targets=explore.combine(claims),rejected=rejected,errors=errors,calls=api.calls,
            sellingPoints=[],cultivarQueries=[],citations=[],scope=scope.scope,
            stats=dict(links=len(docs),hosts=len({urlsplit(d['url']).hostname for d in docs}),read=sum(d['status']=='已读正文' for d in docs),
                       searchOnly=sum(d['status']=='仅搜索正文' for d in docs),seconds=0))
    return premium.screen(data,day)

def resume(tag):
    from settings import Settings
    s=Settings()
    v=Vault(s.vault.path/tag)
    state=v.read('run')
    if not state or 'extracted' not in state or state.get('verifying') or state['revision']!=s.config['revision']:
        raise ApiError('已进入核样或未就绪')
    state['verifying']=now()
    v.write('run',state)
    api=full_api(s)
    api.calls=v.read('calls')
    try:
        r=verify(api,v.read('extra'),datetime.fromisoformat(state['started']).date(),log)
        v.write('premium',r)
        state['verified']=now()
        v.write('run',state)
        log(r['screening'])
    finally:
        v.write('calls',api.calls)
if __name__=='__main__':
    import sys,re
    if len(sys.argv)==2 and re.fullmatch(r'\d{8}-\d{6}',sys.argv[1]):resume(sys.argv[1])
