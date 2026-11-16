'use strict';

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
  leaf:'M5 19C3 7 10 3 21 3c0 11-4 18-12 16M5 21l10-10',
  inbox:'M4 4h16l2 12v4H2v-4L4 4Zm-2 12h6l2 3h4l2-3h6',
  book:'M4 4h7a3 3 0 0 1 3 3v14a4 4 0 0 0-4-2H3V4h1Zm10 3a3 3 0 0 1 3-3h4v15h-3a4 4 0 0 0-4 2',
  task:'M9 5h10v16H3V5h2m3-2h6v5H8V3m0 11 3 3 5-6',
  star:'m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9L12 3Z',
  archive:'M3 3h18v5H3V3Zm2 5v13h14V8M9 12h6',
  chart:'M4 3v18h18M8 16v-5m5 5V6m5 10V9',
  search:'M10.8 18a7.2 7.2 0 1 0 0-14.4 7.2 7.2 0 0 0 0 14.4Zm5.3-2 5 5',
  plus:'M12 5v14M5 12h14',
  settings:'M10 3h4l1 3 3 1 3-1 2 4-2 2v3l2 2-2 4-3-1-3 1-1 2h-4l-1-2-3-1-3 1-2-4 2-2v-3l-2-2 2-4 3 1 3-1 1-3Zm2 6a4 4 0 1 0 0 8 4 4 0 0 0 0-8',
  help:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Zm-3-14a3 3 0 1 1 5 2c-2 1-2 2-2 3m0 4h.01',
  check:'m5 12 4 4L19 6',
  clock:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Zm0-16v6l4 2',
  calendar:'M4 5h16v16H4V5Zm3-3v6m10-6v6M4 10h16M8 14h2m4 0h2m-8 4h2',
  spark:'m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Zm7-2v4m-2-2h4',
  grid:'M3 3h7v7H3V3Zm11 0h7v7h-7V3ZM3 14h7v7H3v-7Zm11 0h7v7h-7v-7',
  list:'M8 5h13M8 12h13M8 19h13M3 5h.01M3 12h.01M3 19h.01',
  arrow:'M4 12h16m-6-6 6 6-6 6',
  close:'m6 6 12 12M6 18 18 6',
  link:'M10 14a5 5 0 0 0 7 0l4-4a5 5 0 0 0-7-7l-2 2m2 5a5 5 0 0 0-7 0l-4 4a5 5 0 0 0 7 7l2-2',
  file:'M5 3h9l5 5v13H5V3Zm9 0v6h5M8 13h8m-8 4h6',
  image:'M3 3h18v18H3V3Zm0 14 6-6 4 4 3-3 5 5M16 7h.01',
  download:'M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5',
  trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
  undo:'M3 10h11a7 7 0 0 1 0 14M3 10l5-5m-5 5 5 5',
  rss:'M4 4a16 16 0 0 1 16 16M4 11a9 9 0 0 1 9 9M4 19h.01',
  menu:'M4 6h16M4 12h16M4 18h16',
  trophy:'M7 3h10v7a5 5 0 0 1-10 0V3Zm0 2H3v3a4 4 0 0 0 4 4m10-7h4v3a4 4 0 0 1-4 4m-5 3v6m-4 0h8',
  mic:'M9 5a3 3 0 0 1 6 0v8a3 3 0 0 1-6 0V5Zm-3 6v2a6 6 0 0 0 12 0v-2m-6 8v3m-3 0h6',
  flag:'M5 22V3m0 0c5-4 9 4 15 0v11c-6 4-10-4-15 0',
  external:'M14 3h7v7m0-7L10 14M10 3H3v18h18v-7',
  shield:'m12 2 9 4v6c0 5-5 9-9 10-4-1-9-5-9-10V6l9-4Zm-4 10 3 3 5-6',
  edit:'m3 17 12-12 4 4L7 21H3v-4Zm12-12 2-2 4 4-2 2',
};
const icon = name => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name] || paths.file}"/></svg>`;
const CAT = {'比赛':['#b68b54','#fbf2e7','trophy'],'讲座':['#7e83b1','#f0eff9','mic'],'活动':['#6a9b86','#edf6f0','flag'],'课程':['#7195b5','#edf3f8','book'],'其他':['#8d999e','#f0f3f4','file']};
const STATUS = {pending:'待处理',processed:'已处理',archived:'已归档'};
const state = {items:[],trash:[],tasks:[],settings:{},view:'inbox',category:'',q:'',matches:null,tab:'all',sort:'latest',source:'all',layout:'grid',selected:new Set(),reader:null,readerNotes:new Map(),capture:null,rss:[],ask:null,loading:false};
const modal = $('#modal'), reader = $('#reader');
let searchTimer;
let searchVersion=0;

async function api(path, data) {
  const response = await fetch(path, data === undefined ? {cache:'no-store'} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  let result;
  try { result = await response.json(); } catch { throw new Error('服务器响应异常，请检查服务是否仍在运行'); }
  if (!response.ok) { const error = new Error(result.error || '请求未完成'); error.status=response.status; error.data=result; throw error; }
  return result;
}
function toastHost(){
  // A modal dialog occupies the browser's top layer; body toasts sit behind it.
  const dialog=modal.open?modal:reader.open?reader:null;
  let host=dialog?$('.dialog-toasts',dialog):$('#toasts');
  if(!host){host=document.createElement('div');host.className='dialog-toasts';host.setAttribute('role','status');host.setAttribute('aria-live','polite');dialog.append(host);}
  return host;
}
function moveReminderToasts(){const nodes=$$('.reminder-toast');if(nodes.length){const host=toastHost();nodes.forEach(node=>host.append(node));}}
function toast(message, type='', undo=null, duration=undo?10000:6500) {
  const node=document.createElement('div'); node.className='toast '+type;
  const span=document.createElement('span'); span.textContent=message; node.append(span);
  if (undo) { const b=document.createElement('button');b.textContent='撤销';b.onclick=async()=>{try{await undo();node.remove();}catch(e){toast(e.message,'error');}};node.append(b); }
  const host=toastHost();host.append(node);if(duration)setTimeout(()=>{node.remove();if(host.classList.contains('dialog-toasts')&&!host.children.length)host.remove();},duration);return node;
}
function dateShort(value, withTime=true) {
  if(!value)return '未设时间'; const d=new Date(value);if(!Number.isFinite(+d))return '时间待核对';
  return new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'numeric',day:'numeric',...(withTime?{hour:'2-digit',minute:'2-digit',hour12:false}:{})}).format(d);
}
function localInput(value) {
  if(!value)return '';const d=new Date(value);if(!Number.isFinite(+d))return '';
  return new Date(+d+8*3600000).toISOString().slice(0,16);
}
function fromInput(value) { return value ? new Date(value+':00+08:00').toISOString() : null; }
function relative(value) { const days=Math.floor((Date.now()-new Date(value))/86400000);return days<1?'今天收集':days===1?'昨天收集':`${days} 天前收集`; }
function categoryTag(category) { const [c,b,i]=CAT[category]||CAT['其他'];return `<span class="category" style="--cat:${c};--cat-bg:${b}">${icon(i)}${esc(category)}</span>`; }
function empty(title,desc,action='capture',label='收集第一条信息',ico='inbox') { return `<div class="empty"><div class="empty-icon">${icon(ico)}</div><h3>${esc(title)}</h3><p>${esc(desc)}</p>${action?`<button class="btn primary" data-action="${action}">${icon('plus')}${esc(label)}</button>`:''}</div>`; }

