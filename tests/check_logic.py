import asyncio,sys,tempfile;from datetime import timedelta
sys.dont_write_bytecode=True;sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parents[1]))
from homeassistant.core import HomeAssistant,Context
from homeassistant.helpers import area_registry as ar,device_registry as dr,entity_registry as er,floor_registry as fr,label_registry as lr,category_registry as cr
from custom_components.kay_premium import logic,const;import copy
def ok(n,c,x=''):print('OK  ' if c else 'FAIL',n,'' if c else x)
async def main():
    h=HomeAssistant(tempfile.mkdtemp())
    from homeassistant.config_entries import ConfigEntries
    h.config_entries=ConfigEntries(h,{});await h.config_entries.async_initialize()
    for m in(fr,lr,cr,ar,dr,er):
        if hasattr(m,'async_setup'):
            r=m.async_setup(h)
            if asyncio.iscoroutine(r):await r
        r=m.async_load(h,load_empty=True) if m in(ar,dr,er) else m.async_load(h)
        if asyncio.iscoroutine(r):await r
    for n,k in{'Salon':'s','Saldeben':'t','Sal a manje':'k','Chambre 1':'c','Pisin':'l','Biwo':'o','Living Room':'s','Garaj':'l','Ti chanm':'c','Twalèt envite':'t','Bedroom':'c','Office':'o'}.items():ok('kind '+n,logic.kind_of(n)==k,logic.kind_of(n))
    C=copy.deepcopy(const.DEFAULT_CONFIG);S=h.states.async_set;logic.AWAY_AFTER=logic.OFFLINE_AFTER=timedelta(seconds=-1)
    f=lambda st=True:[p['key'] for p in logic.find_problems(h,C,st)]
    ok('empty home',f()==[]);S('light.a','on');S('lock.d','unlocked',{'device_class':None});S('person.x','unknown');ok('unknown person is not away',f()==[],f())
    S('person.x','home');ok('home: quiet',f()==[],f());S('person.x','not_home');ok('away: light and lock',set(f())=={'lights','open:lock.d'},f())
    S('person.y','home');ok('one still home',f()==[],f())
    S('sensor.b','8',{'device_class':'battery'});S('sensor.b2','unavailable',{'device_class':'battery'});ok('battery',f()==['battery:sensor.b'],f())
    S('binary_sensor.w','on',{'device_class':'moisture'});ok('leak first',f()[0].startswith('urgent'),f());C['watch']['battery']=False;ok('watch off',len(f())==1,f())
    e=er.async_get(h);r=await logic.ModeRunner(h,C,Context()).run('soti');ok('missing services reported, not raised',r['failed']==['light.a'] and r['alarm']=='none',r)
    await h.async_stop(force=True)
asyncio.run(main())
