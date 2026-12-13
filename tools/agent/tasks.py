"""Show the next dependency-ready plan entries; never infer implementation success."""
import argparse
import csv
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]
PLAN=ROOT/'docs/spec/csv/plan.csv'
STATE=ROOT/'docs/agent/task_state.json'
VALID={'pending','in_progress','done','blocked'}


def ready(plan,state,limit=5):
    known={row['Step'] for row in plan}
    done={key for key,value in state.items() if value.get('status')=='done' and value.get('evidence')}
    result=[]
    for row in plan:
        key=row['Step']; value=state.get(key,{}); status=value.get('status','pending')
        if status not in VALID: raise ValueError(f'Invalid task state: {key} {status}')
        if status not in ('pending','in_progress'): continue
        deps=set(re.findall(r'(?<![\w.])\d+\.\d+(?![\w.])',row['Depends on']))
        for phase in re.findall(r'(?<![\w.])(\d+)\.x(?![\w.])',row['Depends on']):
            matches={step for step in known if step.startswith(phase+'.')}
            if not matches: raise ValueError(f'{key} unknown phase {phase}.x')
            deps.update(matches)
        unknown=deps-known
        if unknown: raise ValueError(f'{key} unknown step dependencies {unknown}')
        if deps<=done:
            result.append({'step':key,'task':row['Task'],'requirements':row['Requirements'],'exit_check':row['Exit check'],'status':status,'other_dependencies':row['Depends on']})
        if len(result)>=limit: break
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--limit',type=int,default=5); a=p.parse_args()
    with PLAN.open(encoding='utf-8-sig',newline='') as f: plan=list(csv.DictReader(f))
    state=json.loads(STATE.read_text(encoding='utf-8'))['steps']
    print(json.dumps(ready(plan,state,min(max(a.limit,1),20)),indent=2,ensure_ascii=True))
    print('Plan ordering only. Verify Q-/policy/external prerequisites and evidence; do not mark requirements complete from this output.')

if __name__=='__main__': main()
