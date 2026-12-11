let chartLatency = null;
let chartCpu = null;
let chartReplicas = null;
let chartSla = null;

const maxPoints = 20;
let demoMode = false;
let demoEvents = [];
let demoMetrics = {
  active_containers: 1,
  target_replicas: 1,
  cpu_percent: 24.6,
  memory_percent: 43.2,
  memory_mb: 1180,
  p95_latency_ms: 96.4,
  request_rate: 3.2,
  sla_breach_percent: 0,
  cooldown: { cooldown_k: 0, is_blocked: false },
  containers: [{ container_name: 'demo-worker-1', ip: '127.0.0.1', health: 'DEMO', avg_latency_ms: 96.4, error_rate: 0, requests: 128, nginx_weight: 10 }]
};

function apiFetch(path, options = {}) {
  const baseUrl = (localStorage.getItem('workflowApiUrl') || '').replace(/\/+$/, '');
  const headers = new Headers(options.headers || {});
  const accessKey = localStorage.getItem('workflowApiKey');
  if (accessKey) headers.set('X-Workflow-Key', accessKey);
  return fetch(`${baseUrl}${path}`, { ...options, headers });
}

function showFeedback(message) {
  const feedback = document.getElementById('action-feedback');
  if (feedback) feedback.textContent = message;
}

function setDashboardOffline() {
  demoMode = true;
  const badge = document.getElementById('system-status-badge');
  if (badge) {
    badge.textContent = 'DEMO MODE · SIMULATED';
    badge.classList.add('demo');
  }
  showFeedback('The backend is offline. Controls are using simulated demo data.');
  renderDemoMetrics();
}

function initCharts() {
  const latencyCanvas = document.getElementById('chart-latency');
  const cpuCanvas = document.getElementById('chart-cpu');
  const replicasCanvas = document.getElementById('chart-replicas');
  const slaCanvas = document.getElementById('chart-sla');

  if (!latencyCanvas || !cpuCanvas || !replicasCanvas || !slaCanvas || typeof Chart === 'undefined') return;

  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false } },
    scales: {
      x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8', font: { size: 10 } } },
      y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8', font: { size: 10 } }, beginAtZero: true }
    }
  };

  chartLatency = new Chart(latencyCanvas.getContext('2d'), {
    type: 'line',
    data: { labels: [], datasets: [{ label: 'P95 Latency (ms)', data: [], borderColor: '#f59e0b', backgroundColor: 'rgba(245,158,11,0.1)', fill: true, tension: 0.3 }] },
    options: chartOptions
  });

  chartCpu = new Chart(cpuCanvas.getContext('2d'), {
    type: 'line',
    data: { labels: [], datasets: [{ label: 'CPU %', data: [], borderColor: '#38bdf8', backgroundColor: 'rgba(56,189,248,0.1)', fill: true, tension: 0.3 }] },
    options: chartOptions
  });

  chartReplicas = new Chart(replicasCanvas.getContext('2d'), {
    type: 'line',
    data: { labels: [], datasets: [{ label: 'Replicas', data: [], borderColor: '#22c55e', backgroundColor: 'rgba(34,197,94,0.1)', fill: true, stepped: true }] },
    options: chartOptions
  });

  chartSla = new Chart(slaCanvas.getContext('2d'), {
    type: 'line',
    data: { labels: [], datasets: [{ label: 'SLA Breach %', data: [], borderColor: '#ef4444', backgroundColor: 'rgba(239,68,68,0.1)', fill: true, tension: 0.3 }] },
    options: chartOptions
  });
}

function updateChart(chart, label, value) {
  if (!chart) return;
  if (chart.data.labels.length >= maxPoints) {
    chart.data.labels.shift();
    chart.data.datasets[0].data.shift();
  }
  chart.data.labels.push(label);
  chart.data.datasets[0].data.push(value);
  chart.update('quiet');
}

