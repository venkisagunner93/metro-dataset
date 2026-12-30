"""python3 formats/check.py FILE.json: checks a filled file and lists what is wrong. Tells by itself whether it is a household or a business file.
Needs the .schema.json files and allowed-names.json beside it, and nothing to install.
It checks names, missing cells and ranges. It can't tell whether an answer is a good one.
For homes with lastMet it also shows how soon each need is wanted again. Those are facts about the file, not mistakes."""
import json,sys,math
from collections import Counter
from pathlib import Path
here=Path(__file__).parent
load=lambda f:json.loads(Path(f).read_text(encoding='utf-8'))
IS=dict(object=lambda x:isinstance(x,dict),array=lambda x:isinstance(x,list),string=lambda x:isinstance(x,str),boolean=lambda x:isinstance(x,bool),null=lambda x:x is None,
 number=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x),integer=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and x==int(x))
def look(x,s,at,bad):
    types=s['type'] if isinstance(s['type'],list) else [s['type']]
    if not any(IS[t](x) for t in types):bad.append((at,'is empty' if x is None else f'is {json.dumps(x)[:40]}, must be: {" or ".join(types)}'));return
    if x is None:
        if 'not filled in yet' in s.get('description',''):bad.append((at,'not filled in yet'))
        return
    if 'enum' in s and x not in s['enum']:bad.append((at,f'"{x}" is not an allowed name'))
    if 'minimum' in s and x<s['minimum']:bad.append((at,f'is {x}, below {s["minimum"]}'))
    if 'maximum' in s and x>s['maximum']:bad.append((at,f'is {x}, above {s["maximum"]}'))
    if isinstance(x,dict) and 'properties' in s:
        for k in s['required']:
            if k not in x:bad.append((f'{at}.{k}','is missing'))
        for k,v in x.items():
            if k in s['properties']:look(v,s['properties'][k],f'{at}.{k}',bad)
            else:bad.append((f'{at}.{k}','is not a cell of this format'))
    if isinstance(x,list):
        if len(x)<s.get('minItems',0):bad.append((at,'is empty'))
        if len(x)>s.get('maxItems',len(x)):bad.append((at,f'has {len(x)}, at most {s["maxItems"]}'))
        for i,v in enumerate(x):look(v,s['items'],f'{at}[{i+1}]',bad)
def twice(names,at,bad):
    for k,c in Counter(names).items():
        if c>1:bad.append((at,f'"{k}" is in it {c} times'))
def home(r,at,bad):
    ids=[p['person'] for p in r['people']];twice(ids,f'{at}.people',bad)
    for i,p in enumerate(r['people']):
        here_=f'{at}.people[{i+1}]'
        for k in('partner','parentsInHome','childrenInHome'):
            for o in (p[k] if isinstance(p[k],list) else [p[k]] if p[k] else []):
                if o not in ids or o==p['person']:bad.append((f'{here_}.{k}',f'"{o}" is not another person in this home'))
        for t in('traits','birthTraits'):mixes(p[t],f'{here_}.{t}',bad)
        if abs(sum(p['listening'].values())-100)>1:bad.append((f'{here_}.listening','does not add up to 100'))
    for k in('latestNeeds','labels'):twice([n['need'] for n in r[k]],f'{at}.{k}',bad)
    if 'lastMet' in r:
        ago={n['need']:n['monthsAgo'] for n in r['lastMet']};twice([n['need'] for n in r['lastMet']],f'{at}.lastMet',bad)
        met={n['need'] for n in r['latestNeeds'] if n['met']}
        for k in met:
            if ago.get(k)!=1:bad.append((f'{at}.lastMet',f'"{k}" was met last month, so it must be in it with monthsAgo 1'))
        for k,m in ago.items():
            if m==1 and k not in met:bad.append((f'{at}.lastMet',f'"{k}" has monthsAgo 1, but latestNeeds does not say it was met'))
def waits(rows):
    """How often each need is on the new list, by the months since it was last met. A need that is still on the list and not met is left out: it never went away."""
    known=[r for r in rows if 'lastMet' in r];seen={}
    print(f'\nHow soon a met need is wanted again. {len(known):,} of {len(rows):,} rows have lastMet.')
    if not known:print('  Nothing to show: without lastMet the file does not say how long ago a need was met.');return
    for r in known:
        missed={n['need'] for n in r['latestNeeds'] if not n['met']};now={n['need'] for n in r['labels']}
        for n in r['lastMet']:
            if n['need'] not in missed:seen.setdefault(n['need'],{}).setdefault(n['monthsAgo'],[]).append(n['need'] in now)
    print('  Each wait: months since it was met, how many homes want it now, of how many homes.')
    print('  homes differ = at some wait, some homes want it and others do not. in step = at every wait all homes do the same. too few = no wait has 2 homes.')
    total=Counter()
    for need in sorted(seen):
        w=seen[need];some=[v for v in w.values() if len(v)>1]
        says='too few' if not some else 'homes differ' if any(0<sum(v)<len(v) for v in some) else 'in step';total[says]+=1
        print(f'  {need}: {says}, {len(w)} different wait{"s" if len(w)>1 else ""}. '+', '.join(f'{m}: {sum(v)} of {len(v)}' for m,v in sorted(w.items())))
    print('  In all: '+', '.join(f'{c} {k}' for k,c in total.items()))
