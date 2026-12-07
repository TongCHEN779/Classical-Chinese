(function () {
  var tip = document.getElementById('tip');
  if (!tip && document.querySelector('sup.n, .s[data-t]')) {
    tip = document.createElement('div'); tip.id = 'tip'; tip.setAttribute('role', 'tooltip'); tip.hidden = true;
    document.body.appendChild(tip);
  }
  var cur = null;
  var toc = document.querySelector('.toc');
  var narrow = matchMedia('(max-width: 800px)');
  if (toc) {
    function fitToc() { toc.open = !narrow.matches; }
    fitToc();
    narrow.addEventListener('change', fitToc);
    toc.addEventListener('click', function (e) {
      if (narrow.matches && e.target.closest('a')) toc.open = false;
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && narrow.matches && toc.open) {
        toc.open = false;
        toc.querySelector('summary').focus();
      }
    });
  }

  function place(el, x, y) {
    var rects = el.getClientRects(), r = rects[0];
    for (var i = 0; i < rects.length; i++) {
      if (y >= rects[i].top - 2 && y <= rects[i].bottom + 2) { r = rects[i]; break; }
    }
    var w = tip.offsetWidth, h = tip.offsetHeight;
    var left = Math.max(8, Math.min(x - w / 2, window.innerWidth - w - 8));
    var top = r.top - h - 8;
    if (top < 48) top = r.bottom + 8;
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';
  }
  // 注释上标对应的注释：文档里上标之后的第一个注释列表（各段注释列表紧跟在本段或连排块之后），按序号取条目
  function noteList(sup) {
    var lists = document.querySelectorAll('ul.notes, ol.notes');
    for (var i = 0; i < lists.length; i++)
      if (sup.compareDocumentPosition(lists[i]) & Node.DOCUMENT_POSITION_FOLLOWING) return lists[i];
    return null;
  }
  function noteItems(sup) {
    var ul = noteList(sup), label = sup.dataset.n || '';
    if (!ul) return [];
    var nums = [];
    label.split(',').forEach(function (part) {
      var ab = part.split('–');
      var a = parseInt(ab[0], 10), b = parseInt(ab[1] || ab[0], 10);
      for (var k = a; k <= b; k++) nums.push(k);
    });
    var lis = ul.querySelectorAll(':scope > li'), out = [];
    nums.forEach(function (n) {
      var hit = null;
      for (var i = 0; i < lis.length; i++) if (lis[i].dataset.n === String(n)) { hit = lis[i]; break; }
      if (!hit && !ul.classList.contains('src')) hit = lis[n - 1];
      if (!hit) return;
      out.push([n, hit.textContent]);
      // 原书注释里不带编号的续条（如同一注下分列的几个词语），随前一条一起显示
      for (var c = hit.nextElementSibling; c && ul.classList.contains('src') && !c.dataset.n; c = c.nextElementSibling)
        out.push(['', c.textContent]);
    });
    return out;
  }
  function show(el, x, y) {
    if (cur && cur !== el) cur.classList.remove('on');
    cur = el; el.classList.add('on');
    if (el.matches('sup.n')) {
      tip.textContent = '';
      noteItems(el).forEach(function (it) {
        var d = document.createElement('div');
        var b = document.createElement('b');
        if (it[0] !== '') { b.textContent = it[0] + ' '; d.appendChild(b); }
        d.appendChild(document.createTextNode(it[1]));
        tip.appendChild(d);
      });
      if (!tip.firstChild) { cur = null; el.classList.remove('on'); tip.hidden = true; return; }
      tip.classList.add('note-tip');
    } else {
      tip.textContent = el.dataset.t;
      tip.classList.remove('note-tip');
    }
    tip.hidden = false;
    place(el, x, y);
  }
  function hide() {
    if (cur) cur.classList.remove('on');
    cur = null; tip.hidden = true;
  }
  function center(el) {
    var r = el.getBoundingClientRect();
    return [r.left + r.width / 2, r.top + r.height / 2];
  }
  var sent = function (t) { return t.closest ? (t.closest('sup.n') || t.closest('.s')) : null; };      // 注释上标优先于所在的白话句
  document.querySelectorAll('sup.n').forEach(function (s) { s.tabIndex = 0; });

  document.addEventListener('pointerover', function (e) {
    if (e.pointerType !== 'mouse') return;
    var s = sent(e.target); if (s && s !== cur) show(s, e.clientX, e.clientY);
  });
  document.addEventListener('pointermove', function (e) {
    if (e.pointerType !== 'mouse' || !cur) return;
    var s = sent(e.target); if (s === cur) place(cur, e.clientX, e.clientY);
  });
  document.addEventListener('pointerout', function (e) {
    if (e.pointerType !== 'mouse') return;
    var s = sent(e.target);
    if (s && s === cur && !s.contains(e.relatedTarget)) {
      var back = e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest('.s');      // 从上标移回所在句：改显示该句白话
      if (back && s.matches('sup.n')) show(back, e.clientX, e.clientY); else hide();
    }
  });
  document.addEventListener('click', function (e) {
    var s = sent(e.target);
    if (s && s.matches('sup.n') && e.pointerType !== 'mouse') {      // 触屏点注释上标：显示该注（不需要 hover:none 判断）
      e.stopPropagation();
      if (cur === s) hide(); else { var c0 = center(s); show(s, c0[0], c0[1]); }
    } else if (s && e.pointerType !== 'mouse' && e.detail !== 0 && matchMedia('(hover: none)').matches) {
      if (cur === s) hide(); else show(s, e.clientX, e.clientY);
    } else if (!s && matchMedia('(hover: none)').matches) hide();
  });
  document.addEventListener('focusin', function (e) {
    var s = sent(e.target); if (s) { var c = center(s); show(s, c[0], c[1]); }
  });
  document.addEventListener('focusout', function (e) { if (sent(e.target)) hide(); });
  window.addEventListener('scroll', hide, { passive: true });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') hide(); });

  document.querySelectorAll('.note-btn').forEach(function (b) {
    b.addEventListener('click', function () {
      var box = document.getElementById(b.getAttribute('aria-controls'));
      var open = b.getAttribute('aria-expanded') === 'true';
      b.setAttribute('aria-expanded', String(!open));
      box.hidden = open;
    });
  });
})();

(function () {
  var t = document.querySelector('.toc.side'), c = t && t.querySelector('.cur');
  if (c) t.scrollTop = Math.max(0, c.offsetTop - t.clientHeight / 2);
})();
