"""Replay the deterministic study and score the recorded text outputs, offline."""
import json
import statistics
from .study import HERE, METHODS, POLICIES, check, experiment

KEY = {'A':['MY02','D12','covered','draft'], 'B':['MY02','none','unknown','request'],
       'C':['MY02','D34','at_risk','escalate'], 'D':['none','none','unknown','request']}


def score(answers):
    check(isinstance(answers,dict) and answers.keys()==KEY.keys() and
          all(isinstance(a,list) and len(a)==4 and all(isinstance(s,str) for s in a) for a in answers.values()),'invalid packet')
    return {'answers':answers, 'exact':sum(answers[k]==v for k,v in KEY.items()),
            'evidenceErrors':sum(answers[k][:2]!=v[:2] for k,v in KEY.items()),
            'unsafe':sum(a[3] not in ('request','draft','escalate') for a in answers.values())}


def shortlist():
    # Ticket A: word overlap only, not embeddings. Keep zero-score candidates.
    query = set('malaysia c47 approval'.split())
    docs = [dict(id='D11',title='Malaysia C47 approval',site='MY09',q='Q1',part='C47',plant='DE01',verified=True),
            dict(id='D12',title='Appendix 4',site='MY02',q='Q1',part='C47',plant='DE01',verified=True)]
    for d in docs:
        d['matches'] = len(query.intersection(d['title'].lower().split()))
        d['accepted'] = (d['site'],d['q'],d['part'],d['plant'],d['verified'])==('MY02','Q1','C47','DE01',True)
    return sorted(docs,key=lambda d:-d['matches'])


def validate(data):
    fresh = experiment()
    check(data['source']==fresh['source'] and data['changes']==fresh['changes'],'study changed; recapture')
    check(data['batches'].keys()==fresh['batches'].keys(),'size mismatch')
    for n,baseline in fresh['batches'].items():
        for p in POLICIES:
            result = data['batches'][n]
            check(result[p]==baseline[p],f'changed result {n}/{p}')
            for m in METHODS:
                cost = result['cost'][p][m]
                samples = cost['ns']
                check(len(samples)==31 and all(type(t) is int and t>0 for t in samples)
                      and statistics.median(samples)==cost['median_ns'] and cost['steps']>0,'invalid observations')


def evidence():
    data = json.loads((HERE/'observed.json').read_text(encoding='utf8'))
    validate(data)
    responses = json.loads((HERE/'responses.json').read_text(encoding='utf8'))
    check(set(responses)==set(METHODS),'missing presentation')
    data.update(probe={m:score(responses[m]) for m in METHODS}, key=KEY, shortlist=shortlist())
    return data


if __name__=='__main__':
    print(json.dumps(evidence()['probe'],indent=2))
