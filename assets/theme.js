(function () {
  var KEY = "theme", root = document.documentElement;
  function stored() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function system() { return window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"; }
  function apply(t) { if (t === "dark" || t === "light") root.setAttribute("data-theme", t); else root.removeAttribute("data-theme"); }
  apply(stored());
  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "theme-toggle";
    function current() { return root.getAttribute("data-theme") || system(); }
    function label() { var d = current() === "dark"; btn.textContent = d ? "☀" : "☾"; btn.title = d ? "切换为浅色背景" : "切换为深色背景"; btn.setAttribute("aria-label", btn.title); }
    btn.addEventListener("click", function () {
      var next = current() === "dark" ? "light" : "dark";
      apply(next); try { localStorage.setItem(KEY, next); } catch (e) {}
      label();
    });
    label();
    document.body.appendChild(btn);
    // 左侧总目录：一级标题（当前页）可折叠小目录；滚动时高亮当前最小一层；每次展开总目录都定位到当前位置
    var box = document.querySelector(".toc.side");
    if (box) {
      var curLi = box.querySelector("li.cur"), curA = curLi && curLi.querySelector(":scope > a");
      var sub = curLi && curLi.querySelector(":scope > ul.sub"), links = sub ? [].slice.call(sub.querySelectorAll('a[href^="#e"]')) : [];
      var active = null;
      if (sub && curA) {
        curLi.classList.add("has-sub");
        var fold = document.createElement("button");
        fold.type = "button"; fold.className = "fold"; fold.setAttribute("aria-label", "收起或展开本页目录"); fold.setAttribute("aria-expanded", "true");
        curLi.insertBefore(fold, curA);
        var toggle = function (e) {
          if (e) e.preventDefault();
          var folded = curLi.classList.toggle("folded");
          fold.setAttribute("aria-expanded", String(!folded));
          mark();
        };
        fold.addEventListener("click", toggle);
        curA.addEventListener("click", toggle);          // 当前页的标题就是本页，点它改为收起/展开小目录
      }
      var target = function () { return (active && !curLi.classList.contains("folded")) ? active : curA; };
      var locate = function () {
        var t = target(); if (!t || box.scrollHeight <= box.clientHeight) return;
        box.scrollTop += t.getBoundingClientRect().top - box.getBoundingClientRect().top - box.clientHeight / 3;
      };
      var reveal = function () {                          // 滚动正文时，高亮项若跑出目录框就只挪到可见处
        var t = active; if (!t || curLi.classList.contains("folded")) return;
        var r = t.getBoundingClientRect(), b = box.getBoundingClientRect();
        if (r.top < b.top + 40) box.scrollTop += r.top - b.top - 60;
        else if (r.bottom > b.bottom - 10) box.scrollTop += r.bottom - b.bottom + 40;
      };
      var mark = function () {
        var next = null;
        for (var i = 0; i < links.length; i++) {
          var el = document.getElementById(links[i].getAttribute("href").slice(1));
          if (el && el.getBoundingClientRect().top <= 90) next = links[i]; else if (el) break;
        }
        if (next !== active) { if (active) active.classList.remove("on"); if (next) next.classList.add("on"); active = next; reveal(); }
        box.classList.toggle("sub-on", !!active && !curLi.classList.contains("folded"));
      };
      var ticking = false;
      var onScroll = function () { if (!ticking) { ticking = true; requestAnimationFrame(function () { ticking = false; mark(); }); } };
      if (links.length) { window.addEventListener("scroll", onScroll, { passive: true }); window.addEventListener("resize", onScroll); }
      mark();
      locate();
      box.addEventListener("toggle", function () { if (box.open) { mark(); locate(); } });   // 关闭后再打开，重新定位到当前位置
    }
  });
})();
