"""Blackout, journal, doorbell and report rules, against a real Home Assistant core object. Run: python tests/check_house.py"""
import asyncio,copy,pathlib,sys,tempfile
sys.dont_write_bytecode=True;sys.path.insert(0,str(pathlib.Path(__file__).parents[1]))
from homeassistant.core import HomeAssistant,State
from homeassistant.config_entries import ConfigEntries
from homeassistant.helpers import area_registry as ar,category_registry as cr,device_registry as dr,entity_registry as er,floor_registry as fr,label_registry as lr
from homeassistant.util import dt as dt_util
from custom_components.kay_premium import power
from custom_components.kay_premium.bell import rang
from custom_components.kay_premium.const import DEFAULT_CONFIG
from custom_components.kay_premium.handover import build
from custom_components.kay_premium.journal import what_happened
from custom_components.kay_premium.pdf import width,wrap
bad=0
def ok(n,c,x=''):
    global bad;bad+=not c;print('OK  ' if c else 'FAIL',n,'' if c else x)
class Jo:
    def __init__(s):s.items=[]
    def add(s,k,w,**x):s.items.append(w)
class Man:
    def __init__(s):s.config=copy.deepcopy(DEFAULT_CONFIG);s.config['blackout'].update(on=True,plugs=['switch.a','switch.b'],gap=.15);s.outage=None;s.sent=[];s.journal=Jo()
    def note(s,t):pass
    def changed(s):pass
    async def notify(s,t,urgent=False,tag=None):s.sent.append(t)
async def world(disabled=False):
    h=HomeAssistant(tempfile.mkdtemp());h.config_entries=ConfigEntries(h,{});await h.config_entries.async_initialize()
    for m in(fr,lr,cr,ar,dr,er):
        if hasattr(m,'async_setup'):
            r=m.async_setup(h)
            if asyncio.iscoroutine(r):await r
        r=m.async_load(h,load_empty=True) if m in(ar,dr,er) else m.async_load(h)
        if asyncio.iscoroutine(r):await r
    e=er.async_get(h);x={'disabled_by':er.RegistryEntryDisabler.INTEGRATION} if disabled else {}
    P=e.async_get_or_create('binary_sensor','systemmonitor','p',original_device_class='battery_charging',suggested_object_id='alimentation',**x).entity_id
    B=e.async_get_or_create('sensor','systemmonitor','b',original_device_class='battery',suggested_object_id='batterie').entity_id
    m=Man();S=lambda i,v:h.states.async_set(i,v,{'device_class':'battery_charging'} if i==P else {'device_class':'battery'} if i==B else {})
    log=[]
    async def on(c):log.append((c.data['entity_id'],h.loop.time()));S(c.data['entity_id'] if isinstance(c.data['entity_id'],str) else c.data['entity_id'][0],'on')
    h.services.async_register('switch','turn_on',on);p=power.Power(h,m);stop=p.start()
    async def w(t=.15):await asyncio.sleep(t);await h.async_block_till_done()
    return h,m,p,S,w,P,B,log,stop
