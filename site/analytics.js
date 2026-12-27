export function startAnalytics() {
  const { umamiId, siteUrl } = document.body.dataset;
  if (!umamiId || new URL('./', location.href).href !== siteUrl ||
      navigator.doNotTrack === '1' || navigator.globalPrivacyControl) return () => {};

  const script = document.createElement('script');
  script.src = 'https://cloud.umami.is/script.js';
  script.referrerPolicy = 'no-referrer';
  script.dataset.websiteId = umamiId;
  script.dataset.autoTrack = 'false';
  script.dataset.doNotTrack = 'true';
  // Use the canonical site URL for every event. Search text lives in location.search.
  const referrer = /^https?:\/\//.test(document.referrer) ? new URL(document.referrer).origin : '';
  let pending = [];
  async function send(name, data) {
    try {
      await window.umami.track({
        website: umamiId,
        hostname: location.hostname,
        url: siteUrl,
        referrer,
        title: 'Awesome Code World Model',
        name,
        data,
      });
    } catch {
      // Tracking failures must never interrupt the library.
    }
  }
  script.onload = () => {
    send();
    for (const args of pending) send(...args);
    pending = null;
  };
  script.onerror = () => { pending = null; };
  document.head.append(script);
  return (name, data) => {
    if (!pending) return send(name, data);
    if (pending.length < 20) pending.push([name, data]);
  };
}