async function load() {
  const [items,tasks,settings,trash]=await Promise.all([api('/api/items'),api('/api/tasks'),api('/api/ai-status'),api('/api/items?deleted=1')]);
  state.items=items.items;state.tasks=tasks.tasks;state.settings=settings;state.trash=trash.items;
  if(state.q)state.matches=new Set((await api('/api/items?q='+encodeURIComponent(state.q)+'&deleted='+(state.view==='trash'?'1':'0'))).items.map(i=>i.id));
  for(const id of state.selected)if(!state.items.some(i=>i.id===id))state.selected.delete(id);
  render();
}
function buildShell() {
  $('#app').innerHTML=`<div class="shell"><button class="mobile-shade" aria-label="关闭导航" data-action="menu"></button><aside class="sidebar" aria-label="主导航"><div class="brand"><span class="brand-mark">${icon('leaf')}</span><div><strong>拾页</strong><span class="en">CAMPUS INBOX</span></div></div><div class="side-title">我的空间</div><nav id="main-nav"></nav><div class="side-title">校园分类</div><nav id="category-nav"></nav><div class="sidebar-foot"><button class="nav" data-action="settings">${icon('settings')}设置与工具</button><button class="nav" data-action="help">${icon('help')}使用指南</button><button class="nav" data-action="logout">${icon('external')}退出登录</button><div class="workspace-badge"><span class="avatar">我</span><div><div style="font-size:12px">${esc(state.user?.name||'我的空间')}</div><span class="small muted"><span class="status-dot"></span>个人资料独立保存</span></div></div></div></aside><div class="stage"><header class="topbar"><button class="icon-btn mobile-menu" aria-label="展开导航" data-action="menu">${icon('menu')}</button><label class="search-wrap">${icon('search')}<input id="search" type="search" maxlength="200" autocomplete="off" aria-label="全文搜索" placeholder="搜索标题、正文、标签与笔记…"><span class="kbd">/</span></label><div class="top-actions"><span class="top-date">${new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'long',day:'numeric',weekday:'short'}).format(new Date())}</span><button class="icon-btn" aria-label="AI 资料问答" data-action="ask">${icon('spark')}</button><button class="btn primary" data-action="capture">${icon('plus')}收集信息</button></div></header><main id="main" class="page" tabindex="-1"></main></div></div>`;
  $('#search').value=state.q;
  $('#search').addEventListener('input', event=>{
    state.q=event.target.value;clearTimeout(searchTimer);const version=++searchVersion;
    searchTimer=setTimeout(async()=>{try{const matches=state.q?new Set((await api('/api/items?q='+encodeURIComponent(state.q)+'&deleted='+(state.view==='trash'?'1':'0'))).items.map(i=>i.id)):null;if(version!==searchVersion)return;state.matches=matches;renderContent();}catch(e){toast(e.message,'error');}},200);
  });
}
function render() { if(!$('#main'))buildShell();renderNav();renderContent();syncNavigation(); }
function syncNavigation(){const mobile=matchMedia('(max-width:700px)').matches,open=$('.shell')?.classList.contains('nav-open');if(!$('.sidebar'))return;$('.sidebar').inert=mobile&&!open;$('.stage').inert=mobile&&open;}
matchMedia('(max-width:700px)').addEventListener('change',syncNavigation);
function renderNav() {
  const navs=[['inbox','inbox','信息收件箱',state.items.filter(i=>i.status==='pending').length],['tasks','task','行动待办',state.tasks.filter(t=>!t.done).length],['all','book','全部资料',null],['starred','star','我的收藏',null],['archived','archive','归档资料',null],['stats','chart','数据概览',null]];
  $('#main-nav').innerHTML=navs.map(([v,ico,label,count])=>`<button class="nav ${state.view===v&&!state.category?'active':''}" data-action="navigate" data-view="${v}">${icon(ico)}${label}${count!==null?`<span class="count">${count}</span>`:''}</button>`).join('');
  $('#category-nav').innerHTML=Object.entries(CAT).map(([cat,[c]])=>`<button class="nav ${state.category===cat?'active':''}" data-action="category" data-category="${esc(cat)}"><span class="dot" style="--cat:${c}"></span>${esc(cat)}<span class="small muted" style="margin-left:auto">${state.items.filter(i=>i.category===cat&&i.status!=='archived').length}</span></button>`).join('');
}
function heading(title,subtitle,eyebrow='YOUR CAMPUS, IN ORDER',extra='') { return `<div class="page-heading"><div><span class="eyebrow">${eyebrow}</span><h1>${esc(title)}</h1><p>${esc(subtitle)}</p></div>${extra}</div>`; }
function renderContent() {
  if(state.view==='tasks'){renderTasks();return;}if(state.view==='stats'){renderStats();return;}
  const headings={inbox:['信息收件箱','把值得关注的校园信息，变成有条理的下一步。'],all:['全部资料','你收集过的每一条信息，都能在这里找到。'],starred:['我的收藏','给重要的信息留一个位置。'],archived:['归档资料','告一段落的信息，随时可以重新找回。'],trash:['回收站','移入回收站的资料及其待办仍然保留，恢复后可以继续使用。']};
  const [title,sub]=state.category?[state.category+' · 校园分类','聚焦你关心的一类校园信息。']:headings[state.view]||headings.inbox;
  const isHome=state.view==='inbox'&&!state.category&&!state.q;
  const items=filteredItems();
  $('#main').innerHTML=heading(title,sub,'YOUR CAMPUS, IN ORDER',`<button class="btn" data-action="${state.view==='trash'?'navigate':'ask'}" ${state.view==='trash'?'data-view="inbox"':''}>${icon(state.view==='trash'?'inbox':'spark')}${state.view==='trash'?'返回收件箱':'问问拾页 AI'}</button>`)+
    `<div class="dashboard-layout"><section class="main-column">${isHome?hero()+statsStrip():''}${isHome?'<div class="section-head"><h2>最近收集</h2><span class="muted">让信息各就其位</span></div>':''}
    <div class="tabs" role="tablist" aria-label="状态筛选">${[['all','全部'],['pending','待处理'],['processed','已处理']].map(([v,l])=>`<button role="tab" aria-selected="${state.tab===v}" class="tab ${state.tab===v?'active':''}" data-action="tab" data-tab="${v}">${l}${v==='pending'?`<span>${baseItems().filter(i=>i.status==='pending').length}</span>`:''}</button>`).join('')}<div class="view-tools"><button class="icon-btn ${state.layout==='grid'?'active':''}" aria-label="卡片视图" aria-pressed="${state.layout==='grid'}" data-action="layout" data-layout="grid">${icon('grid')}</button><button class="icon-btn ${state.layout==='list'?'active':''}" aria-label="列表视图" aria-pressed="${state.layout==='list'}" data-action="layout" data-layout="list">${icon('list')}</button></div></div>
    <div class="filter-line"><select id="source-filter" aria-label="按来源筛选"><option value="all">全部来源</option>${[...new Set(baseItems().map(i=>i.source))].map(s=>`<option ${state.source===s?'selected':''} value="${esc(s)}">${esc(s)}</option>`).join('')}</select><select id="sort" aria-label="排序"><option value="latest" ${state.sort==='latest'?'selected':''}>最近收集优先</option><option value="deadline" ${state.sort==='deadline'?'selected':''}>临近截止优先</option><option value="title" ${state.sort==='title'?'selected':''}>按标题排序</option></select><span class="result-count">${state.q?'搜索结果 · ':''}${items.length} 条资料</span></div>
    <div class="cards ${state.layout==='list'?'list':''}">${items.length?items.map(card).join(''):empty(state.q?'没有找到相关资料':state.items.length||state.trash.length?'这里暂时没有资料':'给校园信息一个落脚处',state.q?'试试活动名、正文中的关键词，或减少筛选条件。':'粘贴一条群通知、保存一个网页，或从演示资料开始体验完整流程。',state.q||state.view==='trash'?'':state.items.length?'capture':'demo',state.items.length?'收集信息':'载入演示资料')}</div>
    ${state.selected.size?`<div class="batch-bar"><span>已选择 ${state.selected.size} 条</span><button class="btn" data-action="batch-processed">${icon('check')}标记已处理</button><button class="btn" data-action="batch-archive">${icon('archive')}归档</button><button class="btn push" data-action="clear-selection">取消选择</button></div>`:''}</section><aside class="aside">${aside()}</aside></div>`;
  $('#sort').onchange=e=>{state.sort=e.target.value;renderContent();};$('#source-filter').onchange=e=>{state.source=e.target.value;renderContent();};
}
function baseItems(){
  let items=state.view==='trash'?state.trash:state.items;
  if(state.category)return items.filter(i=>i.category===state.category&&i.status!=='archived');
  if(state.view==='inbox')return state.q?items:items.filter(i=>i.status!=='archived');
  if(state.view==='starred')return items.filter(i=>i.starred);
  if(state.view==='archived')return items.filter(i=>i.status==='archived');
  return items;
}
function filteredItems(){
  let items=baseItems().filter(i=>(state.tab==='all'||i.status===state.tab)&&(state.source==='all'||state.source===i.source)&&(!state.q||state.matches?.has(i.id)));
  if(state.sort==='deadline')items.sort((a,b)=>(nextTask(a.id)?.due_at||'9999').localeCompare(nextTask(b.id)?.due_at||'9999'));
  if(state.sort==='title')items.sort((a,b)=>a.title.localeCompare(b.title,'zh-CN'));
  return items;
}
function nextTask(id){return state.tasks.find(t=>t.item_id===id&&!t.done&&t.due_at);}
function hero(){return `<div class="hero"><div class="hero-copy"><span class="eyebrow">LESS NOISE. MORE CLARITY.</span><h2>留住信息，腾出注意力。</h2><p>群里的通知、网页里的机会、海报上的灵感。<br>收进拾页，让每一条信息都有下一步。</p><button class="btn" data-action="capture">开始收集 ${icon('arrow')}</button></div><svg class="hero-art" viewBox="0 0 200 160" aria-hidden="true"><circle cx="111" cy="83" r="68" fill="#dcece3"/><g transform="rotate(13 108 75)"><rect x="67" y="21" width="98" height="114" rx="11" fill="#bdd5c5"/></g><g transform="rotate(-10 100 80)"><rect x="44" y="22" width="104" height="121" rx="11" fill="#fff" stroke="#d7e6dc"/><rect x="58" y="38" width="35" height="8" rx="4" fill="#d6e9dd"/><rect x="58" y="58" width="73" height="5" rx="2" fill="#dce5df"/><rect x="58" y="70" width="64" height="5" rx="2" fill="#e6ece7"/><rect x="58" y="82" width="71" height="5" rx="2" fill="#e6ece7"/><rect x="58" y="105" width="43" height="17" rx="5" fill="#eaf4ed"/><path d="m64 113 3 3 5-6" fill="none" stroke="#90b19d" stroke-width="2"/><path d="M79 113h15" stroke="#a8c2b2" stroke-width="2"/></g><circle cx="151" cy="118" r="20" fill="#efc496"/><path d="m141 118 7 7 13-15" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/><path d="M35 32v10m-5-5h10M172 52v8m-4-4h8" stroke="#a7c6b4" stroke-width="2" stroke-linecap="round"/></svg></div>`;}
function statsStrip(){
  const upcoming=state.tasks.filter(t=>!t.done&&t.due_at&&new Date(t.due_at)>=new Date()&&new Date(t.due_at)-Date.now()<=7*86400000).length;
  return `<div class="stats-strip">${[[state.items.filter(i=>i.status==='pending').length,'等待处理','inbox'],[upcoming,'七天内截止','clock'],[state.items.filter(i=>i.starred).length,'重要收藏','star'],[state.items.filter(i=>i.status==='archived').length,'已经归档','archive']].map(([n,l,i])=>`<div class="stat-box"><div><span class="stat-label">${l}</span><strong>${n}</strong></div><span class="stat-icon">${icon(i)}</span></div>`).join('')}</div>`;
}
function card(item){
  const task=nextTask(item.id), overdue=task&&new Date(task.due_at)<new Date();
  const summary=item.analysis?.summary||item.content.replace(/\s+/g,' ').slice(0,190);
  return `<article class="info-card ${state.selected.has(item.id)?'selected':''}" data-id="${item.id}"><div class="card-meta">${state.view!=='trash'?`<input class="check-select" type="checkbox" data-select="${item.id}" aria-label="选择 ${esc(item.title)}" ${state.selected.has(item.id)?'checked':''}>`:''}${categoryTag(item.category)}${item.demo?'<span class="demo-chip">演示</span>':''}<span class="small">${esc(relative(item.created_at))}</span><button class="icon-btn ${item.starred?'starred':''}" aria-label="${item.starred?'取消收藏':'收藏'} ${esc(item.title)}" data-action="star" data-id="${item.id}">${icon('star')}</button></div><button class="card-title" data-action="read" data-id="${item.id}">${esc(item.title)}</button><p class="card-summary">${esc(summary)}</p><div class="card-tags">${item.tags.slice(0,3).map(t=>`<span class="tag"># ${esc(t)}</span>`).join('')}${item.analysis?.provider==='openai'?'<span class="tag" style="color:#7b92ac">AI 已整理</span>':''}</div><div class="card-bottom">${icon(task?'clock':'link')}<span class="${task?(overdue?'overdue':'deadline'):''}">${task?esc(dateShort(task.due_at))+' 截止':esc(item.source)}</span><span class="state ${item.status}">${icon(item.status==='pending'?'clock':'check')}${STATUS[item.status]}</span></div></article>`;
}
function miniCalendar(){
  const now=new Date(), year=now.getFullYear(),month=now.getMonth(),first=(new Date(year,month,1).getDay()+6)%7,days=new Date(year,month+1,0).getDate();
  const taskDays=new Set(state.tasks.filter(t=>!t.done&&t.due_at).map(t=>new Date(t.due_at)).filter(d=>d.getFullYear()===year&&d.getMonth()===month).map(d=>d.getDate()));
  return `<div class="mini-calendar">${['一','二','三','四','五','六','日'].map(d=>`<span>${d}</span>`).join('')}${Array.from({length:first},()=>'<span></span>').join('')}${Array.from({length:days},(_,i)=>`<span class="${i+1===now.getDate()?'today':taskDays.has(i+1)?'has-task':''}">${i+1}</span>`).join('')}</div>`;
}
function aside(){
  const tasks=state.tasks.filter(t=>!t.done).slice(0,3),done=state.tasks.filter(t=>t.done).length,ratio=state.tasks.length?Math.round(done/state.tasks.length*100):0;
  return `<section class="widget"><div class="widget-head"><h2>${new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'long'}).format(new Date())}</h2>${icon('calendar')}</div>${miniCalendar()}<div class="widget-head" style="margin-bottom:4px"><h2>接下来要做</h2><button data-action="navigate" data-view="tasks">查看全部</button></div>${tasks.length?tasks.map(t=>`<div class="task-mini"><button class="task-tick" aria-label="完成 ${esc(t.title)}" data-action="task-done" data-id="${t.id}"></button><div><button class="task-name" data-action="read" data-id="${t.item_id}">${esc(t.title)}</button><div class="small">${esc(t.item_title.slice(0,23))}</div><span class="time ${t.due_at&&new Date(t.due_at)<new Date()?'overdue':''}">${t.due_at?dateShort(t.due_at):'尚未设定截止时间'}</span></div></div>`).join(''):'<p class="small muted" style="margin-top:18px">暂时没有待办，给自己留一点从容。</p>'}<div class="widget-footer"><button data-action="navigate" data-view="tasks">打开行动待办 ${icon('arrow')}</button></div></section><section class="widget ai-widget"><div class="ai-orb">${icon('spark')}</div><h3>信息太多？问问拾页。</h3><p>“比赛需要提交什么材料？”<br>从你的资料里找答案，每个回答都能追溯来源。</p><button class="btn" data-action="ask">${icon('spark')}开始资料问答</button></section><section class="widget progress-widget"><div class="widget-head"><h2>行动进度</h2><span class="small muted">${ratio}%</span></div><div class="progress-track"><div class="progress-fill" style="width:${ratio}%"></div></div><div class="small muted">已完成 ${done} / ${state.tasks.length} 项待办</div></section><p class="aside-note">${icon('shield')}安静地收集，从容地行动。<br>资料保存在你的账号空间，主动调用 AI 时才发送相关内容。</p>`;
}

