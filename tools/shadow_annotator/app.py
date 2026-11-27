import base64
import http.server
import json
import socketserver
import urllib.parse
from pathlib import Path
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
    <title>Công cụ gán nhãn bóng đổ (Shadow Annotator)</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; display: flex; height: 100vh; background: #18191a; color: #e4e6eb; }
        #sidebar { width: 340px; background: #242526; border-right: 1px solid #3a3b3c; display: flex; flex-direction: column; }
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
        
        #workspace { flex: 1; display: flex; flex-direction: column; }
        #topbar { height: 55px; background: #242526; border-bottom: 1px solid #3a3b3c; display: flex; align-items: center; justify-content: space-between; padding: 0 20px; }
        #sample-title { font-size: 14px; font-weight: 600; color: #fff; }
        .btn-group { display: flex; gap: 8px; align-items: center; }
        button { padding: 7px 14px; border: none; border-radius: 5px; cursor: pointer; font-size: 13px; font-weight: 500; transition: 0.2s; }
        .btn-primary { background: #2e89ff; color: #fff; }
        .btn-primary:hover { background: #1a73e8; }
        .btn-danger { background: #d32f2f; color: #fff; }
        .btn-danger:hover { background: #b71c1c; }
        .btn-secondary { background: #3a3b3c; color: #e4e6eb; }
        .btn-secondary:hover { background: #4e4f50; }
        .btn-tool.active { background: #00897b; color: #fff; }

        #canvas-area { flex: 1; position: relative; background: #0f0f10; overflow: auto; display: flex; align-items: center; justify-content: center; }
        #canvas-container { position: relative; width: 1024px; height: 640px; box-shadow: 0 4px 20px rgba(0,0,0,0.8); background: #000; }
        canvas { position: absolute; top: 0; left: 0; width: 1024px; height: 640px; }
        #imgCanvas { z-index: 1; }
        #maskCanvas { z-index: 2; opacity: 0.65; pointer-events: none; }
        #drawCanvas { z-index: 3; cursor: crosshair; }

        #toolbar-bottom { height: 45px; background: #242526; border-top: 1px solid #3a3b3c; display: flex; align-items: center; padding: 0 20px; gap: 20px; font-size: 13px; color: #b0b3b8; }
        .chk-label { display: flex; align-items: center; gap: 6px; cursor: pointer; color: #e4e6eb; }
        .chk-label input { cursor: pointer; }
    </style>
</head>
<body>
    <div id="sidebar">
        <div id="sidebar-header">
            <h2 id="list-title">Danh sách ảnh cần gán nhãn</h2>
            <div id="filter-box">
                <select id="filter-status" onchange="renderSampleList()">
                    <option value="all">Tất cả ảnh</option>
                    <option value="has_shadow">Đã có bóng</option>
                    <option value="no_shadow">Chưa vẽ bóng (Trống)</option>
                </select>
                <select id="filter-source" onchange="renderSampleList()">
                    <option value="all">Mọi nguồn</option>
                    <option value="dnit">Eval DNIT gốc</option>
                    <option value="extra">Ảnh bổ sung (extra)</option>
                </select>
            </div>
            <input type="text" id="search-box" placeholder="Tìm kiếm sample ID..." oninput="renderSampleList()">
            <div id="stats">Đang tải danh sách...</div>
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
                <select id="layer-select" onchange="setLayer(this.value)" title="Lớp đang vẽ (L để đổi)" style="padding: 6px; background: #3a3b3c; color: #fff; border: 1px solid #4e4f50; border-radius: 4px;">
                    <option value="shadow">Lớp: BÓNG (SHADOW)</option>
                    <option value="lane">Lớp: MẶT ĐƯỜNG (LANE)</option>
                </select>
                <button class="btn-danger" onclick="clearCurrentMask()">Xóa hết lớp</button>
                <div style="width: 15px;"></div>
                <button class="btn-primary" onclick="saveMask()">LƯU MẶT NẠ (Ctrl+S)</button>
            </div>
        </div>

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
            <span style="margin-left: auto; color: #888;">Phím tắt: [Ctrl+S: Lưu] | [P: Polygon] | [B: Brush] | [E: Tẩy] | [Z: Xóa điểm poly] | [L: Đổi lớp Bóng/Lane]</span>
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

        // Bộ nhớ mask nhị phân (1024x640)
        let shadowCanvas = document.createElement('canvas');
        shadowCanvas.width = 1024;
        shadowCanvas.height = 640;
        let shadowCtx = shadowCanvas.getContext('2d');

        // Bộ nhớ mask LANE đang sửa (chỉ cho phép sửa với mẫu bổ sung - split 'extra')
        let laneEditCanvas = document.createElement('canvas');
        laneEditCanvas.width = 1024;
        laneEditCanvas.height = 640;
        let laneEditCtx = laneEditCanvas.getContext('2d');
        let layer = 'shadow'; // 'shadow' | 'lane'

        function editCtx() { return layer === 'lane' ? laneEditCtx : shadowCtx; }

        function setLayer(newLayer) {
            const s = samples[currentIndex];
            if (newLayer === 'lane' && !(s && s.is_extra)) {
                alert('Chỉ sửa được LANE của ảnh bổ sung. Nhãn LANE gốc DNIT giữ nguyên.');
                newLayer = 'shadow';
            }
            layer = newLayer;
            document.getElementById('layer-select').value = layer;
            polyPoints = [];
            drawCtx.clearRect(0, 0, 1024, 640);
            redrawLayers();
        }

        let currentRawImg = new Image();
        let currentLaneImg = new Image();
        let currentPotholeImg = new Image();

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

        // Tải danh sách mẫu từ server
        fetch('/api/samples')
            .then(res => res.json())
            .then(data => {
                samples = data;
                renderSampleList();
                if (samples.length > 0) loadSample(0);
            });

        function renderSampleList() {
            const filter = document.getElementById('filter-status').value;
            const source = document.getElementById('filter-source').value;
            const search = document.getElementById('search-box').value.toLowerCase();
            const nExtra = samples.filter(s => s.is_extra).length;
            document.getElementById('list-title').innerText =
                `Danh sách ảnh (${samples.length - nExtra} eval + ${nExtra} bổ sung)`;
            const listEl = document.getElementById('sample-list');
            listEl.innerHTML = '';

            let countWithShadow = 0;
            let displayCount = 0;

            samples.forEach((s, idx) => {
                if (s.has_shadow_file) countWithShadow++;

                let matchFilter = true;
                if (filter === 'has_shadow' && !s.has_shadow_file) matchFilter = false;
                if (filter === 'no_shadow' && s.has_shadow_file) matchFilter = false;
                if (source === 'extra' && !s.is_extra) matchFilter = false;
                if (source === 'dnit' && s.is_extra) matchFilter = false;

                let matchSearch = s.sample_id.toLowerCase().includes(search);

                if (matchFilter && matchSearch) {
                    displayCount++;
                    const item = document.createElement('div');
                    item.className = 'sample-item' + (idx === currentIndex ? ' active' : '');
                    item.innerHTML = `<div><strong>#${idx + 1}</strong> ${s.sample_id.substring(0, 22)}...</div>
                        <div style="margin-top: 4px; font-size: 11px; color: #888;">
                            ${s.route} | Ổ gà: ${s.pothole_count}
                            <span class="badge ${s.has_shadow_file ? 'badge-has-shadow' : 'badge-no-shadow'}">${s.has_shadow_file ? 'Có bóng' : 'Trống'}</span>
                        </div>`;
                    item.onclick = () => loadSample(idx);
                    listEl.appendChild(item);
                }
            });

            document.getElementById('stats').innerText = `Hiển thị ${displayCount}/${samples.length} ảnh (${countWithShadow} ảnh đã có bóng)`;
        }

        function loadSample(idx) {
            if (idx < 0 || idx >= samples.length) return;
            currentIndex = idx;
            polyPoints = [];
            drawCtx.clearRect(0, 0, 1024, 640);

            const s = samples[currentIndex];
            document.getElementById('sample-title').innerText = `[#${currentIndex + 1}/${samples.length}] ${s.sample_id} (Tuyến: ${s.route})`;
            renderSampleList();
            if (!s.is_extra && layer === 'lane') layer = 'shadow';
            document.getElementById('layer-select').value = layer;
            document.querySelector('#layer-select option[value="lane"]').disabled = !s.is_extra;

            // Load ảnh
            let loaded = 0;
            const checkDone = () => {
                loaded++;
                if (loaded === 3) {
                    // Sau khi load ảnh gốc + mask phụ, load shadow mask
                    loadShadowMask();
                }
            };

            currentRawImg = new Image();
            currentRawImg.crossOrigin = "anonymous";
            currentRawImg.onload = checkDone;
            currentRawImg.src = `/api/image?type=raw&id=${s.sample_id}&t=${Date.now()}`;

            currentLaneImg = new Image();
            currentLaneImg.crossOrigin = "anonymous";
            laneEditCtx.fillStyle = '#000';
            laneEditCtx.fillRect(0, 0, 1024, 640);
            currentLaneImg.onload = () => {
                laneEditCtx.fillStyle = '#000';
                laneEditCtx.fillRect(0, 0, 1024, 640);
                laneEditCtx.drawImage(currentLaneImg, 0, 0, 1024, 640);
                checkDone();
            };
            currentLaneImg.onerror = checkDone;
            currentLaneImg.src = `/api/image?type=lane&id=${s.sample_id}&t=${Date.now()}`;

            currentPotholeImg = new Image();
            currentPotholeImg.crossOrigin = "anonymous";
            currentPotholeImg.onload = checkDone;
            currentPotholeImg.src = `/api/image?type=pothole&id=${s.sample_id}&t=${Date.now()}`;
        }

        function loadShadowMask() {
            const s = samples[currentIndex];
            shadowCtx.clearRect(0, 0, 1024, 640);

            let shImg = new Image();
            shImg.crossOrigin = "anonymous";
            shImg.onload = () => {
                shadowCtx.drawImage(shImg, 0, 0, 1024, 640);
                redrawLayers();
            };
            shImg.onerror = () => {
                redrawLayers();
            };
            shImg.src = `/api/image?type=shadow&id=${s.sample_id}&t=${Date.now()}`;
        }

        function redrawLayers() {
            // 1. Vẽ ảnh gốc
            imgCtx.clearRect(0, 0, 1024, 640);
            if (currentRawImg.complete && currentRawImg.naturalWidth > 0) {
                imgCtx.drawImage(currentRawImg, 0, 0, 1024, 640);
            }

            // 2. Vẽ overlay lane & pothole lên imgCanvas
            if (document.getElementById('chk-lane').checked) {
                drawContours(laneEditCanvas, '#ffff00', 1);
            }
            if (document.getElementById('chk-pothole').checked && currentPotholeImg.complete) {
                drawContours(currentPotholeImg, '#00e676', 2);
            }

            // 3. Vẽ bóng lên maskCanvas (màu đỏ cam bán trong suốt)
            maskCtx.clearRect(0, 0, 1024, 640);
            const shData = shadowCtx.getImageData(0, 0, 1024, 640);
            const overlayData = maskCtx.createImageData(1024, 640);
            if (layer === 'lane') {
                // Đang sửa LANE: tô vàng nhạt vùng NGOÀI mặt đường để dễ thấy phần bị loại
                const lnData = laneEditCtx.getImageData(0, 0, 1024, 640).data;
                for (let i = 0; i < lnData.length; i += 4) {
                    if (lnData[i] <= 128) {
                        overlayData.data[i] = 255; overlayData.data[i + 1] = 235;
                        overlayData.data[i + 2] = 0; overlayData.data[i + 3] = 110;
                    }
                }
            }
            for (let i = 0; i < shData.data.length; i += 4) {
                if (layer === 'shadow' && shData.data[i] > 128) {
                    overlayData.data[i] = 255;     // R
                    overlayData.data[i + 1] = 50;  // G
                    overlayData.data[i + 2] = 0;   // B
                    overlayData.data[i + 3] = 160; // Alpha
                }
            }
            maskCtx.putImageData(overlayData, 0, 0);
        }

        function drawContours(maskImg, color, lineWidth) {
            let tempC = document.createElement('canvas');
            tempC.width = 1024;
            tempC.height = 640;
            let tempCtx = tempC.getContext('2d');
            tempCtx.drawImage(maskImg, 0, 0, 1024, 640);
            let imgData = tempCtx.getImageData(0, 0, 1024, 640).data;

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
            if (polyPoints.length < 3) return;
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
            const what = layer === 'lane' ? 'mặt đường (LANE)' : 'bóng (SHADOW)';
            if (!confirm(`Bạn có chắc chắn muốn xóa toàn bộ vùng ${what} của ảnh này?`)) return;
            if (layer === 'lane') {
                laneEditCtx.fillStyle = '#000';
                laneEditCtx.fillRect(0, 0, 1024, 640);
            } else {
                shadowCtx.clearRect(0, 0, 1024, 640);
            }
            polyPoints = [];
            drawCtx.clearRect(0, 0, 1024, 640);
            redrawLayers();
        }

        function prevSample() {
            if (currentIndex > 0) loadSample(currentIndex - 1);
        }

        function nextSample() {
            if (currentIndex < samples.length - 1) loadSample(currentIndex + 1);
        }

        // Lưu mask lên server
        function saveMask() {
            if (currentIndex < 0) return;
            const s = samples[currentIndex];
            const saveLayer = layer;
            const dataUrl = (saveLayer === 'lane' ? laneEditCanvas : shadowCanvas).toDataURL('image/png');

            fetch('/api/save_mask', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    sample_id: s.sample_id,
                    layer: saveLayer,
                    mask_base64: dataUrl
                })
            })
            .then(res => res.json())
            .then(data => {
                if (data.status === 'ok') {
                    if (saveLayer === 'shadow') s.has_shadow_file = data.has_shadow;
                    renderSampleList();
                    // Hiệu ứng thông báo ngắn
                    const title = document.getElementById('sample-title');
                    const orig = title.innerText;
                    title.innerText = saveLayer === 'lane' ? '✔ ĐÃ LƯU MẶT NẠ LANE!' : '✔ ĐÃ LƯU MẶT NẠ BÓNG THÀNH CÔNG!';
                    title.style.color = '#00e676';
                    setTimeout(() => {
                        title.innerText = orig;
                        title.style.color = '#fff';
                    }, 1200);
                } else {
                    alert('Lỗi khi lưu: ' + data.message);
                }
            })
            .catch(err => alert('Lỗi kết nối máy chủ: ' + err));
        }

        // Phím tắt
        window.onkeydown = (e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 's') {
                e.preventDefault();
                saveMask();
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
                setLayer(layer === 'lane' ? 'shadow' : 'lane');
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

ANNOTATE_SPLITS = ("eval", "extra")  # eval: bộ DNIT gốc; extra: mẫu bổ sung (scripts/04_...)


def is_extra(row) -> bool:
    return str(row.get("split", "")) == "extra"


def mask_path(row, layer: str) -> Path:
    """Đường dẫn mask SHADOW/LANE của một mẫu.
    - Mẫu DNIT gốc: SHADOW nằm ở data/shadow_masks/, LANE là nhãn gốc (không cho sửa).
    - Mẫu bổ sung: SHADOW và LANE nằm cùng thư mục với ảnh RAW (data/additional_shadow_samples/<id>/)."""
    sid = row["sample_id"]
    if layer == "lane":
        return WORKSPACE_DIR / row["lane_rel_path"]
    if is_extra(row):
        return (WORKSPACE_DIR / row["raw_rel_path"]).parent / f"{sid}_SHADOW.png"
    return SHADOW_MASKS_DIR / f"{sid}_SHADOW.png"


class AnnotatorHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        
        if url.path in ["/", "/index.html"]:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
            return

        elif url.path == "/api/samples":
            df = pd.read_csv(METADATA_CSV)
            eval_potholes = df[(df["split"].isin(ANNOTATE_SPLITS)) & (df["has_pothole"] == True)]

            samples = []
            for _, row in eval_potholes.iterrows():
                sid = row["sample_id"]
                mask_file = mask_path(row, "shadow")
                has_file = False
                if mask_file.exists():
                    img = cv2.imread(str(mask_file), cv2.IMREAD_GRAYSCALE)
                    if img is not None and np.count_nonzero(img) > 0:
                        has_file = True

                samples.append({
                    "sample_id": sid,
                    "state": row["state"],
                    "route": str(row["route"]),
                    "pothole_count": int(row["pothole_count"]),
                    "has_shadow_file": has_file,
                    "is_extra": is_extra(row),
                })

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(samples).encode("utf-8"))
            return

        elif url.path == "/api/image":
            query = urllib.parse.parse_qs(url.query)
            img_type = query.get("type", ["raw"])[0]
            sid = query.get("id", [""])[0]

            df = pd.read_csv(METADATA_CSV)
            match = df[df["sample_id"] == sid]
            if match.empty:
                self.send_error(404, "Sample not found")
                return

            row = match.iloc[0]
            if img_type == "raw":
                fpath = WORKSPACE_DIR / row["raw_rel_path"]
            elif img_type == "lane":
                fpath = WORKSPACE_DIR / row["lane_rel_path"]
            elif img_type == "pothole":
                fpath = WORKSPACE_DIR / row["pothole_rel_path"]
            elif img_type == "shadow":
                fpath = mask_path(row, "shadow")
            else:
                self.send_error(400, "Invalid type")
                return

            if not fpath.exists():
                self.send_error(404, "File not found")
                return

            ext = fpath.suffix.lower()
            mime = "image/png" if ext == ".png" else "image/jpeg"
            with open(fpath, "rb") as f:
                data = f.read()

            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)
            return

        super().do_GET()

    def do_POST(self):
        if self.path == "/api/save_mask":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode("utf-8")
            data = json.loads(body)

            sid = data.get("sample_id")
            b64_data = data.get("mask_base64", "")
            layer = data.get("layer", "shadow")

            def reply_error(msg):
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "message": msg}).encode("utf-8"))

            if not sid or not b64_data or layer not in ("shadow", "lane"):
                reply_error("Missing params")
                return

            df = pd.read_csv(METADATA_CSV)
            match = df[df["sample_id"] == sid]
            if match.empty:
                reply_error("Sample not found")
                return
            row = match.iloc[0]
            if layer == "lane" and not is_extra(row):
                reply_error("Chỉ được sửa LANE của mẫu bổ sung (nhãn LANE gốc của DNIT giữ nguyên)")
                return

            # Giải mã base64
            header, encoded = b64_data.split(",", 1)
            img_bytes = base64.b64decode(encoded)
            nparr = np.frombuffer(img_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_UNCHANGED)

            # Lấy kênh màu RGB để tạo mask nhị phân (bóng = trắng > 50, nền = đen 0)
            if img.shape[-1] >= 3:
                gray = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY)
            else:
                gray = img

            binary_mask = ((gray > 50).astype(np.uint8)) * 255

            # Canvas luôn là 1024x640 -> đồng bộ kích thước về đúng ảnh gốc/lane của sample (vd. 630x1024 hoặc mẫu bổ sung)
            target_w, target_h = int(row["width"]), int(row["height"])
            ref_rel = row.get("lane_rel_path", "")
            if ref_rel:
                ref_path = WORKSPACE_DIR / ref_rel
                if ref_path.exists():
                    ref_img = cv2.imread(str(ref_path), cv2.IMREAD_GRAYSCALE)
                    if ref_img is not None:
                        target_h, target_w = ref_img.shape[:2]
            if binary_mask.shape[:2] != (target_h, target_w):
                binary_mask = cv2.resize(binary_mask, (target_w, target_h), interpolation=cv2.INTER_NEAREST)

            dest_path = mask_path(row, layer)
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(dest_path), binary_mask)

            has_shadow = bool(np.count_nonzero(binary_mask) > 0)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "has_shadow": has_shadow}).encode("utf-8"))
            return

        self.send_error(404)

def run():
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), AnnotatorHandler) as httpd:
        print(f"[*] Shadow Annotator Web UI đang chạy tại: http://localhost:{PORT}")
        print("[*] Nhấn Ctrl+C để dừng server.")
        httpd.serve_forever()

if __name__ == "__main__":
    run()
