"""Private, offline comparisons only. Presence is scoped to visible rows."""
import re

def structures(results):
    for group,keys,fields in [
        ('catalog',('ns','rel'),('kind','readable','rls','cols','indexes','fks')),
        ('structure',('ns','rel','col'),('typ','nullable'))]:
        sides=[]
        for side in ('old','new'):
            rows=results.get(side+'.'+group,[])
            index={tuple(r[k] for k in keys):tuple(r[f] for f in fields) for r in rows}
            if len(rows)!=len(index):raise ValueError('duplicate structure')
            sides.append(index)
        left,right=sides
        for key in sorted(left.keys()|right.keys()):
            if key not in left or key not in right:
                yield group,key,'VISIBILITY_UNKNOWN',()
            else:
                changes=tuple(f for f,a,b in zip(fields,left[key],right[key]) if a!=b)
                yield group,key,'DIFF' if changes else 'VISIBLE_FIELDS_MATCH',changes

def content(a,b):
    if a.get('key') and a['key']==b.get('key') and a.get('generation')!=b.get('generation'):
        return 'SEPARATE_GENERATIONS'
    if not a.get('source') or a['source']!=b.get('source'):
        return 'UNKNOWN'
    if not all(re.fullmatch('[0-9a-f]{64}',r.get('sha256') or '') for r in (a,b)):
        return 'UNKNOWN'
    return 'BYTE_MATCH_ONLY' if a['sha256']==b['sha256'] else 'DIFF'
