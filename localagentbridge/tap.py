"""Conservative TAP handling. Only the exact zero-skip summary is exempt."""
import re

def incomplete(argv,output):
    node=argv[:2] in (['node','--test'],['npm','test'])
    if node:
        for field in ('tests','pass','fail','cancelled','skipped','todo'):
            counts=re.findall(r'^# '+field+r' ([0-9]+)\r?$',output,re.M)
            if len(counts)!=1 or len(counts[0])>10:
                return True
            n=int(counts[0])
            if field=='tests':
                total=n
                if not n:return True
            elif field=='pass':
                if n!=total:return True
            elif n:return True
        output=re.sub(r'^# todo 0\r?$','',output,flags=re.M)
        if re.search(r'#\s*(?:SKIP|TODO)\b',output,re.I):
            return True
        output=re.sub(r'^# skipped 0\r?$','',output,flags=re.M)
    return bool(re.search(r'\b(?:[1-9][0-9]* skipped|SKIPPED|no tests ran)\b',output,re.I))
