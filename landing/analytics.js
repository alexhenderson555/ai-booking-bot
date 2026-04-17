/**
 * Яндекс.Метрика — код счётчика из кабинета Метрики.
 * Сменить счётчик: замените YM_COUNTER_ID и те же цифры в <noscript> на всех страницах.
 */
(function () {
  "use strict";

  var YM_COUNTER_ID = 108491219;

  if (!YM_COUNTER_ID) {
    return;
  }

  window.dataLayer = window.dataLayer || [];

  (function (m, e, t, r, i, k, a) {
    m[i] =
      m[i] ||
      function () {
        (m[i].a = m[i].a || []).push(arguments);
      };
    m[i].l = 1 * new Date();
    for (var j = 0; j < document.scripts.length; j++) {
      if (document.scripts[j].src === r) {
        return;
      }
    }
    k = e.createElement(t);
    a = e.getElementsByTagName(t)[0];
    k.async = 1;
    k.src = r;
    a.parentNode.insertBefore(k, a);
  })(
    window,
    document,
    "script",
    "https://mc.yandex.ru/metrika/tag.js?id=" + YM_COUNTER_ID,
    "ym"
  );

  window.ym(YM_COUNTER_ID, "init", {
    ssr: true,
    webvisor: true,
    clickmap: true,
    ecommerce: "dataLayer",
    referrer: document.referrer,
    url: location.href,
    accurateTrackBounce: true,
    trackLinks: true,
  });
})();
