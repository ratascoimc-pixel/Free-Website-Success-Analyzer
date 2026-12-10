'use strict';
const $=id=>document.getElementById(id);let report=null;let speedRequest=0;let speedEnabled=false;let estimateEnabled=false;let aiEnabled=false;let estimateId=null;let scanGeneration=0;let aiBusy=false;let estimateBusy=false;let lighthouseBusy=false;let estimateFailed=false;
const providers={'Google Search':'https://www.google.com/search?q=','ChatGPT':'https://chatgpt.com/','Gemini':'https://gemini.google.com/','Perplexity':'https://www.perplexity.ai/','Copilot':'https://copilot.microsoft.com/'};
function node(tag,txt,cls){const n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;if(cls)n.className=cls;return n}
async function api(path,body){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const j=await r.json();if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:'Check the entered information and try again.');return j}
function download(obj,name){const link=node('a');link.href=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:'application/json'}));link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)}
function finding(c){const f=node('article',undefined,'finding');const head=node('div',undefined,'finding-head');head.append(node('span',c.status.toUpperCase(),`pill ${c.status}`),node('strong',c.title),node('span',c.category+' • '+c.priority,'small'));f.append(head);if(c.page_url)f.append(node('p',(c.scope==='site'?'Site-level check: ':'Page: ')+c.page_url,'small'));f.append(node('p',c.evidence));if(c.status!=='pass'&&c.status!=='na')f.append(node('p','Recommended action: '+c.fix,'small'));return f}
function countCard(title,value,description,kind){const card=node('div',undefined,'metric summary-'+kind);card.append(node('h3',title),node('div',String(value),'num'),node('p',description,'small'));return card}
function renderScores(){const s=A1Score.summary(report.checks),cov=report.coverage;report.summary=s;$('report').hidden=false;renderQuickSummary();
$('overall').textContent=`Preliminary assessment — ${s.failed?'Issues detected':s.review?'Additional verification needed':'Completed sample'}`;
$('reportTitle').textContent=report.business+' — website report';$('reportMeta').textContent=report.url+' • '+new Date(report.created).toLocaleString();
$('counts').textContent=`${cov.scanned} public page${cov.scanned===1?'':'s'} scanned • ${s.total} listed checks • limited initial-HTML sample`;
$('summarycards').replaceChildren(countCard('Completed tests passed',s.completed_pass_rate===null?'N/A':s.completed_pass_rate+'%',`${s.passed} of ${s.passed+s.failed} completed tests passed`,'pass'),countCard('Detected issues',s.failed,'Confirmed failures to investigate','fail'),countCard('Awaiting review',s.review,'Not yet verified; professional review needed','review'),countCard('Assessment coverage',s.completion===null?'N/A':s.completion+'%',`${s.passed+s.failed} of ${s.applicable} applicable checks verified; ${s.na} not applicable`,'coverage'));
$('categories').replaceChildren();Object.entries(s.categories).forEach(([key,v])=>{const card=node('div',undefined,'metric');card.append(node('h3',key),node('div',v.completed_pass_rate===null?'Not tested':v.completed_pass_rate+'% passed','category-num '+(v.completed_pass_rate===100?'score-good':'')),node('p',`${v.passed} / ${v.passed+v.failed} completed passed • ${v.completion??'N/A'}% coverage • ${v.failed} issues • ${v.review} awaiting review`,'small'));if(v.na)card.append(node('p',v.na+' not applicable','small'));$('categories').append(card)});
$('pagecoverage').replaceChildren(node('p',`${cov.scanned} of ${cov.attempted} attempted pages scanned; maximum ${cov.limit} pages per free scan.`),node('p',cov.selection,'small'));if(cov.discovered_candidates)$('pagecoverage').append(node('p',`${cov.discovered_candidates} additional candidate URLs identified (not a complete page count).`,'small'));if(cov.skipped_by_policy)$('pagecoverage').append(node('p',`${cov.skipped_by_policy} candidate URLs excluded by scan policy.`,'small'));if(cov.additional_scan_note)$('pagecoverage').append(node('p',cov.additional_scan_note,'note'));
$('pagelist').replaceChildren();for(const p of report.pages){const row=node('article',undefined,'finding');row.append(node('strong',p.primary?'Submitted page':'Additional page'),node('p',p.url,'page-url'));if(p.status==='scanned')row.append(node('p',`${p.summary.passed} passed • ${p.summary.failed} issues • ${p.summary.review} awaiting review`,'small'));else row.append(node('p','Not scanned: '+p.reason,'error'));$('pagelist').append(row)}
const sorted=[...report.checks].sort((a,b)=>(a.priority==='high'?-1:0)-(b.priority==='high'?-1:0));$('findings').replaceChildren();$('reviews').replaceChildren();$('passedchecks').replaceChildren();const fails=sorted.filter(c=>c.status==='fail'),reviews=sorted.filter(c=>c.status==='review');if(!fails.length)$('findings').append(node('p','No failures detected in the automated checks performed on the sampled pages.','note'));fails.forEach(c=>$('findings').append(finding(c)));if(!reviews.length)$('reviews').append(node('p','No review-only items in this initial scan.'));reviews.forEach(c=>$('reviews').append(finding(c)));const detail=node('details');detail.append(node('summary','View '+s.passed+' passed checks'));sorted.filter(x=>x.status==='pass').forEach(c=>detail.append(finding(c)));$('passedchecks').append(detail);const na=sorted.filter(c=>c.status==='na');if(na.length){const d=node('details');d.append(node('summary','View '+na.length+' not-applicable initial HTML checks'));na.forEach(c=>d.append(finding(c)));$('passedchecks').append(d)}}
function render(){renderScores();$('speedpage').disabled=false;$('speedpage').replaceChildren();for(const p of report.pages.filter(p=>p.status==='scanned')){const opt=node('option',p.url);opt.value=p.url;$('speedpage').append(opt)}$('aiquery').value='';$('queryselect').value='';refreshQuestion();$('speedresults').replaceChildren();$('psilink').href='https://pagespeed.web.dev/analysis?url='+encodeURIComponent(report.url)+'&form_factor=mobile';$('speedstatus').textContent=speedEnabled?'Not tested yet — run the mobile test below.':'Lighthouse is not configured on this server yet.';$('speedbtn').disabled=!speedEnabled;$('speedall').disabled=!speedEnabled;showObservations();renderAI();refreshEstimate()}
function showObservations(){const el=$('observations');el.replaceChildren();if(!report.observations.length){el.append(node('p','No discovery observations recorded. Status: not tested.','note'));return}const t=node('table');const h=node('thead');const row=node('tr');['Platform','Query','Result','Evidence','Date'].forEach(x=>row.append(node('th',x)));h.append(row);t.append(h);const body=node('tbody');report.observations.forEach(o=>{const r=node('tr');[o.platform,o.query,o.outcome,o.evidence,new Date(o.created).toLocaleDateString()].forEach(x=>r.append(node('td',x)));body.append(r)});t.append(body);const wrapper=node('div',undefined,'table-scroll');wrapper.append(t);el.append(wrapper)}
let progressTimer;
function showProgress(value) {
  $('scanprogressfill').style.width = value + '%';
  const percent = Math.floor(value);
  $('scanprogress').setAttribute('aria-valuenow', String(percent));
  $('scanprogresspercent').textContent = percent + '%';
}
function stopProgress() {
  clearInterval(progressTimer);
  $('scanprogress').removeAttribute('data-running');
}
function updateScanProgress(finished, message) {
  stopProgress();
  const starts = [0, 34, 68, 100];
  const limits = [32, 66, 96];
  const durations = [10000, 20000, 30000];
  const start = starts[finished];
  showProgress(start);
  $('status').textContent = message;
  if (finished === 3) return;
  $('scanprogress').setAttribute('data-running', '');
  const started = performance.now();
  progressTimer = setInterval(() => {
    const elapsed = performance.now() - started;
    const fraction = 1 - Math.exp(-elapsed / durations[finished]);
    showProgress(start + (limits[finished] - start) * fraction);
  }, 250);
}
let initialPassRate = null;
function renderQuickSummary() {
  $('quicksummary').hidden = false;
  $('quickscan').textContent = initialPassRate === null
    ? 'Initial website scan pass rate: N/A'
    : `Initial website scan pass rate: ${initialPassRate}%`;
  const mobile = report.lighthouse_by_page[report.url];
  const scores = $('quickmobile');
  scores.replaceChildren();
  if (mobile) {
    scores.append(node('p', 'Mobile Lighthouse · submitted page', 'small'));
    const values = Object.entries(mobile.scores).map(([name, score]) =>
      name.charAt(0).toUpperCase() + name.slice(1) + ' ' + (score === null ? 'N/A' : score + '%'));
    scores.append(node('p', values.join(' · ')));
  } else {
    scores.append(node('p', lighthouseBusy ? 'Mobile Lighthouse is running…' : 'Mobile Lighthouse score pending or unavailable.', 'small'));
  }
}
$('scanform').addEventListener('submit', async e => {
  e.preventDefault();
  if ($('scanbtn').disabled) return;
  $('scanbtn').disabled = true;
  $('scanprogresspanel').hidden = false;
  $('quicksummary').hidden = true;
  updateScanProgress(0, 'Website scan running…');
  $('status').className = 'status';
  $('report').hidden = true;
  speedRequest++;
  lighthouseBusy = false;
  scanGeneration++;
  stopVoice();
  $('estimatepanel').hidden = true;
  estimateId = null;
  estimateFailed = false;
  try {
    report = await api('/api/scan', Object.fromEntries(new FormData(e.target)));
    report.observations = [];
    report.ai_discovery = [];
    report.lighthouse_by_page = {};
    await configReady;
    initialPassRate = A1Score.summary(report.checks).completed_pass_rate;
    render();
    $('aiquery').value = customerQuestion(report);
    refreshQuestion();
    const pending = new Set(['Mobile Lighthouse', 'AI discovery']);
    const showPending = () => {
      if (pending.size) updateScanProgress(3 - pending.size, [...pending].join(' and ') + ' still running…');
    };
    const track = async (name, run) => {
      await run();
      pending.delete(name);
      showPending();
    };
    showPending();
    const checks = Promise.all([
      track('Mobile Lighthouse', runRemainingMobileTests),
      track('AI discovery', runDiscovery),
    ]);
    renderQuickSummary();
    await checks;
    renderQuickSummary();
    const mobileCount = Object.keys(report.lighthouse_by_page).length;
    const pagesScanned = report.pages.filter(page => page.status === 'scanned').length;
    updateScanProgress(3, mobileCount === pagesScanned && report.ai_discovery.length
      ? 'All checks finished.'
      : 'Checks finished. Some results were unavailable.');
  } catch (err) {
    report = null;
    $('report').hidden = true;
    $('quicksummary').hidden = true;
    $('status').textContent = err.message;
    $('status').className = 'status error';
  } finally {
    stopProgress();
    $('scanbtn').disabled = false;
  }
});
function customerQuestion({service, area}) {
  return area ? `Where can I find a business that offers ${service} in ${area}?`
    : `Where can I find a business that offers ${service}?`;
}

