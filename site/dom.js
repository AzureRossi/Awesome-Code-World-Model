export const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );

const $ = (s) => document.querySelector(s);
// Focus the dialog, not its first button, so nothing is highlighted on open.
function openDialog(dialog) {
  dialog.showModal();
  dialog.focus({ preventScroll: true });
}
const dateFormats = {
  day: { month: 'short', day: 'numeric' },
  dayYear: { month: 'short', day: 'numeric', year: 'numeric' },
  month: { month: 'short' },
  monthYear: { month: 'long', year: 'numeric' },
};
const dateFormatters = {};
function formatDate(iso, type) {
  dateFormatters[type] ??= new Intl.DateTimeFormat('en', { ...dateFormats[type], timeZone: 'UTC' });
  return dateFormatters[type].format(new Date(iso + 'T00:00:00Z'));
}
const monthName = (key) => formatDate(key + '-01', 'month');

export { $, openDialog, formatDate, monthName };