function renderTasks(){
  const query=state.q.trim().toLowerCase();
  const tasks=state.tasks.filter(t=>!query||state.matches?.has(t.item_id)||query.split(/\s+/).every(term=>(t.title+' '+t.item_title).toLowerCase().includes(term)));
  const now=Date.now(),beijing=new Date(now+8*3600000),end=new Date(Date.UTC(beijing.getUTCFullYear(),beijing.getUTCMonth(),beijing.getUTCDate()+1)-8*3600000-1);
  const groups=[['overdue','已过截止时间',t=>!t.done&&t.due_at&&+new Date(t.due_at)<now],['today','今天截止',t=>!t.done&&t.due_at&&+new Date(t.due_at)>=now&&+new Date(t.due_at)<=+end],['next','接下来',t=>!t.done&&t.due_at&&+new Date(t.due_at)>+end],['unscheduled','未设置时间',t=>!t.done&&!t.due_at],['done','已经完成',t=>t.done]];
  $('#main').innerHTML=heading('行动待办','把“看到了”变成“做到了”。所有时间均按北京时间显示。','FROM INFORMATION TO ACTION',`<a class="btn" href="/api/calendar" download>${icon('calendar')}导出日历</a>`)+
  `<div class="dashboard-layout"><section>${query?`<p class="small muted" role="status">搜索结果 · ${tasks.length} 项待办；同时匹配待办标题及关联通知的标题、正文、标签、笔记与整理结果。</p>`:''}${tasks.length?groups.map(([key,label,filter])=>{const rows=tasks.filter(filter);return rows.length?`<div class="task-group ${key}">${icon(key==='done'?'check':'clock')}${label}<span class="muted">${rows.length}</span></div>${rows.map(t=>`<article class="task-row ${t.done?'done':''}"><button class="task-tick ${t.done?'done':''}" aria-label="${t.done?'重新打开':'完成'} ${esc(t.title)}" data-action="task-done" data-id="${t.id}">${t.done?icon('check'):''}</button><div class="task-content"><h3>${esc(t.title)}</h3><p>${esc(t.item_title)}</p></div><span class="task-date ${key==='overdue'?'overdue':''}">${t.due_at?dateShort(t.due_at):'时间待确认'}</span><button class="btn" data-action="read" data-id="${t.item_id}">查看通知</button></article>`).join('')}`:'';}).join(''):query?empty('没有找到相关待办','试试待办名称、通知正文或笔记中的关键词，或清空搜索查看全部待办。',''):empty('下一步，从一条通知开始','在阅读页手动添加待办，或先让 AI 提取，再核对时间后加入行动列表。')}
  <div class="notice" style="margin-top:25px">页内提醒仅在拾页网页运行时显示，无需系统通知权限。可在“设置与工具”中开启或关闭。</div></section><aside class="aside">${aside()}</aside></div>`;
}
function renderStats(){
  const items=state.items, total=items.length;
  const last7=Array.from({length:7},(_,i)=>{const date=new Date(Date.now()-(6-i)*86400000);const key=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai'}).format(date);return {label:dateShort(date,false),count:items.filter(x=>x.created_at.startsWith(key)).length};});
  const peak=Math.max(1,...last7.map(x=>x.count));
  $('#main').innerHTML=heading('数据概览','看看信息的去向，也看看行动的进展。','A LITTLE MORE CLARITY')+statsStrip()+`<div class="analysis-grid"><section class="chart-box"><h2>资料分类分布</h2>${Object.entries(CAT).map(([cat,[c]])=>{const n=items.filter(i=>i.category===cat).length;return `<div class="bar-row"><span>${cat}</span><div class="bar-track"><div class="bar-fill" style="width:${total?n/total*100:0}%;background:${c}"></div></div><span class="muted">${n} 条</span></div>`;}).join('')}<p class="metric-note">共 ${total} 条资料 · 不含回收站</p></section><section class="chart-box"><h2>最近 7 天收集情况</h2><div class="week-chart" role="img" aria-label="${esc(last7.map(x=>x.label+' '+x.count+'条').join('，'))}">${last7.map(x=>`<div class="week-col"><span>${x.count}</span><div class="week-bar" style="height:${x.count/peak*100}px"></div><span>${x.label}</span></div>`).join('')}</div><p class="metric-note">按北京时间的资料收集日期统计</p></section><section class="chart-box"><h2>处理状态</h2>${Object.entries(STATUS).map(([key,label])=>{const n=items.filter(i=>i.status===key).length;return `<div class="bar-row"><span>${label}</span><div class="bar-track"><div class="bar-fill" style="width:${total?n/total*100:0}%"></div></div><span class="muted">${n} 条</span></div>`;}).join('')}</section><section class="chart-box"><h2>AI 整理覆盖</h2><div style="font-size:38px;font-weight:600;color:var(--teal)">${items.filter(i=>i.analysis?.provider==='openai').length}<span style="font-size:13px;font-weight:400;color:var(--muted)"> / ${total} 条资料</span></div><p class="metric-note">仅统计实际获得 OpenAI 整理结果的资料，规则提取不计入。${items.filter(i=>i.demo).length} 条为合成演示资料。</p></section></div><div class="help-card"><h2>信息最终要落到行动上</h2><p>当前有 ${state.tasks.filter(t=>!t.done).length} 项未完成待办，${state.tasks.filter(t=>t.done).length} 项已经完成。统计只描述本机资料，不作为产品效果或真实用户使用数据。</p></div>`;
}

function openModal(title,subtitle,body){$('#toasts').append(...$$('.reminder-toast',modal));modal.innerHTML=`<div class="modal-head"><div><h2 id="modal-title">${esc(title)}</h2>${subtitle?`<p>${esc(subtitle)}</p>`:''}</div><button class="icon-btn" data-action="close-modal" aria-label="关闭窗口">${icon('close')}</button></div><div class="modal-body">${body}</div>`;if(!modal.open)modal.showModal();moveReminderToasts();}
function freshCapture(mode='text',preset={}){return {mode,title:'',content:'',source:'手动收集',url:'',category:'其他',tags:'',analysis:null,image:null,allow_duplicate:false,...preset};}
function capture(mode='text',preset={}) {if(mode==='text'&&!Object.keys(preset).length&&state.capture&&(state.capture.title||state.capture.content||state.capture.image)){renderCapture();toast('已恢复本次未保存的收集草稿');return;}state.capture=freshCapture(mode,preset);renderCapture();}
function lockCaptureControls(){if(!modal.open)return;$$('form[data-form="capture"] input,form[data-form="capture"] textarea,form[data-form="capture"] select,form[data-form="capture"] button,.modal-tabs button,[data-action="clear-capture"],#rss-url,[data-rss],[data-action="fetch-rss"],[data-action="import-rss"]',modal).forEach(el=>el.disabled=!!state.captureBusy);}
function captureTools(){
  const close=$('[data-action="close-modal"]',modal),actions=document.createElement('div');actions.className='capture-head-actions';
  actions.innerHTML=`<button class="btn" type="button" data-action="clear-capture" title="仅清空本次未保存草稿，已保存资料不变">${icon('trash')}清空草稿</button>`;
  close.replaceWith(actions);actions.append(close);lockCaptureControls();
}
function clearCapture(){
  if(state.captureBusy)return;
  collectCapture();if(state.capture.mode==='rss')state.capture.url=$('#rss-url',modal)?.value||'';
  const previous=structuredClone(state.capture),rss=state.rss,selected=$$('[data-rss]:checked',modal).map(el=>el.dataset.rss),owner=state.user.id;
  state.capture=freshCapture(previous.mode);state.rss=[];const cleared=state.capture,blank=JSON.stringify(cleared);
  renderCapture();($('#capture-url',modal)||$('#rss-url',modal)||$('#capture-title',modal))?.focus();
  toast('已清空本次草稿，已保存资料不变','',async()=>{
    if(state.user?.id!==owner)throw new Error('请回到原账号撤销');
    collectCapture();if(state.capture?.mode==='rss'&&$('#rss-url',modal))state.capture.url=$('#rss-url',modal).value;
    if(state.capture!==cleared||JSON.stringify(state.capture)!==blank)throw new Error('当前草稿已修改，为保留新内容，无法撤销清空');
    state.capture=previous;state.rss=rss;renderCapture();$$('[data-rss]',modal).forEach(el=>el.checked=selected.includes(el.dataset.rss));
  });
}
function collectCapture(){
  const form=$('[data-form="capture"]',modal);if(!form)return;
  for(const key of ['title','content','source','url','category','tags']){const el=form.elements.namedItem(key);if(el)state.capture[key]=el.value;}
  state.capture.allow_duplicate=!!form.elements.namedItem('allow_duplicate')?.checked;
}
function analysisView(analysis){
  const isAI=analysis.provider==='openai';
  return `<section class="analysis-preview"><h3>${icon(isAI?'spark':'file')}${isAI?'AI 整理草稿':'本地规则提取'} <span class="small muted" style="font-weight:400;margin-left:auto">${esc(isAI?analysis.model:'无需联网')}</span></h3><p>${esc(analysis.summary)}</p>${analysis.warnings?.length?`<div class="notice warning">${analysis.warnings.map(esc).join('<br>')}</div>`:''}${analysis.entities?.length?analysis.entities.map(en=>`<div class="entity-row"><span class="key">${esc(en.name)}</span><span class="value">${esc(en.value)}${!en.verified?'<br><span class="unverified">依据待核对</span>':''}</span></div>`).join(''):''}<p class="small muted" style="margin:13px 0 0">整理结果可修改。待办不会自动创建，请保存后在阅读页核对。</p></section>`;
}
function renderCapture(){
  const d=state.capture, mode=d.mode;
  const modes=[['text','file','粘贴文本'],['url','link','网页链接'],['image','image','海报识别'],['file','download','文件导入'],['rss','rss','RSS 订阅']];
  let pre='';
  if(mode==='url')pre=`<div class="field"><label for="capture-url">网页链接</label><div class="link-input"><input id="capture-url" name="url" type="url" value="${esc(d.url)}" placeholder="https://…"><button type="button" class="btn" data-action="fetch-url">${icon('link')}读取正文</button></div></div><div class="notice">公开网页可直接读取。需登录或限制抓取的页面，可复制正文到“粘贴文本”。</div>`;
  if(mode==='image')pre=`<label class="upload-zone">${icon('image')}选择一张校园活动海报<input id="poster-file" type="file" accept="image/png,image/jpeg,image/webp"><span class="small">PNG / JPEG / WebP，最大 6 MB。点击“AI 整理”后才发送至 OpenAI。</span></label><p class="small muted"><a href="/sample-poster.jpg" download>下载原创合成海报</a>，可用于识别验收。</p>${d.image?`<img class="image-preview" src="${d.image}" alt="待识别海报预览"><button type="button" class="btn" data-action="remove-poster" style="margin-bottom:15px">移除图片</button><div class="notice">图片已准备好，点击下方“AI 整理”提取海报内容。</div>`:''}`;
  if(mode==='file')pre=`<label class="upload-zone">${icon('file')}导入文字资料<input id="text-file" type="file" accept=".txt,.md,.html,.htm"><span class="small">支持 UTF-8 编码 TXT / Markdown / HTML，最大 1 MB。</span></label>`;
  if(mode==='rss'){
    openModal('订阅里的校园信息','读取公开 RSS / Atom，选择需要的条目收进资料库。',`<div class="modal-tabs">${modes.map(([v,i,l])=>`<button class="tab ${mode===v?'active':''}" data-action="capture-mode" data-mode="${v}">${icon(i)} ${l}</button>`).join('')}</div><div class="field"><label for="rss-url">订阅源地址</label><div class="link-input"><input id="rss-url" type="url" placeholder="https://…/feed.xml" value="${esc(d.url)}"><button class="btn" data-action="fetch-rss">读取订阅</button></div></div><div id="capture-error"></div><div id="rss-entries">${state.rss.map((i,n)=>`<label class="rss-entry"><input type="checkbox" data-rss="${n}" checked><span><strong>${esc(i.title)}</strong><p>${esc(i.content.slice(0,150))}</p></span></label>`).join('')}</div>${state.rss.length?'<div class="form-actions"><button class="btn primary" data-action="import-rss">收集选中条目</button></div>':'<p class="small muted">每次读取最多 30 条；相同链接或完全相同正文会跳过，仅文字相似的更新通知仍会保留。</p>'}`);captureTools();return;
  }
  openModal('收集一条校园信息','先收进来，再从容地阅读和行动。',`<div class="modal-tabs">${modes.map(([v,i,l])=>`<button class="tab ${mode===v?'active':''}" data-action="capture-mode" data-mode="${v}">${icon(i)} ${l}</button>`).join('')}</div><form data-form="capture"><div id="capture-error"></div>${pre}<div class="field"><label for="capture-title">标题</label><input id="capture-title" name="title" maxlength="240" required value="${esc(d.title)}" placeholder="例如：校园创意编程挑战赛报名通知"></div><div class="field"><label for="capture-content">正文<span>${mode==='image'?'AI 识别后可在这里核对、修正':'保留完整通知，便于追溯时间和报名要求'}</span></label><textarea id="capture-content" name="content" maxlength="60000" ${mode==='image'&&!d.content?'':'required'} placeholder="粘贴群通知、活动介绍或需要稍后阅读的内容…">${esc(d.content)}</textarea></div><div class="form-grid"><div class="field"><label for="capture-category">分类</label><select id="capture-category" name="category">${Object.keys(CAT).map(c=>`<option ${d.category===c?'selected':''}>${c}</option>`).join('')}</select></div><div class="field"><label for="capture-tags">标签<span>用逗号分隔</span></label><input id="capture-tags" name="tags" value="${esc(d.tags)}" placeholder="编程, 校园创新" maxlength="300"></div><div class="field full"><label for="capture-source">信息来源</label><input id="capture-source" name="source" value="${esc(d.source)}" maxlength="100" placeholder="例如：班级群、学校新闻网"></div></div>${d.analysis?analysisView(d.analysis):''}${d.duplicates?`<div class="notice warning">发现相似资料：${d.duplicates.map(x=>`<button type="button" data-action="duplicate-read" data-id="${x.id}">${esc(x.title)} · ${esc(x.reason)}</button>`).join('<br>')}</div><label class="check-label"><input type="checkbox" name="allow_duplicate" ${d.allow_duplicate?'checked':''}>我已核对，仍然保留为独立资料</label>`:''}<div class="form-actions"><span class="hint">${state.settings.configured?'AI 整理会将本条内容发送至 OpenAI。':'AI 服务暂未开通，仍可保存并使用规则提取。'}</span><button class="btn" type="button" data-action="capture-rules">规则提取</button><button class="btn soft" type="button" data-action="capture-ai">${icon('spark')}AI 整理</button><button class="btn primary" type="submit">保存资料 ${icon('arrow')}</button></div></form>`);
  captureTools();
  if(mode==='image')$('#poster-file').onchange=async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>6*1024*1024)throw new Error('图片最大 6 MB');collectCapture();const draft=state.capture,owner=state.user.id,image=await readDataURL(f);if(state.capture!==draft||state.user?.id!==owner)return;draft.image=image;draft.analysis=null;renderCapture();}catch(e){toast(e.message,'error');}};
  if(mode==='file')$('#text-file').onchange=async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>1024*1024)throw new Error('文字文件最大 1 MB');collectCapture();const draft=state.capture,owner=state.user.id;let content=await f.text(),title=draft.title||f.name.replace(/\.[^.]+$/,'');if(/\.html?$/i.test(f.name)){const clean=await api('/api/html',{html:content});content=clean.content;title=clean.title||f.name;}if(state.capture!==draft||state.user?.id!==owner)return;draft.title=title;draft.content=content;draft.source='文件 · '+f.name;draft.analysis=null;renderCapture();}catch(e){toast(e.message,'error');}};
}
function readDataURL(file){return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=()=>reject(new Error('文件读取失败'));r.readAsDataURL(file);});}
async function processCapture(useAI){
  collectCapture();const d=state.capture,owner=state.user.id;
  if(!d.content&&!d.image)throw new Error('请先粘贴正文或选择海报');
  if(useAI&&!state.settings.configured)throw new Error('AI 服务暂未开通，请联系项目维护者');
  if(!useAI&&!d.content)throw new Error('海报文字需要视觉模型识别，或手动填写正文');
  const result=await api(useAI?'/api/analyze':'/api/rules',{title:d.title,content:d.content,...(useAI&&d.mode==='image'&&d.image?{image:d.image}:{})});
  if(state.user?.id!==owner)return;
  d.analysis=result.analysis;if(result.content)d.content=result.content;d.analysisContent=d.content;
  if(result.analysis.title)d.title=result.analysis.title;d.category=result.analysis.category;d.tags=result.analysis.tags.join(', ');
  if(modal.open&&$('[data-form="capture"]',modal)&&state.capture===d)renderCapture();toast(useAI?'AI 整理完成，结果已保留在草稿中':'规则提取完成，请核对时间');
}
async function saveCapture(){
  if(state.captureBusy)throw new Error('正在整理，请等待结果后保存');
  collectCapture();const d=state.capture;
  if(!d.title.trim()||!d.content.trim())throw new Error('请填写标题和正文；海报需要先完成识别');
  if(d.analysis&&d.analysisContent!==d.content){d.analysis=null;toast('正文已修改，旧整理结果已移除，可在阅读页重新整理');}
  try{
    const item=await api('/api/items',{...d,tags:splitTags(d.tags),image:undefined,mode:undefined});state.capture=null;modal.close();await load();openReader(item.id);toast('已收进资料库。可在阅读页核对并创建待办');
  }catch(e){if(e.data?.duplicates){d.duplicates=e.data.duplicates;renderCapture();}else throw e;}
}
function splitTags(value){return value.split(/[,，]/).map(t=>t.trim()).filter(Boolean);}

