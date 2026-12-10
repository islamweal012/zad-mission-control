/* زاد في دقيقة — مختبر الموشن جرافيكس
   بيقرا data/lab.json. مفيش بيانات مكتوبة هنا. */
(function () {
  'use strict';

  var PATH = 'data/lab.json';
  var q = new URLSearchParams(location.search);
  if (q.get('lab')) PATH = q.get('lab');

  var $ = function (id) { return document.getElementById(id); };
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null && text !== '') n.textContent = text;
    return n;
  }
  function num(v) { return (v === null || v === undefined || v === '') ? '—' : v; }

  var ST = {
    'اتقريت': 'st-read',
    'اتجربت': 'st-tried',
    'عدّت الشيك ليست': 'st-pass',
    'مستخدمة في فيديو': 'st-used',
    'مرفوضة': 'st-rej'
  };
  var RTL = { ok: ['rtl-ok', 'ينفع'], cond: ['rtl-cond', 'بشرط'], no: ['rtl-no', 'لأ'] };

  function renderTechniques(list) {
    var body = $('tech-body');
    body.innerHTML = '';
    if (!list || !list.length) {
      var tr = el('tr');
      var td = el('td', 'empty-lab', 'مفيش تقنيات في الملف.');
      td.colSpan = 5; tr.appendChild(td); body.appendChild(tr);
      return;
    }
    list.forEach(function (t) {
      var tr = el('tr');
      tr.appendChild(el('td', 'name', t.name || t.id));
      tr.appendChild(el('td', 'src', t.source || ''));
      var r = RTL[t.rtl] || RTL.ok;
      tr.appendChild(el('td', r[0], r[1]));
      var tdSt = el('td');
      tdSt.appendChild(el('span', 'st ' + (ST[t.status] || 'st-read'), t.status || '—'));
      tr.appendChild(tdSt);
      tr.appendChild(el('td', null, t.note || ''));
      body.appendChild(tr);
    });
  }

  function metric(k, v, cls) {
    var d = el('div', 'metric');
    d.appendChild(el('span', 'k', k));
    d.appendChild(el('span', 'v' + (cls ? ' ' + cls : ''), v));
    return d;
  }

  function renderResults(list) {
    var wrap = $('results');
    wrap.innerHTML = '';
    if (!list || !list.length) {
      wrap.appendChild(el('div', 'empty-lab', 'مفيش نتائج فحص لسه. شغّل lab/run_lab.py على فيديو.'));
      return;
    }
    list.forEach(function (r) {
      var card = el('div', 'res-card');
      card.appendChild(el('h3', null, r.label || r.file));
      card.appendChild(el('span', 'when', (r.date || '') + ' · ' + num(r.file)));

      var m = el('div', 'metrics');
      m.appendChild(metric('الطول (ثانية)', num(r.duration)));
      m.appendChild(metric('الدقة', num(r.resolution) + ' / ' + num(r.fps) + 'fps'));
      m.appendChild(metric('الصوت (LUFS)', num(r.lufs), (r.lufs > -13.5 || r.lufs < -14.5) ? 'bad' : 'ok'));
      m.appendChild(metric('True peak (dB)', num(r.true_peak), (r.true_peak > -1.0) ? 'bad' : 'ok'));
      m.appendChild(metric('وقفة الكارت الأخير (ث)', num(r.end_hold), (r.end_hold > 1.4) ? 'bad' : 'ok'));
      var frozen = (r.frozen_stretches || []).length;
      m.appendChild(metric('وقفات متجمدة', frozen, frozen ? 'bad' : 'ok'));
      m.appendChild(metric('حركة الفيلم (/255)', num(r.motion_mean), (r.motion_mean < 4.4) ? 'bad' : 'ok'));
      if (r.mix) m.appendChild(metric('بعد mix.py (LUFS)', num(r.mix.lufs), 'ok'));
      card.appendChild(m);

      var g = el('div', 'gates');
      (r.gates || []).forEach(function (x) {
        g.appendChild(el('span', 'gate ' + (x.status === 'FAIL' ? 'fail' : 'pass'),
          x.id + ' ' + (x.name || '') + ': ' + x.status));
      });
      card.appendChild(g);

      if ((r.flags || []).length) {
        var ul = el('ul', 'flags');
        r.flags.forEach(function (f) { ul.appendChild(el('li', null, f)); });
        card.appendChild(ul);
      }
      wrap.appendChild(card);
    });
  }

  function renderTrials(list) {
    var wrap = $('trials');
    wrap.innerHTML = '';
    if (!list || !list.length) { wrap.appendChild(el('div', 'empty-lab', 'مفيش تجربة مسجلة.')); return; }
    list.forEach(function (t) {
      var box = el('div', 'trial');
      box.appendChild(el('h3', null, t.technique));
      box.appendChild(el('span', 'when', 'على ' + (t.video || '') + ' · ' + (t.verdict || '')));

      if (t.measure || t.checklist) {
        if (t.measure) box.appendChild(el('div', 'measure', t.measure));
        var cl = t.checklist || {};
        var keys = Object.keys(cl);
        if (keys.length) {
          var ul = el('ul', 'checks');
          keys.forEach(function (k) { ul.appendChild(el('li', null, k + ': ' + cl[k])); });
          box.appendChild(ul);
        }
        wrap.appendChild(box);
        return;
      }

      var ba = el('div', 'ba');
      ['before', 'after'].forEach(function (k) {
        var b = el('div', 'box');
        b.appendChild(el('b', null, k === 'before' ? 'قبل' : 'بعد'));
        var d = t[k] || {};
        b.appendChild(el('div', null, 'وقفة الكارت الأخير (ث): ' + num(d.end_hold) + ' · ' + (d.gate || '')));
        if (d.clip) b.appendChild(el('code', null, d.clip));
        if (d.command) b.appendChild(el('code', null, d.command));
        ba.appendChild(b);
      });
      box.appendChild(ba);
      wrap.appendChild(box);
    });
  }

  function stamp(iso) {
    var c = $('chip-updated');
    if (!iso) return;
    c.textContent = 'آخر تحديث ' + iso.replace('T', ' ').slice(0, 16);
    c.hidden = false;
  }

  fetch(PATH + '?t=' + Date.now(), { cache: 'no-store' })
    .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(function (d) {
      renderTechniques(d.techniques);
      renderResults(d.results);
      renderTrials(d.trials);
      stamp(d.updated_at);
      $('foot-read').textContent = 'اتقري ' + new Date().toLocaleTimeString('ar-EG');
    })
    .catch(function (e) {
      $('tech-body').innerHTML = '';
      var tr = el('tr'), td = el('td', 'empty-lab', 'مش قادر يقرا data/lab.json (' + e.message + ').');
      td.colSpan = 5; tr.appendChild(td); $('tech-body').appendChild(tr);
      $('results').innerHTML = '';
      $('results').appendChild(el('div', 'empty-lab', 'مفيش بيانات.'));
      $('trials').innerHTML = '';
    });
})();
