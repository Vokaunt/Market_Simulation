(function(){
  const els = {
    fileSelect: document.getElementById('fileSelect'),
    refreshBtn: document.getElementById('refreshBtn'),
    playBtn: document.getElementById('playBtn'),
    pauseBtn: document.getElementById('pauseBtn'),
    stepBackBtn: document.getElementById('stepBackBtn'),
    stepFwdBtn: document.getElementById('stepFwdBtn'),
    jumpInput: document.getElementById('jumpInput'),
    jumpBtn: document.getElementById('jumpBtn'),
    speedRange: document.getElementById('speedRange'),
    speedLabel: document.getElementById('speedLabel'),
    actorFilter: document.getElementById('actorFilter'),
    applyFilterBtn: document.getElementById('applyFilterBtn'),
    statusText: document.getElementById('statusText'),
    frameText: document.getElementById('frameText'),
    timeText: document.getElementById('timeText'),
    priceText: document.getElementById('priceText'),
    accounts: document.getElementById('accounts'),
    nonZeroChk: document.getElementById('nonZeroChk'),
    priceCanvas: document.getElementById('priceChart'),
    treePanel: document.getElementById('treePanel'),
    // params panel
    loadDefaultBtn: document.getElementById('loadDefaultBtn'),
    useCurrentBtn: document.getElementById('useCurrentBtn'),
    configEditor: document.getElementById('configEditor'),
    realtimeChk: document.getElementById('realtimeChk'),
    speedInput: document.getElementById('speedInput'),
    fromCsvInput: document.getElementById('fromCsvInput'),
    startStepInput: document.getElementById('startStepInput'),
    stepsInput: document.getElementById('stepsInput'),
    labelInput: document.getElementById('labelInput'),
    runBtn: document.getElementById('runBtn'),
    fillStratBtn: document.getElementById('fillStratBtn'),
    // chart zoom controls
    xZoomOutBtn: document.getElementById('xZoomOutBtn'),
    xZoomInBtn: document.getElementById('xZoomInBtn'),
    yZoomOutBtn: document.getElementById('yZoomOutBtn'),
    yZoomInBtn: document.getElementById('yZoomInBtn'),
    autoXBtn: document.getElementById('autoXBtn'),
    autoYBtn: document.getElementById('autoYBtn'),
    autoBothBtn: document.getElementById('autoBothBtn'),
  };

  const state = {
    files: [],
    frames: [],
    idx: -1,
    timer: null,
    playing: false,
    speed: 1.0,
    focusActors: null,
    priceSeries: [],
    timeSeries: [],
    tree: null,
    defaultConfig: null,
    // canvas renderer state
    canvas: { ctx: null, dpr: 1, width: 0, height: 0, hoverX: null, hoverY: null, hoverIdx: null, padding: {left: 48, right: 12, top: 8, bottom: 20} },
    xWindow: { start: 0, end: -1 },
    yRange: { min: null, max: null },
    pnlBase: {},
    tableSort: { key: 'actor', dir: 1 },
    // selections and filters
    selectedForDots: new Set(),
    tradePoints: {}, // { actor: {buys: number[], sells: number[]} }
    headerFilters: {
      actor: '',
      cash: {min: null, max: null},
      position: {min: null, max: null},
      equity: {min: null, max: null},
      pnl: {min: null, max: null},
      pnlPct: {min: null, max: null},
    },
  };

  function setStatus(msg){ els.statusText.textContent = 'Status: ' + msg; }
  function setFrameInfo(){
    const total = state.frames.length;
    const idx = Math.max(0, state.idx);
    els.frameText.textContent = `Frame: ${total ? idx+1 : 0} / ${total}`;
    const f = state.frames[idx];
    els.timeText.textContent = 'Time: ' + (f ? f.time : '-');
    els.priceText.textContent = 'Price: ' + (f ? (Number(f.price).toFixed(4)) : '-');
  }

  async function fetchFiles(){
    setStatus('loading files');
    try{
      const res = await fetch('/api/list');
      const data = await res.json();
      state.files = data.files || [];
      els.fileSelect.innerHTML = '';
      for(const f of state.files){
        const opt = document.createElement('option');
        opt.value = f.name;
        const label = f.label ? `${f.name} — ${f.label}` : f.name;
        opt.textContent = `${label} (${(f.size/1024).toFixed(1)} KB)`;
        els.fileSelect.appendChild(opt);
      }
      setStatus('ready');
    }catch(err){
      console.error(err);
      setStatus('failed to load files');
    }
  }

  async function fetchTree(){
    try{
      const res = await fetch('/api/tree');
      if(!res.ok){ throw new Error('tree http '+res.status); }
      const tree = await res.json();
      state.tree = tree;
      renderTree();
    }catch(err){
      console.warn('tree load failed', err);
      els.treePanel.innerHTML = '<em>No manifest tree available.</em>';
    }
  }

  function renderTree(){
    const tp = els.treePanel;
    tp.innerHTML = '';
    const tree = state.tree;
    if(!tree || !tree.nodes){ tp.innerHTML = '<em>No runs discovered.</em>'; return; }
    const nodes = tree.nodes;

    function nodeLabel(n){
      const label = n.label ? ` — ${n.label}` : '';
      const meta = n.start_step != null ? `<span class="meta">(from step ${n.start_step})</span>` : '';
      return `<span class="label">${n.name}${label}</span> ${meta}`;
    }

    function renderNode(name){
      const n = nodes[name];
      const li = document.createElement('li');
      const inner = document.createElement('div');
      inner.className = 'node';
      inner.innerHTML = nodeLabel(n);
      const btn = document.createElement('button');
      btn.className = 'select';
      btn.textContent = 'Load';
      btn.addEventListener('click', ()=>{
        els.fileSelect.value = n.name;
        loadSelected();
      });
      inner.appendChild(btn);
      li.appendChild(inner);
      if(n.children && n.children.length){
        const ul = document.createElement('ul');
        n.children.sort();
        for(const ch of n.children){
          ul.appendChild(renderNode(ch));
        }
        li.appendChild(ul);
      }
      return li;
    }

    const rootList = document.createElement('ul');
    const roots = tree.roots || [];
    roots.sort();
    for(const r of roots){
      rootList.appendChild(renderNode(r));
    }
    tp.appendChild(rootList);
  }

  function parseCSV(text){
    const lines = text.split(/\r?\n/).filter(l => l.trim().length > 0);
    if(lines.length < 2) return [];
    const header = lines[0].split(',');
    const frames = [];
    for(let i=1;i<lines.length;i++){
      const cols = lines[i].split(',');
      if(cols.length !== header.length) continue;
      const row = {};
      for(let j=0;j<header.length;j++){
        row[header[j]] = cols[j];
      }
      const f = { time: row['time'], price: Number(row['price']) || 0.0, actors: {} };
      for(const key of Object.keys(row)){
        if(key === 'time' || key === 'price') continue;
        const parts = key.split(':');
        if(parts.length === 2){
          const [name, field] = parts;
          if(!f.actors[name]) f.actors[name] = {};
          const val = Number(row[key]);
          f.actors[name][field] = isNaN(val) ? 0.0 : val;
        }
      }
      frames.push(f);
    }
    frames.sort((a,b)=> (a.time < b.time ? -1 : a.time > b.time ? 1 : 0));
    return frames;
  }
  
  // ---- Chart windowing & scaling helpers ----
  function dataMinMax(arr){
    let mn = Infinity, mx = -Infinity;
    for(const v of arr){ const n = Number(v); if(!isNaN(n)){ if(n<mn) mn=n; if(n>mx) mx=n; } }
    if(!isFinite(mn) || !isFinite(mx)) return {min:0, max:1};
    if(mn === mx){ // avoid zero span
      const pad = Math.max(1e-6, Math.abs(mx)*0.01 + 0.01);
      return {min: mn - pad, max: mx + pad};
    }
    return {min: mn, max: mx};
  }

  function setFullXWindow(){
    const N = state.priceSeries.length;
    state.xWindow.start = 0;
    state.xWindow.end = Math.max(0, N-1);
  }

  function autoFitY(padPct=0.05){
    const s = state.xWindow.start, e = state.xWindow.end;
    const slice = state.priceSeries.slice(s, e+1);
    const mm = dataMinMax(slice);
    const span = mm.max - mm.min;
    const pad = span * padPct;
    state.yRange.min = mm.min - pad;
    state.yRange.max = mm.max + pad;
  }

  function autoFitBoth(){
    setFullXWindow();
    autoFitY();
    updateChartData();
  }

  function clampWindow(){
    const N = state.priceSeries.length;
    state.xWindow.start = Math.max(0, Math.min(state.xWindow.start, Math.max(0, N-1)));
    state.xWindow.end = Math.max(state.xWindow.start, Math.min(state.xWindow.end, Math.max(0, N-1)));
  }

  function zoomX(factor){
    // factor <1 zoom in, >1 zoom out around current idx or center
    const N = state.priceSeries.length; if(N===0) return;
    const s0 = state.xWindow.start, e0 = state.xWindow.end;
    const center = (state.idx>=0? state.idx : Math.floor((s0+e0)/2));
    const half = Math.max(1, Math.floor((e0 - s0 + 1)/2));
    let newHalf = Math.max(1, Math.floor(half * factor));
    let s = center - newHalf;
    let e = center + newHalf;
    state.xWindow.start = s; state.xWindow.end = e;
    clampWindow();
    if(state.idx < state.xWindow.start) state.idx = state.xWindow.start;
    if(state.idx > state.xWindow.end) state.idx = state.xWindow.end;
    autoFitY();
    updateChartData();
  }

  function zoomY(factor){
    // factor <1 zoom in (narrow), >1 zoom out (widen) around current price
    const s = state.xWindow.start, e = state.xWindow.end;
    const slice = state.priceSeries.slice(s, e+1);
    const mm = dataMinMax(slice);
    const center = (slice[Math.max(0, Math.min(slice.length-1, state.idx - s))]) || ((mm.min+mm.max)/2);
    const curMin = (state.yRange.min==null? mm.min : state.yRange.min);
    const curMax = (state.yRange.max==null? mm.max : state.yRange.max);
    const curCenter = (curMin + curMax)/2;
    const curHalf = Math.max(1e-6, (curMax - curMin)/2);
    const newHalf = Math.max(1e-6, curHalf * factor);
    let newMin = curCenter - newHalf;
    let newMax = curCenter + newHalf;
    // clamp to data bounds with small padding
    const pad = Math.max(1e-6, (mm.max - mm.min) * 0.05);
    newMin = Math.min(newMin, mm.max - 1e-6);
    newMax = Math.max(newMax, mm.min + 1e-6);
    state.yRange.min = Math.min(newMin, mm.min - pad);
    state.yRange.max = Math.max(newMax, mm.max + pad);
    updateChartData();
  }

  function visibleSlices(){
    const s = state.xWindow.start, e = state.xWindow.end;
    return {
      labels: state.timeSeries.slice(s, e+1),
      data: state.priceSeries.slice(s, e+1)
    };
  }
  
  async function loadSelected(){
    const name = els.fileSelect.value;
    if(!name){ setStatus('no file selected'); return; }
    setStatus(`loading ${name}`);
    try{
      const res = await fetch(`/outputs/${encodeURIComponent(name)}`);
      const text = await res.text();
      state.frames = parseCSV(text);
      state.priceSeries = state.frames.map(f=>f.price);
      state.timeSeries = state.frames.map(f=>f.time);
      // reset selections and trade points
      state.selectedForDots = new Set();
      state.tradePoints = {};
      // initialize P&L baselines from first frame
      state.pnlBase = {};
      if(state.frames.length > 0){
        const f0 = state.frames[0];
        for(const [name, s0] of Object.entries(f0.actors || {})){
          const eq0 = Number((s0 && s0.equity) ?? 0.0);
          const c0 = Number((s0 && s0.cash) ?? 0.0);
          const p0 = Number(((s0 && (s0.pos ?? s0.position)) ?? 0.0));
          state.pnlBase[name] = { equity0: eq0, cash0: c0, pos0: p0 };
        }
      }
      // compute trade points from position deltas
      computeTradePoints();
      setFullXWindow();
      autoFitY();
      state.idx = state.frames.length ? 0 : -1;
      els.jumpInput.value = 0;
      renderCurrent();
      setStatus('loaded');
    }catch(err){
      console.error(err);
      setStatus('failed to load CSV');
    }
  }

  function renderCurrent(){
    setFrameInfo();
    const f = state.frames[state.idx] || null;
    drawPrice();
    renderTables(f);
  }

  // ---- Canvas chart implementation ----
  function initCanvas(){
    const canvas = els.priceCanvas;
    if(!canvas) return;
    const dpr = Math.max(1, window.devicePixelRatio || 1);
    const rect = canvas.getBoundingClientRect();
    const cssW = Math.max(1, rect.width || canvas.clientWidth || 300);
    const cssH = Math.max(1, rect.height || canvas.clientHeight || 260);
    // set actual pixel size (do not touch style width/height to avoid layout feedback)
    canvas.width = Math.round(cssW * dpr);
    canvas.height = Math.round(cssH * dpr);
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); // scale for crisp lines
    state.canvas.ctx = ctx;
    state.canvas.dpr = dpr;
    state.canvas.width = cssW;
    state.canvas.height = cssH;
    // mouse interactions
    canvas.onmousemove = (e)=>{
      const {left, top} = canvas.getBoundingClientRect();
      state.canvas.hoverX = e.clientX - left;
      state.canvas.hoverY = e.clientY - top;
      state.canvas.hoverIdx = xToIndex(state.canvas.hoverX);
      drawPrice();
    };
    canvas.onmouseleave = ()=>{
      state.canvas.hoverX = state.canvas.hoverY = state.canvas.hoverIdx = null;
      drawPrice();
    };
    canvas.onclick = ()=>{
      if(state.canvas.hoverIdx != null){
        stopPlayback();
        state.idx = Math.max(0, Math.min(state.frames.length-1, state.canvas.hoverIdx));
        renderCurrent();
      }
    };
  }

  function stopPlayback(){
    state.playing = false;
    if(state.timer){ clearInterval(state.timer); state.timer = null; }
    setStatus('paused');
  }

  function resizeCanvas(){
    const c = els.priceCanvas;
    const rect = c.getBoundingClientRect();
    const curDpr = Math.max(1, window.devicePixelRatio || 1);
    const widthChanged = Math.abs((rect.width || 0) - (state.canvas.width || 0)) > 0.5;
    const heightChanged = Math.abs((rect.height || 0) - (state.canvas.height || 0)) > 0.5;
    const dprChanged = Math.abs((curDpr) - (state.canvas.dpr || 1)) > 0.01;
    if(state.canvas.ctx && (widthChanged || heightChanged || dprChanged)){
      // update intrinsic pixel size without touching CSS size
      c.width = Math.round((rect.width || c.clientWidth || state.canvas.width || 300) * curDpr);
      c.height = Math.round((rect.height || c.clientHeight || state.canvas.height || 260) * curDpr);
      const ctx = c.getContext('2d');
      ctx.setTransform(curDpr, 0, 0, curDpr, 0, 0);
      state.canvas.ctx = ctx;
      state.canvas.dpr = curDpr;
      state.canvas.width = rect.width || state.canvas.width;
      state.canvas.height = rect.height || state.canvas.height;
    } else if(!state.canvas.ctx){
      initCanvas();
    }
  }

  function priceToY(price){
    const pad = state.canvas.padding;
    const h = state.canvas.height;
    const min = (state.yRange.min==null? 0 : state.yRange.min);
    const max = (state.yRange.max==null? 1 : state.yRange.max);
    const span = (max - min) || 1e-6;
    const y = pad.top + (h - pad.top - pad.bottom) * (1 - (price - min)/span);
    return y;
  }

  function indexToX(i){
    const pad = state.canvas.padding;
    const w = state.canvas.width;
    const s = state.xWindow.start, e = state.xWindow.end;
    const N = Math.max(1, (e - s));
    const t = (i - s) / N;
    const x = pad.left + t * (w - pad.left - pad.right);
    return x;
  }

  function xToIndex(x){
    const pad = state.canvas.padding;
    const w = state.canvas.width;
    const s = state.xWindow.start, e = state.xWindow.end;
    if(e <= s) return s;
    const t = (x - pad.left) / Math.max(1, (w - pad.left - pad.right));
    const i = Math.round(s + t * (e - s));
    return Math.max(s, Math.min(e, i));
  }

  function drawAxesGrid(){
    const ctx = state.canvas.ctx; if(!ctx) return;
    const pad = state.canvas.padding;
    const w = state.canvas.width, h = state.canvas.height;
    // background
    ctx.fillStyle = '#0a0f1a';
    ctx.fillRect(0,0,w,h);
    // grid
    ctx.strokeStyle = '#1f2937';
    ctx.lineWidth = 1;
    ctx.beginPath();
    const yTicks = 4;
    for(let i=0;i<=yTicks;i++){
      const t = i / yTicks;
      const y = pad.top + t * (h - pad.top - pad.bottom);
      ctx.moveTo(pad.left, y);
      ctx.lineTo(w - pad.right, y);
    }
    ctx.stroke();
    // y-axis labels
    const min = (state.yRange.min==null? 0 : state.yRange.min);
    const max = (state.yRange.max==null? 1 : state.yRange.max);
    ctx.fillStyle = '#93c5fd';
    ctx.font = '12px ui-monospace, monospace';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    for(let i=0;i<=yTicks;i++){
      const v = max - (max - min) * (i / yTicks);
      const y = pad.top + (i / yTicks) * (h - pad.top - pad.bottom);
      ctx.fillText(v.toFixed(2), pad.left - 6, y);
    }
  }

  function drawPriceSeries(){
    const ctx = state.canvas.ctx; if(!ctx) return;
    const s = state.xWindow.start, e = state.xWindow.end;
    ctx.strokeStyle = '#60a5fa';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    let moved = false;
    for(let i=s;i<=e;i++){
      const val = Number(state.priceSeries[i]);
      if(!Number.isFinite(val)) continue;
      const x = indexToX(i);
      const y = priceToY(val);
      if(!moved){ ctx.moveTo(x,y); moved=true; }
      else { ctx.lineTo(x,y); }
    }
    ctx.stroke();
  }

  function drawCrosshair(){
    const ctx = state.canvas.ctx; if(!ctx) return;
    const pad = state.canvas.padding;
    const w = state.canvas.width, h = state.canvas.height;
    // Selected frame vertical
    if(state.idx >= state.xWindow.start && state.idx <= state.xWindow.end){
      const x = indexToX(state.idx);
      ctx.strokeStyle = '#334155';
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x, pad.top);
      ctx.lineTo(x, h - pad.bottom);
      ctx.stroke();
    }
    // Hover crosshair
    if(state.canvas.hoverX != null && state.canvas.hoverY != null){
      const x = Math.max(pad.left, Math.min(w - pad.right, state.canvas.hoverX));
      const y = Math.max(pad.top, Math.min(h - pad.bottom, state.canvas.hoverY));
      ctx.strokeStyle = '#64748b';
      ctx.beginPath();
      ctx.moveTo(x, pad.top);
      ctx.lineTo(x, h - pad.bottom);
      ctx.moveTo(pad.left, y);
      ctx.lineTo(w - pad.right, y);
      ctx.stroke();
      // Tooltip
      const idx = xToIndex(x);
      const price = Number(state.priceSeries[idx]);
      const label = `${state.timeSeries[idx] || ''}  ${Number(price).toFixed(4)}`;
      ctx.fillStyle = 'rgba(2,6,23,0.9)';
      // ensure font is set before measuring for stable width
      ctx.font = '12px ui-monospace, monospace';
      const tw = ctx.measureText(label).width;
      ctx.fillRect(x+8, y-14, tw + 10, 16);
      ctx.strokeStyle = '#1f2937';
      ctx.strokeRect(x+8, y-14, tw + 10, 16);
      ctx.fillStyle = '#e2e8f0';
      ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      ctx.fillText(label, x+13, y-6);
    }
  }

  function updateChartData(){
    // For canvas renderer, just redraw
    drawPrice();
  }

  // ---- Trade points computation and drawing ----
  function computeTradePoints(){
    const tp = {};
    const N = state.frames.length;
    for(let i=1;i<N;i++){
      const prev = state.frames[i-1];
      const cur = state.frames[i];
      const actorsPrev = prev.actors || {};
      const actorsCur = cur.actors || {};
      // iterate union of actor names
      const names = new Set([...Object.keys(actorsPrev), ...Object.keys(actorsCur)]);
      for(const name of names){
        const pPrev = Number((actorsPrev[name]?.pos ?? actorsPrev[name]?.position) ?? 0.0);
        const pCur = Number((actorsCur[name]?.pos ?? actorsCur[name]?.position) ?? 0.0);
        const d = pCur - pPrev;
        if(Math.abs(d) > 1e-9){
          if(!tp[name]) tp[name] = {buys: [], sells: []};
          if(d > 0){ tp[name].buys.push(i); }
          else { tp[name].sells.push(i); }
        }
      }
    }
    state.tradePoints = tp;
  }

  function drawTradeMarkers(){
    const ctx = state.canvas.ctx; if(!ctx) return;
    const s = state.xWindow.start, e = state.xWindow.end;
    const maxDots = 3000; let drawn = 0;

    // Aggregate counts per index across selected actors
    const buyCount = new Map();
    const sellCount = new Map();
    for(const name of state.selectedForDots){
      const pts = state.tradePoints[name];
      if(!pts) continue;
      for(const i of pts.buys){ if(i < s || i > e) continue; buyCount.set(i, (buyCount.get(i)||0)+1); }
      for(const i of pts.sells){ if(i < s || i > e) continue; sellCount.set(i, (sellCount.get(i)||0)+1); }
    }

    // Helper to get tier dots: 1 -> 1, 2-5 -> 2, >5 -> 3
    function tierDots(n){ if(!n) return 0; if(n===1) return 1; if(n<=5) return 2; return 3; }

    const dotR = 2.5;
    const baseGap = 4; // px gap from price line
    const vStep = 6;   // vertical distance between stacked dots

    // Outline for visibility on dark background
    function drawDot(x, y, color){
      ctx.beginPath(); ctx.arc(x, y, dotR+0.8, 0, Math.PI*2); ctx.fillStyle = 'rgba(2,6,23,0.85)'; ctx.fill();
      ctx.beginPath(); ctx.arc(x, y, dotR, 0, Math.PI*2); ctx.fillStyle = color; ctx.fill();
      drawn++;
    }

    // Iterate over indices present in either map
    const indices = new Set([...buyCount.keys(), ...sellCount.keys()]);
    const sorted = Array.from(indices).sort((a,b)=>a-b);
    for(const i of sorted){
      if(drawn >= maxDots) break;
      const x = indexToX(i);
      const yPrice = priceToY(Number(state.priceSeries[i]));

      // Buys: stack above the price line
      const bN = buyCount.get(i) || 0;
      const bT = tierDots(bN);
      for(let k=0;k<bT;k++){
        const y = yPrice - baseGap - k*vStep;
        drawDot(x, y, '#10b981');
        if(drawn >= maxDots) break;
      }
      if(drawn >= maxDots) break;

      // Sells: stack below the price line
      const sN = sellCount.get(i) || 0;
      const sT = tierDots(sN);
      for(let k=0;k<sT;k++){
        const y = yPrice + baseGap + k*vStep;
        drawDot(x, y, '#ef4444');
        if(drawn >= maxDots) break;
      }
      if(drawn >= maxDots) break;
    }
  }

  function drawPrice(){
    if(!state.canvas.ctx) initCanvas();
    // re-check in case of size changes
    resizeCanvas();
    if(!state.canvas.ctx) initCanvas();
    const ctx = state.canvas.ctx; if(!ctx) return;
    clampWindow();
    autoFitYIfNeeded();
    // clear and draw
    drawAxesGrid();
    drawPriceSeries();
    drawCrosshair();
    drawTradeMarkers();
  }

  function autoFitYIfNeeded(){
    if(state.yRange.min == null || state.yRange.max == null){ autoFitY(); }
  }

  // Redraw on resize for crisp canvas
  window.addEventListener('resize', () => { state.canvas.ctx = null; drawPrice(); });

  function renderTables(frame){
    // Unified Accounts table with selection, sorting, header filters, and P&L
    const rows = [];
    const actors = frame ? frame.actors : {};

    // Ensure baseline exists for actors present in this frame
    for(const name of Object.keys(actors||{})){
      if(!(name in state.pnlBase)){
        const s0 = actors[name] || {};
        const eq0 = Number(s0.equity ?? 0.0);
        const c0 = Number(s0.cash ?? 0.0);
        const p0 = Number((s0.pos ?? s0.position) ?? 0.0);
        state.pnlBase[name] = { equity0: eq0, cash0: c0, pos0: p0 };
      }
    }

    const nameFilter = (els.actorFilter.value || '').trim().toLowerCase();
    const nonZeroOnly = !!(els.nonZeroChk && els.nonZeroChk.checked);
    const hf = state.headerFilters || {};

    for(const name of Object.keys(actors||{})){
      if(nameFilter && !name.toLowerCase().includes(nameFilter)) continue;
      const s = actors[name] || {};
      const cash = Number(s.cash ?? 0.0);
      const pos = Number((s.pos ?? s.position) ?? 0.0);
      const equity = Number(s.equity ?? 0.0);
      const base = state.pnlBase[name] || { equity0: equity };
      const pnl = equity - Number(base.equity0 ?? 0.0);
      const denom = Math.max(1e-9, Math.abs(Number(base.equity0 ?? 0.0)));
      const pnlPct = (pnl / denom) * 100.0;
      if(nonZeroOnly){
        if(Math.abs(pos) < 1e-9 && Math.abs(equity) < 1e-9 && Math.abs(pnl) < 1e-9){
          continue;
        }
      }
      // header column filters
      if(hf.actor && !name.toLowerCase().includes(String(hf.actor).toLowerCase())) continue;
      function passRange(val, rng){
        if(!rng) return true;
        if(rng.min!=null && !(val >= Number(rng.min))) return false;
        if(rng.max!=null && !(val <= Number(rng.max))) return false;
        return true;
      }
      if(!passRange(cash, hf.cash)) continue;
      if(!passRange(pos, hf.position)) continue;
      if(!passRange(equity, hf.equity)) continue;
      if(!passRange(pnl, hf.pnl)) continue;
      if(!passRange(pnlPct, hf.pnlPct)) continue;
      rows.push({ actor: name, cash, position: pos, equity, pnl, pnlPct });
    }

    // Sorting
    const sortKey = state.tableSort && state.tableSort.key || 'actor';
    const dir = state.tableSort && state.tableSort.dir || 1;
    rows.sort((a,b)=>{
      const av = a[sortKey]; const bv = b[sortKey];
      if(typeof av === 'string' || typeof bv === 'string'){
        return dir * String(av).localeCompare(String(bv));
      }
      return dir * ((av < bv) ? -1 : (av > bv ? 1 : 0));
    });

    // Render table with selection column and filter row
    let html = '<table><thead>'+
      '<tr>'+
      '<th style="width:34px"><input type="checkbox" id="selectAllChk" title="Select all visible for trade markers" /></th>'+
      '<th data-key="actor">Actor'+(sortKey==='actor'?` <span class="sort">${dir>0?'▲':'▼'}</span>`:'')+'</th>'+
      '<th data-key="cash">Cash'+(sortKey==='cash'?` <span class="sort">${dir>0?'▲':'▼'}</span>`:'')+'</th>'+
      '<th data-key="position">Position'+(sortKey==='position'?` <span class="sort">${dir>0?'▲':'▼'}</span>`:'')+'</th>'+
      '<th data-key="equity">Equity'+(sortKey==='equity'?` <span class="sort">${dir>0?'▲':'▼'}</span>`:'')+'</th>'+
      '<th data-key="pnl">P&L'+(sortKey==='pnl'?` <span class="sort">${dir>0?'▲':'▼'}</span>`:'')+'</th>'+
      '<th data-key="pnlPct">P&L %'+(sortKey==='pnlPct'?` <span class="sort">${dir>0?'▲':'▼'}</span>`:'')+'</th>'+
      '</tr>'+
      '<tr class="filter-row">'+
      '<th></th>'+
      '<th><input type="text" class="flt" data-col="actor" placeholder="filter..." value="'+(hf.actor||'')+'" /></th>'+
      '<th><input type="number" step="0.01" class="flt" data-col="cash" data-which="min" placeholder="min" value="'+(hf.cash?.min??'')+'" />'+
      ' <input type="number" step="0.01" class="flt" data-col="cash" data-which="max" placeholder="max" value="'+(hf.cash?.max??'')+'" /></th>'+
      '<th><input type="number" step="0.0001" class="flt" data-col="position" data-which="min" placeholder="min" value="'+(hf.position?.min??'')+'" />'+
      ' <input type="number" step="0.0001" class="flt" data-col="position" data-which="max" placeholder="max" value="'+(hf.position?.max??'')+'" /></th>'+
      '<th><input type="number" step="0.01" class="flt" data-col="equity" data-which="min" placeholder="min" value="'+(hf.equity?.min??'')+'" />'+
      ' <input type="number" step="0.01" class="flt" data-col="equity" data-which="max" placeholder="max" value="'+(hf.equity?.max??'')+'" /></th>'+
      '<th><input type="number" step="0.01" class="flt" data-col="pnl" data-which="min" placeholder="min" value="'+(hf.pnl?.min??'')+'" />'+
      ' <input type="number" step="0.01" class="flt" data-col="pnl" data-which="max" placeholder="max" value="'+(hf.pnl?.max??'')+'" /></th>'+
      '<th><input type="number" step="0.01" class="flt" data-col="pnlPct" data-which="min" placeholder="min%" value="'+(hf.pnlPct?.min??'')+'" />'+
      ' <input type="number" step="0.01" class="flt" data-col="pnlPct" data-which="max" placeholder="max%" value="'+(hf.pnlPct?.max??'')+'" /></th>'+
      '</tr>'+
      '</thead><tbody>';

    // Track if all visible are selected for master checkbox state
    let allVisibleSelected = rows.length > 0;

    for(const r of rows){
      const selected = state.selectedForDots.has(r.actor);
      if(!selected) allVisibleSelected = false;
      const pnlColor = r.pnl > 1e-9 ? '#10b981' : (r.pnl < -1e-9 ? '#ef4444' : '#e2e8f0');
      html += `<tr>`+
        `<td><input type="checkbox" class="select-actor" data-actor="${r.actor}" ${selected? 'checked':''} /></td>`+
        `<td>${r.actor}</td>`+
        `<td>${r.cash.toFixed(2)}</td>`+
        `<td>${r.position.toFixed(4)}</td>`+
        `<td>${r.equity.toFixed(2)}</td>`+
        `<td style="color:${pnlColor}">${r.pnl.toFixed(2)}</td>`+
        `<td style="color:${pnlColor}">${r.pnlPct.toFixed(2)}%</td>`+
        `</tr>`;
    }
    html += '</tbody></table>';
    els.accounts.innerHTML = html;

    // Set master checkbox checked state after DOM insertion
    const master = document.getElementById('selectAllChk');
    if(master){ master.checked = allVisibleSelected; }
  }

  // ---- Parameters panel helpers ----
  function toPrettyJSON(obj){ try { return JSON.stringify(obj, null, 2); } catch(e){ return '{}'; } }
  async function loadDefaultConfig(){
    try{
      const res = await fetch('/api/config/default');
      const cfg = await res.json();
      state.defaultConfig = cfg;
      els.configEditor.value = toPrettyJSON(cfg);
    }catch(err){ console.warn('default config load failed', err); }
  }
  async function fillStrategyDefaults(){
    // Merge PARAM_SPEC defaults into actors[].strategy for missing fields
    let cfg;
    try{ cfg = JSON.parse(els.configEditor.value || '{}'); }
    catch(err){ alert('Invalid JSON in config editor'); return; }
    try{
      const res = await fetch('/api/components');
      const comp = await res.json();
      const strategies = comp.strategies || [];
      const stratMap = {};
      for(const s of strategies){ stratMap[s.class] = s.params || {}; }
      if(Array.isArray(cfg.actors)){
        for(const a of cfg.actors){
          const strat = a.strategy || {};
          const cls = strat.class;
          if(cls && stratMap[cls]){
            const spec = stratMap[cls];
            // merge defaults for keys not present
            for(const [k, meta] of Object.entries(spec)){
              if(!(k in strat)){
                if(meta && Object.prototype.hasOwnProperty.call(meta, 'default')){
                  strat[k] = meta.default;
                }
              }
            }
            a.strategy = strat;
          }
        }
      }
      els.configEditor.value = toPrettyJSON(cfg);
    }catch(err){ console.warn('fillStrategyDefaults failed', err); }
  }
  function safeInt(v){ const n = parseInt(v, 10); return isNaN(n) ? null : n; }
  async function runWithParams(){
    let cfg;
    try{ cfg = JSON.parse(els.configEditor.value || '{}'); }
    catch(err){ alert('Invalid JSON in config editor'); return; }
    const body = {
      config: cfg,
      runtime: { realtime: !!els.realtimeChk.checked, speed: Number(els.speedInput.value||1) },
      branching: {
        from_csv: els.fromCsvInput.value && els.fromCsvInput.value.trim() ? els.fromCsvInput.value.trim() : null,
        start_step: safeInt(els.startStepInput.value),
        steps: safeInt(els.stepsInput.value),
        label: els.labelInput.value && els.labelInput.value.trim() ? els.labelInput.value.trim() : null,
      }
    };
    try{
      els.runBtn.disabled = true; setStatus('running...');
      const res = await fetch('/api/run', { method: 'POST', headers: { 'Content-Type':'application/json' }, body: JSON.stringify(body) });
      const out = await res.json();
      if(!res.ok){ console.error('run failed', out); alert('Run failed: '+(out.error||res.status)); setStatus('error'); }
      else {
        setStatus('completed');
        await fetchFiles(); await fetchTree();
        if(out.csv){ els.fileSelect.value = out.csv; await loadSelected(); }
      }
    }catch(err){ console.error(err); alert('Run failed'); setStatus('error'); }
    finally{ els.runBtn.disabled = false; }
  }

  function useCurrentAsBranch(){
    const name = els.fileSelect.value;
    if(name){ els.fromCsvInput.value = ('outputs\\' + name); }
    els.startStepInput.value = Math.max(0, state.idx);
  }

  function play(){
    if(state.playing || state.frames.length === 0) return;
    state.playing = true;
    setStatus('playing');
    const intervalMs = 250; // base frame interval
    clearInterval(state.timer);
    state.timer = setInterval(()=>{
      if(!state.playing) return;
      step(1);
    }, intervalMs / Math.max(0.25, state.speed));
  }

  function pause(){
    state.playing = false;
    setStatus('paused');
    clearInterval(state.timer);
  }

  function step(delta){
    if(state.frames.length === 0) return;
    let next = (state.idx < 0 ? 0 : state.idx) + delta;
    next = Math.max(0, Math.min(state.frames.length - 1, next));
    if(next !== state.idx){
      state.idx = next;
      renderCurrent();
    }
  }

  function jumpTo(index){
    if(state.frames.length === 0) return;
    const i = Math.max(0, Math.min(state.frames.length - 1, Number(index)||0));
    state.idx = i;
    renderCurrent();
  }

  // wiring
  els.refreshBtn.addEventListener('click', ()=>{ fetchFiles(); fetchTree(); });
  els.fileSelect.addEventListener('change', loadSelected);
  els.playBtn.addEventListener('click', play);
  els.pauseBtn.addEventListener('click', pause);
  els.stepBackBtn.addEventListener('click', ()=>{ pause(); step(-1); });
  els.stepFwdBtn.addEventListener('click', ()=>{ pause(); step(1); });
  els.jumpBtn.addEventListener('click', ()=>{ pause(); jumpTo(els.jumpInput.value); });
  els.speedRange.addEventListener('input', ()=>{
    state.speed = Number(els.speedRange.value);
    els.speedLabel.textContent = state.speed.toFixed(2)+'x';
    if(state.playing){
      pause();
      play();
    }
  });
  els.applyFilterBtn.addEventListener('click', ()=>{
    const txt = els.actorFilter.value.trim();
    state.focusActors = txt ? txt.split(',').map(s=>s.trim()).filter(Boolean) : null;
    renderCurrent();
  });
  // Accounts table: sort header click via delegation
  if(els.accounts){
    els.accounts.addEventListener('click', (e)=>{
      // Sorting on header click
      const th = e.target.closest('th');
      if(th && th.hasAttribute('data-key')){
        const key = th.getAttribute('data-key');
        if(key){
          if(state.tableSort.key === key){ state.tableSort.dir = -state.tableSort.dir; }
          else { state.tableSort.key = key; state.tableSort.dir = 1; }
          renderCurrent();
          return;
        }
      }
      // Per-row selection checkbox
      const cb = e.target.closest('input.select-actor');
      if(cb){
        const actor = cb.getAttribute('data-actor');
        if(actor){
          if(cb.checked) state.selectedForDots.add(actor); else state.selectedForDots.delete(actor);
          drawPrice(); // only chart update needed
        }
        return;
      }
      // Master select all
      const master = e.target.id === 'selectAllChk' ? e.target : null;
      if(master){
        const check = !!master.checked;
        // add/remove all actors currently visible in the table
        const boxes = els.accounts.querySelectorAll('tbody input.select-actor');
        boxes.forEach(b=>{
          const actor = b.getAttribute('data-actor');
          if(!actor) return;
          b.checked = check;
          if(check) state.selectedForDots.add(actor); else state.selectedForDots.delete(actor);
        });
        drawPrice();
        return;
      }
    });
    // Header filter inputs (delegated)
    let filterDebounce = null;
    els.accounts.addEventListener('input', (e)=>{
      const inp = e.target.closest('input.flt');
      if(!inp) return;
      const col = inp.getAttribute('data-col');
      const which = inp.getAttribute('data-which');
      if(!col){ return; }
      if(col === 'actor'){
        state.headerFilters.actor = inp.value || '';
      } else {
        const obj = state.headerFilters[col] || {min:null,max:null};
        if(which === 'min'){ obj.min = inp.value === '' ? null : Number(inp.value); }
        else if(which === 'max'){ obj.max = inp.value === '' ? null : Number(inp.value); }
        state.headerFilters[col] = obj;
      }
      // debounce re-render
      if(filterDebounce) clearTimeout(filterDebounce);
      filterDebounce = setTimeout(()=>{ renderCurrent(); }, 150);
    });
  }
  if(els.nonZeroChk){ els.nonZeroChk.addEventListener('change', ()=>{ renderCurrent(); }); }
  // params panel wiring
  els.loadDefaultBtn.addEventListener('click', loadDefaultConfig);
  els.useCurrentBtn.addEventListener('click', useCurrentAsBranch);
  els.fillStratBtn.addEventListener('click', fillStrategyDefaults);
  els.runBtn.addEventListener('click', runWithParams);

  // chart zoom buttons
  if(els.xZoomOutBtn) els.xZoomOutBtn.addEventListener('click', ()=>{ pause(); zoomX(1.25); });
  if(els.xZoomInBtn) els.xZoomInBtn.addEventListener('click', ()=>{ pause(); zoomX(0.8); });
  if(els.yZoomOutBtn) els.yZoomOutBtn.addEventListener('click', ()=>{ pause(); zoomY(1.25); });
  if(els.yZoomInBtn) els.yZoomInBtn.addEventListener('click', ()=>{ pause(); zoomY(0.8); });
  if(els.autoXBtn) els.autoXBtn.addEventListener('click', ()=>{ pause(); setFullXWindow(); updateChartData(); });
  if(els.autoYBtn) els.autoYBtn.addEventListener('click', ()=>{ pause(); autoFitY(); updateChartData(); });
  if(els.autoBothBtn) els.autoBothBtn.addEventListener('click', ()=>{ pause(); autoFitBoth(); });

  // keyboard shortcuts
  document.addEventListener('keydown', (e)=>{
    if(e.code === 'Space'){
      e.preventDefault();
      if(state.playing) pause(); else play();
    }else if(e.code === 'ArrowLeft'){
      pause(); step(-1);
    }else if(e.code === 'ArrowRight'){
      pause(); step(1);
    }else if((e.key === '+' || e.key === '=') && e.ctrlKey){
      // Ctrl + plus => zoom in X
      e.preventDefault(); pause(); zoomX(0.8);
    }else if((e.key === '-' || e.key === '_') && e.ctrlKey){
      // Ctrl + minus => zoom out X
      e.preventDefault(); pause(); zoomX(1.25);
    }else if((e.key === '+' || e.key === '=') && e.shiftKey){
      // Shift + plus => zoom in Y
      e.preventDefault(); pause(); zoomY(0.8);
    }else if((e.key === '-' || e.key === '_') && e.shiftKey){
      // Shift + minus => zoom out Y
      e.preventDefault(); pause(); zoomY(1.25);
    }else if(e.key === 'a' || e.key === 'A'){
      e.preventDefault(); pause(); autoFitBoth();
    }
  });

  // init
  fetchFiles().then(()=>{
    if(els.fileSelect.options.length > 0){ loadSelected(); }
  });
  fetchTree();
  loadDefaultConfig();
})();
