"""Vacation plan rules. Run: python tests/check_vacation.py"""
import pathlib,sys
from datetime import date,datetime,timedelta,timezone
sys.dont_write_bytecode=True;sys.path.insert(0,str(pathlib.Path(__file__).parents[1]))
from custom_components.kay_premium.vacation import evening
from custom_components.kay_premium.i18n import Words
bad=0
def ok(n,c,x=''):
    global bad;bad+=not c;print('OK  ' if c else 'FAIL',n,'' if c else x)
R={'sal':'s','kiz':'k','ch':'c','tw':'t','lak':'l'};S=datetime(2026,12,29,22,0,tzinfo=timezone.utc);E=S+timedelta(hours=4)
P=[evening('a',date(2026,1,1)+timedelta(days=i),S,E,R) for i in range(300)]
ok('same day, same plan',P[5]==evening('a',date(2026,1,6),S,E,R));ok('days differ',len({str(p) for p in P})>290);ok('inside the evening',all(S<=a<b<=E for p in P for a,b,_ in p))
ok('no outdoor light',all(r!='lak' for p in P for *_,r in p));ok('living room every day',all(any(r=='sal' and b-a>timedelta(hours=2) for a,b,r in p) for p in P))
ok('dark after the end',all(max(b for a,b,_ in p)<=E for p in P));ok('no rooms, no plan',evening('a',date(2026,1,1),S,E,{})==[]);ok('short evening',evening('a',date(2026,1,1),S,S+timedelta(minutes=5),R)==[])
w=Words({'{}: batri a rete {} %.':{'en':'{}: battery at {} %.'},'Chanm':{'en':'Bedroom'}})
ok('gaps',w.tr('Pòt (1): batri a rete 12 %.','en')=='Pòt (1): battery at 12 %.');ok('names in gaps',w.tr('Chanm: batri a rete 9 %.','en')=='Bedroom: battery at 9 %.');ok('unknown stays',w.tr('Lòt','en')=='Lòt');ok('creole stays',w.tr('Chanm','ht')=='Chanm')
import asyncio,copy,tempfile
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntries
from homeassistant.helpers import area_registry as ar,category_registry as cr,device_registry as dr,entity_registry as er,floor_registry as fr,label_registry as lr
from custom_components.kay_premium.vacation import Vacation
from custom_components.kay_premium.const import DEFAULT_CONFIG
class Man:
    seed='q';lit=[]
    def __init__(s):s.config=copy.deepcopy(DEFAULT_CONFIG);s.config['vacation']={'on':True,'until':'22:30'}
    def save(s):pass
async def night():
    h=HomeAssistant(tempfile.mkdtemp());h.config_entries=ConfigEntries(h,{});await h.config_entries.async_initialize()
    for m in(fr,lr,cr,ar,dr,er):
        if hasattr(m,'async_setup'):
            r=m.async_setup(h)
            if asyncio.iscoroutine(r):await r
        r=m.async_load(h,load_empty=True) if m in(ar,dr,er) else m.async_load(h)
        if asyncio.iscoroutine(r):await r
    await h.config.async_set_time_zone('America/Curacao');h.config.latitude,h.config.longitude=12.1,-68.9
    for n in('Salon','Kizin','Chanm','Twalèt','Lakou'):
        a=ar.async_get(h).async_create(n);e=er.async_get(h).async_get_or_create('light','x',n,suggested_object_id=n.lower());er.async_get(h).async_update_entity(e.entity_id,area_id=a.id);h.states.async_set(e.entity_id,'off')
    async def on(c):[h.states.async_set(e,'on') for e in ([c.data['entity_id']] if isinstance(c.data['entity_id'],str) else c.data['entity_id'])]
    async def off(c):[h.states.async_set(e,'off') for e in ([c.data['entity_id']] if isinstance(c.data['entity_id'],str) else c.data['entity_id'])]
    h.services.async_register('light','turn_on',on);h.services.async_register('light','turn_off',off)
    m=Man();v=Vacation(h,m);lit=lambda:{s.entity_id for s in h.states.async_all('light') if s.state=='on'};seen=set();first=last=None
    t=datetime(2026,12,29,16,0,tzinfo=timezone.utc)
    for i in range(16*60):
        if i==420:v=Vacation(h,m)  # a restart in the evening
        await v.look(t+timedelta(minutes=i));now=lit();seen|=now
        if now:first=first or i;last=i
    loc=lambda i:(t+timedelta(minutes=i)-timedelta(hours=4)).strftime('%H:%M')
    ok('real evening: lit after sunset, dark by 22:46',first and '18:00'<=loc(first)<='18:50' and '22:00'<=loc(last)<='22:46' and not lit(),(loc(first or 0),loc(last or 0)));ok('several rooms, never the yard',len(seen)>=3 and 'light.lakou' not in seen,seen);print('    ',loc(first),loc(last),sorted(seen))
    m.config['vacation']['on']=True;await v.look(t+timedelta(minutes=450));a=lit();m.config['vacation']['on']=False;await v.look(t+timedelta(minutes=451));ok('switched off: its lights go off',a and not lit(),(a,lit()));await h.async_stop(force=True)
asyncio.run(night())
print('failed:',bad);sys.exit(bool(bad))
