import base64
import binascii
import http.server
import json
import urllib.parse
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
import cv2
import numpy as np
import pandas as pd

WORKSPACE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = WORKSPACE_DIR / "data"
METADATA_CSV = DATA_DIR / "metadata.csv"
BOXES_JSON = DATA_DIR / "boxes.json"
BOXES_LOCK = Lock()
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
        button:disabled { opacity: 0.5; cursor: default; }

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
        #box-tools { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 8px 20px; background: #242526; }
        #box-tools[hidden] { display: none; }
        #box-tools input { width: 76px; }
        #box-tools input, #box-tools select { min-height: 36px; padding: 5px; border: 1px solid #747678; border-radius: 4px; background: #18191a; color: #fff; }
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
                    <option value="boxes">Lớp: BOUNDING BOX</option>
                </select>
                <button id="clear-layer" class="btn-danger" onclick="clearCurrentMask()">Xóa hết lớp</button>
                <div style="width: 15px;"></div>
                <button id="save-mask" class="btn-primary" onclick="saveMask()" disabled>LƯU MẶT NẠ (Ctrl+S)</button>
            </div>
        </div>

        <div id="box-tools" hidden>
            <span>Kéo để vẽ. Chọn khung để sửa.</span>
            <select id="box-select" aria-label="Chọn bounding box" onchange="selectBox(this.value)"></select>
            <label>X <input id="box-x" type="number" min="0" step="1"></label>
            <label>Y <input id="box-y" type="number" min="0" step="1"></label>
            <label>Rộng <input id="box-w" type="number" min="1" step="1"></label>
            <label>Cao <input id="box-h" type="number" min="1" step="1"></label>
            <button id="apply-box" class="btn-secondary" onclick="applyBox()">Áp dụng</button>
            <button id="redraw-box" class="btn-secondary" onclick="redrawSelectedBox()">Vẽ lại khung</button>
            <button id="delete-box" class="btn-danger" onclick="deleteBox()">Xóa khung</button>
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
            <span id="brush-control">Cỡ nét: <input type="range" id="brush-size" min="5" max="80" value="25" style="vertical-align: middle;"> <span id="brush-size-val">25px</span></span>
            <label class="chk-label"><input type="checkbox" id="chk-lane" checked onchange="redrawLayers()"> Hiện viền Làn đường (LANE - Vàng)</label>
            <label class="chk-label"><input type="checkbox" id="chk-pothole" checked onchange="redrawLayers()"> Hiện Ổ gà (POTHOLE - Xanh lá)</label>
            <span id="mask-shortcuts" style="margin-left: auto; color: #888;">Phím tắt: [Ctrl+S: Lưu] | [P: Polygon] | [B: Brush] | [E: Tẩy] | [Z: Xóa điểm poly] | [L: Đổi lớp]</span>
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

        const layerNames = {shadow: 'Bóng đổ', lane: 'Mặt đường', pothole: 'Ổ gà', boxes: 'Bounding box'};
        const layerColors = {shadow: [255, 70, 35], lane: [255, 230, 0], pothole: [0, 230, 118]};
        const layers = Object.keys(layerNames);
        const maskLayers = Object.keys(layerColors);
        const edits = Object.fromEntries(maskLayers.map(name => [name, document.createElement('canvas')]));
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
        let boxes = [];
        let selectedBox = -1;
        let boxStart = null;
        let boxRedraw = false;
        let boxesError = null;
        const boxInputs = ['x', 'y', 'w', 'h'].map(key => document.getElementById(`box-${key}`));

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
            boxStart = null;
            boxRedraw = false;
            drawCtx.clearRect(0, 0, 1024, 640);
            updateLayerControls();
            redrawLayers();
            if (ready && layer === 'boxes') setStatus(boxesError || 'Chỉnh khung rồi lưu bằng Ctrl+S.', Boolean(boxesError));
        }

        function updateLayerControls() {
            const boxMode = layer === 'boxes';
            document.getElementById('box-tools').hidden = !boxMode;
            drawCanvas.style.touchAction = boxMode ? 'none' : '';
            document.querySelectorAll('.btn-tool').forEach(button => button.hidden = boxMode);
            document.getElementById('brush-control').hidden = boxMode;
            document.getElementById('mask-shortcuts').hidden = boxMode;
            document.getElementById('clear-layer').textContent = boxMode ? 'Xóa mọi khung' : 'Xóa hết lớp';
            document.getElementById('clear-layer').disabled = !ready || saving || (boxMode && Boolean(boxesError));
            const button = document.getElementById('save-mask');
            button.textContent = boxMode ? 'LƯU KHUNG (Ctrl+S)' : 'LƯU MẶT NẠ (Ctrl+S)';
            button.disabled = !ready || saving || (boxMode && Boolean(boxesError));
            updateBoxControls();
        }

        document.getElementById('brush-size').oninput = function() {
            document.getElementById('brush-size-val').innerText = this.value + 'px';
        };

        function setMode(newMode) {
            if (layer === 'boxes') return;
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
            if (dirty.size && !confirm('Ảnh này có nhãn chưa lưu. Chuyển ảnh và bỏ các chỉnh sửa đó?')) return;
            const token = ++loadToken;
            currentIndex = index;
            dirty.clear();
            ready = false;
            isDrawing = false;
            polyPoints = [];
            boxes = [];
            selectedBox = -1;
            boxStart = null;
            boxRedraw = false;
            boxesError = null;
            currentRawImg?.close();
            currentRawImg = null;
            imgCtx.clearRect(0, 0, 1024, 640);
            maskCtx.clearRect(0, 0, 1024, 640);
            drawCtx.clearRect(0, 0, 1024, 640);
            updateLayerControls();
            const sample = samples[index];
            document.getElementById('sample-title').textContent = sample.sample_id;
            setStatus('Đang tải ảnh và nhãn…');
            renderSampleList();

            const images = await Promise.allSettled([
                ...['raw', ...maskLayers].map(type => fetchImage(sample.sample_id, type)),
                fetch(`/api/boxes?id=${encodeURIComponent(sample.sample_id)}`, {cache: 'no-store'}).then(async response => {
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.message || 'Không tải được bounding box.');
                    return data.boxes_xywh;
                })
            ]);
            const boxResult = images.pop();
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
            maskLayers.forEach((name, index) => {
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
            if (boxResult.status === 'fulfilled') boxes = boxResult.value;
            else boxesError = `Không tải được bounding box. ${boxResult.reason.message}`;
            ready = true;
            setStatus('Chọn lớp, chỉnh nhãn rồi lưu bằng Ctrl+S.');
            setLayer(layer);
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
            if (layer === 'boxes') {
                maskCtx.clearRect(0, 0, 1024, 640);
                renderBoxes();
                return;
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

        function updateBoxControls() {
            const enabled = ready && !saving && !boxesError;
            const select = document.getElementById('box-select');
            select.replaceChildren(new Option('Khung mới', '-1'), ...boxes.map((_, index) => new Option(`Khung ${index + 1}`, index)));
            select.value = selectedBox;
            select.disabled = !enabled;
            boxInputs.forEach((input, index) => {
                input.disabled = !enabled;
                input.value = boxes[selectedBox]?.[index] ?? '';
            });
            const apply = document.getElementById('apply-box');
            apply.disabled = !enabled;
            apply.textContent = selectedBox < 0 ? 'Thêm từ tọa độ' : 'Áp dụng';
            document.getElementById('redraw-box').disabled = !enabled || selectedBox < 0;
            document.getElementById('delete-box').disabled = !enabled || selectedBox < 0;
        }

        function selectBox(index) {
            selectedBox = Number(index);
            boxRedraw = false;
            updateBoxControls();
            renderBoxes();
        }

        function redrawSelectedBox() {
            if (!ready || saving || boxesError || selectedBox < 0) return;
            boxRedraw = true;
            setStatus(`Kéo trên ảnh để vẽ lại khung ${selectedBox + 1}.`);
        }

        function applyBox() {
            if (!ready || saving || boxesError) return;
            const rect = boxInputs.map(input => input.valueAsNumber);
            const [x, y, w, h] = rect;
            if (!rect.every(Number.isInteger) || x < 0 || y < 0 || w < 1 || h < 1 ||
                x + w > currentRawImg.width || y + h > currentRawImg.height) {
                setStatus(`Nhập bốn số nguyên để khung nằm trong ảnh ${currentRawImg.width} × ${currentRawImg.height} px.`, true);
                return;
            }
            if (selectedBox < 0) selectedBox = boxes.length;
            boxes[selectedBox] = rect;
            markBoxesEdited();
        }

        function deleteBox() {
            if (!ready || saving || boxesError || selectedBox < 0) return;
            boxes.splice(selectedBox, 1);
            selectedBox = -1;
            markBoxesEdited();
        }

        function markBoxesEdited() {
            boxRedraw = false;
            dirty.add('boxes');
            updateBoxControls();
            renderBoxes();
            setStatus(`${boxes.length} khung · Có thay đổi chưa lưu.`);
        }

        function renderBoxes(draft = null) {
            if (!ready || layer !== 'boxes') return;
            drawCtx.clearRect(0, 0, 1024, 640);
            const scaleX = 1024 / currentRawImg.width;
            const scaleY = 640 / currentRawImg.height;
            function stroke([x, y, w, h], highlighted) {
                drawCtx.lineWidth = highlighted ? 3 : 2;
                drawCtx.strokeStyle = highlighted ? '#61e9ff' : '#ffdc48';
                drawCtx.strokeRect(x * scaleX, y * scaleY, w * scaleX, h * scaleY);
            }
            boxes.forEach((box, index) => stroke(box, index === selectedBox));
            if (draft) stroke(draft, true);
        }

        function boxPoint(event) {
            const canvas = drawCanvas.getBoundingClientRect();
            const x = Math.round((event.clientX - canvas.left) * currentRawImg.width / canvas.width);
            const y = Math.round((event.clientY - canvas.top) * currentRawImg.height / canvas.height);
            return [Math.max(0, Math.min(x, currentRawImg.width)), Math.max(0, Math.min(y, currentRawImg.height))];
        }

        function draggedBox(event) {
            const [fromX, fromY] = boxStart.point;
            const [x, y] = boxPoint(event);
            return [Math.min(x, fromX), Math.min(y, fromY), Math.abs(x - fromX), Math.abs(y - fromY)];
        }

        drawCanvas.addEventListener('pointerdown', event => {
            if (!ready || saving || layer !== 'boxes' || boxesError || event.button !== 0 || boxStart) return;
            boxStart = {id: event.pointerId, point: boxPoint(event), clientX: event.clientX, clientY: event.clientY};
            drawCanvas.setPointerCapture(event.pointerId);
        });
        drawCanvas.addEventListener('pointermove', event => {
            if (boxStart?.id === event.pointerId) renderBoxes(draggedBox(event));
        });
        drawCanvas.addEventListener('pointerup', event => {
            if (boxStart?.id !== event.pointerId) return;
            const rect = draggedBox(event);
            const moved = Math.hypot(event.clientX - boxStart.clientX, event.clientY - boxStart.clientY) >= 3;
            boxStart = null;
            if (!moved && !boxRedraw) {
                const [x, y] = boxPoint(event);
                selectBox(boxes.findLastIndex(([left, top, w, h]) => x >= left && x < left + w && y >= top && y < top + h));
            } else if (moved && rect[2] > 0 && rect[3] > 0) {
                if (boxRedraw) boxes[selectedBox] = rect;
                else selectedBox = boxes.push(rect) - 1;
                markBoxesEdited();
            } else {
                renderBoxes();
            }
        });
        drawCanvas.addEventListener('lostpointercapture', event => {
            if (boxStart?.id !== event.pointerId) return;
            boxStart = null;
            renderBoxes();
        });

        drawCanvas.onmousedown = (e) => {
            if (!ready || saving || layer === 'boxes' || (e.button !== 0 && mode !== 'polygon')) return;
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
            if (layer !== 'boxes' && mode === 'polygon' && polyPoints.length >= 3) {
                finishPolygon();
            }
        };

        drawCanvas.onmousemove = (e) => {
            if (layer === 'boxes') return;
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
            if (layer === 'boxes') {
                if (!ready || saving || boxesError || !boxes.length || !confirm('Xóa tất cả bounding box trên ảnh này?')) return;
                boxes = [];
                selectedBox = -1;
                markBoxesEdited();
                return;
            }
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
            if (!ready || saving || (layer === 'boxes' && boxesError)) return;
            const sample = samples[currentIndex];
            const saveLayer = layer;
            const isBoxLayer = saveLayer === 'boxes';
            if (isBoxLayer && !dirty.has('boxes')) {
                setStatus('Không có thay đổi bounding box cần lưu.');
                return;
            }
            const payload = isBoxLayer
                ? {sample_id: sample.sample_id, boxes_xywh: boxes}
                : {sample_id: sample.sample_id, layer: saveLayer, mask_base64: edits[saveLayer].toDataURL('image/png')};
            saving = true;
            isDrawing = false;
            boxStart = null;
            boxRedraw = false;
            updateLayerControls();
            if (isBoxLayer) renderBoxes();
            setStatus(`Đang lưu ${layerNames[saveLayer]}…`);
            try {
                const response = await fetch(isBoxLayer ? '/api/save_boxes' : '/api/save_mask', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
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
                updateLayerControls();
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
            } else if (e.key === 'Delete' && layer === 'boxes') {
                deleteBox();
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


def save_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def save_binary_mask(path, binary_mask):
    success, encoded = cv2.imencode(".png", binary_mask)
    if not success:
        raise OSError("Không thể mã hóa mask PNG.")
    save_bytes(path, encoded.tobytes())


def load_box_manifest():
    if not BOXES_JSON.is_file():
        return {"box_source": "manual", "samples": []}
    manifest = json.loads(BOXES_JSON.read_text(encoding="utf-8-sig"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("samples"), list):
        raise ValueError("data/boxes.json phải chứa danh sách samples.")
    return manifest


def save_sample_boxes(row, boxes):
    raw = metadata_path(row, "raw_rel_path")
    image = cv2.imread(str(raw)) if raw is not None and raw.is_file() else None
    if image is None:
        raise ValueError("Không đọc được ảnh gốc.")
    height, width = image.shape[:2]
    if not isinstance(boxes, list):
        raise ValueError("Danh sách bounding box không hợp lệ.")
    for box in boxes:
        if not isinstance(box, list) or len(box) != 4 or any(type(value) is not int for value in box):
            raise ValueError("Mỗi khung phải gồm bốn số nguyên [x, y, rộng, cao].")
        x, y, w, h = box
        if x < 0 or y < 0 or w < 1 or h < 1 or x + w > width or y + h > height:
            raise ValueError(f"Khung nằm ngoài ảnh {width} × {height} px.")

    with BOXES_LOCK:
        manifest = load_box_manifest()
        samples = manifest["samples"]
        sample = next((item for item in samples if item["sample_id"] == row["sample_id"]), None)
        if sample is None:
            pothole = mask_path(row, "pothole")
            sample = {
                "sample_id": row["sample_id"],
                "source": "additional" if raw.is_relative_to(DATA_DIR / "additional_shadow_samples") else "raw",
                "split": row["split"] if pd.notna(row["split"]) else None,
                "image": raw.relative_to(WORKSPACE_DIR).as_posix(),
                "pothole_mask": pothole.relative_to(WORKSPACE_DIR).as_posix() if pothole.is_file() else None,
            }
            samples.append(sample)
        sample.update(boxes_xywh=boxes, box_source="manual")
        save_bytes(BOXES_JSON, (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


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

            if url.path == "/api/boxes":
                sample_id = urllib.parse.parse_qs(url.query).get("id", [""])[0]
                if self.sample(sample_id) is None:
                    self.send_json(404, {"message": "Không tìm thấy mẫu."})
                    return
                with BOXES_LOCK:
                    sample = next((item for item in load_box_manifest()["samples"] if item["sample_id"] == sample_id), None)
                self.send_json(200, {"boxes_xywh": sample["boxes_xywh"] if sample else []})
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
        if self.path not in ("/api/save_mask", "/api/save_boxes"):
            self.send_error(404)
            return

        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            row = self.sample(data["sample_id"])
            if row is None:
                raise ValueError("Không tìm thấy mẫu.")
            if self.path == "/api/save_boxes":
                save_sample_boxes(row, data["boxes_xywh"])
                self.send_json(200, {"status": "ok", "path": BOXES_JSON.relative_to(WORKSPACE_DIR).as_posix()})
                return
            layer = data["layer"]
            if layer not in MASK_LAYERS:
                raise ValueError("Lớp mask không hợp lệ.")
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
        print(f"[*] Open http://localhost:{PORT} in your browser.")
        print("[*] Press Ctrl+C to stop the server.")
        httpd.serve_forever()

if __name__ == "__main__":
    run()