$('download').addEventListener('click',()=>report&&!aiBusy&&!lighthouseBusy&&download(report,'A1-website-report.json'));$('print').addEventListener('click',()=>{if(!aiBusy&&!lighthouseBusy)window.print()});$('observation').addEventListener('submit',e=>{e.preventDefault();report.observations.push({platform:$('platform').value,query:$('queryselect').value.trim(),outcome:$('outcome').value,evidence:$('evidence').value,created:new Date().toISOString()});$('evidence').value='';showObservations()});
function renderSpeed(result){$('speedresults').replaceChildren();if(!result)return;$('speedresults').append(node('p','Tested URL: '+result.url,'small'));const grid=node('div',undefined,'grid');Object.entries(result.scores).forEach(([k,v])=>{const card=node('div',undefined,'metric');card.append(node('h3',k),node('div',v===null?'N/A':v+'/100','num'));grid.append(card)});$('speedresults').append(grid);if(Object.keys(result.metrics||{}).length){const m=node('div',undefined,'finding');m.append(node('h3','Measured mobile lab metrics'));Object.entries(result.metrics).forEach(([k,v])=>m.append(node('p',k.replaceAll('-',' ')+': '+v)));$('speedresults').append(m)}if(!result.issues.length)return;const details=node('details');details.append(node('summary', 'View '+result.issues.length+' Lighthouse findings'));result.issues.forEach(i=>{const f=node('div',undefined,'finding');f.append(node('strong',i.title),node('p',i.description,'small'));(i.elements||[]).forEach(el=>f.append(node('p',[el.selector,el.snippet,el.nodeLabel].filter(Boolean).join(' • '),'small')));(i.details||[]).forEach(d=>f.append(node('p',Object.values(d).join(' • '),'small')));details.append(f)});$('speedresults').append(details);}
$('speedbtn').addEventListener('click',async()=>{if(!report)return;const id=++speedRequest;const page=$('speedpage').value;lighthouseBusy=true;refreshEstimate();$('speedbtn').disabled=true;$('speedall').disabled=true;$('speedpage').disabled=true;$('speedstatus').textContent='Running mobile Lighthouse. This may take a minute or two.';try{const result=await api('/api/lighthouse',{url:page});if(id!==speedRequest)return;if(!A1Score.samePage(result.url,page))throw Error('Final URL did not match the scanned page.');report.lighthouse_by_page[page]=result;if(page===report.url)report.lighthouse=result;const matched=A1Score.applyLighthouse(report,page,result);renderScores();delete report.lighthouse_error;renderSpeed(result);$('speedstatus').textContent=matched?'Lighthouse results received. Pass rate and assessment coverage updated.':'Lighthouse results received, but final URL did not match the scanned page; score unchanged.'}catch(e){if(id===speedRequest){report.lighthouse_error={message:e.message,page_url:page,created:new Date().toISOString()};$('speedstatus').textContent=e.message+(report.lighthouse_by_page[page]?' Previous successful results retained.':'')}}finally{if(id===speedRequest){lighthouseBusy=false;renderQuickSummary();$('speedbtn').disabled=!speedEnabled;$('speedall').disabled=!speedEnabled;$('speedpage').disabled=false;refreshEstimate()}}});
$('speedpage').addEventListener('change',()=>{$('psilink').href='https://pagespeed.web.dev/analysis?url='+encodeURIComponent($('speedpage').value)+'&form_factor=mobile';const r=report?.lighthouse_by_page?.[$('speedpage').value];renderSpeed(r);$('speedstatus').textContent=r?'Showing saved test for selected page.':'Not tested yet — run the mobile test below.';});
const configReady=fetch('/api/config', {signal: AbortSignal.timeout(8000)}).then(r=>r.json()).then(c=>{speedEnabled=c.pagespeed;estimateEnabled=c.estimate;aiEnabled=c.ai_search;refreshEstimate();renderAI();$('speedbtn').disabled=!speedEnabled;$('speedall').disabled=!speedEnabled;if(report)$('speedstatus').textContent=speedEnabled?'Not tested yet — run the mobile test below.':'Lighthouse is not configured on this server yet.'}).catch(()=>{});

