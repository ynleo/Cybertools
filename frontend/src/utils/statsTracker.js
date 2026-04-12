import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

// Track a tool scan — persists to MongoDB, falls back to localStorage
export async function updateToolStats(toolId) {
  // Always update localStorage as instant cache
  try {
    const raw = localStorage.getItem("yn_stats");
    const stats = raw ? JSON.parse(raw) : { toolsUsed: [], totalScans: 0 };
    stats.totalScans = (stats.totalScans || 0) + 1;
    if (!Array.isArray(stats.toolsUsed)) stats.toolsUsed = [];
    if (!stats.toolsUsed.includes(toolId)) stats.toolsUsed.push(toolId);
    stats.lastScan = new Date().toISOString();
    localStorage.setItem("yn_stats", JSON.stringify(stats));
  } catch (e) { /* silent */ }

  // Persist to MongoDB
  try {
    await axios.post(`${API}/stats/track-scan`, { tool_id: toolId }, { withCredentials: true });
  } catch (e) { /* silent — localStorage is fallback */ }
}

// Get stats — prefers localStorage for instant display
export function getToolStats() {
  try {
    const raw = localStorage.getItem("yn_stats");
    return raw ? JSON.parse(raw) : { toolsUsed: [], totalScans: 0 };
  } catch (e) {
    return { toolsUsed: [], totalScans: 0 };
  }
}
