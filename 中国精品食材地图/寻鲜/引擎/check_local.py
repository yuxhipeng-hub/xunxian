"""Hidden desktop test of the installed public delta, including the offline reload command."""
from pathlib import Path
import json,tempfile,time
from unittest.mock import patch
import desktop
from settings import Settings
from local_feeds import load
from local_merge import UPDATE

def exercise():
    manager=Settings()
    expected=load(UPDATE)['stats']
    state={'i':0,'req':None}
    steps=[
        """!!lookup.config && canLookup() &&
            [...document.querySelectorAll('.library-bar button')].map(b=>b.dataset.a).join(',')==='localRefresh,sxNewOnly'""",
        "currentRaw.catalogue.coverage.length===327 && currentRaw.catalogue.localFeed.register.length>100 && new Set(db.products.filter(p=>p.lead?.localFacts).map(p=>p.goods)).size===327",
        """document.querySelector('[data-a=sxTab][data-k=ongoing]').click();seek.tab==='ongoing'&&db.products.some(p=>p.goods==='鸡蛋'&&p.lead?.localFacts)""",
        """document.querySelector('[data-a=sxTab][data-k=evidence]').click();
            document.querySelector('[data-a=reviewSwitch][data-k=monitor]').click();!!document.querySelector('#reviewRows .review-doc')&&document.querySelector('#reviewRows').innerText.includes('队列待查')""",
        """document.querySelector('[data-a=reviewSwitch][data-k=registry]').click();document.querySelector('#reviewRows').innerText.includes('名录')""",
        """document.querySelector('[data-a=reviewSwitch][data-k=localPrices]').click();document.querySelector('#reviewRows').innerText.includes('全国农产品批发均价')""",
        """seek.tab='list';render();window.lastBoard=currentRaw;document.querySelector('[data-a=localRefresh]').click();lookup.running?.readLocal===true""",
        """!lookup.running&&window.lastBoard!==currentRaw&&db.products.filter(p=>p.lead?.localFacts).length>=1000&&!!document.querySelector('[data-a=localRefresh]')""",
        """window.veg=db.products.find(p=>p.lead?.localFacts&&p.goods==='菠菜'&&p.referenceMonths?.length>0);detail(veg.id);
            modal.open&&modal.innerText.includes(veg.name)&&!!modal.querySelector('[data-a=fieldQuote]')""",
        """modal.close();setCategory(['蔬菜']);go('season');view==='season'&&!!$('seasonBody')""",
        """go('mix');view==='mix'&&$('main').innerText.length>30""",
        """go('pick');handleSourcing('Tab','rank');ranking()&&!lookup.running""",
        """handleSourcing('Tab','list');setCategory([]);db.products.some(p=>p.lead?.localFacts&&p.goods==='海葡萄'&&p.name==='长茎葡萄蕨藻')&&
            !db.products.some(p=>p.name==='乌海葡萄'&&p.goods==='海葡萄')""",
        """document.querySelector('[data-a=sxTab][data-k=selling]').click();seek.tab==='selling'&&matched().length>=4500&&new Set(matched().map(p=>p.goods)).size===327""",
        """document.querySelector('[data-a=sxTab][data-k=nutrients]').click();seek.tab==='nutrients'&&matched().length>=1800&&matched().every(p=>p.composition.specific.length)""",
        """window.spinach=db.products.find(p=>p.name==='高青菠菜'&&p.goods==='菠菜');sourceMatches(spinach,'维生素 C')&&sourceMatches(spinach,'VC')&&sourceMatches(spinach,'铁')""",
        """db.products.every(p=>{
            const hasC=nutrientNames(p).some(k=>/维生素C|抗坏血酸/.test(k))
            return ['维生素 C','VC','抗坏血酸'].every(q=>sourceMatches(p,q)===hasC) &&
              (!hasC || /维生素C|抗坏血酸/.test(listingMeasure(p,'VC')))
        })""",
        """listingMeasure(spinach,'菠菜 铁').includes('铁 4.27 mg/100g')&&!sourceMatches(db.products.find(p=>p.goods==='铁观音'&&!nutrientNames(p).includes('铁')),'铁')""",
        """detail(spinach.id);modal.innerText.includes('核心卖点')&&modal.innerText.includes('35.1 mg/100g')&&
             !modal.innerText.includes('32.0mg/100g')&&!modal.querySelector('.profile-feedback')&&!!modal.querySelector('.nutrition-source a')""",
        """modal.querySelector('.nutrition-reference').open=true;
           modal.innerText.includes('品类参考')&&modal.innerText.includes('FDC')&&modal.querySelector('.db').scrollWidth<=modal.querySelector('.db').clientWidth+1""",
        """modal.close();window.onlyGroup=db.products.find(p=>p.composition.reference.length&&!p.composition.specific.length);
            !passFilter(onlyGroup,'nutrients')&&!compositionCompare([spinach,onlyGroup]).some(t=>t[1](onlyGroup))""",
        """!db.products.some(p=>p.composition.specific.some(r=>r.name!==p.name||r.id!==p.id||r.goods!==p.goods||r.kind==='品类参考'))""",
        """db.products.some(p=>p.goods==='鸡蛋'&&p.lead?.localFacts&&market(p).includes('批发价走势')&&!/暂无可用评价|高频反馈|口碑分布/.test(market(p)))""",
        """const ids=new Set(db.products.filter(p=>p.composition.specific.length||p.composition.reference.length).map(p=>p.goods));ids.size===327""",
    ]
    if expected.get('recall'):
        steps.extend([
            """handleSourcing('Tab','list');setCategory([]);const counts=directoryCounts(db.products);
            db.directory.every(row=>row.cultivars.every(n=>counts.get(catalogueKey([...row.path,n]))>0))""",
            """['宫川早生','兴津早生','日南一号','日南１号','稻花香2号','荷兰15号'].every(q=>{
              const path=matchPath(q);return path.length>=3&&db.products.some(p=>inCategory(p,path)&&sourceMatches(p,q)&&p.lead?.dimensions>=2)})""",
            """searchScope('宫川早生');render();window.citrus=matched().find(p=>p.name==='宫川');
            detail(citrus.id);modal.innerText.includes('宫川早生')&&modal.innerText.includes('登记')&&modal.innerText.includes('核心卖点')""",
            """modal.close();setCategory([]);searchScope('东方蜜');render();
            new Set(matched().filter(p=>p.sel.cultivarAliases.includes('东方蜜')).map(p=>p.id)).size===7""",
            """setCategory([]);handleSourcing('Tab','recovered');matched().length===currentRaw.catalogue.discovery.monitor.recall.detailed&&matched().every(p=>p.lead.dimensions)""",
            """handleSourcing('Tab','linkedNames');matched().length>0&&matched().every(p=>!p.lead.dimensions&&p.lead.registerLinks.length)""",
            """const child=matched().find(p=>p.lead.registerLinks[0].id);detail(child.id);
            modal.innerText.includes('关联地方商品')&&modal.innerText.includes(child.lead.registerLinks[0].name)"""
        ])
    if (UPDATE.parent/'专项核验.json.gz').exists():
        steps.extend([
            """modal.close();setCategory([]);handleSourcing('Tab','focus');
            currentRaw.nutrition.focusIds.length===3413 && matched().length>500 && matched().every(p=>p.focusId&&p.lead.dimensions>0)""",
            """handleSourcing('Tab','list');seek.prioritySort='recommended';setCategory(matchPath('杨梅').slice(0,3));render();
            seek.path.length===3 && !!document.querySelector('.feature-number') &&
            [...document.querySelectorAll('.tree-choice[data-k]')].every(a=>JSON.parse(a.dataset.k).length<=3) &&
            matched().some(p=>sellingTraits(p).some(e=>e.kind==='comparison')) &&
            matched().every((p,j,ls)=>j===0||priority(p)<=priority(ls[j-1]))""",
            """db.products.every(p=>!sellingTraits(p).some(r=>r.key==='spec'||/单[果球瓜粒穗]重/.test(r.v))) &&
            db.products.some(p=>sellingTraits(p).some(r=>r.kind==='heritage')) &&
            db.products.some(p=>sellingTraits(p).some(r=>r.kind==='award'))""",
            """seek.prioritySort='nutrient';render();matched().every((p,i,a)=>!i||nutrientNames(a[i-1]).length>=nutrientNames(p).length)"""
        ])
    if Path(__file__).with_name('产区底图.json.gz').is_file():
        steps.extend([
            """setCategory(matchPath('杨梅').slice(0,3));seek.prioritySort='recommended';render();
               const p=matched().find(p=>p.name==='丁旭');showInline('atlas',p.id);
               !!$('regMap')&&regionalData().direct.length>1&&$('inlineInfo').innerText.includes('尚无可定位')""",
            """const r=regionalData().direct.find(x=>x.sel.regions.length===3);window.route=r.sel.regions;
               handleSourcing('RegArea',route[0]);regionalData().trail.length===1&&regionalData().local.every(p=>p.sel.regions[0]===route[0])""",
            """handleSourcing('RegArea',route[1]);handleSourcing('RegArea',route[2]);
               regionalData().local.length>0&&regionalData().selected.sel.regions[2]===route[2]&&!!document.querySelector('.reg-card a')""",
            """handleSourcing('RegZoom','1');seek.scale>1&&$('regCanvas').hasAttribute('transform')""",
            """handleSourcing('RegBack','0');handleSourcing('RegMode','one');!regionalData().trail.length&&seek.scale===1&&regionalData().located.length===0""",
            """handleSourcing('RegMode','goods');closeInline();!$('inlineInfo')&&!!currentRaw.regional.frames['100000']""",
            """setCategory(matchPath('橘子').slice(0,3));render();const p=matched().find(x=>x.name==='兴津蜜桔');
               showInline('atlas',p.id);handleSourcing('RegMode','one');
               regionalData().groups.length===5&&regionalData().located.length===1""",
            """handleSourcing('RegArea','430000');const m=regionalData();
               const ok=m.local.length===1&&m.paths(m.selected)[0]==='430000'&&document.querySelector('.reg-card').innerText.includes('湖南省');
               closeInline();ok"""
        ])
    if load(UPDATE.parent/'专项核验.json.gz',{}).get('revisitIds'):
        steps.extend([
            """setCategory([]);document.querySelector('[data-a=sxTab][data-k=revisited]').click();
            matched().length>=600&&matched().every(p=>p.sel.revisited&&p.lead.dimensions>0)""",
            """const p=matched().find(x=>x.name==='鸡心枣'&&x.goods==='鲜枣');detail(p.id);
            modal.innerText.includes('全红期')&&modal.innerText.includes('442.26')&&modal.innerText.includes('维生素C')""",
            """modal.close();const x=db.products.find(p=>p.goods==='橘子'&&p.name==='十月橘');
            detail(x.id);sourceMatches(x,'砂糖橘')&&modal.innerText.includes('原文关联名称')""",
            """modal.close();const bad=db.products.filter(p=>p.name==='魁绿'&&p.goods==='柿子');
            bad.length>0&&bad.every(p=>p.focusNote&&priority(p)<0)"""
        ])
    if load(UPDATE.parent/'专项核验.json.gz',{}).get('deepIds'):
        steps.extend([
            """setCategory([]);handleSourcing('Tab','list');render();
            document.querySelector('[data-a=sxTab][data-k=deep]').click();
            const ids=new Set(currentRaw.nutrition.deepIds);
            ids.size===2081 && seek.tab==='deep' &&
            matched().length===db.products.filter(p=>ids.has(p.id)&&p.lead?.dimensions>0).length &&
            matched().every(p=>p.sel.deep&&ids.has(p.id)&&p.lead.dimensions>0)""",
            """const p=matched().find(p=>p.name==='斯坦勒'&&p.goods==='西梅');
            !!p&&fieldValue(p,'maturity').includes('法兰西')&& !fieldValue(p,'season')"""
        ])
    if load(UPDATE.parent/'营养统计.json',{}).get('complete'):
        steps.extend([
            """setCategory([]);handleSourcing('Tab','list');render();
            document.querySelector('[data-a=sxTab][data-k=complete]').click();
            matched().length===currentRaw.nutrition.stats.complete&&matched().every(p=>p.sel.integrity===31&&p.composition.specific.length&&fieldValue(p,'season')&&fieldValue(p,'taste')&&p.origin)""",
            """detail(matched()[0].id);!!modal.querySelector('.five-check')&&modal.innerText.includes('选品资料 5/5')""",
            """modal.close();handleSourcing('Tab','outreach');const c=matched().find(p=>p.sel.institutions.some(t=>t.includes('中国农业科学院')));
            detail(c.id);sourceMatches(c,'中国农业科学院')&&!!modal.querySelector('.evidence-extension a')""",
            """modal.close();handleSourcing('Tab','nearComplete');matched().length>0&&matched().every(p=>fieldGaps(p).length===1)""",
            """const c=db.products.find(p=>p.name==='贵蔬泰乐'&&p.goods==='黄瓜');!!c.focusNote&&priority(c)<0&& !passFilter(c,'complete')"""
        ])
        steps.extend([
            """const p=db.products.find(x=>x.name==='海大5号'&&x.goods==='菠萝蜜');p.sel.aliases.includes('947')&&!p.sel.aliases.includes('94F')""",
            """db.products.filter(p=>p.lead&&p.name==='中江土黑猪').length===1 && !db.products.some(p=>p.name==='景泰枸杞'&&fieldValue(p,'spec')?.includes('105g'))"""
        ])
    if load(UPDATE)['feed'].get('outside'):
        steps.extend([
            """setCategory([]);handleSourcing('Tab','comparable');
            matched().length>0 && matched().every(p=>p.lead.dimensions>=3&&!p.focusNote&&sellingTraits(p).length>0)
            && !db.products.some(p=>p.goods==='鳙鱼'&&p.name==='江川大头鱼')""",
            """document.querySelector('[data-a=sxTab][data-k=evidence]').click();
            document.querySelector('[data-a=reviewSwitch][data-k=outside]').click();
            $('reviewFilter').value='江川大头鱼';$('reviewFilter').dispatchEvent(new Event('input',{bubbles:true}));
            const r=document.querySelector('#reviewRows .review-doc');r.scrollIntoView();r.querySelector('details').open=true;
            r.offsetHeight>0&&r.textContent.includes('江川大头鱼')&&r.textContent.includes('大头鲤')&&!!r.querySelector('a')""",
            """$('reviewFilter').value='灰树花';$('reviewFilter').dispatchEvent(new Event('input',{bubbles:true}));
            document.querySelector('#reviewRows .review-doc').textContent.includes('庆元灰树花')""",
            """document.querySelector('[data-a=reviewSwitch][data-k=visits]').click();
            !!document.querySelector('#reviewRows [data-a=detail]')&&!!document.querySelector('#reviewRows a')"""
        ])
    steps.extend([
        """document.querySelector('[data-a=reviewSwitch][data-k=coverage]').click();
           document.querySelectorAll('#reviewRows .layer-table tbody tr').length===327 &&
           !!document.querySelector('.review-mode [data-k=cost]')""",
        """const rows=currentRaw.catalogue.coverage, prefixes=new Set(['[]']);
           for(const {path} of rows)for(let n=1;n<=3;n++)prefixes.add(JSON.stringify(path.slice(0,n)));
           prefixes.size===411&&[...prefixes].every(key=>{
             const path=JSON.parse(key),{spec}=branchPlan(path),fresh=branchPlan(path,true).spec;
             const ids=rows.flatMap((r,i)=>path.every((name,j)=>r.path[j]===name)?[i]:[]);
             return JSON.stringify(ids)===JSON.stringify(spec.partitionIds)&&fullLookup(spec)&&
                 fresh.newOnly&&fresh.partitionIds.length===Math.min(ids.length,8)&&fresh.partitionIds.every(i=>ids.includes(i))
           })""",
        """setCategory(['水果','柑橘','橘子']);
           const buttons=[...document.querySelectorAll('#treeScope .tree-lookup')];
           buttons.length===document.querySelectorAll('#treeScope .tree-choice').length&&buttons.every(b=>
             b.title&&b.previousElementSibling.dataset.k===b.dataset.k&&b.offsetWidth>=24)""",
        """const find=path=>[...document.querySelectorAll('.tree-lookup')].find(b=>b.dataset.k===JSON.stringify(path));
           const ok=[[['蔬菜'],62],[['水果','柑橘'],8],[['水果','柑橘','橙子'],1]].every(([path,n])=>{
             find(path).click();
             const valid=modal.open&&lookup.draft.partitionIds.length===n&&modal.innerText.includes(path.join(' / '));
             modal.close();return valid
           });ok&&!lookup.running&&seek.path.join('/')==='水果/柑橘/橘子'""",
        """dataPanel();const ok=!document.querySelector('[data-a=bridge][data-k=report],[data-a=bridge][data-k=search]')&&
           !!document.querySelector('#nav [data-k=settings]')&&!!document.querySelector('#nav [data-a=data]');
           modal.close();ok""",
        """const spec=branchPlan(['水果','柑橘']).spec;
           const previous=db.products.slice(),ix=previous.findIndex(p=>p.lead&&p.goods==='橘子'&&fieldValue(p,'origin'));
           const row=previous[ix];previous[ix]={...row,layers:{...row.layers,origin:null}};
           previous.splice(previous.findIndex(p=>p.goods==='橙子'&&p.lead),1);
           const report=branchFeedback(spec,previous);
           presentBranchFeedback(report);
           modal.open&&report.added.length===1&&report.updated.length===1&&report.parts.length===8&&
           report.updated[0].id===row.id&&modal.querySelector('.feedback-row').innerText.includes('查看档案')""",
        """modal.querySelector('[data-k=updated]').click();
           const ok=modal.querySelector('.feedback-row').innerText.includes('产地');
           modal.close();document.querySelector('#lookupRail [data-a=sxFeedback]').click();
           ok&&modal.open&&modal.querySelector('[data-k=updated]').getAttribute('aria-pressed')==='true'""",
        """modal.close();handleSourcing('Dismiss','');
           const spec=branchPlan(seek.path).spec;
           presentBranchFeedback(branchFeedback(spec,[],'测试连接失败'));
           const ok=modal.open&&modal.innerText.includes('测试连接失败');
           modal.querySelector('[data-a=sxBranchRetry]').click();
           const confirmed=modal.innerText.includes('按目录检索');modal.close();handleSourcing('Dismiss','');
           ok&&confirmed&&!lookup.running&&seek.path.at(-1)==='橘子'""",
        """window.settingsView={row:$('main').firstElementChild,db,top:$('view').scrollTop,
               theme:document.body.dataset.theme,tree:$('treeScope').scrollTop};
           document.querySelector('#nav [data-a=bridge][data-k=settings]').click();true""",
        """$('settingsPanel').open&&!!$('cfg-area').querySelector('[data-act=add]')&&
           getComputedStyle($('settingsPanel')).backgroundColor===getComputedStyle(modal).backgroundColor""",
        """$('cfg-tabs').querySelector('[data-id=routes]').click();
           const ok=$('cfg-area').querySelectorAll('select').length===3;
           $('cfg-tabs').querySelector('[data-id=privacy]').click();
           $('settingsPanel').querySelector('[data-act=close]').click();
           ok&&!!$('cfg-area').querySelector('[role=switch]')""",
        """!$('settingsPanel').open&&settingsView.db===db&&settingsView.row===$('main').firstElementChild&&
           settingsView.theme===document.body.dataset.theme&&settingsView.top===$('view').scrollTop&&
           settingsView.tree===$('treeScope').scrollTop&&seek.path.at(-1)==='橘子'""",
        '[window.devicePixelRatio,window.innerWidth,window.innerHeight]'
    ])
    start=time.monotonic()
    def check(form,core,status,session):
        i=state['i']
        if time.monotonic()-start>95:raise AssertionError(('timed out',i,status['page']))
        if state['req'] is not None:
            if not state['req'].IsCompleted:return
            out=json.loads(state['req'].Result)
            state['req']=None
            if i==len(steps)-1:
                import ctypes
                u=ctypes.windll.user32
                ratio,width,height=out
                dpi=u.GetDpiForWindow(ctypes.c_void_p(form.Handle.ToInt64())) if hasattr(u,'GetDpiForWindow') else 96
                size=form.ClientSize
                print('DPI',dpi,'web scale',ratio,'pixels',size.Width,size.Height,'CSS',width,height,flush=True)
                out=abs(ratio*96-dpi)<1 and abs(width*ratio-size.Width)<3 and abs(height*ratio-size.Height)<3
            if out is not True:
                if out is False and i in (0,7,len(steps)-4,len(steps)-2):return
                raise AssertionError((i,out))
            print('PASS',i,flush=True)
            state['i']+=1
            if state['i']==len(steps):form.Close()
        elif status['page']=='workbench':
            q=json.dumps(steps[i],ensure_ascii=False)
            state['req']=core.ExecuteScriptAsync('(()=>{try{return eval('+q+')}catch(e){return e.message+" "+String(e.stack).slice(0,200)}})()')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder,patch.object(Settings,'lookup',side_effect=AssertionError('该测试不应触发付费检索')):
        desktop.launch(check=check,settings=manager,user_data=Path(folder)/'webview')
    assert state['i']==len(steps)
    print('PASS local board, filters, bulletin, prices and reload',expected['partitions'])
if __name__=='__main__':exercise()
