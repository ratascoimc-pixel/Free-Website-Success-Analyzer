/* A1 applicable-check scoring; keep in sync with scanner.score. */
(function(root){
  'use strict';
  function stats(items){
    const passed=items.filter(c=>c.status==='pass').length,failed=items.filter(c=>c.status==='fail').length,na=items.filter(c=>c.status==='na').length,total=items.length,applicable=total-na,review=applicable-passed-failed;
    const pct=n=>applicable?(n===applicable?100:Math.min(99,Math.round(n/applicable*100))):null;
    return {score:pct(passed),passed,failed,review,na,total,applicable,completion:pct(passed+failed),completed_pass_rate:passed+failed?(failed===0?100:Math.min(99,Math.round(100*passed/(passed+failed)))):null};
  }
  function summary(checks){const {score:overall,...s}=stats(checks);const categories={};for(const cat of new Set(checks.map(c=>c.category)))categories[cat]=stats(checks.filter(c=>c.category===cat));return {...s,overall,categories};}
  function recalculate(report){report.scoring_method='applicable-pass-v1';report.summary=summary(report.checks);for(const p of report.pages||[])if(p.status==='scanned')p.summary=summary(report.checks.filter(c=>c.page_url===p.url));return report;}
  function samePage(a,b){try{const x=new URL(a),y=new URL(b);return x.origin===y.origin&&x.pathname.replace(/\/$/,'')===y.pathname.replace(/\/$/,'');}catch{return false;}}
  function applyLighthouse(report,page,result){
    const c=report.checks.find(x=>(x.check_id||x.id)==='transfer'&&samePage(x.page_url||report.url,page));
    if(!c||!samePage(result.url,page))return false;
    const p=result.scores?.performance,m=result.metric_values||{};
    const values=[p,m['largest-contentful-paint'],m['total-blocking-time'],m['cumulative-layout-shift']];
    const known=values.every(v=>typeof v==='number'&&Number.isFinite(v)&&v>=0);
    const bad=(typeof p==='number'&&p<90)||(typeof m['largest-contentful-paint']==='number'&&m['largest-contentful-paint']>2500)||(typeof m['total-blocking-time']==='number'&&m['total-blocking-time']>200)||(typeof m['cumulative-layout-shift']==='number'&&m['cumulative-layout-shift']>0.1);
    c.status=bad?'fail':known?'pass':'review';c.title='Mobile performance target';
    c.evidence=`Mobile Lighthouse ${p??'not available'}/100; LCP ${result.metrics?.['largest-contentful-paint']??'not measured'}; TBT ${result.metrics?.['total-blocking-time']??'not measured'}; CLS ${result.metrics?.['cumulative-layout-shift']??'not measured'}. Target: 90+ performance, LCP ≤2.5 s, TBT ≤200 ms and CLS ≤0.1. ${result.created||''}`;
    c.verification={method:'Lighthouse mobile lab',created:result.created};recalculate(report);return true;
  }
  function verifiedReport(raw,records){const r=JSON.parse(JSON.stringify(raw));for(const c of r.checks){const v=records[c.id];if(c.status!=='review'||!v||!['pass','fail','na'].includes(v.status)||typeof v.evidence!=='string'||!v.evidence.trim())continue;c.original_status='review';c.status=v.status;c.verification={method:'Staff-recorded manual verification',evidence:v.evidence.trim(),created:v.created};c.evidence+=' | Staff verification: '+v.evidence.trim();}return recalculate(r);}
  root.A1Score={samePage,summary,recalculate,applyLighthouse,verifiedReport};
})(typeof module==='object'&&module.exports?module.exports:window);
