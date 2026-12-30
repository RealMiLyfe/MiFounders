const API='/api';
const divisions=[['founder-hq','Founder HQ','⌂','Command','Founder priorities, portfolio, and business command.'],['venture-studio','Venture Studio','✦','Build','Evaluate ideas, research markets, and develop venture plans.'],['business-builder','Business Builder','◇','Build','Create the foundational business model, customer journey, and launch infrastructure.'],['financial-command','Financial Command','$','Run','Cash visibility, budgets, invoices, and transparent financial reporting.'],['marketing-studio','Marketing Studio','◉','Grow','Brand direction, campaigns, content, and marketing workflows.'],['sales-growth','Sales & Growth','↗','Grow','Pipeline, customer acquisition, retention, and partnerships.'],['operations-center','Operations Center','▦','Run','Projects, procedures, quality, vendors, and business continuity.'],['people-teams','People & Teams','♧','Run','Human roles, onboarding, training, and collaboration.'],['ai-workforce','AI Workforce','✳','Command','Agent specifications, ownership, lifecycle, and team composition.'],['automation-engine','Automation Engine','⤳','Run','Workflow design, approvals, execution history, and recovery.'],['legal-governance','Legal & Governance','⌑','Control','Permissions, approvals, risk, policies, and audit visibility.'],['intelligence-analytics','Intelligence & Analytics','⌁','Control','Validated operating metrics, trends, and business insights.']];
const state={csrf:null,user:null,requireVerification:false,emailDeliveryConfigured:false,workspaces:[],organizations:[],workspace:null,division:'founder-hq',search:'',tasks:[],agents:[],specs:[],approvals:[],businesses:[],members:[],contacts:[],opportunities:[],projects:[],sops:[],workspaceInvitations:[],myInvitations:[],teams:[],ventureAssessments:[],ventureSelectedBusiness:null,analytics:null,financeTab:'overview',financeEntryDetail:null,automationWorkflows:[],automationRuns:[],automationEvents:[],retentionHolds:[],retentionPolicy:null,retentionCleanupAt:null,customSpecs:[],agentCapabilities:[],agentSpecEditor:null,versionHistoryId:null,versionHistory:[],planningPreview:null,planningObjective:'',planningRequestKey:null,workflowRuns:[],agentJobs:[],divisionWorkflows:[],marketingCampaigns:[],taskComments:{},openTaskComments:null,taskFilter:{status:'',assignee:'',priority:'',dueBefore:''},openTaskDependencies:null,milestoneBusiness:null,blueprintBusiness:null,businessBlueprint:null,historyProject:null,historySop:null,planningAI:null,authMode:'register',fhqView:'overview',fhqSelectedBusiness:null};
const $=s=>document.querySelector(s), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function formatApiError(detail,fallback='Something went wrong'){
 if(typeof detail==='string')return detail.slice(0,800);
 if(Array.isArray(detail)){
  const messages=detail.map(item=>{
   if(typeof item==='string')return item.trim();
   if(!item||typeof item!=='object')return '';
   const loc=Array.isArray(item.loc)?item.loc.filter((part,index)=>!(index===0&&['body','query','path','header','cookie'].includes(part))).map(part=>String(part).replace(/_/g,' ')):[];
   const message=typeof item.msg==='string'?item.msg.replace(/[\r\n]+/g,' ').trim():'Invalid value';
   return (loc.length?loc.join(' › ')+': ':'')+message;
  }).filter(Boolean);
  const visible=messages.slice(0,3).join(' · ');
  return (visible+(messages.length>3?` · and ${messages.length-3} more validation error(s)`:'' )).slice(0,800)||fallback;
 }
 if(detail&&typeof detail==='object'&&typeof detail.message==='string')return detail.message.slice(0,800);
 return fallback;
}
async function api(path,options={}){const headers={'Content-Type':'application/json',...(options.headers||{})};if(state.csrf)headers['X-CSRF-Token']=state.csrf;const response=await fetch(API+path,{...options,headers,credentials:'same-origin'});let data={};try{data=await response.json()}catch{}if(!response.ok){if(response.status===401&&state.user){state.user=null;state.csrf=null;showAuth()}throw new Error(formatApiError(data.detail))}return data}
function toast(text){const el=$('#toast');el.textContent=text;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),2900)}
function nav(){const groups=['Command','Build','Run','Grow','Control'];$('#main-nav').innerHTML='<div class="nav-list">'+groups.map(g=>`<div class="nav-section">${g}</div>`+divisions.filter(d=>d[3]===g).map(d=>`<button class="nav-link ${state.division===d[0]?'active':''}" data-division="${d[0]}"><span class="nav-icon">${d[2]}</span><span>${d[1]}</span></button>`).join('')).join('')+'</div>';document.querySelectorAll('[data-division]').forEach(b=>b.onclick=()=>{state.division=b.dataset.division;if(state.division==='founder-hq')state.fhqView='overview';$('#sidebar').classList.remove('open');$('#scrim').classList.remove('show');render()})}
function showAuth(){ $('#auth-screen').hidden=false;$('#app').style.visibility='hidden';renderAuth() }
function renderAuth(){const register=state.authMode==='register';$('#auth-heading').textContent=register?'Create your founder account':'Welcome back';$('#auth-copy').textContent=register?'Start with a private workspace. No demo records or fake metrics.':'Sign in to continue to your workspace.';$('#auth-switch').textContent=register?'Already have an account? Sign in':'New to MiFounders? Create an account';$('#auth-form').innerHTML=(register?'<div class="field"><label for="auth-name">Your name</label><input id="auth-name" name="name" autocomplete="name" required maxlength="100" placeholder="e.g. Jordan Lee"></div><div class="field"><label for="auth-org">Organization name</label><input id="auth-org" name="organization_name" required maxlength="120" placeholder="Your company or studio"></div>':'')+'<div class="field"><label for="auth-email">Email address</label><input id="auth-email" name="email" type="email" autocomplete="email" required placeholder="you@company.com"></div><div class="field"><label for="auth-password">Password</label><input id="auth-password" name="password" type="password" minlength="'+(register?12:1)+'" autocomplete="'+(register?'new-password':'current-password')+'" required placeholder="'+(register?'At least 12 characters':'Your password')+'"></div>'+(!register?'<button class="text-button reset-request" id="auth-reset" type="button">Forgot password?</button>':'')+'<button class="button primary" type="submit">'+(register?'Create private workspace':'Sign in')+' <span>→</span></button>';$('#auth-error').textContent='';if(!register)$('#auth-reset').onclick=async()=>{const email=$('#auth-email').value.trim();if(!email){$('#auth-error').textContent='Enter your email address first.';return}try{const result=await api('/auth/password-reset/request',{method:'POST',body:JSON.stringify({email})});$('#auth-error').textContent=result.message}catch(err){$('#auth-error').textContent=err.message}};}
$('#auth-switch').onclick=()=>{state.authMode=state.authMode==='register'?'login':'register';renderAuth()};
$('#auth-form').onsubmit=async e=>{e.preventDefault();$('#auth-error').textContent='';const f=new FormData(e.currentTarget);const register=state.authMode==='register';const body={email:f.get('email'),password:f.get('password')};if(register){body.name=f.get('name');body.organization_name=f.get('organization_name')}try{const result=await api(register?'/auth/register':'/auth/login',{method:'POST',body:JSON.stringify(body)});state.csrf=result.csrf_token;await boot()}catch(err){$('#auth-error').textContent=err.message}};
async function boot(){try{const me=await api('/auth/me');state.user=me.user;state.csrf=me.csrf_token;state.workspaces=me.workspaces;state.requireVerification=me.require_email_verification;state.emailDeliveryConfigured=me.email_delivery_configured;state.workspace=state.workspaces.find(w=>w.id===state.workspace?.id)||state.workspaces[0]||null;if(!state.workspace){showAuth();return}$('#auth-screen').hidden=true;$('#app').style.visibility='visible';$('#avatar').textContent=(state.user.name||'M').slice(0,1).toUpperCase();fillWorkspaces();if(state.requireVerification&&!state.user.email_verified_at){render();return}state.organizations=await api('/organizations');state.specs=await api('/agents/specs');state.agentCapabilities=(await api('/agents/capabilities')).items;state.planningAI=await api('/planning/capabilities');await loadPage()}catch(e){if(e.message==='Sign in required'||e.message==='Session expired; sign in again'){showAuth()}else if(state.user)toast(e.message);else showAuth()}}
function fillWorkspaces(){const select=$('#workspace-select');select.innerHTML=state.workspaces.map(w=>`<option value="${esc(w.id)}" ${w.id===state.workspace.id?'selected':''}>${esc(w.name)}</option>`).join('');select.onchange=async()=>{state.workspace=state.workspaces.find(w=>w.id===select.value);state.planningPreview=null;state.planningObjective='';state.planningRequestKey=null;await loadPage()}}
async function loadPage(){if(!state.workspace)return;try{const wid=encodeURIComponent(state.workspace.id);const [tasks,agents,approvals,businesses,members,contacts,opportunities,projects,sops,workspaceInvitations,myInvitations,customSpecs,workflowRuns,agentJobs,divisionWorkflows,marketingCampaigns,teams,ventureAssessments]=await Promise.all([api(`/tasks?workspace_id=${wid}`),api(`/agents?workspace_id=${wid}`),api(`/approvals?workspace_id=${wid}`),api(`/businesses?workspace_id=${wid}`),api(`/workspaces/${wid}/members`),api(`/contacts?workspace_id=${wid}`),api(`/opportunities?workspace_id=${wid}`),api(`/projects?workspace_id=${wid}`),api(`/sops?workspace_id=${wid}`),api(`/workspaces/${wid}/invitations`),api('/invitations'),api(`/workspaces/${wid}/agent-specifications`),api(`/workflows?workspace_id=${wid}`),api(`/agent-jobs?workspace_id=${wid}&limit=100`),api('/divisions/workflows'),api(`/marketing/campaigns?workspace_id=${wid}`),api(`/teams?workspace_id=${wid}`),api(`/venture/assessments?workspace_id=${wid}`)]);state.tasks=tasks;state.agents=agents;state.approvals=approvals;state.businesses=businesses;state.members=members;state.contacts=contacts;state.opportunities=opportunities;state.projects=projects;state.sops=sops;state.workspaceInvitations=workspaceInvitations;state.myInvitations=myInvitations;state.customSpecs=customSpecs;state.workflowRuns=workflowRuns;state.agentJobs=agentJobs;state.divisionWorkflows=divisionWorkflows.items||[];state.marketingCampaigns=marketingCampaigns||[];state.teams=teams||[];state.ventureAssessments=ventureAssessments||[];state.analytics=await api(`/analytics/overview?workspace_id=${wid}`);state.automationWorkflows=await api(`/automation/workflows?workspace_id=${wid}`);state.automationRuns=await api(`/automation/runs?workspace_id=${wid}`);state.automationEvents=await api(`/automation/events?workspace_id=${wid}`);const retentionData=['owner','admin'].includes(state.workspace?.role)?await api(`/workspaces/${wid}/retention-holds`):{items:[],policy:null,last_daily_cleanup_at:null};state.retentionHolds=retentionData.items||[];state.retentionPolicy=retentionData.policy||null;state.retentionCleanupAt=retentionData.last_daily_cleanup_at||null;nav();render()}catch(e){toast(e.message)}}
const nameOf=id=>divisions.find(d=>d[0]===id)?.[1]||id;
function stat(label,value,icon,unavailable=false){return `<div class="stat"><div class="stat-label"><span class="stat-icon">${icon}</span>${label}</div><div class="stat-value ${unavailable?'unavailable':''}">${value}</div></div>`}
function taskRows(allTasks){
 const manageable=state.workspace?.role==='owner'||state.workspace?.role==='admin';
 const filter=state.taskFilter||{};
 const source=allTasks||[];
 const tasks=source.filter(t=>(!filter.status||t.status===filter.status)&&(!filter.assignee||t.assigned_to===filter.assignee)&&(!filter.priority||t.priority===filter.priority)&&(!filter.dueBefore||(t.due_date&&t.due_date<=filter.dueBefore)));
 if(!tasks.length)return source.length?`<div class="empty"><strong>No tasks match these filters</strong><p>Reset the filters to see every task in this division.</p><button class="button ghost small" data-filter-reset>Reset filters</button></div>`:`<div class="empty"><div class="empty-icon">⌁</div><strong>Nothing in motion yet</strong><p>Your workspace is clear. Add a task or tell Mi what you want to work toward.</p><button class="button ghost small" data-action="new-task">Create a task</button></div>`;
 return `<div class="task-list">${tasks.map(t=>{
  const comments=state.taskComments[t.id]||[];
  const notes=state.openTaskComments===t.id?`<div class="task-notes-panel"><div class="task-notes-list">${comments.length?comments.map(c=>`<article class="task-note"><div><strong>${esc(c.author_name)}</strong><time>${new Date(c.created_at).toLocaleString()}</time></div><p>${esc(c.body)}</p></article>`).join(''):'<p class="muted">No notes yet.</p>'}</div>${state.workspace?.role!=='viewer'?`<form class="task-note-form" data-task-comment-form="${esc(t.id)}"><label for="task-note-${esc(t.id)}">Add a note</label><textarea id="task-note-${esc(t.id)}" name="body" maxlength="4000" required placeholder="Share a task update or handoff note"></textarea><button class="button ghost small" type="submit">Add note</button></form>`:'<p class="muted">Viewer access is read-only.</p>'}</div>`:'';
  const statusControl=manageable?`<select class="mini-select" data-task-status="${esc(t.id)}" aria-label="Status for ${esc(t.title)}">${['todo','doing','blocked','done','cancelled'].map(status=>`<option value="${status}" ${t.status===status?'selected':''}>${status}</option>`).join('')}</select>`:`<span class="status-pill ${esc(t.status)}">${esc(t.status)}</span>`;
  const dependencyButton=`<button class="text-button" type="button" data-task-dependencies="${esc(t.id)}" aria-expanded="${state.openTaskDependencies===t.id?'true':'false'}">Dependencies (${Number(t.dependency_count||0)})</button>`;
  return `<div class="task-item"><div class="task-row"><button class="task-check ${t.status==='done'?'done':''}" aria-label="Mark ${esc(t.title)} ${t.status==='done'?'not done':'done'}" data-task-toggle="${esc(t.id)}" data-status="${esc(t.status)}">${t.status==='done'?'✓':''}</button><div><div class="task-title">${esc(t.title)}</div><div class="task-meta">${esc(nameOf(t.division_id))} · ${new Date(t.created_at).toLocaleDateString()}${t.due_date?' · due '+esc(t.due_date):''}${t.assignee_name?' · '+esc(t.assignee_name):''}</div></div><div class="task-row-actions">${statusControl}${Number(t.dependency_count||0)?`<span class="badge">blocked by ${Number(t.dependency_count)}</span>`:''}${dependencyButton}<button class="text-button task-comments-toggle" type="button" data-task-comments="${esc(t.id)}" aria-expanded="${state.openTaskComments===t.id?'true':'false'}">Notes (${Number(t.comment_count||0)})</button></div></div><div class="task-dependency-panel" id="dependencies-${esc(t.id)}" hidden></div>${notes}</div>`;
 }).join('')}</div>`;
}
function planningPreviewPanel(){const p=state.planningPreview;if(!p)return '';const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';return `<section class="planning-preview"><div class="panel-head"><div><div class="panel-title">Planning preview · not saved</div><div class="panel-sub">Expires ${new Date(p.expires_at).toLocaleTimeString()} · ${p.model_used?`model ${esc(p.model_name||'configured')}; objective only was sent`:'no model used'} · no workspace records read</div></div>${canManage?'<button class="button ghost small" data-plan-discard>Discard</button>':''}</div><p class="plan-objective">${esc(p.objective)}</p><ol>${p.tasks.map(t=>`<li><strong>${esc(t.title)}</strong><small>${esc(nameOf(t.division_id))}</small></li>`).join('')}</ol><p class="help-note">Review the suggestions. Only “Save these tasks” persists tasks and creates a planned workflow record. Nothing is executed.</p>${canManage?`<button class="button primary" data-plan-commit="${esc(p.id)}">Save these tasks <span>→</span></button>`:'<p class="help-note">Owner/admin access is required to commit or discard this preview.</p>'}</section>`}
function planningComposer(){const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin',ai=state.planningAI?.ai_preview_enabled;return `${canManage?`<form id="command-form" class="command-form"><textarea name="objective" minlength="5" maxlength="2000" placeholder="Describe a goal or idea — Mi will organize a starter plan for your review…" required>${esc(state.planningObjective)}</textarea>${ai?`<label class="ai-opt-in"><input type="checkbox" name="use_ai"> Use configured model (${esc(state.planningAI.model)}). This sends only the objective text to that provider; no workspace records are included.</label>`:''}<button class="button" type="submit">Preview plan <span>→</span></button></form><p class="command-note">${ai?'Rule-based preview by default. AI is optional and requires this per-request opt-in. Nothing is saved until you confirm.':'Rule-based planning scaffold only: no AI model, no workspace records read, and no tasks saved until you explicitly confirm the preview.'}</p>`:'<p class="command-note">Planning preview and save controls require workspace owner/admin access.</p>'}${planningPreviewPanel()}`}
function workflowList(){if(!state.workflowRuns.length)return '<div class="empty"><strong>No workflow plans recorded</strong><p>Only plans explicitly confirmed by a workspace owner/admin appear here.</p></div>';const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';return `<div class="record-list">${state.workflowRuns.map(w=>`<div class="record"><div><strong>${esc(w.state)} · ${w.task_ids.length} saved task${w.task_ids.length===1?'':'s'}</strong><small>${new Date(w.created_at).toLocaleString()} · payload ${esc(w.payload_sha256.slice(0,12))}… · no executor</small></div><div class="record-actions"><span class="badge ${esc(w.state)}">${esc(w.state)}</span>${canManage&&w.state==='planned'?`<button class="button ghost small" data-workflow-cancel="${esc(w.id)}">Cancel plan</button>`:''}</div></div>`).join('')}</div>`}
function welcome(){
 if(state.fhqView&&state.fhqView!=='overview')return founderHqSubpage();
 const first=state.user?.name?.split(' ')[0]||'Founder';
 const pending=state.approvals.filter(a=>a.status==='pending').length;
 const open=state.tasks.filter(t=>!['done','cancelled'].includes(t.status));
 const activeAgents=state.agents.filter(a=>a.status==='active');
 const recentTasks=state.tasks.filter(t=>state.search===''||(t.title+' '+t.description+' '+nameOf(t.division_id)).toLowerCase().includes(state.search.toLowerCase())).slice(0,5);
 const businesses=state.businesses.slice(0,4);
 const nextTask=open.find(t=>t.status!=='blocked')||open[0];
 const businessCards=businesses.length?businesses.map((b,i)=>`<article class="fhq23-venture"><div class="fhq23-venture-index">0${i+1}</div><div class="fhq23-venture-main"><div class="fhq23-venture-name">${esc(b.name||'Untitled business')}</div><div class="fhq23-venture-meta">${esc(b.industry||b.business_type||'Business workspace')}</div></div><span class="badge">${esc(b.status||'workspace record')}</span><button class="fhq23-open" data-business-edit="${esc(b.id)}" aria-label="Open ${esc(b.name||'business')}">↗</button></article>`).join(''):'<div class="fhq23-empty"><strong>Your portfolio is ready to take shape.</strong><p>Add a venture to connect its strategy, people, finances, and execution.</p><button class="button primary" data-action="new-business">Create first venture ↗</button></div>';
 const taskFeed=recentTasks.length?recentTasks.map((t,i)=>`<article class="fhq23-task"><span class="fhq23-task-no">0${i+1}</span><div class="fhq23-task-copy"><strong>${esc(t.title)}</strong><small>${esc(nameOf(t.division_id))} · ${esc(t.assignee_name||'Unassigned')}</small></div><span class="status-pill ${esc(t.status)}">${esc(t.status)}</span></article>`).join(''):'<div class="fhq23-empty"><strong>No priorities in the queue.</strong><p>Capture the next important outcome and assign it to the right division.</p><button class="button ghost" data-action="new-task">Add a priority</button></div>';
 return `<div class="fhq23">
 <header class="fhq23-heading"><div><div class="fhq23-overline"><span class="fhq23-live-dot"></span> FOUNDER HQ <span>/</span> EXECUTIVE OVERVIEW</div><h1>Good morning, ${esc(first)}.</h1><p>Your business command center. See what matters, decide what moves, and keep every venture connected.</p></div><div class="fhq23-heading-actions"><button class="button ghost" data-go="intelligence-analytics">View intelligence ↗</button><button class="button primary" data-action="new-business">＋ New venture</button></div></header>
 <nav class="fhq23-subnav" aria-label="Founder HQ workspaces"><button data-fhq-view="portfolio">Portfolio</button><button data-fhq-view="venture">Venture detail</button><button data-fhq-view="priorities">Priorities</button><button data-fhq-view="plans">Strategic plans</button><button data-fhq-view="decisions">Decision center</button><button data-fhq-view="inbox">Founder inbox</button><button data-fhq-view="activity">Activity</button></nav>
 <section class="fhq23-pulse" aria-label="Executive pulse"><div class="fhq23-pulse-label"><span>OPERATING PULSE</span><small>Live workspace records</small></div><div class="fhq23-pulse-metric"><strong>${state.businesses.length}</strong><span>Ventures</span></div><div class="fhq23-pulse-metric"><strong>${open.length}</strong><span>Open priorities</span></div><div class="fhq23-pulse-metric"><strong>${activeAgents.length}</strong><span>Active AI roles</span></div><div class="fhq23-pulse-metric"><strong>${pending}</strong><span>Awaiting decision</span></div><div class="fhq23-pulse-end"><span>WORKSPACE</span><strong>${esc(state.workspace?.name||'Private workspace')}</strong></div></section>
 <section class="fhq23-command"><div class="fhq23-command-intro"><div class="fhq23-overline">01 / THINK FORWARD</div><h2>What needs to move?</h2><p>Turn a goal into an actionable plan. Review every proposed step before it enters your workspace.</p></div><div class="fhq23-command-workspace"><div class="fhq23-command-label"><span class="mi-mark">Mi</span><div><strong>Planning desk</strong><small>Translate intention into coordinated work</small></div></div>${planningComposer()}</div></section>
 <section class="fhq23-workgrid"><div class="fhq23-section"><div class="fhq23-section-head"><div><div class="fhq23-overline">02 / YOUR VENTURES</div><h2>Portfolio overview</h2><p>Business entities connected to this workspace.</p></div><button class="text-button" data-go="business-builder">Manage portfolio ↗</button></div><div class="fhq23-venture-list">${businessCards}</div></div>
 <aside class="fhq23-section fhq23-next"><div class="fhq23-section-head"><div><div class="fhq23-overline">03 / DECISION POINT</div><h2>Recommended next move</h2></div><span class="fhq23-next-mark">↗</span></div><p>${nextTask?'Keep momentum on the highest-priority open item.':'Establish the first venture and define its next outcome.'}</p><div class="fhq23-next-record"><span class="fhq23-record-icon">${nextTask?'01':'＋'}</span><div><strong>${nextTask?esc(nextTask.title):'Create your first business'}</strong><small>${nextTask?esc(nameOf(nextTask.division_id)):'Business Builder · portfolio'}</small></div></div><button class="button primary" ${nextTask?`data-go="${esc(nextTask.division_id||'operations-center')}"`:'data-action="new-business"'}>${nextTask?'Review priority':'Create venture'} →</button><small class="fhq23-evidence">Grounded in saved workspace records. No activity or financial outcomes are fabricated.</small></aside></section>
 <section class="fhq23-section fhq23-priorities"><div class="fhq23-section-head"><div><div class="fhq23-overline">04 / EXECUTION</div><h2>Priority register</h2><p>Work currently moving across your operating divisions.</p></div><button class="button ghost" data-action="new-task">＋ Add priority</button></div><div class="fhq23-task-list">${taskFeed}</div><div class="fhq23-priority-foot"><span>Track ownership and progress in Operations Center.</span><button class="text-button" data-go="operations-center">Open operations ↗</button></div></section>
 <section class="fhq23-section fhq23-divisions"><div class="fhq23-section-head"><div><div class="fhq23-overline">05 / OPERATING SYSTEM</div><h2>Move through the business</h2><p>One connected system, with a clear home for every discipline.</p></div></div><div class="fhq23-division-grid"><button data-go="venture-studio"><span>01</span><strong>Venture Studio</strong><small>Validate opportunities</small><b>Explore ↗</b></button><button data-go="financial-command"><span>02</span><strong>Financial Command</strong><small>Control the numbers</small><b>Open ↗</b></button><button data-go="ai-workforce"><span>03</span><strong>AI Workforce</strong><small>Coordinate intelligence</small><b>Configure ↗</b></button><button data-go="legal-governance"><span>04</span><strong>Legal & Governance</strong><small>Protect the operating model</small><b>Review ↗</b></button></div></section>
 <footer class="fhq23-footnote">Executive overview · ${esc(state.workspace?.name||'Private workspace')} · Counts reflect persisted workspace records.</footer></div>`;
}

function founderHqSubpage(){
 const views=[
  ['portfolio','Business portfolio'],['venture','Venture detail'],['priorities','Priorities'],
  ['plans','Strategic plans'],['decisions','Decision center'],['inbox','Founder inbox'],['activity','Activity']
 ];
 const view=state.fhqView;
 const current=views.find(v=>v[0]===view)||views[0];
 const back='<button class="button ghost small" data-fhq-view="overview">← Executive overview</button>';
 const tabs='<nav class="fhq23-subnav" aria-label="Founder HQ sections">'+views.map(v=>'<button type="button" class="'+(v[0]===view?'active':'')+'" data-fhq-view="'+v[0]+'">'+v[1]+'</button>').join('')+'</nav>';
 const heading='<header class="fhq23-heading"><div><div class="fhq23-overline">FOUNDER HQ <span>/</span> '+esc(current[1].toUpperCase())+'</div><h1>'+esc(current[1])+'</h1><p>Founder-level visibility across the records, decisions, and work in this workspace.</p></div><div class="fhq23-heading-actions">'+back+'</div></header>';
 const section=(kicker,title,copy,body,action='')=>'<section class="fhq23-section"><div class="fhq23-section-head"><div><div class="fhq23-overline">'+kicker+'</div><h2>'+title+'</h2><p>'+copy+'</p></div>'+action+'</div>'+body+'</section>';
 let body='';
 if(view==='portfolio'){
  const stages=['idea','validating','building','launched','paused'];
  const counts=stages.map(stage=>[stage,state.businesses.filter(b=>b.stage===stage).length]);
  body='<div class="fhq23-pulse">'+counts.map(([stage,count])=>'<div class="fhq23-pulse-metric"><strong>'+count+'</strong><span>'+stage+'</span></div>').join('')+'</div>'+section('PORTFOLIO REGISTER','Businesses and ventures','Only saved workspace business records are shown.',businessList(state.businesses),'<button class="button primary small" data-action="new-business">＋ Add venture</button>');
 }
 if(view==='venture'){
  const businesses=state.businesses||[];
  const selected=businesses.find(b=>b.id===state.fhqSelectedBusiness)||businesses[0];
  if(!selected)body=section('VENTURE DETAIL','No venture selected','Create a business record to open its founder-level detail.','<div class="empty"><strong>Your portfolio is empty.</strong><p>Venture detail becomes available after the first business record is created.</p><button class="button primary" data-action="new-business">Create a venture</button></div>');
  else{
   state.fhqSelectedBusiness=selected.id;
   const assessment=state.ventureAssessments.find(a=>a.business_id===selected.id);
   body='<section class="fhq23-section"><div class="field"><label for="fhq-venture-select">Selected venture</label><select id="fhq-venture-select">'+businesses.map(b=>'<option value="'+esc(b.id)+'" '+(b.id===selected.id?'selected':'')+'>'+esc(b.name)+'</option>').join('')+'</select></div><div class="fhq23-venture-detail"><div><div class="fhq23-overline">VENTURE PROFILE</div><h2>'+esc(selected.name)+'</h2><p>'+esc(selected.description||'No business description recorded.')+'</p></div><span class="badge">'+esc(selected.stage)+'</span><p><strong>Current objective</strong><br>'+esc(selected.objective||'No current objective recorded.')+'</p><p><strong>Target date</strong><br>'+esc(selected.target_date||'Not set')+'</p><div class="record-actions"><button class="button primary small" data-business-edit="'+esc(selected.id)+'">Edit venture</button><button class="button ghost small" data-go="venture-studio">Open validation workspace ↗</button></div></div></section>'+section('VALIDATION STATUS','Evidence and stage review','Founder-entered validation data; no external research is implied.',assessment?'<div class="record-list"><div class="record"><div><strong>Decision</strong><small>'+esc(assessment.decision||'Not set')+'</small></div></div><div class="record"><div><strong>Customer problem</strong><small>'+esc(assessment.customer_problem||'Not recorded')+'</small></div></div><div class="record"><div><strong>Evidence summary</strong><small>'+esc(assessment.evidence_summary||'Not recorded')+'</small></div></div></div>':'<div class="empty"><strong>No validation brief yet.</strong><p>Capture the customer problem, assumptions, evidence, and next experiment.</p><button class="button primary small" data-venture-assess="'+esc(selected.id)+'">Start validation brief</button></div>');
  }
 }
 if(view==='priorities'){
  const open=state.tasks.filter(t=>!['done','cancelled'].includes(t.status));
  const blocked=open.filter(t=>t.status==='blocked');
  const due=open.filter(t=>t.due_date&&t.due_date<new Date().toISOString().slice(0,10));
  body='<div class="fhq23-pulse"><div class="fhq23-pulse-metric"><strong>'+open.length+'</strong><span>Open</span></div><div class="fhq23-pulse-metric"><strong>'+blocked.length+'</strong><span>Blocked</span></div><div class="fhq23-pulse-metric"><strong>'+due.length+'</strong><span>Past due</span></div></div>'+section('EXECUTION REGISTER','All workspace priorities','Status, ownership, dependencies, and notes are backed by saved task records.',taskRows(state.tasks),'<button class="button primary small" data-action="new-task">＋ Add priority</button>');
 }
 if(view==='plans'){
  body=section('PLAN HISTORY','Strategic plans','Saved planning records remain plans; no executor is attached.',workflowList())+section('PLAN COMPOSER','Shape the next move','Preview first. Saving requires explicit confirmation and does not execute actions.',planningComposer());
 }
 if(view==='decisions'){
  const pending=state.approvals.filter(a=>a.status==='pending');
  const list=approvalList(pending);
  body='<div class="fhq23-pulse"><div class="fhq23-pulse-metric"><strong>'+pending.length+'</strong><span>Awaiting review</span></div><div class="fhq23-pulse-metric"><strong>'+state.approvals.filter(a=>a.status==='approved').length+'</strong><span>Approved</span></div><div class="fhq23-pulse-metric"><strong>'+state.approvals.filter(a=>a.status==='rejected').length+'</strong><span>Rejected</span></div></div>'+section('DECISION QUEUE','Pending approvals','Review requests are workspace-scoped. Requesters cannot approve their own requests.',list,'<button class="button ghost small" data-action="new-approval">＋ Request review</button>')+section('DECISION HISTORY','Recorded outcomes','Previously decided requests remain visible.', approvalList(state.approvals.filter(a=>a.status!=='pending')));
 }
 if(view==='inbox'){
  const pending=state.approvals.filter(a=>a.status==='pending');
  const blocked=state.tasks.filter(t=>t.status==='blocked');
  const invites=state.myInvitations.filter(i=>i.status==='pending');
  const items=[...pending.map(a=>({kind:'Decision',title:a.action||a.action_type||'Approval request',detail:a.summary||'',target:'decisions'})),...blocked.map(t=>({kind:'Blocked priority',title:t.title,detail:nameOf(t.division_id),target:'priorities'})),...invites.map(i=>({kind:'Workspace invitation',title:i.organization_name||i.workspace_name||'Workspace invitation',detail:'Invitation awaiting your response',target:'activity'}))];
  body=section('FOUNDER INBOX','Items requiring attention','Aggregated from pending approvals, blocked tasks, and workspace invitations.',items.length?'<div class="record-list">'+items.map(i=>'<div class="record"><div><span class="badge">'+esc(i.kind)+'</span><strong>'+esc(i.title)+'</strong><small>'+esc(i.detail)+'</small></div><button class="button ghost small" data-fhq-view="'+i.target+'">Open ↗</button></div>').join('')+'</div>':'<div class="empty"><strong>You are clear.</strong><p>No pending decisions, blocked priorities, or invitations were found in the loaded workspace records.</p></div>');
 }
 if(view==='activity'){
  body=section('AUDIT & ACTIVITY','Workspace activity','Open the authoritative audit viewer for the event history recorded by the backend.','<div class="empty"><strong>Audit events are loaded on demand.</strong><p>The audit viewer reads workspace-scoped events and preserves the backend record as the source of truth.</p><button class="button primary" data-action="audit">Open audit history</button></div>');
 }
 return '<div class="fhq23">'+heading+tabs+body+'<footer class="fhq23-footnote">Founder HQ · '+esc(state.workspace?.name||'Private workspace')+' · Source: saved workspace records.</footer></div>';
}

function ventureStudioPanel(){
 const businesses=state.businesses||[],assessments=state.ventureAssessments||[],canEdit=canManageWorkspace();
 if(!businesses.length)return '<section class="panel" id="mf-venture-studio-panel"><div class="panel-title">Venture validation workspace</div><div class="empty"><strong>Add a venture to begin</strong><p>Create a business record first. Venture Studio will capture assumptions, evidence, experiments and reviewed stage decisions.</p><button class="button primary small" data-action="new-business">＋ Add a venture</button></div></section>';
 const selected=businesses.find(b=>b.id===state.ventureSelectedBusiness)||businesses[0];
 state.ventureSelectedBusiness=selected.id;
 const assessment=assessments.find(a=>a.business_id===selected.id);
 const pending=!!assessment?.stage_gate_requests?.some(g=>g.status==='pending');
 const transitions={idea:['validating','paused'],validating:['building','paused'],building:['launched','paused'],paused:['validating','building'],launched:[]};
 const nextStages=transitions[selected.stage]||[];
 let html='<section class="panel" id="mf-venture-studio-panel"><div class="panel-head"><div><div class="panel-title">Venture validation workspace</div><div class="panel-sub">Problem → customer → value → evidence → experiments → independent stage review</div></div></div>';
 html+='<div class="field"><label for="mf-venture-business-select">Venture</label><select id="mf-venture-business-select">'+businesses.map(b=>'<option value="'+esc(b.id)+'" '+(b.id===selected.id?'selected':'')+'>'+esc(b.name)+' · '+esc(b.stage)+'</option>').join('')+'</select></div>';
 if(!assessment){
  html+='<div class="empty"><strong>No validation assessment yet</strong><p>Start a structured brief using the existing Venture Studio assessment record.</p>'+(canEdit?'<button class="button primary small" data-venture-assess="'+esc(selected.id)+'">Start validation brief</button>':'<p class="help-note">Owner/admin access is required.</p>')+'</div>';
 }else{
  html+='<section class="mf-venture-section"><div class="panel-head"><div><div class="panel-title">'+esc(selected.name)+' · validation brief</div><div class="panel-sub">Updated '+new Date(assessment.updated_at).toLocaleString()+' · decision '+esc(assessment.decision||'explore')+'</div></div><span class="badge">'+(pending?'stage gate pending':'assessment saved')+'</span></div>';
  html+='<div class="record"><div><strong>Customer problem</strong><small>'+esc(assessment.customer_problem||'Not recorded')+'</small></div></div><div class="record"><div><strong>Target customer</strong><small>'+esc(assessment.target_customer||'Not recorded')+'</small></div></div><div class="record"><div><strong>Proposed solution</strong><small>'+esc(assessment.proposed_solution||'Not recorded')+'</small></div></div><div class="record"><div><strong>Evidence summary</strong><small>'+esc(assessment.evidence_summary||'Not recorded')+'</small></div></div>';
  if(canEdit&&!pending)html+='<div class="record-actions"><button class="button ghost small" data-venture-assess="'+esc(selected.id)+'">Edit validation brief</button></div>';
  else if(pending)html+='<p class="help-note">The brief and experiment records are locked while the independent stage-gate review is pending.</p>';
  html+='</section>';
  const experiments=assessment.experiments||[];
  html+='<section class="mf-venture-section"><div class="panel-head"><div><div class="panel-title">Validation experiments</div><div class="panel-sub">'+experiments.length+' recorded experiment(s) · results are entered by your team</div></div></div>';
  if(experiments.length){
   for(const e of experiments){
    html+='<article class="mf-venture-experiment"><div class="panel-head"><div><strong>'+esc(e.title)+'</strong><small>'+esc(e.owner_name||'Unassigned')+(e.due_date?' · due '+esc(e.due_date):'')+'</small></div><span class="badge">'+esc(e.outcome)+'</span></div>';
    html+='<p><strong>Hypothesis:</strong> '+esc(e.hypothesis||'Not recorded')+'</p><p><strong>Method:</strong> '+esc(e.method||'Not recorded')+'</p><p><strong>Success criteria:</strong> '+esc(e.success_criteria||'Not recorded')+'</p>';
    html+='<form data-mf-venture-experiment-update="'+esc(e.id)+'"><div class="field"><label>Outcome</label><select name="outcome" '+(canEdit&&!pending?'':'disabled')+'>'+['planned','in_progress','validated','invalidated','inconclusive'].map(o=>'<option value="'+o+'" '+(e.outcome===o?'selected':'')+'>'+o.replace('_',' ')+'</option>').join('')+'</select></div><div class="field"><label>Result and evidence notes</label><textarea name="result_notes" maxlength="3000" '+(canEdit&&!pending?'':'disabled')+'>'+esc(e.result_notes||'')+'</textarea></div>'+(canEdit&&!pending?'<button class="button ghost small" type="submit">Save experiment result</button>':'')+'</form></article>';
   }
  }else html+='<p class="muted">No experiments recorded yet.</p>';
  if(canEdit&&!pending)html+='<form data-mf-venture-experiment-create="'+esc(assessment.id)+'" class="mf-venture-create-experiment"><h3>Design an experiment</h3><div class="field"><label>Experiment title</label><input name="title" required minlength="2" maxlength="160" placeholder="e.g. Five customer discovery interviews"></div><div class="field"><label>Hypothesis</label><textarea name="hypothesis" maxlength="1500"></textarea></div><div class="field"><label>Method</label><textarea name="method" maxlength="2000"></textarea></div><div class="field"><label>Success criteria</label><textarea name="success_criteria" maxlength="1500"></textarea></div><div class="field"><label>Owner</label><select name="owner_user_id"><option value="">Unassigned</option>'+state.members.map(m=>'<option value="'+esc(m.id)+'">'+esc(m.name)+'</option>').join('')+'</select></div><div class="field"><label>Due date</label><input name="due_date" type="date"></div><button class="button primary small" type="submit">Add experiment</button></form>';
  html+='<p class="help-note">Experiments are plans and evidence records only. MiFounders does not contact customers or independently verify outcomes.</p></section>';
  const evidence=assessment.evidence||[],acceptedEvidence=evidence.filter(e=>e.status==='accepted'),validatedExperimentIds=new Set(experiments.filter(x=>x.outcome==='validated').map(x=>x.id));
  const evidenceTypes=['customer_interview','survey','prototype_test','market_research','usage_analytics','financial_record','regulatory','other'];
  const evidenceForm=item=>{
   const e=item||{},observed=e.observed_at?e.observed_at.slice(0,16):'';
   const action=item?'data-mf-venture-evidence-edit="'+esc(e.id)+'"':'data-mf-venture-evidence-create="'+esc(assessment.id)+'"';
   return '<div '+action+' class="mf-venture-evidence-form"><div class="mf-venture-evidence-form-head"><strong>'+(item?'Edit draft evidence':'Record evidence')+'</strong><span class="help-note">No file is uploaded; record a source reference and provenance.</span></div><div class="mf-venture-evidence-form-grid"><div class="field"><label>Evidence title</label><input name="title" required minlength="2" maxlength="180" value="'+esc(e.title||'')+'" placeholder="e.g. Interview findings — round one"></div><div class="field"><label>Evidence type</label><select name="evidence_type">'+evidenceTypes.map(t=>'<option value="'+t+'" '+(e.evidence_type===t?'selected':'')+'>'+t.replaceAll('_',' ')+'</option>').join('')+'</select></div><div class="field"><label>Source name</label><input name="source_name" required minlength="2" maxlength="160" value="'+esc(e.source_name||'')+'" placeholder="Research source or system"></div><div class="field"><label>Source reference</label><input name="source_reference" maxlength="1000" value="'+esc(e.source_reference||'')+'" placeholder="Document ID, interview code, report name"></div><div class="field"><label>Source URL</label><input name="source_url" type="url" maxlength="2048" value="'+esc(e.source_url||'')+'" placeholder="https://..."></div><div class="field"><label>Observed at</label><input name="observed_at" type="datetime-local" value="'+esc(observed)+'"></div><div class="field"><label>Linked experiment</label><select name="experiment_id"><option value="">Not linked</option>'+experiments.map(x=>'<option value="'+esc(x.id)+'" '+(e.experiment_id===x.id?'selected':'')+'>'+esc(x.title)+'</option>').join('')+'</select></div><div class="field"><label>SHA-256 checksum (optional)</label><input name="checksum_sha256" maxlength="64" value="'+esc(e.checksum_sha256||'')+'" placeholder="64 hexadecimal characters"></div></div><div class="field"><label>Evidence summary</label><textarea name="summary" required minlength="5" maxlength="4000" placeholder="What does this source establish, and what are its limitations?">'+esc(e.summary||'')+'</textarea></div><div class="mf-venture-provenance-grid"><div class="field"><label>Capture method</label><input name="capture_method" maxlength="1000" value="'+esc(e.provenance?.capture_method||'')+'" placeholder="Interview, survey, prototype test..."></div><div class="field"><label>Source owner</label><input name="source_owner" maxlength="1000" value="'+esc(e.provenance?.source_owner||'')+'" placeholder="Person or organization responsible"></div><div class="field"><label>Consent / lawful basis</label><input name="consent_basis" maxlength="1000" value="'+esc(e.provenance?.consent_basis||'')+'" placeholder="Consent, public source, contract..."></div><div class="field"><label>Provenance notes</label><input name="provenance_notes" maxlength="1000" value="'+esc(e.provenance?.notes||'')+'" placeholder="Redactions, capture context, limitations"></div></div><button class="button '+(item?'ghost':'primary')+' small" type="button" data-mf-venture-evidence-save>'+(item?'Save evidence changes':'Add evidence record')+'</button></div>';
  };
  html+='<section class="mf-venture-section mf-venture-evidence-section"><div class="panel-head"><div><div class="panel-title">Evidence register</div><div class="panel-sub">'+evidence.length+' record(s) · '+acceptedEvidence.length+' accepted · '+evidence.filter(e=>e.status==='pending_review').length+' awaiting independent review</div></div></div><p class="help-note">Track where evidence came from, how it was collected, what it supports, and who independently accepted or rejected it. Accepted records are locked; corrections create a new version or record.</p>';
  if(evidence.length){
   for(const e of evidence){
    const provenance=e.provenance||{},events=e.events||[];
    let actions='';
    if(canEdit&&!pending&&['draft','changes_requested'].includes(e.status))actions+=evidenceForm(e)+'<button class="button primary small" data-mf-venture-evidence-submit="'+esc(e.id)+'">Submit for independent review</button>';
    if(canEdit&&!pending&&e.status==='pending_review'&&e.submitted_by!==state.user?.id&&e.created_by!==state.user?.id)actions+='<div class="mf-venture-evidence-actions"><button class="button primary small" data-mf-venture-evidence-review="'+esc(e.id)+'" data-decision="accepted">Accept evidence</button><button class="button ghost small" data-mf-venture-evidence-review="'+esc(e.id)+'" data-decision="changes_requested">Request changes</button><button class="button danger small" data-mf-venture-evidence-review="'+esc(e.id)+'" data-decision="rejected">Reject evidence</button></div>';
    else if(e.status==='pending_review')actions+='<p class="help-note">Awaiting review by someone other than the submitter.</p>';
    if(e.status==='accepted')actions+='<p class="help-note">Accepted and locked. Add a new record for corrections; the accepted trail is preserved.</p>';
    html+='<article class="mf-venture-evidence-card"><div class="panel-head"><div><strong>'+esc(e.title)+'</strong><small>'+esc(e.evidence_type.replaceAll('_',' '))+' · '+esc(e.source_name)+(e.source_reference?' · '+esc(e.source_reference):'')+'</small></div><span class="badge">'+esc(e.status.replaceAll('_',' '))+'</span></div><p>'+esc(e.summary)+'</p><div class="mf-venture-evidence-meta"><span>Recorded by '+esc(e.creator_name||'Workspace member')+'</span>'+(e.observed_at?'<span>Observed '+esc(e.observed_at)+'</span>':'')+(e.reviewer_name?'<span>Reviewed by '+esc(e.reviewer_name)+'</span>':'')+'</div>'+(e.source_url?'<p class="mf-venture-source-url">Source URL: '+esc(e.source_url)+'</p>':'')+(e.checksum_sha256?'<p class="mf-venture-source-url">SHA-256: <code>'+esc(e.checksum_sha256)+'</code></p>':'')+(e.review_notes?'<p class="mf-venture-review-notes"><strong>Review note:</strong> '+esc(e.review_notes)+'</p>':'')+'<details class="mf-venture-evidence-trail"><summary>Provenance and audit trail ('+events.length+' events)</summary><dl><dt>Capture method</dt><dd>'+esc(provenance.capture_method||'Not recorded')+'</dd><dt>Source owner</dt><dd>'+esc(provenance.source_owner||'Not recorded')+'</dd><dt>Consent / lawful basis</dt><dd>'+esc(provenance.consent_basis||'Not recorded')+'</dd><dt>Notes</dt><dd>'+esc(provenance.notes||'Not recorded')+'</dd></dl><ol>'+events.map(ev=>'<li><strong>'+esc(ev.event_type.replaceAll('_',' '))+'</strong> · '+esc(ev.actor_name||'Workspace member')+' · '+esc(new Date(ev.created_at).toLocaleString())+'<code title="'+esc(ev.event_hash||'')+'">'+esc((ev.event_hash||'').slice(0,16))+'</code></li>').join('')+'</ol></details>'+actions+'</article>';
   }
  }else html+='<div class="empty"><strong>No evidence records yet</strong><p>Capture a source and its provenance before using it in a stage-gate decision.</p></div>';
  if(canEdit&&!pending)html+=evidenceForm(null);
  html+='</section>';
  const gates=assessment.stage_gate_requests||[];
  html+='<section class="mf-venture-section"><div class="panel-title">Stage-gate review</div><p class="help-note">Stage changes use the existing approval system. The requester cannot approve their own proposal. Build and launch requests require accepted evidence linked to a validated experiment.</p>';
  if(pending)html+='<p class="help-note">A stage-gate request is pending independent review. Editing is locked.</p>';
  else if(canEdit&&nextStages.length)html+='<form data-mf-venture-stage-gate="'+esc(assessment.id)+'"><div class="field"><label>Proposed next stage</label><select name="proposed_business_stage">'+nextStages.map(s=>'<option value="'+s+'">'+s+'</option>').join('')+'</select></div><div class="field"><label>Decision rationale</label><textarea name="rationale" required minlength="5" maxlength="1000" placeholder="Summarize the evidence supporting this transition."></textarea></div><div class="mf-venture-gate-evidence"><strong>Attach accepted evidence to this decision</strong>'+(acceptedEvidence.length?acceptedEvidence.map(e=>'<label><input type="checkbox" name="evidence_ids" value="'+esc(e.id)+'"><span>'+esc(e.title)+'<small>'+(validatedExperimentIds.has(e.experiment_id)?'Linked to validated experiment':'Not linked to a validated experiment')+'</small></span></label>').join(''):'<p class="help-note">No accepted evidence is available yet. For building or launch, at least one selected record must be linked to a validated experiment.</p>')+'</div><button class="button primary small" type="submit">Submit for independent review</button></form>';
  else if(canEdit)html+='<p class="muted">No further stage transition is available from the current stage.</p>';
  else html+='<p class="muted">Owner/admin access is required to request a stage gate.</p>';
  if(gates.length){html+='<div class="record-list">';for(const g of gates){const attached=(g.evidence_ids||[]).map(id=>{const item=evidence.find(e=>e.id===id);return item?item.title:id});html+='<div class="record"><div><strong>'+esc(g.current_business_stage)+' → '+esc(g.proposed_business_stage)+'</strong><small>'+esc(g.status)+' · requested '+new Date(g.created_at).toLocaleString()+(g.reviewer_name?' · reviewed by '+esc(g.reviewer_name):'')+'<br>'+esc(g.rationale)+'</small>'+(attached.length?'<small>Evidence attached: '+esc(attached.join('; '))+'</small>':'<small>No evidence attached to this decision.</small>')+'</div><span class="badge">'+esc(g.status)+'</span></div>'}html+='</div>'}
  else html+='<p class="muted">No stage-gate decisions recorded.</p>';
  html+='</section>';
 }
 html+='<p class="help-note">This is a founder-entered planning workspace, not an external market-data feed, financial forecast, legal opinion or automated launch decision.</p></section>';
 return html;
}
function businessList(items){if(!items.length)return '<div class="empty"><strong>No businesses added</strong><p>Add an idea or an active company to begin tracking its work.</p><button class="button ghost small" data-action="new-business">Add a business</button></div>';return `<div class="record-list">${items.map(x=>`<div class="record"><div><strong>${esc(x.name)}</strong><small>${esc(x.description||'No description yet')}${x.objective?' · Objective: '+esc(x.objective):''}${x.target_date?' · target '+esc(x.target_date):''}</small></div><div class="record-actions"><span class="stage-pill">${esc(x.stage)}</span>${state.workspace?.role==='owner'||state.workspace?.role==='admin'?`<button class="button ghost small" data-business-edit="${esc(x.id)}">Edit</button>`:''}</div></div>`).join('')}</div>`}
function projectList(items){const canEdit=state.workspace?.role==='owner'||state.workspace?.role==='admin';if(!items.length)return '<div class="empty"><strong>No projects recorded</strong><p>Create a workspace project to organize a real operational outcome.</p></div>';return `<div class="record-list">${items.map(p=>`<div class="record"><div><strong>${esc(p.name)}</strong><small>${esc(p.description||'No description')}${p.owner_name?' · owner '+esc(p.owner_name):''}${p.due_date?' · due '+esc(p.due_date):''}</small></div><div class="record-actions"><select class="mini-select" data-project-status="${esc(p.id)}" ${canEdit?'':'disabled'} aria-label="Status for ${esc(p.name)}">${['planned','active','blocked','completed','cancelled'].map(s=>`<option value="${s}" ${p.status===s?'selected':''}>${s}</option>`).join('')}</select></div></div>`).join('')}</div>`}
function sopList(items){const canEdit=state.workspace?.role==='owner'||state.workspace?.role==='admin';if(!items.length)return '<div class="empty"><strong>No procedures recorded</strong><p>Capture a versioned procedure. Publication requires a separate workspace administrator to approve the exact draft version.</p></div>';return `<div class="record-list">${items.map(s=>`<article class="spec-card"><div class="panel-head"><div><h3>${esc(s.title)}</h3><small class="muted">Version ${s.current_version} · ${esc(s.status)}</small></div><span class="badge ${esc(s.status)}">${esc(s.status)}</span></div><p>${esc(s.content)}</p><div class="record-actions">${canEdit&&s.status==='draft'?`<button class="button primary small" data-sop-submit="${esc(s.id)}">Submit for independent review</button>`:''}${canEdit&&s.status!=='archived'&&s.status!=='in_review'?`<button class="button ghost small" data-sop-new-version="${esc(s.id)}">New revision</button><button class="button ghost small" data-sop-archive="${esc(s.id)}">Archive</button>`:''}${s.status==='in_review'?'<span class="help-note">Locked until the reviewer decides.</span>':''}</div></article>`).join('')}</div>`}
function contactList(items){if(!items.length)return '<div class="empty"><strong>No contacts recorded</strong><p>Add a customer, lead, partner, or other work relationship. No messages are sent.</p></div>';const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';return `<div class="record-list">${items.map(c=>`<div class="record"><div><strong>${esc(c.name)}</strong><small>${esc([c.role_title,c.company,c.email].filter(Boolean).join(' · ')||'No contact details')}<br>${esc(c.notes||'No notes')}</small></div><div class="record-actions"><span class="stage-pill">${esc(c.relationship)}</span>${canManage?`<button class="button ghost small danger-action" data-contact-delete="${esc(c.id)}">Delete</button>`:''}</div></div>`).join('')}</div>`}
function opportunityList(items){
 const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';
 if(!items.length)return '<div class="empty"><strong>No opportunities recorded</strong><p>Track a potential relationship manually. Estimated values are not recognized revenue.</p></div>';
 return '<div class="record-list">'+items.map(o=>{
  const value=o.estimated_value_cents==null?'value not supplied':esc(o.currency)+' '+(o.estimated_value_cents/100).toLocaleString(undefined,{minimumFractionDigits:2});
  const activities=o.activities||[],history=o.stage_history||[];
  const activityRows=activities.length?'<div class="record-list">'+activities.map(a=>'<div class="record"><div><strong>'+esc(a.subject)+'</strong><small>'+esc(a.activity_type)+' · '+new Date(a.occurred_at).toLocaleString()+'<br>'+esc(a.body||'No detail recorded')+'</small></div></div>').join('')+'</div>':'<p class="muted">No activity logged yet.</p>';
  const historyRows=history.length?'<div class="record-list">'+history.map(h=>'<div class="record"><div><strong>'+(h.from_stage?esc(h.from_stage):'Created')+' → '+esc(h.to_stage)+'</strong><small>'+new Date(h.changed_at).toLocaleString()+'</small></div></div>').join('')+'</div>':'<p class="muted">No stage history recorded.</p>';
  return '<article class="mf-opportunity-card"><div class="panel-head"><div><strong>'+esc(o.name)+'</strong><small>'+esc(o.contact_name||'No linked contact')+' · '+value+(o.expected_close_date?' · expected close '+esc(o.expected_close_date):'')+'</small></div><span class="badge">'+esc(o.stage)+'</span></div><div class="mf-opportunity-meta"><span>Owner: '+esc(o.owner_name||'Unassigned')+'</span><span>Follow-up: '+esc(o.follow_up_date||'Not scheduled')+'</span></div>'+(o.next_step?'<p><strong>Next step:</strong> '+esc(o.next_step)+'</p>':'<p class="muted">No next step recorded.</p>')+(o.notes?'<p>'+esc(o.notes)+'</p>':'')+'<div class="record-actions"><select class="mini-select" data-opportunity-stage="'+esc(o.id)+'" '+(canManage?'':'disabled')+' aria-label="Pipeline stage for '+esc(o.name)+'">'+['qualification','proposal','negotiation','won','lost'].map(s=>'<option value="'+s+'" '+(o.stage===s?'selected':'')+'>'+s+'</option>').join('')+'</select>'+(canManage?'<button class="button ghost small" data-opportunity-edit="'+esc(o.id)+'">Edit</button><button class="button ghost small danger-action" data-opportunity-delete="'+esc(o.id)+'">Delete</button>':'')+'<span class="help-note">'+(o.activity_count||activities.length)+' activity records</span></div><details class="mf-opportunity-details"><summary>Activity & stage history</summary><h4>Recent activity</h4>'+activityRows+(canManage?'<form class="mf-opportunity-activity" data-opportunity-activity="'+esc(o.id)+'"><div class="field"><label>Activity type</label><select name="activity_type"><option value="note">Note</option><option value="call">Call</option><option value="meeting">Meeting</option><option value="email">Email (record only)</option><option value="follow_up">Follow-up</option></select></div><div class="field"><label>Subject</label><input name="subject" required minlength="2" maxlength="160" placeholder="e.g. Discovery call"></div><div class="field"><label>Details</label><textarea name="body" maxlength="4000" placeholder="Record the outcome or next action. No message is sent."></textarea></div><button class="button primary small" type="submit">Log activity</button></form>':'')+'<h4>Stage history</h4>'+historyRows+'</details></article>';
 }).join('')+'</div>';
}
function agentList(items){if(!items.length)return '<div class="empty"><strong>No agents in this workspace</strong><p>Adding a role record does not connect a model or start execution.</p><button class="button ghost small" data-action="new-agent">Add a founding role</button></div>';const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';return `<div class="record-list">${items.map(a=>`<div class="record"><div><strong>${esc(a.name)}</strong><small>${esc(a.custom_spec_name||a.spec_id)} · spec ${esc(a.spec_version)}</small></div><div class="record-actions"><span class="badge ${esc(a.status)}">${esc(a.status)}</span>${canManage&&a.status!=='retired'?`<button class="button ghost small" data-agent-status="${esc(a.id)}" data-next-status="${a.status==='active'?'paused':'active'}">${a.status==='active'?'Pause':'Resume'}</button><button class="button ghost small" data-agent-status="${esc(a.id)}" data-next-status="retired">Retire</button>`:''}</div></div>`).join('')}</div>`}
function memberList(items){if(!items.length)return '<div class="empty"><strong>No organization members found</strong></div>';const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';return `<div class="record-list">${items.map(m=>{const manageable=canManage&&m.role!=='owner'&&(state.workspace.role==='owner'||m.role!=='admin');const options=(state.workspace.role==='owner'?['admin','member','viewer']:['member','viewer']).map(r=>`<option value="${r}" ${m.role===r?'selected':''}>${r}</option>`).join('');return `<div class="record"><div><strong>${esc(m.name)}</strong><small>${esc(m.email)}</small></div><div class="record-actions">${manageable?`<select class="mini-select" data-member-role="${esc(m.id)}" aria-label="Role for ${esc(m.name)}">${options}</select><button class="button ghost small" data-member-remove="${esc(m.id)}">Remove</button>`:`<span class="badge">${esc(m.role)}</span>`}</div></div>`}).join('')}</div>`}
function organizationControls(){const role=state.workspace?.role,others=state.members.filter(m=>m.id!==state.user?.id);return `<section class="panel"><div class="panel-head"><div><div class="panel-title">Organization membership</div><div class="panel-sub">Ownership transfer and self-service leave</div></div></div>${role==='owner'?`<p class="help-note">Transfer ownership to an existing member. You will become an administrator and may then leave. The transfer is audited.</p>${others.length?`<div class="field"><label for="new-org-owner">New owner</label><select id="new-org-owner">${others.map(m=>`<option value="${esc(m.id)}">${esc(m.name)} · ${esc(m.role)}</option>`).join('')}</select></div><button class="button ghost small" data-transfer-ownership>Transfer ownership</button>`:'<p class="muted">Invite another member before transferring ownership.</p>'}<button class="button ghost small" data-leave-organization disabled title="Transfer ownership first">Leave organization (transfer ownership first)</button>`:`<p class="help-note">Leaving removes your access to this organization. It does not delete your account or shared records.</p><button class="button ghost small" data-leave-organization>Leave organization</button>`}</section>`}
function customSpecPanel(){const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';const values=state.agentSpecEditor?.data||{};const arr=(x)=>esc((x||[]).join(', '));const editor=state.agentSpecEditor?`<form id="agent-spec-form" class="agent-spec-editor"><h3>${state.agentSpecEditor.specId?'Edit draft version '+state.agentSpecEditor.version:'Create draft role'}</h3><label>Name<input name="name" required minlength="2" maxlength="120" value="${esc(values.name||'')}"></label><label>Role definition<textarea name="role_definition" required minlength="5" maxlength="5000">${esc(values.role_definition||'')}</textarea></label><label>Mission<textarea name="mission" required minlength="10" maxlength="3000">${esc(values.mission||'')}</textarea></label><label>Instructions (one per line)<textarea name="instructions">${esc((values.instructions||[]).join('\n'))}</textarea></label><label>Model selection label (optional)<input name="model_selection" maxlength="120" value="${esc(values.model_selection||'')}" placeholder="unassigned"></label><label>Requested capability IDs (comma separated)<input name="requested_capabilities" value="${arr(values.requested_capabilities)}"></label><label>Allowed data scopes (comma separated)<input name="allowed_data_scopes" value="${arr(values.allowed_data_scopes)}"></label><label>Proposed actions (comma separated)<input name="proposed_actions" value="${arr(values.proposed_actions)}"></label><label>Actions requiring human review (comma separated)<input name="human_approval_actions" value="${arr(values.human_approval_actions)}"></label><p class="help-note">Capability IDs are suggestions from the reviewed catalog, not grants. Model label is informational only; runtime identity, secrets, tools, and execution are not configured here.</p><div class="record-actions"><button class="button ghost small" type="button" data-spec-cancel>Cancel</button><button class="button primary small" type="submit">Save draft</button></div></form>`:'';const list=state.customSpecs.length?`<div class="record-list">${state.customSpecs.map(s=>`<div class="spec-card"><div class="panel-head"><div><h3>${esc(s.name)}</h3><small class="muted">Version ${s.current_version} · ${esc(s.status)} · author ${esc(s.owner_id===state.user?.id?'you':s.author_id===state.user?.id?'you':s.author_id||s.owner_id)}</small></div><span class="badge ${esc(s.status)}">${esc(s.status)}</span></div><p>${esc(s.mission)}</p><small class="muted">Requested scopes: ${esc((s.requested_capabilities||[]).join(', ')||'none')} · Proposed data: ${esc((s.allowed_data_scopes||[]).join(', ')||'none')}</small><div class="record-actions" style="margin-top:10px">${canManage&&['draft','changes_requested'].includes(s.version_state)?`<button class="button ghost small" data-spec-edit="${esc(s.id)}">Edit draft</button><button class="button ghost small" data-spec-submit="${esc(s.id)}" data-version="${s.current_version}">Submit for review</button>`:''}${s.version_state==='in_review'&&s.author_id!==state.user?.id?`<button class="button ghost small" data-spec-review="approve" data-spec-id="${esc(s.id)}" data-version="${s.current_version}">Approve</button><button class="button ghost small" data-spec-review="request_changes" data-spec-id="${esc(s.id)}" data-version="${s.current_version}">Request changes</button>`:''}${canManage&&s.version_state==='approved'?`<button class="button primary small" data-spec-publish="${esc(s.id)}" data-version="${s.current_version}">Publish version</button>`:''}${canManage&&s.version_state==='published'?`<button class="button ghost small" data-spec-deprecate="${esc(s.id)}" data-version="${s.current_version}">Deprecate</button><button class="button ghost small" data-agent-create-from-spec="${esc(s.version_id)}">Add registry instance</button>`:''}<button class="button ghost small" data-spec-history="${esc(s.id)}">${state.versionHistoryId===s.id?'Hide':'History'}</button></div>${state.versionHistoryId===s.id?`<div class="record-list history-list">${state.versionHistory.map(v=>`<div class="record"><div><strong>Version ${v.version} · ${esc(v.state)}</strong><small>By ${esc(v.author_id===state.user?.id?'you':v.author_id)}${v.review_notes?' · '+esc(v.review_notes):''}</small></div>${canManage&&v.version!==s.current_version?`<button class="button ghost small" data-spec-rollback="${esc(s.id)}" data-version="${v.version}">Draft rollback</button>`:''}</div>`).join('')}</div>`:''}</div>`).join('')}</div>`:'<div class="empty"><strong>No workspace role specifications yet</strong><p>Create a governed draft, then have another workspace member review it before an owner/admin publishes.</p></div>';const catalog=state.agentCapabilities.map(c=>`<div class="record"><div><strong>${esc(c.id)}</strong><small>${esc(c.name)} · data: ${esc(c.allowed_data_scopes.join(', '))}</small></div><span class="badge">proposal only</span></div>`).join('');return `<section class="panel"><div class="panel-head"><div><div class="panel-title">Versioned role specifications</div><div class="panel-sub">Draft → review → publish · no model runner or permission grant exists</div></div>${canManage?'<button class="button primary small" data-spec-create>＋ New draft</button>':''}</div>${editor}${list}<details class="capability-details"><summary>Reviewed capability catalog</summary><div class="record-list">${catalog}</div><p class="help-note">Catalog entries constrain what a draft may request, but do not authorize runtime access. All external actions remain unavailable.</p></details></section>`}
function invitationPanel(){const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';const outgoing=state.workspaceInvitations.length?`<div class="record-list">${state.workspaceInvitations.map(i=>`<div class="record"><div><strong>${esc(i.email)}</strong><small>${esc(i.role)} · expires ${new Date(i.expires_at).toLocaleDateString()}</small></div><button class="button ghost small" data-invite-revoke="${esc(i.id)}">Revoke</button></div>`).join('')}</div>`:'<div class="empty"><strong>No pending invitations</strong></div>';const incoming=state.myInvitations.length?`<div class="record-list">${state.myInvitations.map(i=>`<div class="record"><div><strong>${esc(i.workspace_name)}</strong><small>${esc(i.organization_name)} · ${esc(i.role)} · invited by ${esc(i.invited_by_name)} · expires ${new Date(i.expires_at).toLocaleDateString()}</small></div><div class="record-actions"><button class="button primary small" data-invite-accept="${esc(i.id)}">Accept</button><button class="button ghost small" data-invite-decline="${esc(i.id)}">Decline</button></div></div>`).join('')}</div>`:'<div class="empty"><strong>No invitations for this account</strong></div>';return `<section class="panel"><div class="panel-head"><div><div class="panel-title">Invitations for you</div><div class="panel-sub">Invites are bound to your signed-in email; verification is required to accept</div></div></div>${incoming}${state.user?.email_verified_at?'':'<p class="help-note">Verify your account email before accepting an invitation.</p>'}</section><section class="panel"><div class="panel-head"><div><div class="panel-title">Workspace invitations</div><div class="panel-sub">Invitations expire after seven days</div></div></div>${canManage?`<form id="invite-form" class="invite-form"><label class="sr-only" for="invite-email">Email address</label><input id="invite-email" name="email" type="email" maxlength="254" required placeholder="colleague@example.com"><label class="sr-only" for="invite-role">Role</label><select id="invite-role" name="role"><option value="member">Member</option><option value="viewer">Viewer</option>${state.workspace.role==='owner'?'<option value="admin">Admin</option>':''}</select><button class="button primary small" type="submit">Invite</button></form><p class="help-note">The invitee must sign in with this exact email address and verify it before accepting. If email delivery is not configured, the invitation remains visible here but no notice is sent.</p>`:'<p class="help-note">Only workspace owners and admins can create or revoke invitations.</p>'}${outgoing}</section>`}
function retentionHoldPanel(){
 const canManage=['owner','admin'].includes(state.workspace?.role),items=state.retentionHolds||[],policy=state.retentionPolicy||{};
 const labels={active:'Active',scheduled:'Scheduled',expired:'Expired',released:'Released'};
 const rows=items.length?'<div class="record-list">'+items.map(item=>'<div class="record"><div><strong>'+esc(item.reason)+'</strong><small>'+esc(item.reference||'No reference')+' · starts '+new Date(item.starts_at).toLocaleString()+(item.ends_at?' · ends '+new Date(item.ends_at).toLocaleString():'')+'</small><small>'+(item.released_at?'Released '+new Date(item.released_at).toLocaleString():'Created '+new Date(item.created_at).toLocaleString())+'</small></div><div class="record-actions"><span class="badge '+(item.status==='active'?'pending':'')+'">'+(labels[item.status]||esc(item.status))+'</span>'+(canManage&&item.status!=='released'?'<button class="button ghost small" data-mf-retention-release="'+esc(item.id)+'">Release hold</button>':'')+'</div></div>').join('')+'</div>':'<div class="empty"><strong>No legal holds recorded</strong><p>When a hold is active, scheduled ephemeral cleanup is suspended for this workspace.</p></div>';
 const form=canManage?'<form id="mf-retention-hold-form"><div class="field"><label>Hold reason</label><input name="reason" required minlength="5" maxlength="1000" placeholder="e.g. Litigation preservation"></div><div class="field"><label>Case or reference (optional)</label><input name="reference" maxlength="200" placeholder="Internal case reference"></div><div class="field"><label>Starts at (local time, optional)</label><input name="starts_at" type="datetime-local"></div><div class="field"><label>Ends at (local time, optional)</label><input name="ends_at" type="datetime-local"></div><button class="button primary small" type="submit">Create legal hold</button></form>':'<p class="help-note">Only workspace owners/admins can view, create or release legal holds.</p>';
 const policies=[['Expired sessions',policy.expired_sessions||'Deleted after expiry'],['Email action tokens',policy.email_action_tokens||'Deleted after expiry; consumed tokens after 30 days'],['Uncommitted planning previews',policy.uncommitted_planning_previews||'Deleted 30 days after expiry'],['AI planning counters',policy.ai_planning_usage_counters||'Retained 90 days'],['Audit and financial records',policy.audit_events||'Not deleted by ephemeral cleanup'],['Business and job history',policy.business_and_operational_records||'Not deleted by ephemeral cleanup']];
 return '<section class="panel" id="mf-retention-controls"><div class="panel-head"><div><div class="panel-title">Legal holds & data retention</div><div class="panel-sub">Workspace-level preservation controls · owner/admin access</div></div></div><div class="stat-strip">'+stat('Recorded holds',items.length,'⌑')+stat('Active holds',items.filter(x=>x.status==='active').length,'⏸')+stat('Scheduled holds',items.filter(x=>x.status==='scheduled').length,'◷')+stat('Last daily cleanup',state.retentionCleanupAt?new Date(state.retentionCleanupAt).toLocaleDateString():'Not recorded','↻')+'</div><p class="help-note">An active hold pauses all ephemeral cleanup for this workspace. The cleanup job does not delete audit events, financial ledgers, business records or agent-job history. A hold is a preservation control, not a legal-compliance certification.</p>'+form+'<h3>Retention policy</h3><div class="record-list">'+policies.map(([label,value])=>'<div class="record"><strong>'+esc(label)+'</strong><small>'+esc(value)+'</small></div>').join('')+'</div><h3>Hold register</h3>'+rows+'</section>';
}

function salesGrowthWorkspace(){
 const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';
 const opportunities=state.opportunities||[],contacts=state.contacts||[];
 const active=opportunities.filter(o=>!['won','lost'].includes(o.stage));
 const stages=['qualification','proposal','negotiation','won','lost'];
 const counts=Object.fromEntries(stages.map(stage=>[stage,opportunities.filter(o=>o.stage===stage).length]));
 const today=new Date();today.setHours(0,0,0,0);
 const followups=active.filter(o=>o.follow_up_date).map(o=>Object.assign({},o,{followDate:new Date(o.follow_up_date+'T00:00:00')})).filter(o=>!Number.isNaN(o.followDate.getTime())).sort((a,b)=>a.followDate-b.followDate);
 const overdue=followups.filter(o=>o.followDate<today);
 const dueSoon=followups.filter(o=>o.followDate>=today&&o.followDate<=new Date(today.getTime()+7*86400000));
 const total=opportunities.length||1;
 const stageMarkup=stages.map(stage=>'<div class="mf-sales-stage"><div><span>'+stage+'</span><strong>'+counts[stage]+'</strong></div><div class="mf-sales-track"><i style="width:'+Math.round(counts[stage]/total*100)+'%"></i></div></div>').join('');
 const followMarkup=followups.length?'<div class="mf-sales-followups">'+followups.slice(0,6).map(o=>'<article class="mf-sales-followup '+(o.followDate<today?'overdue':'')+'"><div><strong>'+esc(o.name)+'</strong><small>'+esc(o.contact_name||'No linked contact')+' · '+esc(o.next_step||'Next step not recorded')+'</small></div><div class="mf-sales-followup-date"><span>'+(o.followDate<today?'Overdue':'Due')+'</span><strong>'+o.followDate.toLocaleDateString(undefined,{month:'short',day:'numeric'})+'</strong></div>'+(canManage?'<button class="text-button" data-opportunity-edit="'+esc(o.id)+'">Open</button>':'')+'</article>').join('')+'</div>':'<div class="empty compact"><strong>No follow-ups scheduled</strong><p>Add a follow-up date to an opportunity to keep the next action visible.</p></div>';
 return '<section class="mf-sales-hero"><div><span class="eyebrow">REVENUE RELATIONSHIPS</span><h2>Turn conversations into momentum.</h2><p>Keep every lead, opportunity, next step, and follow-up visible in one workspace.</p><div class="mf-sales-actions"><button class="button primary" data-action="new-opportunity">＋ Add opportunity</button><button class="button ghost" data-action="new-contact">＋ Add contact</button></div></div><div class="mf-sales-hero-mark"><span>↗</span><small>SALES<br>WORKSPACE</small></div></section>'+
 '<section class="mf-sales-metrics">'+stat('Contacts',contacts.length,'♧')+stat('Active opportunities',active.length,'↗')+stat('Overdue follow-ups',overdue.length,'!')+stat('Due in 7 days',dueSoon.length,'◷')+'</section>'+
 '<div class="mf-sales-grid"><section class="panel mf-sales-pipeline"><div class="panel-head"><div><div class="panel-title">Pipeline overview</div><div class="panel-sub">Recorded opportunity counts by current stage · estimates are not revenue</div></div></div><div class="mf-sales-stage-list">'+stageMarkup+'</div><p class="help-note">Move opportunities through stages as decisions are confirmed. Won and lost records remain visible for history.</p></section>'+
 '<section class="panel mf-sales-followup-panel"><div class="panel-head"><div><div class="panel-title">Follow-up desk</div><div class="panel-sub">Scheduled next actions for active opportunities</div></div><span class="stage-pill">'+followups.length+' scheduled</span></div>'+followMarkup+'</section></div>'+
 '<div class="mf-sales-record-grid"><section class="panel"><div class="panel-head"><div><div class="panel-title">Contacts & relationships</div><div class="panel-sub">Team-entered people and partner records · no CRM is connected</div></div></div>'+contactList(contacts)+'</section><section class="panel"><div class="panel-head"><div><div class="panel-title">Opportunity register</div><div class="panel-sub">Manual pipeline tracking · optional estimates are not financial reporting</div></div></div>'+opportunityList(opportunities)+'</section></div>';
}

function operationsCenterWorkspace(d,myTasks){
 const projects=state.projects||[],sops=state.sops||[];
 const openTasks=myTasks.filter(t=>!['done','cancelled'].includes(t.status));
 const blocked=myTasks.filter(t=>t.status==='blocked');
 const done=myTasks.filter(t=>t.status==='done');
 const today=new Date();today.setHours(0,0,0,0);
 const overdue=myTasks.filter(t=>t.due_date&&!['done','cancelled'].includes(t.status)&&new Date(t.due_date+'T00:00:00')<today);
 const activeProjects=projects.filter(p=>!['completed','done','archived'].includes(String(p.status||'').toLowerCase()));
 const projectRows=projects.length?projectList(projects):'<div class="empty compact"><strong>No projects recorded</strong><p>Create a project to give a larger initiative its own scope and status.</p></div>';
 const sopRows=sops.length?sopList(sops):'<div class="empty compact"><strong>No procedures recorded</strong><p>Capture repeatable operating knowledge as versioned procedures.</p></div>';
 const statusRows=['todo','doing','blocked','done','cancelled'].map(status=>({status,count:myTasks.filter(t=>t.status===status).length}));
 return '<section class="mf-ops-hero"><div><span class="eyebrow">PLAN · COORDINATE · DELIVER</span><h2>Make the work repeatable.</h2><p>Bring projects, tasks, dependencies and operating procedures into one clear execution view.</p><div class="mf-ops-actions"><button class="button primary" data-action="new-project">＋ Add project</button><button class="button ghost" data-action="new-task">＋ Add task</button><button class="button ghost" data-action="new-sop">＋ Add procedure</button></div></div><div class="mf-ops-visual"><span>Mi</span><i></i><b></b><small>OPERATING<br>SYSTEM</small></div></section>'+
 '<section class="mf-ops-metrics">'+stat('Projects',projects.length,'▤')+stat('Active projects',activeProjects.length,'↗')+stat('Open tasks',openTasks.length,'▦')+stat('Overdue tasks',overdue.length,'!')+'</section>'+
 '<div class="mf-ops-overview-grid"><section class="panel"><div class="panel-head"><div><div class="panel-title">Task health</div><div class="panel-sub">Tasks assigned to Operations Center</div></div><span class="stage-pill">'+done.length+' completed</span></div><div class="mf-ops-status-list">'+statusRows.map(x=>'<div class="mf-ops-status"><div><span>'+x.status+'</span><strong>'+x.count+'</strong></div><div class="mf-ops-track"><i style="width:'+(myTasks.length?Math.round(x.count/myTasks.length*100):0)+'%"></i></div></div>').join('')+'</div><div class="mf-ops-attention"><strong>'+overdue.length+' overdue · '+blocked.length+' blocked</strong><span>Based on saved task statuses and due dates. No reminders are sent automatically.</span></div></section>'+
 '<section class="panel"><div class="panel-head"><div><div class="panel-title">Projects & delivery</div><div class="panel-sub">Workspace-scoped initiatives · manually maintained status</div></div><button class="button ghost small" data-action="new-project">＋ New</button></div>'+projectRows+'</section></div>'+
 '<section class="panel mf-ops-tasks"><div class="panel-head"><div><div class="panel-title">Operations task board</div><div class="panel-sub">'+myTasks.length+' recorded tasks · status, notes and dependencies remain editable below</div></div><button class="button ghost small" data-action="new-task">＋ Add task</button></div>'+taskRows(myTasks)+'</section>'+
 '<section class="panel mf-ops-sops"><div class="panel-head"><div><div class="panel-title">Operating procedures</div><div class="panel-sub">Versioned reference text · publishing does not automate actions</div></div><button class="button ghost small" data-action="new-sop">＋ Add procedure</button></div>'+sopRows+'<p class="help-note">Procedure publication records an approved reference version. It does not run automations, grant access, or replace staff training and review.</p></section>';
}

function divisionPage(){const d=divisions.find(x=>x[0]===state.division),myTasks=state.tasks.filter(t=>t.division_id===d[0]&&(state.search===''||(t.title+' '+t.description).toLowerCase().includes(state.search.toLowerCase())));let right='';let action=`<button class="button primary" data-action="new-task">＋ Add task</button>`;let left=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Work in ${esc(d[1])}</div><div class="panel-sub">${myTasks.length} record${myTasks.length===1?'':'s'} · task updates are saved to this workspace</div></div></div>${taskRows(myTasks)}</section>`;
if(d[0]==='ai-workforce'){left=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Workspace agents</div><div class="panel-sub">Registry and role lifecycle · approved internal jobs run through the queue; paid model dispatch is disabled by default</div></div><button class="button ghost small" data-action="new-agent">＋ Add founding role</button></div>${agentList(state.agents)}</section>${customSpecPanel()}`;right=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Founding specifications</div><div class="panel-sub">Starting role ideas; their text does not grant permissions</div></div></div>${state.specs.map(s=>`<article class="spec-card"><h3>${esc(s.name)}</h3><p>${esc(s.mission)}</p><div class="spec-skills">${s.skills.slice(0,3).map(k=>`<span class="tag">${esc(k)}</span>`).join('')}</div><small class="muted">${esc(s.version)} · ${esc(s.permissions.length)} proposed legacy scope labels</small></article>`).join('')}</section>`}
if(d[0]==='legal-governance'){left=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Approvals & reviews</div><div class="panel-sub">Human decision records · approvals do not trigger external actions</div></div><button class="button ghost small" data-action="new-approval">＋ Request</button></div>${approvalList(state.approvals)}</section>`;right=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Team & access</div><div class="panel-sub">Organization members · role changes are audited</div></div></div>${memberList(state.members)}<p class="help-note">Workspace removal changes access only; it does not delete the member's account or workspace records.</p></section>${organizationControls()}${invitationPanel()}${retentionHoldPanel()}<section class="panel"><div class="panel-head"><div><div class="panel-title">Security posture</div><div class="panel-sub">v0.2 preview controls & limits</div></div></div><div class="help-note" style="border-top:0;margin-top:0">Workspace access is checked on the server. Agent specifications do not grant permissions. There are no connected tools, no external execution, and no legal-compliance certification. Review the security documentation before any production use.</div><button class="button ghost small" data-action="audit">View recent audit</button><div class="record-actions" style="margin-top:12px"><button class="button ghost small" data-session-rotate>Rotate this session</button><button class="button ghost small" data-session-revoke>Sign out other sessions</button><button class="button ghost small" data-export-workspace>Download workspace data</button></div><p class="help-note">Exports include workspace records and audit history. Protect downloaded files; deleting or sharing an export is your responsibility.</p></section>`}
if(d[0]==='sales-growth'){return salesGrowthWorkspace()}
if(d[0]==='venture-studio'){left=ventureStudioPanel();right=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Venture portfolio</div><div class="panel-sub">Existing business records are reused; no duplicate venture registry is created.</div></div><button class="button ghost small" data-action="new-business">＋ Add venture</button></div>${businessList(state.businesses)}</section>`;}
if(d[0]==='business-builder'){
 const portfolio=state.businesses||[];
 const stageCounts=['idea','validating','building','launched','paused'].map(stage=>({stage,count:portfolio.filter(b=>String(b.stage||'idea').toLowerCase()===stage).length}));
 const totalOpen=state.tasks.filter(t=>!['done','cancelled'].includes(t.status)).length;
 left=`<section class="panel bb-overview"><div class="panel-head"><div><div class="panel-title">Business operating overview</div><div class="panel-sub">A live view of the business records in this workspace</div></div><button class="button primary small" data-action="new-business">＋ Create business</button></div><div class="bb-summary-grid"><div><span>Portfolio records</span><strong>${portfolio.length}</strong><small>Saved business profiles</small></div><div><span>Open priorities</span><strong>${totalOpen}</strong><small>Across this workspace</small></div><div><span>Launched</span><strong>${stageCounts.find(x=>x.stage==='launched').count}</strong><small>Marked as launched</small></div></div><div class="bb-stage-area"><div class="bb-stage-heading"><strong>Venture lifecycle</strong><span>Current recorded stages</span></div><div class="bb-stage-track">${stageCounts.map(x=>`<div class="bb-stage"><div class="bb-stage-bar"><i style="height:${portfolio.length?Math.max(5,Math.round(x.count/portfolio.length*100)):5}%"></i></div><strong>${x.count}</strong><small>${x.stage}</small></div>`).join('')}</div></div></section><section class="panel bb-build-path"><div class="panel-head"><div><div class="panel-title">Business build path</div><div class="panel-sub">Use the connected workspaces to develop each venture</div></div></div><div class="bb-path-grid"><button data-go="venture-studio"><span>01</span><strong>Validate the idea</strong><small>Capture the customer problem, assumptions, experiments and evidence.</small><b>Open Venture Studio →</b></button><button data-go="operations-center"><span>02</span><strong>Organize operations</strong><small>Turn the operating plan into projects, tasks and procedures.</small><b>Open Operations →</b></button><button data-go="sales-growth"><span>03</span><strong>Build relationships</strong><small>Track contacts, follow-ups and manually recorded opportunities.</small><b>Open Sales & Growth →</b></button><button data-go="financial-command"><span>04</span><strong>Establish financial visibility</strong><small>Review the current finance workspace and its connected-data limits.</small><b>Open Financial Command →</b></button></div><p class="help-note">These are linked planning areas, not automated business formation, legal, tax, banking, or sales services.</p></section>`;
 right=`<section class="panel bb-portfolio"><div class="panel-head"><div><div class="panel-title">Your business portfolio</div><div class="panel-sub">Business profiles saved in the current workspace</div></div><span class="badge">${portfolio.length} records</span></div>${businessList(portfolio)}</section><section class="panel bb-guidance"><div class="panel-title">Workspace structure</div><p>Each business profile is a record inside this workspace. If a venture needs separate membership, permissions, or data isolation, create a dedicated workspace rather than treating a portfolio card as a security boundary.</p><button class="button ghost small" data-go="founder-hq">Return to Founder HQ →</button></section>`;
}
if(d[0]==='financial-command'){left=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Financial records</div><div class="panel-sub">No accounting source is connected</div></div></div><div class="empty"><div class="empty-icon">$</div><strong>Financial data is unavailable</strong><p>MiFounders has no income, expense, cash, or forecast records for this workspace. Connect an accounting source in a future release or add records when that capability is available.</p></div></section>`;right=`<section class="panel"><div class="panel-title">Financial safety</div><p class="help-note">No financial data is fabricated. No payments, transfers, invoices, or commitments can be initiated in this build. Any future financial actions will need explicit runtime authorization and an approval trail.</p></section>`}
if(d[0]==='operations-center'){return operationsCenterWorkspace(d,myTasks)}
if(d[0]==='automation-engine'){right=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Founder planning records</div><div class="panel-sub">Saved planning-preview tasks; these are separate from agent execution jobs</div></div></div>${workflowList()}<p class="help-note">These records are saved planning previews, not worker jobs. Use the approval-gated agent-job queue below for division workflow requests.</p></section>`}
if(d[0]==='intelligence-analytics'){const a=state.analytics||{},totals=a.totals||{},attention=a.attention||{},breakdowns=a.breakdowns||{};const rows=(items,empty)=>items?.length?`<div class="record-list">${items.map(x=>`<div class="record"><strong>${esc(x.label||'Unassigned')}</strong><span class="stage-pill">${Number(x.count||0)} records</span></div>`).join('')}</div>`:`<div class="empty"><p>${empty}</p></div>`;left=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Operating snapshot</div><div class="panel-sub">Workspace records only · as of ${esc(a.as_of_date||'—')}</div></div></div><div class="stat-strip">${stat('Businesses',totals.businesses||0,'◇')}${stat('Open tasks',totals.open_tasks||0,'▦')}${stat('Contacts',totals.contacts||0,'♧')}${stat('Opportunities',totals.opportunities||0,'↗')}${stat('Active projects',totals.active_projects||0,'▤')}${stat('Pending approvals',totals.pending_approvals||0,'◷')}</div></section><section class="panel"><div class="panel-head"><div><div class="panel-title">Needs attention</div><div class="panel-sub">Date-based workload indicators; no automatic follow-up is sent.</div></div></div><div class="stat-strip">${stat('Overdue tasks',attention.overdue_tasks||0,'!')}${stat('Tasks due in 7 days',attention.tasks_due_next_7_days||0,'◷')}${stat('Overdue follow-ups',attention.overdue_follow_ups||0,'!')}${stat('Follow-ups in 7 days',attention.follow_ups_next_7_days||0,'◷')}</div></section>`;right=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Business stages</div><div class="panel-sub">Current internal portfolio labels</div></div></div>${rows(breakdowns.business_stages,'No business records yet.')}</section><section class="panel"><div class="panel-head"><div><div class="panel-title">Task status</div><div class="panel-sub">Current task workload</div></div></div>${rows(breakdowns.task_statuses,'No tasks recorded yet.')}</section><section class="panel"><div class="panel-head"><div><div class="panel-title">Work by division</div><div class="panel-sub">Task counts by assigned division</div></div></div>${rows(breakdowns.task_divisions,'No division task records yet.')}</section><section class="panel"><div class="panel-head"><div><div class="panel-title">Opportunity pipeline</div><div class="panel-sub">Manual stage counts only; opportunity estimates are not revenue</div></div></div>${rows(breakdowns.opportunity_stages,'No opportunities recorded yet.')}</section><p class="help-note">This snapshot excludes estimated opportunity values, revenue, profitability and forecasts. No external analytics or accounting source is connected; counts describe recorded activity, not business performance.</p>`}
 if(!right)right=`<section class="panel"><div class="panel-head"><div><div class="panel-title">Workspace focus</div><div class="panel-sub">A clear place to make progress</div></div></div><div class="empty"><div class="empty-icon">${esc(d[2])}</div><strong>Keep the work visible</strong><p>Capture the next concrete step. Each task stays linked to ${esc(d[1])} and this workspace.</p><button class="button ghost small" data-action="new-task">Create a task</button></div></section>`;
return `<div class="section-heading"><div><span class="eyebrow green">${esc(d[3].toUpperCase())} DIVISION</span><h1>${esc(d[1])}</h1><p>${esc(d[4]||d[1])}</p></div>${action}</div><div class="division-intro"><p>Workspace: <strong>${esc(state.workspace.name)}</strong> · Your data is isolated to this workspace. v0.1 provides task and setup records; capabilities still marked unavailable are not represented as complete.</p></div><div class="division-layout">${left}${right}</div>`}
function approvalList(items){if(!items.length)return '<div class="empty"><strong>Nothing waiting for review</strong><p>Approval requests are records only; no external action is authorized.</p></div>';const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';return `<div class="record-list">${items.map(a=>{const canReview=canManage&&a.requested_by!==state.user?.id;const meta=[new Date(a.created_at).toLocaleString(),a.payload_sha256?`payload ${esc(a.payload_sha256.slice(0,16))}…`:null,a.expires_at?`expires ${new Date(a.expires_at).toLocaleString()}`:null].filter(Boolean).join(' · ');return `<div class="record"><div><strong>${esc(a.action)}</strong><small>${esc(a.summary)}<br>${meta}${a.workflow_run_id?'<br>Bound to a planned workflow payload · approval never executes it.':''}</small>${a.status==='pending'&&!canReview?'<small class="muted">A different owner/admin must review this request.</small>':''}</div><div class="record-actions"><span class="badge ${a.status==='pending'?'pending':''}">${esc(a.status)}</span>${a.status==='pending'&&canReview?`<button class="button ghost small" data-review="${esc(a.id)}" data-decision="rejected">Decline</button><button class="button primary small" data-review="${esc(a.id)}" data-decision="approved">Record approval</button>`:''}</div></div>`}).join('')}</div>`}
function searchResultsPanel(){
 const q=state.search.toLowerCase();if(!q)return '';const hits=[];
 for(const t of state.tasks)if((t.title+' '+t.description+' '+t.assignee_name).toLowerCase().includes(q))hits.push({type:'Task',title:t.title,detail:nameOf(t.division_id)+' · '+t.status,division:t.division_id});
 for(const b of state.businesses)if((b.name+' '+b.description+' '+b.objective).toLowerCase().includes(q))hits.push({type:'Business',title:b.name,detail:b.stage,division:'business-builder'});
 for(const c of state.contacts)if((c.name+' '+c.email+' '+c.company+' '+c.notes).toLowerCase().includes(q))hits.push({type:'Contact',title:c.name,detail:[c.company,c.relationship].filter(Boolean).join(' · '),division:'sales-growth'});
 for(const o of state.opportunities)if((o.name+' '+o.contact_name+' '+o.notes+' '+o.stage).toLowerCase().includes(q))hits.push({type:'Opportunity',title:o.name,detail:[o.contact_name,o.stage].filter(Boolean).join(' · '),division:'sales-growth'});
 for(const p of state.projects)if((p.name+' '+p.description+' '+p.status).toLowerCase().includes(q))hits.push({type:'Project',title:p.name,detail:p.status,division:'operations-center'});
 for(const s of state.sops)if((s.title+' '+s.content+' '+s.status).toLowerCase().includes(q))hits.push({type:'SOP',title:s.title,detail:'v'+s.current_version+' · '+s.status,division:'operations-center'});
 for(const a of state.approvals)if((a.action+' '+a.summary+' '+a.status).toLowerCase().includes(q))hits.push({type:'Approval',title:a.action,detail:a.status+' · '+a.summary,division:'legal-governance'});
 for(const w of state.workflowRuns)if((w.state+' '+(w.task_ids||[]).join(' ')+' '+w.payload_sha256).toLowerCase().includes(q))hits.push({type:'Plan',title:`${w.state} workflow plan`,detail:`${(w.task_ids||[]).length} saved tasks · ${w.payload_sha256.slice(0,12)}`,division:'automation-engine'});
 return `<section class="panel search-results-panel"><div class="panel-head"><div><div class="panel-title">Search this workspace</div><div class="panel-sub">${hits.length} result${hits.length===1?'':'s'} across tasks, businesses, CRM, projects, SOPs, approvals and plans</div></div><button class="button ghost small" data-search-clear>Clear search</button></div>${hits.length?`<div class="record-list">${hits.slice(0,30).map(x=>`<button class="quick-link search-hit" data-go="${esc(x.division)}"><span class="quick-symbol">⌕</span><span><strong>${esc(x.title)}</strong><small>${esc(x.type)} · ${esc(x.detail)}</small></span></button>`).join('')}</div>`:'<div class="empty"><strong>No matching records</strong><p>Try a name, detail, status, approval summary, or plan identifier.</p></div>'}</section>`
}

function financeMoneyMinor(v){return new Intl.NumberFormat(undefined,{style:'currency',currency:'USD'}).format((Number(v)||0)/100)}
function financeMoneyCurrencyMinor(v,currency='USD'){return new Intl.NumberFormat(undefined,{style:'currency',currency:currency||'USD'}).format((Number(v)||0)/100)}
function financeMoneyMicro(v){return new Intl.NumberFormat(undefined,{style:'currency',currency:'USD',maximumFractionDigits:6}).format((Number(v)||0)/1000000)}
function bindFinanceTabs(){
 document.querySelectorAll('[data-finance-tab]').forEach(button=>{
  const active=button.dataset.financeTab===state.financeTab;
  button.classList.toggle('active',active);button.setAttribute('aria-selected',active?'true':'false');
  button.onclick=()=>{const tab=button.dataset.financeTab;if(tab==='overview'){state.financeTab='overview';state.financeEntryDetail=null;loadFinanceDashboard();}else loadFinanceSubpage(tab)};
 });
}
async function loadFinanceSubpage(tab){
 state.financeTab=tab;state.financeEntryDetail=null;
 document.querySelectorAll('[data-finance-tab]').forEach(button=>{
  const active=button.dataset.financeTab===tab;button.classList.toggle('active',active);button.setAttribute('aria-selected',active?'true':'false');
 });
 const root=$('#finance-dashboard-root');if(!root)return;
 if(!canManageWorkspace()){root.innerHTML='<div class="empty"><strong>Finance access is restricted</strong><p>Chart of accounts, journal and reconciliation details require workspace owner or admin access.</p></div>';return;}
 const wid=encodeURIComponent(state.workspace.id);root.innerHTML='<p class="help-note">Loading finance records…</p>';
 try{
  if(tab==='accounts'){
   const accounts=await api('/finance/accounts?workspace_id='+wid);
   root.innerHTML='<div class="panel-head"><div><div class="panel-title">Chart of accounts</div><div class="panel-sub">Workspace-scoped accounts and balances from immutable journal entries, including reversals.</div></div></div>'+
    '<div class="record-list">'+(accounts.length?accounts.map(a=>'<div class="record"><div><strong>'+esc(a.code)+' · '+esc(a.name)+'</strong><small>'+esc(a.account_type)+' · '+esc(a.currency)+' · '+(a.is_system?'System account':'Workspace account')+' · '+esc(a.status)+'</small></div><div class="record-actions"><strong>'+financeMoneyCurrencyMinor(a.balance_minor,a.currency)+'</strong></div></div>').join(''):'<div class="empty"><strong>No accounts recorded</strong><p>Create the first account only when its accounting purpose and classification are confirmed.</p></div>')+'</div>'+
    '<section class="panel mf-finance-subpanel"><div class="panel-title">Add account</div><form id="finance-account-form"><div class="field"><label for="finance-account-code">Account code</label><input id="finance-account-code" name="code" maxlength="40" required placeholder="e.g. 1000"></div><div class="field"><label for="finance-account-name">Account name</label><input id="finance-account-name" name="name" maxlength="120" required placeholder="e.g. Operating cash"></div><div class="field"><label for="finance-account-type">Account type</label><select id="finance-account-type" name="account_type"><option value="asset">Asset</option><option value="liability">Liability</option><option value="equity">Equity</option><option value="revenue">Revenue</option><option value="expense">Expense</option></select></div><button class="button primary small" type="submit">Create account</button></form></section>';
   const form=$('#finance-account-form');if(form)form.onsubmit=async event=>{event.preventDefault();const data=new FormData(form);try{await api('/finance/accounts',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,code:String(data.get('code')||'').trim(),name:String(data.get('name')||'').trim(),account_type:data.get('account_type'),currency:'USD'})});toast('Account created and audited.');await loadFinanceSubpage('accounts');}catch(error){toast(error.message)}};
   return;
  }
  if(tab==='ledger'){
   const lines=await api('/finance/ledger?workspace_id='+wid);
   root.innerHTML='<div class="panel-head"><div><div class="panel-title">General ledger</div><div class="panel-sub">Journal-line history, including reversal records. Latest 500 lines.</div></div></div>'+
    '<div class="record-list">'+(lines.length?lines.map(x=>'<div class="record"><div><strong>'+esc(x.account_code)+' · '+esc(x.account_name)+'</strong><small>'+new Date(x.effective_at).toLocaleString()+' · '+esc(x.description)+' · '+esc(x.source_type)+' · '+esc(x.status)+'</small><small>'+esc(x.memo||'No line memo')+'</small></div><div class="record-actions"><strong>'+(Number(x.debit_minor)?'Dr '+financeMoneyCurrencyMinor(x.debit_minor,x.currency):'Cr '+financeMoneyCurrencyMinor(x.credit_minor,x.currency))+'</strong><button class="button ghost small" data-finance-entry="'+esc(x.entry_id)+'">Entry detail</button></div></div>').join(''):'<div class="empty"><strong>No ledger lines</strong><p>Posted journal entries will appear here.</p></div>')+'</div><div id="finance-entry-detail"></div>';
   bindFinanceEntryDetails();return;
  }
  if(tab==='journal'){
   const [entries,accounts]=await Promise.all([api('/finance/journal-entries?workspace_id='+wid),api('/finance/accounts?workspace_id='+wid)]);const activeAccounts=accounts.filter(account=>account.status==='active'&&account.currency==='USD');
   root.innerHTML='<div class="panel-head"><div><div class="panel-title">Journal entries</div><div class="panel-sub">Posted entries are immutable; corrections use a linked reversal.</div></div></div>'+
    '<div class="record-list">'+(entries.length?entries.map(x=>'<div class="record"><div><strong>'+esc(x.description)+'</strong><small>'+new Date(x.effective_at).toLocaleString()+' · '+esc(x.source_type)+' · '+esc(x.status)+'</small><small>'+esc(x.id)+' · '+esc(x.currency)+'</small></div><div class="record-actions"><button class="button ghost small" data-finance-entry="'+esc(x.id)+'">View lines</button></div></div>').join(''):'<div class="empty"><strong>No journal entries</strong><p>Manual entries must balance before posting.</p></div>')+'</div><div id="finance-entry-detail"></div>'+
    '<section class="panel mf-finance-subpanel"><div class="panel-title">Post a manual journal entry</div><p class="help-note">This creates an internal ledger record only. It does not move money or initiate a payment. Posting is limited to workspace owners/admins and requires equal debits and credits.</p>'+
    '<form id="finance-journal-form"><div class="field"><label for="finance-journal-description">Description</label><input id="finance-journal-description" name="description" maxlength="500" required placeholder="Describe the accounting event"></div>'+
    '<div class="field"><label for="finance-debit-account">Debit account</label><select id="finance-debit-account" name="debit_account" required>'+activeAccounts.map(a=>'<option value="'+esc(a.id)+'">'+esc(a.code)+' · '+esc(a.name)+'</option>').join('')+'</select></div>'+
    '<div class="field"><label for="finance-credit-account">Credit account</label><select id="finance-credit-account" name="credit_account" required>'+activeAccounts.map(a=>'<option value="'+esc(a.id)+'">'+esc(a.code)+' · '+esc(a.name)+'</option>').join('')+'</select></div>'+
    '<div class="field"><label for="finance-journal-amount">Amount (USD)</label><input id="finance-journal-amount" name="amount" type="number" min="0.01" step="0.01" required placeholder="0.00"></div>'+
    '<div class="field"><label for="finance-journal-source">Source reference (optional)</label><input id="finance-journal-source" name="source_id" maxlength="200" placeholder="Invoice, receipt or internal reference"></div>'+
    '<button class="button primary small" type="submit" '+(activeAccounts.length<2?'disabled':'')+'>Review and post entry</button></form></section>';
   bindFinanceEntryDetails();
   const form=$('#finance-journal-form');if(form){form.addEventListener('input',()=>{form.dataset.idempotency='';});form.onsubmit=async event=>{event.preventDefault();const data=new FormData(form),amount=Math.round(Number(data.get('amount'))*100);if(!Number.isSafeInteger(amount)||amount<=0||data.get('debit_account')===data.get('credit_account')){toast('Choose two different accounts and enter a positive amount.');return;}if(!confirm('Post this balanced internal journal entry? This will create an audited ledger record but will not move money.'))return;const submit=form.querySelector('button[type="submit"]');if(submit)submit.disabled=true;const requestKey=form.dataset.idempotency||(form.dataset.idempotency=crypto.randomUUID());try{await api('/finance/journal-entries',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,source_type:'manual',source_id:String(data.get('source_id')||'manual-entry'),idempotency_key:requestKey,description:String(data.get('description')||'').trim(),currency:'USD',lines:[{account_id:data.get('debit_account'),debit_minor:amount,credit_minor:0,memo:'Manual journal debit'},{account_id:data.get('credit_account'),debit_minor:0,credit_minor:amount,memo:'Manual journal credit'}]})});toast('Journal entry posted and audited.');await loadFinanceSubpage('journal');}catch(error){toast(error.message);if(submit)submit.disabled=false}};}
   return;
  }
  if(tab==='reconciliation'){
   const [trial,audit]=await Promise.all([api('/finance/trial-balance?workspace_id='+wid),api('/finance/audit/verify?workspace_id='+wid)]);
   root.innerHTML='<div class="panel-head"><div><div class="panel-title">Ledger reconciliation</div><div class="panel-sub">Internal trial balance and hash-chain integrity. External bank/processor matching is separate.</div></div><span class="badge '+(trial.balanced&&audit.valid?'success':'pending')+'">'+(trial.balanced&&audit.valid?'Ledger checks pass':'Review required')+'</span></div>'+
    '<div class="stat-strip">'+(trial.currency_totals||[]).map(total=>stat('Debits · '+esc(total.currency),financeMoneyCurrencyMinor(total.total_debits_minor,total.currency),'↗')+stat('Credits · '+esc(total.currency),financeMoneyCurrencyMinor(total.total_credits_minor,total.currency),'↙')).join('')+stat('Audit events checked',audit.checked||0,'⌑')+'</div>'+
    '<div class="record-list">'+(trial.rows.length?trial.rows.map(x=>'<div class="record"><div><strong>'+esc(x.code)+' · '+esc(x.name)+'</strong><small>'+esc(x.account_type)+' · '+esc(x.status)+'</small></div><div class="record-actions"><strong>Dr '+financeMoneyCurrencyMinor(x.debit_minor,x.currency)+'</strong><strong>Cr '+financeMoneyCurrencyMinor(x.credit_minor,x.currency)+'</strong></div></div>').join(''):'<div class="empty"><strong>No ledger accounts yet</strong><p>Create accounts and post balanced entries to establish a trial balance.</p></div>')+'</div>'+
    '<p class="help-note">Trial balance: '+(trial.balanced?'debits equal credits.':'debits do not equal credits; investigate before close.')+' Audit chain: '+(audit.valid?'valid.':'invalid; escalate and preserve evidence.')+' '+esc(trial.note||'')+'</p>';
   return;
  }
 }catch(error){root.innerHTML='<div class="empty"><strong>Finance view unavailable</strong><p>'+esc(error.message)+'</p></div>';}
}
async function bindFinanceEntryDetails(){
 document.querySelectorAll('[data-finance-entry]').forEach(button=>button.onclick=async()=>{
  const id=button.dataset.financeEntry,root=$('#finance-entry-detail');if(!root)return;
  root.innerHTML='<p class="help-note">Loading journal entry…</p>';
  try{const entry=await api('/finance/journal-entries/'+encodeURIComponent(id)+'?workspace_id='+encodeURIComponent(state.workspace.id));
   root.innerHTML='<section class="panel mf-finance-subpanel"><div class="panel-head"><div><div class="panel-title">'+esc(entry.description)+'</div><div class="panel-sub">'+esc(entry.id)+' · '+esc(entry.status)+' · '+new Date(entry.effective_at).toLocaleString()+'</div></div></div><div class="record-list">'+entry.lines.map(line=>'<div class="record"><div><strong>'+esc(line.account_code)+' · '+esc(line.account_name)+'</strong><small>'+esc(line.memo||'')+'</small></div><div class="record-actions"><strong>'+(Number(line.debit_minor)?'Dr '+financeMoneyCurrencyMinor(line.debit_minor,line.currency):'Cr '+financeMoneyCurrencyMinor(line.credit_minor,line.currency))+'</strong></div></div>').join('')+'</div></section>';
  }catch(error){root.innerHTML='<p class="help-note">'+esc(error.message)+'</p>';}
 });
}
function financeDashboardShell(){return `<section class="mf-finance-hero"><div><span class="eyebrow">CASH · BILLING · RECONCILIATION</span><h2>Know what moved, what is owed, and what is verified.</h2><p>Keep processor cash, ledger recognition, refunds, payouts and metered AI costs distinct and traceable.</p><div class="mf-finance-hero-meta"><span>01 · Confirm source records</span><span>02 · Reconcile ledger entries</span><span>03 · Review contribution</span></div></div><div class="mf-finance-mark"><span>$</span><small>FINANCIAL<br>COMMAND</small></div></section><div class="mf-finance-tabs" role="tablist" aria-label="Financial Command screens"><button type="button" role="tab" aria-controls="finance-dashboard-root" class="mf-finance-tab active" data-finance-tab="overview" aria-selected="true">Overview</button><button type="button" role="tab" aria-controls="finance-dashboard-root" class="mf-finance-tab" data-finance-tab="accounts" aria-selected="false">Chart of accounts</button><button type="button" role="tab" aria-controls="finance-dashboard-root" class="mf-finance-tab" data-finance-tab="ledger" aria-selected="false">Ledger</button><button type="button" role="tab" aria-controls="finance-dashboard-root" class="mf-finance-tab" data-finance-tab="journal" aria-selected="false">Journal entries</button><button type="button" role="tab" aria-controls="finance-dashboard-root" class="mf-finance-tab" data-finance-tab="reconciliation" aria-selected="false">Reconciliation</button></div><section class="panel mf-finance-panel"><div class="panel-head"><div><div class="panel-title">Financial command</div><div class="panel-sub">Verified billing records, the MiFounders ledger, and metered AI cost. No sample metrics.</div></div><button class="button ghost small" id="finance-refresh">Refresh</button></div><div id="finance-dashboard-root"><p class="help-note">Loading financial records…</p></div></section>`}
async function loadFinanceDashboard(){
 const root=$('#finance-dashboard-root');if(!root||!state.workspace)return;
 const wid=encodeURIComponent(state.workspace.id);
 try{
  const [d,b,cat]=await Promise.all([api('/finance/dashboard?workspace_id='+wid),api('/billing/status'),api('/billing/catalog')]);
  const products=new Map((cat.items||[]).map(x=>[x.product_key,x]));
  const budgetRows=(d.budgets||[]).map(x=>`<div class="record"><div><strong>${esc(x.period_type)} budget · ${esc(x.period_start)}</strong><small>Spent ${financeMoneyMicro(x.spent_micro_usd)} · Reserved ${financeMoneyMicro(x.reserved_micro_usd)}</small></div><div class="record-actions"><strong>${financeMoneyMicro(x.limit_micro_usd)}</strong></div></div>`).join('')||'<p class="help-note">No AI budgets configured.</p>';
  const agentRows=(d.ai_cost_by_agent||[]).map(x=>`<div class="record"><div><strong>${esc(x.agent_id)}</strong><small>${Number(x.requests)||0} settled requests</small></div><div class="record-actions"><strong>${financeMoneyMicro(x.cost_micro_usd)}</strong></div></div>`).join('')||'<p class="help-note">No settled model usage.</p>';
  const ventureRows=(d.venture_profitability||[]).map(x=>`<div class="record"><div><strong>${esc(x.venture_id)}</strong><small>Receipts ${financeMoneyMinor(x.net_cash_receipts_minor)} · AI cost ${financeMoneyMicro(x.ai_cost_micro_usd)}</small></div><div class="record-actions"><strong>${new Intl.NumberFormat(undefined,{style:'currency',currency:'USD',maximumFractionDigits:4}).format(x.cash_contribution_before_tax_and_revenue_recognition_usd||0)}</strong></div></div>`).join('')||'<p class="help-note">No venture-attributed revenue or AI cost yet.</p>';
  const orderRows=(d.orders_by_type_and_status||[]).map(x=>`<div class="record"><div><strong>${esc(x.order_type)} · ${esc(x.status)}</strong><small>${Number(x.count)||0} orders</small></div><div class="record-actions"><strong>${financeMoneyMinor(x.amount_minor)}</strong></div></div>`).join('')||'<p class="help-note">No billing orders yet.</p>';
  const subRows=(d.subscriptions||[]).map(x=>`<div class="record"><div><strong>${esc(x.product_key)}</strong><small>${esc(x.status)}</small></div><div class="record-actions"><strong>${Number(x.count)||0}</strong></div></div>`).join('')||'<p class="help-note">No subscriptions recorded.</p>';
  const sourceOrders=(d.source_orders||[]).slice(0,12).map(x=>`<div class="record"><div><strong>${esc(x.product_key)} · ${esc(x.status)}</strong><small>Order ${esc(x.id)} · ${financeMoneyMinor(x.amount_minor)} · ${esc(x.whop_payment_id||'payment pending')} · Ledger ${esc(x.journal_status||'not linked')}</small></div></div>`).join('')||'<p class="help-note">No billing source records.</p>';
  const sourceRefunds=(d.source_refunds||[]).slice(0,12).map(x=>`<div class="record"><div><strong>Refund · ${esc(x.status)}</strong><small>${esc(x.provider_refund_id)} · ${financeMoneyMinor(x.amount_minor)} · Refund journal ${esc(x.refund_journal_status||'not posted')} · Payment journal ${esc(x.payment_journal_status||'not found')}</small></div></div>`).join('')||'<p class="help-note">No refund records.</p>';
  const sourceAI=(d.source_ai_usage||[]).slice(0,12).map(x=>`<div class="record"><div><strong>${esc(x.provider)}/${esc(x.model_name)} · ${esc(x.status)}</strong><small>${esc(x.request_id)} · ${financeMoneyMicro(x.actual_micro_usd)} · Settlement ${x.settlement_reconciled===1||x.settlement_reconciled===true?'reconciled':x.settlement_reconciled===0||x.settlement_reconciled===false?'not reconciled':'missing'}</small></div></div>`).join('')||'<p class="help-note">No metered AI usage records.</p>';
  const sourceRevenue=(d.source_revenue_events||[]).slice(0,12).map(x=>`<div class="record"><div><strong>${esc(x.source_type)} · ${esc(x.settlement_state)}</strong><small>${esc(x.source_id)} · Gross ${financeMoneyMinor(x.gross_amount_minor)} · Platform ${financeMoneyMinor(x.platform_revenue_minor)} · Ledger ${esc(x.journal_status)}</small></div></div>`).join('')||'<p class="help-note">No recognized monetization events.</p>';
  const sourcePayouts=(d.source_payout_allocations||[]).slice(0,12).map(x=>`<div class="record"><div><strong>Payout ${esc(x.whop_payout_id)} · ${esc(x.reconciliation_status)}</strong><small>Allocated net ${financeMoneyMinor(x.net_amount_minor)} · Bank ${x.bank_amount_minor===null?'not recorded':financeMoneyMinor(x.bank_amount_minor)} · Ledger ${esc(x.journal_status)}</small></div></div>`).join('')||'<p class="help-note">No payout allocations are attributed to this workspace yet.</p>';
  const recon=d.reconciliation_summary||{};
  root.innerHTML=`
   <div class="record-list">
    <div class="record"><div><strong>Gross confirmed receipts</strong><small>${d.paid_orders||0} paid or disputed/refunded orders</small></div><div class="record-actions"><strong>${financeMoneyMinor(d.gross_cash_receipts_minor)}</strong></div></div>
    <div class="record"><div><strong>Refunds</strong><small>Confirmed full refunds</small></div><div class="record-actions"><strong>${financeMoneyMinor(d.refunds_minor)}</strong></div></div>
    <div class="record"><div><strong>Net cash receipts</strong><small>Before processor fees and tax</small></div><div class="record-actions"><strong>${financeMoneyMinor(d.net_cash_receipts_minor)}</strong></div></div>
    <div class="record"><div><strong>AI provider expenses</strong><small>${d.settled_ai_requests||0} settled model requests</small></div><div class="record-actions"><strong>${financeMoneyMicro(d.ai_provider_cost_micro_usd)}</strong></div></div>
    <div class="record"><div><strong>Cash contribution estimate</strong><small>Not GAAP profit; after recorded processor payout fees and AI costs; excludes taxes, infrastructure, other operating costs and deferred revenue recognition</small></div><div class="record-actions"><strong>${new Intl.NumberFormat(undefined,{style:'currency',currency:'USD',maximumFractionDigits:4}).format(d.cash_contribution_before_tax_and_revenue_recognition_usd||0)}</strong></div></div>
    <div class="record"><div><strong>Outstanding AI credits</strong><small>Granted purchased units, not yet netted against usage</small></div><div class="record-actions"><strong>${Number(d.outstanding_ai_credit_units||0).toLocaleString()}</strong></div></div>
   </div>
   <div class="panel-head"><div><div class="panel-title">AI budgets</div><div class="panel-sub">Workspace allowance and reserved spend.</div></div></div><div class="record-list">${budgetRows}</div>
   <div class="panel-head"><div><div class="panel-title">AI cost by agent</div></div></div><div class="record-list">${agentRows}</div>
   <div class="panel-head"><div><div class="panel-title">Venture contribution</div><div class="panel-sub">Net cash receipts less attributed AI cost; not GAAP profit.</div></div></div><div class="record-list">${ventureRows}</div>
   <div class="panel-head"><div><div class="panel-title">Subscriptions</div></div></div><div class="record-list">${subRows}</div>
   <div class="panel-head"><div><div class="panel-title">Billing orders</div></div></div><div class="record-list">${orderRows}</div>
   <div class="panel-head"><div><div class="panel-title">Revenue recognition vs processor cash</div><div class="panel-sub">Separate accounting recognition from confirmed Whop receipts; these figures are not interchangeable.</div></div></div><div class="record-list">
    <div class="record"><div><strong>Recognized monetization — collected</strong><small>Posted gross revenue event amounts</small></div><div class="record-actions"><strong>${financeMoneyMinor(d.recognized_monetization_collected_gross_minor)}</strong></div></div>
    <div class="record"><div><strong>Recognized platform revenue — collected</strong><small>Excludes partner payables and tax liabilities</small></div><div class="record-actions"><strong>${financeMoneyMinor(d.recognized_monetization_collected_platform_minor)}</strong></div></div>
    <div class="record"><div><strong>Recognized monetization — receivable</strong><small>Posted accruals; not processor cash received</small></div><div class="record-actions"><strong>${financeMoneyMinor(d.recognized_monetization_receivable_gross_minor)}</strong></div></div>
    <div class="record"><div><strong>Recognized platform revenue — receivable</strong><small>Accrued platform revenue, not cash</small></div><div class="record-actions"><strong>${financeMoneyMinor(d.recognized_monetization_receivable_platform_minor)}</strong></div></div>
   </div>
   <div class="panel-head"><div><div class="panel-title">Reconciliation overview</div><div class="panel-sub">Counts are based on stored source statuses; payout counts cover only allocations attributed to this workspace.</div></div></div><div class="record-list">
    <div class="record"><div><strong>Orders requiring review</strong></div><div class="record-actions"><strong>${Number(recon.orders)||0}</strong></div></div>
    <div class="record"><div><strong>Refunds not confirmed</strong></div><div class="record-actions"><strong>${Number(recon.refunds)||0}</strong></div></div>
    <div class="record"><div><strong>Attributed payouts not bank-matched</strong></div><div class="record-actions"><strong>${Number(recon.allocated_payouts)||0}</strong></div></div>
    <div class="record"><div><strong>AI usage not reconciled</strong></div><div class="record-actions"><strong>${Number(recon.ai_usage)||0}</strong></div></div>
   </div>
   <div class="panel-head"><div><div class="panel-title">Source-level transactions</div><div class="panel-sub">Latest records linked to their existing ledger or settlement evidence.</div></div></div>
   <div class="panel-head"><div><div class="panel-title">Billing orders</div></div></div><div class="record-list">${sourceOrders}</div>
   <div class="panel-head"><div><div class="panel-title">Refund records</div></div></div><div class="record-list">${sourceRefunds}</div>
   <div class="panel-head"><div><div class="panel-title">AI usage settlements</div></div></div><div class="record-list">${sourceAI}</div>
   <div class="panel-head"><div><div class="panel-title">Recognized revenue sources</div></div></div><div class="record-list">${sourceRevenue}</div>
   <div class="panel-head"><div><div class="panel-title">Payout allocations and bank matching</div></div></div><div class="record-list">${sourcePayouts}</div>
   <div class="field"><label for="finance-venture">Attribute checkout to venture (optional)</label><select id="finance-venture"><option value="">Workspace level</option>${(state.businesses||[]).map(v=>`<option value="${esc(v.id)}">${esc(v.name)}</option>`).join('')}</select></div>
   <div class="panel-head"><div><div class="panel-title">Whop sandbox</div><div class="panel-sub">Environment: ${esc(b.environment)} · ${b.configured?'credentials detected':'credentials not configured'}.</div></div></div>
   <p class="help-note">${b.checkout_enabled?'Sandbox checkout is configured.':'Checkout is unavailable until sandbox credentials, account ID, variant IDs and HTTPS public URL are configured.'} Production checkout remains locked.</p>
   <div class="record-list">
    <div class="record"><div><strong>Founder monthly</strong><small>Whop variant configured by operator</small></div><div class="record-actions"><button class="button ghost small" data-finance-buy="founder_monthly" ${b.checkout_enabled&&products.get('founder_monthly')?.configured?'':'disabled'}>Checkout</button></div></div>
    <div class="record"><div><strong>Professional monthly</strong><small>Whop variant configured by operator</small></div><div class="record-actions"><button class="button ghost small" data-finance-buy="professional_monthly" ${b.checkout_enabled&&products.get('professional_monthly')?.configured?'':'disabled'}>Checkout</button></div></div>
    <div class="record"><div><strong>Business monthly</strong><small>Whop variant configured by operator</small></div><div class="record-actions"><button class="button ghost small" data-finance-buy="business_monthly" ${b.checkout_enabled&&products.get('business_monthly')?.configured?'':'disabled'}>Checkout</button></div></div>
    <div class="record"><div><strong>AI credits package</strong><small>Small package; units and Whop plan must be configured</small></div><div class="record-actions"><button class="button ghost small" data-finance-buy="ai_credits_small" ${b.checkout_enabled&&products.get('ai_credits_small')?.configured&&(products.get('ai_credits_small')?.credit_units||0)>0?'':'disabled'}>Checkout</button></div></div>
   </div>
   <p class="help-note">${esc(d.accounting_note||'')} Full refunds only are automatically posted. Partial refunds and disputes are flagged for finance reconciliation.</p>`;
  $('#finance-refresh')?.addEventListener('click',loadFinanceDashboard);
  bindFinanceTabs();
  if(state.financeTab!=='overview')loadFinanceSubpage(state.financeTab);
  root.querySelectorAll('[data-finance-buy]').forEach(btn=>btn.addEventListener('click',async()=>{
   btn.disabled=true;
   btn.dataset.idempotency=btn.dataset.idempotency||crypto.randomUUID();
   try{const result=await api('/billing/checkout',{method:'POST',headers:{'Idempotency-Key':btn.dataset.idempotency},body:JSON.stringify({workspace_id:state.workspace.id,product_key:btn.dataset.financeBuy,venture_id:$('#finance-venture')?.value||null})});if(result.purchase_url)window.location.assign(result.purchase_url);else toast('Checkout is being prepared. Refresh billing shortly.')}
   catch(e){toast(e.message);btn.disabled=false}
  }));
 }catch(e){root.innerHTML='<p class="help-note">'+esc(e.message)+'</p>'}
}
function render(){nav();const name=nameOf(state.division);$('#crumb-name').textContent=name;if(state.requireVerification&&state.user&&!state.user.email_verified_at){$('#content').innerHTML=`<section class="verify-gate"><span class="eyebrow green">ACCOUNT SETUP</span><h1>Verify your email</h1><p>To protect workspace access, verify <strong>${esc(state.user.email)}</strong> before entering this workspace.</p>${state.emailDeliveryConfigured?'<p>A one-time link expires after 30 minutes. If it does not arrive, check spam or request another.</p><button class="button primary" data-verify-email>Send verification link</button>':'<p class="verify-warning">Email delivery is not configured for this preview. No verification message has been sent. Add SMTP settings and a trusted public URL before requiring verified emails.</p>'}<button class="text-button" data-action="signout-gate">Sign out</button></section>`;bindContent();return}$('#content').innerHTML=state.division==='founder-hq'?welcome():(state.division==='financial-command'?financeDashboardShell():divisionPage());if(state.search)$('#content').insertAdjacentHTML('afterbegin',searchResultsPanel());if(state.user&&!state.user.email_verified_at){$('#content').insertAdjacentHTML('afterbegin',`<div class="email-notice"><span>${state.emailDeliveryConfigured?'Your email is not verified. Confirm it to make account recovery safer.':'Account email is unverified; transactional email is disabled in this preview, so no verification link was sent.'}</span>${state.emailDeliveryConfigured?'<button class="button ghost small" data-verify-email>Send verification link</button>':''}</div>`)}bindContent();if(state.division==='financial-command')loadFinanceDashboard()}
function bindContent(){bindPeopleTeams();document.querySelectorAll('[data-fhq-view]').forEach(b=>b.onclick=()=>{state.fhqView=b.dataset.fhqView;render()});const ventureSelect=$('#fhq-venture-select');if(ventureSelect)ventureSelect.onchange=()=>{state.fhqSelectedBusiness=ventureSelect.value;render()};document.querySelectorAll('[data-action]').forEach(b=>b.onclick=()=>openModal(b.dataset.action));document.querySelectorAll('[data-search-clear]').forEach(b=>b.onclick=()=>{$('#global-search').value='';state.search='';render()});document.querySelectorAll('[data-business-edit]').forEach(b=>b.onclick=()=>openModal('edit-business',b.dataset.businessEdit));document.querySelectorAll('[data-venture-assess]').forEach(b=>b.onclick=()=>openModal('venture-assessment',b.dataset.ventureAssess));document.querySelectorAll('[data-verify-email]').forEach(b=>b.onclick=async()=>{try{const result=await api('/auth/verification/request',{method:'POST',body:JSON.stringify({})});toast(result.message)}catch(e){toast(e.message)}});document.querySelectorAll('[data-signout-gate]').forEach(b=>b.onclick=()=>$('#signout').click());document.querySelectorAll('[data-go]').forEach(b=>b.onclick=()=>{state.division=b.dataset.go;render()});document.querySelectorAll('[data-task-comments]').forEach(b=>b.onclick=async()=>{const id=b.dataset.taskComments;if(state.openTaskComments===id){state.openTaskComments=null;render();return}try{state.taskComments[id]=await api(`/tasks/${encodeURIComponent(id)}/comments`);state.openTaskComments=id;render()}catch(e){toast(e.message)}});document.querySelectorAll('[data-task-comment-form]').forEach(form=>form.onsubmit=async e=>{e.preventDefault();const id=form.dataset.taskCommentForm,body=new FormData(form).get('body');try{await api(`/tasks/${encodeURIComponent(id)}/comments`,{method:'POST',body:JSON.stringify({body})});state.taskComments[id]=await api(`/tasks/${encodeURIComponent(id)}/comments`);await loadPage();toast('Task note added and audited.')}catch(err){toast(err.message)}});document.querySelectorAll('[data-task-toggle]').forEach(b=>b.onclick=async()=>{const status=b.dataset.status==='done'?'todo':'done';try{await api(`/tasks/${b.dataset.taskToggle}`,{method:'PATCH',body:JSON.stringify({status})});await loadPage();toast(status==='done'?'Task marked complete':'Task reopened')}catch(e){toast(e.message)}});document.querySelectorAll('[data-project-status]').forEach(s=>s.onchange=async()=>{try{await api(`/projects/${encodeURIComponent(s.dataset.projectStatus)}`,{method:'PATCH',body:JSON.stringify({status:s.value})});await loadPage();toast('Project status updated and audited.')}catch(e){toast(e.message);await loadPage()}});document.querySelectorAll('[data-sop-submit]').forEach(b=>b.onclick=async()=>{try{await api(`/sops/${encodeURIComponent(b.dataset.sopSubmit)}/submit`,{method:'POST',body:JSON.stringify({})});await loadPage();toast('Procedure submitted for independent review.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-sop-archive]').forEach(b=>b.onclick=async()=>{if(!confirm('Archive this procedure? It will remain in history.'))return;try{await api(`/sops/${encodeURIComponent(b.dataset.sopArchive)}/archive`,{method:'POST',body:JSON.stringify({})});await loadPage();toast('Procedure archived.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-sop-new-version]').forEach(b=>b.onclick=()=>openModal('new-sop-version',b.dataset.sopNewVersion));document.querySelectorAll('[data-session-rotate]').forEach(b=>b.onclick=async()=>{try{const result=await api('/auth/sessions/rotate',{method:'POST',body:JSON.stringify({})});state.csrf=result.csrf_token;toast('Current browser session rotated.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-session-revoke]').forEach(b=>b.onclick=async()=>{if(!confirm('Sign out all your other active sessions?'))return;try{const result=await api('/auth/sessions/revoke-others',{method:'POST',body:JSON.stringify({})});toast(`${result.revoked_count} other session(s) revoked.`)}catch(e){toast(e.message)}});document.querySelectorAll('[data-export-workspace]').forEach(b=>b.onclick=async()=>{try{const data=await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/export`);const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download=`mifounders-workspace-${state.workspace.id}.json`;link.click();URL.revokeObjectURL(url);toast('Workspace data export downloaded. Store it securely.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-opportunity-stage]').forEach(s=>s.onchange=async()=>{try{await api(`/opportunities/${encodeURIComponent(s.dataset.opportunityStage)}`,{method:'PATCH',body:JSON.stringify({stage:s.value})});await loadPage();toast('Opportunity stage updated and audited.')}catch(e){toast(e.message);await loadPage()}});document.querySelectorAll('[data-contact-delete]').forEach(b=>b.onclick=async()=>{if(!confirm('Delete this contact? Linked opportunity records will be kept without the contact.'))return;try{const result=await api(`/contacts/${encodeURIComponent(b.dataset.contactDelete)}`,{method:'DELETE'});await loadPage();toast(`Contact deleted. ${result.opportunities_unlinked} opportunity record(s) kept without a contact.`)}catch(e){toast(e.message)}});document.querySelectorAll('[data-opportunity-delete]').forEach(b=>b.onclick=async()=>{if(!confirm('Delete this opportunity record? This cannot be undone.'))return;try{await api(`/opportunities/${encodeURIComponent(b.dataset.opportunityDelete)}`,{method:'DELETE'});await loadPage();toast('Opportunity deleted.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-review]').forEach(b=>b.onclick=async()=>{try{await api(`/approvals/${b.dataset.review}`,{method:'PATCH',body:JSON.stringify({status:b.dataset.decision})});await loadPage();toast('Review decision recorded. No external action was performed.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-member-role]').forEach(select=>select.onchange=async()=>{try{await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/members/${encodeURIComponent(select.dataset.memberRole)}`,{method:'PATCH',body:JSON.stringify({role:select.value})});await loadPage();toast('Member role updated and audited.')}catch(e){toast(e.message);await loadPage()}});document.querySelectorAll('[data-member-remove]').forEach(button=>button.onclick=async()=>{const member=state.members.find(m=>m.id===button.dataset.memberRemove);if(!member||!confirm(`Remove ${member.name} from this organization?`))return;try{await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/members/${encodeURIComponent(member.id)}`,{method:'DELETE'});await loadPage();toast('Member access removed and audited.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-transfer-ownership]').forEach(b=>b.onclick=async()=>{const select=$('#new-org-owner');if(!select||!select.value)return;if(!confirm('Transfer organization ownership? You will become an administrator.'))return;try{await api(`/organizations/${encodeURIComponent(state.workspace.organization_id)}/transfer-ownership`,{method:'POST',body:JSON.stringify({new_owner_id:select.value})});await 

loadPage();toast('Ownership transferred and audited.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-leave-organization]').forEach(b=>b.onclick=async()=>{if(b.disabled)return;if(!confirm('Leave this organization? Your access will be removed; shared records will remain.'))return;try{await api(`/organizations/${encodeURIComponent(state.workspace.organization_id)}/membership/me`,{method:'DELETE'});await boot();toast('Organization membership ended.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-agent-status]').forEach(b=>b.onclick=async()=>{const status=b.dataset.nextStatus;if(status==='retired'&&!confirm('Retire this registry instance? This cannot be undone.'))return;try{await api(`/agents/${encodeURIComponent(b.dataset.agentStatus)}`,{method:'PATCH',body:JSON.stringify({status})});await loadPage();toast(`Registry instance ${status}. No execution occurred.`)}catch(e){toast(e.message)}});document.querySelectorAll('[data-spec-create]').forEach(b=>b.onclick=()=>{state.agentSpecEditor={specId:null,version:null,data:{}};render()});document.querySelectorAll('[data-spec-cancel]').forEach(b=>b.onclick=()=>{state.agentSpecEditor=null;render()});document.querySelectorAll('[data-spec-edit]').forEach(b=>b.onclick=()=>{const spec=state.customSpecs.find(x=>x.id===b.dataset.specEdit);if(!spec)return;state.agentSpecEditor={specId:spec.id,version:spec.current_version,data:spec};render()});const specForm=$('#agent-spec-form');if(specForm)specForm.onsubmit=async e=>{e.preventDefault();const f=new FormData(specForm),csv=n=>String(f.get(n)||'').split(',').map(x=>x.trim()).filter(Boolean);const body={name:f.get('name'),role_definition:f.get('role_definition'),mission:f.get('mission'),instructions:String(f.get('instructions')||'').split('\n').map(x=>x.trim()).filter(Boolean),model_selection:f.get('model_selection')||null,requested_capabilities:csv('requested_capabilities'),allowed_data_scopes:csv('allowed_data_scopes'),proposed_actions:csv('proposed_actions'),human_approval_actions:csv('human_approval_actions')};try{if(state.agentSpecEditor.specId)await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/agent-specifications/${encodeURIComponent(state.agentSpecEditor.specId)}/versions/${state.agentSpecEditor.version}`,{method:'PATCH',body:JSON.stringify(body)});else await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/agent-specifications`,{method:'POST',body:JSON.stringify(body)});state.agentSpecEditor=null;await loadPage();toast('Draft saved. It is not published and grants no runtime permissions.')}catch(err){toast(err.message)}};document.querySelectorAll('[data-spec-submit]').forEach(b=>b.onclick=async()=>{try{await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/agent-specifications/${encodeURIComponent(b.dataset.specSubmit)}/versions/${b.dataset.version}/submit`,{method:'POST'});await loadPage();toast('Submitted for a separate member review.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-spec-review]').forEach(b=>b.onclick=async()=>{const notes=prompt('Add review notes (required):');if(notes===null)return;try{await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/agent-specifications/${encodeURIComponent(b.dataset.specId)}/versions/${b.dataset.version}/review`,{method:'POST',body:JSON.stringify({decision:b.dataset.specReview,notes})});await loadPage();toast(b.dataset.specReview==='approve'?'Review recorded; an owner/admin may publish.':'Changes requested and recorded.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-spec-publish]').forEach(b=>b.onclick=async()=>{try{await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/agent-specifications/${encodeURIComponent(b.dataset.specPublish)}/versions/${b.dataset.version}/publish`,{method:'POST'});await loadPage();toast('Version published to the registry; execution remains disabled.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-spec-deprecate]').forEach(b=>b.onclick=async()=>{if(!confirm('Deprecate this published specification? Any linked active registry instances will be paused.'))return;try{await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/agent-specifications/${encodeURIComponent(b.dataset.specDeprecate)}/versions/${b.dataset.version}/deprecate`,{method:'POST'});await loadPage();toast('Specification deprecated; linked instances paused.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-spec-history]').forEach(b=>b.onclick=async()=>{if(state.versionHistoryId===b.dataset.specHistory){state.versionHistoryId=null;state.versionHistory=[];render();return}try{state.versionHistory=await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/agent-specifications/${encodeURIComponent(b.dataset.specHistory)}/versions`);state.versionHistoryId=b.dataset.specHistory;render()}catch(e){toast(e.message)}});document.querySelectorAll('[data-spec-rollback]').forEach(b=>b.onclick=async()=>{if(!confirm(`Create a new draft copied from version ${b.dataset.version}?`))return;try{await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/agent-specifications/${encodeURIComponent(b.dataset.specRollback)}/rollback`,{method:'POST',body:JSON.stringify({version:Number(b.dataset.version)})});state.versionHistoryId=null;await loadPage();toast('Rollback copied into a new draft; review and publish are still required.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-agent-create-from-spec]').forEach(b=>b.onclick=async()=>{try{await api('/agents',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,spec_version_id:b.dataset.agentCreateFromSpec})});await loadPage();toast('Registry instance added. It is paused/active as a record only; no agent executes.')}catch(e){toast(e.message)}});const inviteForm=$('#invite-form');if(inviteForm)inviteForm.onsubmit=async e=>{e.preventDefault();const f=new FormData(inviteForm);try{const result=await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/invitations`,{method:'POST',body:JSON.stringify({email:f.get('email'),role:f.get('role')})});await loadPage();toast(result.notification_queued?'Invitation created; email notice queued.':'Invitation created; email delivery is not configured.')}catch(err){toast(err.message)}};document.querySelectorAll('[data-invite-revoke]').forEach(b=>b.onclick=async()=>{if(!confirm('Revoke this pending invitation?'))return;try{await api(`/workspaces/${encodeURIComponent(state.workspace.id)}/invitations/${encodeURIComponent(b.dataset.inviteRevoke)}`,{method:'DELETE'});await loadPage();toast('Invitation revoked and audited.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-invite-accept]').forEach(b=>b.onclick=async()=>{try{const result=await api(`/invitations/${encodeURIComponent(b.dataset.inviteAccept)}/accept`,{method:'POST',body:JSON.stringify({})});const me=await api('/auth/me');state.workspaces=me.workspaces;state.workspace=state.workspaces.find(w=>w.id===result.workspace_id)||state.workspace;fillWorkspaces();await loadPage();toast('Invitation accepted; workspace access added.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-invite-decline]').forEach(b=>b.onclick=async()=>{try{await api(`/invitations/${encodeURIComponent(b.dataset.inviteDecline)}/decline`,{method:'POST',body:JSON.stringify({})});await loadPage();toast('Invitation declined.')}catch(e){toast(e.message)}});document.querySelectorAll('[data-workflow-cancel]').forEach(b=>b.onclick=async()=>{if(!confirm('Cancel this unstarted plan record? Saved tasks will remain.'))return;try{await api(`/workflows/${encodeURIComponent(b.dataset.workflowCancel)}/cancel`,{method:'POST',body:JSON.stringify({})});await loadPage();toast('Workflow plan cancelled; saved tasks remain unchanged.')}catch(e){toast(e.message)}});const discard=$('[data-plan-discard]');if(discard)discard.onclick=async()=>{try{await api(`/command/${encodeURIComponent(state.planningPreview.id)}/discard`,{method:'POST'});state.planningPreview=null;state.planningObjective='';render();toast('Preview discarded without saving tasks.')}catch(e){toast(e.message)}};document.querySelectorAll('[data-plan-commit]').forEach(b=>b.onclick=async()=>{if(!confirm('Save the five suggested tasks to this workspace? This will not execute anything.'))return;try{const result=await api(`/command/${encodeURIComponent(b.dataset.planCommit)}/commit`,{method:'POST',body:JSON.stringify({confirm:true})});state.planningPreview=null;state.planningObjective='';await loadPage();toast(result.idempotent_replay?'Plan was already committed; no duplicate tasks were created.':'Tasks saved to workspace; no workflow or external action ran.')}catch(e){toast(e.message)}});const cf=$('#command-form');if(cf){const objectiveField=cf.querySelector('textarea[name=objective]');if(objectiveField)objectiveField.addEventListener('input',()=>{state.planningRequestKey=null});cf.onsubmit=async e=>{e.preventDefault();const formData=new FormData(cf),objective=formData.get('objective'),useAI=formData.get('use_ai')==='on';state.planningObjective=objective;const submit=cf.querySelector('button[type=submit]');if(submit)submit.disabled=true;const headers={};if(useAI){state.planningRequestKey=state.planningRequestKey||crypto.randomUUID();headers['Idempotency-Key']=state.planningRequestKey}try{state.planningPreview=await api('/command',{method:'POST',headers,body:JSON.stringify({workspace_id:state.workspace.id,objective,use_ai:useAI,data_consent:useAI})});state.planningRequestKey=null;render();toast(useAI?'AI draft preview ready; objective-only input was sent. Nothing was saved.':'Preview ready. Nothing has been saved.')}catch(err){if(submit)submit.disabled=false;toast(err.message)}}}}
function field(label,name,type='text',placeholder='',required=true,extra=''){return `<div class="field"><label for="mf-${name}">${label}</label><input id="mf-${name}" name="${name}" type="${type}" placeholder="${esc(placeholder)}" ${required?'required':''} ${extra}></div>`}
function openModal(kind,recordId=null){let title='',kicker='WORKSPACE',fields='',submit='Save',handler=null;const canEdit=state.workspace?.role==='owner'||state.workspace?.role==='admin';if(!canEdit){toast('Workspace owner/admin role is required for changes.');return}
if(kind==='new-task'){title='Create a task';fields=field('Task title','title','text','What needs to happen?')+`<div class="field"><label for="mf-description">Details</label><textarea id="mf-description" name="description" placeholder="Add context, constraints, or an expected outcome"></textarea></div><div class="field"><label for="mf-division">Division</label><select id="mf-division" name="division_id">${divisions.map(d=>`<option value="${d[0]}" ${d[0]===state.division?'selected':''}>${esc(d[1])}</option>`).join('')}</select></div><div class="field"><label for="mf-priority">Priority</label><select id="mf-priority" name="priority"><option value="normal">Normal</option><option value="high">High</option><option value="low">Low</option></select></div><div class="field"><label for="mf-due_date">Due date (optional)</label><input id="mf-due_date" name="due_date" type="date"></div><div class="field"><label for="mf-assigned_to">Assign to (optional)</label><select id="mf-assigned_to" name="assigned_to"><option value="">Unassigned</option>${state.members.map(m=>`<option value="${esc(m.id)}">${esc(m.name)}</option>`).join('')}</select></div>`;handler=async f=>api('/tasks',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,title:f.get('title'),description:f.get('description'),division_id:f.get('division_id'),priority:f.get('priority'),due_date:f.get('due_date')||null,assigned_to:f.get('assigned_to')||null})})}
if(kind==='new-business'){title='Add a business';fields=field('Business name','name','text','Name or working title')+`<div class="field"><label for="mf-stage">Stage</label><select id="mf-stage" name="stage"><option value="idea">Idea</option><option value="validating">Validating</option><option value="building">Building</option><option value="launched">Launched</option><option value="paused">Paused</option></select></div><div class="field"><label for="mf-description">Description</label><textarea id="mf-description" name="description" maxlength="2000" placeholder="What does this venture do?"></textarea></div><div class="field"><label for="mf-objective">Current objective</label><textarea id="mf-objective" name="objective" maxlength="2000" placeholder="What outcome are you working toward?"></textarea></div><div class="field"><label for="mf-target_date">Target date (optional)</label><input id="mf-target_date" name="target_date" type="date"></div>`;handler=async f=>api('/businesses',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,name:f.get('name'),stage:f.get('stage'),description:f.get('description'),objective:f.get('objective'),target_date:f.get('target_date')||null})})}
if(kind==='venture-assessment'){const a=state.ventureAssessments.find(x=>x.business_id===recordId)||{};const b=state.businesses.find(x=>x.id===recordId);if(!b){toast('Venture not found in this workspace.');return}title='Opportunity validation';kicker='VENTURE STUDIO';const fieldsMap=[['Customer problem','customer_problem',3000],['Target customer','target_customer',2000],['Proposed solution','proposed_solution',3000],['Value proposition','value_proposition',2000],['Alternatives and competitors','alternatives',2000],['Evidence collected so far','evidence_summary',4000],['Assumptions to test','assumptions',3000],['Risks and unknowns','risks',3000],['Next validation experiment','experiment',3000],['Success metric','success_metric',1000]];fields=`<p class="help-note">For ${esc(b.name)}. Separate observed evidence from assumptions; do not enter sensitive personal data.</p>${fieldsMap.map(([label,name,max])=>`<div class="field"><label for="mf-${name}">${label}</label><textarea id="mf-${name}" name="${name}" maxlength="${max}">${esc(a[name]||'')}</textarea></div>`).join('')}<div class="field"><label for="mf-decision">Current decision</label><select id="mf-decision" name="decision">${['explore','validate','build','hold','stop'].map(s=>`<option value="${s}" ${(a.decision||'explore')===s?'selected':''}>${s}</option>`).join('')}</select></div><p class="help-note">Decision is a planning label only. Saving does not approve spending, launch a venture, or execute an experiment.</p>`;handler=async f=>{const payload={};for(const [,name] of fieldsMap)payload[name]=f.get(name);payload.decision=f.get('decision');return api(`/businesses/${encodeURIComponent(recordId)}/venture-assessment`,{method:'PUT',body:JSON.stringify(payload)})}}
if(kind==='edit-business'){const b=state.businesses.find(x=>x.id===recordId);if(!b){toast('Business not found in this workspace.');return}title='Edit business profile';kicker='BUSINESS BUILDER';fields=`${field('Business name','name','text','Name',true,`value="${esc(b.name)}"`)}<div class="field"><label for="mf-stage">Stage</label><select id="mf-stage" name="stage">${['idea','validating','building','launched','paused'].map(s=>`<option value="${s}" ${s===b.stage?'selected':''}>${s}</option>`).join('')}</select></div><div class="field"><label for="mf-description">Description</label><textarea id="mf-description" name="description" maxlength="2000">${esc(b.description||'')}</textarea></div><div class="field"><label for="mf-objective">Current objective</label><textarea id="mf-objective" name="objective" maxlength="2000">${esc(b.objective||'')}</textarea></div><div class="field"><label for="mf-target_date">Target date (optional)</label><input id="mf-target_date" name="target_date" type="date" value="${esc(b.target_date||'')}"></div>`;handler=async f=>api(`/businesses/${encodeURIComponent(recordId)}`,{method:'PATCH',body:JSON.stringify({name:f.get('name'),stage:f.get('stage'),description:f.get('description'),objective:f.get('objective'),target_date:f.get('target_date')||null})})}
if(kind==='new-project'){title='Create a project';kicker='OPERATIONS';fields=field('Project name','name','text','Outcome or initiative')+`<div class="field"><label for="mf-description">Description</label><textarea id="mf-description" name="description" maxlength="3000"></textarea></div><div class="field"><label for="mf-owner_user_id">Owner (optional)</label><select id="mf-owner_user_id" name="owner_user_id"><option value="">Unassigned</option>${state.members.map(m=>`<option value="${esc(m.id)}">${esc(m.name)}</option>`).join('')}</select></div><div class="field"><label for="mf-due_date">Due date (optional)</label><input id="mf-due_date" name="due_date" type="date"></div>`;handler=async f=>api('/projects',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,name:f.get('name'),description:f.get('description'),owner_user_id:f.get('owner_user_id')||null,due_date:f.get('due_date')||null})})}
if(kind==='new-sop'){title='Create a procedure';kicker='OPERATIONS';fields=field('Procedure title','title','text','e.g. Customer inquiry intake')+`<div class="field"><label for="mf-content">Procedure content</label><textarea id="mf-content" name="content" minlength="10" maxlength="12000" required placeholder="Describe the steps and handoffs. This is reference text; it will not trigger automation."></textarea></div>`;handler=async f=>api('/sops',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,title:f.get('title'),content:f.get('content')})})}
if(kind==='new-sop-version'){const sop=state.sops.find(x=>x.id===recordId);if(!sop){toast('Procedure not found in this workspace.');return}title='Create SOP revision';kicker='OPERATIONS';fields=field('Procedure title','title','text','Title',true,`value="${esc(sop.title)}"`)+`<div class="field"><label for="mf-content">Procedure content</label><textarea id="mf-content" name="content" minlength="10" maxlength="12000" required>${esc(sop.content)}</textarea></div><p class="help-note">This creates a new draft version; previously published revisions remain in history.</p>`;handler=async f=>api(`/sops/${encodeURIComponent(recordId)}/versions`,{method:'POST',body:JSON.stringify({title:f.get('title'),content:f.get('content')})})}
if(kind==='new-contact'){title='Add a contact';kicker='SALES & GROWTH';fields=field('Name','name','text','Person or organization contact')+field('Email (optional)','email','email','name@example.com',false)+field('Company','company','text','Company or venture',false)+field('Role/title','role_title','text','Role or title',false)+`<div class="field"><label for="mf-relationship">Relationship</label><select id="mf-relationship" name="relationship"><option value="lead">Lead</option><option value="customer">Customer</option><option value="partner">Partner</option><option value="other">Other</option></select></div><div class="field"><label for="mf-notes">Notes</label><textarea id="mf-notes" name="notes" maxlength="3000" placeholder="Relevant context only; avoid sensitive personal data"></textarea></div>`;handler=async f=>api('/contacts',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,name:f.get('name'),email:f.get('email'),company:f.get('company'),role_title:f.get('role_title'),relationship:f.get('relationship'),notes:f.get('notes')})})}
if(kind==='new-opportunity'){title='Add an opportunity';kicker='SALES & GROWTH';fields=field('Opportunity name','name','text','What potential work is being discussed?')+`<div class="field"><label for="mf-contact">Linked contact (optional)</label><select id="mf-contact" name="contact_id"><option value="">No linked contact</option>${state.contacts.map(c=>`<option value="${esc(c.id)}">${esc(c.name)}</option>`).join('')}</select></div><div class="field"><label for="mf-opp-stage">Stage</label><select id="mf-opp-stage" name="stage"><option value="qualification">Qualification</option><option value="proposal">Proposal</option><option value="negotiation">Negotiation</option><option value="won">Won</option><option value="lost">Lost</option></select></div><div class="field"><label for="mf-opportunity-owner">Owner</label><select id="mf-opportunity-owner" name="owner_user_id"><option value="">Unassigned</option>${state.members.map(m=>`<option value="${esc(m.id)}">${esc(m.name)}</option>`).join('')}</select></div>${field('Optional estimated value','value','number','Leave blank if unknown',false,'min="0" step="0.01"')}<div class="field"><label for="mf-close-date">Expected close date</label><input id="mf-close-date" name="expected_close_date" type="date"></div><div class="field"><label for="mf-follow-up-date">Next follow-up date</label><input id="mf-follow-up-date" name="follow_up_date" type="date"></div><div class="field"><label for="mf-next-step">Next step</label><textarea id="mf-next-step" name="next_step" maxlength="1000" placeholder="What should happen next?"></textarea></div><div class="field"><label for="mf-opp-notes">Notes</label><textarea id="mf-opp-notes" name="notes" maxlength="3000"></textarea></div><p class="help-note">Estimated values are manually entered, not revenue, accounting, or a forecast. Follow-up dates are reminders for your team only.</p>`;handler=async f=>{const raw=f.get('value');return api('/opportunities',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,name:f.get('name'),contact_id:f.get('contact_id')||null,stage:f.get('stage'),estimated_value_cents:raw?Math.round(Number(raw)*100):null,currency:'USD',expected_close_date:f.get('expected_close_date')||null,owner_user_id:f.get('owner_user_id')||null,next_step:f.get('next_step')||'',follow_up_date:f.get('follow_up_date')||null,notes:f.get('notes')})})}}
if(kind==='new-agent'){title='Add an AI role';kicker='AI WORKFORCE';fields=`<div class="field"><label for="mf-spec">Founding specification</label><select id="mf-spec" name="spec_id" required>${state.specs.map(s=>`<option value="${s.id}">${esc(s.name)}</option>`).join('')}</select></div>${field('Display name (optional)','name','text','Uses the specification name if blank',false)}<p class="help-note">This creates a configurable role record only. It does not connect a model, enable tools, or start an agent.</p>`;handler=async f=>api('/agents',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,spec_id:f.get('spec_id'),name:f.get('name')||null})})}
if(kind==='new-approval'){title='Request human review';kicker='GOVERNANCE';fields=field('Action category','action','text','e.g. Campaign publication')+`<div class="field"><label for="mf-summary">What needs review?</label><textarea id="mf-summary" name="summary" required placeholder="Explain the proposed action, scope, and relevant context"></textarea></div>`;handler=async f=>api('/approvals',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,action:f.get('action'),summary:f.get('summary')})})}
if(kind==='audit'){title='Recent audit events';kicker='GOVERNANCE';fields='<div id="audit-results" class="record-list">Loading…</div>';handler=null}
$('#modal-title').textContent=title;$('#modal-kicker').textContent=kicker;$('#modal-fields').innerHTML=fields;$('#modal-submit').textContent=kind==='audit'?'Close':'Save';$('#modal-submit').value=kind==='audit'?'cancel':'default';const form=$('#modal-form');form.onsubmit=async e=>{e.preventDefault();if(kind==='audit'){document.querySelector('#modal').close();return}try{await handler(new FormData(form));document.querySelector('#modal').close();await loadPage();toast('Saved to this workspace.')}catch(err){toast(err.message)}};document.querySelector('#modal').showModal();if(kind==='audit'){api(`/audit?workspace_id=${encodeURIComponent(state.workspace.id)}`).then(items=>{$('#audit-results').innerHTML=items.length?items.map(x=>`<div class="audit-item"><strong>${esc(x.event_type)}</strong><small>${new Date(x.created_at).toLocaleString()} · ${esc(x.details)}</small></div>`).join(''):'No audit events recorded yet.'}).catch(e=>$('#audit-results').textContent=e.message)}}
document.querySelectorAll('[data-modal-close]').forEach(button=>button.addEventListener('click',()=>$('#modal').close()));
$('#global-search').oninput=e=>{state.search=e.target.value.trim();render()};$('#top-approvals').onclick=()=>{state.division='legal-governance';render()};$('#menu-toggle').onclick=()=>{$('#sidebar').classList.add('open');$('#scrim').classList.add('show')};$('#sidebar-close').onclick=()=>{$('#sidebar').classList.remove('open');$('#scrim').classList.remove('show')};$('#scrim').onclick=()=>{$('#sidebar').classList.remove('open');$('#scrim').classList.remove('show')};$('#signout').onclick=async()=>{try{await api('/auth/logout',{method:'POST'})}catch{}state.csrf=null;state.user=null;showAuth()};

state.milestoneBusiness=null;
state.historyProject=null;
state.historySop=null;

function canManageWorkspace(){return state.workspace?.role==='owner'||state.workspace?.role==='admin'}

function taskFilterBar(){
 const members=state.members||[], filter=state.taskFilter;
 return `<section class="panel" id="task-filter-bar"><div class="panel-head"><div><div class="panel-title">Filter tasks</div><div class="panel-sub">Filters apply to this division's task list only</div></div><button class="button ghost small" data-filter-reset>Reset</button></div>
 <div class="field"><label for="filter-status">Status</label><select id="filter-status">${['','todo','doing','blocked','done','cancelled'].map(s=>`<option value="${s}" ${filter.status===s?'selected':''}>${s||'Any status'}</option>`).join('')}</select></div>
 <div class="field"><label for="filter-assignee">Assignee</label><select id="filter-assignee"><option value="">Anyone</option>${members.map(m=>`<option value="${esc(m.id)}" ${filter.assignee===m.id?'selected':''}>${esc(m.name)}</option>`).join('')}</select></div>
 <div class="field"><label for="filter-priority">Priority</label><select id="filter-priority">${['','low','normal','high'].map(p=>`<option value="${p}" ${filter.priority===p?'selected':''}>${p||'Any priority'}</option>`).join('')}</select></div>
 <div class="field"><label for="filter-due-before">Due on or before</label><input id="filter-due-before" type="date" value="${esc(filter.dueBefore)}"></div></section>`;
}

function onboardingPanel(){
 const counts=[[(state.businesses||[]).length,'Add your first business','business-builder'],[(state.tasks||[]).length,'Create a task','operations-center'],[(state.contacts||[]).length,'Record a contact','sales-growth'],[(state.projects||[]).length,'Start a project','operations-center']];
 const done=counts.filter(c=>c[0]>0).length;
 if(done===4)return '';
 return `<section class="panel" id="onboarding-panel"><div class="panel-head"><div><div class="panel-title">Getting started · ${done}/4</div><div class="panel-sub">Every step uses records you enter. Nothing is pre-filled.</div></div></div><div class="record-list">${counts.map(c=>`<div class="record"><div><strong>${esc(c[1])}</strong><small>${c[0]>0?esc(c[0])+' recorded':'Not started yet'}</small></div><div class="record-actions"><button class="button ghost small" data-go="${esc(c[2])}">Open ${esc(nameOf(c[2]))}</button></div></div>`).join('')}</div></section>`;
}

function decorateDivision(){
 if(!state.workspace||$('#app').style.visibility==='hidden')return;
 const content=$('#content'); if(!content)return;
 const showsTasks=content.querySelector('.task-list,.empty');
 if(showsTasks&&!$('#task-filter-bar')){content.insertAdjacentHTML('afterbegin',taskFilterBar());}
 const statusSelect=$('#filter-status'); if(statusSelect){statusSelect.onchange=()=>{state.taskFilter.status=statusSelect.value;render()}}
 const assigneeSelect=$('#filter-assignee'); if(assigneeSelect){assigneeSelect.onchange=()=>{state.taskFilter.assignee=assigneeSelect.value;render()}}
 const prioritySelect=$('#filter-priority'); if(prioritySelect){prioritySelect.onchange=()=>{state.taskFilter.priority=prioritySelect.value;render()}}
 const dueBefore=$('#filter-due-before'); if(dueBefore){dueBefore.onchange=()=>{state.taskFilter.dueBefore=dueBefore.value;render()}}
 document.querySelectorAll('#task-filter-bar [data-filter-reset],.empty [data-filter-reset]').forEach(b=>b.onclick=()=>{state.taskFilter={status:'',assignee:'',priority:'',dueBefore:''};render()});
 const capabilityNotes={'marketing-studio':'Campaign briefs and internal review are available. External publishing, audience sync, and channel integrations remain disabled.','people-teams':'No HR, payroll or onboarding records exist. Organization roles and invitations live in Legal & Governance.','venture-studio':'Structured opportunity briefs are available. Evidence is entered by your team; no external market-research feeds or verified market data are connected.'};
 if(capabilityNotes[state.division]&&!$('#capability-note')){content.insertAdjacentHTML('afterbegin',`<section class="panel" id="capability-note"><div class="panel-title">What this division does today</div><p class="help-note">${esc(capabilityNotes[state.division])}</p></section>`)}
 if(state.division==='founder-hq'){const panel=onboardingPanel();if(panel&&!$('#onboarding-panel')){content.insertAdjacentHTML('afterbegin',panel);document.querySelectorAll('#onboarding-panel [data-go]').forEach(b=>b.onclick=()=>{state.division=b.dataset.go;render()})}}
 if(state.division==='business-builder'&&!$('#milestones-panel')){content.insertAdjacentHTML('beforeend','<section class="panel" id="milestones-panel"><div class="panel-head"><div><div class="panel-title">Milestones</div><div class="panel-sub">Dated checkpoints for a business record</div></div></div><div id="milestone-body">Loading…</div></section>');loadMilestones()}
 if(state.division==='business-builder'&&!$('#blueprint-panel')){content.insertAdjacentHTML('beforeend','<section class="panel" id="blueprint-panel"><div class="panel-head"><div><div class="panel-title">Business operating blueprint</div><div class="panel-sub">Define how this business creates, delivers, and captures value.</div></div></div><div id="blueprint-body">Loading…</div></section>');loadBusinessBlueprint()}
 if(state.division==='operations-center'&&!$('#history-panel')){content.insertAdjacentHTML('beforeend','<section class="panel" id="history-panel"><div class="panel-head"><div><div class="panel-title">Project and procedure history</div><div class="panel-sub">Status transitions and archived procedure versions</div></div></div><div id="history-body">Loading…</div></section>');loadHistory()}
}

async function loadBusinessBlueprint(){
 const body=$('#blueprint-body');if(!body)return;
 const businesses=state.businesses||[];
 if(!businesses.length){body.innerHTML='<p class="muted">Add a business first. Each blueprint belongs to an existing business record.</p>';return}
 const current=businesses.some(b=>b.id===state.blueprintBusiness)?state.blueprintBusiness:businesses[0].id;
 state.blueprintBusiness=current;
 try{
  const a=await api(`/businesses/${encodeURIComponent(current)}/blueprint`);
  state.businessBlueprint=a;
  const fields=[['Customer segments','customer_segments','Who is the business serving?'],['Channels','channels','How will customers discover, evaluate, and access the offer?'],['Revenue model','revenue_model','How does the business earn revenue?'],['Cost drivers','cost_drivers','What are the major operating costs?'],['Key activities','key_activities','What must the business do consistently?'],['Key resources','key_resources','What people, assets, tools, or capabilities are required?'],['Delivery model','delivery_model','How is the product or service delivered?'],['Dependencies and constraints','dependencies','What permits, suppliers, systems, or external dependencies matter?'],['Operating objectives','operating_objectives','What measurable operating outcomes should be achieved?']];
  const manage=canManageWorkspace();
  body.innerHTML=`<div class="field"><label for="blueprint-business">Business</label><select id="blueprint-business">${businesses.map(b=>`<option value="${esc(b.id)}" ${b.id===current?'selected':''}>${esc(b.name)}</option>`).join('')}</select></div>${fields.map(([label,key,hint])=>`<div class="field"><label for="bp-${key}">${label}</label><textarea id="bp-${key}" maxlength="3000" placeholder="${hint}" ${manage?'':'disabled'}>${esc(a[key]||'')}</textarea></div>`).join('')}${manage?'<button class="button primary small" id="blueprint-save">Save operating blueprint</button>':'<p class="help-note">Owner or admin access is required to edit this blueprint.</p>'}<p class="help-note">Planning record only. This does not certify compliance, forecast financial performance, or authorize spending.</p>`;
  const select=$('#blueprint-business');if(select)select.onchange=()=>{state.blueprintBusiness=select.value;loadBusinessBlueprint()};
  const save=$('#blueprint-save');if(save)save.onclick=async()=>{
   const payload={};for(const [,key] of fields)payload[key]=$('#bp-'+key).value;
   try{await api(`/businesses/${encodeURIComponent(current)}/blueprint`,{method:'PUT',body:JSON.stringify(payload)});toast('Operating blueprint saved and audited.');loadBusinessBlueprint()}
   catch(e){toast(e.message)}
  };
 }catch(e){body.innerHTML=`<p class="form-error">${esc(e.message)}</p>`}
}

async function loadMilestones(){
 const body=$('#milestone-body'); if(!body)return;
 const businesses=state.businesses||[];
 if(!businesses.length){body.innerHTML='<p class="muted">Add a business first. Milestones belong to one business record.</p>';return}
 const current=businesses.some(b=>b.id===state.milestoneBusiness)?state.milestoneBusiness:businesses[0].id;
 state.milestoneBusiness=current;
 const manage=canManageWorkspace();
 try{
  const items=await api(`/businesses/${encodeURIComponent(current)}/milestones`);
  body.innerHTML=`<div class="field"><label for="milestone-business">Business</label><select id="milestone-business">${businesses.map(b=>`<option value="${esc(b.id)}" ${b.id===current?'selected':''}>${esc(b.name)}</option>`).join('')}</select></div>
  <div class="record-list">${items.length?items.map(m=>`<div class="record"><div><strong>${esc(m.title)}</strong><small>${esc(m.status)}${m.due_date?' · due '+esc(m.due_date):''}${m.owner_name?' · '+esc(m.owner_name):''}<br>${esc(m.notes||'No notes')}</small></div><div class="record-actions">${manage?`<select class="mini-select" data-milestone-status="${esc(m.id)}" aria-label="Status for ${esc(m.title)}">${['planned','active','done','cancelled'].map(s=>`<option value="${s}" ${m.status===s?'selected':''}>${s}</option>`).join('')}</select><button class="button ghost small" data-milestone-delete="${esc(m.id)}">Delete</button>`:`<span class="badge">${esc(m.status)}</span>`}</div></div>`).join(''):'<p class="muted">No milestones yet.</p>'}</div>
  ${manage?`<div class="field"><label for="ms-title">New milestone</label><input id="ms-title" maxlength="160" placeholder="What should be true, and when?"></div><div class="field"><label for="ms-due">Due date (optional)</label><input id="ms-due" type="date"></div><button class="button ghost small" data-milestone-add="${esc(current)}">Add milestone</button>`:'<p class="help-note">Owner or admin access is required to change milestones.</p>'}`;
 }catch(e){body.innerHTML=`<p class="form-error">${esc(e.message)}</p>`}
 bindMilestones();
}

function bindMilestones(){
 const businessSelect=$('#milestone-business');
 if(businessSelect)businessSelect.onchange=()=>{state.milestoneBusiness=businessSelect.value;loadMilestones()};
 document.querySelectorAll('[data-milestone-status]').forEach(select=>select.onchange=async()=>{
  try{await api(`/milestones/${encodeURIComponent(select.dataset.milestoneStatus)}`,{method:'PATCH',body:JSON.stringify({status:select.value})});toast('Milestone updated and audited.');loadMilestones()}
  catch(e){toast(e.message);loadMilestones()}
 });
 document.querySelectorAll('[data-milestone-delete]').forEach(button=>button.onclick=async()=>{
  if(!confirm('Delete this milestone? The deletion is written to the audit log.'))return;
  try{await api(`/milestones/${encodeURIComponent(button.dataset.milestoneDelete)}`,{method:'DELETE'});toast('Milestone deleted.');loadMilestones()}
  catch(e){toast(e.message)}
 });
 const addButton=$('[data-milestone-add]');
 if(addButton)addButton.onclick=async()=>{
  const title=$('#ms-title').value.trim(), due=$('#ms-due').value||null;
  if(title.length<2){toast('Enter a milestone title with at least 2 characters.');return}
  try{await api(`/businesses/${encodeURIComponent(addButton.dataset.milestoneAdd)}/milestones`,{method:'POST',body:JSON.stringify({title,due_date:due})});toast('Milestone added.');loadMilestones()}
  catch(e){toast(e.message)}
 };
}

async function loadHistory(){
 const body=$('#history-body'); if(!body)return;
 const projects=state.projects||[], sops=state.sops||[];
 const projectId=projects.some(p=>p.id===state.historyProject)?state.historyProject:(projects[0]?.id||null);
 const sopId=sops.some(s=>s.id===state.historySop)?state.historySop:(sops[0]?.id||null);
 state.historyProject=projectId; state.historySop=sopId;
 try{
  const history=projectId?await api(`/projects/${encodeURIComponent(projectId)}/history`):[];
  const versions=sopId?await api(`/sops/${encodeURIComponent(sopId)}/versions`):[];
  body.innerHTML=`<div class="panel-sub">Project status changes</div>${projects.length?`<div class="field"><label for="history-project">Project</label><select id="history-project">${projects.map(p=>`<option value="${esc(p.id)}" ${p.id===projectId?'selected':''}>${esc(p.name)}</option>`).join('')}</select></div>${(()=>{const p=projects.find(x=>x.id===projectId);if(!p)return '';const manage=canManageWorkspace();return `<div class="field"><label for="proj-name">Project name</label><input id="proj-name" maxlength="160" value="${esc(p.name)}" ${manage?'':'disabled'}></div><div class="field"><label for="proj-desc">Description</label><input id="proj-desc" maxlength="3000" value="${esc(p.description||'')}" ${manage?'':'disabled'}></div><div class="field"><label for="proj-due">Due date</label><input id="proj-due" type="date" value="${esc(p.due_date||'')}" ${manage?'':'disabled'}></div>${manage?'<button class="button ghost small" data-project-save>Save project</button>':'<p class="help-note">Owner or admin access is required to edit a project.</p>'}`})()}<div class="record-list">${history.length?history.map(h=>`<div class="record"><div><strong>${esc(h.from_status||'new')} → ${esc(h.to_status)}</strong><small>${new Date(h.changed_at).toLocaleString()} · ${esc(h.changed_by_name)}</small></div></div>`).join(''):'<p class="muted">No status changes recorded yet.</p>'}</div>`:'<p class="muted">No projects yet.</p>'}
  <div class="panel-sub" style="margin-top:16px">Procedure versions</div>${sops.length?`<div class="field"><label for="history-sop">Procedure</label><select id="history-sop">${sops.map(s=>`<option value="${esc(s.id)}" ${s.id===sopId?'selected':''}>${esc(s.title)}</option>`).join('')}</select></div><div class="record-list">${versions.length?versions.map(v=>`<div class="record"><div><strong>Version ${esc(v.version)} · ${esc(v.title)}</strong><small>${esc(v.status)} · ${new Date(v.created_at).toLocaleString()}</small></div></div>`).join(''):'<p class="muted">No versions recorded.</p>'}</div>`:'<p class="muted">No procedures yet.</p>'}`;
 }catch(e){body.innerHTML=`<p class="form-error">${esc(e.message)}</p>`}
 const projectSelect=$('#history-project');
 if(projectSelect)projectSelect.onchange=()=>{state.historyProject=projectSelect.value;loadHistory()};
 const sopSelect=$('#history-sop');
 if(sopSelect)sopSelect.onchange=()=>{state.historySop=sopSelect.value;loadHistory()};
 const saveProject=$('[data-project-save]');
 if(saveProject)saveProject.onclick=async()=>{
  const current=(state.projects||[]).find(p=>p.id===state.historyProject); if(!current)return;
  const body={name:$('#proj-name').value.trim(),description:$('#proj-desc').value.trim(),due_date:$('#proj-due').value||null};
  if(body.name.length<2){toast('Project name needs at least 2 characters.');return}
  try{await api(`/projects/${encodeURIComponent(current.id)}`,{method:'PATCH',body:JSON.stringify(body)});await loadPage();toast('Project updated and audited.')}
  catch(e){toast(e.message)}
 };
}

document.addEventListener('click',async e=>{
 const toggle=e.target.closest('[data-task-dependencies]');
 if(toggle){
  const taskId=toggle.dataset.taskDependencies, panel=document.getElementById('dependencies-'+taskId);
  if(!panel)return;
  if(!panel.hidden){panel.hidden=true;state.openTaskDependencies=null;toggle.setAttribute('aria-expanded','false');return}
  panel.hidden=false;state.openTaskDependencies=taskId;toggle.setAttribute('aria-expanded','true');panel.innerHTML='<p class="muted">Loading dependencies…</p>';
  try{
   const data=await api(`/tasks/${encodeURIComponent(taskId)}/dependencies`), canEdit=state.workspace?.role!=='viewer';
   const blocked=data.blocked_by||[], blocks=data.blocks||[], choices=(state.tasks||[]).filter(t=>t.id!==taskId);
   panel.innerHTML=`<div class="panel-sub">Blocked by</div><div class="record-list">${blocked.length?blocked.map(d=>`<div class="record"><div><strong>${esc(d.title)}</strong><small>${esc(d.status)}</small></div>${canEdit?`<button class="button ghost small" data-dependency-remove="${esc(taskId)}" data-dependency-id="${esc(d.id)}">Remove</button>`:''}</div>`).join(''):'<p class="muted">No prerequisites recorded.</p>'}</div><div class="panel-sub">This task blocks</div><div class="record-list">${blocks.length?blocks.map(d=>`<div class="record"><div><strong>${esc(d.title)}</strong><small>${esc(d.status)}</small></div></div>`).join(''):'<p class="muted">No tasks depend on this one.</p>'}</div>${canEdit?choices.length?`<div class="field"><label for="dependency-choice-${esc(taskId)}">Add prerequisite</label><select id="dependency-choice-${esc(taskId)}">${choices.map(t=>`<option value="${esc(t.id)}">${esc(t.title)}</option>`).join('')}</select></div><button class="button ghost small" data-dependency-add="${esc(taskId)}">Add dependency</button>`:'<p class="muted">Create another task before adding a dependency.</p>':'<p class="help-note">Viewer access is read-only.</p>'}`;
  }catch(err){panel.innerHTML=`<p class="form-error">${esc(err.message)}</p>`}
  return;
 }
 const add=e.target.closest('[data-dependency-add]');
 if(add){const taskId=add.dataset.dependencyAdd, choice=document.getElementById('dependency-choice-'+taskId);if(!choice?.value)return;try{await api(`/tasks/${encodeURIComponent(taskId)}/dependencies`,{method:'POST',body:JSON.stringify({depends_on_task_id:choice.value})});state.openTaskDependencies=null;await loadPage();toast('Task dependency added and audited.')}catch(err){toast(err.message)}return}
 const remove=e.target.closest('[data-dependency-remove]');
 if(remove){try{await api(`/tasks/${encodeURIComponent(remove.dataset.dependencyRemove)}/dependencies/${encodeURIComponent(remove.dataset.dependencyId)}`,{method:'DELETE'});state.openTaskDependencies=null;await loadPage();toast('Task dependency removed and audited.')}catch(err){toast(err.message)}}
});

document.addEventListener('change',async e=>{
 const select=e.target.closest('[data-task-status]');
 if(!select)return;
 try{await api(`/tasks/${encodeURIComponent(select.dataset.taskStatus)}`,{method:'PATCH',body:JSON.stringify({status:select.value})});await loadPage();toast('Task status updated and audited.')}
 catch(err){toast(err.message);await loadPage()}
});

const baseRender=render;
render=function(){baseRender();decorateDivision()};

/* v0.9 additions: consistent load/error/read-only states, workspace settings and inline record edits.
   Each addition wraps an existing function so the original behaviour stays intact. */
const mfUi={busy:false,error:'',lastError:''};

function mfRole(){return state.workspace&&state.workspace.role?state.workspace.role:''}
function mfCanEdit(){return mfRole()==='owner'||mfRole()==='admin'||mfRole()==='member'}
function mfCanManage(){return mfRole()==='owner'||mfRole()==='admin'}

const mfBaseApi=api;
api=async function(path,options){try{return await mfBaseApi(path,options)}catch(err){mfUi.lastError=(err&&err.message)?err.message:'The request failed.';throw err}};

const mfBaseLoadPage=loadPage;
loadPage=async function(){
  mfUi.busy=true;mfUi.lastError='';mfUi.error='';
  const starting=document.getElementById('content');
  if(starting)starting.setAttribute('aria-busy','true');
  try{await mfBaseLoadPage()}
  finally{
    mfUi.busy=false;
    const area=document.getElementById('content');
    if(area)area.removeAttribute('aria-busy');
    if(mfUi.lastError){mfUi.error=mfUi.lastError;render()}
  }
};

function mfErrorPanel(){return `<section class="panel mf-state-panel" role="alert"><div class="panel-head"><div><div class="panel-title">This section did not load</div><div class="panel-sub">${esc(mfUi.error)}</div></div><button class="button ghost small" data-mf-retry>Try again</button></div><p class="help-note">No change was saved. Other workspace data may still work.</p></section>`}
function mfReadOnlyPanel(){return `<section class="panel mf-readonly"><div class="panel-title">Read-only access</div><p class="help-note">Your role can view this workspace but cannot create, edit, or delete records. Ask an owner or admin for a member role if you need to make changes.</p></section>`}

function mfWorkspaceSettingsPanel(){
  if(!mfCanManage())return '';
  const current=state.workspace?state.workspace.name:'';
  return `<section class="panel"><div class="panel-head"><div><div class="panel-title">Workspace settings</div><div class="panel-sub">Rename this workspace or add another one · changes are audited</div></div></div><form id="mf-rename-form" class="invite-form"><label class="sr-only" for="mf-workspace-name">Workspace name</label><input id="mf-workspace-name" name="name" maxlength="100" minlength="2" required value="${esc(current)}"><button class="button primary small" type="submit">Rename</button></form><p class="help-note">The name appears in the workspace picker and page header. Renaming does not change stored records.</p><button class="button ghost small" type="button" data-mf-new-workspace>＋ Create workspace</button></section>`
}

async function mfRenameWorkspace(event){
  event.preventDefault();
  const input=document.getElementById('mf-workspace-name');
  const name=input?String(input.value||'').trim():'';
  if(name.length<2){toast('Enter a workspace name of at least 2 characters.');return}
  try{
    const updated=await api(`/workspaces/${encodeURIComponent(state.workspace.id)}`,{method:'PATCH',body:JSON.stringify({name})});
    state.workspace.name=updated.name;
    state.workspaces=state.workspaces.map(item=>item.id===updated.id?{...item,name:updated.name}:item);
    fillWorkspaces();
    await loadPage();
    toast('Workspace renamed and audited.');
  }catch(err){toast(err.message)}
}

function mfOpenForm(options){
  const modal=document.getElementById('modal'),form=document.getElementById('modal-form');
  if(!modal||!form)return;
  document.getElementById('modal-title').textContent=options.title;
  document.getElementById('modal-kicker').textContent=options.kicker||'WORKSPACE';
  document.getElementById('modal-fields').innerHTML=options.fields||'';
  document.getElementById('modal-submit').textContent='Save';
  document.getElementById('modal-submit').value='default';
  form.onsubmit=async event=>{
    event.preventDefault();
    try{
      await options.handler(new FormData(form));
      modal.close();
      if(options.after)await options.after();else await loadPage();
      toast(options.message||'Saved to this workspace.');
    }catch(err){toast(err.message)}
  };
  modal.showModal();
}

const mfBaseOpenModal=openModal;
openModal=function(kind,recordId){
  if(kind==='edit-contact'){
    const contact=state.contacts.find(item=>item.id===recordId);
    if(!contact){toast('Contact not found in this workspace.');return}
    mfOpenForm({title:'Edit contact',kicker:'SALES & GROWTH',fields:`${field('Name','name','text','Person or organization contact',true,`value="${esc(contact.name)}"`)}${field('Email (optional)','email','email','name@example.com',false,`value="${esc(contact.email||'')}"`)}${field('Company','company','text','Company or venture',false,`value="${esc(contact.company||'')}"`)}${field('Role/title','role_title','text','Role or title',false,`value="${esc(contact.role_title||'')}"`)}<div class="field"><label for="mf-relationship">Relationship</label><select id="mf-relationship" name="relationship">${['lead','customer','partner','other'].map(value=>`<option value="${value}" ${contact.relationship===value?'selected':''}>${value}</option>`).join('')}</select></div><div class="field"><label for="mf-notes">Notes</label><textarea id="mf-notes" name="notes" maxlength="3000">${esc(contact.notes||'')}</textarea></div>`,handler:form=>api(`/contacts/${encodeURIComponent(contact.id)}`,{method:'PATCH',body:JSON.stringify({name:form.get('name'),email:form.get('email'),company:form.get('company'),role_title:form.get('role_title'),relationship:form.get('relationship'),notes:form.get('notes')})}),message:'Contact updated and audited.'});
    return;
  }
  if(kind==='edit-opportunity'){
    const opportunity=state.opportunities.find(item=>item.id===recordId);
    if(!opportunity){toast('Opportunity not found in this workspace.');return}
    const value=opportunity.estimated_value_cents==null?'':(opportunity.estimated_value_cents/100).toFixed(2);
    mfOpenForm({title:'Edit opportunity',kicker:'SALES & GROWTH',fields:`${field('Opportunity name','name','text','What potential work is being discussed?',true,`value="${esc(opportunity.name)}"`)}<div class="field"><label for="mf-contact">Linked contact (optional)</label><select id="mf-contact" name="contact_id"><option value="">No linked contact</option>${state.contacts.map(contact=>`<option value="${esc(contact.id)}" ${opportunity.contact_id===contact.id?'selected':''}>${esc(contact.name)}</option>`).join('')}</select></div><div class="field"><label for="mf-opp-stage">Stage</label><select id="mf-opp-stage" name="stage">${['qualification','proposal','negotiation','won','lost'].map(stage=>`<option value="${stage}" ${opportunity.stage===stage?'selected':''}>${stage}</option>`).join('')}</select></div>${field('Optional estimated value','value','number','Leave blank if unknown',false,`value="${value}" min="0" step="0.01"`)}<div class="field"><label for="mf-close-date">Expected close date</label><input id="mf-close-date" name="expected_close_date" type="date" value="${esc(opportunity.expected_close_date||'')}"></div><div class="field"><label for="mf-follow-up-date">Next follow-up date</label><input id="mf-follow-up-date" name="follow_up_date" type="date" value="${esc(opportunity.follow_up_date||'')}"></div><div class="field"><label for="mf-opportunity-owner">Owner</label><select id="mf-opportunity-owner" name="owner_user_id"><option value="">Unassigned</option>${state.members.map(m=>`<option value="${esc(m.id)}" ${opportunity.owner_user_id===m.id?'selected':''}>${esc(m.name)}</option>`).join('')}</select></div><div class="field"><label for="mf-next-step">Next step</label><textarea id="mf-next-step" name="next_step" maxlength="1000">${esc(opportunity.next_step||'')}</textarea></div><div class="field"><label for="mf-opp-notes">Notes</label><textarea id="mf-opp-notes" name="notes" maxlength="3000">${esc(opportunity.notes||'')}</textarea></div><p class="help-note">Estimated values are manually entered, not revenue or a forecast.</p>`,handler:form=>{const raw=form.get('value');return api(`/opportunities/${encodeURIComponent(opportunity.id)}`,{method:'PATCH',body:JSON.stringify({name:form.get('name'),contact_id:form.get('contact_id')||null,stage:form.get('stage'),estimated_value_cents:raw?Math.round(Number(raw)*100):null,expected_close_date:form.get('expected_close_date')||null,owner_user_id:form.get('owner_user_id')||null,next_step:form.get('next_step')||'',follow_up_date:form.get('follow_up_date')||null,notes:form.get('notes')})})},message:'Opportunity updated and audited.'});
    return;
  }
  if(kind==='new-workspace'){
    if(!mfCanManage()){toast('Workspace owner or admin role is required to create a workspace.');return}
    const organizations=state.organizations||[];
    const orgField=organizations.length>1?'<div class="field"><label for="mf-workspace-organization">Organization</label><select id="mf-workspace-organization" name="organization_id" required>'+organizations.map(org=>'<option value="'+esc(org.id)+'" '+(org.id===state.workspace.organization_id?'selected':'')+'>'+esc(org.name)+' · '+esc(org.role)+'</option>').join('')+'</select></div>':'';
    mfOpenForm({title:'Create workspace',kicker:'GOVERNANCE',fields:field('Workspace name','name','text','e.g. Launch studio',true,'minlength="2" maxlength="100"')+orgField,handler:async form=>{
      const organization_id=form.get('organization_id')||state.workspace.organization_id||organizations[0]?.id;
      const created=await api('/workspaces',{method:'POST',body:JSON.stringify({name:form.get('name'),organization_id})});
      state.workspaces=state.workspaces.concat([{id:created.id,name:created.name,organization_id:created.organization_id,role:state.workspace.role}]);
      state.workspace=state.workspaces[state.workspaces.length-1];
      fillWorkspaces();
    },after:()=>loadPage(),message:'Workspace created under the selected organization.'});
    return;
  }
  return mfBaseOpenModal(kind,recordId);
};

const mfBaseContactList=contactList;
contactList=function(items){const html=mfBaseContactList(items);if(!mfCanManage()||!Array.isArray(items)||!items.length)return html;return html.replace(/<button class="button ghost small danger-action" data-contact-delete="([^"]+)"/g,(match,id)=>`<button class="button ghost small" data-mf-contact-edit="${id}">Edit</button>`+match)};

const mfBaseOpportunityList=opportunityList;
opportunityList=function(items){const html=mfBaseOpportunityList(items);if(!mfCanManage()||!Array.isArray(items)||!items.length)return html;return html.replace(/<button class="button ghost small danger-action" data-opportunity-delete="([^"]+)"/g,(match,id)=>`<button class="button ghost small" data-mf-opportunity-edit="${id}">Edit</button>`+match)};

const mfBaseFinalRender=render;
render=function(){
  mfBaseFinalRender();
  const area=document.getElementById('content');
  if(!area)return;
  if(mfUi.error)area.insertAdjacentHTML('afterbegin',mfErrorPanel());
  if(mfRole()==='viewer')area.insertAdjacentHTML('afterbegin',mfReadOnlyPanel());
  if(state.division==='legal-governance')area.insertAdjacentHTML('beforeend',mfWorkspaceSettingsPanel());
  document.querySelectorAll('[data-division]').forEach(button=>{if(button.classList.contains('active'))button.setAttribute('aria-current','page');else button.removeAttribute('aria-current')});
  const renameForm=document.getElementById('mf-rename-form');
  if(renameForm)renameForm.onsubmit=mfRenameWorkspace;
};

document.addEventListener('click',event=>{
  const retry=event.target.closest('[data-mf-retry]');
  if(retry){loadPage();return}
  const create=event.target.closest('[data-mf-new-workspace]');
  if(create){openModal('new-workspace');return}
  const contactEdit=event.target.closest('[data-mf-contact-edit]');
  if(contactEdit){openModal('edit-contact',contactEdit.dataset.mfContactEdit);return}
  const opportunityEdit=event.target.closest('[data-mf-opportunity-edit]');
  if(opportunityEdit){openModal('edit-opportunity',opportunityEdit.dataset.mfOpportunityEdit)}
});

document.addEventListener('keydown',event=>{
  if(event.key!=='Escape')return;
  const sidebar=document.getElementById('sidebar'),scrim=document.getElementById('scrim');
  if(sidebar&&sidebar.classList.contains('open')){
    sidebar.classList.remove('open');
    if(scrim)scrim.classList.remove('show');
    const toggle=document.getElementById('menu-toggle');
    if(toggle)toggle.focus();
  }
});

/* ---- m0012 follow-up: linked record details, edit states, division work lists ---- */
/* This block is appended before boot() so it wraps the reviewed functions above it. */

function mfV09bItem(kind,id){
  const bags={task:state.tasks,contact:state.contacts,opportunity:state.opportunities,project:state.projects,sop:state.sops,business:state.businesses,approval:state.approvals,plan:state.workflowRuns};
  return (bags[kind]||[]).find(row=>row&&row.id===id)||null;
}
function mfV09bLabel(kind,row){
  if(!row)return '';
  if(kind==='task'||kind==='sop')return row.title||'';
  if(kind==='approval')return row.action||'';
  if(kind==='plan')return (row.state||'planned')+' workflow plan';
  return row.name||'';
}
function mfV09bDate(value){return value?new Date(value).toLocaleString():''}
function mfV09bRow(label,value){
  if(value===undefined||value===null||value==='')return '';
  return `<div><dt>${esc(label)}</dt><dd>${value}</dd></div>`;
}
function mfV09bMoney(row){
  if(row.estimated_value_cents===null||row.estimated_value_cents===undefined)return 'Not supplied';
  return `${esc(row.currency||'USD')} ${(row.estimated_value_cents/100).toLocaleString(undefined,{minimumFractionDigits:2})} (manual estimate, not revenue)`;
}
function mfV09bDivisionLink(division,label){
  return `<button class="button ghost small" type="button" data-mf-go="${esc(division)}">${esc(label)}</button>`;
}
function mfV09bDetailAction(kind,row){
  const edit=mfCanEdit(),manage=mfCanManage(),buttons=[];
  if(kind==='task'){
    if(edit)buttons.push(`<button class="button ghost small" type="button" data-mf-task-edit="${esc(row.id)}">Edit task</button>`);
    buttons.push(mfV09bDivisionLink(row.division_id||'operations-center','Open division'));
  }
  if(kind==='project'){
    if(manage)buttons.push(`<button class="button ghost small" type="button" data-mf-project-edit="${esc(row.id)}">Edit project</button>`);
    buttons.push(`<button class="button ghost small" type="button" data-mf-project-history="${esc(row.id)}">Status history</button>`);
    buttons.push(mfV09bDivisionLink('operations-center','Open Operations Center'));
  }
  if(kind==='sop'){
    if(edit&&row.status==='draft')buttons.push(`<button class="button primary small" type="button" data-mf-sop-submit="${esc(row.id)}">Submit for independent review</button>`);
    if(edit&&row.status!=='archived'&&row.status!=='in_review')buttons.push(`<button class="button ghost small" type="button" data-mf-sop-revision="${esc(row.id)}">New revision</button>`);
    if(edit&&row.status!=='archived'&&row.status!=='in_review')buttons.push(`<button class="button ghost small" type="button" data-mf-sop-archive="${esc(row.id)}">Archive</button>`);
    if(row.status==='in_review')buttons.push('<span class="help-note">Locked until the reviewer decides.</span>');
    buttons.push(`<button class="button ghost small" type="button" data-mf-sop-versions="${esc(row.id)}">Version history</button>`);
  }
  if(kind==='business'){
    if(manage)buttons.push(`<button class="button ghost small" type="button" data-business-edit-mf="${esc(row.id)}">Edit business</button>`);
    buttons.push(`<button class="button ghost small" type="button" data-mf-milestones="${esc(row.id)}">Milestones</button>`);
    buttons.push(mfV09bDivisionLink('business-builder','Open Business Builder'));
  }
  if(kind==='contact'){
    if(manage)buttons.push(`<button class="button ghost small" type="button" data-mf-contact-edit="${esc(row.id)}">Edit contact</button>`);
    buttons.push(mfV09bDivisionLink('sales-growth','Open Sales & Growth'));
  }
  if(kind==='opportunity'){
    if(manage)buttons.push(`<button class="button ghost small" type="button" data-mf-opportunity-edit="${esc(row.id)}">Edit opportunity</button>`);
    buttons.push(mfV09bDivisionLink('sales-growth','Open Sales & Growth'));
  }
  if(kind==='approval'){
    if(manage&&row.status==='pending'&&row.requested_by!==state.user?.id){
      buttons.push(`<button class="button ghost small" type="button" data-mf-approval-decision="${esc(row.id)}" data-mf-decision="rejected">Decline</button>`);
      buttons.push(`<button class="button primary small" type="button" data-mf-approval-decision="${esc(row.id)}" data-mf-decision="approved">Record approval</button>`);
    }
    buttons.push(mfV09bDivisionLink('legal-governance','Open Legal & Governance'));
  }
  if(kind==='plan'){
    if(manage&&row.state==='planned')buttons.push(`<button class="button ghost small" type="button" data-mf-plan-cancel="${esc(row.id)}">Cancel plan</button>`);
    buttons.push(mfV09bDivisionLink('automation-engine','Open Automation Engine'));
  }
  return buttons.length?`<div class="record-actions detail-actions">${buttons.join('')}</div>`:'';
}
function mfV09bDetailBody(kind,row){
  const rows=[];
  if(kind==='task'){
    rows.push(mfV09bRow('Status',`<span class="status-pill ${esc(row.status)}">${esc(row.status)}</span>`));
    rows.push(mfV09bRow('Priority',esc(row.priority||'normal')));
    rows.push(mfV09bRow('Division',esc(nameOf(row.division_id))));
    rows.push(mfV09bRow('Due date',esc(row.due_date||'')));
    rows.push(mfV09bRow('Assignee',esc(row.assignee_name||'Unassigned')));
    rows.push(mfV09bRow('Created',esc(mfV09bDate(row.created_at))));
    rows.push(mfV09bRow('Notes',esc(String(Number(row.comment_count||0)))));
    rows.push(mfV09bRow('Blocked by',esc(String(Number(row.dependency_count||0)))));
    rows.push(mfV09bRow('Description',row.description?esc(row.description):''));
  }
  if(kind==='contact'){
    rows.push(mfV09bRow('Email',esc(row.email||'Not supplied')));
    rows.push(mfV09bRow('Company',esc(row.company||'Not supplied')));
    rows.push(mfV09bRow('Role',esc(row.role_title||'Not supplied')));
    rows.push(mfV09bRow('Relationship',esc(row.relationship||'')));
    rows.push(mfV09bRow('Notes',row.notes?esc(row.notes):''));
    rows.push(mfV09bRow('Created',esc(mfV09bDate(row.created_at))));
  }
  if(kind==='opportunity'){
    const contact=state.contacts.find(item=>item.id===row.contact_id);
    rows.push(mfV09bRow('Linked contact',contact?`<button class="text-button" type="button" data-mf-detail="contact:${esc(contact.id)}">${esc(contact.name)}</button>`:'No linked contact'));
    rows.push(mfV09bRow('Stage',`<span class="stage-pill">${esc(row.stage)}</span>`));
    rows.push(mfV09bRow('Estimated value',esc(mfV09bMoney(row))));
    rows.push(mfV09bRow('Target close',esc(row.expected_close_date||'Not supplied')));
    rows.push(mfV09bRow('Notes',row.notes?esc(row.notes):''));
    rows.push(mfV09bRow('Created',esc(mfV09bDate(row.created_at))));
  }
  if(kind==='project'){
    rows.push(mfV09bRow('Status',`<span class="badge">${esc(row.status)}</span>`));
    rows.push(mfV09bRow('Owner',esc(row.owner_name||'Unassigned')));
    rows.push(mfV09bRow('Due date',esc(row.due_date||'')));
    rows.push(mfV09bRow('Description',row.description?esc(row.description):''));
    rows.push(mfV09bRow('Created',esc(mfV09bDate(row.created_at))));
  }
  if(kind==='sop'){
    rows.push(mfV09bRow('Current version',esc('Version '+row.current_version)));
    rows.push(mfV09bRow('Status',`<span class="badge ${esc(row.status)}">${esc(row.status)}</span>`));
    rows.push(mfV09bRow('Created',esc(mfV09bDate(row.created_at))));
  }
  if(kind==='business'){
    rows.push(mfV09bRow('Stage',`<span class="stage-pill">${esc(row.stage)}</span>`));
    rows.push(mfV09bRow('Objective',row.objective?esc(row.objective):''));
    rows.push(mfV09bRow('Target date',esc(row.target_date||'')));
    rows.push(mfV09bRow('Description',row.description?esc(row.description):''));
    rows.push(mfV09bRow('Created',esc(mfV09bDate(row.created_at))));
  }
  if(kind==='approval'){
    rows.push(mfV09bRow('Status',`<span class="badge ${row.status==='pending'?'pending':''}">${esc(row.status)}</span>`));
    rows.push(mfV09bRow('Requested by',esc(row.requested_by_name||row.requested_by||'')));
    rows.push(mfV09bRow('Created',esc(mfV09bDate(row.created_at))));
    rows.push(mfV09bRow('Expires',esc(mfV09bDate(row.expires_at))));
    rows.push(mfV09bRow('Payload',esc(row.payload_sha256?row.payload_sha256.slice(0,32)+'…':'Not bound')));
    rows.push(mfV09bRow('Workflow binding',esc(row.workflow_run_id?'Bound to a planned workflow payload. Approval never executes it.':'None')));
  }
  if(kind==='plan'){
    rows.push(mfV09bRow('State',`<span class="badge ${esc(row.state)}">${esc(row.state)}</span>`));
    rows.push(mfV09bRow('Created',esc(mfV09bDate(row.created_at))));
    rows.push(mfV09bRow('Payload',esc((row.payload_sha256||'').slice(0,32)+'…')));
    rows.push(mfV09bRow('Saved tasks',esc(String((row.task_ids||[]).length))));
  }
  let extra='';
  if(kind==='contact'){
    const linked=state.opportunities.filter(item=>item.contact_id===row.id);
    extra=`<div class="detail-related"><h3>Opportunities linked to this contact</h3>${linked.length?`<div class="record-list">${linked.map(item=>`<div class="record"><div><strong>${esc(item.name)}</strong><small>${esc(item.stage)} · ${esc(mfV09bMoney(item))}</small></div><div class="record-actions"><button class="button ghost small" type="button" data-mf-detail="opportunity:${esc(item.id)}">Details</button></div></div>`).join('')}</div>`:'<p class="help-note">No opportunity records link to this contact.</p>'}</div>`;
  }
  if(kind==='plan'){
    const saved=(row.task_ids||[]).map(id=>state.tasks.find(task=>task.id===id)).filter(Boolean);
    extra=`<div class="detail-related"><h3>Tasks saved with this plan</h3>${saved.length?`<ul class="plain-list">${saved.map(task=>`<li><button class="text-button" type="button" data-mf-detail="task:${esc(task.id)}">${esc(task.title)}</button> <small>${esc(task.status)}</small></li>`).join('')}</ul>`:'<p class="help-note">The saved tasks are not in the current task list. The plan record remains for audit purposes.</p>'}</div>`;
  }
  if(kind==='sop'&&row.content)extra=`<div class="detail-related"><h3>Current text</h3><p class="detail-text">${esc(row.content)}</p></div>`;
  if(kind==='approval')extra=`<div class="detail-related"><h3>Summary</h3><p class="detail-text">${esc(row.summary)}</p></div>`;
  return `<dl class="detail-list">${rows.join('')}</dl>${extra}${mfV09bDetailAction(kind,row)}`;
}
function mfV09bDialog(){
  let dialog=document.getElementById('mf-detail');
  if(dialog)return dialog;
  dialog=document.createElement('dialog');
  dialog.id='mf-detail';
  dialog.className='modal mf-detail';
  dialog.setAttribute('aria-labelledby','mf-detail-title');
  dialog.innerHTML='<div class="modal-head"><div><span class="eyebrow" id="mf-detail-kicker">RECORD</span><h2 id="mf-detail-title" tabindex="-1">Details</h2></div><button class="icon-button" type="button" data-mf-detail-close aria-label="Close details">×</button></div><div id="mf-detail-body" class="modal-fields"></div>';
  document.body.appendChild(dialog);
  dialog.addEventListener('click',event=>{if(event.target===dialog)dialog.close()});
  return dialog;
}
function mfV09bOpenDetail(kind,id){
  const row=mfV09bItem(kind,id);
  if(!row){toast('That record is not in the loaded workspace data. Reload and try again.');return}
  const dialog=mfV09bDialog();
  document.getElementById('mf-detail-kicker').textContent=(mfV09bKindsLabel(kind)||'RECORD').toUpperCase();
  const title=document.getElementById('mf-detail-title');
  title.textContent=mfV09bLabel(kind,row);
  document.getElementById('mf-detail-body').innerHTML=mfV09bDetailBody(kind,row);
  if(!dialog.open)dialog.showModal();
  title.focus();
}
function mfV09bKindsLabel(kind){return {task:'Task',contact:'Contact',opportunity:'Opportunity',project:'Project',sop:'Procedure',business:'Business',approval:'Approval',plan:'Workflow plan'}[kind]||''}
function mfV09bGo(division){
  const dialog=document.getElementById('mf-detail');
  if(dialog&&dialog.open)dialog.close();
  state.division=division;
  render();
  const area=document.getElementById('content');
  if(area)area.focus();
}
function mfV09bGoHistory(kind,id){
  const dialog=document.getElementById('mf-detail');
  if(dialog&&dialog.open)dialog.close();
  if(kind==='project'){state.historyProject=id;state.division='operations-center'}
  else if(kind==='sop'){state.historySop=id;state.division='operations-center'}
  else if(kind==='business'){state.milestoneBusiness=id;state.division='business-builder'}
  render();
}

/* Detail entry points in the existing record lists. */
function mfV09bInject(html,kind,items){
  if(typeof html!=='string'||!Array.isArray(items)||!items.length)return html;
  const parts=html.split('<div class="record"><div>');
  if(parts.length<2)return html;
  let out=parts[0];
  for(let index=1;index<parts.length;index+=1){
    const item=items[index-1];
    out+='<div class="record"><div>';
    if(item)out+=`<button class="text-button record-open" type="button" data-mf-detail="${kind}:${esc(item.id)}">Details<span class="sr-only"> for ${esc(mfV09bLabel(kind,item))}</span></button>`;
    out+=parts[index];
  }
  return out;
}
const mfV09bProjectList=projectList;
projectList=function(items){return mfV09bInject(mfV09bProjectList(items),'project',items)};
const mfV09bBusinessList=businessList;
businessList=function(items){return mfV09bInject(mfV09bBusinessList(items),'business',items)};
const mfV09bContactList=contactList;
contactList=function(items){return mfV09bInject(mfV09bContactList(items),'contact',items)};
const mfV09bOpportunityList=opportunityList;
opportunityList=function(items){return mfV09bInject(mfV09bOpportunityList(items),'opportunity',items)};
const mfV09bApprovalList=approvalList;
approvalList=function(items){return mfV09bInject(mfV09bApprovalList(items),'approval',items)};
const mfV09bWorkflowList=workflowList;
workflowList=function(){return mfV09bInject(mfV09bWorkflowList(),'plan',state.workflowRuns)};

const mfV09bTaskRows=taskRows;
taskRows=function(allTasks){
  return mfV09bTaskRows(allTasks).split('<div class="task-item">').map((part,index)=>{
    if(index===0)return part;
    const match=part.match(/data-task-comments="([^"]+)"/);
    if(!match)return '<div class="task-item">'+part;
    return '<div class="task-item">'+part.replace('<div class="task-row-actions">',`<div class="task-row-actions"><button class="text-button" type="button" data-mf-detail="task:${match[1]}">Details</button>`);
  }).join('');
};

const mfV09bSopList=sopList;
sopList=function(items){
  const html=mfV09bSopList(items);
  if(!Array.isArray(items)||!items.length)return html;
  const parts=html.split('<article class="spec-card">');
  let out=parts[0];
  for(let index=1;index<parts.length;index+=1){
    const item=items[index-1];
    out+='<article class="spec-card">';
    if(item)out+=`<button class="text-button record-open" type="button" data-mf-detail="sop:${esc(item.id)}">Details<span class="sr-only"> for ${esc(item.title)}</span></button>`;
    out+=parts[index];
  }
  return out;
};

/* Edit modals for records whose PATCH endpoints already exist. */
const mfV09bOpenModal=openModal;
openModal=function(kind,recordId){
  if(kind==='mf-edit-task'){
    const task=state.tasks.find(item=>item.id===recordId);
    if(!task){toast('Task not found in this workspace.');return}
    mfOpenForm({title:'Edit task',kicker:'TASK',fields:field('Task title','title','text','What needs to happen?',true,`value="${esc(task.title)}"`)+`<div class="field"><label for="mf-task-description">Details</label><textarea id="mf-task-description" name="description" maxlength="4000">${esc(task.description||'')}</textarea></div><div class="field"><label for="mf-task-status">Status</label><select id="mf-task-status" name="status">${['todo','doing','blocked','done','cancelled'].map(status=>`<option value="${status}" ${task.status===status?'selected':''}>${status}</option>`).join('')}</select></div><div class="field"><label for="mf-task-priority">Priority</label><select id="mf-task-priority" name="priority">${['low','normal','high'].map(priority=>`<option value="${priority}" ${task.priority===priority?'selected':''}>${priority}</option>`).join('')}</select></div><div class="field"><label for="mf-task-due">Due date (optional)</label><input id="mf-task-due" name="due_date" type="date" value="${esc(task.due_date||'')}"></div><div class="field"><label for="mf-task-assignee">Assign to (optional)</label><select id="mf-task-assignee" name="assigned_to"><option value="">Unassigned</option>${state.members.map(member=>`<option value="${esc(member.id)}" ${task.assigned_to===member.id?'selected':''}>${esc(member.name)}</option>`).join('')}</select></div>`,handler:form=>api(`/tasks/${encodeURIComponent(task.id)}`,{method:'PATCH',body:JSON.stringify({title:form.get('title'),description:form.get('description'),status:form.get('status'),priority:form.get('priority'),due_date:form.get('due_date')||null,assigned_to:form.get('assigned_to')||null})}),message:'Task updated and audited.',after:async()=>{document.getElementById('mf-detail')?.close();await loadPage()}});
    return;
  }
  if(kind==='mf-edit-project'){
    const project=state.projects.find(item=>item.id===recordId);
    if(!project){toast('Project not found in this workspace.');return}
    mfOpenForm({title:'Edit project',kicker:'OPERATIONS',fields:field('Project name','name','text','Outcome or initiative',true,`value="${esc(project.name)}"`)+`<div class="field"><label for="mf-project-description">Description</label><textarea id="mf-project-description" name="description" maxlength="3000">${esc(project.description||'')}</textarea></div><div class="field"><label for="mf-project-status">Status</label><select id="mf-project-status" name="status">${['planned','active','blocked','completed','cancelled'].map(status=>`<option value="${status}" ${project.status===status?'selected':''}>${status}</option>`).join('')}</select></div><div class="field"><label for="mf-project-owner">Owner (optional)</label><select id="mf-project-owner" name="owner_user_id"><option value="">Unassigned</option>${state.members.map(member=>`<option value="${esc(member.id)}" ${project.owner_user_id===member.id?'selected':''}>${esc(member.name)}</option>`).join('')}</select></div><div class="field"><label for="mf-project-due">Due date (optional)</label><input id="mf-project-due" name="due_date" type="date" value="${esc(project.due_date||'')}"></div><p class="help-note">Status changes are recorded in the project history. Editing does not start or execute work.</p>`,handler:form=>api(`/projects/${encodeURIComponent(project.id)}`,{method:'PATCH',body:JSON.stringify({name:form.get('name'),description:form.get('description'),status:form.get('status'),owner_user_id:form.get('owner_user_id')||null,due_date:form.get('due_date')||null})}),message:'Project updated and audited.',after:async()=>{document.getElementById('mf-detail')?.close();await loadPage()}});
    return;
  }
  return mfV09bOpenModal(kind,recordId);
};

/* Onboarding uses the same real records; no sample data is inserted. */
onboardingPanel=function(){
  const counts=[['business-builder',(state.businesses||[]).length,'Add your first business'],['operations-center',(state.tasks||[]).length,'Create a task'],['sales-growth',(state.contacts||[]).length,'Record a contact'],['operations-center',(state.projects||[]).length,'Start a project']];
  const renamed=Boolean(state.workspace)&&state.workspace.name!=='My first workspace';
  const invited=(state.members||[]).length>1;
  const done=counts.filter(item=>item[1]>0).length+(renamed?1:0)+(invited?1:0);
  if(done===6)return '';
  const rows=counts.map(item=>`<div class="record"><div><strong>${esc(item[2])}</strong><small>${item[1]>0?esc(item[1])+' recorded':'Not started yet'}</small></div><div class="record-actions"><button class="button ghost small" type="button" data-mf-go="${esc(item[0])}">Open ${esc(nameOf(item[0]))}</button></div></div>`).join('');
  const setup=`<div class="record"><div><strong>Name your workspace</strong><small>${renamed?'Renamed to '+esc(state.workspace.name):'Still using the default name'}</small></div><div class="record-actions"><button class="button ghost small" type="button" data-mf-go="legal-governance">Open workspace settings</button></div></div><div class="record"><div><strong>Invite a teammate</strong><small>${invited?esc(state.members.length)+' members in this organization':'Only you are a member'}</small></div><div class="record-actions"><button class="button ghost small" type="button" data-mf-go="legal-governance">Open Legal &amp; Governance</button></div></div>`;
  return `<section class="panel" id="onboarding-panel"><div class="panel-head"><div><div class="panel-title">Getting started · ${done}/6</div><div class="panel-sub">Every step uses records you enter. Nothing is pre-filled or simulated.</div></div></div><div class="record-list">${rows}${setup}</div><p class="help-note">Workspace roles: a viewer can read records but cannot change them. Owners and admins can rename the workspace and invite people.</p></section>`;
};

/* Division work lists built only from stored records. */
function mfV09bPeoplePanel(){
  const members=state.members||[],teams=state.teams||[],canEdit=state.workspace?.role!=='viewer';
  const optionsFor=team=>members.filter(member=>!(team.members||[]).some(assigned=>assigned.user_id===member.id)).map(member=>`<option value="${esc(member.id)}">${esc(member.name)} · ${esc(member.role)}</option>`).join('');
  const teamCards=teams.map(team=>`<section class="panel"><div class="panel-head"><div><div class="panel-title">${esc(team.name)} ${team.archived_at?'<span class="status-pill">Archived</span>':''}</div><div class="panel-sub">${esc(team.purpose||'No team purpose documented')}</div></div>${canEdit&&!team.archived_at?`<button class="button ghost small" data-mf-team-archive="${esc(team.id)}">Archive</button>`:''}</div>${assignedRowsFor(team)}${canEdit&&!team.archived_at?`<form class="form-grid" data-mf-team-assign="${esc(team.id)}"><label>Assign member<select name="user_id" required>${optionsFor(team)}</select></label><label>Functional title<input name="assignment_title" maxlength="120" placeholder="e.g. Product lead"></label><label>Team role<select name="team_role"><option value="member">Member</option><option value="lead">Lead</option><option value="observer">Observer</option></select></label><label>Responsibilities<textarea name="responsibilities" maxlength="1500" rows="2" placeholder="What this person owns within this team"></textarea></label><button class="button primary small" type="submit">Assign to team</button></form>`:''}</section>`).join('');
  return `<section class="panel" id="mf-people-panel"><div class="panel-head"><div><div class="panel-title">People directory</div><div class="panel-sub">Verified organization members, their workspace roles and team assignments</div></div></div><div class="record-list">${members.map(member=>{const count=teams.reduce((n,team)=>n+(team.members||[]).filter(x=>x.user_id===member.id).length,0);return `<div class="record"><div><strong>${esc(member.name)}</strong><small>${esc(member.email)} · Workspace access: ${esc(member.role)} · ${count} team assignment${count===1?'':'s'}</small></div></div>`}).join('')}</div><p class="help-note">Organization roles control application access. Team titles, lead/member/observer labels and responsibility statements are organizational metadata only; they never grant or expand permissions.</p></section>${canEdit?`<section class="panel"><div class="panel-head"><div><div class="panel-title">Create a team</div><div class="panel-sub">Group people by a function, venture or operating responsibility</div></div></div><form id="mf-team-create-form" class="form-grid"><label>Team name<input name="name" minlength="2" maxlength="100" required placeholder="e.g. Customer Success"></label><label>Purpose<textarea name="purpose" maxlength="1000" rows="2" placeholder="What this team is responsible for"></textarea></label><button class="button primary small" type="submit">Create team</button></form></section>`:''}${teamCards||'<section class="panel"><div class="empty"><strong>No teams created yet</strong><small>Create a functional team to organize responsibilities and assignments.</small></div></section>'}<p class="help-note">Invitations and organization-level role changes remain in Legal &amp; Governance. This module does not add HR, payroll, performance scoring or time tracking.</p>`;
}
function assignedRowsFor(team){return (team.members||[]).length?`<div class="record-list">${(team.members||[]).map(member=>`<div class="record"><div><strong>${esc(member.name)}</strong><small>${esc(member.assignment_title||member.team_role)} · ${esc(member.team_role)} · ${esc(member.responsibilities||'No responsibilities documented')}</small></div>${state.workspace?.role!=='viewer'&&!team.archived_at?`<button class="button ghost small" data-mf-team-remove="${esc(team.id)}" data-assignment-id="${esc(member.id)}">Remove</button>`:''}</div>${state.workspace?.role!=='viewer'&&!team.archived_at?`<form class="form-grid" data-mf-team-update="${esc(team.id)}" data-assignment-id="${esc(member.id)}"><label>Functional title<input name="assignment_title" maxlength="120" value="${esc(member.assignment_title)}"></label><label>Team role<select name="team_role"><option value="lead" ${member.team_role==='lead'?'selected':''}>Lead</option><option value="member" ${member.team_role==='member'?'selected':''}>Member</option><option value="observer" ${member.team_role==='observer'?'selected':''}>Observer</option></select></label><label>Responsibilities<textarea name="responsibilities" maxlength="1500" rows="2">${esc(member.responsibilities)}</textarea></label><button class="button ghost small" type="submit">Save assignment</button></form>`:''}`).join('')}</div>`:'<div class="empty"><small>No people assigned to this team yet.</small></div>'}
function bindPeopleTeams(){
  const create=$('#mf-team-create-form');
  if(create)create.onsubmit=async e=>{e.preventDefault();const form=new FormData(create);try{await api('/teams',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,name:form.get('name'),purpose:form.get('purpose')})});await loadPage();toast('Team created and audited.')}catch(err){toast(err.message)}};
  document.querySelectorAll('[data-mf-team-assign]').forEach(form=>form.onsubmit=async e=>{e.preventDefault();const data=new FormData(form);try{await api(`/teams/${encodeURIComponent(form.dataset.mfTeamAssign)}/members`,{method:'POST',body:JSON.stringify({user_id:data.get('user_id'),assignment_title:data.get('assignment_title'),team_role:data.get('team_role'),responsibilities:data.get('responsibilities')})});await loadPage();toast('Team assignment saved and audited.')}catch(err){toast(err.message)}});
  document.querySelectorAll('[data-mf-team-update]').forEach(form=>form.onsubmit=async e=>{e.preventDefault();const data=new FormData(form);try{await api(`/teams/${encodeURIComponent(form.dataset.mfTeamUpdate)}/members/${encodeURIComponent(form.dataset.assignmentId)}`,{method:'PATCH',body:JSON.stringify({assignment_title:data.get('assignment_title'),team_role:data.get('team_role'),responsibilities:data.get('responsibilities')})});await loadPage();toast('Team assignment updated and audited.')}catch(err){toast(err.message)}});
  document.querySelectorAll('[data-mf-team-remove]').forEach(button=>button.onclick=async()=>{if(!confirm('Remove this person from the team? Their organization access will not change.'))return;try{await api(`/teams/${encodeURIComponent(button.dataset.mfTeamRemove)}/members/${encodeURIComponent(button.dataset.assignmentId)}`,{method:'DELETE'});await loadPage();toast('Team assignment removed. Organization access is unchanged.')}catch(err){toast(err.message)}});
  document.querySelectorAll('[data-mf-team-archive]').forEach(button=>button.onclick=async()=>{if(!confirm('Archive this team? Assignments will remain in workspace history and will no longer be editable.'))return;try{await api(`/teams/${encodeURIComponent(button.dataset.mfTeamArchive)}/archive`,{method:'POST',body:JSON.stringify({})});await loadPage();toast('Team archived and audited.')}catch(err){toast(err.message)}});
}
function mfV09bMarketingPanel(){
  const stages=['lead','customer','partner','other'];
  const contacts=state.contacts||[];
  const rows=stages.map(stage=>{
    const items=contacts.filter(contact=>contact.relationship===stage);
    return `<div class="record"><div><strong>${esc(stage)}</strong><small>${items.length} contact record${items.length===1?'':'s'}</small></div></div>`;
  }).join('');
  const linked=(state.contacts||[]).filter(contact=>contact.relationship==='lead'||contact.relationship==='partner').slice(0,8);
  return `<section class="panel" id="mf-marketing-panel"><div class="panel-head"><div><div class="panel-title">Manual relationship records</div><div class="panel-sub">Counts come from contact records your team entered</div></div></div><div class="record-list">${rows}</div>${linked.length?`<h3 class="panel-sub">Leads and partners to follow up</h3><div class="record-list">${linked.map(contact=>`<div class="record"><div><strong>${esc(contact.name)}</strong><small>${esc([contact.company,contact.email].filter(Boolean).join(' · ')||'No contact details')}</small></div><div class="record-actions"><button class="button ghost small" type="button" data-mf-detail="contact:${esc(contact.id)}">Details</button></div></div>`).join('')}</div>`:''}<p class="help-note">No campaign, audience, or channel source is connected. These are relationship records, not marketing performance data.</p></section>`;
}
const mfV09bDecorate=decorateDivision;
decorateDivision=function(){
  mfV09bDecorate();
  if(!state.workspace||document.getElementById('app').style.visibility==='hidden')return;
  const content=document.getElementById('content');
  if(!content)return;
  if(state.division==='people-teams'){
    if(!document.getElementById('mf-people-panel'))content.insertAdjacentHTML('afterbegin',mfV09bPeoplePanel());
    /* The panel is injected after the base render's bindContent pass. Bind its forms now. */
    bindPeopleTeams();
  }
  /* Marketing Studio is rendered by the campaign lifecycle panel below. */
  if(state.division==='ai-workforce'&&!document.getElementById('mf-ai-job-queue'))content.insertAdjacentHTML('beforeend',mfJobQueuePanel());
  if(state.division==='automation-engine'){
    if(!document.getElementById('mf-automation-builder'))content.insertAdjacentHTML('afterbegin',mfAutomationBuilderPanel());
    bindAutomationEngine();
    if(!document.getElementById('mf-division-workflow-launch'))content.insertAdjacentHTML('afterbegin',mfDivisionWorkflowLaunchPanel());
    if(!document.getElementById('mf-automation-job-queue'))content.insertAdjacentHTML('beforeend',mfJobQueuePanel('mf-automation-job-queue'));
    const form=document.getElementById('mf-division-workflow-form');
    if(form&&!form.dataset.bound){
      form.dataset.bound='true';
      form.onsubmit=async event=>{
        event.preventDefault();
        const select=form.querySelector('[name="workflow_id"]');
        const workflow=state.divisionWorkflows.find(item=>item.id===select.value);
        const objective=form.querySelector('[name="objective"]').value.trim();
        if(!workflow||objective.length<5){toast('Choose an available workflow and enter an objective.');return}
        const submit=form.querySelector('button[type="submit"]');submit.disabled=true;
        try{
          const result=await api(`/divisions/${encodeURIComponent(workflow.division_id)}/workflows`,{
            method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},
            body:JSON.stringify({workspace_id:state.workspace.id,objective,inputs:{}})
          });
          await loadPage();
          toast(`Approval request created: ${result.job.id.slice(0,8)}. It has not executed.`);
        }catch(error){toast(error.message);submit.disabled=false}
      };
    }
  }
};

function mfAutomationBuilderPanel(){
 const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin';
 const workflows=state.automationWorkflows||[],runs=state.automationRuns||[],events=state.automationEvents||[];
 const workflowRows=workflows.map(w=>'<div class="record"><div><strong>'+esc(w.name)+' · v'+w.current_version+'</strong><small>'+esc(w.description||'No description')+' · '+esc(w.trigger_type)+' trigger · '+w.actions.length+' planned action(s) · '+w.conditions.length+' condition(s)</small><small>Version '+esc(w.version_state)+' · '+esc(w.content_sha256.slice(0,12))+'…</small></div><div class="record-actions"><span class="badge">'+esc(w.status)+'</span>'+(canManage&&w.version_state==='draft'?'<button class="button ghost small" data-mf-automation-publish="'+esc(w.id)+'">Publish</button>':'')+(w.version_state==='published'&&w.trigger_type==='manual'&&state.workspace?.role!=='viewer'?'<button class="button primary small" data-mf-automation-run="'+esc(w.id)+'">Request run</button>':'')+'</div></div>').join('')||'<div class="empty"><strong>No configured workflows</strong><p>Create a manual workflow draft to define conditions and approved internal action types.</p></div>';
 const runRows=runs.slice(0,20).map(r=>'<div class="record"><div><strong>'+esc(r.workflow_name)+' · v'+r.snapshot.version+'</strong><small>'+new Date(r.created_at).toLocaleString()+' · '+esc(r.snapshot.actions.map(a=>a.type).join(', '))+'</small><small>Payload '+esc(r.payload_sha256.slice(0,14))+'… '+(r.status==='approved_not_executed'?'· Approved; actions were not executed.':'')+'</small></div><div class="record-actions"><span class="badge">'+esc(r.status.replace(/_/g,' '))+'</span>'+(canManage&&r.status==='awaiting_approval'&&r.requested_by!==state.user?.id?'<button class="button ghost small" data-mf-automation-review="'+esc(r.id)+'" data-decision="reject">Reject</button><button class="button primary small" data-mf-automation-review="'+esc(r.id)+'" data-decision="approve">Approve</button>':'')+(r.status==='awaiting_approval'&&(r.requested_by===state.user?.id||canManage)?'<button class="button ghost small" data-mf-automation-cancel="'+esc(r.id)+'">Cancel</button>':'')+'</div></div>').join('')||'<div class="empty"><p>No workflow runs have been requested.</p></div>';
 return '<section class="panel" id="mf-automation-builder"><div class="panel-head"><div><div class="panel-title">Automation workflow builder</div><div class="panel-sub">Versioned manual workflows · conditions · internal action plans · independent approval</div></div><button class="button ghost small" type="button" data-mf-automation-refresh>Refresh</button></div>'+
 (canManage?'<form id="mf-automation-form"><div class="field"><label for="mf-auto-name">Workflow name</label><input id="mf-auto-name" name="name" minlength="2" maxlength="120" required placeholder="e.g. High-priority task intake"></div><div class="field"><label for="mf-auto-description">Description</label><input id="mf-auto-description" name="description" maxlength="2000" placeholder="What should this workflow coordinate?"></div><div class="field"><label for="mf-auto-trigger">Trigger</label><select id="mf-auto-trigger" name="trigger_type"><option value="manual">Manual</option><option value="event">Internal record event</option><option value="schedule">Recurring schedule (UTC)</option></select></div><div class="field"><label for="mf-auto-trigger-config">Trigger configuration (JSON object)</label><textarea id="mf-auto-trigger-config" name="trigger_config" rows="2">{}</textarea><small class="help-note">Event example: {"event_type":"task.created"}. Schedule example: {"interval_minutes":60} (60–10080 minutes). Manual uses {}.</small></div><div class="field"><label for="mf-auto-conditions">Conditions (JSON array)</label><textarea id="mf-auto-conditions" name="conditions" rows="3">[]</textarea><small class="help-note">All conditions must match. Operators: equals, not_equals, contains, in. Fields reference input.* values.</small></div><div class="field"><label for="mf-auto-actions">Action plan (JSON array)</label><textarea id="mf-auto-actions" name="actions" rows="5" required>[{"type":"draft_task","title":"Review incoming request","description":"Prepare a review task.","division_id":"operations-center"}]</textarea><small class="help-note">Allowed plans: draft_task, draft_agent_job, request_approval. Plans are stored only; they are not executed.</small></div><div class="record-actions"><span class="badge">Manual trigger</span><span class="badge">Independent approval required</span><button class="button primary" type="submit">Save workflow draft</button></div></form>':'<p class="help-note">Owner/admin access is required to create or publish workflow definitions. Members can view workflows and request runs.</p>')+
 '<h3>Workflow registry</h3><div class="record-list">'+workflowRows+'</div><h3>Run history & approvals</h3><div class="record-list">'+runRows+'</div><h3>Event outbox & recovery</h3><div class="record-list">'+(events.length?events.slice(0,20).map(e=>'<div class="record"><div><strong>'+esc(e.event_type)+' · '+esc(e.workflow_name)+'</strong><small>'+esc(e.status)+' · attempt '+e.attempts+' · '+new Date(e.created_at).toLocaleString()+(e.last_error?' · '+esc(e.last_error):'')+'</small></div><div class="record-actions"><span class="badge '+(e.status==='dead_letter'?'pending':'')+'>'+esc(e.status.replace(/_/g,' '))+'</span>'+(canManage&&e.status==='dead_letter'?'<button class="button ghost small" data-mf-automation-event-retry="'+esc(e.id)+'">Requeue</button>':'')+'</div></div>').join(''):'<div class="empty"><p>No event-trigger deliveries are waiting or recorded.</p></div>')+'</div><p class="help-note">Execution boundary: triggers create approval-gated run records only. Event outbox leases are recoverable; dead-letter requeue requires an owner/admin. Actions remain unexecuted.</p></section>';
}
function bindAutomationEngine(){
 const form=document.getElementById('mf-automation-form');
 if(form&&!form.dataset.bound){form.dataset.bound='true';form.onsubmit=async event=>{
  event.preventDefault();const data=new FormData(form);
  try{const conditions=JSON.parse(String(data.get('conditions')||'[]')),actions=JSON.parse(String(data.get('actions')||'[]')),trigger_config=JSON.parse(String(data.get('trigger_config')||'{}'));
   if(!Array.isArray(conditions)||!Array.isArray(actions)||!trigger_config||Array.isArray(trigger_config)||typeof trigger_config!=='object')throw new Error('Conditions/actions must be arrays and trigger configuration must be a JSON object.');
   await api('/automation/workflows',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,name:data.get('name'),description:data.get('description')||'',trigger_type:data.get('trigger_type')||'manual',trigger_config,conditions,actions})});
   await loadPage();toast('Workflow draft saved. Publish it before requesting a run.');
  }catch(error){toast(error.message)}
 }}
 document.querySelectorAll('[data-mf-automation-refresh]').forEach(b=>b.onclick=async()=>{await loadPage();toast('Automation registry refreshed.')});
 document.querySelectorAll('[data-mf-automation-publish]').forEach(b=>b.onclick=async()=>{if(!confirm('Publish this workflow version? Every run still requires independent approval and will not execute actions.'))return;try{await api('/automation/workflows/'+encodeURIComponent(b.dataset.mfAutomationPublish)+'/publish?workspace_id='+encodeURIComponent(state.workspace.id),{method:'POST'});await loadPage();toast('Workflow version published. Execution remains disabled.')}catch(e){toast(e.message)}});
 document.querySelectorAll('[data-mf-automation-run]').forEach(b=>b.onclick=async()=>{const raw=prompt('Enter workflow input values as JSON. Example: {"priority":"high"}','{}');if(raw===null)return;try{const inputs=JSON.parse(raw);if(!inputs||Array.isArray(inputs)||typeof inputs!=='object')throw new Error('Run inputs must be a JSON object.');const result=await api('/automation/workflows/'+encodeURIComponent(b.dataset.mfAutomationRun)+'/runs',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({workspace_id:state.workspace.id,inputs})});await loadPage();toast(result.status==='skipped_condition'?'Conditions did not match; run skipped.':'Run request saved for independent approval. Nothing was executed.')}catch(e){toast(e.message)}});
 document.querySelectorAll('[data-mf-automation-review]').forEach(b=>b.onclick=async()=>{const decision=b.dataset.decision;if(!confirm(decision==='approve'?'Approve this exact workflow snapshot? This will not execute actions.':'Reject this workflow run?'))return;try{await api('/automation/runs/'+encodeURIComponent(b.dataset.mfAutomationReview)+'/review',{method:'POST',body:JSON.stringify({decision,notes:''})});await loadPage();toast(decision==='approve'?'Approval recorded; actions remain unexecuted.':'Workflow run rejected.')}catch(e){toast(e.message)}});
 document.querySelectorAll('[data-mf-automation-event-retry]').forEach(b=>b.onclick=async()=>{
    if(!confirm('Requeue this dead-lettered event using its original workflow-version snapshot? The resulting run will still require independent approval.'))return;
    try{await api('/automation/events/'+encodeURIComponent(b.dataset.mfAutomationEventRetry)+'/retry',{method:'POST',body:JSON.stringify({})});await loadPage();toast('Event requeued. No action was executed.')}catch(e){toast(e.message)}
  });
  document.querySelectorAll('[data-mf-automation-cancel]').forEach(b=>b.onclick=async()=>{if(!confirm('Cancel this pending workflow run?'))return;try{await api('/automation/runs/'+encodeURIComponent(b.dataset.mfAutomationCancel)+'/cancel',{method:'POST',body:JSON.stringify({})});await loadPage();toast('Pending workflow run cancelled.')}catch(e){toast(e.message)}});
}
function mfJobQueuePanel(id='mf-ai-job-queue'){
  const jobs=state.agentJobs||[];
  const counts=['awaiting_approval','queued','running','succeeded','failed','dead_letter','cancelled']
    .map(status=>({status,count:jobs.filter(job=>job.status===status).length})).filter(item=>item.count);
  const rows=jobs.length?jobs.map(job=>{
    const agent=state.agents.find(item=>item.id===job.agent_id);
    const title=job.action==='draft_division_workflow'?(job.payload?.workflow_name||'Division workflow'):(job.action||'Agent job').replace(/_/g,' ');
    return `<div class="record"><div><strong>${esc(title)}</strong><small>${esc(agent?.name||job.agent_id)} · ${esc(job.capability_id)} · ${new Date(job.created_at).toLocaleString()}</small></div><div class="record-actions"><span class="badge ${job.status==='awaiting_approval'?'pending':''}">${esc(job.status)}</span><button class="button ghost small" type="button" data-mf-job-open="${esc(job.id)}">Details</button></div></div>`;
  }).join(''):'<div class="empty"><strong>No agent jobs yet</strong><p>Start a division workflow below. New jobs enter the approval queue; they do not execute merely because they were created.</p></div>';
  return `<section class="panel" id="${esc(id)}"><div class="panel-head"><div><div class="panel-title">Agent job queue</div><div class="panel-sub">${jobs.length} recent workspace job(s) · approval, execution and results</div></div><button class="button ghost small" type="button" data-mf-job-refresh>Refresh</button></div>${counts.length?`<div class="stat-strip">${counts.map(item=>stat(item.status.replace(/_/g,' '),item.count,'◷')).join('')}</div>`:''}<div class="record-list">${rows}</div><p class="help-note">Jobs, approvals, results and audit events are workspace-scoped. Paid model dispatch remains disabled unless separately configured and approved.</p></section>`;
}

function mfDivisionWorkflowLaunchPanel(){
  const canCreate=state.workspace?.role!=='viewer';
  const options=(state.divisionWorkflows||[]).map(workflow=>{
    const active=state.agents.some(agent=>agent.spec_id===workflow.agent_spec_id&&agent.status==='active');
    return `<option value="${esc(workflow.id)}" ${active?'':'disabled'}>${esc(workflow.name)} · ${esc(workflow.division_id)}${active?'':' · activate assigned agent first'}</option>`;
  }).join('');
  return `<section class="panel" id="mf-division-workflow-launch"><div class="panel-head"><div><div class="panel-title">Start a division workflow</div><div class="panel-sub">Creates a persistent, independently reviewable agent job</div></div></div>${canCreate?`<form id="mf-division-workflow-form"><div class="field"><label for="mf-workflow-id">Workflow</label><select id="mf-workflow-id" name="workflow_id" required><option value="">Choose an available workflow</option>${options}</select></div><div class="field"><label for="mf-workflow-objective">Objective</label><textarea id="mf-workflow-objective" name="objective" minlength="5" maxlength="2000" required placeholder="Describe the outcome and context for the assigned division agent."></textarea></div><button class="button primary" type="submit" ${state.divisionWorkflows.some(workflow=>state.agents.some(agent=>agent.spec_id===workflow.agent_spec_id&&agent.status==='active'))?'':'disabled'}>Create approval request</button></form>`:'<p class="help-note">Viewer access is read-only. Ask an owner or admin to create division workflow jobs.</p>'}<p class="help-note">The assigned founding agent must be active. Creating a request does not approve it or execute it.</p></section>`;
}

async function mfOpenAgentJob(jobId){
  try{
    const wid=encodeURIComponent(state.workspace.id),id=encodeURIComponent(jobId);
    const [job,events,children,audit]=await Promise.all([
      api(`/agent-jobs/${id}?workspace_id=${wid}`),
      api(`/agent-jobs/${id}/events?workspace_id=${wid}`),
      api(`/agent-jobs/${id}/children?workspace_id=${wid}`),
      api(`/agent-jobs/${id}/verify-audit?workspace_id=${wid}`)
    ]);
    const canReview=canManageWorkspace()&&job.requested_by!==state.user?.id&&job.status==='awaiting_approval';
    const canCancel=canManageWorkspace()&&['awaiting_approval','queued'].includes(job.status);
    const pre=value=>`<pre class="mf-job-json">${esc(JSON.stringify(value??null,null,2))}</pre>`;
    const eventRows=(events||[]).map(item=>`<div class="record"><div><strong>${esc(item.event_type)}</strong><small>${new Date(item.created_at).toLocaleString()} · ${esc(JSON.stringify(item.details||{}))}</small></div></div>`).join('')||'<p class="muted">No lifecycle events.</p>';
    const childRows=(children||[]).map(item=>`<div class="record"><div><strong>${esc(item.action||item.agent_id)}</strong><small>${esc(item.status)} · ${esc(item.id)}</small></div></div>`).join('')||'<p class="muted">No specialist child jobs.</p>';
    const dialog=mfV09bDialog();
    document.getElementById('mf-detail-kicker').textContent='AI WORKFORCE JOB';
    const title=document.getElementById('mf-detail-title');title.textContent=job.action==='draft_division_workflow'?(job.payload?.workflow_name||'Division workflow job'):job.action;
    document.getElementById('mf-detail-body').innerHTML=`
      <div class="record-list">
        <div class="record"><div><strong>Status</strong><small>${esc(job.status)}</small></div><span class="badge">${esc(job.status)}</span></div>
        <div class="record"><div><strong>Agent / capability</strong><small>${esc(state.agents.find(item=>item.id===job.agent_id)?.name||job.agent_id)} · ${esc(job.capability_id)}</small></div></div>
        <div class="record"><div><strong>Action and data scope</strong><small>${esc(job.action)} · ${esc(job.data_scope)}</small></div></div>
        <div class="record"><div><strong>Payload integrity</strong><small>${esc(job.payload_sha256)}</small></div></div>
        <div class="record"><div><strong>Approval</strong><small>${esc(job.approval?.decision||'pending review')} · requester ${esc(job.requested_by)}</small></div></div>
        <div class="record"><div><strong>Worker lease</strong><small>${esc(job.lease?.worker_id||'not claimed')} ${job.lease?.expires_at?'· expires '+esc(job.lease.expires_at):''}</small></div></div>
      </div>
      <h3>Approved payload</h3>${pre(job.payload)}
      <h3>Execution result</h3>${pre(job.result)}
      <h3>Specialist child jobs</h3><div class="record-list">${childRows}</div>
      <h3>Lifecycle events</h3><div class="record-list">${eventRows}</div>
      <h3>Audit chain verification</h3>${pre(audit)}
      <div class="record-actions" style="margin-top:14px">
        ${canReview?`<button class="button ghost small" type="button" data-mf-job-review="${esc(job.id)}" data-mf-job-decision="reject">Reject job</button><button class="button primary small" type="button" data-mf-job-review="${esc(job.id)}" data-mf-job-decision="approve">Approve job</button>`:''}
        ${canCancel?`<button class="button ghost small" type="button" data-mf-job-cancel="${esc(job.id)}">Cancel unstarted job</button>`:''}
      </div>`;
    if(!dialog.open)dialog.showModal();
    title.focus();
  }catch(error){toast(error.message)}
}

document.addEventListener('click',async event=>{
  const refresh=event.target.closest('[data-mf-job-refresh]');
  if(refresh){await loadPage();toast('Agent job queue refreshed.');return}
  const open=event.target.closest('[data-mf-job-open]');
  if(open){await mfOpenAgentJob(open.dataset.mfJobOpen);return}
  const review=event.target.closest('[data-mf-job-review]');
  if(review){
    const decision=review.dataset.mfJobDecision;
    if(decision==='approve'&&!confirm('Approve this exact payload for worker execution? Approval does not bypass tool policy or enable paid model dispatch.'))return;
    if(decision==='reject'&&!confirm('Reject this agent job?'))return;
    try{await api(`/agent-jobs/${encodeURIComponent(review.dataset.mfJobReview)}/review`,{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,decision,notes:'Reviewed in the MiFounders job console.'})});document.getElementById('mf-detail')?.close();await loadPage();toast('Agent job review decision recorded.')}
    catch(error){toast(error.message)}
    return;
  }
  const cancel=event.target.closest('[data-mf-job-cancel]');
  if(cancel){
    if(!confirm('Cancel this unstarted job and eligible unstarted descendants?'))return;
    try{await api(`/agent-jobs/${encodeURIComponent(cancel.dataset.mfJobCancel)}/cancel`,{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,reason:'Cancelled from the MiFounders job console.'})});document.getElementById('mf-detail')?.close();await loadPage();toast('Agent job cancellation recorded.')}
    catch(error){toast(error.message)}
  }
});

/* One delegated listener covers the dialog and the injected buttons. */
document.addEventListener('click',async event=>{
  const detail=event.target.closest('[data-mf-detail]');
  if(detail){
    const value=detail.dataset.mfDetail||'';
    const split=value.indexOf(':');
    if(split>0)mfV09bOpenDetail(value.slice(0,split),value.slice(split+1));
    return;
  }
  if(event.target.closest('[data-mf-detail-close]')){
    const dialog=document.getElementById('mf-detail');
    if(dialog)dialog.close();
    return;
  }
  const taskEdit=event.target.closest('[data-mf-task-edit]');
  if(taskEdit){openModal('mf-edit-task',taskEdit.dataset.mfTaskEdit);return}
  const projectEdit=event.target.closest('[data-mf-project-edit]');
  if(projectEdit){openModal('mf-edit-project',projectEdit.dataset.mfProjectEdit);return}
  const businessEdit=event.target.closest('[data-business-edit-mf]');
  if(businessEdit){openModal('edit-business',businessEdit.dataset.businessEditMf);return}
  /* Contact and opportunity edit buttons are handled by the earlier listener. */
  const history=event.target.closest('[data-mf-project-history]');
  if(history){mfV09bGoHistory('project',history.dataset.mfProjectHistory);return}
  const versions=event.target.closest('[data-mf-sop-versions]');
  if(versions){mfV09bGoHistory('sop',versions.dataset.mfSopVersions);return}
  const milestones=event.target.closest('[data-mf-milestones]');
  if(milestones){mfV09bGoHistory('business',milestones.dataset.mfMilestones);return}
  const revision=event.target.closest('[data-mf-sop-revision]');
  if(revision){openModal('new-sop-version',revision.dataset.mfSopRevision);return}
  const go=event.target.closest('[data-mf-go]');
  if(go){mfV09bGo(go.dataset.mfGo);return}
  const sopSubmit=event.target.closest('[data-mf-sop-submit]');
  if(sopSubmit){
    try{await api(`/sops/${encodeURIComponent(sopSubmit.dataset.mfSopSubmit)}/submit`,{method:'POST',body:JSON.stringify({})});document.getElementById('mf-detail')?.close();await loadPage();toast('Procedure submitted for independent review.')}catch(err){toast(err.message)}
    return;
  }
  const archive=event.target.closest('[data-mf-sop-archive]');
  if(archive){
    try{await api(`/sops/${encodeURIComponent(archive.dataset.mfSopArchive)}/archive`,{method:'POST'});document.getElementById('mf-detail')?.close();await loadPage();toast('Procedure archived and audited.')}catch(err){toast(err.message)}
    return;
  }
  const decision=event.target.closest('[data-mf-approval-decision]');
  if(decision){
    try{await api(`/approvals/${encodeURIComponent(decision.dataset.mfApprovalDecision)}`,{method:'PATCH',body:JSON.stringify({status:decision.dataset.mfDecision})});document.getElementById('mf-detail')?.close();await loadPage();toast('Review decision recorded. No external action ran.')}catch(err){toast(err.message)}
    return;
  }
  const planCancel=event.target.closest('[data-mf-plan-cancel]');
  if(planCancel){
    try{await api(`/workflows/${encodeURIComponent(planCancel.dataset.mfPlanCancel)}/cancel`,{method:'POST'});document.getElementById('mf-detail')?.close();await loadPage();toast('Plan cancelled. Nothing was executed.')}catch(err){toast(err.message)}
  }
});


/* Marketing Studio campaign lifecycle — records and human review only. */
function mfMarketingCampaignPanel(){
 const canManage=state.workspace?.role==='owner'||state.workspace?.role==='admin',items=state.marketingCampaigns||[];
 const count=status=>items.filter(item=>item.status===status).length;
 const channels=['website','email','social','paid_ads','events','partner','other'];
 const labels={website:'Website',email:'Email',social:'Social',paid_ads:'Paid ads',events:'Events',partner:'Partner',other:'Other'};
 const createForm=canManage?'<form class="mf-campaign-form" data-mf-campaign-create><div class="field"><label>Campaign name</label><input name="name" required minlength="2" maxlength="160" placeholder="e.g. Spring launch"></div><div class="field"><label>Objective</label><textarea name="objective" required minlength="5" maxlength="2000" placeholder="What should this campaign accomplish?"></textarea></div><div class="field"><label>Audience (description only)</label><input name="audience" maxlength="1000" placeholder="Describe intended audience; no list is uploaded"></div><div class="field"><label>Planned channels</label><div class="mf-channel-options">'+channels.map(ch=>'<label><input type="checkbox" name="channels" value="'+ch+'"> '+labels[ch]+'</label>').join('')+'</div></div><div class="field"><label>Content draft</label><textarea name="content_draft" maxlength="12000" placeholder="Draft copy or creative direction. Do not include secrets or sensitive personal data."></textarea></div><div class="field"><label>Measurement plan</label><textarea name="measurement_plan" maxlength="3000" placeholder="Define intended measures; no external metrics are imported."></textarea></div><button class="button primary small" type="submit">Save campaign draft</button></form>':'<p class="help-note">Only workspace owners/admins can create or edit campaigns. Members can submit an existing draft for review.</p>';
 const cards=items.length?'<div class="mf-campaign-list">'+items.map(item=>{
  const canReview=canManage&&item.status==='in_review'&&item.created_by!==state.user?.id&&item.submitted_by!==state.user?.id,canEdit=canManage&&['draft','changes_requested'].includes(item.status);
  const edit=canEdit?'<details class="mf-campaign-edit"><summary>Edit draft</summary><form data-mf-campaign-edit="'+esc(item.id)+'"><div class="field"><label>Campaign name</label><input name="name" required minlength="2" maxlength="160" value="'+esc(item.name)+'"></div><div class="field"><label>Objective</label><textarea name="objective" required minlength="5" maxlength="2000">'+esc(item.objective)+'</textarea></div><div class="field"><label>Audience</label><input name="audience" maxlength="1000" value="'+esc(item.audience||'')+'"></div><div class="field"><label>Planned channels</label><div class="mf-channel-options">'+channels.map(ch=>'<label><input type="checkbox" name="channels" value="'+ch+'" '+((item.channels||[]).includes(ch)?'checked':'')+'> '+labels[ch]+'</label>').join('')+'</div></div><div class="field"><label>Content draft</label><textarea name="content_draft" maxlength="12000">'+esc(item.content_draft||'')+'</textarea></div><div class="field"><label>Measurement plan</label><textarea name="measurement_plan" maxlength="3000">'+esc(item.measurement_plan||'')+'</textarea></div><button class="button ghost small" type="submit">Save changes</button></form></details>':'';
  const actions=['draft','changes_requested'].includes(item.status)?'<button class="button primary small" data-mf-campaign-submit="'+esc(item.id)+'">Submit for review</button>':'';
  const review=canReview?'<div class="record-actions"><button class="button ghost small" data-mf-campaign-review="'+esc(item.id)+'" data-decision="request_changes">Request changes</button><button class="button primary small" data-mf-campaign-review="'+esc(item.id)+'" data-decision="approve">Approve brief</button></div>':'';
  const archive=canManage&&['draft','changes_requested','approved'].includes(item.status)?'<button class="button ghost small" data-mf-campaign-archive="'+esc(item.id)+'">Archive</button>':'';
  return '<article class="mf-campaign-card"><div class="panel-head"><div><strong>'+esc(item.name)+'</strong><small>'+esc((item.channels||[]).map(ch=>labels[ch]||ch).join(' · ')||'No channel selected')+'</small></div><span class="badge '+esc(item.status)+'">'+esc(item.status.replace('_',' '))+'</span></div><p>'+esc(item.objective)+'</p>'+(item.audience?'<p class="help-note"><strong>Audience:</strong> '+esc(item.audience)+'</p>':'')+(item.content_draft?'<details><summary>Content draft</summary><p class="mf-campaign-content">'+esc(item.content_draft)+'</p></details>':'')+(item.measurement_plan?'<details><summary>Measurement plan</summary><p>'+esc(item.measurement_plan)+'</p></details>':'')+(item.review_notes?'<p class="help-note"><strong>Review notes:</strong> '+esc(item.review_notes)+'</p>':'')+edit+'<div class="record-actions">'+actions+archive+'</div>'+review+'</article>';
 }).join('')+'</div>':'<div class="empty"><strong>No campaigns yet</strong><p>Create a campaign brief to start an auditable draft and review lifecycle.</p></div>';
 return '<section class="panel" id="mf-marketing-panel"><div class="panel-head"><div><div class="panel-title">Campaign workspace</div><div class="panel-sub">Workspace-scoped briefs · independent review · no external publishing</div></div></div><div class="stat-strip">'+stat('Drafts',count('draft'),'✎')+stat('In review',count('in_review'),'◷')+stat('Approved',count('approved'),'✓')+stat('Changes requested',count('changes_requested'),'↺')+'</div>'+createForm+cards+'<p class="help-note">Approval means the internal brief passed review. It does not publish content, send email, upload audiences, spend ad budget, or connect a channel. Channel execution remains disabled.</p></section>';
}
const mfMarketingBaseDecorate=decorateDivision;
decorateDivision=function(){mfMarketingBaseDecorate();if(state.division==='marketing-studio'&&!document.getElementById('mf-marketing-panel')){const content=document.getElementById('content');if(content)content.insertAdjacentHTML('afterbegin','<section class="mf-marketing-hero"><div><span class="eyebrow">BRAND · CONTENT · CAMPAIGNS</span><h2>Make every message move the business forward.</h2><p>Shape the story, coordinate channels, and keep campaign decisions visible before anything goes public.</p><div class="mf-marketing-hero-meta"><span>01 · Define the brief</span><span>02 · Review together</span><span>03 · Prepare to launch</span></div></div><div class="mf-marketing-orbit"><span>Mi</span><i></i><b></b></div></section>'+mfMarketingCampaignPanel())}};
document.addEventListener('submit',async event=>{
 const create=event.target.closest('[data-mf-campaign-create]'),edit=event.target.closest('[data-mf-campaign-edit]'),form=create||edit;if(!form)return;
 event.preventDefault();const data=new FormData(form),channels=[...form.querySelectorAll('input[name="channels"]:checked')].map(input=>input.value);
 const body={name:data.get('name'),objective:data.get('objective'),audience:data.get('audience')||'',channels,content_draft:data.get('content_draft')||'',measurement_plan:data.get('measurement_plan')||''};
 try{if(create)await api('/marketing/campaigns',{method:'POST',body:JSON.stringify({workspace_id:state.workspace.id,...body})});else await api('/marketing/campaigns/'+encodeURIComponent(edit.dataset.mfCampaignEdit),{method:'PATCH',body:JSON.stringify(body)});await loadPage();toast(create?'Campaign draft saved.':'Campaign draft updated.')}catch(err){toast(err.message)}
});
document.addEventListener('click',async event=>{
 const submit=event.target.closest('[data-mf-campaign-submit]'),review=event.target.closest('[data-mf-campaign-review]'),archive=event.target.closest('[data-mf-campaign-archive]');
 try{if(submit){await api('/marketing/campaigns/'+encodeURIComponent(submit.dataset.mfCampaignSubmit)+'/submit',{method:'POST',body:JSON.stringify({})});await loadPage();toast('Campaign submitted for independent review.')}
 else if(review){const decision=review.dataset.decision,notes=prompt(decision==='approve'?'Optional approval notes:':'What changes are required?');if(notes===null)return;await api('/marketing/campaigns/'+encodeURIComponent(review.dataset.mfCampaignReview)+'/review',{method:'POST',body:JSON.stringify({decision,notes})});await loadPage();toast(decision==='approve'?'Campaign brief approved internally.':'Changes requested and recorded.')}
 else if(archive){if(!confirm('Archive this campaign record? It will remain in workspace history.'))return;await api('/marketing/campaigns/'+encodeURIComponent(archive.dataset.mfCampaignArchive)+'/archive',{method:'POST',body:JSON.stringify({})});await loadPage();toast('Campaign archived.')}}catch(err){toast(err.message)}
});


document.addEventListener('click',event=>{
 const edit=event.target.closest('[data-opportunity-edit]');
 if(edit)openModal('edit-opportunity',edit.dataset.opportunityEdit);
});
document.addEventListener('submit',async event=>{
 const form=event.target.closest('[data-opportunity-activity]');
 if(!form)return;
 event.preventDefault();
 const data=new FormData(form),id=form.dataset.opportunityActivity;
 try{
  await api(`/opportunities/${encodeURIComponent(id)}/activities`,{method:'POST',body:JSON.stringify({activity_type:data.get('activity_type'),subject:data.get('subject'),body:data.get('body')})});
  await loadPage();toast('Opportunity activity logged and audited.');
 }catch(err){toast(err.message)}
},true);
document.addEventListener('change',event=>{
 const select=event.target.closest('#mf-venture-business-select');
 if(select){state.ventureSelectedBusiness=select.value;render()}
});
document.addEventListener('submit',async event=>{
 const submitTarget=event.submitter||event.target;
 const createExperiment=submitTarget.closest('[data-mf-venture-experiment-create]');
 const updateExperiment=submitTarget.closest('[data-mf-venture-experiment-update]');
 const stageGate=submitTarget.closest('[data-mf-venture-stage-gate]');
 const form=createExperiment||updateExperiment||stageGate;
 if(!form)return;
 event.preventDefault();
 const data=new FormData(form);
 try{
  let successMessage='';
  if(createExperiment){
   const body={title:data.get('title'),hypothesis:data.get('hypothesis'),method:data.get('method'),success_criteria:data.get('success_criteria'),owner_user_id:data.get('owner_user_id')||null,due_date:data.get('due_date')||null};
   await api('/venture/assessments/'+encodeURIComponent(createExperiment.dataset.mfVentureExperimentCreate)+'/experiments',{method:'POST',body:JSON.stringify(body)});
   successMessage='Validation experiment added.';
  }else if(updateExperiment){
   const body={outcome:data.get('outcome'),result_notes:data.get('result_notes')};
   await api('/venture/experiments/'+encodeURIComponent(updateExperiment.dataset.mfVentureExperimentUpdate),{method:'PATCH',body:JSON.stringify(body)});
   successMessage='Experiment outcome and evidence saved.';
  }else{
   const body={proposed_business_stage:data.get('proposed_business_stage'),rationale:data.get('rationale'),evidence_ids:data.getAll('evidence_ids')};
   await api('/venture/assessments/'+encodeURIComponent(stageGate.dataset.mfVentureStageGate)+'/stage-gates',{method:'POST',body:JSON.stringify(body)});
   successMessage='Stage gate submitted with its evidence references for independent review.';
  }
  await loadPage();
  toast(successMessage);
 }catch(err){toast(err.message)}
},true);

document.addEventListener('click',async event=>{
 const saveEvidence=event.target.closest('[data-mf-venture-evidence-save]');
 const submitEvidence=event.target.closest('[data-mf-venture-evidence-submit]');
 const reviewEvidence=event.target.closest('[data-mf-venture-evidence-review]');
 if(!saveEvidence&&!submitEvidence&&!reviewEvidence)return;
 event.preventDefault();
 try{
  let successMessage='';
  if(saveEvidence){
   const evidenceForm=saveEvidence.closest('[data-mf-venture-evidence-create], [data-mf-venture-evidence-edit]');
   if(!evidenceForm)throw new Error('Evidence form could not be identified.');
   const read=name=>evidenceForm.querySelector('[name="'+name+'"]')?.value??'';
   const title=read('title').trim(),sourceName=read('source_name').trim(),summary=read('summary').trim();
   if(title.length<2||sourceName.length<2||summary.length<5){toast('Enter an evidence title, source name and meaningful summary.');return;}
   const provenance={capture_method:read('capture_method'),source_owner:read('source_owner'),consent_basis:read('consent_basis'),notes:read('provenance_notes')};
   const body={title,evidence_type:read('evidence_type'),source_name:sourceName,source_reference:read('source_reference'),source_url:read('source_url'),summary,experiment_id:read('experiment_id')||null,observed_at:read('observed_at')||null,checksum_sha256:read('checksum_sha256')||null,provenance};
   if(evidenceForm.dataset.mfVentureEvidenceCreate){
    await api('/venture/assessments/'+encodeURIComponent(evidenceForm.dataset.mfVentureEvidenceCreate)+'/evidence',{method:'POST',body:JSON.stringify(body)});
    successMessage='Evidence record created. Submit it for independent review when ready.';
   }else{
    await api('/venture/evidence/'+encodeURIComponent(evidenceForm.dataset.mfVentureEvidenceEdit),{method:'PATCH',body:JSON.stringify(body)});
    successMessage='Evidence draft updated.';
   }
  }else if(submitEvidence){
   await api('/venture/evidence/'+encodeURIComponent(submitEvidence.dataset.mfVentureEvidenceSubmit)+'/submit',{method:'POST'});
   successMessage='Evidence submitted for independent review.';
  }else{
   const decision=reviewEvidence.dataset.decision;
   const promptText=decision==='accepted'?'Explain why this evidence is accepted.':(decision==='rejected'?'Explain why this evidence is rejected.':'Explain what needs to change before acceptance.');
   const reason=(prompt(promptText)||'').trim();
   if(reason.length<5)return;
   await api('/venture/evidence/'+encodeURIComponent(reviewEvidence.dataset.mfVentureEvidenceReview)+'/review',{method:'POST',body:JSON.stringify({decision,reason})});
   successMessage='Evidence review recorded in the audit trail.';
  }
  await loadPage();
  toast(successMessage);
 }catch(err){toast(err.message)}
},true);


document.addEventListener('submit',async event=>{
 const form=event.target.closest('#mf-retention-hold-form');if(!form)return;
 event.preventDefault();const data=new FormData(form);
 const toIso=value=>value?new Date(value).toISOString():null;
 try{await api('/workspaces/'+encodeURIComponent(state.workspace.id)+'/retention-holds',{method:'POST',body:JSON.stringify({reason:data.get('reason'),reference:data.get('reference')||null,starts_at:toIso(data.get('starts_at')),ends_at:toIso(data.get('ends_at'))})});await loadPage();toast('Legal hold created and audited.')}
 catch(error){toast(error.message)}
},true);
document.addEventListener('click',async event=>{
 const button=event.target.closest('[data-mf-retention-release]');if(!button)return;
 if(!confirm('Release this workspace retention hold? The release will be recorded in the audit trail.'))return;
 try{await api('/workspaces/'+encodeURIComponent(state.workspace.id)+'/retention-holds/'+encodeURIComponent(button.dataset.mfRetentionRelease)+'/release',{method:'POST',body:JSON.stringify({release_note:''})});await loadPage();toast('Retention hold released and audited.')}
 catch(error){toast(error.message)}
});

boot();

/* AI Workforce command layer — workspace job and agent visibility. */
const mfAiWorkforceBaseDecorate=decorateDivision;
decorateDivision=function(){
 mfAiWorkforceBaseDecorate();
 if(state.division!=='ai-workforce'||document.getElementById('mf-ai-workforce-hero'))return;
 const content=document.getElementById('content');if(!content)return;
 const agents=state.agents||[],jobs=state.agentJobs||[];
 const active=agents.filter(agent=>agent.status==='active').length;
 const awaiting=jobs.filter(job=>job.status==='awaiting_approval').length;
 const running=jobs.filter(job=>job.status==='running').length;
 const completed=jobs.filter(job=>job.status==='succeeded').length;
 content.insertAdjacentHTML('afterbegin','<section class="mf-ai-workforce-hero" id="mf-ai-workforce-hero"><div><span class="eyebrow">INTELLIGENCE · COORDINATION · CONTROL</span><h2>Put every agent to work with clear boundaries.</h2><p>Manage specialist roles, route work through approvals, and inspect each job’s payload, lifecycle and audit trail.</p><div class="mf-ai-workforce-meta"><span>01 · Define roles</span><span>02 · Review requests</span><span>03 · Inspect outcomes</span></div></div><div class="mf-ai-workforce-mark"><span>Mi</span><small>AI<br>WORKFORCE</small></div></section><section class="mf-ai-workforce-metrics">'+stat('Active agents',active,'✦')+stat('Awaiting approval',awaiting,'◷')+stat('Running jobs',running,'↗')+stat('Succeeded jobs',completed,'✓')+'</section>');
};


/* People & Teams overview — role boundaries remain in Legal & Governance. */
const mfPeopleTeamsBaseDecorate=decorateDivision;
decorateDivision=function(){
 mfPeopleTeamsBaseDecorate();
 if(state.division!=='people-teams'||document.getElementById('mf-people-teams-hero'))return;
 const content=document.getElementById('content');if(!content)return;
 const members=state.members||[],teams=state.teams||[];
 const assignments=teams.reduce((total,team)=>total+(team.members||[]).length,0);
 const unassigned=members.filter(member=>!teams.some(team=>(team.members||[]).some(item=>item.user_id===member.id))).length;
 content.insertAdjacentHTML('afterbegin','<section class="mf-people-hero" id="mf-people-teams-hero"><div><span class="eyebrow">PEOPLE · TEAMS · RESPONSIBILITY</span><h2>Give every team a clear place in the plan.</h2><p>Organize workspace members around functions and responsibilities without confusing team titles with access permissions.</p><div class="mf-people-meta"><span>01 · Know the people</span><span>02 · Organize teams</span><span>03 · Clarify ownership</span></div></div><div class="mf-people-mark"><span>◎</span><small>PEOPLE<br>& TEAMS</small></div></section><section class="mf-people-metrics">'+stat('Workspace members',members.length,'♧')+stat('Teams',teams.length,'▦')+stat('Team assignments',assignments,'↗')+stat('Not assigned to a team',unassigned,'○')+'</section>');
};


/* Legal & Governance overview — decisions and preservation controls. */
const mfGovernanceBaseDecorate=decorateDivision;
decorateDivision=function(){
 mfGovernanceBaseDecorate();
 if(state.division!=='legal-governance'||document.getElementById('mf-governance-hero'))return;
 const content=document.getElementById('content');if(!content)return;
 const approvals=state.approvals||[],members=state.members||[],holds=state.retentionHolds||[];
 const pending=approvals.filter(item=>item.status==='pending').length;
 const activeHolds=holds.filter(item=>item.status==='active').length;
 const scheduled=holds.filter(item=>item.status==='scheduled').length;
 content.insertAdjacentHTML('afterbegin','<section class="mf-governance-hero" id="mf-governance-hero"><div><span class="eyebrow">TRUST · OVERSIGHT · ACCOUNTABILITY</span><h2>Make every important decision reviewable.</h2><p>Keep access, approvals, audit evidence and retention controls visible in one governance workspace.</p><div class="mf-governance-meta"><span>01 · Control access</span><span>02 · Review decisions</span><span>03 · Preserve evidence</span></div></div><div class="mf-governance-mark"><span>◇</span><small>LEGAL<br>& GOVERNANCE</small></div></section><section class="mf-governance-metrics">'+stat('Workspace members',members.length,'♧')+stat('Pending approvals',pending,'◷')+stat('Active holds',activeHolds,'⌑')+stat('Scheduled holds',scheduled,'↻')+'</section>');
};

/* Intelligence & Analytics and Automation Engine command headers. */
const mfPhase3BaseDecorate=decorateDivision;
decorateDivision=function(){
 mfPhase3BaseDecorate();
 const content=document.getElementById('content');if(!content)return;
 if(state.division==='intelligence-analytics'&&!document.getElementById('mf-analytics-hero')){
  const a=state.analytics||{},t=a.totals||{},attention=a.attention||{};
  content.insertAdjacentHTML('afterbegin','<section class="mf-analytics-hero" id="mf-analytics-hero"><div><span class="eyebrow">INSIGHT · SIGNAL · DECISION</span><h2>See the operating picture without guessing.</h2><p>Bring workspace activity, workload pressure and portfolio movement into one source-grounded snapshot.</p><div class="mf-phase3-meta"><span>01 · Read activity</span><span>02 · Spot attention</span><span>03 · Choose the next move</span></div></div><div class="mf-phase3-mark"><span>◉</span><small>INTELLIGENCE<br>& ANALYTICS</small></div></section><section class="mf-phase3-metrics">'+stat('Businesses',t.businesses||0,'◇')+stat('Open tasks',t.open_tasks||0,'▦')+stat('Active projects',t.active_projects||0,'▤')+stat('Pending approvals',t.pending_approvals||0,'◷')+'</section><div class="mf-analytics-note">Attention indicators: '+Number(attention.overdue_tasks||0)+' overdue tasks · '+Number(attention.overdue_follow_ups||0)+' overdue follow-ups. Counts describe recorded activity, not financial performance.</div>');
 }
 if(state.division==='automation-engine'&&!document.getElementById('mf-automation-hero')){
  const workflows=state.automationWorkflows||[],runs=state.automationRuns||[],events=state.automationEvents||[];
  const awaiting=runs.filter(run=>run.status==='awaiting_approval').length;
  const published=workflows.filter(workflow=>workflow.version_state==='published').length;
  const dead=events.filter(event=>event.status==='dead_letter').length;
  content.insertAdjacentHTML('afterbegin','<section class="mf-automation-hero" id="mf-automation-hero"><div><span class="eyebrow">TRIGGERS · WORKFLOWS · APPROVALS</span><h2>Coordinate the work. Keep execution under control.</h2><p>Define versioned workflows, inspect run requests, and manage the event outbox with explicit review boundaries.</p><div class="mf-phase3-meta"><span>01 · Define a workflow</span><span>02 · Review the run</span><span>03 · Inspect the outbox</span></div></div><div class="mf-phase3-mark"><span>↻</span><small>AUTOMATION<br>ENGINE</small></div></section><section class="mf-phase3-metrics">'+stat('Workflows',workflows.length,'⌘')+stat('Published versions',published,'✓')+stat('Awaiting approval',awaiting,'◷')+stat('Dead-letter events',dead,'!')+'</section>');
 }
};


/* Venture Studio evidence and stage-gate overview. */
const mfVenturePhase4BaseDecorate=decorateDivision;
decorateDivision=function(){
 mfVenturePhase4BaseDecorate();
 if(state.division!=='venture-studio'||document.getElementById('mf-venture-hero'))return;
 const content=document.getElementById('content');if(!content)return;
 const businesses=state.businesses||[],assessments=state.ventureAssessments||[];
 const experiments=assessments.reduce((total,item)=>total+(item.experiments||[]).length,0);
 const pending=assessments.reduce((total,item)=>total+(item.stage_gate_requests||[]).filter(gate=>gate.status==='pending').length,0);
 const evidence=assessments.filter(item=>String(item.evidence_summary||'').trim()).length;
 content.insertAdjacentHTML('afterbegin','<section class="mf-venture-hero" id="mf-venture-hero"><div><span class="eyebrow">IDEAS · EVIDENCE · VALIDATION</span><h2>Build ventures on evidence, not assumptions.</h2><p>Capture the customer problem, test the hypothesis, preserve experiment results, and move stages through independent review.</p><div class="mf-venture-meta"><span>01 · Frame the problem</span><span>02 · Run an experiment</span><span>03 · Review the evidence</span></div></div><div class="mf-venture-mark"><span>✦</span><small>VENTURE<br>STUDIO</small></div></section><section class="mf-venture-metrics">'+stat('Business records',businesses.length,'◇')+stat('Validation briefs',assessments.length,'▤')+stat('Experiments',experiments,'⌁')+stat('Stage gates pending',pending,'◷')+'</section><div class="mf-venture-evidence-note">'+evidence+' validation brief(s) currently contain an evidence summary. Team-entered evidence is not independently verified by the platform.</div>');
};
