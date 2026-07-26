from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from target_discovery.config.harness_config import load_config, save_config
from target_discovery.config.settings import settings
from target_discovery.loops.event_driven_loop import run_target_discovery
from target_discovery.loops.hill_climbing_loop import (
    _load_analysis_history,
    load_traces,
    run_hill_climbing,
)
from target_discovery.loops.trigger_service import TriggerEvent

logger = logging.getLogger(__name__)

app = FastAPI(title="Target Discovery Agent UI", version="0.1.0")

_active_runs: dict[str, list[dict[str, Any]]] = {}
_active_websockets: dict[str, list[WebSocket]] = {}


def _stream_to_ws(run_id: str, data: dict[str, Any]) -> None:
    if run_id not in _active_websockets:
        return
    message = json.dumps(data)
    to_remove = []
    for ws in _active_websockets[run_id]:
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(ws.send_text(message))
        except Exception:
            to_remove.append(ws)
    for ws in to_remove:
        _active_websockets[run_id].remove(ws)


def _make_on_update(run_id: str):
    def on_update(data: dict[str, Any]) -> None:
        if run_id not in _active_runs:
            _active_runs[run_id] = []
        _active_runs[run_id].append(data)
        _stream_to_ws(run_id, data)
    return on_update


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse("""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Target Discovery Agent</title>
        <script src="https://unpkg.com/htmx.org@2.0.4"></script>
        <script src="https://cdn.tailwindcss.com"></script>
    </head>
    <body class="bg-gray-900 text-gray-100 min-h-screen">
        <div class="max-w-6xl mx-auto p-4">
            <!-- Header -->
            <div class="flex items-center justify-between mb-6">
                <div>
                    <h1 class="text-2xl font-bold text-emerald-400">Target Discovery Agent</h1>
                    <p class="text-gray-400 text-sm">Autonomous Pharmaceutical Target Discovery with Deep Agents</p>
                </div>
                <div class="flex gap-2">
                    <span class="px-2 py-1 bg-gray-700 rounded text-xs font-mono" id="config-version">Config: v--</span>
                    <span class="px-2 py-1 bg-gray-700 rounded text-xs" id="connection-status">Disconnected</span>
                </div>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
                <!-- Left: Control Panel -->
                <div class="lg:col-span-1 space-y-4">
                    <div class="bg-gray-800 rounded-lg p-4">
                        <h2 class="text-lg font-semibold mb-3">Controls</h2>
                        <div class="space-y-3">
                            <div>
                                <label class="block text-sm text-gray-400 mb-1">Disease</label>
                                <input id="disease-input" value="Pulmonary Fibrosis"
                                       class="w-full bg-gray-700 rounded px-3 py-2 text-sm border border-gray-600 focus:border-emerald-500 outline-none">
                            </div>
                            <div class="flex gap-2">
                                <button onclick="triggerDiscovery()"
                                        class="flex-1 bg-emerald-600 hover:bg-emerald-500 text-white py-2 rounded text-sm font-medium transition">
                                    Run Discovery
                                </button>
                                <button onclick="triggerHillClimb()"
                                        class="flex-1 bg-blue-600 hover:bg-blue-500 text-white py-2 rounded text-sm font-medium transition">
                                    Hill Climb
                                </button>
                            </div>
                            <button onclick="triggerBatch()"
                                    class="w-full bg-purple-600 hover:bg-purple-500 text-white py-2 rounded text-sm font-medium transition">
                                Batch: 3 Discovery Runs
                            </button>
                            <button onclick="startPolling()"
                                    class="w-full bg-gray-600 hover:bg-gray-500 text-white py-2 rounded text-sm font-medium transition">
                                Start Polling (6h)
                            </button>
                        </div>
                    </div>

                    <div class="bg-gray-800 rounded-lg p-4">
                        <h2 class="text-lg font-semibold mb-3">Hypotheses</h2>
                        <div id="hypothesis-list" class="space-y-2 text-sm max-h-64 overflow-y-auto">
                            <div class="text-gray-500 italic">Run a discovery to see hypotheses...</div>
                        </div>
                    </div>

                    <div class="bg-gray-800 rounded-lg p-4">
                        <h2 class="text-lg font-semibold mb-3">Learning History</h2>
                        <div id="learning-history" class="space-y-2 text-sm max-h-48 overflow-y-auto">
                            <div class="text-gray-500 italic">Run hill climb to see history...</div>
                        </div>
                    </div>
                </div>

                <!-- Right: Stream + Details -->
                <div class="lg:col-span-2 space-y-4">
                    <div class="bg-gray-800 rounded-lg p-4">
                        <h2 class="text-lg font-semibold mb-3">Agent Stream</h2>
                        <div id="stream" class="bg-gray-950 rounded p-3 h-96 overflow-y-auto font-mono text-xs space-y-1">
                            <div class="text-gray-500">Waiting for trigger...</div>
                        </div>
                    </div>
                    <div class="bg-gray-800 rounded-lg p-4">
                        <h2 class="text-lg font-semibold mb-3">Harness Config</h2>
                        <pre id="config-view" class="bg-gray-950 rounded p-3 text-xs overflow-x-auto max-h-48 overflow-y-auto"></pre>
                    </div>
                </div>
            </div>
        </div>

        <script>
            let currentRunId = null;
            let ws = null;

            function connectWS(runId) {
                if (ws) ws.close();
                currentRunId = runId;
                const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
                ws = new WebSocket(`${protocol}//${location.host}/ws/${runId}`);
                document.getElementById('connection-status').textContent = 'Connected';
                document.getElementById('connection-status').className = 'px-2 py-1 bg-emerald-700 rounded text-xs';

                ws.onmessage = function(event) {
                    const data = JSON.parse(event.data);
                    const stream = document.getElementById('stream');

                    if (data.type === 'status') {
                        stream.innerHTML += `<div class="text-blue-400">► ${data.message}</div>`;
                    } else if (data.type === 'agent_output') {
                        const preview = data.content.substring(0, 500);
                        stream.innerHTML += `<div class="text-gray-300">[Retry ${data.retry}] Agent output:</div>`;
                        stream.innerHTML += `<div class="text-gray-400 pl-4 whitespace-pre-wrap">${escapeHtml(preview)}</div>`;
                    } else if (data.type === 'retry') {
                        stream.innerHTML += `<div class="text-yellow-400">↻ Retry ${data.retry}: ${data.feedback}</div>`;
                    } else if (data.type === 'complete') {
                        const color = data.graded ? 'text-emerald-400' : 'text-red-400';
                        stream.innerHTML += `<div class="${color} font-bold">✓ Completed — Score: ${data.score}</div>`;
                    } else if (data.type === 'hill_climb_complete') {
                        stream.innerHTML += `<div class="text-purple-400 font-bold">
                            ↺ Hill Climb: v${data.old_version} → v${data.new_version}
                        </div>`;
                        if (data.changes && data.changes.changes) {
                            stream.innerHTML += `<div class="text-gray-400 pl-4">${JSON.stringify(data.changes.changes)}</div>`;
                        }
                        loadConfig();
                        loadLearningHistory();
                    }
                    stream.scrollTop = stream.scrollHeight;
                };

                ws.onclose = function() {
                    document.getElementById('connection-status').textContent = 'Disconnected';
                    document.getElementById('connection-status').className = 'px-2 py-1 bg-gray-700 rounded text-xs';
                };
            }

            function escapeHtml(text) {
                const div = document.createElement('div');
                div.textContent = text;
                return div.innerHTML;
            }

            async function loadConfig() {
                const resp = await fetch('/api/config');
                const config = await resp.json();
                document.getElementById('config-version').textContent = `Config: v${config.version || '?'}`;
                document.getElementById('config-view').textContent = JSON.stringify(config, null, 2);
            }

            async function loadLearningHistory() {
                const resp = await fetch('/api/learning');
                const history = await resp.json();
                const el = document.getElementById('learning-history');
                if (history.length === 0) {
                    el.innerHTML = '<div class="text-gray-500 italic">No learning history yet...</div>';
                    return;
                }
                el.innerHTML = history.slice(0, 10).map(h =>
                    `<div class="bg-gray-700 rounded p-2">
                        <div class="text-purple-400 text-xs">v${h.old_version} → v${h.new_version}</div>
                        <div class="text-gray-400 text-xs">${new Date(h.timestamp).toLocaleString()}</div>
                        <div class="text-gray-300 text-xs mt-1">${JSON.stringify(h.recommendations || {})}</div>
                    </div>`
                ).join('');
            }

            async function triggerDiscovery() {
                const disease = document.getElementById('disease-input').value;
                const resp = await fetch('/api/trigger', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({disease, trigger_type: 'manual'})
                });
                const data = await resp.json();
                connectWS(data.run_id);
            }

            async function triggerHillClimb() {
                const stream = document.getElementById('stream');
                stream.innerHTML += '<div class="text-purple-400">► Running hill climb analysis...</div>';
                const resp = await fetch('/api/hill-climb', {method: 'POST'});
                const data = await resp.json();
                if (data.run_id) connectWS(data.run_id);
                loadConfig();
                loadLearningHistory();
            }

            async function triggerBatch() {
                const disease = document.getElementById('disease-input').value;
                const stream = document.getElementById('stream');
                stream.innerHTML = `<div class="text-blue-400">► Starting batch: 3 runs for ${disease}</div>`;
                for (let i = 0; i < 3; i++) {
                    stream.innerHTML += `<div class="text-gray-500">--- Run ${i+1}/3 ---</div>`;
                    const resp = await fetch('/api/trigger', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({disease, trigger_type: 'batch'})
                    });
                    const data = await resp.json();
                    connectWS(data.run_id);
                    await new Promise(r => setTimeout(r, 2000));
                }
                stream.innerHTML += `<div class="text-emerald-400 font-bold">Batch complete — running hill climb...</div>`;
                await triggerHillClimb();
            }

            function startPolling() {
                fetch('/api/polling/start', {method: 'POST'});
                document.getElementById('stream').innerHTML +=
                    '<div class="text-gray-400">⏱ Polling started (6h interval)</div>';
            }

            loadConfig();
            loadLearningHistory();
        </script>
    </body>
    </html>
    """)