const marketFields={
  local:{label:'City and state (required)',placeholder:'e.g. New Port Richey, Florida',hint:'Enter the city and state or local area you serve.'},
  regional:{label:'Region or states served (required)',placeholder:'e.g. Tampa Bay or Central Florida',hint:'Enter the region, counties or states you serve.'},
  national:{label:'Country served (required)',placeholder:'e.g. United States',hint:'Enter the country where you serve customers nationwide.'}
};
let previousReach=$('reach').value;
function marketUI(moveFocus=false){
  const reach=$('reach').value, area=$('area'), field=marketFields[reach];
  if(reach!==previousReach)area.value='';
  previousReach=reach;
  $('areawrap').hidden=!field;area.disabled=!field;area.required=!!field;
  $('reachhint').textContent=reach==='worldwide'?'Worldwide searches do not require a location.':field?'Enter the requested market in the next field.':'Choose where your customers are located.';
  if(field){$('arealabel').textContent=field.label;area.placeholder=field.placeholder;$('areahint').textContent=field.hint;if(moveFocus)area.focus();}
}
$('reach').addEventListener('change',()=>marketUI(true));marketUI();
function refreshTestProgress(){
  const busy=aiBusy||lighthouseBusy;
  for(const id of ['download','print','estimatedownload'])$(id).disabled=busy;
  if(!report)return;
  const pages=report.pages.filter(p=>p.status==='scanned');
  const done=pages.filter(p=>report.lighthouse_by_page?.[p.url]).length;
  const aiCount=(report.ai_discovery||[]).length;
  $('speedprogress').textContent=`${done} of ${pages.length} scanned pages have a saved Lighthouse result. ${done<pages.length?'Use Test all remaining pages or select a page individually.':'All scanned pages have a saved result. Review the scores and any issues.'}`;
  $('reportprogress').textContent=busy?'A test is running. Report download and printing will be available when it finishes.':`Lighthouse: ${done} of ${pages.length} pages tested. AI discovery: ${aiCount} completed ${aiCount===1?'test':'tests'}. ${done<pages.length||!aiCount?'You can request an estimate with the results available.':'Your report includes both types of additional test.'}`;
  $('estimateprogress').textContent=$('reportprogress').textContent;
}
function refreshEstimate(){refreshTestProgress();$('estimatesend').disabled=!estimateEnabled||estimateBusy||aiBusy||lighthouseBusy;$('estimatefallback').hidden=estimateEnabled&&!estimateFailed;if(!estimateEnabled&&!estimateBusy)$('estimatestatus').textContent='Automatic email delivery is not configured on this server.';else if($('estimatestatus').textContent==='Automatic email delivery is not configured on this server.')$('estimatestatus').textContent=''}
let estimateOpener;
document.querySelectorAll('.estimate-open').forEach(b=>b.addEventListener('click',()=>{if(!report)return;estimateOpener=b;$('estimatepanel').hidden=false;refreshEstimate();$('estimateheading').focus();$('estimatepanel').scrollIntoView({block:'start'})}));
$('estimateclose').addEventListener('click',()=>{$('estimatepanel').hidden=true;estimateOpener?.focus()});
$('estimatedownload').addEventListener('click',()=>{if(!report||aiBusy||lighthouseBusy)return;const data=Object.fromEntries(new FormData($('estimateform')));const file=$('econsent').checked?{...report,estimate_contact:{name:data.name,email:data.email,phone:data.phone,message:data.message,consent_to_share:true}}:report;download(file,'A1-website-report.json')});
$('estimateform').addEventListener('submit',async e=>{e.preventDefault();if(!report||estimateBusy||aiBusy||lighthouseBusy)return;estimateBusy=true;estimateFailed=false;refreshEstimate();const g=scanGeneration;const data=Object.fromEntries(new FormData(e.target));if(!estimateId)estimateId=crypto.randomUUID();$('estimatestatus').textContent='Sending your full report…';try{const r=await api('/api/estimate',{...data,consent:$('econsent').checked,report,request_id:estimateId});if(g!==scanGeneration)return;if(!r.accepted)throw Error('Delivery was not confirmed.');$('estimatestatus').textContent='Your estimate request and report were accepted for email delivery to A1.';e.target.reset();estimateId=null}catch(err){if(g===scanGeneration){$('estimatestatus').textContent=err.message;estimateFailed=true;$('estimatefallback').hidden=false}}finally{estimateBusy=false;refreshEstimate()}});
function formattedAnswer(answer){
  const el=node('div',undefined,'ai-answer');
  for(const line of String(answer||'').split('\n')){
    const p=node('div'); const re=/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g;let last=0;
    for(const match of line.matchAll(re)){
      p.append(document.createTextNode(line.slice(last,match.index).replace(/\*\*/g,'')));
      try{const u=new URL(match[2]);if(!['http:','https:'].includes(u.protocol))throw Error();const a=node('a',match[1]);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';p.append(a)}catch{p.append(document.createTextNode(match[0]))}
      last=match.index+match[0].length;
    }
    p.append(document.createTextNode(line.slice(last).replace(/\*\*/g,'')||(!line?'\u00a0':'')));el.append(p)
  }return el
}
function renderAI(){const results=$('airesults');results.replaceChildren();syncAIControls();if(!aiEnabled)$('aistatus').textContent='Automated AI discovery is not configured yet. Manual platform tests remain available.';else if(!aiBusy)$('aistatus').textContent=report?.ai_discovery?.length?'':'Not tested yet — type or speak a question and run a search.';if(!report)return;for(const a of report.ai_discovery||[]){const item=node('article',undefined,'finding');item.append(node('h3',a.outcome),node('p',a.query),node('p',a.provider+' • '+a.model+' • '+new Date(a.created).toLocaleString(),'small'),formattedAnswer(a.answer));const list=node('ul');for(const c of a.citations||[]){try{const u=new URL(c.url);if(!['https:','http:'].includes(u.protocol))continue;const li=node('li');const link=node('a',c.title||c.url);link.href=u.href;link.target='_blank';link.rel='noopener noreferrer';li.append(link);list.append(li)}catch{}}item.append(list,node('p',a.note,'small'));results.append(item)}}
const SpeechAPI=window.SpeechRecognition||window.webkitSpeechRecognition;
let recognition=null;
const voiceDefault='Dictation uses your browser’s speech service if supported. Review the text before running a search.';
const voiceFallback='Microphone dictation is unavailable in this browser. You can still type, or on Windows click in the box and press Windows + H.';
function syncAIControls(){
  $('aibtn').disabled=!report||!aiEnabled||aiBusy||!!recognition||!$('aiquery').value.trim();
  $('voicebtn').disabled=!report||aiBusy;
  $('voicebtn').textContent=recognition?'Stop listening':'🎙 Speak question';
  $('voicebtn').setAttribute('aria-pressed',String(!!recognition));
}
function refreshQuestion(){
  const q=$('aiquery').value.trim(), el=$('queries');el.replaceChildren();
  syncAIControls();
  if(!q){el.append(node('p','Enter a question above to open it on other search platforms.','small'));return;}
  const actions=node('div',undefined,'actions');
  const copy=node('button','Copy question','secondary');copy.type='button';copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(q);copy.textContent='Copied'}catch{window.prompt('Copy this question:',q)} });actions.append(copy);
  Object.entries(providers).forEach(([name,url])=>{const a=node('a',name);a.href=url+(name==='Google Search'?encodeURIComponent(q):'');a.target='_blank';a.rel='noopener noreferrer';a.addEventListener('click',()=>{$('queryselect').value=q});actions.append(a)});
  el.append(actions,node('p','For AI platforms other than the automated OpenAI test, copy and paste your question manually.','small'));
}
$('aiquery').addEventListener('input',refreshQuestion);
function stopVoice(){if(recognition){const old=recognition;recognition=null;try{old.abort()}catch{}}$('voicehint').textContent=SpeechAPI?voiceDefault:voiceFallback;syncAIControls();}
$('voicebtn').addEventListener('click',()=>{
  if(recognition){try{recognition.stop()}catch{stopVoice()}return;}
  if(!SpeechAPI){$('voicehint').textContent=voiceFallback;$('aiquery').focus();return;}
  let rec;try{rec=new SpeechAPI();rec.lang='en-US';rec.interimResults=false;rec.continuous=false;rec.maxAlternatives=1;}catch{$('voicehint').textContent=voiceFallback;return;}
  recognition=rec;syncAIControls();let failed=false;let received=false;
  rec.onstart=()=>{if(recognition===rec)$('voicehint').textContent='Listening… Speak your question.'};
  rec.onresult=e=>{if(recognition!==rec)return;const transcript=Array.from(e.results).filter(x=>x.isFinal).map(x=>x[0].transcript).join(' ').trim();if(transcript){$('aiquery').value=transcript.slice(0,500);received=true;refreshQuestion();}};
  rec.onerror=e=>{if(recognition!==rec)return;failed=true;$('voicehint').textContent=e.error==='not-allowed'||e.error==='service-not-allowed'?'Microphone permission or speech service blocked. Allow access or use Windows + H / typing.':'Dictation could not finish. Try again, type, or use Windows + H.';};
  rec.onend=()=>{if(recognition!==rec)return;recognition=null;syncAIControls();if(!failed)$('voicehint').textContent=received?'Question captured. Review or edit it, then run the test.':'No speech captured. Try again or type your question.';};
  try{rec.start();$('voicehint').textContent='Starting microphone…'}catch{recognition=null;syncAIControls();$('voicehint').textContent=voiceFallback;}
});
if(!SpeechAPI)$('voicehint').textContent=voiceFallback;
$('aibtn').addEventListener('click', runDiscovery);
async function runDiscovery(){
  const query=$('aiquery').value.trim();if(!report||aiBusy||recognition||!aiEnabled||!query)return;
  aiBusy=true;const g=scanGeneration;refreshEstimate();renderAI();$('aistatus').textContent='Searching the web using your question…';
  try{const a=await api('/api/discovery',{url:report.url,business:report.business,service:report.service,area:report.area,reach:report.reach||'local',query});if(g!==scanGeneration)return;report.ai_discovery.push(a);renderAI();$('aistatus').textContent='AI discovery result received.'}
  catch(err){if(g===scanGeneration){(report.ai_discovery_errors??=[]).push({query,message:err.message,created:new Date().toISOString()});$('aistatus').textContent=err.message+(report.ai_discovery.length?' Previous successful results retained.':'')}}
  finally{aiBusy=false;syncAIControls();refreshEstimate()}
}