def business(r,at,bad,names):
    for k,m in (r['owner'] or {}).items():
        if abs(sum(m.values())-100)>1:bad.append((f'{at}.owner.{k}',f'adds up to {sum(m.values()):.1f}, not 100'))
    sold=r['sells']['name'];o=names['offers'][r['engine']].get(sold)
    if not o:bad.append((f'{at}.sells.name',f'"{sold}" is not something {r["engine"]} sells'));return
    # A factory lists every discipline, 0 is a fine answer. A store lists the ones it uses.
    for k,key,want in(('buys','name',o['inputs']),('hires','discipline',names['skills'] if r['engine']=='sez' else o['skills'])):
        got=[x[key] for x in r[k]];twice(got,f'{at}.{k}',bad)
        if set(got)!=set(want):bad.append((f'{at}.{k}',f'missing: {sorted(set(want)-set(got))}, too many: {sorted(set(got)-set(want))}'))
        if [x[key] for x in r['labels'][k]]!=got:bad.append((f'{at}.labels.{k}',f'must have the same names in the same order as {k}'))
    kept=not(r['engine']=='retail' and sold in names['cannotBeKept'])
    if kept!=(r['sells']['inStock'] is not None):bad.append((f'{at}.sells.inStock','is empty, but it can be kept' if kept else 'must be null, it cannot be kept'))
    for i,x in enumerate(r['buys']):
        if x['inStock'] is None:bad.append((f'{at}.buys[{i+1}].inStock','is empty'))
    if bool(o['inputs'])!=(r['materialsAllow'] is not None):bad.append((f'{at}.materialsAllow','is empty, but it needs materials' if o['inputs'] else 'must be null, it needs no materials'))
    for i,h in enumerate(r['hires']):
        for k in('bestSkill','averageSkill'):
            if (h[k] is None)!=(h['workers']==0):bad.append((f'{at}.hires[{i+1}].{k}','must be null, because nobody works there' if h['workers']==0 else f'is empty, but {h["workers"]} work there'))
        if None not in(h['bestSkill'],h['averageSkill']):
            if h['averageSkill']>h['bestSkill']+.05:bad.append((f'{at}.hires[{i+1}].averageSkill','is above bestSkill'))
            if h['workers']==1 and abs(h['averageSkill']-h['bestSkill'])>.05:bad.append((f'{at}.hires[{i+1}].averageSkill','one worker, so it must equal bestSkill'))
def mixes(traits,at,bad):
    for k,m in traits.items():
        if abs(sum(m.values())-100)>1:bad.append((f'{at}.{k}',f'adds up to {sum(m.values()):.1f}, not 100'))
def check(rows):
    if not isinstance(rows,list) or not rows or not all(isinstance(r,dict) for r in rows):return 'no format',[('the file','must be a list of rows')]
    kind=next((k for k,c in(('household','people'),('business','engine')) if c in rows[0]),None)
    if not kind:return 'no format',[('row 1','has none of the cells people or engine, so the format is unknown')]
    s=load(here/f'{kind}.schema.json')['items'];names=load(here/'allowed-names.json');bad=[]
    key='home' if kind=='household' else 'id'
    for i,r in enumerate(rows):
        at=f'row {i+1}';mine=[];look(r,s,at,mine)
        # The rest only makes sense when every cell is there and of the right kind.
        if all(m=='not filled in yet' or m.startswith('is ') and('below' in m or 'above' in m) for _,m in mine):
            business(r,at,mine,names) if kind=='business' else home(r,at,mine)
        bad+=mine
    twice([str(r[key]) for r in rows if key in r],key,bad)
    return kind,bad
if __name__=='__main__':
    if len(sys.argv)!=2:sys.exit(__doc__)
    try:rows=load(sys.argv[1])
    except (OSError,ValueError) as e:sys.exit(f"Can't read the file: {e}")
    kind,bad=check(rows)
    print(f'{len(rows) if isinstance(rows,list) else 0:,} rows, format: {kind}')
    if not bad:
        print('No mistakes found.')
        if kind=='household':waits(rows)
        sys.exit(0)
    rows_with=len({at.split('.')[0] for at,_ in bad if at.startswith('row ')})
    print(f'{len(bad):,} mistakes, in {rows_with:,} rows. The first 50:')
    for at,m in bad[:50]:print(f'  {at}: {m}')
    sys.exit(1)
