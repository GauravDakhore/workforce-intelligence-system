/* Plotly dark-theme chart builders */
export const DARK = {
  paper_bgcolor: 'rgba(0,0,0,0)',
  plot_bgcolor:  'rgba(0,0,0,0)',
  font: { family: 'Inter, sans-serif', color: '#94a3b8', size: 12 },
  legend: { bgcolor: 'rgba(0,0,0,0)', font: { size: 11 } },
  margin: { t: 36, b: 36, l: 48, r: 20 },
};
export const GRID = {
  gridcolor: 'rgba(255,255,255,0.06)',
  zerolinecolor: 'rgba(255,255,255,0.06)',
};
export const COLORS = [
  '#6366f1','#06b6d4','#10b981','#f59e0b','#ef4444',
  '#8b5cf6','#ec4899','#14b8a6','#f97316','#a855f7',
];

function hex2rgba(hex, a) {
  const n = hex.replace('#','');
  const r = parseInt(n.slice(0,2),16), g = parseInt(n.slice(2,4),16), b = parseInt(n.slice(4,6),16);
  return `rgba(${r},${g},${b},${a})`;
}

/* ── Forecast line chart with confidence bands ── */
export function buildForecastChart(data, skills) {
  const traces = [];
  const allColors = ['#6366f1','#06b6d4','#10b981','#f59e0b','#ef4444','#8b5cf6','#ec4899'];

  skills.forEach((skill, i) => {
    const color = allColors[i % allColors.length];
    const rgba  = hex2rgba(color, 0.12);
    const hist  = data.filter(d => d.skill === skill && d.type === 'Historical');
    const fore  = data.filter(d => d.skill === skill && d.type === 'Forecast');

    if (hist.length) {
      traces.push({
        x: hist.map(d => d.month), y: hist.map(d => d.demand),
        name: skill, mode: 'lines+markers',
        line: { color, width: 2.5 }, marker: { size: 4, color },
        legendgroup: skill,
        hovertemplate: `<b>${skill}</b><br>%{x|%b %Y}<br>Demand: %{y:.0f}<extra></extra>`,
      });
    }
    if (fore.length) {
      traces.push({
        x: fore.map(d => d.month), y: fore.map(d => d.demand),
        name: `${skill} (forecast)`, mode: 'lines',
        line: { color, width: 2.5, dash: 'dot' },
        legendgroup: skill, showlegend: false,
        hovertemplate: `<b>${skill} — Forecast</b><br>%{x|%b %Y}<br>Predicted: %{y:.0f}<extra></extra>`,
      });
      // CI band
      const xBand = [...fore.map(d => d.month), ...fore.map(d => d.month).reverse()];
      const yBand = [...fore.map(d => d.upper), ...fore.map(d => d.lower).reverse()];
      traces.push({ x: xBand, y: yBand, fill: 'toself', fillcolor: rgba, line: { width: 0 }, showlegend: false, legendgroup: skill, hoverinfo: 'skip' });
    }
  });

  const layout = {
    ...DARK, height: 420, hovermode: 'x unified',
    xaxis: { title: 'Month', ...GRID, tickformat: '%b %Y' },
    yaxis: { title: 'Skill Demand', ...GRID },
  };
  return { traces, layout };
}

/* ── Horizontal bar chart ── */
export function barH(labels, values, title, colorscale = ['#1e1b4b','#6366f1','#06b6d4']) {
  return {
    traces: [{ x: values, y: labels, type: 'bar', orientation: 'h',
      marker: { color: values, colorscale, showscale: false },
      text: values.map(v => v.toFixed ? v.toFixed(1) : v),
      textposition: 'outside', textfont: { color: '#f1f5f9' },
    }],
    layout: { ...DARK, height: 360, title: { text: title, font: { size: 13, color: '#e2e8f0' } },
      xaxis: { ...GRID }, yaxis: { automargin: true } },
  };
}

/* ── Donut / Pie chart ── */
export function donut(labels, values, title) {
  return {
    traces: [{ type: 'pie', labels, values, hole: 0.5,
      marker: { colors: ['#6366f1','#06b6d4','#10b981','#f59e0b','#ef4444','#8b5cf6','#ec4899','#f97316'] },
      textfont: { color: '#f1f5f9' }, texttemplate: '%{label}<br>%{percent}',
    }],
    layout: { ...DARK, height: 360, title: { text: title, font: { size: 13, color: '#e2e8f0' } }, showlegend: true },
  };
}

/* ── Radar chart ── */
export function radar(categories, youValues, marketValues) {
  return {
    traces: [
      { type: 'scatterpolar', r: marketValues, theta: categories, fill: 'toself',
        name: 'Market', line: { color: '#6366f1', width: 2 }, fillcolor: 'rgba(99,102,241,0.12)' },
      { type: 'scatterpolar', r: youValues, theta: categories, fill: 'toself',
        name: 'You', line: { color: '#10b981', width: 2 }, fillcolor: 'rgba(16,185,129,0.12)' },
    ],
    layout: {
      ...DARK, height: 380,
      polar: {
        bgcolor: 'rgba(0,0,0,0)',
        radialaxis: { visible: true, gridcolor: 'rgba(255,255,255,0.1)', color: '#64748b', range: [0, 1] },
        angularaxis: { gridcolor: 'rgba(255,255,255,0.1)', color: '#94a3b8' },
      },
    },
  };
}

/* ── Heatmap ── */
export function heatmap(z, x, y, title) {
  return {
    traces: [{ type: 'heatmap', z, x, y,
      colorscale: [[0,'#0a0e1a'],[0.33,'#3730a3'],[0.66,'#6366f1'],[1,'#06b6d4']],
      showscale: false,
    }],
    layout: { ...DARK, height: Math.max(260, y.length * 42),
      title: { text: title, font: { size: 13, color: '#e2e8f0' } },
      xaxis: { tickangle: -45, tickfont: { size: 9 } },
      yaxis: { tickfont: { size: 10 } },
    },
  };
}

export function plot(id, { traces, layout }) {
  const config = { responsive: true, displayModeBar: false };
  Plotly.newPlot(id, traces, layout, config);
}
