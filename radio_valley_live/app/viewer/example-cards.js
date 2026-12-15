/* Editable fictional scene and card definitions. All public readings are invented. */
const exampleScenes = [
  {id:'now', title:'Live from Radio Valley', eyebrow:'Around the valley', seconds:18,
    summary:'Your local station for weather and household updates.',
    cards:[
      {label:'Outside',value:'63',unit:'°F',source:'Sample weather station',status:'Partly cloudy',layout:'lead'},
      {label:'Indoor',value:'71',unit:'°F',source:'Sample thermostat',status:'Comfortable'},
      {label:'Whole-home draw',value:'1.82',unit:'kW',source:'Sample main meter',status:'Steady'},
    ]},
  {id:'weather', title:'Valley Futurecast', eyebrow:'Local weather', seconds:20,
    summary:'A sample forecast for Valley District.',
    cards:[
      {label:'Today',value:'68',unit:'°F',source:'Sample forecast',status:'Low 47 °F',layout:'lead'},
      {label:'Tomorrow',value:'66',unit:'°F',source:'Sample forecast',status:'Low 49 °F'},
      {label:'Rain today',value:'0.00',unit:'in',source:'Sample rain gauge',status:'Daily total'},
    ]},
  {id:'comfort', title:'Comfort, in context', eyebrow:'Indoor climate', seconds:16,
    summary:'Conditions and setpoints at a glance.',
    cards:[
      {label:'Indoor',value:'71',unit:'°F',source:'Sample thermostat',status:'44% humidity'},
      {label:'Heat set to',value:'68',unit:'°F',source:'Sample thermostat',status:'Target'},
      {label:'Cool set to',value:'74',unit:'°F',source:'Sample thermostat',status:'Target'},
    ]},
  {id:'power', title:'Power & Energy', eyebrow:'Whole-home meter', seconds:16,
    summary:'Fictional demand and energy readings.',
    cards:[
      {label:'Demand',value:'1.82',unit:'kW',source:'Sample main meter',status:'Instantaneous',layout:'lead'},
      {label:'Energy today',value:'8.4',unit:'kWh',source:'Sample main meter',status:'Daily total'},
      {label:'Peak today',value:'3.6',unit:'kW',source:'Sample main meter',status:'Daily maximum'},
      {label:'Solar export',value:'0',unit:'W',source:'Sample inverter',status:'Current export'},
      {label:'Energy estimate',value:'$1.46',unit:'',source:'Sample electricity rate',status:'Estimated usage charge today'},
    ]},
  {id:'storage', title:'Storage & Uptime', eyebrow:'System status', seconds:16,
    summary:'A fictional service and backup overview.',
    cards:[
      {label:'Space available',value:'1.4',unit:'TB',source:'Sample storage pool',status:'Healthy',layout:'lead'},
      {label:'Host uptime',value:'8',unit:'days',source:'Sample host',status:'Online'},
      {label:'Latest backup',value:'02:15',clock:true,unit:'',source:'Sample backup run',status:'Completed today'},
      {label:'Service checks',value:'4 / 4',unit:'',source:'Sample health readout',status:'Responding'},
    ]},
  {id:'backup', title:'Backup Power', eyebrow:'Power protection', seconds:14,
    summary:'A fictional backup unit supplied by utility power.',
    cards:[
      {label:'Estimated runtime',value:'42',unit:'min',source:'Sample UPS',status:'At 24% load',layout:'lead'},
      {label:'Battery charge',value:'96',unit:'%',source:'Sample UPS',status:'Charging'},
      {label:'Source',value:'Utility',unit:'',source:'Sample UPS',status:'Online'},
    ]},
  {id:'calendar', title:'Family Calendar', eyebrow:'The week ahead', seconds:18,
    summary:'A fictional week for a household calendar.', cards:[]},
  {id:'work', title:'Work Dispatch', eyebrow:'The workweek', seconds:18, demoEnabled:false,
    summary:'An optional working calendar with separate settings.', cards:[]},
  {id:'cameras', title:'Cameras', eyebrow:'Household views', seconds:18, demoEnabled:false,
    summary:'An optional local camera scene.', cards:[]},
];

// Demo-only comparison cards. The built-in cards and their readings stay identical.
const exampleAddedCards = {now:[
  {id:'sample-zero',label:'Solar export',value:'0',unit:'W',layout:'wide',status:'Instantaneous',source:'Sample data'},
  {id:'sample-pump',label:'Pump mode',value:'On',layout:'normal',status:'Device state',source:'Sample data'},
  {id:'sample-energy',label:'Energy today',value:'8.4',unit:'kWh',layout:'normal',status:'Daily total',source:'Sample data'},
]};

