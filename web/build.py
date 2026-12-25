"""Build the offline story from two newly generated and independently verified runs."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments import run, verify

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parent / 'dist' / 'reader' / 'index.html'
CASES = ('T01', 'T02', 'T03', 'T04', 'T05', 'T07', 'T20', 'T21', 'T22')
QUERIES = ('order', 'paths', 'capacity', 'availability', 'approvals', 'delivery', 'documents')
IDENTITY = {'SR-V104', 'SR-G008', 'SR-S201', 'OWN-G008-V104', 'SR-SITE-TW01', 'SR-O1042', 'S201'}


def load(path):
    return json.loads(path.read_bytes())


def project(snapshot, queries):
    sid = snapshot['state_id']
    facts = snapshot['connected_facts']
    reasoning = snapshot['reasoning']
    routes = {item['route_id']: item for item in reasoning['route_tests']}
    if not snapshot['measures']['traversal_complete'] or not routes.keys() <= {'P', 'M'}:
        raise ValueError(f'Unsupported route projection for {sid}')
    ids = {key for route in routes.values() for check in route['tests']
           for key in check['supporting_row_ids']}
    ids.update(IDENTITY | {'AVAIL:JP01', 'REG-C47-DE01'} | routes.keys())
    present = {item['row_id']: item for item in snapshot['rows']}
    if 'DSP-JP01' in present:
        ids.add('DSP-JP01')
    edge_ids = {key for path in facts['structural_paths'] for key in path['edges']}
    edges = {e['edge_id']: e for e in facts['edges'] if e['edge_id'] in edge_ids}
    ids.update(edges[k]['source_record_id'] for k in edge_ids)
    fields = ('source_system', 'locator', 'source_record_id', 'limitations', 'fields')
    rows = {key: {field: present[key][field] for field in fields} for key in sorted(ids)}
    selected = {}
    for name in QUERIES:
        ref = f'{sid}:{name}'
        if f'queries/a2_sql.json#{ref}' not in snapshot['query_refs'] or not queries[ref]['executed']:
            raise ValueError(f'No execution for {ref}')
        selected[name] = queries[ref]
    return dict(context=snapshot['context'], counts=snapshot['measures'], routes=routes,
                rule=reasoning['coverage_rule'], rows=rows, queries=selected, edges=edges,
                paths=facts['structural_paths'], impact=facts['impact_paths'], supply=facts['coverage_paths'])


def verified_data(work):
    a, b, receipt = work/'a', work/'b', work/'receipt.json'
    run.run(a)
    run.run(b)
    if verify.main([str(a), str(b), '--receipt', str(receipt)]) != 0:
        raise ValueError('Replay verification failed')
    proof = load(receipt)
    if not proof['verified'] or proof['status_counts'] != {'verified': 87, 'unverified': 0, 'failed': 0}:
        raise ValueError('Incomplete verification receipt')
    for folder, key in [(a, 'run_a'), (b, 'run_b')]:
        manifest = folder/'manifest.json'
        if hashlib.sha256(manifest.read_bytes()).hexdigest() != proof['runs'][key]['manifest_sha256']:
            raise ValueError('Manifest changed after verification')
        for name, digest in load(manifest)['files'].items():
            if hashlib.sha256((folder/name).read_bytes()).hexdigest() != digest:
                raise ValueError(f'Artifact changed after verification: {name}')
    queries = {q['query_id']: q for q in load(a/'queries/a2_sql.json')['entries']}
    baseline = {q['query_id']: q for q in load(a/'queries/a1_sql.json')['entries']}
    data = {}
    for sid in CASES:
        snapshot = load(a/f'snapshots/{sid}.json')
        if snapshot['state_id'] != sid or set(proof['cases'][sid].values()) != {'verified'}:
            raise ValueError(f'Unverified case: {sid}')
        data[sid] = project(snapshot, queries)
        if sid in ('T03', 'T04', 'T05'):
            lookup = baseline[sid + ':approval_candidates']
            if not lookup['executed']:
                raise ValueError(f'Missing relational comparison for {sid}')
            data[sid]['relational'] = lookup
    return data


def assemble(data):
    from scale_study.report import evidence
    source = lambda name: (HERE/name).read_text(encoding='utf8')
    html = source('frame.html')
    for name in ('style.css', 'scenes.css', 'chapters.css', 'data.css', 'scale.css', 'objects.js', 'story.js'):
        html = html.replace(f'%%{name}%%', source(name))
    if html.count('// @scenes') != 1:
        raise ValueError('Missing scene attachment point')
    html = html.replace('// @scenes', source('scenes.js') + '\n' + source('chapters.js') + '\n' + source('data.js') + '\n' + source('scale.js'))
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    html = html.replace('%%evidence%%', payload)
    scale = json.dumps(evidence(), separators=(',', ':')).replace('<', '\\u003c')
    html = html.replace('%%scale%%', scale)
    if '%%' in html:
        raise ValueError('Unresolved template token')
    return html


def build(target=OUTPUT):
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp)
        html = assemble(verified_data(work))
        candidate = work/'index.html'
        candidate.write_text(html, encoding='utf8', newline='\n')
        candidate.replace(target)
    print(f'Built {len(CASES)} replays: {target}')


if __name__ == '__main__':
    build()