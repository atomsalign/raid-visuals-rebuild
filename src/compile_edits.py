#!/usr/bin/env python3
"""Turns the mod's YAML edits into edits.txt, the simple list the rebuild tool reads.
usage: compile_edits.py <raid visuals mod folder> <edits.txt> [folder with extra edits]"""
import sys,glob,os,struct,yaml
root,out=sys.argv[1:3]; extra=sys.argv[3] if len(sys.argv)>3 else None; L=[]; skipped=[]
schema={os.path.basename(p)[:-5].lower():{n.lower():i for i,n in enumerate(yaml.safe_load(open(p,encoding='utf8'))['fields'])} for p in glob.glob(root+'/schema/*.yaml')}
class Ld(yaml.SafeLoader): pass
def mp(l,node):  # duplicate table names in one file are all kept, in order
    return [(l.construct_object(k,deep=True),l.construct_object(v,deep=True)) for k,v in node.value]
Ld.add_constructor('tag:yaml.org,2002:map',mp)
for p in sorted(glob.glob(root+'/patches/*.y*ml'))+(sorted(glob.glob(extra+'/*.y*ml')) if extra else []):
    L.append('# '+os.path.basename(p))
    for doc in yaml.load_all(open(p,encoding='utf8'),Ld):
        for table,changes in doc or []:
            if not changes: continue
            t=table.lower()
            for c in changes:
                c=dict(c); f=[]
                for k,v in c['values']:
                    k=str(k); i=int(k) if k.isdigit() else schema[t].get(k.lower())
                    if i is None: sys.exit(f'unknown field {k} in {table} ({p})')
                    if isinstance(v,bool): v=int(v)
                    if isinstance(v,float): f.append(f"{i}={struct.unpack('<I',struct.pack('<f',v))[0]}")
                    elif isinstance(v,int):
                        if v<0: skipped.append((p,table,k,v)); continue   # upstream tool ignores these too
                        f.append(f'{i}={v}')
                    else:
                        assert '\t' not in v and '\n' not in v; f.append(f'{i}:{v}')
                key=c.get('key')
                L.append('\t'.join([{'update':'U','insert':'I','copy':'C'}[c['type']],table,str(-1 if key is None else key)]+f))
open(out,'w',encoding='utf8',newline='\n').write('\n'.join(L)+'\n')
print(sum(l[0] in'UIC' for l in L),'edits; skipped:',skipped)
