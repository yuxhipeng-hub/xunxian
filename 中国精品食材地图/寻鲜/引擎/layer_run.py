"""Run the catalogue stages within one gateway and one cost ledger."""
from datetime import datetime,timedelta
from catalog_scan import (run_search,full_api,plan,log,now,CST,DIRECTORY,Vault,LIMITS,estimate)
from layer_evidence import prepare,analyze
from providers import ApiError

def follow(entries,api,today,progress):
    result=[]
    pool=prepare(entries)
    rare={'荞麦粉':'"荞麦粉" 加工 食品 风味','淮山干':'"淮山干" 山药干 制作 口感'}
    for i,rows in sorted(pool.items(),key=lambda x:len(x[1])):
        cat,sub,name=DIRECTORY[i]['path']
        if name in rare or len(rows)<5 or not any(r['direct'] for r in rows):
            result.append(dict(layer='补查',ids=[i],query=rare.get(name,f'"{name}" {sub} 具体特点 口感 产地')))
    for i,rows in pool.items():
        cat,sub,name=DIRECTORY[i]['path']
        if cat in ('水果','蔬菜','水产海鲜','食用菌') and not any('season' in r['kinds'] for r in rows):
            if not any(i in j['ids'] for j in result):
                result.append(dict(layer='补查',ids=[i],query=f'{name} 几月到几月 应季 上市季节 主产地'))
    supplement=[dict(layer='核样',ids=[i],query=f'{r["path"][2]} 果园 品种 采摘 口感 农场 after:{today-timedelta(days=14)}')
                for i,r in enumerate(DIRECTORY) if r['path'][2] in ('橘子','橙子','草莓','苹果','柚子','冬枣')]
    jobs=(supplement+result)[:min(64,max(0,LIMITS['search']-len(api.calls)-3))]
    progress(f'针对性补查 {len(jobs)} 组')
    return run_search(api,jobs,today,progress)

def catalogue_run(api,today,progress):
    from layer_project import assemble
    from layer_verify import verify
    started=now()
    jobs=plan(today)
    entries=run_search(api,jobs,today,progress)
    if api.blocked:raise ApiError(api.blocked)
    entries+=follow(entries,api,today,progress)
    pool=prepare(entries)
    choices=analyze(api,pool,progress)
    if api.blocked:raise ApiError(api.blocked)
    r=verify(api,entries,today,progress)
    if api.blocked:raise ApiError(api.blocked)
    return assemble(entries,pool,choices,r,started)

def resume(tag):
    from settings import Settings
    s=Settings()
    private=Vault(s.vault.path/tag)
    state=private.read('run')
    if not state or 'searched' not in state or state.get('extracting') or state['revision']!=s.config['revision']:
        raise ApiError('当前批次未就绪或已执行提取。')
    state['extracting']=now()
    private.write('run',state)
    api=full_api(s)
    api.calls=private.read('calls')
    entries=[private.read(str(i)) for i in range(state['jobs'])]
    today=datetime.fromisoformat(state['started']).date()
    extra=follow(entries,api,today,log)
    private.write('extra',extra)
    private.write('calls',api.calls)
    items=prepare(entries+extra)
    log(f'已选段 {sum(bool(r) for r in items.values())} 个分区')
    private.write('selected',{i:[dict(**{k:v for k,v in r.items() if k!="doc"},doc={k:v for k,v in r['doc'].items() if k!="text"}) for r in rr] for i,rr in items.items()})
    def save(n,val):
        private.write('batch'+str(n),val)
        private.write('calls',api.calls)
    out=analyze(api,items,log,save)
    private.write('predictions',out)
    private.write('calls',api.calls)
    state['extracted']=now()
    private.write('run',state)
    log(estimate(api.calls,True))
if __name__=='__main__':
    import sys
    if len(sys.argv)==2 and __import__('re').fullmatch(r'\d{8}-\d{6}',sys.argv[1]):resume(sys.argv[1])
