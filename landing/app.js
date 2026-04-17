(function () {
  "use strict";

  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // —— Mobile nav ——
  const burger = document.querySelector(".nav-toggle");
  const navPanel = document.querySelector(".nav-panel");
  if (burger && navPanel) {
    burger.addEventListener("click", () => {
      const open = navPanel.classList.toggle("is-open");
      burger.setAttribute("aria-expanded", open);
      document.body.classList.toggle("nav-open", open);
    });
    navPanel.querySelectorAll("a").forEach((a) => {
      a.addEventListener("click", () => {
        navPanel.classList.remove("is-open");
        burger.setAttribute("aria-expanded", "false");
        document.body.classList.remove("nav-open");
      });
    });
    document.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      if (!navPanel.classList.contains("is-open")) return;
      navPanel.classList.remove("is-open");
      burger.setAttribute("aria-expanded", "false");
      document.body.classList.remove("nav-open");
      burger.focus();
    });
  }

  // —— Scroll reveal ——
  if (!prefersReducedMotion) {
    const revealEls = document.querySelectorAll("[data-reveal]");
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (en.isIntersecting) {
            en.target.classList.add("is-visible");
            io.unobserve(en.target);
          }
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.05 }
    );
    revealEls.forEach((el) => io.observe(el));
  } else {
    document.querySelectorAll("[data-reveal]").forEach((el) => el.classList.add("is-visible"));
  }

  // —— Stat counters with staggered reveal ——
  function animateValue(el, target, suffix, duration, delay) {
    setTimeout(() => {
      const start = 0;
      const t0 = performance.now();
      function frame(now) {
        const p = Math.min((now - t0) / duration, 1);
        const eased = 1 - Math.pow(1 - p, 3);
        const val = Math.round(start + (target - start) * eased);
        el.textContent = val + suffix;
        if (p < 1) requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame);
    }, delay);
  }

  const statBlock = document.querySelector(".stats");
  if (statBlock && !prefersReducedMotion) {
    const sio = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (!en.isIntersecting) return;
          const nodes = statBlock.querySelectorAll("[data-count]");
          nodes.forEach((node, i) => {
            const target = parseInt(node.getAttribute("data-count"), 10);
            const suffix = node.getAttribute("data-suffix") || "";
            animateValue(node, target, suffix, 1400, i * 150);
          });
          sio.disconnect();
        });
      },
      { threshold: 0.4 }
    );
    sio.observe(statBlock);
  } else if (statBlock) {
    statBlock.querySelectorAll("[data-count]").forEach((node) => {
      node.textContent = node.getAttribute("data-count") + (node.getAttribute("data-suffix") || "");
    });
  }

  // —— FAQ accordion ——
  document.querySelectorAll(".faq-item").forEach((item) => {
    const btn = item.querySelector(".faq-q");
    const panel = item.querySelector(".faq-a");
    if (!btn || !panel) return;
    btn.addEventListener("click", () => {
      const open = item.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", open);
      if (open) panel.style.maxHeight = panel.scrollHeight + "px";
      else panel.style.maxHeight = "0";
    });
  });

  // —— Smooth anchor (offset for fixed header) ——
  document.querySelectorAll('a[href^="#"]').forEach((a) => {
    a.addEventListener("click", (e) => {
      const id = a.getAttribute("href");
      if (id === "#") return;
      const el = document.querySelector(id);
      if (!el) return;
      e.preventDefault();
      const top = el.getBoundingClientRect().top + window.scrollY - 72;
      window.scrollTo({ top, behavior: prefersReducedMotion ? "auto" : "smooth" });
    });
  });

  // —— Header shadow on scroll ——
  const header = document.querySelector(".site-header");
  if (header && !prefersReducedMotion) {
    let ticking = false;
    window.addEventListener("scroll", () => {
      if (!ticking) {
        requestAnimationFrame(() => {
          header.classList.toggle("is-scrolled", window.scrollY > 24);
          ticking = false;
        });
        ticking = true;
      }
    });
  }

  // —— Active nav section tracking ——
  const navLinks = document.querySelectorAll('.nav-panel a[href^="#"]');
  const sections = [];
  navLinks.forEach((link) => {
    const id = link.getAttribute("href");
    if (id && id !== "#") {
      const sec = document.querySelector(id);
      if (sec) sections.push({ el: sec, link });
    }
  });
  if (sections.length && !prefersReducedMotion) {
    const navIO = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          const item = sections.find((s) => s.el === en.target);
          if (!item) return;
          if (en.isIntersecting) {
            navLinks.forEach((l) => l.classList.remove("is-active"));
            item.link.classList.add("is-active");
          }
        });
      },
      { rootMargin: "-30% 0px -60% 0px", threshold: 0 }
    );
    sections.forEach((s) => navIO.observe(s.el));
  }

  // —— Hero glow parallax (mouse follow) ——
  const heroGlow = document.querySelector(".hero-glow");
  if (heroGlow && !prefersReducedMotion && window.innerWidth > 800) {
    let glowX = 0, glowY = 0, targetX = 0, targetY = 0;
    const lerp = (a, b, t) => a + (b - a) * t;
    document.addEventListener("mousemove", (e) => {
      const cx = window.innerWidth / 2;
      const cy = window.innerHeight / 2;
      targetX = (e.clientX - cx) / cx * 30;
      targetY = (e.clientY - cy) / cy * 20;
    });
    function animateGlow() {
      glowX = lerp(glowX, targetX, 0.06);
      glowY = lerp(glowY, targetY, 0.06);
      heroGlow.style.transform = `translate(${glowX}px, ${glowY}px)`;
      requestAnimationFrame(animateGlow);
    }
    animateGlow();
  }

  // —— Демо-чат ИИ (без реальной записи; нужен бэкенд + токен в data-атрибутах body) ——
  const demoApi = (document.body.dataset.demoChatApi || "").trim().replace(/\/$/, "");
  const demoToken = (document.body.dataset.demoChatToken || "").trim();
  const demoStatus = document.getElementById("demo-chat-status");
  const demoMessages = document.getElementById("demo-chat-messages");
  const demoForm = document.getElementById("demo-chat-form");
  const demoInput = document.getElementById("demo-chat-input");
  const demoSend = demoForm && demoForm.querySelector(".demo-chat-send");

  const demoHistory = [];

  /** Мини-Markdown: заголовки #, GFM-таблицы |…|, **жирный**, *курсив*, `код`, списки, цитаты, `[подпись](url)`, переносы; ссылки на URL/почту/@. */
  function formatDemoBotReply(text) {
    const esc = (s) =>
      s
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    const aAttrsHttp = ' rel="noopener noreferrer" target="_blank" class="demo-msg__link"';
    const aAttrsMail = ' class="demo-msg__link"';

    /** Строки вида `# Заголовок` / `## Подзаголовок` → плейсхолдеры до esc, потом — <h3>…</h3>. */
    function preprocessMarkdownHeaders(raw) {
      return String(raw).replace(/^([#]{1,6})\s+(.+)$/gm, function (_line, hashes, title) {
        const level = Math.min(6, hashes.length);
        return "\uE020" + String(level) + "\uE021" + title + "\uE022";
      });
    }

    /** Если API отдал «**Telegram** на странице» без ссылки — подставляем markdown (как на бэкенде). */
    function patchTelegramContactBold(raw) {
      const tgFb = (document.body.dataset.demoTelegramHref || "").trim();
      if (!tgFb) return raw;
      if (/\[Telegram\]\(https:\/\/t\.me\//i.test(raw)) return raw;
      if (/https?:\/\/t\.me\//i.test(raw)) return raw;
      let s = raw;
      s = s.replace(
        /доступен\s+контакт\s+\*\*Telegram\*\*(?:\s+на странице)?(?:\s+для личных сообщений)?/gi,
        "доступен контакт [Telegram](" + tgFb + ")"
      );
      s = s.replace(
        /(контакт\s+)\*\*Telegram\*\*(?:\s+на странице)?(?:\s+для личных сообщений)?/gi,
        "$1[Telegram](" + tgFb + ")"
      );
      s = s.replace(/\*\*Telegram\*\*\s+на странице(?:\s+для личных сообщений)?/gi, "[Telegram](" + tgFb + ")");
      return s;
    }

    function safeHref(h) {
      const u = String(h).trim();
      if (!u) return null;
      if (/^mailto:/i.test(u)) {
        const rest = u.replace(/^mailto:/i, "");
        if (/^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/.test(rest)) return "mailto:" + rest;
        return null;
      }
      try {
        const parsed = new URL(u);
        if (parsed.protocol === "http:" || parsed.protocol === "https:") return u;
      } catch (_) {
        /* ignore */
      }
      return null;
    }

    function linkifyEscaped(s) {
      // http(s)://… (хвостовая пунктуация не в href)
      s = s.replace(/\b(https?:\/\/[^\s<]+)/g, function (m) {
        let u = m;
        let tail = "";
        while (/[.,;:!?)]$/.test(u) && u.length > 12) {
          tail = u.slice(-1) + tail;
          u = u.slice(0, -1);
        }
        return '<a href="' + u + '"' + aAttrsHttp + ">" + u + "</a>" + tail;
      });
      // e-mail → mailto: (после URL, чтобы не путать с путями; до @telegram)
      s = s.replace(
        /\b([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b/g,
        function (addr) {
          return '<a href="mailto:' + addr + '"' + aAttrsMail + ">" + addr + "</a>";
        }
      );
      // t.me/username без схемы
      s = s.replace(/(^|[\s(>])(t\.me\/[a-zA-Z][a-zA-Z0-9_]{3,31})\b/g, function (_, sep, path) {
        const href = "https://" + path;
        return sep + '<a href="' + href + '"' + aAttrsHttp + ">" + path + "</a>";
      });
      // @username → https://t.me/username (не трогаем email: перед @ не буква/цифра)
      s = s.replace(/(?<![a-zA-Z0-9])@([a-zA-Z][a-zA-Z0-9_]{3,30})\b/g, function (m, user) {
        const href = "https://t.me/" + user;
        return '<a href="' + href + '"' + aAttrsHttp + ">" + m + "</a>";
      });
      return s;
    }

    /** Ячейка таблицы: esc + **жирный** (без linkify — иначе конфликт с общим linkify по HTML). */
    function cellRich(txt) {
      let c = esc(String(txt).trim());
      c = c.replace(/\*\*([\s\S]+?)\*\*/g, "<strong>$1</strong>");
      return c;
    }

    function splitPipeRow(line) {
      let s = line.trim();
      if (s.startsWith("|")) s = s.slice(1);
      if (s.endsWith("|")) s = s.slice(0, -1);
      return s.split("|").map(function (x) {
        return x.trim();
      });
    }

    function isMarkdownTableSeparator(line) {
      const cells = splitPipeRow(line);
      if (cells.length === 0) return false;
      return cells.every(function (c) {
        return c.length > 0 && /^:?-{2,}:?$/.test(c);
      });
    }

    function buildTableHtml(blockLines) {
      const headCells = splitPipeRow(blockLines[0]);
      const bodyRows = blockLines.slice(2).map(splitPipeRow);
      const thead =
        "<thead><tr>" +
        headCells
          .map(function (h) {
            return '<th scope="col">' + cellRich(h) + "</th>";
          })
          .join("") +
        "</tr></thead>";
      const tbodyRows = bodyRows
        .map(function (row) {
          return (
            "<tr>" +
            row
              .map(function (cell) {
                return "<td>" + cellRich(cell) + "</td>";
              })
              .join("") +
            "</tr>"
          );
        })
        .join("");
      const tbody = "<tbody>" + tbodyRows + "</tbody>";
      return (
        '<div class="demo-msg__table-wrap"><table class="demo-msg__table">' +
        thead +
        tbody +
        "</table></div>"
      );
    }

    /** GFM-таблица: строка заголовка + |---| + строки данных → плейсхолдер до esc. */
    function preprocessMarkdownTables(raw) {
      const lines = raw.split(/\r?\n/);
      const out = [];
      const tables = [];
      let i = 0;
      while (i < lines.length) {
        const line = lines[i];
        const next = i + 1 < lines.length ? lines[i + 1] : "";
        if (/^\s*\|/.test(line) && next && isMarkdownTableSeparator(next)) {
          let j = i + 2;
          while (j < lines.length && /^\s*\|/.test(lines[j])) {
            j++;
          }
          tables.push(buildTableHtml(lines.slice(i, j)));
          out.push("\uE030" + String(tables.length - 1) + "\uE031");
          i = j;
        } else {
          out.push(line);
          i++;
        }
      }
      return { text: out.join("\n"), tables: tables };
    }

    /** Списки: - item, * item, 1. item → <ul>/<ol>. Обрабатывает до esc. */
    function preprocessLists(raw) {
      const lines = raw.split(/\r?\n/);
      const out = [];
      let i = 0;
      while (i < lines.length) {
        const line = lines[i];
        // Unordered list: - or *
        const ulMatch = line.match(/^(\s*)([-*])\s+(.+)$/);
        if (ulMatch) {
          const items = [];
          while (i < lines.length) {
            const m = lines[i].match(/^(\s*)([-*])\s+(.+)$/);
            if (!m) break;
            items.push(m[3]);
            i++;
          }
          out.push("\uE040UL" + items.length + "\uE041" + items.join("\uE042") + "\uE043");
          continue;
        }
        // Ordered list: 1. 2. etc
        const olMatch = line.match(/^(\s*)(\d+)\.\s+(.+)$/);
        if (olMatch) {
          const items = [];
          while (i < lines.length) {
            const m = lines[i].match(/^(\s*)(\d+)\.\s+(.+)$/);
            if (!m) break;
            items.push(m[3]);
            i++;
          }
          out.push("\uE040OL" + items.length + "\uE041" + items.join("\uE042") + "\uE043");
          continue;
        }
        out.push(line);
        i++;
      }
      return out.join("\n");
    }

    /** Цитаты: > text → <blockquote>. Обрабатывает до esc. */
    function preprocessBlockquotes(raw) {
      const lines = raw.split(/\r?\n/);
      const out = [];
      let i = 0;
      while (i < lines.length) {
        const line = lines[i];
        const quoteMatch = line.match(/^>\s*(.*)$/);
        if (quoteMatch) {
          const quoteLines = [];
          while (i < lines.length) {
            const m = lines[i].match(/^>\s*(.*)$/);
            if (!m) break;
            quoteLines.push(m[1]);
            i++;
          }
          out.push("\uE050QUOTE\uE051" + quoteLines.join("\n") + "\uE052");
          continue;
        }
        out.push(line);
        i++;
      }
      return out.join("\n");
    }

    let work = patchTelegramContactBold(String(text));
    const tabbed = preprocessMarkdownTables(work);
    work = tabbed.text;
    const tableHtmlChunks = tabbed.tables;

    work = preprocessLists(work);
    work = preprocessBlockquotes(work);
    work = preprocessMarkdownHeaders(work);

    const mdChunks = [];
    let t = work.replace(/\[([^\]\n]+)\]\(\s*([^)\s]+)\s*\)/g, function (full, label, hrefRaw) {
      const href = safeHref(hrefRaw);
      if (!href) return full;
      const i = mdChunks.length;
      mdChunks.push({ label: String(label).trim(), href });
      return "\uE000MDLINK" + i + "\uE001";
    });

    // Inline code before esc
    const codeChunks = [];
    t = t.replace(/`([^`\n]+)`/g, function (_, code) {
      const i = codeChunks.length;
      codeChunks.push(code);
      return "\uE060CODE" + i + "\uE061";
    });

    t = esc(t);

    // Restore headers
    t = t.replace(/\uE020([1-6])\uE021([\s\S]*?)\uE022/g, function (_, lvl, inner) {
      const n = parseInt(lvl, 10);
      const tag = n <= 1 ? "h3" : n <= 3 ? "h4" : "h5";
      return "<" + tag + ' class="demo-msg__mdh demo-msg__mdh--' + n + '">' + inner + "</" + tag + ">";
    });

    // Restore lists
    t = t.replace(/\uE040(UL|OL)(\d+)\uE041([\s\S]*?)\uE043/g, function (_, type, count, itemsStr) {
      const items = itemsStr.split("\uE042");
      const tag = type === "UL" ? "ul" : "ol";
      const lis = items.map(function (item) {
        return "<li>" + item + "</li>";
      }).join("");
      return '<' + tag + ' class="demo-msg__list">' + lis + '</' + tag + '>';
    });

    // Restore blockquotes
    t = t.replace(/\uE050QUOTE\uE051([\s\S]*?)\uE052/g, function (_, content) {
      return '<blockquote class="demo-msg__quote">' + content.replace(/\n/g, "<br />") + '</blockquote>';
    });

    // Restore inline code
    t = t.replace(/\uE060CODE(\d+)\uE061/g, function (_, id) {
      const idx = parseInt(id, 10);
      return '<code class="demo-msg__code">' + esc(codeChunks[idx] || "") + '</code>';
    });

    t = linkifyEscaped(t);

    for (let i = 0; i < mdChunks.length; i++) {
      const token = "\uE000MDLINK" + i + "\uE001";
      const p = mdChunks[i];
      const isMail = /^mailto:/i.test(p.href);
      const attrs = isMail ? aAttrsMail : aAttrsHttp;
      const anchor = '<a href="' + esc(p.href) + '"' + attrs + ">" + esc(p.label) + "</a>";
      t = t.split(token).join(anchor);
    }

    // Bold **text**
    t = t.replace(/\*\*([\s\S]+?)\*\*/g, "<strong>$1</strong>");
    // Italic *text* or _text_ (but not inside URLs or already processed)
    t = t.replace(/(?<![a-zA-Z0-9])\*([^*\n]+)\*(?![a-zA-Z0-9])/g, "<em>$1</em>");
    t = t.replace(/(?<![a-zA-Z0-9])_([^_\n]+)_(?![a-zA-Z0-9])/g, "<em>$1</em>");

    t = t.replace(/\uE030(\d+)\uE031/g, function (_, id) {
      const idx = parseInt(id, 10);
      return tableHtmlChunks[idx] || "";
    });
    t = t.replace(/\n/g, "<br />");
    return t;
  }

  function appendDemoBubble(role, text) {
    if (!demoMessages) return;
    const div = document.createElement("div");
    const isUser = role === "user";
    div.className = "demo-msg " + (isUser ? "demo-msg--user" : "demo-msg--bot");
    if (isUser) {
      div.textContent = text;
    } else {
      div.classList.add("demo-msg--rich");
      div.innerHTML = formatDemoBotReply(text);
    }
    demoMessages.appendChild(div);
    demoMessages.scrollTop = demoMessages.scrollHeight;
  }

  function setDemoStatus(msg) {
    if (demoStatus) demoStatus.textContent = msg || "";
  }

  if (demoForm && demoInput && demoSend && demoMessages) {
    if (!demoApi || !demoToken) {
      setDemoStatus(
        "Демо выключено: на сервере задайте DEMO_CHAT_SECRET и OPENAI_API_KEY, затем укажите в <body> data-demo-chat-api и data-demo-chat-token (см. landing/README)."
      );
    } else {
      demoInput.disabled = false;
      demoSend.disabled = false;
      setDemoStatus("");
    }

    demoForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const raw = (demoInput.value || "").trim();
      if (!raw || !demoApi || !demoToken) return;

      demoInput.value = "";
      appendDemoBubble("user", raw);
      demoHistory.push({ role: "user", content: raw });
      demoSend.disabled = true;
      demoInput.disabled = true;
      setDemoStatus("Печатаем ответ…");

      try {
        const res = await fetch(demoApi + "/api/v1/demo-chat", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Demo-Chat-Token": demoToken,
          },
          body: JSON.stringify({ messages: demoHistory }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || !data.ok) {
          const err = data.error || "Не удалось получить ответ";
          setDemoStatus(err);
          demoHistory.pop();
          return;
        }
        const reply = String(data.reply || "").trim();
        if (reply) {
          demoHistory.push({ role: "assistant", content: reply });
          appendDemoBubble("assistant", reply);
        }
        setDemoStatus("");
      } catch {
        setDemoStatus("Сеть недоступна или CORS: проверьте URL API и DEMO_CHAT_CORS_ORIGIN на сервере.");
        demoHistory.pop();
      } finally {
        demoSend.disabled = false;
        demoInput.disabled = false;
        demoInput.focus();
      }
    });
  }

  // —— ROI Calculator ——
  function initRoiCalculator() {
    const bookingsInput = document.getElementById('roi-bookings');
    const timeInput = document.getElementById('roi-time');
    const noshowInput = document.getElementById('roi-noshow');
    const avgInput = document.getElementById('roi-avg');
    const hoursOut = document.getElementById('roi-hours');
    const savedOut = document.getElementById('roi-saved');
    const paybackOut = document.getElementById('roi-payback');

    if (!bookingsInput || !timeInput || !noshowInput || !avgInput) return;

    // Animate number change
    function animateNumber(el, targetValue, suffix = '') {
      if (!el || prefersReducedMotion) {
        if (el) el.textContent = targetValue + suffix;
        return;
      }
      const current = parseInt(el.textContent.replace(/\D/g, ''), 10) || 0;
      const diff = targetValue - current;
      if (diff === 0) return;

      const steps = 15;
      const stepValue = diff / steps;
      let step = 0;

      function tick() {
        step++;
        const value = step === steps ? targetValue : Math.round(current + stepValue * step);
        el.textContent = value.toLocaleString('ru-RU') + suffix;
        if (step < steps) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    }

    function calculate() {
      const bookings = parseInt(bookingsInput.value, 10) || 0;
      const timePerBooking = parseInt(timeInput.value, 10) || 0;
      const noshowRate = parseInt(noshowInput.value, 10) || 0;
      const avgCheck = parseInt(avgInput.value, 10) || 0;

      // Hours saved: bookings * minutes / 60
      const hoursSaved = Math.round((bookings * timePerBooking) / 60);

      // Money saved from reduced no-shows (assume bot reduces no-shows by 60%)
      const noshowReduction = 0.6;
      const currentNoShows = Math.round(bookings * (noshowRate / 100));
      const reducedNoShows = Math.round(currentNoShows * (1 - noshowReduction));
      const savedNoShows = currentNoShows - reducedNoShows;
      const moneySaved = savedNoShows * avgCheck;

      // Payback: assume 15000₽/month cost, calculate months
      const monthlyCost = 15000;
      const monthlyBenefit = moneySaved + (hoursSaved * 400); // 400₽/hour admin cost
      const paybackMonths = monthlyBenefit > 0 ? Math.max(1, Math.round(monthlyCost / monthlyBenefit)) : 99;

      animateNumber(hoursOut, hoursSaved);
      animateNumber(savedOut, moneySaved);
      if (paybackOut) paybackOut.textContent = paybackMonths > 12 ? '12+' : paybackMonths;
    }

    [bookingsInput, timeInput, noshowInput, avgInput].forEach(input => {
      input.addEventListener('input', calculate);
    });

    calculate(); // Initial calculation
  }

  initRoiCalculator();

  // —— Floating particles background (enhanced) ——
  function initParticles() {
    if (prefersReducedMotion) return;
    const hero = document.querySelector('.hero');
    if (!hero) return;

    const canvas = document.createElement('canvas');
    canvas.className = 'hero-particles';
    canvas.style.cssText = 'position:absolute;inset:0;pointer-events:none;z-index:0;opacity:0.5';
    hero.insertBefore(canvas, hero.firstChild);

    const ctx = canvas.getContext('2d');
    let particles = [];
    let mouseX = 0, mouseY = 0;

    function resize() {
      canvas.width = hero.offsetWidth;
      canvas.height = hero.offsetHeight;
    }

    function createParticle(atBottom = true) {
      return {
        x: Math.random() * canvas.width,
        y: atBottom ? canvas.height + 10 : Math.random() * canvas.height,
        size: Math.random() * 3 + 0.5,
        speed: Math.random() * 0.8 + 0.3,
        opacity: Math.random() * 0.6 + 0.2,
        drift: (Math.random() - 0.5) * 0.3,
        pulse: Math.random() * Math.PI * 2,
        pulseSpeed: Math.random() * 0.02 + 0.01,
      };
    }

    function init() {
      particles = [];
      const count = Math.min(60, Math.floor(canvas.width / 25));
      for (let i = 0; i < count; i++) {
        particles.push(createParticle(false));
      }
    }

    function animate() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      particles.forEach((p, i) => {
        // Movement
        p.y -= p.speed;
        p.x += p.drift;
        p.pulse += p.pulseSpeed;

        // Mouse interaction - particles drift away from cursor
        const dx = p.x - mouseX;
        const dy = p.y - mouseY;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < 100 && dist > 0) {
          const force = (100 - dist) / 100 * 0.5;
          p.x += (dx / dist) * force;
          p.y += (dy / dist) * force;
        }

        // Reset if off screen
        if (p.y < -10 || p.x < -10 || p.x > canvas.width + 10) {
          particles[i] = createParticle(true);
        }

        // Pulsing opacity
        const pulseOpacity = p.opacity * (0.7 + Math.sin(p.pulse) * 0.3);

        // Draw with glow
        ctx.save();
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(201, 168, 108, ${pulseOpacity})`;
        ctx.shadowColor = 'rgba(201, 168, 108, 0.5)';
        ctx.shadowBlur = p.size * 3;
        ctx.fill();
        ctx.restore();
      });

      requestAnimationFrame(animate);
    }

    hero.addEventListener('mousemove', (e) => {
      const rect = hero.getBoundingClientRect();
      mouseX = e.clientX - rect.left;
      mouseY = e.clientY - rect.top;
    });

    resize();
    init();
    animate();

    window.addEventListener('resize', () => {
      resize();
      init();
    });
  }

  initParticles();

  // —— Parallax layers on scroll ——
  function initParallax() {
    if (prefersReducedMotion) return;

    const layers = [
      { selector: '.hero-glow', speed: 0.3, maxOffset: 100 },
      { selector: '.hero-visual', speed: 0.15, maxOffset: 50 },
      { selector: '.hero-copy', speed: 0.05, maxOffset: 30 },
      { selector: '.phone-frame', speed: 0.2, maxOffset: 60 },
      { selector: '.audit-promo-card', speed: 0.08, maxOffset: 40 },
    ];

    const elements = [];
    layers.forEach(layer => {
      const el = document.querySelector(layer.selector);
      if (el) {
        elements.push({ el, ...layer, startY: 0 });
      }
    });

    if (elements.length === 0) return;

    let ticking = false;
    let scrollY = 0;

    function updateParallax() {
      elements.forEach(item => {
        const rect = item.el.getBoundingClientRect();
        const inView = rect.top < window.innerHeight && rect.bottom > 0;

        if (inView) {
          const offset = Math.min(item.maxOffset, Math.max(-item.maxOffset, scrollY * item.speed));
          item.el.style.transform = `translateY(${offset}px)`;
        }
      });
      ticking = false;
    }

    window.addEventListener('scroll', () => {
      scrollY = window.scrollY;
      if (!ticking) {
        requestAnimationFrame(updateParallax);
        ticking = true;
      }
    });
  }

  initParallax();


  // —— Morphing SVG icons ——
  function initMorphingIcons() {
    if (prefersReducedMotion) return;

    const icons = document.querySelectorAll('.morph-icon');
    icons.forEach(icon => {
      const paths = icon.querySelectorAll('path[data-morph]');
      if (paths.length < 2) return;

      let currentIndex = 0;
      const originalPaths = Array.from(paths).map(p => p.getAttribute('d'));

      setInterval(() => {
        const nextIndex = (currentIndex + 1) % originalPaths.length;
        const activePath = paths[0];

        activePath.style.transition = 'd 0.6s ease-in-out';
        activePath.setAttribute('d', originalPaths[nextIndex]);

        currentIndex = nextIndex;
      }, 3000);
    });
  }

  initMorphingIcons();

  // —— Scroll progress bar ——
  function initScrollProgress() {
    if (prefersReducedMotion) return;

    const bar = document.createElement('div');
    bar.className = 'scroll-progress';
    bar.style.cssText = `
      position: fixed;
      top: 0;
      left: 0;
      height: 3px;
      background: linear-gradient(90deg, #c9a86c 0%, #e8d5b5 50%, #c9a86c 100%);
      background-size: 200% 100%;
      z-index: 9999;
      transform-origin: left;
      transform: scaleX(0);
      transition: transform 0.1s ease-out;
      box-shadow: 0 0 10px rgba(201, 168, 108, 0.5);
    `;
    document.body.appendChild(bar);

    let animating = false;

    function updateProgress() {
      const scrollTop = window.scrollY;
      const docHeight = document.documentElement.scrollHeight - window.innerHeight;
      const progress = docHeight > 0 ? scrollTop / docHeight : 0;

      bar.style.transform = `scaleX(${progress})`;

      // Animate gradient
      const gradientPos = (progress * 100) % 200;
      bar.style.backgroundPosition = `${gradientPos}% 0`;

      animating = false;
    }

    window.addEventListener('scroll', () => {
      if (!animating) {
        requestAnimationFrame(updateProgress);
        animating = true;
      }
    });

    updateProgress();
  }

  initScrollProgress();

  // —— Email obfuscation ——
  document.querySelectorAll('.js-email').forEach(function(el) {
    var u = el.getAttribute('data-u');
    var d = el.getAttribute('data-d');
    if (u && d) {
      el.href = 'mailto:' + u + '@' + d;
    }
  });
})();
