import base64
import binascii
import http.server
import json
import urllib.parse
from pathlib import Path
from tempfile import NamedTemporaryFile
import cv2
import numpy as np
import pandas as pd

WORKSPACE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = WORKSPACE_DIR / "data"
METADATA_CSV = DATA_DIR / "metadata.csv"
SHADOW_MASKS_DIR = DATA_DIR / "shadow_masks"
SHADOW_MASKS_DIR.mkdir(parents=True, exist_ok=True)

PORT = 8501

HTML_PAGE = """<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Công cụ gán nhãn mặt đường</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; display: flex; height: 100vh; background: #18191a; color: #e4e6eb; }
        #sidebar { width: min(32%, 340px); min-width: 180px; background: #242526; border-right: 1px solid #3a3b3c; display: flex; flex-direction: column; }
        #sidebar-header { padding: 15px; border-bottom: 1px solid #3a3b3c; }
        #sidebar-header h2 { font-size: 16px; margin-bottom: 10px; color: #4e9af1; }
        #filter-box { display: flex; gap: 8px; margin-bottom: 8px; }
        #filter-box select, #search-box { width: 100%; padding: 6px 10px; background: #3a3b3c; border: 1px solid #4e4f50; color: #fff; border-radius: 4px; font-size: 13px; }
        #stats { font-size: 12px; color: #b0b3b8; margin-top: 5px; }
        #sample-list { flex: 1; overflow-y: auto; padding: 8px; }
        .sample-item { padding: 10px; margin-bottom: 6px; background: #18191a; border-radius: 6px; cursor: pointer; border: 1px solid transparent; font-size: 13px; }
        .sample-item:hover { background: #3a3b3c; }
        .sample-item.active { border-color: #2e89ff; background: #263951; }
        .sample-item .badge { display: inline-block; padding: 2px 6px; border-radius: 10px; font-size: 10px; font-weight: bold; margin-left: 6px; }
        .badge-has-shadow { background: #2e7d32; color: #fff; }
        .badge-no-shadow { background: #555; color: #ccc; }
        
        #workspace { min-width: 0; flex: 1; display: flex; flex-direction: column; }
        #topbar { min-height: 55px; flex-wrap: wrap; gap: 8px; padding-block: 8px; background: #242526; border-bottom: 1px solid #3a3b3c; display: flex; align-items: center; justify-content: space-between; padding: 0 20px; }
        #sample-title { font-size: 14px; font-weight: 600; color: #fff; }
        .btn-group { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
        button { min-height: 36px; padding: 7px 14px; border: none; border-radius: 5px; cursor: pointer; font-size: 13px; font-weight: 500; transition: 0.2s; }
        .btn-primary { background: #2e89ff; color: #fff; }
        .btn-primary:hover { background: #1a73e8; }
        .btn-danger { background: #d32f2f; color: #fff; }
        .btn-danger:hover { background: #b71c1c; }
        .btn-secondary { background: #3a3b3c; color: #e4e6eb; }
        .btn-secondary:hover { background: #4e4f50; }
        .btn-tool.active { background: #00897b; color: #fff; }

        #canvas-area { flex: 1; position: relative; background: #0f0f10; overflow: auto; display: flex; align-items: center; justify-content: center; }
        #canvas-container { position: relative; width: min(100%, 1024px); aspect-ratio: 1024 / 640; box-shadow: 0 4px 20px rgba(0,0,0,0.8); background: #000; }
        canvas { position: absolute; top: 0; left: 0; width: 100%; height: 100%; }
        #imgCanvas { z-index: 1; }
        #maskCanvas { z-index: 2; opacity: 0.65; pointer-events: none; }
        #drawCanvas { z-index: 3; cursor: crosshair; }

        #toolbar-bottom { min-height: 45px; flex-wrap: wrap; background: #242526; border-top: 1px solid #3a3b3c; display: flex; align-items: center; padding: 0 20px; gap: 20px; font-size: 13px; color: #b0b3b8; }
        .chk-label { display: flex; align-items: center; gap: 6px; cursor: pointer; color: #e4e6eb; }
        .chk-label input { cursor: pointer; }
        .sample-item { display: block; width: 100%; text-align: left; color: inherit; }
        #save-status { padding: 4px 20px; min-height: 26px; color: #b0b3b8; overflow-wrap: anywhere; }
        #save-status[data-error="true"] { color: #ffb4ab; }
        @media (max-width: 600px) {
            body { flex-direction: column; min-height: 100vh; height: auto; }
            #sidebar { width: 100%; }
            #sample-list { max-height: 25vh; }
        }
    </style>
</head>
<body>
    <div id="sidebar">
        <div id="sidebar-header">
            <h2 id="list-title">Danh sách ảnh cần gán nhãn</h2>
            <div id="filter-box">
                <select id="filter-status" aria-label="Trạng thái nhãn bóng" onchange="renderSampleList()">
                    <option value="all">Tất cả ảnh</option>
                    <option value="has_shadow">Đã có bóng</option>
                    <option value="no_shadow">Chưa vẽ bóng (Trống)</option>
                </select>
                <select id="filter-source" aria-label="Tập ảnh" onchange="changeSource()">
                    <option value="all">Mọi nguồn</option>
                    <option value="dnit">DNIT (raw)</option>
                    <option value="extra" selected>Ảnh bổ sung (IRD và HRP4K)</option>
                </select>
            </div>
            <input type="text" id="search-box" aria-label="Tìm mã mẫu" placeholder="Tìm kiếm sample ID..." oninput="renderSampleList()">
            <div id="stats" role="status">Đang tải danh sách...</div>
        </div>
        <div id="sample-list"></div>
    </div>

    <div id="workspace">
        <div id="topbar">
            <div id="sample-title">Chọn một ảnh để bắt đầu gán nhãn</div>
            <div class="btn-group">
                <button class="btn-secondary" onclick="prevSample()">← Ảnh trước</button>
                <button class="btn-secondary" onclick="nextSample()">Ảnh sau →</button>
                <div style="width: 15px;"></div>
                <button id="btn-brush" class="btn-tool active" onclick="setMode('brush')">Cọ vẽ (Brush)</button>
                <button id="btn-eraser" class="btn-tool" onclick="setMode('eraser')">Tẩy (Eraser)</button>
                <button id="btn-polygon" class="btn-tool" onclick="setMode('polygon')">Đa giác (Polygon)</button>
                <select id="layer-select" aria-label="Lớp cần gán nhãn" onchange="setLayer(this.value)" title="Lớp đang vẽ (L để đổi)" style="padding: 6px; background: #3a3b3c; color: #fff; border: 1px solid #4e4f50; border-radius: 4px;">
                    <option value="shadow">Lớp: BÓNG (SHADOW)</option>
                    <option value="lane">Lớp: MẶT ĐƯỜNG (LANE)</option>
                    <option value="pothole">Lớp: Ổ GÀ (POTHOLE)</option>
                </select>
                <button class="btn-danger" onclick="clearCurrentMask()">Xóa hết lớp</button>
                <div style="width: 15px;"></div>
                <button id="save-mask" class="btn-primary" onclick="saveMask()" disabled>LƯU MẶT NẠ (Ctrl+S)</button>
            </div>
        </div>

        <div id="save-status" role="status"></div>
        <div id="canvas-area">
            <div id="canvas-container">
                <canvas id="imgCanvas" width="1024" height="640"></canvas>
                <canvas id="maskCanvas" width="1024" height="640"></canvas>
                <canvas id="drawCanvas" width="1024" height="640"></canvas>
            </div>
        </div>

        <div id="toolbar-bottom">
            <span>Cỡ nét: <input type="range" id="brush-size" min="5" max="80" value="25" style="vertical-align: middle;"> <span id="brush-size-val">25px</span></span>
            <label class="chk-label"><input type="checkbox" id="chk-lane" checked onchange="redrawLayers()"> Hiện viền Làn đường (LANE - Vàng)</label>
            <label class="chk-label"><input type="checkbox" id="chk-pothole" checked onchange="redrawLayers()"> Hiện Ổ gà (POTHOLE - Xanh lá)</label>
            <span style="margin-left: auto; color: #888;">Phím tắt: [Ctrl+S: Lưu] | [P: Polygon] | [B: Brush] | [E: Tẩy] | [Z: Xóa điểm poly] | [L: Đổi lớp]</span>
        </div>
    </div>

    <script>
        let samples = [];
        let currentIndex = -1;
        let mode = 'brush'; // 'brush', 'eraser', 'polygon'
        let isDrawing = false;
        let polyPoints = [];
        
        const imgCanvas = document.getElementById('imgCanvas');
        const imgCtx = imgCanvas.getContext('2d');
        const maskCanvas = document.getElementById('maskCanvas');
        const maskCtx = maskCanvas.getContext('2d');
        const drawCanvas = document.getElementById('drawCanvas');
        const drawCtx = drawCanvas.getContext('2d');

        const layerNames = {shadow: 'Bóng đổ', lane: 'Mặt đường', pothole: 'Ổ gà'};
        const layerColors = {shadow: [255, 70, 35], lane: [255, 230, 0], pothole: [0, 230, 118]};
        const layers = Object.keys(layerNames);
        const edits = Object.fromEntries(layers.map(name => [name, document.createElement('canvas')]));
        const preview = document.createElement('canvas');
        preview.width = 1024;
        preview.height = 640;
        const previewCtx = preview.getContext('2d', {willReadFrequently: true});
        previewCtx.imageSmoothingEnabled = false;
        const dirty = new Set();
        let layer = 'shadow';
        let currentRawImg = null;
        let visibleIndices = [];
        let loadToken = 0;
        let ready = false;
        let saving = false;

        function editCtx() { return edits[layer].getContext('2d'); }

        function setStatus(message, error = false) {
            const status = document.getElementById('save-status');
            status.textContent = message;
            status.dataset.error = error;
        }

        function setLayer(newLayer) {
            layer = newLayer;
            document.getElementById('layer-select').value = layer;
            polyPoints = [];
            isDrawing = false;
            drawCtx.clearRect(0, 0, 1024, 640);
            redrawLayers();
        }

        document.getElementById('brush-size').oninput = function() {
            document.getElementById('brush-size-val').innerText = this.value + 'px';
        };

        function setMode(newMode) {
            mode = newMode;
            document.querySelectorAll('.btn-tool').forEach(b => b.classList.remove('active'));
            if (mode === 'brush') document.getElementById('btn-brush').classList.add('active');
            if (mode === 'eraser') document.getElementById('btn-eraser').classList.add('active');
            if (mode === 'polygon') document.getElementById('btn-polygon').classList.add('active');
            polyPoints = [];
            drawCtx.clearRect(0, 0, 1024, 640);
        }

        fetch('/api/samples')
            .then(res => {
                if (!res.ok) throw new Error('Không đọc được metadata.csv.');
                return res.json();
            })
            .then(data => {
                samples = data;
                renderSampleList();
                if (visibleIndices.length) loadSample(visibleIndices[0]);
                else setStatus('Chưa có ảnh. Chạy bước tạo metadata rồi tải lại trang.');
            })
            .catch(error => setStatus(error.message, true));

        function renderSampleList() {
            const filter = document.getElementById('filter-status').value;
            const source = document.getElementById('filter-source').value;
            const search = document.getElementById('search-box').value.trim().toLowerCase();
            const listEl = document.getElementById('sample-list');
            const fragment = document.createDocumentFragment();
            visibleIndices = [];

            samples.forEach((sample, index) => {
                if (source === 'extra' && !sample.is_extra || source === 'dnit' && sample.is_extra) return;
                if (filter === 'has_shadow' && !sample.has_shadow_file || filter === 'no_shadow' && sample.has_shadow_file) return;
                if (!sample.sample_id.toLowerCase().includes(search)) return;

                visibleIndices.push(index);
                const item = document.createElement('button');
                item.type = 'button';
                item.className = 'sample-item' + (index === currentIndex ? ' active' : '');
                item.setAttribute('aria-current', index === currentIndex ? 'true' : 'false');
                item.textContent = sample.sample_id;
                const info = document.createElement('div');
                info.textContent = `${sample.split} · Tuyến ${sample.route} · Ổ gà ${sample.pothole_count}`;
                const badge = document.createElement('span');
                badge.className = 'badge ' + (sample.has_shadow_file ? 'badge-has-shadow' : 'badge-no-shadow');
                badge.textContent = sample.has_shadow_file ? 'Có vùng bóng' : 'Bóng trống';
                info.appendChild(badge);
                item.appendChild(info);
                item.onclick = () => loadSample(index);
                fragment.appendChild(item);
            });
            listEl.replaceChildren(fragment);
            document.getElementById('stats').textContent = `Hiển thị ${visibleIndices.length}/${samples.length} ảnh`;
        }

        function changeSource() {
            renderSampleList();
            if (visibleIndices.length && !visibleIndices.includes(currentIndex)) loadSample(visibleIndices[0]);
        }

        async function fetchImage(sampleId, type) {
            const url = `/api/image?type=${type}&id=${encodeURIComponent(sampleId)}`;
            const response = await fetch(url, {cache: 'no-store'});
            if (response.status === 404 && type !== 'raw') return null;
            if (!response.ok) throw new Error(`Không tải được ${type}.`);
            return createImageBitmap(await response.blob());
        }

        async function loadSample(index) {
            if (index < 0 || index >= samples.length || saving || (index === currentIndex && ready)) return;
            if (dirty.size && !confirm('Ảnh này có mask chưa lưu. Chuyển ảnh và bỏ các chỉnh sửa đó?')) return;
            const token = ++loadToken;
            currentIndex = index;
            dirty.clear();
            ready = false;
            isDrawing = false;
            polyPoints = [];
            currentRawImg?.close();
            currentRawImg = null;
            imgCtx.clearRect(0, 0, 1024, 640);
            maskCtx.clearRect(0, 0, 1024, 640);
            drawCtx.clearRect(0, 0, 1024, 640);
            document.getElementById('save-mask').disabled = true;
            const sample = samples[index];
            document.getElementById('sample-title').textContent = sample.sample_id;
            setStatus('Đang tải ảnh và mask…');
            renderSampleList();

            const images = await Promise.allSettled(['raw', ...layers].map(type => fetchImage(sample.sample_id, type)));
            const bitmaps = images.map(result => result.status === 'fulfilled' ? result.value : null);
            const failed = images.find(result => result.status === 'rejected');
            if (token !== loadToken || failed) {
                bitmaps.forEach(image => image?.close());
                if (token === loadToken) setStatus(failed.reason.message, true);
                return;
            }
            const [raw, ...masks] = bitmaps;
            currentRawImg = raw;
            document.getElementById('canvas-container').style.aspectRatio = `${raw.width} / ${raw.height}`;
            layers.forEach((name, index) => {
                const canvas = edits[name];
                canvas.width = raw.width;
                canvas.height = raw.height;
                const ctx = canvas.getContext('2d');
                ctx.imageSmoothingEnabled = false;
                ctx.fillStyle = '#000';
                ctx.fillRect(0, 0, canvas.width, canvas.height);
                const mask = masks[index];
                if (mask) {
                    ctx.drawImage(mask, 0, 0, canvas.width, canvas.height);
                    mask.close();
                }
                ctx.setTransform(canvas.width / 1024, 0, 0, canvas.height / 640, 0, 0);
            });
            ready = true;
            document.getElementById('save-mask').disabled = false;
            setStatus('Chọn lớp, chỉnh mask rồi lưu bằng Ctrl+S.');
            redrawLayers();
        }

        function previewPixels(canvas) {
            previewCtx.drawImage(canvas, 0, 0, 1024, 640);
            return previewCtx.getImageData(0, 0, 1024, 640).data;
        }

        function redrawLayers() {
            if (!ready) return;
            imgCtx.drawImage(currentRawImg, 0, 0, 1024, 640);
            if (layer !== 'lane' && document.getElementById('chk-lane').checked) {
                drawContours(edits.lane, '#ffff00', 1);
            }
            if (layer !== 'pothole' && document.getElementById('chk-pothole').checked) {
                drawContours(edits.pothole, '#00e676', 2);
            }
            const pixels = previewPixels(edits[layer]);
            const overlay = maskCtx.createImageData(1024, 640);
            const [r, g, b] = layerColors[layer];
            for (let i = 0; i < pixels.length; i += 4) {
                if (pixels[i] <= 128) continue;
                overlay.data[i] = r;
                overlay.data[i + 1] = g;
                overlay.data[i + 2] = b;
                overlay.data[i + 3] = 140;
            }
            maskCtx.putImageData(overlay, 0, 0);
        }

        function drawContours(maskImg, color, lineWidth) {
            const imgData = previewPixels(maskImg);
            imgCtx.strokeStyle = color;
            imgCtx.lineWidth = lineWidth;

            // Tô viền đơn giản
            for (let y = 1; y < 639; y += 2) {
                for (let x = 1; x < 1023; x += 2) {
                    let idx = (y * 1024 + x) * 4;
                    if (imgData[idx] > 128) {
                        let isEdge = imgData[idx - 4] < 128 || imgData[idx + 4] < 128 ||
                                     imgData[((y - 1) * 1024 + x) * 4] < 128 || imgData[((y + 1) * 1024 + x) * 4] < 128;
                        if (isEdge) {
                            imgCtx.fillStyle = color;
                            imgCtx.fillRect(x, y, 2, 2);
                        }
                    }
                }
            }
        }

        // Tương tác vẽ trên Canvas
        function getCanvasPos(e) {
            const rect = drawCanvas.getBoundingClientRect();
            return {
                x: Math.round((e.clientX - rect.left) * (1024 / rect.width)),
                y: Math.round((e.clientY - rect.top) * (640 / rect.height))
            };
        }

        drawCanvas.onmousedown = (e) => {
            if (!ready || saving || (e.button !== 0 && mode !== 'polygon')) return;
            const pos = getCanvasPos(e);
            if (mode === 'brush' || mode === 'eraser') {
                isDrawing = true;
                drawBrush(pos.x, pos.y);
            } else if (mode === 'polygon') {
                if (e.button === 2) {
                    // Chuột phải: Hoàn thành polygon
                    finishPolygon();
                } else {
                    polyPoints.push(pos);
                    renderPolygon();
                }
            }
        };

        drawCanvas.oncontextmenu = (e) => {
            e.preventDefault();
            if (mode === 'polygon' && polyPoints.length >= 3) {
                finishPolygon();
            }
        };

        drawCanvas.onmousemove = (e) => {
            const pos = getCanvasPos(e);
            if (isDrawing && (mode === 'brush' || mode === 'eraser')) {
                drawBrush(pos.x, pos.y);
            } else if (mode === 'polygon' && polyPoints.length > 0) {
                renderPolygon(pos);
            }
        };

        window.onmouseup = () => {
            if (isDrawing) {
                isDrawing = false;
                redrawLayers();
            }
        };

        function drawBrush(x, y) {
            dirty.add(layer);
            const size = parseInt(document.getElementById('brush-size').value);
            const ctx = editCtx();
            ctx.fillStyle = (mode === 'eraser') ? '#000' : '#fff';
            ctx.beginPath();
            ctx.arc(x, y, size / 2, 0, Math.PI * 2);
            ctx.fill();
            redrawLayers();
        }

        function renderPolygon(currPos = null) {
            drawCtx.clearRect(0, 0, 1024, 640);
            if (polyPoints.length === 0) return;

            drawCtx.strokeStyle = '#00e5ff';
            drawCtx.fillStyle = 'rgba(0, 229, 255, 0.25)';
            drawCtx.lineWidth = 2;

            drawCtx.beginPath();
            drawCtx.moveTo(polyPoints[0].x, polyPoints[0].y);
            for (let i = 1; i < polyPoints.length; i++) {
                drawCtx.lineTo(polyPoints[i].x, polyPoints[i].y);
            }
            if (currPos) {
                drawCtx.lineTo(currPos.x, currPos.y);
            }
            drawCtx.stroke();

            // Vẽ điểm mút
            polyPoints.forEach((p, idx) => {
                drawCtx.fillStyle = idx === 0 ? '#ffeb3b' : '#00e5ff';
                drawCtx.beginPath();
                drawCtx.arc(p.x, p.y, 4, 0, Math.PI * 2);
                drawCtx.fill();
            });
        }

        function finishPolygon() {
            if (!ready || saving || polyPoints.length < 3) return;
            dirty.add(layer);
            const ctx = editCtx();
            ctx.save();
            ctx.globalCompositeOperation = 'source-over';
            ctx.fillStyle = '#fff';
            ctx.beginPath();
            ctx.moveTo(polyPoints[0].x, polyPoints[0].y);
            for (let i = 1; i < polyPoints.length; i++) {
                ctx.lineTo(polyPoints[i].x, polyPoints[i].y);
            }
            ctx.closePath();
            ctx.fill();
            ctx.restore();

            polyPoints = [];
            drawCtx.clearRect(0, 0, 1024, 640);
            redrawLayers();
        }

        function clearCurrentMask() {
            if (!ready || saving || !confirm(`Xóa vùng đã vẽ của lớp ${layerNames[layer]} trên ảnh này?`)) return;
            const ctx = editCtx();
            ctx.fillStyle = '#000';
            ctx.fillRect(0, 0, 1024, 640);
            dirty.add(layer);
            polyPoints = [];
            drawCtx.clearRect(0, 0, 1024, 640);
            redrawLayers();
        }

        function prevSample() {
            const position = visibleIndices.indexOf(currentIndex);
            if (position > 0) loadSample(visibleIndices[position - 1]);
        }

        function nextSample() {
            const next = visibleIndices.indexOf(currentIndex) + 1;
            if (next < visibleIndices.length) loadSample(visibleIndices[next]);
        }

        async function saveMask() {
            if (!ready || saving) return;
            const sample = samples[currentIndex];
            const saveLayer = layer;
            const button = document.getElementById('save-mask');
            saving = true;
            isDrawing = false;
            button.disabled = true;
            setStatus(`Đang lưu ${layerNames[saveLayer]}…`);
            try {
                const response = await fetch('/api/save_mask', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        sample_id: sample.sample_id,
                        layer: saveLayer,
                        mask_base64: edits[saveLayer].toDataURL('image/png')
                    })
                });
                const data = await response.json();
                if (!response.ok) throw new Error(data.message);
                if (saveLayer === 'shadow') sample.has_shadow_file = data.has_shadow;
                if (saveLayer === 'pothole') sample.pothole_count = data.pothole_count;
                dirty.delete(saveLayer);
                renderSampleList();
                setStatus(`Đã lưu ${layerNames[saveLayer]} vào ${data.path}`);
            } catch (error) {
                setStatus(`Lưu thất bại. ${error.message}`, true);
            } finally {
                saving = false;
                button.disabled = false;
            }
        }

        window.addEventListener('beforeunload', event => {
            if (dirty.size) {
                event.preventDefault();
                event.returnValue = '';
            }
        });

        // Phím tắt
        window.onkeydown = (e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 's') {
                e.preventDefault();
                saveMask();
            } else if (e.target.matches?.('input, select, textarea')) {
                return;
            } else if (e.key === 'b' || e.key === 'B') {
                setMode('brush');
            } else if (e.key === 'e' || e.key === 'E') {
                setMode('eraser');
            } else if (e.key === 'p' || e.key === 'P') {
                setMode('polygon');
            } else if (e.key === 'z' || e.key === 'Z') {
                if (mode === 'polygon' && polyPoints.length > 0) {
                    polyPoints.pop();
                    renderPolygon();
                }
            } else if (e.key === 'l' || e.key === 'L') {
                setLayer(layers[(layers.indexOf(layer) + 1) % layers.length]);
            } else if (e.key === 'ArrowLeft') {
                prevSample();
            } else if (e.key === 'ArrowRight') {
                nextSample();
            }
        };
    </script>
</body>
</html>
"""

