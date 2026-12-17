const exampleScenes=[{"id":"now","title":"Live from Radio Valley","eyebrow":"Around the valley","seconds":18,"cards":[]},{"id":"weather","title":"Valley Futurecast","eyebrow":"Local weather","seconds":20,"cards":[]},{"id":"comfort","title":"Comfort, in context","eyebrow":"Indoor climate","seconds":16,"cards":[]},{"id":"power","title":"Power & Energy","eyebrow":"Whole-home meter","seconds":16,"cards":[]},{"id":"backup","title":"Backup Power","eyebrow":"Power protection","seconds":14,"cards":[]},{"id":"calendar","title":"Family Calendar","eyebrow":"The week ahead","seconds":18,"cards":[]},{"id":"work","title":"Shift Calendar","eyebrow":"The workweek","seconds":18,"cards":[]},{"id":"cameras","title":"Cameras","eyebrow":"Household views","seconds":18,"cards":[]}];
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

function exampleWeek(){return []}
function sampleWork(){return []}
