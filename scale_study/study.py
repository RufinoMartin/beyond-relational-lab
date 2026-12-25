"""A separate synthetic extension. Run from the project root: python -m scale_study.study"""
import hashlib
import json
import platform
import sqlite3
import statistics
import time
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
POLICIES = {'decision': '2027-01-31', 'arrival': '2027-02-03'}
METHODS = ('sql', 'catalog')
SCHEMA = '''
CREATE TABLE notice(i INTEGER PRIMARY KEY, input TEXT);
CREATE TABLE edge(src TEXT, rel TEXT, dst TEXT);
CREATE TABLE entity(id TEXT PRIMARY KEY, kind TEXT);
CREATE TABLE vocabulary(verb TEXT PRIMARY KEY, domain TEXT, range_type TEXT, role TEXT);
INSERT INTO vocabulary VALUES ('needs','Site','Input','dependency'),('feeds','Site','Plant','supply'),('owns','Company','Site','ownership');
CREATE TABLE orders(n INTEGER PRIMARY KEY, oid TEXT, via TEXT, plant TEXT, part TEXT,
 code TEXT, units INT, eta TEXT, original INT, q TEXT);
CREATE TABLE alias(code TEXT, site TEXT, PRIMARY KEY(code,site));
CREATE TABLE approval(q TEXT PRIMARY KEY, site TEXT, part TEXT, plant TEXT, start TEXT, expiry TEXT);
CREATE TABLE document(doc TEXT PRIMARY KEY, q TEXT, site TEXT, part TEXT, plant TEXT, verified INT);
CREATE TABLE policy(until_date TEXT);
INSERT INTO policy VALUES ('2027-01-31');
CREATE VIEW identities AS SELECT code, count(*) matches, min(site) site FROM alias GROUP BY code;
CREATE VIEW catalog_edges AS
 SELECT e.src, v.role, e.dst FROM edge e JOIN vocabulary v ON e.rel=v.verb
 JOIN entity a ON a.id=e.src AND a.kind=v.domain JOIN entity b ON b.id=e.dst AND b.kind=v.range_type;
CREATE VIEW catalog_impact AS
 SELECT DISTINCT o.n, i.i FROM orders o JOIN catalog_edges f ON o.plant=f.dst AND o.via=f.src AND f.role='supply'
 JOIN catalog_edges d ON f.src=d.src AND d.role='dependency' JOIN notice i ON d.dst=i.input;
'''
SQL_VIEW = '''CREATE VIEW sql_impact AS
 SELECT DISTINCT o.n, i.i FROM orders o JOIN edge f ON o.plant=f.dst AND o.via=f.src AND f.rel='feeds'
 JOIN entity s ON s.id=f.src AND s.kind='Site' JOIN entity p ON p.id=f.dst AND p.kind='Plant'
 JOIN edge d ON f.src=d.src AND d.rel IN ('needs') JOIN entity t ON t.id=d.dst AND t.kind='Input'
 JOIN notice i ON d.dst=i.input'''
# Identical downstream contract; only dependency interpretation is under comparison.
DECISIONS = '''CREATE VIEW {method}_decisions AS
 WITH affected AS (SELECT n,group_concat(i, ',' ORDER BY i) hits FROM {method}_impact GROUP BY n),
 facts AS (SELECT o.*, h.hits, a.site, a.expiry, d.doc proof,
 CASE WHEN x.matches IS NULL THEN 'unmapped' WHEN x.matches>1 THEN 'ambiguous'
 WHEN x.site<>a.site OR a.part<>o.part OR a.plant<>o.plant THEN 'scope'
 WHEN a.start>'2027-01-31' OR a.expiry<=CASE WHEN p.until_date='2027-01-31' THEN p.until_date ELSE o.eta END THEN 'expired'
 WHEN o.units<100 THEN 'short' WHEN o.eta>'2027-02-05' THEN 'late'
 WHEN d.doc IS NULL THEN 'unproven' ELSE 'eligible' END reason
 FROM orders o JOIN affected h USING(n) JOIN approval a ON a.q=o.q CROSS JOIN policy p
 LEFT JOIN identities x ON x.code=o.code
 LEFT JOIN document d ON d.q=a.q AND d.site=a.site AND d.part=a.part AND d.plant=a.plant AND d.verified=1)
 SELECT *, CASE WHEN original=1 OR reason='eligible' THEN 'covered'
 WHEN reason IN ('unmapped','ambiguous','unproven') THEN 'unknown' ELSE 'at_risk' END state,
 CASE WHEN original=1 THEN via WHEN reason='eligible' THEN site END winner FROM facts'''