function renderDemoMetrics() {
  const metricValues = {
    'kpi-containers': demoMetrics.active_containers,
    'kpi-containers-sub': `Target: ${demoMetrics.target_replicas} replicas (demo)`,
    'kpi-cpu': `${demoMetrics.cpu_percent.toFixed(1)}%`,
    'kpi-memory': `${demoMetrics.memory_percent.toFixed(1)}%`,
    'kpi-memory-mb': `${demoMetrics.memory_mb} MB (demo)`,
    'kpi-rate': `${demoMetrics.request_rate.toFixed(2)} /s`,
    'kpi-p95': `${demoMetrics.p95_latency_ms.toFixed(1)} ms`,
    'kpi-sla': `${demoMetrics.sla_breach_percent.toFixed(1)}%`,
    'kpi-cooldown': `k = ${demoMetrics.cooldown.cooldown_k}`,
    'kpi-cooldown-sub': 'Simulated cooldown',
    'live-p95': `${demoMetrics.p95_latency_ms.toFixed(1)} ms`,
    'live-throughput': `${demoMetrics.request_rate.toFixed(2)} /s`,
    'live-sla': `${demoMetrics.sla_breach_percent.toFixed(1)}%`
  };

  Object.entries(metricValues).forEach(([id, value]) => {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
  });

  const tbody = document.getElementById('container-table-body');
  if (tbody) {
    tbody.innerHTML = demoMetrics.containers.map(container => `
      <tr>
        <td><strong>${container.container_name}</strong></td>
        <td>${container.ip}</td>
        <td><span class="status-tag status-degraded">DEMO</span></td>
        <td>${container.avg_latency_ms.toFixed(1)} ms</td>
        <td>${(container.error_rate * 100).toFixed(1)}%</td>
        <td>${container.requests}</td>
        <td><strong>w = ${container.nginx_weight}</strong></td>
      </tr>
    `).join('');
  }

  const timeLabel = new Date().toLocaleTimeString().split(' ')[0];
  updateChart(chartLatency, timeLabel, demoMetrics.p95_latency_ms);
  updateChart(chartCpu, timeLabel, demoMetrics.cpu_percent);
  updateChart(chartReplicas, timeLabel, demoMetrics.active_containers);
  updateChart(chartSla, timeLabel, demoMetrics.sla_breach_percent);
}

