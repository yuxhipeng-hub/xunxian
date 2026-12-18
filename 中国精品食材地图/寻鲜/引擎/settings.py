"""Desktop commands. Only an explicit test or confirmed public search may use the network."""
from copy import deepcopy
from datetime import datetime
import json
import gzip
from pathlib import Path
import time
from providers import ApiError,Gateway,TYPES,ROLES,send,validate_profile,SENSITIVE
from vault import Vault
import explore
import reputation
import buyer_data
import workbench_search


def directory_ids(path,request):
    from catalog_scan import DIRECTORY
    ids=[i for i,r in enumerate(DIRECTORY) if r['path'][:len(path)]==path]
    if len(path)>3 or not ids:raise ApiError('分区不存在。')
    if 'partitionIds' in request and request['partitionIds']!=ids:
        raise ApiError('目录范围已变化，请重新选择检索分区。')
    return ids


class Settings:
    def __init__(self,vault=None,transport=send):
        self.vault=vault or Vault()
        self.transport=transport
        self.config=self.vault.read('connections')
        if self.config is None:
            self.config={'enabled':False,'profiles':[],'routes':{k:'' for k in ROLES},'revision':0}
        self.last=self.vault.read('last')
        self.history=self.vault.read('board') or []
        # A fresh desktop can browse the bundled public snapshot with no network or keys.
        self.bundled=False
        source=Path(__file__).with_name('公开基础库.json.gz')
        if vault is None and not self.history and source.is_file():
            with gzip.open(source,'rt',encoding='utf8') as stream:
                self.history=[json.load(stream)]
            self.bundled=True
        self._before_overlay=None
        self.public_nutrition=None
        if vault is None and self.history:
            self.apply_public_updates()

    def apply_public_updates(self):
        # Monitor runs only publish public deltas. The encrypted vault remains owned by the user.
        from local_merge import UPDATE,HOME,amend_projection,load
        from catalog_db import installed,read_pair
        pair=read_pair() if installed() else None
        try:delta=pair[1] if pair else load(UPDATE)
        except (OSError,ValueError,EOFError):delta=load(HOME/'上次增补.json.gz')
        if not delta or delta.get('schema')!=1:return
        try:
            progress=load(HOME/'运行进度.json',{})
            if progress.get('最近心跳'):
                delta['stats']['progress']={k:progress[k] for k in ('最近心跳','已尝试','本轮待查','分区待核','状态','读取失败') if k in progress}
        except (OSError,ValueError):pass
        idx=next((i for i in reversed(range(len(self.history))) if self.history[i].get('catalogue',{}).get('discovery')),None)
        if idx is None:return
        original=self.history
        self.history=list(original)
        self.history[idx]=deepcopy(original[idx])
        amend_projection(self.history[idx]['catalogue'],delta)
        self.public_nutrition=pair[2] if pair else None
        self._before_overlay=[] if self.bundled else original

    def latest(self):
        return max([v for v in (self.last,*self.history[-1:]) if v],key=lambda v:v['generated'],default=None)

    def board_state(self):
        routes=self.config['routes']
        labels={p['id']:p['label'] for p in self.config['profiles']}
        return dict(enabled=self.config['enabled'],revision=self.config['revision'],
                    services=[labels.get(routes.get(r),'') for r in ROLES])

    def lookup(self,data,columns,progress):
        if (not isinstance(data,dict) or data.get('confirmed') is not True
            or data.get('revision')!=self.config['revision']):
            raise ApiError('请确认当前检索范围和服务设置。')
        profiles={p['id']:p for p in self.config['profiles']}
        if not all(self.config['routes'].get(r) in profiles for r in ROLES):
            raise ApiError('请先在设置中分配模型、搜索和正文抓取服务。')
        gateway=self._gateway({r:profiles[self.config['routes'][r]] for r in ROLES})
        today=datetime.now(explore.CST).date()
        current=buyer_data.payload(columns,self.last,today,history=self.history)
        focus=workbench_search.Focus(data.get('request'),current['products'],today)
        gateway.guard(focus.task)
        request=data['request']
        if 'partitionIds' in request:
            path=focus.scope['path']
            if (focus.route!='pick' or focus.scope.get('productId') or request.get('detailMode')
                or focus.scope['query']!=(path[-1] if path else '全部食材')
                or (request.get('newOnly') is True)==(data.get('fullCatalog') is True)
                or not isinstance(request['partitionIds'],list)
                or not all(type(i) is int for i in request['partitionIds'])):
                raise ApiError('检索方式和目录范围不匹配，请重新选择。')
        if request.get('newOnly') is True:
            from new_arrivals import refresh
            if focus.route!='pick' or focus.scope.get('productId') or data.get('request',{}).get('detailMode'):
                raise ApiError('请在选品目录中查新品。')
            report=refresh(self,gateway,focus.scope['path'],progress,expected=request.get('partitionIds'))
        elif data.get('request',{}).get('detailMode') is True:
            from harvest_target import single
            if not focus.scope.get('productId') or focus.route!='pick':raise ApiError('请选中要补查的品种档案。')
            report=single(self,focus.scope['productId'],progress,gateway)
        elif data.get('fullCatalog') is True and (focus.global_search or focus.route=='pick'):
            from harvest import Pass
            from harvest_extract import extract
            from harvest_follow import follow
            from harvest_publish import finish
            path=focus.scope['path']
            if (not path and not focus.global_search) or len(path)>3 or focus.scope.get('productId'):raise ApiError('仅支持目录深查。')
            ids=directory_ids(path,request)
            gateway.limits=dict(gateway.limits)
            job=Pass.start(self,ids,gateway,progress)
            job.save(scope=path)
            job.acquire()
            extract(job)
            follow(job)
            report=finish(job,with_details=True)
        else:
            report=explore.research(gateway,focus.task,today,progress,focus=focus)
        if gateway.blocked or (report['errors'] and not report.get('catalogue') and not report['targets'] and not report['citations']):
            raise ApiError('本次检索未完成，已保留原有资料。')
        if any(k in json.dumps(report,ensure_ascii=False) for k in gateway._keys):
            raise ApiError('接口响应含疑似密钥，已丢弃。')
        history=self.merged(report)
        board,points=buyer_data.snapshot(columns,self.last,today,history=history,public_nutrition=self.public_nutrition)
        expected=self._before_overlay if self._before_overlay is not None else ([] if self.bundled else self.history)
        if (self.vault.read('board') or [])!=expected:raise ApiError('资料在其他窗口更新过，已保留新版，请重新打开工作台。')
        self.vault.write('board',history)
        self.bundled=False
        self._before_overlay=None
        self.history=history
        return dict(board=board,points=points)

    def merged(self,report):
        # Keep the latest full scan across many narrow supplements.
        base=next((r for r in reversed(self.history) if r.get('catalogue')),None)
        recent=[r for r in self.history if not r.get('catalogue')]
        if base and not report.get('catalogue'):
            return sorted([base,*recent[-14:]],key=lambda r:r['generated'])+[report]
        return [*recent[-15:],report]

    def state(self):
        return {'profiles':[{k:p[k] for k in ('id','label','url','model','kind','jsonMode')} |
                            {'hasKey':bool(p['key'])} for p in self.config['profiles']],
                'types':TYPES,'routes':self.config['routes'].copy(),
                'revision':self.config['revision'],'enabled':self.config['enabled'],
                'last':self.latest()['generated'] if self.latest() else '',
                'sellingTags':list(reputation.TAGS),'defaultTask':explore.DEFAULT}

    def _commit(self,cfg):
        cfg['revision']+=1
        self.vault.write('connections',cfg)
        self.config=cfg
        return self.state()

    def _gateway(self,bindings):
        if not self.config['enabled'] and any(b['kind']!='local' for b in bindings.values()):
            raise ApiError('外部 API 已关闭，请先在设置中开启。')
        gateway=Gateway(bindings,self.transport)
        gateway._keys.update(p['key'] for p in self.config['profiles'] if p['key'])
        return gateway

    def handle(self,cmd,data,progress=lambda s:None):
        if cmd=='state':
            return self.state()
        if not isinstance(data,dict) or data.get('revision')!=self.config['revision']:
            raise ApiError('设置已更新，请重新打开此页。')
        cfg=deepcopy(self.config)
        items=cfg['profiles']
        profiles={p['id']:p for p in items}
        selected=profiles.get(data.get('id'))
        if cmd=='enable':
            cfg['enabled']=data.get('enabled') is True
            return self._commit(cfg)
        if cmd=='save':
            if data.get('id') and not selected:
                raise ApiError('要修改的连接已不存在。')
            p=validate_profile(data,selected)
            for other in items:
                if other!=selected and other['label'].casefold()==p['label'].casefold():
                    raise ApiError('已有同名连接，请换一个名称。')
                if other['key'] and any(other['key'] in p[k] for k in ('url','model','label')):
                    raise ApiError('密钥只能保存在密钥栏。')
            if not selected:
                items.append(p)
            elif selected['kind']!=p['kind'] or selected['url']!=p['url']:
                items[items.index(selected)]=p
                for role in ROLES:
                    if cfg['routes'][role]==p['id']:
                        cfg['routes'][role]=''
            else:
                items[items.index(selected)]=p
            return self._commit(cfg)
        if cmd in ('test','delete','assign') and not selected:
            raise ApiError('请选择已保存的连接。')
        if cmd=='delete':
            items.remove(selected)
            for role in ROLES:
                if cfg['routes'][role]==selected['id']:
                    cfg['routes'][role]=''
            return self._commit(cfg)
        if cmd=='assign':
            for role in TYPES[selected['kind']]['roles']:
                cfg['routes'][role]=selected['id']
            return self._commit(cfg)
        if cmd=='bind':
            routes=data.get('routes',{})
            for role in ROLES:
                key=routes.get(role,'')
                if key and (key not in profiles or role not in TYPES[profiles[key]['kind']]['roles']):
                    raise ApiError('该连接不支持选定的任务。')
                cfg['routes'][role]=key or ''
            return self._commit(cfg)
        if cmd=='test':
            if data.get('confirmed') is not True:
                raise ApiError('请先确认测试。')
            g=self._gateway({r:selected for r in TYPES[selected['kind']]['roles']})
            start=time.monotonic()
            checks=[]
            for r in g.bindings:
                try:
                    if r=='chat':
                        answer=g.ask('请原样输出 JSON 对象 {"ok":true}。',{'test':'ping'},tokens=128)
                        if answer.get('ok') is not True:
                            raise ApiError('连接成功，但未返回指定 JSON。')
                    elif r=='search':
                        g.search('时令水果')
                    else:
                        g.fetch('https://www.moa.gov.cn/')
                    checks.append(dict(role=r,ok=True,message='正常'))
                except ApiError as e:
                    checks.append(dict(role=r,ok=False,message=str(e)))
            return dict(checks=checks,seconds=round(time.monotonic()-start,2))
        if cmd=='search':
            if data.get('confirmed') is not True:
                raise ApiError('请先核对要发送的公开需求。')
            if not all(cfg['routes'].get(r) in profiles for r in ROLES):
                raise ApiError('请先在设置中为三项任务选择连接。')
            bindings={r:profiles[cfg['routes'][r]] for r in ROLES}
            gateway=self._gateway(bindings)
            query=data.get('task','')
            gateway.guard(query)
            note=data.get('note','').strip()
            if len(note)>1200 or any(k in note for k in gateway._keys):
                raise ApiError('备注过长或包含已保存的密钥。')
            result=explore.research(gateway,query,datetime.now(explore.CST).date(),progress)
            if any(key in json.dumps(result,ensure_ascii=False) for key in gateway._keys):
                raise ApiError('结果含疑似密钥，未保存。')
            if gateway.blocked or result['errors'] and not result['targets'] and not any(d['status']=='已读正文' for d in result['docs']):
                raise ApiError('接口未完成任务，保留上次结果。')
            result['privateNote']=note
            result['services']={r:b['label'] for r,b in bindings.items()}
            self.vault.write('last',result)
            self.last=result
            return self.state()
        if cmd=='forget':
            self.vault.forget_result()
            self.last=None
            self.history=[]
            return self.state()
        raise ApiError('未知操作。')