@app.post("/api/trigger")
async def api_trigger(data: dict[str, Any]) -> dict[str, Any]:
    disease = data.get("disease", settings.default_disease)
    run_id = f"run-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"

    event = TriggerEvent(
        event_id=f"api-{run_id}",
        disease=disease,
        trigger_type=data.get("trigger_type", "manual"),
        context=data.get("context", {}),
    )

    async def run():
        await run_target_discovery(
            disease=disease,
            trigger_event=event,
            on_update=_make_on_update(run_id),
        )

    import asyncio
    asyncio.create_task(run())

    return {"status": "started", "run_id": run_id, "disease": disease}


@app.post("/api/hill-climb")
async def api_hill_climb() -> dict[str, Any]:
    run_id = f"hc-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"

    async def run():
        await run_hill_climbing(force=True, on_update=_make_on_update(run_id))

    import asyncio
    asyncio.create_task(run())

    return {"status": "started", "run_id": run_id}


@app.post("/api/polling/start")
async def api_polling_start() -> dict[str, Any]:
    from target_discovery.loops.trigger_service import TriggerService
    ts = TriggerService()

    async def on_trigger(event: TriggerEvent):
        run_id = f"poll-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        await run_target_discovery(
            disease=event.disease,
            trigger_event=event,
            on_update=_make_on_update(run_id),
        )

    ts.on_trigger(on_trigger)
    import asyncio
    asyncio.create_task(ts.start_polling(settings.default_disease))
    return {"status": "polling_started", "interval_hours": settings.trigger_interval_hours}


@app.get("/api/traces")
async def api_traces(limit: int = 20) -> list[dict[str, Any]]:
    return load_traces(limit=limit)


@app.get("/api/config")
async def api_config() -> dict[str, Any]:
    config = load_config()
    return config.model_dump()


@app.post("/api/config")
async def api_config_update(data: dict[str, Any]) -> dict[str, Any]:
    config = load_config()
    for key, value in data.items():
        if hasattr(config, key):
            setattr(config, key, value)
    config.updated_at = datetime.utcnow().isoformat()
    save_config(config)
    return config.model_dump()


@app.get("/api/learning")
async def api_learning() -> list[dict[str, Any]]:
    return _load_analysis_history()


@app.get("/api/health")
async def api_health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws/{run_id}")
async def websocket_endpoint(ws: WebSocket, run_id: str):
    await ws.accept()
    if run_id not in _active_websockets:
        _active_websockets[run_id] = []
    _active_websockets[run_id].append(ws)

    if run_id in _active_runs:
        for msg in _active_runs[run_id]:
            await ws.send_text(json.dumps(msg))

    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        if run_id in _active_websockets:
            _active_websockets[run_id].remove(ws)
