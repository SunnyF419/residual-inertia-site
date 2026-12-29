'use strict';
(() => {
  const form = document.querySelector('.lens-form');
  if (!form) return;
  const $ = selector => document.querySelector(selector);
  const input = form.querySelector('input');
  const status = $('.lens-response p');
  const suggestions = $('.lens-suggestions');
  const overview = $('.coverage-all');
  const detail = $('.lens-result');
  const grid = detail.querySelector('.lens-grid');
  const dates = detail.querySelector('.lens-period');
  const range = dates.querySelector('input');
  const tr = (cn, en) => document.documentElement.lang === 'en' ? en : cn;
  const labels = [...document.querySelectorAll('#pool-0 [data-factor-name]')].map(el=>[el.dataset.factorName,el.textContent]);
  const pool = () => $('.coverage-controls [aria-pressed=true]').dataset.pool;
  const noResults = tr('未找到匹配的公司。', 'No matching companies.');
  let pending, companyId, universe = pool(), data, selected, table;
  const el = (tag, content, name) => {
    const item = document.createElement(tag);
    if (content != null) item.textContent = content;
    if (name) item.className = name;
    return item;
  };
  function message(text) {
    status.textContent = text;
    status.hidden = !text;
    suggestions.replaceChildren();
    suggestions.hidden = true;
  }
  function reset(clear = true) {
    pending?.abort();
    pending = companyId = data = undefined;
    message('');
    if (clear) input.value = '';
    detail.hidden = true;
    overview.hidden = false;
    form.removeAttribute('aria-busy');
  }
  async function publicData(action, selectedPool, params, controller) {
    const query = new URLSearchParams({
      factor_endpoint: action, pool: selectedPool, value_version: 'four', lang: tr('zh','en'), ...params
    });
    const timer = setTimeout(() => controller.abort('timeout'), 18000);
    try {
      const response = await fetch('/api/research/session?' + query, {
        credentials: 'omit', cache: 'no-store', signal: controller.signal, headers: {Accept:'application/json'}
      });
      if (!response.ok) throw Error();
      const body = await response.json();
      if (body.pool !== selectedPool || body.value_version !== 'four') throw Error();
      return body;
    } finally {
      clearTimeout(timer);
    }
  }
  const validDate = value => typeof value === 'string' && /^\d{4}-\d\d-\d\d$/.test(value);
  function identity(row) {
    const id = Number(row.permco);
    if (!Number.isSafeInteger(id) || id <= 0) throw Error();
    return {id, ticker:String(row.ticker || ''), name:String(row.company_name || ''),
      from:String(row.first_month || '').slice(0,10), to:String(row.last_month || '').slice(0,10)};
  }
  function companyScores(result, id) {
    const company = identity(result.company);
    if (company.id !== id || !Array.isArray(result.history)) throw Error();
    const history = result.history.map(row => {
      if (Number(row.permco) !== id || !validDate(row.as_of)) throw Error();
      const factors = {};
      for (const [key] of labels) {
        const values = {};
        for (const field of ['score','market_rank','market_n','industry_rank','industry_n']) {
          const v = row[key + '_' + field];
          values[field] = Number.isFinite(v) ? v : null;
        }
        factors[key] = values;
      }
      return {date:row.as_of, factors};
    }).sort((a,b) => a.date.localeCompare(b.date)).slice(-60);
    return {company, history};
  }
  // The universe summary can load independently of a company lookup.
  async function loadPool(button) {
    const panel = document.getElementById(button.getAttribute('aria-controls'));
    const info = panel.querySelector('p');
    const chart = panel.querySelector('.coverage-list').parentElement;
    if (!chart.hidden || panel.hasAttribute('aria-busy')) return;
    panel.setAttribute('aria-busy','true');
    info.textContent = tr('正在读取股票池…', 'Loading universe…');
    try {
      const {meta} = await publicData('meta', button.dataset.pool, {}, new AbortController());
      const n = meta.companies;
      if (!Number.isSafeInteger(n) || n <= 0 || !validDate(meta.end)) throw Error();
      for (const name of chart.querySelectorAll('[data-factor-name]')) {
        const row = name.parentElement;
        const count = meta.factor_coverage[name.dataset.factorName].companies;
        if (!Number.isSafeInteger(count) || count < 0 || count > n) throw Error();
        const share = count * 100 / n;
        row.querySelector('strong').textContent = count.toLocaleString('en-US');
        row.querySelector('i').style.width = share + '%';
        row.lastElementChild.textContent = share.toFixed(1) + '%';
      }
      const total = n.toLocaleString('en-US');
      info.textContent = tr('截至 ' + meta.end + ' · 历史入池公司 ' + total + ' 家', total + ' companies · Through ' + meta.end);
      chart.hidden = false;
    } catch {
      const retry = el('button',tr('重试','Retry'));
      retry.type = 'button';
      retry.addEventListener('click',()=>loadPool(button));
      info.replaceChildren(tr('股票池暂时无法读取。','Universe unavailable. '),retry);
    } finally {
      panel.removeAttribute('aria-busy');
    }
  }
  async function fetchData(action, params, waiting) {
    pending?.abort();
    const request = new AbortController();
    pending = request;
    form.setAttribute('aria-busy','true');
    message(waiting);
    try {
      const result = await publicData(action, pool(), params, request);
      if (pending !== request || request.signal.aborted) return;
      message('');
      return action === 'search'
        ? {results:result.results.slice(0,10).map(identity)}
        : companyScores(result, params.id);
    } catch {
      if (pending === request) {
        message(tr('查询暂不可用，请重试或打开完整版。', 'Search is unavailable. Retry or open the full workspace.'));
      }
    } finally {
      if (pending === request) form.removeAttribute('aria-busy');
    }
  }

  const svgNS = 'http://www.w3.org/2000/svg';
  function svgNode(tag, attrs) {
    const node = document.createElementNS(svgNS,tag);
    for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
    return node;
  }
  function trace(key) {
    const points = data.history.map(row => row.factors[key].score);
    const last = Math.max(1, points.length-1);
    const height = Math.max(1,...points.filter(Number.isFinite).map(Math.abs));
    const svg = svgNode('svg', {viewBox:'0 0 168 44',fill:'none','aria-hidden':'true'});
    const x = i => 5 + i/last * 158;
    const y = v => 22 - 18 * v/height;
    let path = '';
    let previous;
    const months = data.history.map(({date})=>Number(date.slice(0,4))*12 + Number(date.slice(5,7)));
    points.forEach((score,i)=>{
      if (!Number.isFinite(score)) return;
      const connected = previous === i - 1 && months[i] - months[i-1] === 1;
      path += (connected ? 'L' : 'M') + x(i).toFixed(2) + ' ' + y(score).toFixed(2);
      previous = i;
    });
    const focus = svgNode('circle',{r:'3.5',fill:'currentColor'});
    svg.append(svgNode('path',{d:'M5 22h158',stroke:'#c5cec5','stroke-dasharray':'2 4'}),
      svgNode('path',{d:path,stroke:'currentColor','stroke-width':'1.65','stroke-linejoin':'round'}), focus);
    function mark(i) {
      focus.setAttribute('opacity', Number.isFinite(points[i]) ? '1' : '0');
      focus.setAttribute('cx', x(i));
      focus.setAttribute('cy', y(points[i] || 0));
    }
    return {svg,mark};
  }

  function rank(value,n) {
    if (!Number.isInteger(value) || !(n > 0)) return '—';
    return value.toLocaleString('en-US')+' / '+n.toLocaleString('en-US');
  }
  function show(i) {
    const row = data.history[i];
    range.setAttribute('aria-valuetext',row.date);
    selected.textContent = row.date;
    selected.dateTime = row.date;
    dates.querySelector('output').textContent = row.date;
    for (const {key,score,market,industry,mark} of table) {
      const entry = row.factors[key];
      score.textContent = Number.isFinite(entry.score) ? entry.score.toFixed(2) : '—';
      market.textContent = rank(entry.market_rank,entry.market_n);
      industry.textContent = rank(entry.industry_rank,entry.industry_n);
      mark(i);
    }
  }
  function render() {
    const {company,history} = data;
    const heading = detail.querySelector('h2');
    heading.textContent = company.ticker || company.name;
    selected = el('time');
    detail.querySelector('.company-bar p').replaceChildren(company.ticker ? company.name + ' · ' : '',selected);
    const captions = [tr('因子','Factor'),tr('Z 值','Z-score'),tr('市场排名','Market rank'),tr('行业排名','Industry rank'),tr('评分走势','Score history')];
    const head = el('div',null,'lens-grid-head');
    head.append(...captions.map(label=>el('span',label)));
    grid.replaceChildren(head);
    table = labels.map(([key,label])=>{
      const row = el('div',null,'lens-row');
      const score = el('strong'), market = el('span'), industry = el('span');
      const {svg,mark} = trace(key);
      [score,market,industry].forEach((item,index)=>{item.dataset.label = captions[index+1];});
      row.append(el('span',label),score,market,industry,svg);
      grid.append(row);
      return {key,score,market,industry,mark};
    });
    if (!dates.querySelector('output')) {
      const output = el('output');
      output.setAttribute('aria-hidden','true');
      dates.append(output);
    }
    range.max = history.length-1;
    range.value = range.max;
    const [start, end] = dates.querySelectorAll('time');
    start.textContent = start.dateTime = history[0].date;
    end.textContent = end.dateTime = history.at(-1).date;
    dates.hidden = history.length < 2;
    show(history.length-1);
    overview.hidden = true;
    detail.hidden = false;
    heading.focus({preventScroll:true});
  }
  async function profile(company) {
    companyId = company.id;
    input.value = company.ticker || company.name;
    const result = await fetchData('company', {id:company.id, window:'60'}, tr('正在读取公司评分…','Loading factor scores…'));
    if (!result) return;
    if (!result.history.length) {
      reset(false);
      message(tr('该股票池中暂无这家公司的评分。','No scores for this company in this universe.'));
      return;
    }
    data = result;
    render();
  }
  async function search() {
    const q = input.value.trim();
    reset(false);
    if (!q) return;
    const result = await fetchData('search',{q},tr('正在查找公司…','Finding companies…'));
    if (!result) return;
    if (!result.results.length) return message(noResults);
    if (result.results.length === 1) return profile(result.results[0]);
    for (const item of result.results) {
      const choice = el('button');
      choice.type = 'button';
      choice.append(el('span',[item.ticker,item.name].filter(Boolean).join(' · ')),el('small',item.from.slice(0,7)+' — '+item.to.slice(0,7)));
      choice.addEventListener('click',()=>profile(item));
      suggestions.append(choice);
    }
    suggestions.hidden = false;
    status.textContent = tr('请选择公司','Choose a company');
    status.hidden = false;
  }
  range.addEventListener('input',()=>show(Number(range.value)));
  form.addEventListener('submit',event=>{event.preventDefault();search();});
  input.addEventListener('input',()=>reset(false));
  $('.lens-back').addEventListener('click',()=>{reset();input.focus();});
  const controls = $('.coverage-controls');
  loadPool(controls.querySelector('[aria-pressed=true]'));
  controls.addEventListener('click',event=>{
    const next = event.target.closest('button[data-pool]');
    if (!next || universe === next.dataset.pool) return;
    for (const button of controls.querySelectorAll('button[data-pool]')) {
      button.setAttribute('aria-pressed',String(next === button));
      document.getElementById(button.getAttribute('aria-controls')).hidden = next !== button;
    }
    universe = next.dataset.pool;
    loadPool(next);
    const current = data?.company;
    const active = !!companyId || !suggestions.hidden || form.hasAttribute('aria-busy');
    reset(false);
    if (current) profile(current);
    else if (active) search();
  });
})();