CONSUMERS = {'planner': 'oid,state,winner', 'quality': 'oid,q,proof,reason', 'queue': "oid,state,CASE state WHEN 'covered' THEN 'draft' WHEN 'unknown' THEN 'request' ELSE 'escalate' END"}


def fixture(size):
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA + SQL_VIEW + ';')
    for m in METHODS:
        db.execute(DECISIONS.format(method=m))
    for n in range(1, size+1):
        v = n % 10
        via, site, part, plant, q, doc, oid = ('TW01','MY02','C47','DE01','Q-077','D-077','O-1042') if n == 1 else (
            f'TW{n:02}',f'MY{n+1:02}',f'C{46+n}',f'DE{n:02}', f'Q-{76+n:03}', f'D-{76+n:03}',f'O-{1041+n}')
        material, code = f'JP{n:02}', f'X{n:02}'
        db.executemany('INSERT INTO entity VALUES (?,?)', [(via,'Site'),(plant,'Plant'),(material,'Input'),(f'G{n}','Company')])
        db.execute('INSERT INTO notice VALUES (?,?)',(n,material))
        edges = [(via,'needs',material),(via,'feeds',plant),(f'G{n}','owns',via)]
        if n%2==0:
            edges.append((f'TW{n-1:02}','needs',material))
        db.executemany('INSERT INTO edge VALUES (?,?,?)',edges)
        db.execute('INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?)', (n,oid,via,plant,part,code,99 if v in (3,4) else 100,
                   '2027-02-06' if v==0 else '2027-02-03',v==4,q))
        if v!=8:
            db.execute('INSERT INTO alias VALUES (?,?)',(code,site))
        expiry = {1:'2027-02-01',7:'2027-01-31'}.get(v,'2027-04-01')
        db.execute('INSERT INTO approval VALUES (?,?,?,?,?,?)',(q,site,part,plant,'2027-01-01',expiry))
        if v not in (2,5):
            db.execute('INSERT INTO document VALUES (?,?,?,?,?,1)',(doc,q,site,part,plant))
        if v in (5,9):
            db.execute('INSERT INTO document VALUES (?,?,?,?,?,1)',('ALT-'+doc,q,'OTHER',part,plant))
    return db


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify(rows, size, policy):
    check(len(rows)==size, 'order count')
    for n,r in enumerate(rows,1):
        v = n%10
        reason = {0:'late',1:'eligible' if policy=='decision' else 'expired',2:'unproven',3:'short',4:'short',5:'unproven',6:'eligible',7:'expired',8:'unmapped',9:'eligible'}[v]
        winner = f'TW{n:02}' if v==4 else f'MY{n+1:02}' if v in (6,9) or (v==1 and policy=='decision') else None
        expected = (n, f'{n},{n+1}' if n%2 and n<size else str(n), winner, reason,
                    None if v in (2,5) else f'D-{76+n:03}', 'covered' if winner else 'unknown' if v in (2,5,8) else 'at_risk')
        check(tuple(r[k] for k in ('n','hits','winner','reason','proof','state'))==expected, f'key mismatch: {policy}/{n}')


