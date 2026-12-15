"""Deterministic fictional HA registry and states; no credentials, URLs or real geometry."""
from datetime import datetime,timezone,timedelta
from device_profiles import FixtureAdapter, Registry, FIELDS, offer, public_plan

SCENARIOS=('mixed','single','renamed','no_dock','ambiguous_dock','denied','disconnected','other_account')

def fixture(scenario='mixed'):
    if scenario not in SCENARIOS: raise ValueError('Unknown fictional registry')
    now=datetime.now(timezone.utc)
    devices=[];entities=[];states=[]
    def device(did,name,via=None):
        devices.append({'id':did,'name':name,'disabled_by':None,'via_device_id':via})
    def entity(did,platform,config,domain,key,raw,unit='',cls='',options=None,disabled=None,age=0,
               translation=True,legacy=None):
        eid=f'{domain}.fixture_{did}_{key}'
        if scenario=='renamed' and did=='robot_a' and key=='clean_percent': eid='sensor.fixture_new_progress_name'
        attrs={'unit_of_measurement':unit,'device_class':cls}
        if options is not None: attrs['options']=options
        if domain=='image': attrs['entity_picture']='/fictional-map-not-served'
        entities.append({'id':f'{did}:{domain}:{key}', 'unique_id':f'{did}_{key}', 'entity_id':eid,'device_id':did,
                         'platform':platform,'config_entry_id':config,'translation_key':key if translation else None,
                         'disabled_by':disabled,'hidden_by':None})
        if disabled is None:
            states.append({'entity_id':eid,'state':str(raw),'attributes':attrs,'last_reported':(now-timedelta(seconds=age)).isoformat()})
    def robot(did,config):
        device(did,'Sample robot')
        devices[-1]['identifiers']=[['roborock','fixture_duid_'+did]]
        def add(domain,key,raw,**kw):entity(did,'roborock',config,domain,key,raw,**kw)
        add('vacuum','vacuum','cleaning',translation=False)
        add('sensor','battery',74,unit='%',cls='battery',translation=False)
        add('binary_sensor','battery_charging','off',cls='battery_charging',translation=False)
        add('sensor','current_room','Sample room',options=['Sample room','Example room'],cls='enum')
        add('sensor','clean_percent',38,unit='%')
        add('sensor','cleaning_time',19,unit='min')
        add('sensor','cleaning_area',21,unit='m²')
        add('sensor','last_clean_start',(now-timedelta(hours=6)).isoformat())
        add('sensor','last_clean_end',(now-timedelta(hours=5)).isoformat())
        add('sensor','vacuum_error','unavailable',options=['none','unknown_error'],cls='enum')
        add('sensor','main_brush_time_left',42,unit='h')
        add('sensor','filter_time_left',11,unit='h',disabled='user')
        add('image','map','2026-01-01T00:00:00+00:00',translation=False)
    def dock(did,via,config):
        device(did,'Sample dock',via if scenario=='single' else None)
        if via is not None and scenario!='single':
            devices[-1]['identifiers']=[['roborock','fixture_duid_'+via+'_dock']]
        else:
            devices[-1]['identifiers']=[['roborock','fixture_unlinked_'+did]]
        def add(domain,key,raw,**kw):entity(did,'roborock',config,domain,key,raw,**kw)
        add('binary_sensor','mop_drying_status','on')
        add('binary_sensor','clean_box_empty','off')
        add('binary_sensor','dirty_box_full','off')
        add('binary_sensor','clean_fluid_empty','unknown')
        add('sensor','mop_drying_remaining_time',38,unit='min')
        add('sensor','dock_error','none',options=['none','unknown_error'])
    def tempest(did,platform,config,temp):
        device(did,'Sample Tempest')
        def add(key,raw,**kw):entity(did,platform,config,'sensor',key,raw,**kw)
        add('air_temperature',temp,unit='°F',cls='temperature',translation=False)
        add('relative_humidity',68,unit='%',cls='humidity',translation=platform!='weatherflow')
        if platform=='weatherflow':
            add('station_pressure',29.6,unit='inHg')
            add('rain_accumulation_previous_minute',0,unit='mm',cls='precipitation',translation=False)
            add('rain_rate',0,unit='mm/h',cls='precipitation_intensity',translation=False)
        else:
            add('sea_level_pressure',30.1,unit='inHg')
            add('precip_accum_local_day',0.25,unit='in')
        add('wind_speed',7,unit='mph',cls='wind_speed',translation=False)
        add('wind_gust',17,unit='mph',cls='wind_speed')
        add('wind_direction',270,unit='°')
        add('dew_point',54,unit='°F',cls='temperature')
        add('feels_like',temp,unit='°F',cls='temperature',age=3600)
        add('solar_radiation',312,unit='W/m²',cls='irradiance',translation=platform!='weatherflow')
    robot('robot_a','robot_entry')
    if scenario!='no_dock':
        dock('dock_a',None if scenario=='ambiguous_dock' else 'robot_a','robot_entry')
    if scenario not in ('single','no_dock'):
        robot('robot_b','robot_entry')
        dock('dock_b','robot_b','robot_entry')
        if scenario=='ambiguous_dock': dock('dock_c',None,'robot_entry')
    tempest('tempest_a_local','weatherflow','local_entry',63)
    if scenario not in ('single','no_dock'):
        # No reliable cross-integration shared stable station identifier in HA's public registry.
        tempest('tempest_a_cloud','weatherflow_cloud','cloud_entry',64)
        tempest('tempest_b_local','weatherflow','local_entry',76)
    return {'scope':'fictional_account_2' if scenario=='other_account' else 'fictional_account_1',
            'status':scenario if scenario in ('denied','disconnected') else 'connected',
            'config/device_registry/list':devices,'config/entity_registry/list':entities,'get_states':states}

def handle_preview(store, payload, manual_mappings):
    profile=payload.get('profile')
    if profile not in FIELDS: raise ValueError('Choose Roborock or Tempest')
    scenario=payload.get('scenario','mixed')
    registry=Registry(FixtureAdapter(fixture(scenario)))
    action=payload.get('action')
    saved=store.read().get(profile)
    if action=='discover':
        return {'devices':registry.choices(profile),'saved':saved['selection'] if saved and saved['scope']==registry.scope else None, 'savedPresent':bool(saved), 'savedAccountMatches':not saved or saved['scope']==registry.scope}
    if action not in ('plan','save'): raise ValueError('Unknown preview operation')
    selection=payload.get('selection')
    if not isinstance(selection,dict): raise ValueError('Choose a device')
    if payload.get('new') is True:
        saved=None
    plan=offer(registry,profile,selection,payload.get('dock'),payload.get('overrides'),saved,manual_mappings)
    if action=='save': store.save(profile,plan)
    return public_plan(plan)


def local_only(settings,secrets):
    """Refuse real source configuration while the fictional-only flag is on."""
    return (not settings['useHomeAssistant'] and not settings['ha_url'] and
            not settings['weather']['enabled'] and not settings['video'] and
            not settings['warningVideo'] and not any(secrets.values()) and
            not any(settings['cameraAliases'].values()))