function proposalTargets(proposals,tasks){
  const normalize=title=>title.toLowerCase().replace(/[\s\p{P}\p{S}]/gu,'');
  const kind=title=>{const roles=[/报名|注册|登记/,/提交|交稿|上传|递交/,/预约|预订/,/参加|出席|签到/].map((re,n)=>re.test(title)?n:null).filter(n=>n!==null);return roles.length===1?roles[0]:null;};
  const matches=proposals.map(p=>{
    const exact=tasks.filter(t=>normalize(t.title)===normalize(p.title));
    if(exact.length)return exact.length===1?exact[0]:null;
    const role=kind(p.title);if(role===null)return null;
    const candidates=tasks.filter(t=>kind(t.title)===role);
    return candidates.length===1?candidates[0]:null;
  });
  // Two suggestions pointing at the same task are ambiguous; leave them for manual review.
  return matches.map(t=>t&&matches.filter(other=>other?.id===t.id).length===1?t:null);
}
function proposalView(item,proposal,index,tasks,target){
  if(target&&proposal.verified&&proposal.due_at){
    if(+new Date(target.due_at)===+new Date(proposal.due_at))return `<div class="notice proposal-linked">${icon('check')} 已有待办：${esc(target.title)} · 截止时间一致</div>`;
    const fullDate=value=>value?localInput(value).replace('T',' ')+'（北京时间）':'未设置';
    return `<form class="proposed-task deadline-change" data-form="task-deadline" data-id="${target.id}" data-item="${item.id}" data-item-revision="${item.revision}" data-task-revision="${target.revision}" data-proposal="${index}"><h3>${icon('clock')}发现截止时间变化</h3><p class="deadline-task-title">已有待办：${esc(target.title)}</p><p class="small muted">提取建议：${esc(proposal.title)}</p><dl class="deadline-comparison"><div><dt>原截止时间</dt><dd>${esc(fullDate(target.due_at))}</dd></div><div><dt>建议新截止</dt><dd>${esc(fullDate(proposal.due_at))}</dd></div></dl><blockquote class="evidence">${esc(proposal.evidence)}</blockquote><p class="small muted">确认后更新这条已有待办的截止时间，保留名称、${target.done?'已完成':'未完成'}状态和提醒设置，不新增待办。</p><label class="check-label"><input name="confirmed" type="checkbox" required>我已核对原文，确认此建议对应上方待办，并同意更新截止时间</label><button class="btn primary" type="submit">${icon('check')}确认更新此待办</button></form>`;
  }
  return `<form class="proposed-task" data-form="task" data-item="${item.id}" data-proposal="${index}">${tasks.length?'<p class="small muted">若这是已有事项的更新，请使用上方待办右侧的铅笔修改，避免重复创建。</p>':''}<div class="form-grid"><div class="field"><label>行动事项<input name="title" required maxlength="180" value="${esc(proposal.title)}"></label></div><div class="field"><label>截止时间 · 北京时间<input name="due_at" type="datetime-local" value="${localInput(proposal.due_at)}"></label></div></div><blockquote class="evidence">${esc(proposal.evidence||'原文依据待核对')}${!proposal.verified?'\n⚠ 此依据未通过自动核对':''}</blockquote><label class="check-label"><input name="confirmed" type="checkbox" required>我已核对原通知，确认事项与时间；未设时间时不会发送截止提醒</label><button class="btn" type="submit">${icon('plus')}加入行动待办</button></form>`;
}

