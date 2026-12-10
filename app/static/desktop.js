/* 剧探电脑版专用：放在网站的 app.js 前面运行。
   1. 追剧清单：浏览器的 localStorage 跟着端口走，所以同时存到本机 data/mine.json，打开时先放回来。
   2. 左下角「电脑版」：资料更新情况、立即更新、新版本提醒、复制诊断信息。
   3. 第一次打开时的说明。 */
(function () {
  'use strict';

  // ---------- 1. 追剧清单存到本机 ----------
  try {
    const x = new XMLHttpRequest();
    x.open('GET', '/api/mine', false);   // 同步读：要赶在网站脚本读 localStorage 之前
    x.send();
    if (x.status === 200) {
      const saved = JSON.parse(x.responseText || '{}');
      for (const k of Object.keys(saved)) localStorage.setItem(k, saved[k]);
    }
  } catch (e) { /* 读不到就用浏览器里现有的 */ }

  let pushTimer = null;
  const pushMine = () => {
    clearTimeout(pushTimer);
    pushTimer = setTimeout(() => {
      const all = {};
      for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); all[k] = localStorage.getItem(k); }
      fetch('/api/mine', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(all) }).catch(() => {});
    }, 300);
  };
  const origSet = Storage.prototype.setItem, origRemove = Storage.prototype.removeItem;
  Storage.prototype.setItem = function (k, v) { origSet.call(this, k, v); if (this === localStorage) pushMine(); };
  Storage.prototype.removeItem = function (k) { origRemove.call(this, k); if (this === localStorage) pushMine(); };
  pushMine();   // 浏览器里原来就有、本机还没存的，也存一份

  // ---------- 2. 电脑版面板 ----------
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const api = async (path, body) => {
    const r = await fetch(path, body === undefined ? { cache: 'no-store' } :
      { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || '出了点问题，再试一次');
    return j;
  };
  const when = ts => {
    if (!ts) return '还没有';
    const d = new Date(ts * 1000), m = Math.round((Date.now() - d) / 60000);
    if (m < 2) return '刚刚';
    if (m < 60) return `${m} 分钟前`;
    if (m < 60 * 24) return `${Math.round(m / 60)} 小时前`;
    return `${d.getMonth() + 1} 月 ${d.getDate()} 日`;
  };

  const until = ts => {
    const h = Math.round((ts * 1000 - Date.now()) / 3.6e6);
    return h < 1 ? '不到 1 小时后' : h < 48 ? `${h} 小时后` : `${Math.round(h / 24)} 天后`;
  };

  let S = null, firstData = null, dlg = null, toastTimer = null;

  function toast(html, keep) {
    let t = document.getElementById('dsk-toast');
    if (!t) { t = document.createElement('div'); t.id = 'dsk-toast'; t.setAttribute('role', 'status'); document.body.appendChild(t); }
    t.innerHTML = html; t.hidden = false;
    clearTimeout(toastTimer);
    if (!keep) toastTimer = setTimeout(() => { t.hidden = true; }, 4000);
  }

  function mountButton() {
    if (document.getElementById('dsk-btn')) return;
    const foot = document.getElementById('foot');
    if (!foot) return;
    const b = document.createElement('button');
    b.id = 'dsk-btn'; b.type = 'button';
    b.innerHTML = '<span class="dsk-dot" hidden></span>电脑版<span class="dsk-sub"></span>';
    b.addEventListener('click', openPanel);
    foot.after(b);
  }

  function paintButton() {
    const b = document.getElementById('dsk-btn');
    if (!b || !S) return;
    const d = S.data;
    const sub = d.running ? (d.progress || '正在更新…') : `v${S.version}`, dot = !(S.update.newer || d.error);
    const subEl = b.querySelector('.dsk-sub'), dotEl = b.querySelector('.dsk-dot');
    if (subEl.textContent !== sub) subEl.textContent = sub;
    if (dotEl.hidden !== dot) dotEl.hidden = dot;
  }

  function panelHTML() {
    const d = S.data, u = S.update;
    const next = d.next_at ? until(d.next_at) : '';
    return `
      <div class="dsk-head"><h2>剧探 电脑版</h2><button class="dsk-x" type="button" aria-label="关闭">✕</button></div>
      ${u.newer ? `<div class="dsk-new"><b>有新版本 v${esc(u.latest)}</b>（你现在是 v${esc(u.current)}）
          ${u.notes ? `<p>${esc(u.notes).replace(/\n/g, '<br>')}</p>` : ''}
          <a class="btn primary sm" href="${esc(u.url)}" target="_blank" rel="noopener">去下载</a>
          <span class="dsk-muted">下载后直接安装，你的追剧清单会保留。</span></div>` : ''}
      <section>
        <h3>剧集资料</h3>
        <p>现在有 <b>${d.count}</b> 部剧，资料日期 ${esc(d.updated || '—')}。</p>
        <p class="dsk-muted">${d.source === 'downloaded' ? `上次从网站更新：${when(d.synced_at)}` : '用的是程序自带的资料'}
          ${d.auto ? ` · 每 72 小时自动更新${next && d.synced_at ? `，下次大约 ${esc(next)}` : ''}` : ' · 自动更新已关'}</p>
        ${d.running ? `<p class="dsk-progress">${esc(d.progress || '正在更新…')}</p>` : ''}
        ${d.error ? `<p class="dsk-err">${esc(d.error)}</p>` : d.message && !d.running ? `<p class="dsk-ok">${esc(d.message)}</p>` : ''}
        <div class="dsk-row">
          <button class="btn primary sm" id="dsk-sync" ${d.running ? 'disabled' : ''}>${d.running ? '正在更新…' : '现在更新'}</button>
          <label class="dsk-switch"><input type="checkbox" id="dsk-auto" ${d.auto ? 'checked' : ''}> 每 72 小时自动更新</label>
        </div>
      </section>
      <section>
        <h3>程序</h3>
        <p>版本 v${esc(S.version)}${u.latest && !u.newer ? '，已经是最新' : ''}。${S.mine.entries ? `追剧清单等记录存在这台电脑上（${S.mine.entries} 条）。` : '追剧清单会存在这台电脑上。'}</p>
        <div class="dsk-row">
          <label class="dsk-switch"><input type="checkbox" id="dsk-upd" ${u.enabled ? 'checked' : ''}> 有新版本时提醒我</label>
        </div>
      </section>
      <section>
        <h3>遇到问题</h3>
        <p class="dsk-muted">复制一段诊断信息发给作者：只有版本、系统、剧的数量和报错，没有你的追剧记录。</p>
        <div class="dsk-row">
          <button class="btn sm" id="dsk-diag">复制诊断信息</button>
          ${d.source === 'downloaded' ? '<button class="btn sm ghost" id="dsk-reset">资料显示不对？恢复成自带的</button>' : ''}
        </div>
        <p class="dsk-muted">网站版：<a href="https://yuanshengbo8-sketch.github.io/dramascout/" target="_blank" rel="noopener">yuanshengbo8-sketch.github.io/dramascout</a></p>
      </section>`;
  }

  function wirePanel() {
    dlg.querySelector('.dsk-x').onclick = () => dlg.close();
    dlg.querySelector('#dsk-sync').onclick = async () => {
      try { S.data = await api('/api/sync', {}); render(); poll(1500); } catch (e) { toast(esc(e.message)); }
    };
    dlg.querySelector('#dsk-auto').onchange = async e => {
      await api('/api/settings', { auto_sync: e.target.checked }); await refresh();
    };
    dlg.querySelector('#dsk-upd').onchange = async e => {
      await api('/api/settings', { check_update: e.target.checked }); await refresh();
    };
    dlg.querySelector('#dsk-diag').onclick = async () => {
      const { text } = await api('/api/diagnostics');
      try { await navigator.clipboard.writeText(text); toast('诊断信息已复制，粘贴发给作者就行'); }
      catch { prompt('复制下面这段发给作者：', text); }
    };
    const r = dlg.querySelector('#dsk-reset');
    if (r) r.onclick = async () => {
      if (!confirm('删掉下载的资料，回到程序自带的那份？追剧清单不受影响。')) return;
      S.data = await api('/api/sync/reset', {}); location.reload();
    };
  }

  function render() {
    paintButton();
    if (dlg && dlg.open) {
      const focused = document.activeElement && document.activeElement.id;
      dlg.innerHTML = panelHTML(); wirePanel();
      if (focused) dlg.querySelector('#' + focused)?.focus();
    }
  }

  function openPanel() {
    if (!S) return;
    if (!dlg) {
      dlg = document.createElement('dialog'); dlg.id = 'dsk-panel';
      dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
      document.body.appendChild(dlg);
    }
    dlg.innerHTML = panelHTML(); wirePanel(); dlg.showModal();
    refresh();
  }

  async function refresh() {
    try { S = await api('/api/state'); } catch { return; }
    if (!firstData) firstData = { updated: S.data.updated, count: S.data.count, source: S.data.source };
    else if (!S.data.running && (S.data.updated !== firstData.updated || S.data.count !== firstData.count || S.data.source !== firstData.source)) {
      firstData = { updated: S.data.updated, count: S.data.count, source: S.data.source };
      toast(`剧集资料更新好了：现在 ${S.data.count} 部。<button class="btn primary sm" onclick="location.reload()">刷新看看</button>`, true);
    }
    render();
    if (S.data.running) poll(1500);
  }

  let pollTimer = null;
  function poll(ms) { clearTimeout(pollTimer); pollTimer = setTimeout(refresh, ms); }

  // ---------- 3. 第一次打开的说明 ----------
  function welcome() {
    if (!S || S.settings.welcome_done) return;
    const w = document.createElement('dialog'); w.id = 'dsk-welcome';
    w.innerHTML = `
      <h2>欢迎用剧探电脑版</h2>
      <ol>
        <li><b>挑剧</b>：「发现」看本月最火和新开播的剧，「热度榜」按点赞排，也可以按题材筛。</li>
        <li><b>去看</b>：点开一部剧，每一集都有「去抖音看」，会在浏览器里打开原作者的视频。</li>
        <li><b>追剧</b>：喜欢的点「追剧」，在「我的追剧」里看更新到第几集。记录存在这台电脑上。</li>
        <li><b>不用管更新</b>：程序开着时每 72 小时自动下载最新的剧；左下角「电脑版」里也能马上更新。</li>
      </ol>
      <p class="dsk-muted">关掉黑色的小窗口就是退出程序。下次从开始菜单或桌面的「剧探」打开。</p>
      <div class="dsk-row"><button class="btn primary" id="dsk-go">开始挑剧</button></div>`;
    document.body.appendChild(w);
    w.querySelector('#dsk-go').onclick = () => { w.close(); api('/api/settings', { welcome_done: true }).catch(() => {}); };
    w.addEventListener('cancel', () => api('/api/settings', { welcome_done: true }).catch(() => {}));
    w.showModal();
  }

  function start() {
    // 网站脚本会重画侧栏，按钮被冲掉就再放回去
    // 只在按钮不见了时才放回去；只看侧栏，避免自己改按钮文字又触发自己，卡死页面
    const side = document.querySelector('.side') || document.body;
    new MutationObserver(() => { if (!document.getElementById('dsk-btn')) { mountButton(); paintButton(); } })
      .observe(side, { childList: true, subtree: true });
    mountButton();
    refresh().then(welcome);
    setInterval(refresh, 60000);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
