/* زاد في دقيقة — لوحة الموظفين
   بيقرا data/state.json ويعرضه. مفيش بيانات = حالة فاضية صريحة. */

(function () {
  'use strict';

  var DEFAULT_PATH = 'data/state.json';
  var REFRESH_MS = 60 * 1000;

  // تعريف ثابت لخط الإنتاج (أدوار، مش تقدّم). بيستخدم لو الملف مش كاتب أسماء الموظفين.
  var ROLES = [
    { id: 'alkatib',   name: 'الكاتب',  role: 'الموضوع والآية والسكربت' },
    { id: 'almukhrij', name: 'المخرج',  role: 'الرندر والبراندنج والنص على الشاشة' },
    { id: 'alfahis',   name: 'الفاحص',  role: 'شيك ليست المكتبة قبل أي حاجة تطلع' },
    { id: 'alnashir',  name: 'الناشر',  role: 'الكابشن والوصف والتاجز والرفع' }
  ];

  var EMP_STATUS = {
    working: { label: 'شغال',  cls: 'working' },
    waiting: { label: 'مستني', cls: 'waiting' },
    done:    { label: 'خلص',   cls: 'done' },
    blocked: { label: 'متوقف', cls: 'blocked' },
    idle:    { label: 'فاضي',  cls: 'idle' }
  };

  var CHECK_STATUS = {
    pass:    { icon: '✓', cls: 'pass' },
    fail:    { icon: '✕', cls: 'fail' },
    pending: { icon: '•', cls: 'pending' }
  };

  var PLATFORM_LABEL = {
    youtube: 'يوتيوب', tiktok: 'تيك توك', facebook: 'فيسبوك', instagram: 'إنستجرام'
  };

  var QUEUE_LABEL = {
    drafting: 'بيتكتب', review: 'مراجعة', ready: 'جاهز',
    scheduled: 'مجدول', blocked: 'متوقف', published: 'نُشر'
  };

  var path = DEFAULT_PATH;
  var query = new URLSearchParams(location.search);
  if (query.get('state')) path = query.get('state');

  var $ = function (id) { return document.getElementById(id); };

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null && text !== '') n.textContent = text;
    return n;
  }

  function initial(name) {
    var n = str(name).replace(/^ال/, '');
    return n ? n.charAt(0) : '؟';
  }

  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

  function isObj(v) { return v && typeof v === 'object' && !Array.isArray(v); }

  function arr(v) { return Array.isArray(v) ? v : []; }

  function str(v) { return typeof v === 'string' ? v.trim() : ''; }

  function dateOf(v) {
    if (!v) return null;
    var t = Date.parse(v);
    return isNaN(t) ? null : new Date(t);
  }

  var AR_DATE = new Intl.DateTimeFormat('ar-EG-u-nu-latn', {
    weekday: 'short', day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit'
  });
  var AR_TIME = new Intl.DateTimeFormat('ar-EG-u-nu-latn', {
    hour: 'numeric', minute: '2-digit', second: '2-digit'
  });
  var AR_CLOCK = new Intl.DateTimeFormat('ar-EG-u-nu-latn', {
    hour: 'numeric', minute: '2-digit'
  });
  var AR_DAY = new Intl.DateTimeFormat('ar-EG-u-nu-latn', { weekday: 'short', day: 'numeric', month: 'short' });
  var AR_WEEK = new Intl.DateTimeFormat('ar-EG-u-nu-latn', { weekday: 'long' });
  var AR_DAYNUM = new Intl.DateTimeFormat('ar-EG-u-nu-latn', { day: 'numeric', month: 'short' });

  function fmtDate(v) { var d = dateOf(v); return d ? AR_DATE.format(d) : str(v); }
  function fmtTime(v) { var d = dateOf(v); return d ? AR_TIME.format(d) : str(v); }
  function fmtClock(v) { var d = dateOf(v); return d ? AR_CLOCK.format(d) : str(v); }
  function fmtDay(v) { var d = dateOf(v); return d ? AR_DAY.format(d) : str(v); }
  function fmtWeek(v) { var d = dateOf(v); return d ? AR_WEEK.format(d) : ''; }
  function fmtDayNum(v) { var d = dateOf(v); return d ? AR_DAYNUM.format(d) : ''; }

  function phrase(n, forms) {
    if (n === 1) return forms[0];
    if (n === 2) return forms[1];
    if (n >= 3 && n <= 10) return n + ' ' + forms[2];
    return n + ' ' + forms[3];
  }

  function rel(v) {
    var d = dateOf(v);
    if (!d) return '';
    var diff = Math.round((d.getTime() - Date.now()) / 1000);
    var past = diff <= 0;
    var a = Math.abs(diff);
    var out;
    if (a < 60) return 'دلوقتي';
    if (a < 3600) out = phrase(Math.floor(a / 60), ['دقيقة', 'دقيقتين', 'دقايق', 'دقيقة']);
    else if (a < 86400) out = phrase(Math.floor(a / 3600), ['ساعة', 'ساعتين', 'ساعات', 'ساعة']);
    else out = phrase(Math.floor(a / 86400), ['يوم', 'يومين', 'أيام', 'يوم']);
    return past ? 'من ' + out : 'بعد ' + out;
  }

  function isNonEmpty(data) {
    if (!isObj(data)) return false;
    return ['employees', 'current', 'checklist', 'queue', 'log'].some(function (k) {
      var v = data[k];
      if (Array.isArray(v)) return v.length > 0;
      return isObj(v) && Object.keys(v).length > 0;
    });
  }

  function showEmpty() {
    $('empty').hidden = false;
    $('board').hidden = true;
    $('chip-updated').hidden = true;
  }

  function showBoard() {
    $('empty').hidden = true;
    $('board').hidden = false;
  }

  /* ---------- الفيديو الحالي ---------- */

  function renderCurrent(data, team) {
    var cur = isObj(data.current) ? data.current : null;
    var body = $('current-body');
    var slot = $('current-slot');
    clear(body);
    slot.hidden = true;

    if (!cur || !str(cur.title)) {
      body.appendChild(el('p', 'card-hint', 'مفيش فيديو شغال عليه دلوقتي في الملف.'));
      return;
    }

    if (cur.slot) {
      slot.hidden = false;
      slot.textContent = 'مجدول: ' + fmtDate(cur.slot);
    }

    body.appendChild(el('h3', 'hero-title', str(cur.title)));
    if (str(cur.source)) body.appendChild(el('p', 'hero-source', str(cur.source)));

    // المرحلة الحالية
    var stageId = str(cur.stage) || str(cur.owner);
    var stageIdx = -1;
    team.forEach(function (m, i) { if (m.id === stageId) stageIdx = i; });
    if (stageIdx < 0 && typeof cur.stage_index === 'number') stageIdx = cur.stage_index - 1;

    var status = el('div', 'hero-status');
    if (stageIdx >= 0) {
      var owner = team[stageIdx];
      var pill = el('span', 'owner-pill');
      pill.appendChild(el('span', 'avatar', initial(owner.name)));
      pill.appendChild(el('span', '', 'مع ' + owner.name));
      status.appendChild(pill);
      status.appendChild(el('span', 'hero-stage-label',
        'المرحلة ' + (stageIdx + 1) + ' من ' + team.length));
    } else {
      status.appendChild(el('span', 'hero-stage-label', 'المرحلة مش محددة في الملف'));
    }
    body.appendChild(status);

    // مسار المراحل
    var steps = el('div', 'steps');
    team.forEach(function (m, i) {
      var s = el('div', 'step');
      if (stageIdx >= 0 && i < stageIdx) s.classList.add('is-done');
      if (i === stageIdx) s.classList.add('is-now');
      s.appendChild(el('span', 'step-n', String(i + 1)));
      s.appendChild(el('span', 'step-name', m.name));
      steps.appendChild(s);
    });
    body.appendChild(steps);

    // شريط التقدم (لو الملف كاتبه)
    var p = cur.progress;
    if (typeof p === 'number' && p >= 0 && p <= 1) {
      var wrap = el('div', 'progress-wrap');
      var top = el('div', 'progress-top');
      top.appendChild(el('span', '', 'تقدّم الفيديو'));
      top.appendChild(el('span', '', Math.round(p * 100) + '%'));
      wrap.appendChild(top);
      var bar = el('div', 'bar');
      var fill = el('i');
      fill.style.width = Math.round(p * 100) + '%';
      bar.appendChild(fill);
      wrap.appendChild(bar);
      body.appendChild(wrap);
    }

    if (str(cur.notes)) body.appendChild(el('p', 'hero-notes', str(cur.notes)));

    var meta = el('div', 'hero-meta');
    arr(cur.platforms).forEach(function (p) {
      if (str(p)) meta.appendChild(el('span', 'tag', str(p)));
    });
    if (str(cur.duration)) meta.appendChild(el('span', 'tag', str(cur.duration)));
    if (str(cur.id)) meta.appendChild(el('span', 'tag', 'كود: ' + str(cur.id)));
    if (meta.childNodes.length) body.appendChild(meta);
  }

  /* ---------- الموظفين ---------- */

  function buildTeam(data) {
    var listed = arr(data.employees).filter(function (e) { return isObj(e) && (str(e.id) || str(e.name)); });
    var base = listed.length ? listed : ROLES;
    return base.map(function (e, i) {
      var def = ROLES.filter(function (r) { return r.id === str(e.id); })[0] || {};
      return {
        id: str(e.id) || def.id || ('role-' + i),
        name: str(e.name) || def.name || ('موظف ' + (i + 1)),
        role: str(e.role) || def.role || '',
        status: str(e.status).toLowerCase() || 'idle',
        task: str(e.task),
        since: e.since || e.updated_at || '',
        note: str(e.note)
      };
    });
  }

  function renderTeam(team, data) {
    var box = $('team');
    clear(box);
    var cur = isObj(data.current) ? data.current : {};
    var activeId = str(cur.stage) || str(cur.owner);
    var working = 0;

    team.forEach(function (m) {
      if (m.status === 'working') working++;
      var card = el('article', 'emp');
      if (m.id === activeId) card.classList.add('is-active');

      var top = el('div', 'emp-top');
      top.appendChild(el('div', 'avatar', initial(m.name)));
      var idBox = el('div', 'emp-id');
      idBox.appendChild(el('h3', 'emp-name', m.name));
      if (m.role) idBox.appendChild(el('p', 'emp-role', m.role));
      top.appendChild(idBox);
      card.appendChild(top);

      var st = EMP_STATUS[m.status] || { label: m.status, cls: 'idle' };
      card.appendChild(el('span', 'badge ' + st.cls, st.label));

      var task = el('p', 'emp-task' + (m.task ? '' : ' is-empty'), m.task || 'مفيش مهمة مكتوبة في الملف');
      card.appendChild(task);

      var foot = el('div', 'emp-foot');
      foot.appendChild(el('span', '', m.since ? 'آخر تحديث ' + rel(m.since) : 'مفيش توقيت'));
      if (m.note) foot.appendChild(el('span', '', m.note));
      card.appendChild(foot);

      box.appendChild(card);
    });

    $('team-note').textContent = working
      ? working + (working === 1 ? ' شغال دلوقتي' : ' شغالين دلوقتي')
      : 'مفيش حد شغال دلوقتي';
  }

  /* ---------- شيك ليست ---------- */

  function renderChecklist(items) {
    var box = $('checklist');
    var count = $('checklist-count');
    clear(box);
    count.hidden = true;

    var list = arr(items).filter(function (i) { return isObj(i) && str(i.label || i.text); });
    if (!list.length) {
      box.appendChild(el('li', '', 'مفيش بنود فحص في الملف.'));
      return;
    }

    var pass = 0, fail = 0;
    list.forEach(function (item) {
      var st = str(item.status).toLowerCase();
      if (st === 'pass') pass++;
      if (st === 'fail') fail++;
      var meta = CHECK_STATUS[st] || CHECK_STATUS.pending;

      var li = el('li');
      if (meta.cls === 'fail') li.classList.add('is-fail');
      li.appendChild(el('span', 'check-icon ' + meta.cls, meta.icon));
      var body = el('div', 'check-body');
      body.appendChild(el('span', 'check-label', str(item.label || item.text)));
      if (str(item.note)) body.appendChild(el('span', 'check-note', str(item.note)));
      li.appendChild(body);
      box.appendChild(li);
    });

    count.hidden = false;
    count.textContent = pass + '/' + list.length + ' عدّى' + (fail ? ' • ' + fail + ' فاشل' : '');
  }

  /* ---------- الطابور ---------- */

  function renderQueue(items) {
    var box = $('queue');
    var count = $('queue-count');
    clear(box);
    count.hidden = true;

    var list = arr(items).filter(function (i) { return isObj(i) && str(i.title); });
    if (!list.length) {
      box.appendChild(el('li', '', 'الطابور فاضي في الملف.'));
      return;
    }

    list.forEach(function (item) {
      var li = el('li');
      var when = el('div', 'q-when');
      if (item.slot && dateOf(item.slot)) {
        var d = dateOf(item.slot);
        when.appendChild(el('b', '', fmtWeek(item.slot)));
        when.appendChild(el('span', 'q-date', fmtDayNum(item.slot)));
        when.appendChild(el('span', 'q-time', AR_CLOCK.format(d)));
      } else {
        when.appendChild(el('b', '', item.slot ? str(item.slot) : '—'));
      }
      li.appendChild(when);

      var body = el('div', 'q-body');
      var title = el('div', 'q-title', str(item.title));
      var st = str(item.status).toLowerCase();
      if (st) {
        var s = el('span', 'q-status ' + st, QUEUE_LABEL[st] || st);
        title.appendChild(s);
      }
      body.appendChild(title);
      if (str(item.note)) body.appendChild(el('div', 'q-note', str(item.note)));
      li.appendChild(body);
      box.appendChild(li);
    });

    count.hidden = false;
    count.textContent = list.length + ' في الطابور';
  }

  /* ---------- السجل ---------- */

  function renderLog(items, team) {
    var box = $('log');
    clear(box);

    var list = arr(items).filter(function (i) { return isObj(i) && (str(i.text) || str(i.message)); });
    if (!list.length) {
      box.appendChild(el('li', '', 'مفيش أحداث مسجّلة في الملف.'));
      return;
    }

    list.sort(function (a, b) {
      var ta = dateOf(a.at), tb = dateOf(b.at);
      return (tb ? tb.getTime() : 0) - (ta ? ta.getTime() : 0);
    });

    list.slice(0, 40).forEach(function (item) {
      var li = el('li');
      li.appendChild(el('span', 'log-time', item.at ? fmtClock(item.at) : ''));
      var body = el('div', '');
      var who = str(item.actor);
      if (who) {
        var m = team.filter(function (t) { return t.id === who || t.name === who; })[0];
        body.appendChild(el('span', 'log-who', m ? m.name : who));
        body.appendChild(document.createTextNode(' — '));
      }
      body.appendChild(el('span', 'log-text', str(item.text || item.message)));
      li.appendChild(body);
      box.appendChild(li);
    });
  }

  /* ---------- الفحص الليلي ---------- */

  function renderNightly(data) {
    var meta = isObj(data.meta) ? data.meta : null;
    var n = meta && isObj(meta.nightly) ? meta.nightly : null;
    var banner = $('nightly-banner');
    var foot = $('foot-nightly');
    if (!banner || !foot) return;
    banner.hidden = true;
    foot.textContent = '';

    if (!n || !n.at) {
      banner.hidden = false;
      banner.textContent = 'مفيش فحص ليلي مسجّل لسه — الفحص بيشتغل ١١:٣٠ بالليل.';
      return;
    }

    var at = dateOf(n.at);
    var hours = at ? (Date.now() - at.getTime()) / 3600000 : 0;
    var links = arr(n.links).filter(isObj);
    var ok = links.filter(function (l) { return l.status === 'ok'; });
    var gone = links.filter(function (l) { return l.status === 'gone'; });
    var unknown = links.filter(function (l) { return l.status === 'unknown'; });

    // عمر الحالة بيتحسب دلوقتي من updated_at، مش من الرقم اللي اتخزن وقت الفحص
    var ageH = null;
    var upd = dateOf(data.updated_at);
    if (upd) ageH = Math.round(((Date.now() - upd.getTime()) / 3600000) * 10) / 10;

    var parts = ['آخر فحص ليلي: ' + fmtDate(n.at)];
    if (ageH !== null) parts.push('عمر الحالة: ' + (ageH < 1 ? 'أقل من ساعة' : ageH + ' ساعة'));
    else if (typeof n.state_age_hours === 'number') parts.push('عمر الحالة: ' + n.state_age_hours + ' ساعة');
    if (links.length) parts.push('حسابات شغالة: ' + ok.length + ' من ' + links.length);
    if (unknown.length) parts.push('مش متأكد: ' + unknown.length);
    foot.textContent = parts.join(' · ');

    // القدوم بيتقاس من updated_at بتاع الملف نفسه: أول كتابة حقيقية بتشيل الشريط فورًا،
    // من غير ما نستنى الفحص الليلي الجاي. n.stale بيفضل احتياطي لو الملف مالوش updated_at.
    var staleNow = ageH !== null ? ageH > 30 : n.stale === true;

    if (hours > 30) {
      banner.hidden = false;
      banner.textContent = 'الفحص الليلي متأخر: آخر فحص ' + rel(n.at) + '. مش مضمون إن اللوحة دي بتتقرا كل ليلة.';
    } else if (staleNow) {
      banner.hidden = false;
      banner.textContent = 'الحالة قديمة: آخر تحديث حقيقي للخط ' + rel(n.state_updated_at || data.updated_at) + '. الفحص الليلي شغال، بس مفيش حاجة جديدة مكتوبة — اللي فوق ده آخر حالة معروفة.';
    } else if (gone.length) {
      banner.hidden = false;
      banner.textContent = 'حساب مش موجود: ' + gone[0].url;
    } else if (unknown.length) {
      banner.hidden = false;
      banner.textContent = 'حسابات مش متأكد منها: ' + unknown.map(function (l) {
        return PLATFORM_LABEL[l.platform] || str(l.platform) || '؟';
      }).join(' · ') + ' — الفحص الليلي مش قادر يأكدها، فمش بنقول إنها شغالة.';
    }
  }

  /* ---------- الرندر الكامل ---------- */

  function render(data) {
    if (!isNonEmpty(data)) { showEmpty(); return; }

    var team = buildTeam(data);
    renderCurrent(data, team);
    renderTeam(team, data);
    renderChecklist(data.checklist);
    renderQueue(data.queue);
    renderLog(data.log, team);

    renderNightly(data);

    var chip = $('chip-updated');
    if (data.updated_at) {
      chip.hidden = false;
      chip.textContent = 'آخر تحديث: ' + fmtDate(data.updated_at) + ' (' + rel(data.updated_at) + ')';
    } else {
      chip.hidden = true;
    }

    var demo = $('demo-badge');
    if (path !== DEFAULT_PATH) {
      demo.hidden = false;
      demo.textContent = 'بيانات تجريبية من ' + path + ' — مش حالة حقيقية للقناة.';
    } else {
      demo.hidden = true;
    }

    showBoard();
  }

  function load() {
    fetch(path, { cache: 'no-store' })
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      })
      .then(function (data) {
        render(data);
        $('foot-read').textContent = 'آخر قراءة: ' + AR_TIME.format(new Date());
      })
      .catch(function () {
        showEmpty();
        $('foot-read').textContent = 'آخر محاولة قراءة: ' + AR_TIME.format(new Date());
      });
  }

  load();
  setInterval(load, REFRESH_MS);
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) load();
  });
})();
