import copy, json, re
from . import chain_check as c
t=open("/Users/elroy.quan/Repositories/commerce-ux-rate-plan-selection-mfe/contract/mfe-test-shell.config.json").read()
def samples(key):
    m=re.search(r'"%s"\s*:\s*\{\s*"payloadSamples"\s*:\s*\[(.*?)\]'%key,t,re.S)
    return re.findall(r'"name"\s*:\s*"([^"]+)"\s*,\s*"payload"\s*:\s*"([^"]+)"',m.group(1))
chs=[x[1] for x in samples("channelId")]+["CPMS_CHANNELORGCODE_04517","CPMS_CHANNELORGCODE_00032"]
cats=samples("customerCategoryId")
cap=json.load(open(c.CAPTURE)); base=cap["body"]
QC="23fc5471-484d-4766-bc71-76aead3587d6"
hits=[]
for ch in chs:
    for cn,cid in cats:
        for prov in ("PQ",):
            b=copy.deepcopy(base); c.set_province(b,prov); b["marketSegmentId"]=QC; b["channelId"]=ch
            b["customerCategoryId"]=cid; b["accountLevelDetails"]["customerCategoryId"]=cid
            r=c.replay(cap,b)
            if (r["plans"] or 0)>0: hits.append((ch,cn,r["plans"])); print("HIT",ch,cn,r["plans"],flush=True)
print("tried",len(chs)*len(cats),"hits",len(hits))
