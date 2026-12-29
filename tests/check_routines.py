"""Clock, sun and report rules, against a real Home Assistant core object. Run: python tests/check_routines.py"""
import asyncio,copy,pathlib,sys,tempfile
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
sys.dont_write_bytecode=True;sys.path.insert(0,str(pathlib.Path(__file__).parents[1]))
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntries
from homeassistant.helpers import area_registry as ar,category_registry as cr,device_registry as dr,entity_registry as er,floor_registry as fr,label_registry as lr
from custom_components.kay_premium.routines import Scheduler,due_at,next_run,report_text
from custom_components.kay_premium.const import DEFAULT_CONFIG
bad=0;Z=ZoneInfo('America/Port-au-Prince')
def ok(n,c,x=''):
    global bad;bad+=not c;print('OK  ' if c else 'FAIL',n,'' if c else x)
class Man:
    def __init__(s):s.config=copy.deepcopy(DEFAULT_CONFIG);s.sent=[];s.log=[];s.problems=[];s.mode=None
    def note(s,t):s.log.append(t)
    def save(s):pass
    def set_mode(s,m):s.mode=m
    t=staticmethod(str)
    async def notify(s,t,urgent=False,action=None,raw=False):s.sent.append((t,urgent));return 1
R=lambda **k:{'id':'a','name':'Tès','on':True,'at':'19:00','offset':0,'days':[0,1,2,3,4,5,6],'do':{'type':'switch','entity_id':'switch.p','on':True},**k}
T=lambda *a:datetime(*a,tzinfo=Z).astimezone(ZoneInfo('UTC'))
async def main():
    h=HomeAssistant(tempfile.mkdtemp());h.config_entries=ConfigEntries(h,{});await h.config_entries.async_initialize()
    for m in(fr,lr,cr,ar,dr,er):
        if hasattr(m,'async_setup'):
            r=m.async_setup(h)
            if asyncio.iscoroutine(r):await r
        r=m.async_load(h,load_empty=True) if m in(ar,dr,er) else m.async_load(h)
        if asyncio.iscoroutine(r):await r
    await h.config.async_set_time_zone('America/Port-au-Prince');h.config.latitude,h.config.longitude=18.54,-72.34
    calls=[]
    async def sv(c):calls.append((c.domain,c.service,c.data.get('entity_id')))
    for s in('turn_on','turn_off'):h.services.async_register('switch',s,sv)
    h.states.async_set('switch.p','off');m=Man();s=Scheduler(h,m)
    async def go(a,b):calls.clear();s.last=a;await s.catch_up(b);return len(calls)
    m.config['routines']=[R()]
    ok('runs at its minute',await go(T(2026,12,29,18,59,1),T(2026,12,29,19,0,1))==1,calls)
    ok('not twice',(await s.catch_up(T(2026,12,29,19,1,1))) is None and len(calls)==1)
    ok('not before',await go(T(2026,12,29,18,58,1),T(2026,12,29,18,59,1))==0)
    ok('short delay still runs',await go(T(2026,12,29,18,59,1),T(2026,12,29,19,3,1))==1)
    ok('server was off: skipped',await go(T(2026,12,29,12,0),T(2026,12,29,21,0))==0)
    m.config['routines']=[R(on=False)];ok('off stays off',await go(T(2026,12,29,18,59,1),T(2026,12,29,19,0,1))==0)
    m.config['routines']=[R(days=[0])];ok('wrong day',await go(T(2026,12,29,18,59,1),T(2026,12,29,19,0,1))==0)
    ok('next monday',next_run(h,R(days=[0]),T(2026,12,29,12,0))==T(2027,1,4,19,0))
    ok('same day next week',next_run(h,R(days=[1]),T(2026,12,29,19,30))==T(2027,1,5,19,0))
    ok('no next when off',next_run(h,R(on=False),T(2026,12,29,12,0)) is None)
    sun=due_at(h,'sunset',0,datetime(2026,12,29).date()).astimezone(Z);ok('sunset is local evening',sun.day==29 and sun.hour==17,sun)
    ok('offset before sunset',due_at(h,'sunset',-30,sun.date())==sun-timedelta(minutes=30))
    m.config['routines']=[R(at='sunset',days=[1])];ok('sunset runs',await go(sun-timedelta(seconds=30),sun+timedelta(seconds=30))==1)
    m.config['routines']=[R(at='23:59',days=[1])];ok('late across midnight',await go(T(2026,12,29,23,58,59),T(2026,12,30,0,0,1))==1)
    async def boom(c):raise ValueError('x')
    h.services.async_register('fan','turn_on',boom);h.states.async_set('fan.v','off')
    m.sent.clear();m.config['routines']=[R(do={'type':'switch','entity_id':'fan.v','on':True}),R(id='b')]
    ok('one failing does not stop the next',await go(T(2026,12,29,18,59,1),T(2026,12,29,19,0,1))==1);ok('failure is told',len(m.sent)==1,m.sent)
    h.states.async_set('alarm_control_panel.x','disarmed',{'supported_features':7,'code_format':'number','code_arm_required':True});m.sent.clear()
    r=await s.run(R(do={'type':'mode','mode':'domi'}));ok('alarm needing a code is told, urgent',r['alarm']=='code_required' and m.sent and m.sent[0][1],(r,m.sent));ok('mode kept',m.mode=='domi')
    m.config['routines']=[];m.config['report']={'on':True,'at':'20:30'};m.sent.clear();await go(T(2026,12,29,20,29,1),T(2026,12,29,20,30,1));ok('report once a day',len(m.sent)==1,m.sent)
    h.states.async_set('lock.d','unlocked',{'friendly_name':'Pòt devan'});t=report_text(h,m.config,[{'text':'Batri ba.'}]);ok('report text',all(x in t for x in('Alam nan etenn','Pòt devan','Batri ba.')),t);print('    ',t)
    await h.async_stop(force=True);print('failed:',bad);sys.exit(bool(bad))
asyncio.run(main())