const exampleValPools = {
  "now": [
    {
      "id": "val20.single_scene_now.012",
      "text": "Some stations have a helicopter. We have a very good screen."
    },
    {
      "id": "val20.single_scene_now.007",
      "text": "I got into broadcasting for the glamour. This is a fascinating development."
    },
    {
      "id": "val20.single_scene_now.002",
      "text": "If this were any more local, you'd have to put a stamp on me."
    }
  ],
  "power": [
    {
      "id": "val20.single_scene_power.001",
      "text": "I applied for a job with the power company. They said I lacked potential."
    },
    {
      "id": "val20.single_scene_power.003",
      "text": "I considered a career in electrical engineering, but I couldn't find an outlet."
    },
    {
      "id": "val16.single_scene_power.001",
      "text": "And now for current affairs. Sorry, I couldn't resist."
    }
  ],
  "comfort": [
    {
      "id": "val16.single_scene_climate.001",
      "text": "And now, the indoor weather report. Yes, we have one of those too."
    },
    {
      "id": "val20.single_scene_climate.001",
      "text": "An entire page devoted to why we invented indoors."
    },
    {
      "id": "val20.single_scene_climate.007",
      "text": "I always thought climate reporting would involve a lot more travel."
    }
  ],
  "weather": [
    {
      "id": "val20.single_scene_weather.001",
      "text": "I tried to start a weather fan club. It was mostly people interested in wind."
    },
    {
      "id": "val16.single_scene_weather.012",
      "text": "I went into weather reporting for the atmosphere."
    },
    {
      "id": "val20.single_scene_weather.004",
      "text": "Weather time. The sky has never agreed to an interview."
    }
  ],
  "backup": [
    {
      "id": "val20.single_scene_ups.001",
      "text": "Welcome to the department of just-in-case."
    },
    {
      "id": "val20.single_scene_ups.005",
      "text": "There is a whole page devoted to plan B. I rather like that."
    },
    {
      "id": "val20.single_scene_ups.006",
      "text": "The backup department is named after the best plan to have and never need."
    }
  ],
  "storage": [
    {
      "id": "val20.single_scene_systems.002",
      "text": "I have a joke about UDP, but you might not get it."
    },
    {
      "id": "val20.single_scene_systems.011",
      "text": "I have a joke about recursion, but first I have a joke about recursion."
    }
  ]
};

// Expanded demo-only pages; these do not register installed scenes or use live data.
const possibleExtraScenes = [
  {id:'water',title:'Water & Utilities',eyebrow:'Sample utility desk',seconds:16,summary:'Example custom integration · requires local meter mappings.',cards:[{label:'Water today',value:'48',unit:'gal',source:'Fictional meter'},{label:'Current water flow',value:'0.4',unit:'gpm',source:'Fictional meter'},{label:'Energy for water heat',value:'3.1',unit:'kWh',source:'Fictional energy reading'}]},
  {id:'safety',title:'House Watch',eyebrow:'Sample household status',seconds:16,summary:'Example private custom page · fictional sensors; not a safety guarantee.',cards:[{label:'Sample contact A',value:'Closed',source:'Fictional contact'},{label:'Sample contact B',value:'Open',source:'Fictional contact'},{label:'Sample system',value:'Available',source:'Fictional status'}]},
  {id:'laundry',title:'Laundry',eyebrow:'Sample appliance desk',seconds:16,summary:'Example custom integration · verified local cycle states required.',cards:[{label:'Washer',value:'Running',source:'Fictional appliance state'},{label:'Dryer',value:'Idle',source:'Fictional appliance state'},{label:'Energy today',value:'1.6',unit:'kWh',source:'Fictional meter'}]},
];
const possibleCards = {
 now:[{label:'Next update',value:'On schedule',source:'Fictional station'}],
 power:[{label:'Sample circuit A',value:'620',unit:'W',source:'Fictional circuit'},{label:'Sample circuit B',value:'210',unit:'W',source:'Fictional circuit'}],
 comfort:[{label:'Outdoor temperature',value:'63',unit:'°F',source:'Fictional sensor'},{label:'Air humidity',value:'44',unit:'%',source:'Fictional sensor'}],
 backup:[{label:'Network link',value:'Available',source:'Fictional health check'},{label:'Sample UPS 2',value:'98',unit:'%',source:'Fictional UPS'}]
};
const demoStarterOrder=['now','weather','power','comfort','backup','calendar','work','cameras'];
const demoPossibleOrder=['now','weather','power','comfort','storage','calendar','water','safety','backup','laundry','cameras','work'];
function demoScenes(mode){
 const possible=mode==='possible'; const all=[...exampleScenes,...possibleExtraScenes];
 return (possible?demoPossibleOrder:demoStarterOrder).map(id=>{
   const row=all.find(x=>x.id===id);return {...row,cards:[...row.cards,...(possible?possibleCards[id]??[]:[])]};
 });
}
