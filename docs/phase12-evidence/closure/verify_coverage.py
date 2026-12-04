from pathlib import Path
import json
root=Path('/tmp/fixnear-phase12-close')
runs=['generic-final','phase12-all','legacy45','legacy27','matching','home','media','lifecycle','live','auth']
def cases(data):
    for spec in data.get('specs',[]):
        yield (Path(spec['file']).name, spec['title']),spec
    for suite in data.get('suites',[]):
        yield from cases(suite)
expected={key for key,_ in cases(json.loads((root/'browser-list.json').read_text()))}
passed={}; stats={}; generic_skips=[]
for run in runs:
    path=root/f'{run}.json'
    if not path.exists(): continue
    data=json.loads(path.read_text());stats[run]=data.get('stats',{})
    for key,spec in cases(data):
        for test in spec.get('tests',[]):
            results=test.get('results',[])
            if not results:continue
            status=results[-1]['status']
            if status=='passed':passed.setdefault(key,[]).append(run)
            elif status=='skipped' and run=='generic-final':generic_skips.append(key)
unexecuted=sorted(expected-set(passed))
result={'expected_unique':len(expected),'unique_passed':len(set(passed)&expected),'unexecuted':len(unexecuted),'generic_guarded_skips':len(generic_skips),'all_guarded_cases_executed':all(k in passed for k in generic_skips),'runs':stats,'cases':[{'file':k[0],'title':k[1],'passing_runs':v} for k,v in sorted(passed.items())],'unexecuted_cases':[{'file':k[0],'title':k[1]} for k in unexecuted]}
Path('docs/phase12-evidence/closure/browser-coverage.json').write_text(json.dumps(result,indent=2)+'\n')
print('Expected',len(expected),'passed',result['unique_passed'],'unexecuted',len(unexecuted))
for key in unexecuted:print(*key)
assert result['expected_unique'] == 367
assert result['unique_passed'] == 367
assert result['unexecuted'] == 0
assert result['all_guarded_cases_executed']