function openReader(id){
  const item=[...state.items,...state.trash].find(x=>x.id===id);if(!item){toast('资料已变更，请刷新后重试','error');return;}
  state.reader=id;const analysis=item.analysis,tasks=state.tasks.filter(t=>t.item_id===id),targets=proposalTargets(analysis?.tasks||[],tasks);
  $('#toasts').append(...$$('.reminder-toast',reader));
  reader.innerHTML=`<div class="modal-head"><span class="small muted">${icon('book')} 纯净阅读</span><div class="reader-head-actions"><button class="icon-btn ${item.starred?'starred':''}" data-action="star" data-id="${id}" aria-label="${item.starred?'取消收藏':'收藏'}">${icon('star')}</button><button class="icon-btn" data-action="edit" data-id="${id}" aria-label="编辑资料">${icon('edit')}</button><button class="icon-btn" data-action="close-reader" aria-label="关闭阅读页">${icon('close')}</button></div></div><div class="reader-body"><div class="reader-labels">${categoryTag(item.category)}<span>${esc(item.source)}</span><span>· ${esc(relative(item.created_at))}</span>${item.demo?'<span class="demo-chip">原创合成演示资料</span>':''}</div><h1 id="reader-title">${esc(item.title)}</h1><div class="card-tags">${item.tags.map(t=>`<span class="tag"># ${esc(t)}</span>`).join('')}</div>${item.url?`<p class="reader-source">原文链接：<a href="${esc(item.url)}" target="_blank" rel="noopener noreferrer">${esc(item.url)} ${icon('external')}</a></p>`:''}<div class="reader-toolbar"><select id="reader-status" aria-label="资料状态">${Object.entries(STATUS).map(([v,l])=>`<option value="${v}" ${item.status===v?'selected':''}>${l}</option>`).join('')}</select><button class="btn soft" data-action="analyze-item" data-id="${id}">${icon('spark')}${analysis?.provider==='openai'?'重新 AI 整理':'AI 整理通知'}</button><button class="btn" data-action="find-duplicates" data-id="${id}">${icon('search')}查找相似</button><button class="btn" data-action="${item.deleted?'restore-item':'trash-item'}" data-id="${id}">${icon(item.deleted?'undo':'trash')}${item.deleted?'恢复资料':'移入回收站'}</button></div><div id="reader-errors"></div>${analysis?analysisView(analysis):'<div class="notice">还没有整理草稿。可以直接阅读、添加待办，或让 AI 提取报名要求与时间。</div>'}<section class="reader-section"><h2>${icon('file')}通知原文</h2><div class="reader-text">${esc(item.content)}</div></section>${!item.deleted?`<section class="reader-section"><h2>${icon('task')}行动待办 <span class="muted small">${tasks.length} 项</span></h2>${tasks.map(t=>`<div class="reader-task"><button class="task-tick ${t.done?'done':''}" data-action="task-done" data-id="${t.id}" aria-label="${t.done?'重新打开':'完成'} ${esc(t.title)}">${t.done?icon('check'):''}</button><div>${esc(t.title)}<span class="small">${t.due_at?dateShort(t.due_at)+' · 提前 '+t.remind_minutes+' 分钟提醒':'未设截止时间'}</span></div><button class="icon-btn" data-action="edit-task" data-id="${t.id}" aria-label="编辑待办时间">${icon('edit')}</button><button class="icon-btn task-delete" data-action="delete-task" data-id="${t.id}" aria-label="删除待办：${esc(t.title)} · ${esc(dateShort(t.due_at))}" title="删除这条待办，10秒内可撤销">${icon('trash')}</button></div>`).join('')}${analysis?.tasks?.length?`<div class="notice" style="margin-top:15px">以下为提取建议。已有事项可核对后更新时间，新事项可核对后加入。所有时间均为北京时间。</div>${analysis.tasks.map((t,n)=>proposalView(item,t,n,tasks,targets[n])).join('')}`:''}<button class="btn" style="margin-top:17px" data-action="new-task" data-id="${id}">${icon('plus')}手动添加待办</button></section>`:''}<section class="reader-section"><h2>${icon('edit')}我的笔记</h2><form data-form="notes" data-id="${id}"><div class="field"><textarea name="notes" aria-label="我的笔记" maxlength="12000" placeholder="记下你对这条信息的想法、报名进度或需要补充的材料…">${esc(state.readerNotes.get(id)??item.notes)}</textarea></div><button class="btn" type="submit">保存笔记</button></form></section></div>`;
  $('#reader-status').onchange=async e=>{try{rememberNotes();await updateItem(id,{status:e.target.value});openReader(id);toast('状态已更新');}catch(e){toast(e.message,'error');}};
  $('[name="notes"]',reader).oninput=e=>state.readerNotes.set(id,e.target.value);
  if(!reader.open)reader.showModal();moveReminderToasts();
}
function rememberNotes(){const el=$('[name="notes"]',reader);if(state.reader&&el)state.readerNotes.set(state.reader,el.value);}
async function updateItem(id,changes){const item=[...state.items,...state.trash].find(i=>i.id===id);if(!item)throw new Error('资料不存在，请刷新');const updated=await api('/api/items/'+id,{revision:item.revision,...changes});await load();return updated;}
function newTask(itemId,task=null){openModal(task?'修改行动事项':'添加行动事项','所有时间按北京时间输入；不设置时间的事项只显示在待办列表。',`<form data-form="manual-task" data-item="${itemId}" ${task?`data-id="${task.id}"`:''}><div class="field"><label for="task-title">要做什么</label><input id="task-title" name="title" required maxlength="180" placeholder="例如：准备作品简介并完成报名" value="${esc(task?.title||'')}"></div><div class="field"><label for="task-due">截止时间 · 北京时间</label><input id="task-due" name="due_at" type="datetime-local" value="${localInput(task?.due_at)}"></div>${!task?'<div class="field"><label for="task-remind">提前提醒</label><select id="task-remind" name="remind_minutes"><option value="1440">提前一天</option><option value="60">提前一小时</option><option value="30">提前半小时</option><option value="0">截止时</option></select></div>':''}<div class="form-actions">${task?`<button class="btn task-delete" type="button" data-action="delete-task" data-id="${task.id}">${icon('trash')}删除此待办</button>`:''}<button class="btn primary" type="submit">保存待办</button></div></form>`);}
function editItem(id){const item=state.items.find(i=>i.id===id)||state.trash.find(i=>i.id===id);openModal('编辑资料','修改正文后，旧 AI 整理结果会清除，已确认待办保留。重新整理后可核对截止变化。',`<form data-form="edit" data-id="${id}"><div class="field"><label>标题<input name="title" required maxlength="240" value="${esc(item.title)}"></label></div><div class="form-grid"><div class="field"><label>分类<select name="category">${Object.keys(CAT).map(c=>`<option ${c===item.category?'selected':''}>${c}</option>`).join('')}</select></label></div><div class="field"><label>标签<input name="tags" value="${esc(item.tags.join(', '))}"></label></div></div><div class="field"><label>来源<input name="source" maxlength="100" value="${esc(item.source)}"></label></div><div class="field"><label>正文<textarea name="content" required maxlength="60000">${esc(item.content)}</textarea></label></div><div class="form-actions"><button class="btn primary" type="submit">保存修改</button></div></form>`);}

