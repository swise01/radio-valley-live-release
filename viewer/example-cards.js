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
      {label:'Today',value:'68',unit:'°F',source:'Sample forecast',forecastCondition:'Partly cloudy',status:'Low 47 °F',layout:'lead'},
      {label:'Tomorrow',value:'66',unit:'°F',source:'Sample forecast',forecastCondition:'Rain',status:'Low 49 °F'},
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
