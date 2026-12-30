"""Pure manifest and stubbed shell checks; no provider or network execution."""
from pathlib import Path
import hashlib, importlib.util, json, os, subprocess, sys, tempfile
import yaml

sys.dont_write_bytecode = True
ROOT = Path('/workspace/scratch/ac2afa90f0c3')
REPO = ROOT / 'physiology-medallion'
REVIEWS = ROOT / 'reviews'
SNAPSHOT = REVIEWS / 'census-manual-controls-snapshot'
paths = ['.github/workflows/source-census.yml', 'discovery/diagnostics/datacite-20261230.json',
         'discovery/diagnostics/README.md', 'discovery/plan.json', 'scripts/source_census.py',
         'discovery/primary-evidence/mobivital-datacite-metadata.json']
bindings = []
for name in paths:
    raw = (REPO / name).read_bytes()
    target = SNAPSHOT / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    bindings.append({'path': name, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)})
workflow = yaml.load((SNAPSHOT / paths[0]).read_text(), Loader=yaml.BaseLoader)
inputs = workflow['on']['workflow_dispatch']['inputs']
assert inputs['plan']['options'] == ['census', 'datacite-diagnostic']
assert inputs['partition']['options'] == ['all', 'references', 'datasets']
assert inputs['request_id']['type'] == 'string'
guard = workflow['jobs']['collect']['if']
assert "github.event_name == 'schedule'" in guard and "github.event_name == 'workflow_dispatch'" in guard
assert "github.event_name == 'push'" not in guard and "github.event_name == 'pull_request'" not in guard
assert workflow['permissions'] == {'contents': 'read'}
assert workflow['jobs']['preserve']['permissions'] == {'contents': 'write', 'actions': 'read'}
step = next(s for s in workflow['jobs']['collect']['steps'] if s.get('id') == 'collection')
assert '${{' not in step['run']
assert '"${args[@]}"' in step['run']
syntax = subprocess.run(['bash', '-n', '-c', step['run']], capture_output=True, text=True)
assert syntax.returncode == 0, syntax.stderr

shell_cases = []
with tempfile.TemporaryDirectory(dir=REVIEWS) as temporary:
    directory = Path(temporary)
    stub = directory / 'python'
    stub.write_text('#!' + sys.executable + '\nimport json,sys\nprint(json.dumps(sys.argv[1:]))\n')
    stub.chmod(0o700)
    for plan_path, partition, request_id in [
        ('discovery/plan.json', 'all', ''),
        ('discovery/diagnostics/datacite-20261230.json', 'datasets', ''),
        ('discovery/diagnostics/datacite-20261230.json', 'datasets', 'datacite.radar'),
        ('discovery/diagnostics/datacite-20261230.json', 'datasets', 'unknown request')]:
        environment = dict(os.environ, PATH=str(directory) + ':' + os.environ['PATH'],
                           DISCOVERY_PLAN=plan_path, DISCOVERY_PARTITION=partition,
                           DISCOVERY_REQUEST_ID=request_id, RUNNER_TEMP=str(directory))
        run = subprocess.run(['bash', '-c', step['run']], env=environment,
                             cwd=directory, capture_output=True, text=True)
        assert run.returncode == 0, run.stderr
        argv = json.loads(run.stdout)
        expected = ['scripts/source_census.py', '--provider-checkout', '../provider',
                    '--searchright-bin', '../provider/target/debug/searchright', '--plan', plan_path,
                    '--partition', partition, '--output', str(directory / 'census-attempt'), '--live']
        if request_id:
            expected += ['--request-id', request_id]
        assert argv == expected
        shell_cases.append({'plan_path': plan_path, 'partition': partition,
                            'request_id': request_id, 'exact_arguments_preserved': True})

spec = importlib.util.spec_from_file_location('reviewed_census', SNAPSHOT / 'scripts/source_census.py')
consumer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(consumer)
plan, raw = consumer.load_plan(SNAPSHOT / 'discovery/diagnostics/datacite-20261230.json')
original, _ = consumer.load_plan(SNAPSHOT / 'discovery/plan.json')
by_id = {r['request_id']: r for r in original['requests']}
assert len(plan['requests']) == 3 and plan['protocol_id'] != original['protocol_id']
assert plan['requests'][1] == by_id['datacite.radar']
assert plan['requests'][2] == by_id['datacite.optical']
assert {k for k in plan['policy'] if plan['policy'][k] != original['policy'][k]} == {'max_records', 'max_pages'}
assert plan['page_size'] == 5 and plan['policy']['max_records'] == 5 and plan['policy']['max_pages'] == 1
assert plan['admission'] == original['admission']
assert plan['policy']['live_enabled'] is False
control = plan['diagnostic_context']['control_review']
snapshot = SNAPSHOT / control['source_snapshot_path']
assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == control['source_snapshot_sha256']
record = json.loads(snapshot.read_text())['data']
assert 'doi:' + record['id'] == control['expected_exact_identifier']
assert record['attributes']['state'] == 'findable'
assert record['attributes']['types']['resourceTypeGeneral'] == 'Dataset'
revision = '0fe2920526b72c99313f50d81e1d3d11ce665999'
digest = hashlib.sha256(raw).hexdigest()
all_requests = consumer.materialize(plan, digest, revision, False, 'datasets')
assert len(all_requests['datasets']['requests']) == 3
for request in plan['requests']:
    manifest = consumer.materialize(plan, digest, revision, False, 'datasets', [request['request_id']])
    assert [r['request_id'] for r in manifest['datasets']['requests']] == [request['request_id']]
rejections = []
for partition, identifiers in [('datasets', ['unlisted-request']), ('references', []), ('unknown', [])]:
    try:
        consumer.materialize(plan, digest, revision, False, partition, identifiers)
    except ValueError as error:
        rejections.append({'partition': partition, 'request_ids': identifiers, 'reason': str(error)})
    else:
        raise AssertionError('Unsupported selection accepted')
assert hashlib.sha256((REPO / 'scripts/source_census.py').read_bytes()).hexdigest() == '80456063fb803df395ff30949ed68df96270bf703e03aba8225c8b1b9a93504d'
assert all(hashlib.sha256((REPO / i['path']).read_bytes()).hexdigest() == i['sha256'] for i in bindings)
print(json.dumps({'scope': 'Pure manifest and stubbed shell checks only; no provider execution',
                  'passed': True, 'bindings': bindings, 'bash_syntax_exit_code': syntax.returncode,
                  'shell_argument_cases': shell_cases, 'diagnostic_materialization': 'three requests or each exact requested subset',
                  'rejected_selections': rejections, 'wrapper_unchanged': True,
                  'workflow_expression_engine_executed': False, 'provider_executed': False}, indent=2))