$('speedall').addEventListener('click', runRemainingMobileTests);
async function runRemainingMobileTests(){if(!report||lighthouseBusy||!speedEnabled)return;const id=++speedRequest;const pages=report.pages.filter(p=>p.status==='scanned'&&!report.lighthouse_by_page?.[p.url]);if(!pages.length){$('speedstatus').textContent='All sampled pages already have saved mobile tests.';return;}lighthouseBusy=true;$('speedbtn').disabled=true;$('speedall').disabled=true;$('speedpage').disabled=true;refreshEstimate();let completed=0,errors=[];try{for(const p of pages){if(id!==speedRequest)return;$('speedpage').value=p.url;$('speedstatus').textContent=`Testing ${completed+1} of ${pages.length}: ${p.url}`;try{const result=await api('/api/lighthouse',{url:p.url});if(id!==speedRequest)return;if(!A1Score.samePage(result.url,p.url))throw Error('Final URL did not match');report.lighthouse_by_page[p.url]=result;if(p.url===report.url)report.lighthouse=result;A1Score.applyLighthouse(report,p.url,result);renderScores();renderSpeed(result);refreshTestProgress();}catch(e){if(id!==speedRequest)return;errors.push(p.url+': '+e.message);report.lighthouse_error={message:e.message,page_url:p.url,created:new Date().toISOString()};if(/quota|rate.limit|busy/i.test(e.message))break;}completed++;}}finally{if(id===speedRequest){lighthouseBusy=false;renderQuickSummary();$('speedbtn').disabled=!speedEnabled;$('speedall').disabled=!speedEnabled;$('speedpage').disabled=false;refreshEstimate();$('speedstatus').textContent=errors.length?'Some tests could not complete: '+errors.join(' | '):'All remaining mobile tests finished.';}}}

let printDetails = [];
window.addEventListener('beforeprint', () => {
  printDetails = [...$('report').querySelectorAll('details:not([open])')];
  printDetails.forEach(detail => { detail.open = true; });
});
window.addEventListener('afterprint', () => {
  printDetails.forEach(detail => { detail.open = false; });
  printDetails = [];
});
