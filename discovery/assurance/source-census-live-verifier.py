"""Independent archived metadata integrity and projection checks; no live queries."""
from pathlib import Path, PurePosixPath
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import subprocess
import zipfile

ROOT = Path('/workspace/scratch/ac2afa90f0c3')
REPO = ROOT / 'physiology-medallion'
REVIEWS = ROOT / 'reviews'
RELEASE = REPO / '.git/receiving-evidence/census-52740074289-release'
RUN = '6187a45ad78accfc7dbc04ad29295e9ed6103ab43cb6899523a00a6632eb5104'
ATTEMPT = 'gh-52740074289-1'
BASE = RELEASE / 'contents/census-attempt' / RUN / ATTEMPT
SOURCE = '0fe2920526b72c99313f50d81e1d3d11ce665999'
PRODUCER = '631703abf3313c4bd2608c3c67fe0c90942dfc64'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(name):
    return json.loads((BASE / name).read_text())


def git_bytes(repo, revision, path):
    return subprocess.check_output(['git', 'show', f'{revision}:{path}'], cwd=repo)


remote = json.loads((REVIEWS / 'source-census-release-503838859-api.json').read_text())
tag = json.loads((REVIEWS / 'source-census-release-tag-api.json').read_text())
assets = {a['name']: a for a in remote['assets']}
assert remote['tag_name'] == 'census-run-52740074289-attempt-1'
assert remote['target_commitish'] == SOURCE == tag['object']['sha']
assert tag['object']['type'] == 'commit'
zip_raw = (RELEASE / 'source-census.zip').read_bytes()
zip_hash = sha(zip_raw)
assert zip_hash == '3fe861427257c2024bd692db16ab38525eea11419ea24b6d9a681b4fd8d92486'
assert assets['source-census.zip']['digest'] == 'sha256:' + zip_hash
assert assets['source-census.zip']['size'] == len(zip_raw)
assert (RELEASE / 'source-census.zip.sha256').read_text().split()[0] == zip_hash
for name in ('source-census.zip.sha256', 'preservation-receipt.json'):
    assert sha((RELEASE / name).read_bytes()) == assets[name]['digest'].split(':', 1)[1]
with zipfile.ZipFile(RELEASE / 'source-census.zip') as archive:
    infos = archive.infolist()
    assert len({i.filename for i in infos}) == len(infos)
    for item in infos:
        path = PurePosixPath(item.filename)
        assert not path.is_absolute() and '..' not in path.parts and not item.is_dir()
        assert not (RELEASE / 'contents' / item.filename).is_symlink()
        assert archive.read(item.filename) == (RELEASE / 'contents' / item.filename).read_bytes()
    archive_objects = len(infos)

inventory = read('artifacts.json')
assert inventory['run_id'] == RUN and inventory['attempt_id'] == ATTEMPT
assert inventory['self_hash_excluded'] is True
listed = inventory['artifacts']
assert len({i['path'] for i in listed}) == len(listed)
assert {p.name for p in BASE.iterdir()} == {i['path'] for i in listed} | {'artifacts.json'}
for item in listed:
    assert PurePosixPath(item['path']).name == item['path']
    raw = (BASE / item['path']).read_bytes()
    assert len(raw) == item['bytes'] and sha(raw) == item['sha256']

definition, plan, attempt, start = [read(n) for n in (
    'definition.json', 'plan.json', 'attempt.json', 'attempt-start.json')]
