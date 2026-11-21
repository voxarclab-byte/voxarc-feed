// Pure selection for topic alerts. No secrets and no network.

export function isHigh(item) {
  const signal = (item && item.signal) || {};
  const policy = signal.policy || item.policy || {};
  const imp = String(signal.importance || signal.impact || '').toLowerCase();
  const score = Number(policy.impact_score_10);
  return imp === 'high' || score >= 7;
}

export function followsDesk(item, topics) {
  const followed = Array.isArray(topics) ? topics.filter(Boolean) : [];
  if (!followed.length) return false;
  const itemTopics = (item && item.topics) || [];
  if (itemTopics.some((t) => followed.indexOf(t) >= 0)) return true;
  return followed.indexOf(item && item.primary) >= 0;
}

// devices: [{ device_id, token, platform, topics }]
// sent: [{ device_id, signal_id }]
// Returns one row per device and new high-impact signal in a followed desk.
export function pendingAlerts(items, devices, sent) {
  const seen = new Set((sent || []).map((row) => row.device_id + '\n' + row.signal_id));
  const out = [];
  (devices || []).forEach((device) => {
    if (!device || !device.token || !device.device_id) return;
    (items || []).forEach((item) => {
      if (!item || !item.id || !isHigh(item) || !followsDesk(item, device.topics)) return;
      const key = device.device_id + '\n' + item.id;
      if (seen.has(key)) return;
      seen.add(key);
      out.push({
        device_id: device.device_id,
        token: device.token,
        platform: device.platform === 'android' ? 'android' : 'ios',
        signal_id: String(item.id),
        title: String(item.title || 'New high-impact signal'),
        topic: (device.topics && device.topics[0]) || 'desk'
      });
    });
  });
  return out;
}
