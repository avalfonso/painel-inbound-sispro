// Faz a página ler os dados que o robô colocou dentro dela (não chama nenhuma API do navegador).
(() => {
  const D = {{dados}};
  const params = { per: 'mes', lead_s: '', lead_c: '' }, loaders = {}, calcs = {}, draws = {}, cache = {};
  const vazio = st => ({ status: st, data: [] });
  const bruto = id => {
    const s = id.slice(-1), base = id.slice(0, -2), c = D.contas[s];
    if (id === 'google' || id === 'hist' || id === 'fun') return { pronto: D[id] };
    if (!c) return {};
    if (base === 'pags') return { answer: c.pags && c.pags[params.per === 'd30' ? 'd30' : 'mes'] };
    if (base === 'leads' || base === 'opp') return { answer: c[base] };
    if (base in c) return { pronto: c[base] };
    const f = c.fichas && c.fichas[params['lead_' + s]];
    return f ? { answer: f[base] } : {};
  };
  const chave = id => id + '|' + (/^(ficha|funil|conversoes|oportunidades)_/.test(id) ? params['lead_' + id.slice(-1)] : /^pags_/.test(id) ? params.per : '');
  let fila = false;
  const tudo = () => { if (fila) return; fila = true; queueMicrotask(() => { fila = false; Object.keys(draws).forEach(n => dash.draw(n)); }); };
  const data = id => {
    if (calcs[id]) {
      const x = calcs[id].inputs.map(data), ruim = x.find(g => g.status !== 'ok');
      return ruim ? vazio(ruim.status) : { status: 'ok', data: calcs[id].fn(...x.map(g => g.data)) };
    }
    const k = chave(id);
    if (k in cache) return cache[k];
    const b = bruto(id);
    if (b.pronto) return (cache[k] = { status: 'ok', data: b.pronto });
    if (!b.answer || !loaders[id]) return vazio('error');
    cache[k] = vazio('loading');
    const s = id.slice(-1), u = params['lead_' + s];
    Promise.resolve().then(() => loaders[id].fn({
      answer: b.answer,
      args: { id: s === 's' ? '213314' : '', page: 1, page_size: 1e9, value: u, uuid: u },
      call: async (t, q) => t === 'get_contact_events' ? (D.contas[s].opp_datas[q.uuid] || []) : { contacts: [] },
    })).then(r => { cache[k] = { status: 'ok', data: r && r.rows ? r.rows : r }; }, () => { cache[k] = vazio('error'); }).then(tudo);
    return cache[k];
  };
  window.dash = {
    colors: [], metas: D.metas, lido: D.lido, data, params: () => params, refresh() {}, onData(f) { f(); },
    setParams(o) { const a = JSON.stringify(params); Object.assign(params, o); if (a !== JSON.stringify(params)) tudo(); },
    loader: (id, o) => { loaders[id] = o; }, calc: (id, o) => { calcs[id] = o; },
    draw(n, f) { if (f) draws[n] = f; document.querySelectorAll('[data-draw="' + n + '"]').forEach(e => draws[n](e)); },
  };
  // fonte que falhou nesta rodada: mostra o aviso no lugar dos números, em vez de zero
  document.addEventListener('DOMContentLoaded', () => D.falhas.forEach(f => {
    const [e, n] = f.split(' '), z = document.getElementById(e.toLowerCase() + '-z' + { Google: 'g', Meta: 'm', RD: 'r' }[n]);
    if (!z) return;
    const p = document.createElement('p');
    p.className = 'nota'; p.textContent = 'Sem dados nesta atualização. Eles voltam sozinhos na próxima leitura.';
    z.classList.add('sem'); z.querySelector('.zb').prepend(p);
  }));
  // com "lembrar" marcado na tela de senha, a página aberta se renova sozinha
  setInterval(() => { try { if (localStorage.getItem('staticrypt_passphrase')) location.reload(); } catch {} }, 30 * 60e3);
})();