async def main():
    power.SURE_OUT=power.SURE_BACK=.06;power.WAIT=.5
    h,m,p,S,w,P,B,log,stop=await world(disabled=True);f=power.find(h);ok('disabled detector is reported, not used',f['sensor'] is None and f['off']==[P] and f['battery']==B,f)
    h,m,p,S,w,P,B,log,stop=await world();ok('finds the server battery in any language',power.find(h)=={'sensor':P,'battery':B,'off':[],'monitor':True},power.find(h))
    S('switch.a','off');S('switch.b','off');S(B,'88');S(P,'on');await w();ok('on mains: silent',not m.sent and p.mains() is True)
    S(P,'off');await w(.02);S(P,'on');await w();ok('a flicker says nothing',not m.sent and m.outage is None,m.sent)
    S(P,'unavailable');await w();ok('unsure: silent',not m.sent)
    S(P,'off');await w();ok('outage told with battery',m.sent==['Kouran an koupe. Sèvè a sou batri: 88 %.'] and m.outage,m.sent)
    S(B,'29');await w();S(B,'28');await w();ok('low battery told once',len(m.sent)==2 and '29' in m.sent[1],m.sent);S(B,'9');await w();ok('very low told',len(m.sent)==3,m.sent)
    m.outage=(dt_util.utcnow()-__import__('datetime').timedelta(minutes=42)).isoformat();S(P,'on');await w(.6)
    ok('back, with minutes',m.sent[3:]==['Kouran an tounen apre 42 minit.'] and m.outage is None,m.sent);ok('plugs one by one',len(log)==2 and log[1][1]-log[0][1]>=.14,log);ok('journal',m.journal.items==['power_out','power_back'])
    h,m,p,S,w,P,B,log,stop=await world();m.outage='2026-12-30T10:00:00+00:00';S('switch.a','unavailable');S('switch.b','off');S(P,'on');p.evaluate();await w(2.6)
    ok('server died in the outage: still finishes',m.outage is None and len(log)==1,log);ok('a plug that stays away is told',m.sent[-1].startswith('1 priz'),m.sent)
    h,m,p,S,w,P,B,log,stop=await world();S('switch.a','off');S('switch.b','off');S(P,'on');S(P,'off');await w();S(P,'on');await w(.1);S(P,'off');await w(.4);ok('fails again: remaining plugs wait',len(log)<2 and m.outage,log)
    m.config['blackout']['on']=False;p.evaluate();ok('switched off: forgets the outage',m.outage is None);stop()
    m.config['blackout'].update(on=True,sensor='sensor.ups');h.states.async_set('sensor.ups','OB DISCHRG');ok('UPS on battery',p.mains() is False);h.states.async_set('sensor.ups','OL CHRG');ok('UPS on line',p.mains() is True)
    X=lambda e,s,c=None:State(e,s,{'device_class':c} if c else {});W=what_happened;D='binary_sensor.d'
    ok('door opens',W(X(D,'off','door'),X(D,'on','door'))==('door','opened'));ok('door closing is not kept',W(X(D,'on','door'),X(D,'off','door')) is None);ok('coming back online is not opening',W(X(D,'unavailable','door'),X(D,'on','door')) is None and W(None,X(D,'on','door')) is None)
    ok('a blind is not a door',W(X('cover.c','closed','blind'),X('cover.c','opening','blind')) is None and W(X('cover.c','closed','garage'),X('cover.c','opening','garage'))==('door','opened') and W(X('cover.c','opening','garage'),X('cover.c','open','garage')) is None)
    ok('alarm',W(X('alarm_control_panel.a','arming'),X('alarm_control_panel.a','armed_away'))==('alarm','armed_away') and W(X('alarm_control_panel.a','disarmed'),X('alarm_control_panel.a','arming')) is None)
    R=lambda a,b,e='event.b':rang({'new_state':X(e,b),'old_state':X(e,a) if a else None})
    ok('bell: first ring counts, restart does not',R('unknown','2026') and R('2025','2026') and not R(None,'2026') and not R('unavailable','2026') and not R('2026','unavailable'));ok('bell sensor: only the start',R('off','on','binary_sensor.b') and not R('on','off','binary_sensor.b'))
    ok('wrap keeps every letter',''.join(wrap('a'*300+' fen',10,100)).replace(' ','')=='a'*300+'fen' and all(width(l,10)<=100 for l in wrap('mo '*80,10,100)))
    facts={'brand':{'name':'A (B) \\ C','color':'#2266aa','logo':'data:image/png;base64,AAAA','note':'x\ny'},'home':'Kay','date':'30/12/2026','areas':2,'rooms':{'Salon':[('Limyè é ñ 😀','M')]*90},'functions':[('Woutin',True)],'problems':[]}
    b=build(facts,lambda t:t);ok('report: bad logo is skipped, long lists get more pages',b[:5]==b'%PDF-' and b.count(b'/Type /Page ')>=3 and b.rstrip().endswith(b'%%EOF'))
    print('failed:',bad)
asyncio.run(main())
