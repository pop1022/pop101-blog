(function () {
  var button = document.getElementById("theme-toggle");
  if (button) {
    var sun = button.querySelector(".icon-sun");
    var moon = button.querySelector(".icon-moon");

    var syncIcon = function () {
      var isDark = document.documentElement.classList.contains("dark");
      if (sun) sun.classList.toggle("hidden", !isDark);
      if (moon) moon.classList.toggle("hidden", isDark);
      button.setAttribute("aria-label", isDark ? "切换为浅色主题" : "切换为深色主题");
    };

    var applyTheme = function (isDark) {
      var root = document.documentElement;
      root.classList.toggle("dark", isDark);
      root.dataset.theme = isDark ? "rose-pine-moon" : "rose-pine-dawn";
      root.dataset.pfTheme = isDark ? "dark" : "light";
      syncIcon();
    };

    syncIcon();
    button.addEventListener("click", function () {
      var next = !document.documentElement.classList.contains("dark");
      applyTheme(next);
      localStorage.theme = next ? "dark" : "light";
    });
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", function (event) {
      if (!("theme" in localStorage)) applyTheme(event.matches);
    });
  }

  var navBtn = document.getElementById("mobile-nav-toggle");
  var nav = document.getElementById("mobile-nav");
  if (navBtn && nav) {
    var iconOpen = navBtn.querySelector(".icon-open");
    var iconClose = navBtn.querySelector(".icon-close");
    var setOpen = function (open) {
      navBtn.setAttribute("aria-expanded", String(open));
      navBtn.setAttribute("aria-label", open ? "关闭导航菜单" : "打开导航菜单");
      nav.classList.toggle("hidden", !open);
      if (iconOpen) iconOpen.classList.toggle("hidden", open);
      if (iconClose) iconClose.classList.toggle("hidden", !open);
    };
    navBtn.addEventListener("click", function () {
      setOpen(navBtn.getAttribute("aria-expanded") !== "true");
    });
    nav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        setOpen(false);
      });
    });
    window.addEventListener("resize", function () {
      if (window.matchMedia("(min-width: 768px)").matches) setOpen(false);
    });
  }

  var bar = document.getElementById("reading-progress-bar");
  var root = document.getElementById("reading-progress");
  if (bar && root) {
    var ticking = false;
    var update = function () {
      var scrollTop = window.scrollY || document.documentElement.scrollTop;
      var max = document.documentElement.scrollHeight - window.innerHeight;
      if (max <= 0) {
        root.style.display = "none";
        ticking = false;
        return;
      }
      root.style.display = "";
      var percent = Math.min(100, Math.max(0, (scrollTop / max) * 100));
      bar.style.width = percent + "%";
      root.setAttribute("aria-valuenow", String(Math.round(percent)));
      ticking = false;
    };
    var onScroll = function () {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(update);
      }
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    update();
  }

  // 搜索：Pagefind 的 UI 约 40KB，首屏不用就不下载。
  // 悬停按钮时预取，点击 / Ctrl+K / 「/」才真正拉起。
  var searchBtn = document.getElementById("search-open");
  var pagefindReady = null;

  var loadPagefind = function () {
    if (pagefindReady) return pagefindReady;
    pagefindReady = new Promise(function (resolve, reject) {
      if (!document.querySelector("link[data-pagefind-style]")) {
        var link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = "/pagefind/pagefind-component-ui.css";
        link.setAttribute("data-pagefind-style", "");
        document.head.appendChild(link);
      }
      import("/pagefind/pagefind-component-ui.js")
        .then(function () {
          return customElements.whenDefined("pagefind-modal");
        })
        .then(resolve, reject);
    });
    return pagefindReady;
  };

  var openSearch = function () {
    if (searchBtn) searchBtn.setAttribute("aria-busy", "true");
    loadPagefind().then(
      function () {
        if (searchBtn) searchBtn.removeAttribute("aria-busy");
        var modal = document.querySelector("pagefind-modal");
        if (!modal) return;
        if (typeof modal.open === "function") {
          modal.open();
          return;
        }
        var trigger = document.createElement("pagefind-modal-trigger");
        trigger.style.display = "none";
        document.body.appendChild(trigger);
        trigger.click();
        trigger.remove();
      },
      function () {
        if (searchBtn) searchBtn.removeAttribute("aria-busy");
      }
    );
  };

  var typing = function (el) {
    if (!el) return false;
    if (el.isContentEditable) return true;
    return /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName);
  };

  if (searchBtn) {
    searchBtn.addEventListener("click", openSearch);
    searchBtn.addEventListener(
      "pointerenter",
      function () {
        loadPagefind();
      },
      { once: true }
    );
    document.addEventListener("keydown", function (event) {
      if (event.defaultPrevented || event.altKey) return;
      if ((event.key === "k" || event.key === "K") && (event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        openSearch();
        return;
      }
      if (event.key === "/" && !typing(document.activeElement)) {
        event.preventDefault();
        openSearch();
      }
    });
  }
})();
