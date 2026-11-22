/* Local application translations. No external service is used. */
(() => {
  "use strict";
  const data = window.atlasTranslationData;
  const tr = (message, values = {}) => {
    const translated = data.messages[message] ?? message;
    return translated.replace(/\{(\w+)\}/g, (match, key) =>
      Object.prototype.hasOwnProperty.call(values, key) ? String(values[key]) : match);
  };
  document.documentElement.lang = data.language;
  document.title = tr(document.title);
  for (const element of document.querySelectorAll('[title], [aria-label], [placeholder]')) {
    for (const attribute of ['title', 'aria-label', 'placeholder']) {
      if (element.hasAttribute(attribute)) element.setAttribute(attribute, tr(element.getAttribute(attribute)));
    }
  }
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    if (['SCRIPT', 'STYLE'].includes(node.parentElement.tagName)) continue;
    const message = node.textContent.trim();
    if (Object.prototype.hasOwnProperty.call(data.messages, message)) {
      node.textContent = node.textContent.replace(message, tr(message));
    }
  }
  window.AtlasI18n = Object.freeze({tr, locale: data.locale, language: data.language});
})();
