"""Auto-arm rules, against a real Home Assistant core object. Run: python tests/check_auto.py"""
import asyncio,copy,pathlib,sys,tempfile
sys.dont_write_bytecode=True;sys.path.insert(0,str(pathlib.Path(__file__).parents[1]))
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntries
from homeassistant.helpers import area_registry as ar,category_registry as cr,device_registry as dr,entity_registry as er,floor_registry as fr,label_registry as lr
from custom_components.kay_premium.auto import AutoArm
from custom_components.kay_premium.const import DEFAULT_CONFIG
bad=0
def ok(n,c,x=''):
    global bad;bad+=not c;print('OK  ' if c else 'FAIL',n,'' if c else x)
class Man:
    def __init__(s):s.config=copy.deepcopy(DEFAULT_CONFIG);s.config['auto']={'leave':True,'back':True,'minutes':.002,'people':['person.a','person.b']};s.started=True;s.auto_armed=False;s.sent=[];s.log=[]
    def note(s,t):s.log.append(t)
    def save(s):pass
    async def notify(s,t,urgent=False):s.sent.append((t,urgent))
async def world(code=False,**auto):
    h=HomeAssistant(tempfile.mkdtemp());h.config_entries=ConfigEntries(h,{});await h.config_entries.async_initialize()
    for m in(fr,lr,cr,ar,dr,er):
        if hasattr(m,'async_setup'):
            r=m.async_setup(h)
            if asyncio.iscoroutine(r):await r
        r=m.async_load(h,load_empty=True) if m in(ar,dr,er) else m.async_load(h)
        if asyncio.iscoroutine(r):await r
    m=Man();m.config['auto'].update(auto);at={'supported_features':3,**({'code_format':'number','code_arm_required':True} if code else {})}
    S=lambda e,v,a=None:h.states.async_set(e,v,a);S('alarm_control_panel.x','disarmed',at)
    async def arm(c):S('alarm_control_panel.x','armed_away',at)
    async def dis(c):S('alarm_control_panel.x','disarmed',at)
    h.services.async_register('alarm_control_panel','alarm_arm_away',arm);h.services.async_register('alarm_control_panel','alarm_disarm',dis)
    S('person.a','home');S('person.b','home');u=AutoArm(h,m);u.start()
    async def wait(t=.3):await asyncio.sleep(t);await h.async_block_till_done()
    return h,m,S,wait,(lambda:h.states.get('alarm_control_panel.x').state),at
async def main():
    h,m,S,w,al,at=await world()
    S('person.a','not_home');await w();ok('one still home: not armed',al()=='disarmed')
    S('person.b','not_home');await w(.02);ok('waits first',al()=='disarmed');await w();ok('all left: armed',al()=='armed_away' and m.auto_armed,m.sent)
    S('person.a','unavailable');S('person.a','home');await w();ok('phone reconnecting does not disarm',al()=='armed_away')
    S('person.a','not_home');S('person.a','home');await w();ok('someone returns: disarmed',al()=='disarmed' and not m.auto_armed,m.sent)
    S('alarm_control_panel.x','armed_away',at);S('person.a','not_home');S('person.a','home');await w();ok('armed by hand: left alone',al()=='armed_away')
    h,m,S,w,al,at=await world()
    S('person.a','not_home');S('person.b','not_home');await w(.02);S('person.b','home');await w();ok('back before the end: cancelled',al()=='disarmed')
    S('person.b','unknown');await w();ok('unsure phone: not armed',al()=='disarmed')
    h,m,S,w,al,at=await world()
    S('person.a','not_home');S('person.b','not_home');await w();S('alarm_control_panel.x','triggered',at);S('person.a','home');await w();ok('ringing: never turned off',al()=='triggered')
    h,m,S,w,al,at=await world(code=True)
    S('person.a','not_home');S('person.b','not_home');await w();ok('needs a code: says so, urgent',al()=='disarmed' and not m.auto_armed and m.sent and m.sent[0][1],m.sent)
    h,m,S,w,al,at=await world(back=False)
    S('person.a','not_home');S('person.b','not_home');await w();S('person.a','home');await w();ok('return off: stays armed',al()=='armed_away')
    h,m,S,w,al,at=await world(people=[])
    S('person.a','not_home');S('person.b','not_home');await w();ok('nobody chosen: never arms',al()=='disarmed')
    h,m,S,w,al,at=await world(leave=False)
    S('person.a','not_home');S('person.b','not_home');await w();ok('switched off: never arms',al()=='disarmed')
    print('failed:',bad)
asyncio.run(main())
