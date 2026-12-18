"""Read-only local smoke test for the latest paid snapshot. Uses a temporary WebView2 profile."""
import json,time,tempfile
from pathlib import Path
from settings import Settings
import desktop

def run():
    def offline(*args):raise AssertionError('No network permitted')
    manager=Settings(transport=offline)
    count=len(manager.history[-1]['catalogue']['products'])
    steps=[
      "currentRaw.catalogue&&lookup.config&&db.products.filter(p=>p.layers&&!p.lead).length==="+str(count),
      """const choose=document.querySelector('[data-a=sxTab][data-k=reference]');choose.click();matched().length===currentRaw.catalogue.counts.items&&document.querySelectorAll('.layered').length===Math.min(matched().length,60)""",
      """window.item=db.products.find(p=>p.layers&&p.market.series.length>1&&p.sel.coord&&fieldValue(p,'taste')&&p.referenceMonths.length); detail(item.id);modal.open&&!!modal.querySelector('.layer-summary')""",
      """modal.querySelector('[data-a=fieldQuote]').click();!!modal.querySelector('.layer-text a')""",
      """modal.close();setCategory(item.sel.path);showInline('market',item.id);!!$('inlineInfo')&&$('inlineInfo').innerText.includes('批发价走势')""",
      """showInline('atlas',item.id,true);!!document.querySelector('#geoSurface .sx-pin')""",
      """go('season');!!document.querySelector('button.refmonth')""",
      """go('pick');handleSourcing('Tab','rank');!!document.querySelector('.sx-miss')""",
      """handle('reviewSwitch','audience');document.querySelectorAll('.review-doc').length===currentRaw.catalogue.audience.length""",
      """handle('reviewSwitch','coverage');document.querySelectorAll('.layer-table tbody tr').length===327""",
      """handle('reviewSwitch','cost');$('reviewRows').innerText.includes('费用估算')""",
      """handle('reviewSwitch','quotes');document.querySelectorAll('.review-quote').length>0&&document.querySelectorAll('.review-quote').length<=latestReview().sources.length""",
      """handle('reviewSwitch','pages');document.querySelectorAll('.review-doc').length===Math.min(latestReview().pages.length,45)""",
      """go('mix');editPlan(null,[item.id]);modal.open&&!!$('ingredients')""",
      """modal.close();go('pick');handleSourcing('Tab','list');setCategory([]);startLookup();modal.innerText.includes('327')&&lookup.draft.query==='全部食材'&&!lookup.running"""
    ]
    if manager.history[-1]['catalogue'].get('discovery'):
        steps.extend([
          """modal.close();searchScope('佛见喜');render();matched().some(p=>p.lead&&p.origin==='茅山后村')""",
          """searchScope('云南红梨');render();['美人酥','满天红','彩云红'].every(n=>matched().some(p=>p.name===n))""",
          """setCategory(['水果']);startLookup();fullLookup(lookup.draft)&&!lookup.running""",
        ])
    i=0
    req=None
    start=time.monotonic()
    def check(form,core,status,mgr):
        nonlocal i,req
        if time.monotonic()-start>60:raise AssertionError(('timeout',i))
        if req is None:
            expr,last=steps[i].rsplit(';',1) if ';' in steps[i] else ('',steps[i])
            cmd="(()=>{try{"+expr+";return !!("+last+")}catch(e){return [e.message,e.stack]}})()"
            req=core.ExecuteScriptAsync(cmd)
            return
        if not req.IsCompleted:return
        result=json.loads(req.Result)
        req=None
        if i==0 and not result:return
        assert result is True,(i,str(result)[:400])
        print('WebView2',i,'OK',flush=True)
        i+=1
        if i==len(steps):form.Close()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as path:
        desktop.launch(check=check,settings=manager,user_data=Path(path)/'WebView')
    assert i==len(steps)
if __name__=='__main__':run()
