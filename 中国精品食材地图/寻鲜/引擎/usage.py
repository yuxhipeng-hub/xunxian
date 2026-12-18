"""DeepSeek Flash price estimate in CNY at the 2026-12-17 tariff, excluding holiday overrides."""
from decimal import Decimal

def estimate(calls,peak):
    chats=[c for c in calls if c['kind']=='chat' and c['ok']]
    total={k:sum(c[k] for c in chats) for k in ('prompt_tokens','completion_tokens','total_tokens','prompt_cache_hit_tokens','prompt_cache_miss_tokens')}
    counts={r:sum(c.get('billable',False) for c in calls if c['kind']==r) for r in ('search','fetch')}
    model=(total['prompt_cache_hit_tokens']*Decimal('0.04')+total['prompt_cache_miss_tokens']*2+total['completion_tokens']*8)/1000000
    if not peak:
        model/=2
    web=sum(counts.values())*Decimal('0.005')
    return dict(**total,modelCalls=len(chats),**counts,modelCNY=str(model),webCNY=str(web),estimatedCNY=str(model+web))


