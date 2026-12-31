"""Offline path/method comparison. Pass a local OpenAPI JSON file."""
import json, re, sys
from pathlib import Path
def norm(p):
    return re.sub(r'\{[^/{}]+\}', '{}',p.rstrip('/'))
def missing(doc):
    actual={(m.upper(),norm(p)) for p,row in doc['paths'].items() for m in row}
    return [s for s in Path(__file__).with_name('routes.txt').read_text().splitlines()
            if s and (s.split()[0],norm(s.split()[1])) not in actual]
if __name__=='__main__':
    errors=missing(json.loads(Path(sys.argv[1]).read_text()))
    print('Missing operations:',len(errors),*errors,sep='\n')
    sys.exit(bool(errors))
