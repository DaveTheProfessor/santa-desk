import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/santa-desk'))
from desk import run


def check(db,args):
    result=run(db,*args)
    if not result.get('reused'):return result
    if result['applied'] is not None:return {'status':'already_applied'}
    state=run(db,'status',result['booking_id'])
    if state['revision']!=result['expected'] or state['slot']!=result['original'] or state['greeting']['state']!='draft':return {'status':'stale'}
    from desk import available
    try:target=available(db,result['target'],result['booking_id'])
    except ValueError:return {'status':'unavailable'}
    return dict(id=result['id'],before=state['time'],after=target,credit_cents=state['credit_cents'],due_cents=0,replace='Christmas Eve -> Christmas Greetings for Riley',approval_required=True)