def run_pair(db,size,policy):
    db.execute('UPDATE policy SET until_date=?',(POLICIES[policy],))
    queries = {m:f'SELECT * FROM {m}_decisions ORDER BY n' for m in METHODS}
    reference = db.execute(queries['sql']).fetchall()
    verify(reference,size,policy)
    cost = {}
    for m,q in queries.items():
        counter = 0
        def tick():
            nonlocal counter
            counter += 1
            return 0
        db.set_progress_handler(tick,1)
        try:
            check(db.execute(q).fetchall()==reference, 'parity failure')
        finally:
            db.set_progress_handler(None,0)
        cost[m] = {'ns':[], 'steps':counter}
    for i in range(-5,31):
        for m in METHODS if i%2==0 else METHODS[::-1]:
            q = queries[m]
            start = time.perf_counter_ns()
            rows = db.execute(q).fetchall()
            elapsed = time.perf_counter_ns()-start
            check(rows==reference,'replay mismatch')
            if i>=0:
                cost[m]['ns'].append(elapsed)
    for c in cost.values():
        c['median_ns'] = statistics.median(c['ns'])
    return [dict(r,hits=list(map(int,r['hits'].split(',')))) for r in reference],cost


def changes():
    with closing(fixture(10)) as db:
        def both(query):
            a,b = [[list(row) for row in db.execute(query.format(m=m))] for m in METHODS]
            check(a==b,'change parity failure')
            return a
        def feed():
            return both('SELECT code,reason,state FROM {m}_decisions WHERE n IN (1,6,9) ORDER BY n')
        def impact():
            return both('SELECT n,i FROM {m}_impact ORDER BY n,i')
        baseline = impact()
        db.execute("INSERT INTO edge VALUES ('TW01','hold','JP03')")
        check(impact()==baseline,'unregistered predicate leaked')
        db.execute('DROP VIEW sql_impact')
        db.execute(SQL_VIEW.replace("('needs')", "('needs','hold')"))
        db.execute("INSERT INTO vocabulary VALUES ('hold','Site','Input','dependency')")
        after = impact()
        check(after==sorted(baseline+[[1,3]]),'relationship change failed')
        db.execute("INSERT INTO edge VALUES ('TW01','owns','JP04')")
        check(impact()==after,'ownership leaked')
        db.execute("UPDATE orders SET code='FEED-'||n WHERE n IN (1,6,9)")
        before = feed()
        db.executemany('INSERT INTO alias VALUES (?,?)',[('FEED-1','MY02'),('FEED-9','MY10'),('FEED-9','MY11')])
        mapped = feed()
        check([r[1] for r in before]==['unmapped']*3 and [r[1] for r in mapped]==['eligible','unmapped','ambiguous'],'crosswalk failed')
        def outputs():
            return {c:both('SELECT * FROM {m}_'+c) for c in CONSUMERS}
        for name,projection in CONSUMERS.items():
            for m in METHODS:
                db.execute(f'CREATE VIEW {m}_{name} AS SELECT {projection} FROM {m}_decisions WHERE n=1')
        v1 = outputs()
        db.execute('UPDATE policy SET until_date=?',(POLICIES['arrival'],))
        v2 = outputs()
        check(all(v1[c]!=v2[c] for c in CONSUMERS),'stale consumer')
        return {'feed':[before,mapped],'impacts':[len(baseline),len(after)],'orders':len({n for n,_ in after}),
                'consumers':[v1,v2], 'sqlEdit':"d.rel IN ('needs','hold')", 'catalogEdit':"('hold','Site','Input','dependency')"}


def experiment():
    batches = {}
    for n in (1,10,50):
        with closing(fixture(n)) as db:
            pair = batches[str(n)] = {'cost':{}}
            for policy in POLICIES:
                pair[policy],pair['cost'][policy] = run_pair(db,n,policy)
    return {'batches':batches,'changes':changes(),'runtime':[platform.system(),platform.machine(),platform.python_version(),sqlite3.sqlite_version],
            'source':hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()}


if __name__=='__main__':
    result = experiment()
    (HERE/'observed.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(result['runtime'],result['changes'])
    for size,b in result['batches'].items():
        for p,cost in b['cost'].items():
            print(size,p,{m:[c['median_ns'],c['steps']] for m,c in cost.items()})