assert sha(json.dumps(definition, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode()) == RUN
assert definition['source_revision'] == SOURCE and definition['consumer_dirty'] is False
assert definition['producer_revision'] == PRODUCER and definition['mode'] == 'live'
assert sha(git_bytes(REPO, SOURCE, 'scripts/source_census.py')) == definition['wrapper_sha256']
assert git_bytes(REPO, SOURCE, 'discovery/plan.json') == (BASE / 'plan.json').read_bytes()
assert sha((BASE / 'plan.json').read_bytes()) == definition['protocol_sha256']
assert sha(git_bytes(ROOT / 'searchright-provider', PRODUCER, 'Cargo.lock')) == definition['provider_cargo_lock_sha256']
assert attempt['run_id'] == start['run_id'] == RUN
assert attempt['attempt_id'] == start['attempt_id'] == ATTEMPT
assert attempt['source_revision'] == start['source_revision'] == SOURCE
assert start['observed_at'] <= min(p['started_at'] for p in attempt['processes'])
assert attempt['scientific_status'] == 'not_assessed'
assert attempt['publication_status'] == 'not_published'
for process in attempt['processes']:
    for stream in ('stdout', 'stderr'):
        assert sha((BASE / process[stream + '_path']).read_bytes()) == process[stream + '_sha256']
    assert process['returncode'] == 0 and process['status'] == 'executed'

manifest = {kind: read(kind + '.manifest.json') for kind in ('references', 'datasets')}
expected_policy = {**plan['policy'], 'live_enabled': True}
planned = {r['request_id']: r for r in plan['requests']}
assert len(planned) == 30
native = {}
for kind, value in manifest.items():
    assert definition['manifests'][kind] == value
    assert sha((BASE / f'{kind}.manifest.json').read_bytes()) == definition['manifest_sha256'][kind]
    assert value['policy'] == expected_policy
    for request in value['requests']:
        key = request['request_id']
        assert key not in native and planned[key]['kind'] == kind
        for field in ('provider_id', 'native_query'):
            assert request[field] == planned[key][field]
        native[key] = request
assert set(native) == set(planned)

references, datasets = read('references.live.json'), read('datasets.live.json')
assert references['source_revision'] == SOURCE
assert references['producer_revision'] == datasets['producer_revision'] == PRODUCER
assert references['scientific_admission'] is datasets['scientific_admission'] is False
assert references['manifest_sha256'] == definition['manifest_sha256']['references']
assert references['protocol_sha256'] == definition['protocol_sha256']
assert references['mode'] == 'live'
assert datasets['collection_id'] == manifest['datasets']['collection_id']
assert datasets['profile_id'] == plan['protocol_id']
expected_observations = {}
provider_outcomes = {}
receipts = set()
query_counts = []
reference_export_digest = sha((BASE / 'references.live.json').read_bytes())
for outcome in references['outcomes']:
    key, result = outcome['id'], outcome['result']
    assert key not in provider_outcomes
    request = native[key]
    assert outcome['query_sha256'] == sha(request['native_query'].encode())
    assert result['provider_id'] == request['provider_id']
    assert result['strategy_id'] == key and result['run_id'] == SOURCE
    assert result['review_id'] == plan['protocol_id'] and result['mode'] == 'live'
    assert result['status'] in ('complete', 'partial')
    assert result['records'] == len(result['references']) <= expected_policy['max_records']
    assert 0 <= result['pages'] <= expected_policy['max_pages']
    assert result['receipt_id'] not in receipts
    receipts.add(result['receipt_id'])
    provider_outcomes[key] = result['status']
    for index, identifier in enumerate(result['references']):
        expected_observations[(key, index)] = {
            'identifier': identifier, 'kind': 'publication', 'request_id': key,
            'provider_id': request['provider_id'], 'receipt_id': result['receipt_id'],
            'query_sha256': outcome['query_sha256'], 'observation_index': index,
            'status': result['status'], 'export_path': 'references.live.json',
            'export_sha256': reference_export_digest}
    query_counts.append({'request_id': key, 'status': result['status'],
                         'observations': result['records'], 'pages': result['pages'],
                         'warning_count': result['warnings'],
                         'null_identifier_slots': result['references'].count(None)})

assert len(datasets['records']) == 0
for outcome in datasets['sources']:
    key = outcome['request_id']
    assert key not in provider_outcomes
    request, bound = native[key], outcome['request']
    assert outcome['native_query'] == bound['strategy']['query'] == request['native_query']
    assert outcome['provider_id'] == request['provider_id']
    assert outcome['source_label'] == request['source_label']
    assert bound['strategy']['strategy_id'] == key
    assert bound['page_size'] == request['page_size'] and bound['cursor'] is None
    assert bound['policy'] == expected_policy
    assert outcome['status'] == 'failed' and outcome['receipt'] is None
    provider_outcomes[key] = outcome['status']
    query_counts.append({'request_id': key, 'status': 'failed',
                         'observations_retained': 0, 'error_code': outcome['error_code']})
assert set(provider_outcomes) == set(planned)
assert Counter(provider_outcomes.values()) == attempt['query_status_counts']
assert {o['request_id']: o['status'] for o in attempt['query_outcomes']} == provider_outcomes

candidates_document = read('candidates.json')
assert candidates_document['scientific_admission'] is False
assert candidates_document['run_id'] == RUN and candidates_document['attempt_id'] == ATTEMPT
candidates = candidates_document['candidates']
assert len({c['candidate_id'] for c in candidates}) == len(candidates)
seen, known_identifiers = set(), set()
for candidate in candidates:
    assert candidate['admission'] == plan['admission']
    assert candidate['kind'] == 'publication'
    if candidate['identifier'] is None:
        assert len(candidate['observations']) == 1
    else:
        assert candidate['identifier'] not in known_identifiers
        known_identifiers.add(candidate['identifier'])
    for observation in candidate['observations']:
        key = (observation['request_id'], observation['observation_index'])
        assert key not in seen and observation == expected_observations[key]
        assert observation['identifier'] == candidate['identifier']
        seen.add(key)
assert seen == set(expected_observations)
assert attempt['observation_count'] == len(seen)
assert attempt['candidate_count'] == len(candidates)
assert attempt['execution_status'] == 'failed'

workflow = json.loads((RELEASE / 'contents/workflow-execution.json').read_text())
assert workflow['source_commit'] == SOURCE and workflow['provider_commit'] == PRODUCER
assert workflow['run_id'] == '52740074289' and workflow['run_attempt'] == '1'
assert workflow['build_outcome'] == 'success' and workflow['collection_outcome'] == 'failure'

result = {
    'schema_version': 1, 'verified_at_utc': datetime.now(timezone.utc).isoformat(),
    'scope': 'Independent archived public metadata integrity and projection verification; no live retrieval or physiological analysis',
    'checks_passed': True, 'source_revision': SOURCE, 'producer_revision': PRODUCER,
    'run_id': RUN, 'attempt_id': ATTEMPT, 'archive_sha256': zip_hash,
    'archive_bytes': len(zip_raw), 'archive_objects_verified_against_extraction': archive_objects,
    'inventory_objects_independently_rehashed': len(listed),
    'release_asset_digests_verified': 3, 'release_immutable_flag': remote['immutable'],
    'canonical_definition_id_verified': True, 'committed_consumer_bindings_verified': True,
    'query_status_counts': dict(Counter(provider_outcomes.values())),
    'observation_count': len(seen), 'candidate_count': len(candidates),
    'candidate_identifier_types': dict(Counter('null' if c['identifier'] is None else c['identifier'].split(':', 1)[0] for c in candidates)),
    'exact_typed_identifiers': len(known_identifiers),
    'null_identifier_observations_preserved': sum(c['identifier'] is None for c in candidates),
    'dataset_records_retained': len(datasets['records']), 'all_candidate_admissions_held': True,
    'query_outcomes': query_counts,
    'limits': ['Candidate count is not a dataset, independent-study or participant count.',
               'Provider record digests remain opaque because projected references omit full source metadata.',
               'The archive was downloaded by the integrator; this reviewer independently rehashed every extracted byte against it and checked the remote asset API digests.',
               'GitHub release assets are currently mutable; immutable Hugging Face preservation is a separate gate.',
               'No independent known-source recall or scientific eligibility measurement was performed.']}
print(json.dumps(result, indent=2, allow_nan=False))
