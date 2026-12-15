/* No clock, title, or example in this file comes from a real calendar or alert. */
const sampleConditions = {
  test:{title:'National Weather Service test example',detail:'TEST ONLY · No action required. Silent screen rehearsal.'},
  civil:{title:'Sample public safety alert',detail:'TEST ONLY · Fictional civil alert. No action required.'},
  advisory:{title:'Sample dense fog advisory',detail:'TEST ONLY · Rotation continues.'},
  watch:{title:'Sample severe thunderstorm watch',detail:'TEST ONLY · Fictional watch. Rotation continues.'},
  warning:{title:'Sample severe thunderstorm warning',detail:'TEST ONLY · This fictional notice holds rotation.',
    scene:{id:'warning',title:'Sample severe thunderstorm warning',summary:'Fictional warning for Valley District.',
      cards:[
        {label:'Area',value:'Valley District',status:'Fictional coverage'},
        {label:'Instructions',value:'No action needed',status:'Sample only',layout:'lead'},
        {label:'Return',value:'Stop rehearsal',status:'Rotation resumes'},
      ]}},
};

function localDay(date){
  return [date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),
    String(date.getDate()).padStart(2,'0')].join('-');
}
function nextDay(date,days){
  return new Date(date.getFullYear(),date.getMonth(),date.getDate()+days);
}
function exampleWeek(now){
  const monday=nextDay(now,-(now.getDay()+6)%7);
  return [
    [0,'18:30','Dinner together'],[1,'All day','Library books due'],
    [2,'16:15','Trail walk'],[4,'19:00','Movie night'],[5,'10:00','Community market'],
  ].map(([day,clock,title])=>[localDay(nextDay(monday,day)),clock,title]);
}

function sampleWork(now){
  const monday=nextDay(now,-((now.getDay()+6)%7));
  const day=offset=>localDay(nextDay(monday,offset));
  return [
    {date:day(0),through:day(0),title:'Morning desk shift',start:'07:30',finish:'15:30',location:'Example Office',home:'16:05'},
    {date:day(2),through:day(2),title:'Field inventory',start:'08:00',finish:'16:00',
      stops:[{label:'Supply pickup',minutes:20},{label:'Site survey',minutes:35}]},
    {date:day(4),through:day(4),title:'Holiday',allDay:true,timeOff:true},
    {date:day(7),through:day(8),title:'Overnight support',start:'22:00',finish:'06:00',location:'Example Operations Center',home:'06:45 · next day'},
    {date:day(10),through:day(11),title:'Vacation',allDay:true,timeOff:true},
  ];
}