MASK_LAYERS = ("lane", "pothole", "shadow")


def metadata_path(row, field):
    value = row.get(field)
    if pd.isna(value) or not value:
        return None
    path = (WORKSPACE_DIR / value).resolve()
    if not path.is_relative_to(DATA_DIR):
        raise ValueError("Đường dẫn ảnh hoặc mask nằm ngoài thư mục data.")
    return path


def mask_path(row, layer):
    sid = row["sample_id"]
    registered = metadata_path(row, f"{layer}_rel_path")
    raw = metadata_path(row, "raw_rel_path")
    filename = f"{sid}_{layer.upper()}.png"
    if layer in ("lane", "pothole"):
        return registered or raw.with_name(filename)

    shared = SHADOW_MASKS_DIR / filename
    if shared.is_file():
        return shared
    if registered and registered.is_file():
        return registered
    legacy = raw.with_name(filename)
    return legacy if legacy.is_file() else shared


def save_binary_mask(path, binary_mask):
    success, encoded = cv2.imencode(".png", binary_mask)
    if not success:
        raise OSError("Không thể mã hóa mask PNG.")
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(encoded.tobytes())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


class AnnotatorHandler(http.server.BaseHTTPRequestHandler):
    def send_body(self, status, content_type, data):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status, data):
        self.send_body(status, "application/json; charset=utf-8", json.dumps(data).encode("utf-8"))

    def sample(self, sample_id):
        df = pd.read_csv(METADATA_CSV)
        match = df[df["sample_id"] == sample_id]
        return match.iloc[0] if not match.empty else None

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path in ("/", "/index.html"):
            self.send_body(200, "text/html; charset=utf-8", HTML_PAGE.encode("utf-8"))
            return

        try:
            if url.path == "/api/samples":
                samples = []
                for row in pd.read_csv(METADATA_CSV).to_dict("records"):
                    raw = metadata_path(row, "raw_rel_path")
                    if raw is None or not raw.is_file():
                        continue
                    shadow = mask_path(row, "shadow")
                    mask = cv2.imread(str(shadow), cv2.IMREAD_GRAYSCALE) if shadow.is_file() else None
                    samples.append({
                        "sample_id": row["sample_id"],
                        "route": str(row["route"]),
                        "split": str(row["split"]),
                        "pothole_count": int(row["pothole_count"]) if pd.notna(row["pothole_count"]) else 0,
                        "has_shadow_file": bool(mask is not None and mask.any()),
                        "is_extra": raw.is_relative_to(DATA_DIR / "additional_shadow_samples"),
                    })
                self.send_json(200, samples)
                return

            if url.path == "/api/image":
                query = urllib.parse.parse_qs(url.query)
                layer = query.get("type", ["raw"])[0]
                row = self.sample(query.get("id", [""])[0])
                if row is None:
                    self.send_error(404, "Sample not found")
                    return
                if layer == "raw":
                    path = metadata_path(row, "raw_rel_path")
                elif layer in MASK_LAYERS:
                    path = mask_path(row, layer)
                else:
                    self.send_error(400, "Invalid image type")
                    return
                if path is None or not path.is_file():
                    self.send_error(404, "Image not found")
                    return
                mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
                self.send_body(200, mime, path.read_bytes())
                return
        except (OSError, ValueError) as error:
            self.send_json(500, {"status": "error", "message": str(error)})
            return

        self.send_error(404)

    def do_POST(self):
        if self.path != "/api/save_mask":
            self.send_error(404)
            return

        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            layer = data["layer"]
            if layer not in MASK_LAYERS:
                raise ValueError("Lớp mask không hợp lệ.")
            row = self.sample(data["sample_id"])
            if row is None:
                raise ValueError("Không tìm thấy mẫu.")
            raw = metadata_path(row, "raw_rel_path")
            if raw is None or not raw.is_file():
                raise ValueError("Không tìm thấy ảnh gốc.")
            raw_image = cv2.imread(str(raw))
            if raw_image is None:
                raise ValueError("Không đọc được ảnh gốc.")

            prefix, encoded = data["mask_base64"].split(",", 1)
            if prefix != "data:image/png;base64":
                raise ValueError("Mask phải là ảnh PNG.")
            payload = base64.b64decode(encoded, validate=True)
            gray = cv2.imdecode(np.frombuffer(payload, np.uint8), cv2.IMREAD_GRAYSCALE)
            if gray is None:
                raise ValueError("Không đọc được mask.")
            binary = (gray > 127).astype(np.uint8) * 255
            height, width = raw_image.shape[:2]
            if binary.shape != (height, width):
                binary = cv2.resize(binary, (width, height), interpolation=cv2.INTER_NEAREST)
            path = mask_path(row, layer)
            save_binary_mask(path, binary)
        except (KeyError, ValueError, TypeError, binascii.Error, OSError, cv2.error) as error:
            self.send_json(400, {"status": "error", "message": str(error)})
            return

        result = {"status": "ok", "path": path.relative_to(WORKSPACE_DIR).as_posix()}
        if layer == "shadow":
            result["has_shadow"] = bool(binary.any())
        elif layer == "pothole":
            result["pothole_count"] = cv2.connectedComponents((binary > 0).astype(np.uint8), connectivity=8)[0] - 1
        self.send_json(200, result)


def run():
    with http.server.ThreadingHTTPServer(("127.0.0.1", PORT), AnnotatorHandler) as httpd:
        print(f"[*] Công cụ gán nhãn đang chạy tại http://localhost:{PORT}")
        print("[*] Nhấn Ctrl+C để dừng server.")
        httpd.serve_forever()

if __name__ == "__main__":
    run()