function ask(){renderAsk(state.askQuestion||'');}
function renderAsk(question=''){
  openModal('问问拾页 AI','从已收集资料中检索相关内容，回答会附上可打开的来源。',`<div class="notice">只发送问题及最多 8 条相关资料的正文片段至 OpenAI。不会发送回收站内容或个人笔记。检索不保证覆盖全部资料，重要截止时间请回到原文核对。</div><div class="ask-suggestions">${['比赛需要提交什么材料？','AI 产品讲座在哪里举办？','旧书交换活动怎么参加？'].map(q=>`<button data-action="ask-preset" data-question="${esc(q)}">${esc(q)}</button>`).join('')}</div><form data-form="ask"><div class="field"><label for="ask-question">你想了解什么？</label><textarea id="ask-question" name="question" maxlength="1500" required style="min-height:100px" placeholder="试试活动名 + 你想知道的事…">${esc(question)}</textarea></div><div class="form-actions"><span class="hint">${state.settings.configured?'依据资料回答，不进行联网搜索。':'AI 服务暂未开通，请稍后再试。'}</span><button class="btn primary" type="submit">${icon('spark')}查询资料</button></div></form><div id="ask-error"></div>${state.ask?`<div class="ask-result">${esc(state.ask.answer)}</div><div class="citations">${state.ask.citations.map((c,i)=>`<button data-action="citation-read" data-id="${c.id}">[${i+1}] ${esc(c.title)} ${icon('external')}</button>`).join('')}</div><p class="external-note">${state.ask.provider==='openai'?esc(state.ask.model)+' · ':''}本次检索到 ${state.ask.scope} / ${state.ask.total} 条资料。${state.ask.scope?'回答仅基于所选资料片段。':''}</p>`:''}`);
}
function settings(){
  const s=state.settings;
  const bookmarklet=`javascript:(()=>{const p=new URLSearchParams({url:location.href,title:document.title,text:getSelection().toString()});window.open(${JSON.stringify(location.origin+'/#capture=')}+encodeURIComponent(p.toString()),'_blank','noopener');})();`;
  openModal('设置与工具','管理阅读工具、提醒和你的资料备份。',`<section class="settings-section"><h3>${icon('spark')} AI 助手</h3><div class="notice">${s.configured?'AI 助手已启用，可以直接整理通知和查询资料。':'AI 服务暂未开通，请联系项目维护者。'}<br>由项目统一提供服务，使用时仅发送相关通知或图片。</div><p class="small muted">今天已使用 ${s.quota?.used||0} / ${s.quota?.limit||30} 次。额度按北京时间每日更新。</p></section><section class="settings-section"><h3>${icon('link')} 浏览器快捷剪藏</h3><p class="small muted">把下面的按钮拖到浏览器书签栏。浏览网页时先选中想保存的文字，再点击书签，即可带入来源和正文；未选中文字时可读取网页。</p><a id="bookmarklet" class="bookmarklet" href="${esc(bookmarklet)}" title="拖到书签栏">${icon('leaf')}收进拾页</a><p class="external-note">部分网页会限制书签脚本，可复制链接或正文到收集窗口。</p></section><section class="settings-section"><h3>${icon('calendar')} 提醒</h3><div class="settings-actions"><button class="btn" data-action="notifications">开启页内提醒</button><button class="btn" data-action="disable-reminders">关闭页内提醒</button><a class="btn" href="/api/calendar" download>导出待办日历</a></div><p class="external-note">提醒只显示在拾页网页内，无需浏览器通知权限。请保持网页和后端服务运行；网页关闭时不会提醒。</p><div id="notification-feedback" role="status" class="notice${state.notificationFeedback?.error?' warning':''}">${esc(state.notificationFeedback?.message||notificationStatus())}</div></section><section class="settings-section"><h3>${icon('download')} 数据与备份</h3><div class="settings-actions"><a class="btn" href="/api/export" download>导出完整备份</a><label class="btn" for="backup-file">从备份追加恢复</label><input id="backup-file" type="file" accept=".json" hidden><button class="btn" data-action="demo">载入演示资料</button><button class="btn" data-action="open-trash">回收站 · ${state.trash.length}</button></div><p class="external-note">恢复会追加资料，不覆盖现有内容。重复恢复会产生副本。备份包含正文、个人笔记和待办，请自行妥善保存。</p></section><div class="small muted">拾页 Campus 1.2.3 · 个人校园信息工作空间<br>合成演示资料不会冒充真实活动；产品统计不代表真实用户效果。</div>`);
  $('#bookmarklet').onclick=e=>{e.preventDefault();toast('请把“收进拾页”拖到浏览器书签栏，再到其他网页使用');};
  $('#backup-file').onchange=async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>10*1024*1024)throw new Error('备份最大 10 MB');const parsed=JSON.parse(await f.text());const result=await api('/api/import',parsed);await load();settings();toast(`已追加恢复 ${result.items} 条资料、${result.tasks} 项待办`);}catch(e){toast(e.message,'error');}};
}
function help(){openModal('把碎片变成下一步','拾页 Campus 使用指南',`<div class="notice">从比赛、讲座和校园活动通知开始。先保存，再整理，核对后行动。</div><div class="reader-section"><h3>1. 收集</h3><p class="small muted">粘贴群通知、读取公开网页、导入文字文件、选择海报进行 AI 识别，或从 RSS 中选取条目。相似内容会在保存前提示。</p><h3>2. 阅读与整理</h3><p class="small muted">打开资料进入纯净阅读页。AI 可以生成摘要、分类、标签和带原文依据的时间与行动建议。规则提取无需 API，能力与标识独立。</p><h3>3. 核对后行动</h3><p class="small muted">核对报名与活动时间，修改提取建议并勾选确认，再加入待办。未设时间的事项会进入“未设置时间”。通知更新后重新整理，可对照新旧截止与原文依据，确认更新已有待办；无法明确匹配时手动编辑。可导出到系统日历。</p><h3>4. 完成与归档</h3><p class="small muted">完成待办、保存笔记，将资料标为已处理或归档。全文搜索涵盖标题、正文、标签、笔记与整理结果。回收站支持恢复。</p><h3>键盘快捷键</h3><div class="kbd-grid"><span><kbd class="kbd">/</kbd>搜索资料</span><span><kbd class="kbd">N</kbd>收集信息</span><span><kbd class="kbd">Esc</kbd>关闭窗口</span><span><kbd class="kbd">Tab</kbd>在控件间移动</span></div><div class="settings-actions"><button class="btn" data-action="settings">阅读工具与剪藏</button><button class="btn" data-action="demo">载入演示资料</button></div></div>`);}

