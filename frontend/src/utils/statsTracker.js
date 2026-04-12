export function updateToolStats(toolId) {
  try {
    const raw = localStorage.getItem("yn_stats");
    const stats = raw ? JSON.parse(raw) : { toolsUsed: [], totalScans: 0 };
    stats.totalScans = (stats.totalScans || 0) + 1;
    if (!Array.isArray(stats.toolsUsed)) stats.toolsUsed = [];
    if (!stats.toolsUsed.includes(toolId)) {
      stats.toolsUsed.push(toolId);
    }
    stats.lastScan = new Date().toISOString();
    localStorage.setItem("yn_stats", JSON.stringify(stats));
  } catch (e) {
    console.error("Stats update failed:", e);
  }
}

export function getToolStats() {
  try {
    const raw = localStorage.getItem("yn_stats");
    return raw ? JSON.parse(raw) : { toolsUsed: [], totalScans: 0 };
  } catch (e) {
    return { toolsUsed: [], totalScans: 0 };
  }
}
