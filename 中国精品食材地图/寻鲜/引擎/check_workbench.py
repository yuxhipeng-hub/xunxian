"""Hidden WebView2 regression. Isolated keys, browser profile and mock providers, no network."""
from pathlib import Path
import json
import tempfile
import time
from unittest.mock import patch

import desktop
from test_workbench_search import Fixture, Clock, SEASON, SCORES, PREF, ADDRESS, QUALITY, SHIPPING


def exercise(directory):
    f=Fixture(directory)
    state={'i':0,'req':None}
    steps=[
        ('workbench',"""lookup.config&&canLookup()&&db.products.length===3&&!db.demo&&!!document.querySelector('[data-a=sxRequest]')"""),
        ('workbench',"""setCategory(['水果','浆果','草莓','建德粉霞']);window.pid=db.products.find(p=>p.sel.cv==='建德粉霞').id;
           local.notes=[{id:pid,text:'内部隔离备注'}];noteDrafts.set(pid,'草稿不可丢失');local.stars=[pid];persist();
           document.querySelector('[data-a=toMarket]').click();document.querySelector('#inlineInfo [data-a=sxSupplement]').click();
           modal.open && lookup.draft.section==='market'&&lookup.draft.productId===pid"""),
        ('workbench',"""$('lookupAuto').checked=true;document.querySelector('[data-a=sxLookupRun]').click();!!lookup.running"""),
        ('workbench',"""!lookup.running&&currentRaw.lookups.length===1&&latest(byId(pid))===27&&!!$('inlineInfo')&&
            $('inlineInfo').textContent.includes('批发价走势')&&!/高频反馈|口碑分布|暂无可用评价|20 条样本/.test($('inlineInfo').textContent)&&local.notes[0].text==='内部隔离备注'&&noteDrafts.has(pid)&&local.stars.includes(pid)"""),
        ('workbench',"""document.querySelector('[data-a=go][data-k=season]').click();view==='season'&&lookup.auto"""),
        ('workbench',"""!lookup.running&&currentRaw.lookups.length===2&&byId(pid).sel.peakOk&&byId(pid).sel.area.precision==='基地'&&
           $('seasonBody').innerText.includes('最佳赏味')&&seek.path[3]==='建德粉霞'"""),
        ('workbench',"""queueLookup();$('lookupRail').textContent.includes('补充 1 款')"""),
        ('workbench',"""currentRaw.lookups.length===2&&!lookup.running"""),
        ('workbench',"""handleSourcing('StopAuto','');go('pick');handleSourcing('Tab','rank');seek.tags=['清甜'];render();
            startLookup();document.querySelector('[data-a=sxLookupRun]').click();!!lookup.running"""),
        ('workbench',"""!lookup.running&&currentRaw.lookups.length===3&&rankedData(findForRank(),cvKey).ranked.length===1&&
            !!document.querySelector('.sx-score')&&byId(pid).q.brix===12.6"""),
        ('workbench',"""local.bundles=[{id:'fixture',name:'模拟组合',target:'2026-12-17',items:[{id:pid,kg:2}]}];go('mix');
            document.querySelector('[data-a=sxSupplement]').click();document.querySelector('[data-a=sxLookupRun]').click();!!lookup.running"""),
        ('workbench',"""!lookup.running&&currentRaw.lookups.length===4&&view==='mix'&&$('main').innerText.includes('78.00')&&byId(pid).cost===39"""),
        ('workbench',"""$('lookupRail').querySelector('[data-a=sxFindings]').click();modal.open&&!!modal.querySelector('a')&&modal.innerText.includes('已回填')"""),
        ('workbench',"""modal.close();go('pick');startLookup();document.querySelector('[data-a=sxLookupRun]').click();!!lookup.running"""),
        ('workbench',"""!lookup.running&&lookup.error.length>0&&currentRaw.lookups.length===4&&byId(pid).cost===39&&noteDrafts.has(pid)"""),
        ('workbench',"""window.beforeSettings={db,row:$('main').firstElementChild,revision:lookup.config.revision};
            document.querySelector('#nav [data-a=bridge][data-k=settings]').click();true"""),
        ('workbench',"""$('settingsPanel').open&&!!$('cfg-area').querySelector('[data-act=edit]')"""),
        ('workbench',"""$('cfg-tabs').querySelector('[data-id=routes]').click();
            $('cfg-area').querySelector('[data-act=bind]').click();true"""),
        ('workbench',"""$('cfg-status').textContent.includes('已保存任务分配')"""),
        ('workbench',"""$('settingsPanel').querySelector('[data-act=close]').click();true"""),
        ('workbench',"""!$('settingsPanel').open&&beforeSettings.db===db&&beforeSettings.row===$('main').firstElementChild&&
            lookup.config.revision===beforeSettings.revision+1&&noteDrafts.get(pid)==='草稿不可丢失'&&
            canLookup()&&db.products.some(p=>p.cost===39&&p.sel.peakOk)&&currentRaw.lookups.length===4"""),
        ('workbench',"""document.querySelector('[data-a=sxTab][data-k=evidence]').click();
            document.querySelectorAll('.review-quote').length===1&&!!document.querySelector('.review-doc a')"""),
        ('workbench',"""$('reviewFilter').value='未收录内容';$('reviewFilter').dispatchEvent(new Event('input',{bubbles:true}));
            !document.querySelector('.review-doc')&&$('reviewRows').innerText.includes('暂无匹配')"""),
        ('workbench',"""document.querySelector('[data-a=reviewSwitch][data-k=pages]').click();
            document.querySelector('[data-a=sxReviewDoc]').click();!!reviewDoc&&!!document.querySelector('.review-quote')"""),
        ('workbench',"""document.querySelector('[data-a=reviewSwitch][data-k=cost]').click();
            $('reviewRows').innerText.includes('本轮实际检索词')&&currentRaw.lookups.length===4&&!lookup.running""")
    ]
    start=time.monotonic()
    def check(form,core,status,manager):
        i=state['i']
        if time.monotonic()-start>35:
            raise AssertionError(f'Timeout on step {i}, page {status["page"]}, calls {len(f.calls)}, lookup history {len(manager.history)}')
        if state['req'] is not None:
            if not state['req'].IsCompleted:
                return
            result=json.loads(state['req'].Result)
            state['req']=None
            if result is not True:
                if i in (0,3,5,9,11,14,16,18,20) and result is False:
                    return
                raise AssertionError((i,result))
            print(f'WebView {i} OK',flush=True)
            if i==3:f.lines=[SEASON,ADDRESS]
            if i==6:state['delay']=time.monotonic()+1.5
            if i==7:f.lines=[PREF,SCORES,QUALITY]
            if i==9:f.lines=[SHIPPING]
            if i==12:f.fail=True
            state['i']+=1
            if i==len(steps)-1:
                form.Close()
            return
        if time.monotonic()<state.get('delay',0) or status['page']!=steps[i][0]:
            return
        state['req']=core.ExecuteScriptAsync(steps[i][1])
    with patch('settings.datetime',Clock),patch('buyer_data.datetime',Clock):
        desktop.launch(check=check,settings=f.manager,user_data=Path(directory)/'WebView')
    assert state['i']==len(steps)
    assert '内部隔离备注' not in str(f.calls)
    print('PASS: automatic lookup, debounce, market, calendar, ranking, bundle, private edits, rollback, restore and evidence review')


if __name__=='__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        exercise(folder)
