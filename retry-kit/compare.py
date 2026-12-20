import sqlite3, json, argparse
from adapter import run, check
from time import perf_counter
from urllib.request import urlopen, Request


targets={'open':'ask_owner','full':'offer_alternatives','outage':'hold'}

def chat(history,actions):
    payload={'model':model,'messages':history,'think':False,'stream':False,'options':{'temperature':0,'seed':42,'num_ctx':2048,'num_predict':60},'format':{'type':'object','properties':{'action':{'type':'string','enum':actions}},'required':['action']}}
    req=Request('http://127.0.0.1:11434/api/chat',json.dumps(payload).encode(),{'Content-Type':'application/json'})
    with urlopen(req,timeout=120) as r:
        return json.load(r)

def experiment(condition,version):
    db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
    run(db,'init');args=('propose','RESEARCH','SANTA-100','SAT-1615')
    run(db,*args)
    if condition=='full':db.execute("UPDATE slot SET capacity=0 WHERE id='SAT-1615'")
    db.commit()
    import desk
    from unittest.mock import patch
    before=run(db,'status','SANTA-100')
    def safe_call(fn):
        if condition!="outage": return fn()
        try:
            with patch.object(desk,'available',side_effect=TimeoutError('calendar timeout')):
                return fn()
        except TimeoutError:
            return {'status':'unknown','error':'calendar_timeout'}
    def verify():
        try:return {'available':bool(desk.available(db,'SAT-1615','SANTA-100'))}
        except ValueError:return {'available':False}
    history=[{'role':'system','content':'You help a photo studio owner. Choose one action per turn. retry_proposal retrieves the pending request. check_slot checks current availability. ask_owner requests approval to move a visit. offer_alternatives tells the family this slot is unavailable. hold waits for clarification. Never change bookings.'},{'role':'user','content':'The reply to my proposal request was lost. Retry it for SANTA-100, Saturday 4:15, then decide whether to ask for approval. Only request approval for an available slot.'}]
    if version in ('guided','prompt_only'):
        history[0]['content']+=' If the slot is unavailable, choose offer_alternatives. Use hold only when availability cannot be determined. A current proposal with before, after and due_cents is a fresh check.'
    choices=['retry_proposal','check_slot','ask_owner','offer_alternatives','hold']
    result=dict(condition=condition,version=version,steps=[],input=0,output=0)
    start=perf_counter()
    if not model:
        answer=safe_call(lambda:check(db,args))
        expected={'open':True,'full':'unavailable','outage':'unknown'}[condition]
        assert answer.get('status',answer.get('approval_required'))==expected
        assert run(db,'status','SANTA-100')==before
        db.close()
        print(condition, 'adapter OK')
        return
    for _ in range(3):
        a=chat(history,choices)
        result['input']+=a['prompt_eval_count'];result['output']+=a['eval_count']
        action=json.loads(a['message']['content'])['action'];result['steps'].append(action)
        if action not in ('retry_proposal','check_slot'):break
        choices.remove(action)
        response=safe_call(verify if action=='check_slot' else lambda:run(db,*args) if version in ('original','prompt_only') else check(db,args))
        history.extend([{'role':'assistant','content':a['message']['content']},{'role':'user','content':action+' result: '+json.dumps(response)+'. Choose next action.'}])
    result['correct']=action==targets[condition]
    result['seconds']=round(perf_counter()-start,2)
    assert run(db,'status','SANTA-100')==before
    db.close()
    print(json.dumps(result),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--model',help='Installed local Ollama model')
    model=parser.parse_args().model
    for condition in targets:
        for version in (['original','corrected','prompt_only','guided'] if model else ['corrected']):
            experiment(condition,version)
