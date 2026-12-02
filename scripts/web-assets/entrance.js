/* 版の入口だけで使う。初期化に失敗した場合は全言語のリンクを残す。 */
(() => {
  "use strict";
  const control = document.querySelector(".web-language-control");
  const select = document.querySelector("#web-language-select");
  const navigation = document.querySelector(".web-languages");
  const sections = Array.from(document.querySelectorAll(".web-language"));
  if (!control || !select || !navigation || sections.length === 0) return;

  const fallback = () => {
    sections.forEach(section => { section.hidden = false; });
    navigation.hidden = false;
    control.hidden = true;
    select.removeEventListener("change", changeLanguage);
    window.removeEventListener("hashchange", showLanguage);
    window.removeEventListener("popstate", showLanguage);
  };
  const codes = Array.from(select.options, option => option.value);
  const defaultCode = codes.includes("ja") ? "ja" : codes[0];

  function showLanguage() {
    try {
      const code = codes.find(value => location.hash === `#language-${value}`) || defaultCode;
      const hash = `#language-${code}`;
      // 初回の空hashは既定値を表す。読み込み中に節のhashを足すと、
      // ブラウザが言語節へスクロールし、版・言語の選択が隠れてしまう。
      if (location.hash && location.hash !== hash) history.replaceState(null, "", hash);
      select.value = code;
      sections.forEach(section => { section.hidden = section.id !== `language-${code}`; });
      return true;
    } catch (_) {
      fallback();
      return false;
    }
  }

  function changeLanguage() {
    try {
      const hash = `#language-${select.value}`;
      if (location.hash !== hash) history.pushState(null, "", hash);
      showLanguage();
    } catch (_) {
      fallback();
    }
  }

  try {
    // 一部だけ一致するHTMLでは隠さず、すべての言語へ到達できる状態を保つ。
    if (codes.length !== sections.length || new Set(codes).size !== codes.length ||
        new Set(sections.map(section => section.id)).size !== sections.length ||
        sections.some(section => !codes.some(code => section.id === `language-${code}`))) return;
    select.addEventListener("change", changeLanguage);
    window.addEventListener("hashchange", showLanguage);
    window.addEventListener("popstate", showLanguage);
    if (!showLanguage()) return;
    navigation.hidden = true;
    control.hidden = false;
  } catch (_) {
    fallback();
  }
})();