async function act(action,el){
  const id=el.dataset.id;
  switch(action){
    case'menu':$('.shell').classList.toggle('nav-open');syncNavigation();if(!$('.shell').classList.contains('nav-open'))$('.mobile-menu').focus();return;
    case'navigate':case'category':state.view=action==='category'?'all':el.dataset.view;state.category=action==='category'?el.dataset.category:'';state.tab='all';state.source='all';state.selected.clear();$('.shell').classList.remove('nav-open');render();window.scrollTo({top:0,behavior:'instant'});return;
    case'tab':state.tab=el.dataset.tab;renderContent();return;
    case'layout':state.layout=el.dataset.layout;renderContent();return;
    case'capture':capture();return;
    case'capture-mode':collectCapture();state.capture.mode=el.dataset.mode;if(state.capture.mode!=='image')state.capture.image=null;renderCapture();return;
    case'clear-capture':clearCapture();return;
    case'remove-poster':collectCapture();state.capture.image=null;renderCapture();return;
    case'capture-ai':await processCapture(true);return;
    case'capture-rules':await processCapture(false);return;
    case'close-modal':collectCapture();modal.close();return;
    case'close-reader':rememberNotes();reader.close();return;
    case'read':openReader(id);return;
    case'duplicate-read':case'citation-read':modal.close();openReader(id);return;
    case'star':rememberNotes();{const item=[...state.items,...state.trash].find(i=>i.id===id);await updateItem(id,{starred:!item.starred});if(reader.open&&state.reader===id)openReader(id);}return;
    case'edit':rememberNotes();editItem(id);return;
    case'new-task':rememberNotes();newTask(id);return;
    case'edit-task':{const task=state.tasks.find(t=>t.id===id);newTask(task.item_id,task);return;}
    case'delete-task':rememberNotes();{const task=state.tasks.find(t=>t.id===id);if(!task)throw new Error('待办已变更，请刷新');const owner=state.user.id,result=await api('/api/tasks/'+id,{revision:task.revision,deleted:true});if(modal.open&&$('[data-form="manual-task"]',modal)?.dataset.id===id)modal.close();await load();if(reader.open)openReader(state.reader);toast('已删除待办：'+task.title,'',async()=>{if(state.user?.id!==owner)throw new Error('请回到原账号撤销');rememberNotes();await api('/api/tasks/'+id,{revision:result.revision,deleted:false});await load();if(reader.open)openReader(state.reader);});}return;
    case'task-done':rememberNotes();{const task=state.tasks.find(t=>t.id===id);await api('/api/tasks/'+id,{revision:task.revision,done:!task.done});if(!task.done)$$('.reminder-toast').filter(node=>node.dataset.taskId===id).forEach(node=>node.remove());await load();if(reader.open)openReader(state.reader);toast(task.done?'待办已重新打开':'已完成一项，继续保持从容。');}return;
    case'trash-item':case'restore-item':rememberNotes();await updateItem(id,{deleted:action==='trash-item'});reader.close();toast(action==='trash-item'?'已移入回收站，待办一起保留':'资料已恢复','',action==='trash-item'?async()=>{await updateItem(id,{deleted:false});}:null);return;
    case'clear-selection':state.selected.clear();renderContent();return;
    case'batch-processed':case'batch-archive':for(const selected of state.selected)await updateItem(selected,{status:action==='batch-archive'?'archived':'processed'});state.selected.clear();render();toast('所选资料状态已更新');return;
    case'fetch-url':collectCapture();{const draft=state.capture,owner=state.user.id,result=await api('/api/capture',{url:state.capture.url});if(state.user?.id!==owner||state.capture!==draft)return;Object.assign(draft,result,{analysis:null});if(modal.open&&$('[data-form="capture"]',modal))renderCapture();toast('正文已读取，草稿已保留，请核对内容');}return;
    case'fetch-rss':state.capture.url=$('#rss-url').value;{const draft=state.capture,owner=state.user.id,result=await api('/api/feed',{url:draft.url});if(state.user?.id!==owner||state.capture!==draft)return;state.rss=result.items;renderCapture();}return;
    case'import-rss':{let added=0,skipped=0;const selected=$$('[data-rss]:checked',modal);if(!selected.length)throw new Error('请选择至少一条订阅内容');for(const entry of selected){const item=state.rss[Number(entry.dataset.rss)];try{const analysis=(await api('/api/rules',{title:item.title,content:item.content})).analysis;await api('/api/items',{...item,category:analysis.category,tags:analysis.tags,analysis,allow_similar:true});added++;}catch(e){if(e.status===409)skipped++;else throw e;}}await load();modal.close();toast(`已收集 ${added} 条，跳过重复 ${skipped} 条`);}return;
    case'analyze-item':rememberNotes();{const item=state.items.find(i=>i.id===id);const result=await api('/api/analyze',{title:item.title,content:item.content});await updateItem(id,{analysis:result.analysis});openReader(id);toast('AI 整理完成，建议事项需要核对后确认');}return;
    case'find-duplicates':{const item=state.items.find(i=>i.id===id)||state.trash.find(i=>i.id===id);const found=(await api('/api/duplicates',{content:item.content,url:item.url,exclude:id})).duplicates;$('#reader-errors').innerHTML=found.length?`<div class="notice warning">发现相似资料：${found.map(x=>`<button data-action="read" data-id="${x.id}">${esc(x.title)} · ${esc(x.reason)}</button>`).join('<br>')}</div>`:'<div class="notice">暂未发现相同链接或正文相似度较高的资料。</div>';}return;
    case'ask':ask();return;
    case'ask-preset':$('#ask-question').value=el.dataset.question;$('#ask-question').focus();return;
    case'settings':state.settings=await api('/api/ai-status');settings();return;
    case'show-register':renderAuth('register');return;
    case'show-login':renderAuth('login');return;
    case'logout':await api('/api/auth/logout',{});$$('.reminder-toast').forEach(node=>node.remove());modal.close();reader.close();Object.assign(state,{items:[],trash:[],tasks:[],q:'',matches:null,view:'inbox',category:'',selected:new Set(),readerNotes:new Map(),capture:null,user:null,ask:null,askQuestion:'',notificationFeedback:null});renderAuth();return;
    case'help':help();return;
    case'demo':{const result=await api('/api/demo',{});await load();if(modal.open)modal.close();toast(result.message);}return;
    case'open-trash':modal.close();if(reader.open)reader.close();state.view='trash';state.category='';state.tab='all';state.source='all';state.selected.clear();render();return;
    case'notifications':localStorage.setItem('campus-notify','on');notificationFeedback(notificationStatus());toast('页内到期提醒已开启');await reminders();return;
    case'disable-reminders':localStorage.setItem('campus-notify','off');$$('.reminder-toast').forEach(node=>node.remove());notificationFeedback(notificationStatus());toast('页内提醒已关闭');return;

  }
}