async function refreshDashboard() {
  if (demoMode) {
    renderDemoMetrics();
    showFeedback(`Simulated metrics refreshed at ${new Date().toLocaleTimeString()}.`);
    return;
  }

  try {
    const res = await apiFetch('/api/metrics');
    if (!res.ok || !res.headers.get('content-type')?.includes('application/json')) {
      throw new Error('Workflow API is unavailable');
    }
    const data = await res.json();
    const badge = document.getElementById('system-status-badge');
    if (badge) {
      badge.textContent = 'SYSTEM OPERATIONAL';
      badge.classList.remove('offline');
    }

    const containersValue = document.getElementById('kpi-containers');
    if (containersValue) {
      containersValue.textContent = data.active_containers || 1;
      document.getElementById('kpi-containers-sub').textContent = `Target: ${data.target_replicas || 1} Replicas`;
    }

    const cpuEl = document.getElementById('kpi-cpu');
    if (cpuEl) cpuEl.textContent = `${data.cpu_percent || 0}%`;

    const memoryEl = document.getElementById('kpi-memory');
    if (memoryEl) memoryEl.textContent = `${data.memory_percent || 0}%`;

    const memoryMbEl = document.getElementById('kpi-memory-mb');
    if (memoryMbEl) memoryMbEl.textContent = `${data.memory_mb || 0} MB`;

    const rateEl = document.getElementById('kpi-rate');
    if (rateEl) rateEl.textContent = `${data.request_rate || 0.0} /s`;

    const p95 = data.p95_latency_ms || 0.0;
    const kpiP95 = document.getElementById('kpi-p95');
    if (kpiP95) {
      kpiP95.textContent = `${p95.toFixed(1)} ms`;
      if (p95 > 250) {
        kpiP95.style.color = '#ef4444';
      } else if (p95 > 200) {
        kpiP95.style.color = '#f59e0b';
      } else {
        kpiP95.style.color = '#f8fafc';
      }
    }

    const sla = data.sla_breach_percent || 0.0;
    const kpiSla = document.getElementById('kpi-sla');
    if (kpiSla) kpiSla.textContent = `${sla.toFixed(1)}%`;

    const cd = data.cooldown || {};
    const kpiCooldown = document.getElementById('kpi-cooldown');
    const kpiCooldownSub = document.getElementById('kpi-cooldown-sub');
    if (kpiCooldown) kpiCooldown.textContent = `k = ${cd.cooldown_k || 0}`;
    if (kpiCooldownSub) kpiCooldownSub.textContent = cd.is_blocked ? `Cooldown: ${cd.remaining_cooldown_seconds}s` : 'Status: Ready';

    const liveP95 = document.getElementById('live-p95');
    if (liveP95) liveP95.textContent = `${p95.toFixed(1)} ms`;

    const liveThroughput = document.getElementById('live-throughput');
    if (liveThroughput) liveThroughput.textContent = `${(data.request_rate || 0.0).toFixed(2)} /s`;

    const liveSla = document.getElementById('live-sla');
    if (liveSla) liveSla.textContent = `${sla.toFixed(1)}%`;

    const timeLabel = new Date().toLocaleTimeString().split(' ')[0];
    updateChart(chartLatency, timeLabel, p95);
    updateChart(chartCpu, timeLabel, data.cpu_percent || 0);
    updateChart(chartReplicas, timeLabel, data.active_containers || 1);
    updateChart(chartSla, timeLabel, sla);

    const tbody = document.getElementById('container-table-body');
    const containers = data.containers || [];

    if (tbody) {
      if (containers.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="loading">No active containers discovered</td></tr>`;
      } else {
        tbody.innerHTML = containers.map(c => {
          const health = c.health || 'HEALTHY';
          const healthClass = health === 'HEALTHY' ? 'status-healthy' : (health === 'DEGRADED' ? 'status-degraded' : 'status-unhealthy');
          return `
            <tr>
              <td><strong>${c.container_name || c.container_id}</strong></td>
              <td>${c.ip || '127.0.0.1'}</td>
              <td><span class="status-tag ${healthClass}">${health}</span></td>
              <td>${(c.avg_latency_ms || 0).toFixed(1)} ms</td>
              <td>${((c.error_rate || 0) * 100).toFixed(1)}%</td>
              <td>${c.requests || 0}</td>
              <td><strong>w = ${c.nginx_weight || 10}</strong></td>
            </tr>
          `;
        }).join('');
      }
    }

    fetchScalingEvents();
  } catch (err) {
    setDashboardOffline();
  }
}

async function fetchScalingEvents() {
  try {
    const res = await apiFetch('/api/scaling-events');
    if (!res.ok || !res.headers.get('content-type')?.includes('application/json')) return;
    const data = await res.json();
    const timeline = document.getElementById('scaling-timeline');
    const events = data.events || [];

    if (!timeline) return;

    if (events.length === 0) {
      timeline.innerHTML = '<div class="timeline-empty">No scaling events recorded yet</div>';
      return;
    }

    timeline.innerHTML = events.slice(0, 5).map(e => `
      <div class="timeline-item">
        <span class="timeline-time">${e.timestamp.split(' ')[1] || e.timestamp}</span>
        <div class="timeline-desc">
          <strong>${e.action}</strong>: ${e.old_replicas} ➔ ${e.new_replicas} Replicas
          <div style="font-size:0.75rem; color:#94a3b8;">${e.reason} (P95=${(e.p95_latency || 0).toFixed(1)}ms, CPU=${(e.cpu_percent || 0).toFixed(1)}%, k=${e.cooldown_k})</div>
        </div>
      </div>
    `).join('');
  } catch (err) {
    const timeline = document.getElementById('scaling-timeline');
    if (timeline) timeline.innerHTML = '<div class="timeline-empty">Scaling history is unavailable without the backend.</div>';
  }
}

async function triggerLoad(type) {
  if (demoMode) {
    runDemoLoad(type);
    return;
  }

  try {
    const res = await apiFetch('/api/demo/load', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ type })
    });
    if (!res.ok || !res.headers.get('content-type')?.includes('application/json')) {
      throw new Error('Workflow API is unavailable');
    }
    const data = await res.json();
    showFeedback(data.message || `${type} load started.`);
    refreshDashboard();
  } catch (err) {
    setDashboardOffline();
    runDemoLoad(type);
  }
}

function runDemoLoad(type) {
  const isBurst = type === 'burst';
  const oldReplicas = demoMetrics.active_containers;
  demoMetrics = {
    ...demoMetrics,
    active_containers: isBurst ? 3 : 1,
    target_replicas: isBurst ? 3 : 1,
    cpu_percent: isBurst ? 88.4 : 36.2,
    memory_percent: isBurst ? 76.1 : 49.5,
    memory_mb: isBurst ? 2072 : 1320,
    p95_latency_ms: isBurst ? 318.7 : 124.3,
    request_rate: isBurst ? 18.6 : 4.8,
    sla_breach_percent: isBurst ? 12.5 : 0,
    cooldown: { cooldown_k: isBurst ? 1 : 0, is_blocked: isBurst },
    containers: Array.from({ length: isBurst ? 3 : 1 }, (_, index) => ({
      container_name: `demo-worker-${index + 1}`,
      ip: `10.0.0.${index + 1}`,
      health: 'DEMO',
      avg_latency_ms: (isBurst ? 318.7 : 124.3) - index * 24,
      error_rate: isBurst ? index * 0.02 : 0,
      requests: (isBurst ? 420 : 156) + index * 37,
      nginx_weight: 10 - index
    }))
  };

  if (isBurst) {
    demoEvents.unshift({ action: 'SIMULATED SCALE UP', old_replicas: oldReplicas, new_replicas: 3 });
  }

  renderDemoMetrics();
  showFeedback(`${isBurst ? 'Burst' : 'Normal'} load scenario completed using simulated metrics.`);
  const timeline = document.getElementById('scaling-timeline');
  if (timeline && demoEvents.length) {
    timeline.innerHTML = demoEvents.slice(0, 5).map(event => `<div class="timeline-item"><span class="timeline-time">DEMO</span><div class="timeline-desc"><strong>${event.action}</strong>: ${event.old_replicas} to ${event.new_replicas} replicas</div></div>`).join('');
  }
}

async function submitSampleWorkflow() {
  const output = document.getElementById('workflowResult');

  if (demoMode) {
    showDemoWorkflow(output);
    return;
  }

  try {
    const res = await apiFetch('/api/workflow', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tasks: [
          { name: 'Task 1: Preprocess', duration: 0.15 },
          { name: 'Task 2: Execute Workflow', duration: 0.2 }
        ]
      })
    });
    if (!res.ok || !res.headers.get('content-type')?.includes('application/json')) {
      throw new Error('Workflow API is unavailable');
    }

    const data = await res.json();
    const summary = `Workflow ID: ${data.workflow_id}\nStatus: ${data.status}\nContainer: ${data.container}\nResponse time: ${data.response_time_ms} ms\nTasks completed: ${data.tasks_completed}\n\n${JSON.stringify(data.tasks, null, 2)}`;

    if (output) {
      output.textContent = summary;
    } else {
      alert(summary);
    }

    if (typeof refreshDashboard === 'function') {
      refreshDashboard();
    }
  } catch (err) {
    setDashboardOffline();
    showDemoWorkflow(output);
  }
}

async function submitTaskForm(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const output = document.getElementById('workflowResult');
  const values = Object.fromEntries(new FormData(form).entries());
  const task = {
    name: values.name,
    cpu_cores: Number(values.cpu_cores),
    memory_mb: Number(values.memory_mb),
    execution_time_seconds: Number(values.execution_time_seconds),
    available_cpu_cores: Number(values.available_cpu_cores),
    available_memory_mb: Number(values.available_memory_mb)
  };
  if (demoMode) {
    renderTaskResult(output, {
      workflow_id: `demo-${Math.random().toString(16).slice(2, 8)}`,
      status: 'COMPLETED (simulated)',
      container: 'demo-worker-1',
      tasks_completed: 1,
      response_time_ms: Math.round(task.execution_time_seconds * 1000),
      scheduling: buildDemoSchedule(task)
    });
    return;
  }
  if (output) output.textContent = 'Analyzing requirements, selecting a worker, and running the task…';
  try {
    const res = await apiFetch('/api/workflow', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ task })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Task submission failed');
    renderTaskResult(output, data);
    refreshDashboard();
  } catch (err) {
    setDashboardOffline();
    renderTaskResult(output, {
      workflow_id: `demo-${Math.random().toString(16).slice(2, 8)}`,
      status: 'COMPLETED (simulated)',
      container: 'demo-worker-1',
      tasks_completed: 1,
      response_time_ms: Math.round(task.execution_time_seconds * 1000),
      scheduling: buildDemoSchedule(task),
      note: 'Backend unavailable. This result is simulated and was not executed on a cloud worker.'
    });
  }
}

function buildDemoSchedule(task) {
  const replicas = Math.max(1, Math.ceil(Math.max(
    task.cpu_cores / task.available_cpu_cores,
    task.memory_mb / task.available_memory_mb
  )));
  return {
    algorithm: 'Adaptive Auto-Scaling + Lightweight Load Balancing',
    selected_server: 'demo-worker-1',
    selection_reason: 'Executed on this demo worker. With multiple workers, live latency and error metrics can weight routing.',
    scale_action: replicas > 1 ? 'Scale out recommended' : 'No additional capacity needed',
    required_replicas: replicas,
    resource_fit: replicas > 1 ? 'Task demand exceeds supplied capacity; additional replicas are recommended. This demo does not provision them.' : 'Fits the capacity supplied in this request',
    task: { cpu_cores: task.cpu_cores, memory_mb: task.memory_mb, execution_time_seconds: task.execution_time_seconds },
    available: { cpu_cores: task.available_cpu_cores, memory_mb: task.available_memory_mb }
  };
}

function renderTaskResult(output, data) {
  const s = data.scheduling || {};
  const lines = [
    `Workflow ID: ${data.workflow_id}`,
    `Status: ${data.status}`,
    `Selected server: ${s.selected_server || data.container || 'N/A'}`,
    `Scaling: ${s.scale_action || 'Not required'}`,
    `Recommended replicas: ${s.required_replicas || 1}`,
    `Resource check: ${s.resource_fit || 'N/A'}`,
    `Completed tasks: ${data.tasks_completed}`,
    `Response time: ${data.response_time_ms} ms`,
    `Algorithm: ${s.algorithm || 'Adaptive task scheduler'}`
  ];
  if (s.task) lines.push(`Task demand: ${s.task.cpu_cores} CPU cores, ${s.task.memory_mb} MB, ${s.task.execution_time_seconds}s`);
  if (s.available) lines.push(`Capacity supplied: ${s.available.cpu_cores} CPU cores, ${s.available.memory_mb} MB`);
  if (s.selection_reason) lines.push(`Routing: ${s.selection_reason}`);
  if (data.note) lines.push('', data.note);
  if (output) output.textContent = lines.join('\n');
  showFeedback(`Task ${data.workflow_id} ${data.status.toLowerCase()}.`);
}

function showDemoWorkflow(output) {
  const workflowId = `demo-${Math.random().toString(16).slice(2, 8)}`;
  const summary = `SIMULATED WORKFLOW\nWorkflow ID: ${workflowId}\nStatus: COMPLETED (demo)\nTasks completed: 2\nResponse time: 350 ms\n\nThis browser-only demo did not send tasks to a backend.`;
  if (output) output.textContent = summary;
  showFeedback(`Sample workflow ${workflowId} completed in demo mode.`);
}

async function connectLiveBackend(event) {
  event.preventDefault();
  const urlInput = document.getElementById('backend-url');
  const keyInput = document.getElementById('backend-key');
  const badge = document.getElementById('system-status-badge');

  try {
    const parsedUrl = new URL(urlInput.value.trim());
    const isLocal = ['localhost', '127.0.0.1'].includes(parsedUrl.hostname);
    if (parsedUrl.protocol !== 'https:' && !(isLocal && parsedUrl.protocol === 'http:')) {
      throw new Error('Use an HTTPS tunnel URL. HTTP is allowed only for localhost.');
    }

    const baseUrl = parsedUrl.origin;
    const accessKey = keyInput.value.trim() || localStorage.getItem('workflowApiKey') || '';
    const headers = accessKey ? { 'X-Workflow-Key': accessKey } : {};
    const response = await fetch(`${baseUrl}/api/metrics`, { headers });
    if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) {
      throw new Error(response.status === 401 ? 'Access key was rejected.' : 'Backend API did not return metrics.');
    }

    localStorage.setItem('workflowApiUrl', baseUrl);
    if (accessKey) localStorage.setItem('workflowApiKey', accessKey);
    else localStorage.removeItem('workflowApiKey');
    demoMode = false;
    if (badge) {
      badge.textContent = 'LIVE BACKEND';
      badge.classList.remove('demo', 'offline');
    }
    showFeedback('Live backend connected. Dashboard is polling real server metrics.');
    await refreshDashboard();
  } catch (err) {
    showFeedback(`Could not connect: ${err.message}`);
  }
}

function disconnectLiveBackend() {
  localStorage.removeItem('workflowApiUrl');
  localStorage.removeItem('workflowApiKey');
  demoMode = true;
  const urlInput = document.getElementById('backend-url');
  const keyInput = document.getElementById('backend-key');
  const badge = document.getElementById('system-status-badge');
  if (urlInput) urlInput.value = '';
  if (keyInput) keyInput.value = '';
  if (badge) {
    badge.textContent = 'DEMO MODE · SIMULATED';
    badge.classList.add('demo');
  }
  renderDemoMetrics();
  showFeedback('Using simulated demo data.');
}

document.addEventListener('DOMContentLoaded', () => {
  const backendUrlInput = document.getElementById('backend-url');
  if (backendUrlInput) backendUrlInput.value = localStorage.getItem('workflowApiUrl') || '';

  const connectForm = document.getElementById('backend-connect-form');
  if (connectForm) connectForm.addEventListener('submit', connectLiveBackend);

  const disconnectButton = document.getElementById('backend-disconnect');
  if (disconnectButton) disconnectButton.addEventListener('click', disconnectLiveBackend);

  const runButton = document.getElementById('runWorkflow');
  if (runButton) {
    runButton.addEventListener('click', submitSampleWorkflow);
  }

  const taskForm = document.getElementById('task-form');
  if (taskForm) taskForm.addEventListener('submit', submitTaskForm);

  const dashboardButton = document.getElementById('btn-normal-load');
  if (dashboardButton) {
    dashboardButton.addEventListener('click', () => triggerLoad('normal'));
  }

  const burstButton = document.getElementById('btn-burst-load');
  if (burstButton) {
    burstButton.addEventListener('click', () => triggerLoad('burst'));
  }

  const sampleButton = document.getElementById('btn-sample-workflow');
  if (sampleButton) {
    sampleButton.addEventListener('click', submitSampleWorkflow);
  }

  const refreshButton = document.getElementById('btn-refresh-metrics');
  if (refreshButton) {
    refreshButton.addEventListener('click', refreshDashboard);
  }

  initCharts();
  if (document.getElementById('chart-latency')) {
    refreshDashboard();
    setInterval(refreshDashboard, 3000);
  }
});
