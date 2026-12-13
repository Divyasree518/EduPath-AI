/* EduPath AI - Chart.js Theme & Reusable Chart Helpers */
(function (global) {
  const PALETTE = {
    navy: '#0f1f4b',
    navySoft: 'rgba(15, 31, 75, 0.14)',
    purple: '#7c3aed',
    purpleSoft: 'rgba(124, 58, 237, 0.16)',
    emerald: '#059669',
    emeraldSoft: 'rgba(5, 150, 105, 0.14)',
    amber: '#d97706',
    slate: '#64748b',
    grid: '#e2e8f0'
  };

  if (global.Chart) {
    Chart.defaults.font.family = "'Plus Jakarta Sans', 'Inter', sans-serif";
    Chart.defaults.color = '#475569';
    Chart.defaults.plugins.tooltip.backgroundColor = '#0f172a';
    Chart.defaults.plugins.tooltip.padding = 10;
    Chart.defaults.plugins.tooltip.cornerRadius = 8;
  }

  const registry = {};

  function createOrReplace(canvasId, config) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !global.Chart) return null;
    if (registry[canvasId]) {
      registry[canvasId].destroy();
    }
    registry[canvasId] = new Chart(canvas, config);
    return registry[canvasId];
  }

  global.EduPathCharts = {
    PALETTE,
    createOrReplace
  };
})(window);