document.addEventListener('click',async event=>{
  const button=event.target.closest('[data-action]');if(!button||button.disabled)return;
  event.preventDefault();const action=button.dataset.action;
  const long=['capture-ai','capture-rules','fetch-url','fetch-rss','import-rss','analyze-item','delete-task','batch-processed','batch-archive'].includes(action);
  const captureOperation=['capture-ai','capture-rules','fetch-url','fetch-rss','import-rss'].includes(action);if(captureOperation&&state.captureBusy)return;if(captureOperation){state.captureBusy=true;lockCaptureControls();}
  const old=button.innerHTML;if(long){button.disabled=true;button.innerHTML='<span class="spinner"></span> 处理中…';}
  try{await act(action,button);}catch(error){toast(error.message,'error');const box=modal.open?$('#capture-error',modal)||$('#ask-error',modal)||$('#settings-error',modal):reader.open?$('#reader-errors'):null;if(box){box.innerHTML=`<div class="inline-error">${esc(error.message)}</div>`;box.scrollIntoView({block:'nearest'});}if(error.status===409)await load();}finally{if(captureOperation){state.captureBusy=false;lockCaptureControls();}if(long&&button.isConnected){button.disabled=false;button.innerHTML=old;}}
});
document.addEventListener('input',event=>{if(event.target.closest('[data-form="capture"]'))collectCapture();});
document.addEventListener('change',event=>{if(event.target.matches('[data-select]')){const id=event.target.dataset.select;event.target.checked?state.selected.add(id):state.selected.delete(id);renderContent();}});
document.addEventListener('submit',async event=>{
  const form=event.target.closest('[data-form]');if(!form)return;event.preventDefault();const button=$('button[type="submit"]',form);if(button.disabled)return;button.disabled=true;const old=button.innerHTML;button.innerHTML='<span class="spinner"></span> 请稍候…';
  const formOwner=state.user?.id;const askControls=form.dataset.form==='ask'?$$('textarea,.ask-suggestions button',modal):[];askControls.forEach(el=>el.disabled=true);
  $('.form-error',form)?.remove();
  try{
    const data=Object.fromEntries(new FormData(form)),id=form.dataset.id;if(form.dataset.form==='ask')data.question=form.elements.question.value;
    switch(form.dataset.form){
      case'capture':await saveCapture();break;
      case'notes':await updateItem(id,{notes:data.notes});state.readerNotes.delete(id);toast('笔记已保存');break;
      case'task':{const item=state.items.find(i=>i.id===form.dataset.item),proposal=item.analysis.tasks[Number(form.dataset.proposal)];await api('/api/items/'+item.id+'/tasks',{title:data.title,due_at:fromInput(data.due_at),evidence:proposal.evidence,remind_minutes:1440});await load();openReader(item.id);toast('已加入行动待办');break;}
      case'task-deadline':rememberNotes();await api('/api/tasks/'+id+'/apply-deadline',{confirmed:data.confirmed==='on',proposal_index:Number(form.dataset.proposal),item_revision:Number(form.dataset.itemRevision),task_revision:Number(form.dataset.taskRevision)});await load();openReader(form.dataset.item);toast('已更新原待办的截止时间，提醒设置与完成状态已保留');break;
      case'manual-task':if(id){const task=state.tasks.find(t=>t.id===id);await api('/api/tasks/'+id,{revision:task.revision,title:data.title,due_at:fromInput(data.due_at)});}else await api('/api/items/'+form.dataset.item+'/tasks',{title:data.title,due_at:fromInput(data.due_at),remind_minutes:Number(data.remind_minutes)});await load();modal.close();if(reader.open)openReader(form.dataset.item);toast('待办已保存');break;
      case'edit':{const item=[...state.items,...state.trash].find(i=>i.id===id);const changes={...data,tags:splitTags(data.tags)};if(data.content!==item.content)changes.analysis=null;await updateItem(id,changes);modal.close();openReader(id);toast('资料已更新');break;}
      case'ask':{const result=await api('/api/ask',{question:data.question});if(state.user?.id!==formOwner)break;state.ask=result;state.askQuestion=data.question;if(form.isConnected&&modal.open)renderAsk(data.question);else toast('问答已完成，重新打开资料问答可查看结果');break;}
      case'login':case'register':await api('/api/auth/'+form.dataset.form,{account:data.account,password:data.password,name:data.name||''});$('#app').innerHTML='';await initialize();break;
    }
  }catch(e){toast(e.message,'error');if(form.isConnected){const error=document.createElement('div');error.className='inline-error form-error';error.setAttribute('role','alert');error.textContent=e.message;button.before(error);error.scrollIntoView({block:'nearest'});}if(e.status===409)await load();}finally{askControls.forEach(el=>{if(el.isConnected)el.disabled=false;});if(button.isConnected){button.disabled=false;button.innerHTML=old;}}
});
for(const dialog of [modal,reader])dialog.addEventListener('close',moveReminderToasts);
reader.addEventListener('cancel',()=>rememberNotes());
modal.addEventListener('cancel',()=>collectCapture());
window.addEventListener('beforeunload',event=>{const draft=state.capture,dirty=[...state.readerNotes].some(([id,value])=>value!==([...state.items,...state.trash].find(i=>i.id===id)?.notes||''));if(dirty||draft&&(draft.title||draft.content||draft.image)){event.preventDefault();event.returnValue='';}});
for(const d of [modal,reader])d.addEventListener('click',e=>{if(e.target===d){const box=d.getBoundingClientRect();if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom){if(d===reader)rememberNotes();else collectCapture();d.close();}}});
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&$('.shell')?.classList.contains('nav-open')){$('.shell').classList.remove('nav-open');syncNavigation();$('.mobile-menu').focus();return;}if(event.ctrlKey||event.metaKey||event.altKey||event.target.closest('input,textarea,select,[contenteditable]')||modal.open||reader.open)return;if(event.key==='/'){event.preventDefault();$('#search')?.focus();}if(event.key.toLowerCase()==='n'){event.preventDefault();capture();}});

function notificationStatus(){
  return localStorage.getItem('campus-notify')==='on'?'页内到期提醒已开启。请保持拾页网页和后端服务运行。':'页内到期提醒未开启。开启后，事项到期会在当前网页内显示提示。';
}
function notificationFeedback(message,error=false){
  state.notificationFeedback={message,error};const box=$('#notification-feedback');if(box){box.textContent=message;box.className='notice'+(error?' warning':'');}
}
function showDueReminder(task,key,owner){
  const acknowledged='campus-reminder-seen-'+owner+'-'+key;if(localStorage.getItem(acknowledged))return;
  const existing=$$('.reminder-toast').find(node=>node.dataset.reminderKey===key);if(existing){moveReminderToasts();return;}
  const node=toast('待办提醒：'+task.title+' · '+dateShort(task.due_at),'reminder-toast',null,0);node.dataset.reminderKey=key;node.dataset.taskId=task.id;
  const acknowledge=()=>{if(state.user?.id===owner)localStorage.setItem(acknowledged,'1');node.remove();};
  if(task.item_id){const read=document.createElement('button');read.textContent='查看通知';read.onclick=()=>{if(state.user?.id!==owner)return;acknowledge();if(modal.open)modal.close();openReader(task.item_id);};node.append(read);}
  const dismiss=document.createElement('button');dismiss.textContent='知道了';dismiss.onclick=acknowledge;node.append(dismiss);
}
let reminderRunning=false;
async function reminders(){
  if(!state.user||reminderRunning)return;
  if(localStorage.getItem('campus-notify')!=='on'){$$('.reminder-toast').forEach(node=>node.remove());return;}
  reminderRunning=true;const owner=state.user.id;
  try{
    const {tasks}=await api('/api/tasks');if(state.user?.id!==owner)return;
    const now=Date.now(),dueTasks=tasks.filter(task=>!task.done&&task.due_at&&now>=+new Date(task.due_at)-task.remind_minutes*60000&&now<=+new Date(task.due_at)+86400000);
    const keys=new Set(dueTasks.map(task=>'campus-reminded-'+task.id+'-'+task.due_at));
    $$('.reminder-toast').forEach(node=>{if(!keys.has(node.dataset.reminderKey))node.remove();});
    for(const task of dueTasks){if(state.user?.id!==owner)return;showDueReminder(task,'campus-reminded-'+task.id+'-'+task.due_at,owner);}
  }catch(error){console.warn('提醒检查未完成：'+error.message);if(state.user?.id===owner)notificationFeedback('暂时无法检查待办，请确认后端服务仍在运行。',true);}
  finally{reminderRunning=false;}
}
function renderAuth(mode='login'){
  const registering=mode==='register';
  $('#app').innerHTML=`<div class="error-page"><section class="widget"><div class="brand-mark" style="margin-bottom:22px">${icon('leaf')}</div><span class="eyebrow" style="display:block">CAMPUS INBOX</span><h1>${registering?'创建你的拾页账号':'欢迎回到拾页'}</h1><p>收集校园里的机会，让每一条通知都有下一步。<br>登录后进入你的个人资料空间。</p><form data-form="${mode}" class="login-form">${registering?'<label for="auth-name">昵称</label><input id="auth-name" name="name" maxlength="40" autocomplete="nickname" placeholder="希望我们怎么称呼你">':''}<label for="auth-account">账号</label><input id="auth-account" name="account" required minlength="3" maxlength="32" pattern="[A-Za-z0-9_.-]{3,32}" autocomplete="username" placeholder="3–32 位英文、数字、点、下划线"><label for="auth-password">密码</label><input id="auth-password" name="password" type="password" required ${registering?'minlength="10"':''} maxlength="128" autocomplete="${registering?'new-password':'current-password'}" placeholder="${registering?'至少 10 个字符':'请输入密码'}"><button class="btn primary" type="submit">${registering?'注册并进入空间':'登录'}</button></form><button class="btn" style="width:100%;margin-top:14px" data-action="${registering?'show-login':'show-register'}">${registering?'已有账号？去登录':'第一次使用？创建账号'}</button><p class="external-note">AI 由项目统一提供，你无需准备 API Key。请勿使用其他重要账号的相同密码。</p></section></div>`;
}
async function initialize(){
  try{state.user=(await api('/api/me')).user;await load();if('serviceWorker'in navigator&&window.isSecureContext)navigator.serviceWorker.register('/sw.js').catch(e=>console.warn('离线外壳未启用：'+e.message));
    const fragment=new URLSearchParams(location.hash.slice(1)),share=new URLSearchParams(location.search);
    if(location.hash==='#tasks'){state.view='tasks';render();}
    if(fragment.has('capture')){const data=new URLSearchParams(fragment.get('capture'));capture(data.get('text')?'text':'url',{title:data.get('title')||'',content:data.get('text')||'',url:data.get('url')||'',source:'浏览器剪藏'});}
    else if(share.has('share_text')||share.has('share_url'))capture('text',{title:share.get('share_title')||'',content:share.get('share_text')||share.get('share_url')||'',url:share.get('share_url')||'',source:'系统分享'});
    if(location.hash||location.search)history.replaceState(null,'','/');
    await reminders();
  }catch(e){
    if(e.status===401){renderAuth();return;}
    $('#app').innerHTML=`<div class="error-page"><section class="widget"><h1>暂时无法打开收件箱</h1><p>${esc(e.message)}</p><button class="btn primary" data-action="reload">重试连接</button></section></div>`;
    $('[data-action="reload"]')?.addEventListener('click',()=>location.reload());
  }
}
setInterval(reminders,60000);
setInterval(async()=>{if(!modal.open&&!reader.open&&document.visibilityState==='visible'&&$('#main')){try{await load();}catch(e){console.warn('同步未完成：'+e.message);}}},30000);
initialize();
