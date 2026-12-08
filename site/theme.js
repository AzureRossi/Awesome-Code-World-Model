/* 全站只提供浅色主题；清除旧版本留下的 System / Dark 偏好，避免回访用户仍看到深色页面。 */
(() => {
  'use strict';
  const root = document.documentElement;
  root.dataset.theme = 'light';
  root.dataset.themePreference = 'light';
  try { localStorage.removeItem('cwm-theme'); } catch (_) { /* 无法访问本地存储时直接使用浅色。 */ }
})();
