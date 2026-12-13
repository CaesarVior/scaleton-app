import os
import json
import time
import socket
import uuid
import mimetypes
from werkzeug.utils import secure_filename
from flask import Flask, request, jsonify, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "scaleton_db.json")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # Max 50 MB per file

# In-memory live student presence & worksheet/homework tracking
LIVE_PRESENCE = {}

HTML_CONTENT = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>ScaleTon - Interactive Junior High School Scale Learning</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/canvas-confetti@1.9.3/dist/confetti.browser.min.js"></script>
  <style>
    body { font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
    ::-webkit-scrollbar { width: 5px; height: 5px; }
    ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 9999px; }
    .inp { width: 100%; padding: 0.45rem 0.65rem; border: 1px solid #cbd5e1; border-radius: 0.5rem; font-size: 0.75rem; outline: none; transition: border-color .15s, box-shadow .15s; background-color: #fff; }
    .inp:focus { border-color: #0f766e; box-shadow: 0 0 0 2px rgba(15,118,110,.15); }
    textarea.inp { resize: vertical; min-height: 68px; line-height: 1.45; }
    .btn { padding: 0.45rem 0.75rem; border-radius: 0.5rem; font-size: 0.75rem; font-weight: 600; display: inline-flex; align-items: center; justify-content: center; gap: 0.35rem; transition: .15s; cursor: pointer; border: none; }
    .btn-p { background: #334155; color: #fff; } .btn-p:hover { background: #1e293b; }
    .btn-s { background: #f8fafc; color: #475569; border: 1px solid #cbd5e1; } .btn-s:hover { background: #f1f5f9; }
    .btn-teal { background: #0f766e; color: #fff; } .btn-teal:hover { background: #115e59; }
    .btn-indigo { background: #4338ca; color: #fff; } .btn-indigo:hover { background: #3730a3; }
    .btn-amber { background: #d97706; color: #fff; } .btn-amber:hover { background: #b45309; }
    .btn-danger { background: #fff1f2; color: #be123c; border: 1px solid #fecdd3; } .btn-danger:hover { background: #ffe4e6; }
    .card { background: #fff; border-radius: 0.75rem; border: 1px solid #e2e8f0; padding: 1.15rem; }
  </style>
</head>
<body class="bg-slate-100 text-slate-800 min-h-screen flex flex-col antialiased">

  <!-- TOP BAR GLOBAL CONTROLS -->
  <header class="bg-white border-b border-slate-200 px-4 py-2 flex justify-between items-center text-xs select-none sticky top-0 z-40">
    <div class="flex items-center gap-2 font-black text-slate-700 text-sm tracking-wide">
      <span>📏</span> <span>ScaleTon</span>
    </div>
    <div class="flex items-center gap-2">
      <div class="flex border rounded-lg overflow-hidden bg-slate-50 text-[11px] font-bold">
        <button type="button" onclick="setLang('en')" id="lang-btn-en" class="px-2.5 py-1 bg-slate-700 text-white cursor-pointer">EN</button>
        <button type="button" onclick="setLang('id')" id="lang-btn-id" class="px-2.5 py-1 text-slate-600 cursor-pointer">ID</button>
      </div>
    </div>
  </header>

  <!-- 1. LOGIN SCREEN -->
  <div id="login-screen" class="min-h-[calc(100vh-45px)] bg-slate-200/60 flex justify-center items-center p-4">
    <div class="max-w-md w-full bg-white rounded-2xl shadow border border-slate-300 overflow-hidden">
      <div class="bg-slate-800 p-6 text-white text-center">
        <div class="w-10 h-10 bg-slate-700 rounded-xl mx-auto flex items-center justify-center font-bold text-xl mb-2">🗺️</div>
        <h1 class="text-xl font-bold">ScaleTon</h1>
        <p class="text-xs text-slate-300">Interactive Scale & Ratio Learning Media for Junior High School</p>
      </div>

      <div class="flex border-b bg-slate-50 p-1.5 gap-1">
        <button type="button" id="tab-login-s" onclick="switchLoginRole('siswa')" class="flex-1 py-1.5 rounded-lg text-xs font-bold bg-white text-slate-800 shadow-sm border border-slate-200 cursor-pointer">🎓 Student Login</button>
        <button type="button" id="tab-login-g" onclick="switchLoginRole('guru')" class="flex-1 py-1.5 rounded-lg text-xs font-bold text-slate-500 hover:text-slate-800 cursor-pointer">🛡️ Teacher Login</button>
      </div>

      <div class="p-6">
        <div id="login-alert" class="hidden mb-3 p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs font-semibold"></div>
        <form id="form-auth-s" onsubmit="loginSiswa(event)" autocomplete="off" class="space-y-3">
          <div>
            <label class="text-xs font-semibold block mb-1">Student Username</label>
            <input type="text" id="auth-s-u" placeholder="Enter student username" autocomplete="off" required class="inp font-mono"/>
          </div>
          <div>
            <label class="text-xs font-semibold block mb-1">Password</label>
            <input type="password" id="auth-s-p" placeholder="Enter password" autocomplete="new-password" required class="inp"/>
          </div>
          <button type="submit" class="w-full btn btn-p py-2.5 cursor-pointer">Sign In as Student →</button>
        </form>

        <form id="form-auth-g" onsubmit="loginGuru(event)" autocomplete="off" class="space-y-3 hidden">
          <div>
            <label class="text-xs font-semibold block mb-1">Teacher Username</label>
            <input type="text" id="auth-g-u" placeholder="Enter teacher username" autocomplete="off" required class="inp font-mono"/>
          </div>
          <div>
            <label class="text-xs font-semibold block mb-1">Password</label>
            <input type="password" id="auth-g-p" placeholder="Enter password" autocomplete="new-password" required class="inp"/>
          </div>
          <button type="submit" class="w-full btn btn-teal py-2.5 cursor-pointer">Sign In as Teacher 🛡️</button>
        </form>
      </div>
    </div>
  </div>

  <!-- 2. DASHBOARD -->
  <div id="main-app" class="hidden flex-1 flex flex-col md:flex-row min-h-[calc(100vh-45px)]">
    <aside class="w-full md:w-56 bg-slate-900 text-slate-300 border-r border-slate-800 flex flex-col justify-between shrink-0 select-none">
      <div>
        <div class="p-3 mx-3 my-3 bg-slate-800/80 rounded-xl border border-slate-700 flex items-center gap-2">
          <div id="side-avatar" class="w-7 h-7 rounded-lg bg-teal-800/40 text-teal-300 flex items-center justify-center font-bold text-xs">🧑‍🎓</div>
          <div class="truncate">
            <div id="side-name" class="font-bold text-white text-xs truncate">Name</div>
            <div id="side-role" class="text-[10px] text-teal-400">Role</div>
          </div>
        </div>

        <nav id="nav-s" class="px-3 space-y-1 hidden">
          <div class="px-2 py-1 text-[10px] font-bold text-slate-400 uppercase">Student Menu</div>
          <button type="button" onclick="navTo('eksplorasi')" id="btn-s-eksplorasi" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>🔬</span> <span>Exploration Lab</span></button>
          <button type="button" onclick="navTo('materi')" id="btn-s-materi" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>📖</span> <span>Learning Modules</span></button>
          <button type="button" onclick="navTo('pengerjaan-soal')" id="btn-s-soal" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>📝</span> <span>Worksheet & Exercise</span></button>
          <button type="button" onclick="navTo('homework-siswa')" id="btn-s-homework" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>🏠</span> <span>Homework</span></button>
          <button type="button" onclick="navTo('hasil-belajar-siswa')" id="btn-s-hasil" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>📊</span> <span>Exercise Result</span></button>
          <button type="button" onclick="navTo('my-progress')" id="btn-s-progress" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>📈</span> <span>My Progress</span></button>
        </nav>

        <nav id="nav-g" class="px-3 space-y-1 hidden">
          <div class="px-2 py-1 text-[10px] font-bold text-teal-400 uppercase">Teacher Menu</div>
          <button type="button" onclick="navTo('materi')" id="btn-g-materi" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>📖</span> <span>Learning Modules</span></button>
          <button type="button" onclick="navTo('eksplorasi')" id="btn-g-eksplorasi" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>🔬</span> <span>Exploration Lab</span></button>
          <button type="button" onclick="navTo('bank-soal')" id="btn-g-bank" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>📚</span> <span>Worksheet Manager</span></button>
          <button type="button" onclick="navTo('bank-homework')" id="btn-g-homework" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>🏠</span> <span>Homework Manager</span></button>
          <button type="button" onclick="navTo('koreksi-siswa')" id="btn-g-koreksi" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>✍️</span> <span>Grade Submissions</span></button>
          <button type="button" onclick="navTo('hasil-belajar-guru')" id="btn-g-hasil" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>📈</span> <span>Live & Score Recap</span></button>
          <button type="button" onclick="navTo('kelola-akun')" id="btn-g-akun" class="nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer"><span>👥</span> <span>Student Accounts</span></button>
        </nav>
      </div>

      <div class="p-3 border-t border-slate-800">
        <button type="button" onclick="logout()" class="w-full btn btn-s bg-slate-800 text-slate-300 border-slate-700 hover:text-rose-400 cursor-pointer">🚪 <span>Sign Out</span></button>
      </div>
    </aside>

    <main class="flex-1 p-5 max-w-7xl mx-auto w-full overflow-y-auto">

      <!-- ================= 3. VIEW: CONTEXTUAL EXPLORATION ================= -->
      <section id="view-eksplorasi" class="space-y-4 hidden">
        <div class="card flex flex-wrap justify-between items-center gap-3">
          <div>
            <h2 class="text-base font-bold text-slate-900">🔬 Contextual Scale Laboratory</h2>
            <p class="text-xs text-slate-500">Simulate ratio applications: Real travel distance, miniature models, and flooring renovation costs.</p>
          </div>
          <div class="flex flex-wrap gap-1 bg-slate-100 p-1 rounded-lg text-xs font-semibold">
            <button type="button" onclick="switchLabTab('map')" id="t-map" class="px-3 py-1.5 rounded bg-white text-slate-800 shadow-sm cursor-pointer">🗺️ Map & Road Trip</button>
            <button type="button" onclick="switchLabTab('mod')" id="t-mod" class="px-3 py-1.5 rounded text-slate-600 cursor-pointer">🚗 Miniature & Model</button>
            <button type="button" onclick="switchLabTab('fl')" id="t-fl" class="px-3 py-1.5 rounded text-slate-600 cursor-pointer">🏠 Floor Plan & Costs</button>
          </div>
        </div>

        <!-- SUBLAB 1: MAP & ROAD TRIP -->
        <div id="sublab-map" class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          <div class="lg:col-span-4 card space-y-3 text-xs">
            <div class="p-2.5 bg-blue-50 border border-blue-200 rounded-lg text-[11px] text-blue-950 space-y-1">
              <div class="font-bold font-sans">💡 Scale Concept Guide:</div>
              <div>A scale of <b>1 : n</b> means every <b>1 cm</b> on the map represents <b>n cm</b> in reality. Therefore, Actual Distance (AD) = Map Distance (MD) × Scale Factor (n).</div>
            </div>
            <h3 class="font-bold text-slate-800">Real Travel Route</h3>
            <div>
              <label class="font-semibold block mb-1">Map Scale (1 : n): <b id="map-txt-scale" class="text-teal-700">1 : 500,000</b></label>
              <input type="range" id="map-range-scale" min="100000" max="2000000" step="50000" value="500000" oninput="drawMapLab()" class="w-full accent-slate-700"/>
            </div>
            <div>
              <label class="font-semibold block mb-1">Map Distance (MD): <b id="map-txt-jp" class="text-teal-700">6 cm</b></label>
              <input type="range" id="map-range-jp" min="1" max="22" step="0.5" value="6" oninput="drawMapLab()" class="w-full accent-slate-700"/>
            </div>
            <div class="p-3 bg-slate-50 border rounded-lg font-mono text-slate-700 space-y-1">
              <div class="font-sans font-bold text-slate-800">Calculation Formula (AD = MD × n):</div>
              <div>AD = <span id="map-f-jp">6</span> cm × <span id="map-f-scale">500,000</span> = <span id="map-f-cm">3,000,000</span> cm</div>
              <div class="font-sans font-bold text-teal-800 border-t pt-1">Actual Distance (AD): <span id="map-txt-js" class="font-mono text-sm">30.00</span> km</div>
            </div>
            <div class="p-2.5 bg-teal-50/70 border border-teal-200 rounded-lg text-[11px] text-teal-950 space-y-1">
              <div class="font-bold font-sans">⏱️ Real Trip Context:</div>
              <div>• Car Travel Time (60 km/h): <b id="map-txt-time" class="font-mono">30 minutes</b></div>
              <div>• Estimated Fuel (1L / 12km): <b id="map-txt-gas" class="font-mono">2.5 Liters</b></div>
            </div>
          </div>
          <div class="lg:col-span-8 card flex flex-col items-center">
            <div class="w-full flex justify-between text-[11px] text-slate-400 pb-2 border-b"><span>Interactive Road Trip Route & Checkpoints</span><span id="map-bar-lbl">1 cm = 5 km</span></div>
            <div class="w-full flex justify-center py-4 overflow-x-auto"><svg id="svg-map" width="480" height="260"></svg></div>
          </div>
        </div>

        <!-- SUBLAB 2: MINIATURE & MODEL -->
        <div id="sublab-mod" class="hidden grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          <div class="lg:col-span-4 card space-y-3 text-xs">
            <div class="p-2.5 bg-blue-50 border border-blue-200 rounded-lg text-[11px] text-blue-950 space-y-1">
              <div class="font-bold font-sans">💡 Miniature Scale Concept:</div>
              <div>Real-world objects shrink or grow proportionally using scale ratios. Model Size = Real Size ÷ Scale Factor (n). Adjusting the scale updates the miniature model size correctly.</div>
            </div>
            <h3 class="font-bold text-slate-800">Miniature Model Making</h3>
            <div>
              <label class="font-semibold block mb-1">Select Real Object:</label>
              <select id="mod-sel-obj" onchange="drawModelLab()" class="inp font-bold text-teal-800">
                <option value="13200">National Monument / Monas (Real Height 132 m)</option>
                <option value="1200">Intercity Bus (Real Length 12 m)</option>
                <option value="450">Family Car (Real Length 4.5 m)</option>
              </select>
            </div>
            <div>
              <label class="font-semibold block mb-1">Model Scale (1 : n): <b id="mod-txt-scale" class="text-teal-700">1 : 50</b></label>
              <input type="range" id="mod-range-scale" min="20" max="600" step="10" value="50" oninput="drawModelLab()" class="w-full accent-slate-700"/>
            </div>
            <div class="p-3 bg-slate-50 border rounded-lg font-mono text-slate-700 space-y-1">
              <div class="font-sans font-bold text-slate-800">Miniature Model Size:</div>
              <div>Model Size = Real Size ÷ Scale Factor</div>
              <div>= <span id="mod-f-real">13,200</span> cm ÷ <span id="mod-f-scale">50</span></div>
              <div class="font-sans font-bold text-teal-800 border-t pt-1">Miniature Size: <span id="mod-txt-size" class="text-sm font-mono">264.0</span> cm</div>
            </div>
          </div>
          <div class="lg:col-span-8 card flex flex-col items-center">
            <div class="w-full flex justify-between text-[11px] text-slate-400 pb-2 border-b"><span>Real Object vs Miniature Ruler Comparison (Proportional Aspect Ratio)</span><span id="mod-stat-bar">Display Model</span></div>
            <div class="w-full flex justify-center py-4 overflow-x-auto"><svg id="svg-model" width="480" height="260"></svg></div>
          </div>
        </div>

        <!-- SUBLAB 3: ARCHITECTURE FLOOR PLAN & TILING COSTS -->
        <div id="sublab-fl" class="hidden grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          <div class="lg:col-span-4 card space-y-3 text-xs">
            <div class="p-2.5 bg-blue-50 border border-blue-200 rounded-lg text-[11px] text-blue-950 space-y-1">
              <div class="font-bold font-sans">💡 Floor Plan & Area Scale Concept:</div>
              <div>Actual area is calculated by converting the plan length and width into real dimensions before multiplying them together.</div>
            </div>
            <h3 class="font-bold text-slate-800">Floor Plan & Renovation Costs</h3>
            <div>
              <label class="font-semibold block mb-1">Architectural Scale: <b id="fl-txt-scale" class="text-teal-700">1 : 100</b></label>
              <input type="range" id="fl-range-scale" min="50" max="200" step="10" value="100" oninput="drawFloorLab()" class="w-full accent-slate-700"/>
            </div>
            <div>
              <label class="font-semibold block mb-1">Plan Length: <b id="fl-txt-w" class="text-teal-700">6 cm</b></label>
              <input type="range" id="fl-range-w" min="2" max="10" step="0.5" value="6" oninput="drawFloorLab()" class="w-full accent-slate-700"/>
            </div>
            <div>
              <label class="font-semibold block mb-1">Plan Width: <b id="fl-txt-h" class="text-teal-700">4 cm</b></label>
              <input type="range" id="fl-range-h" min="2" max="8" step="0.5" value="4" oninput="drawFloorLab()" class="w-full accent-slate-700"/>
            </div>
            <div class="p-3 bg-slate-50 border rounded-lg font-mono text-slate-700 space-y-1">
              <div><span class="font-sans font-semibold">Actual Dimensions</span>: <b id="fl-real-dims" class="text-teal-800 font-bold">6m × 4m</b></div>
              <div><span class="font-sans font-semibold">Actual Area</span>: <b id="fl-real-area" class="text-teal-800 font-bold">24 m²</b></div>
            </div>
            <div class="p-2.5 bg-amber-50 border border-amber-200 rounded-lg text-[11px] text-amber-950 space-y-1">
              <div class="font-bold">🧱 Ceramic Tiling Cost Estimate:</div>
              <div>• Material & labor cost: <b>$25 / m²</b></div>
              <div class="border-t border-amber-200 pt-1">• Total Cost: <b id="fl-cost-total" class="text-amber-900 font-mono text-xs">$600</b></div>
            </div>
          </div>
          <div class="lg:col-span-8 card flex flex-col items-center">
            <div class="w-full text-[11px] text-slate-400 pb-2 border-b">Interactive Tiled Room Floor Plan Illustration</div>
            <div class="w-full flex justify-center py-4 overflow-x-auto"><svg id="svg-floor" width="480" height="260"></svg></div>
          </div>
        </div>
      </section>

      <!-- ================= 4. VIEW: LEARNING CONTENT ================= -->
      <section id="view-materi" class="space-y-4 hidden">
        <div class="card flex justify-between items-center">
          <div>
            <h2 class="text-base font-bold text-slate-900">📖 Study Modules: Scale & Distance</h2>
            <p class="text-xs text-slate-500">Ratio concepts, map reading, PDF modules, interactive links & floor plans.</p>
          </div>
          <button type="button" id="btn-guru-add-mat" onclick="openModalMateri(null)" class="hidden btn btn-p text-xs cursor-pointer">+ <span>Add Module</span></button>
        </div>
        <div id="materi-container" class="grid grid-cols-1 md:grid-cols-2 gap-4"></div>
      </section>

      <!-- ================= 5. VIEW: WORKSHEET & EXERCISE (STUDENT) ================= -->
      <section id="view-pengerjaan-soal" class="space-y-4 hidden">
        <div class="card flex flex-wrap justify-between items-center gap-3">
          <div>
            <h2 class="text-base font-bold text-slate-900">📝 Student Worksheet & Evaluation</h2>
            <p class="text-xs text-slate-500">Select a session worksheet, read the instructions carefully, and click Start Working to begin the timer.</p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <div id="student-timer-box" class="hidden px-3 py-1.5 rounded-lg bg-amber-50 border border-amber-300 text-amber-900 font-mono text-xs font-bold flex items-center gap-1.5">
              <span>⏱️ Time Left:</span>
              <span id="student-timer-display">--:--</span>
            </div>
            <button type="button" id="btn-back-lkpd-list" onclick="backToTaskList('lkpd')" class="hidden btn btn-s text-xs cursor-pointer">
              ← Worksheet List
            </button>
          </div>
        </div>
        <div id="quiz-student-box" class="space-y-4"></div>
      </section>

      <!-- ================= 5.1 VIEW: HOMEWORK (STUDENT) ================= -->
      <section id="view-homework-siswa" class="space-y-4 hidden">
        <div class="card flex flex-wrap justify-between items-center gap-3">
          <div>
            <h2 class="text-base font-bold text-slate-900">🏠 Student Homework Assignments</h2>
            <p class="text-xs text-slate-500">Select a homework assignment, read the instructions carefully, and submit before the timer expires.</p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <div id="student-hw-timer-box" class="hidden px-3 py-1.5 rounded-lg bg-indigo-50 border border-indigo-300 text-indigo-900 font-mono text-xs font-bold flex items-center gap-1.5">
              <span>⏱️ Time Left:</span>
              <span id="student-hw-timer-display">--:--</span>
            </div>
            <button type="button" id="btn-back-hw-list" onclick="backToTaskList('homework')" class="hidden btn btn-s text-xs cursor-pointer">
              ← Homework List
            </button>
          </div>
        </div>
        <div id="homework-student-box" class="space-y-4"></div>
      </section>

      <!-- ================= 6. VIEW: EXERCISE RESULT & DISPUTES ================= -->
      <section id="view-hasil-belajar-siswa" class="space-y-4 hidden">
        <div class="card space-y-4">
          <div class="flex flex-wrap justify-between items-center gap-3">
            <div>
              <h2 class="text-base font-bold text-slate-900">📊 Exercise & Homework Result Review</h2>
              <p class="text-xs text-slate-500">Review your submission, auto-scored items, explanations, and submit key disputes if necessary.</p>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs font-bold">Category:</span>
              <select id="sel-cat-result" onchange="onResultCategoryChange()" class="inp w-auto font-bold text-slate-700">
                <option value="lkpd">📝 Worksheet (LKPD)</option>
                <option value="homework">🏠 Homework</option>
              </select>
              <span class="text-xs font-bold">Session:</span>
              <select id="sel-meet-result" onchange="renderStudentResults()" class="inp w-auto font-bold text-slate-700"></select>
            </div>
          </div>
          <div id="student-result-container" class="space-y-4"></div>
        </div>
      </section>

      <!-- ================= 6.1 VIEW: MY PROGRESS (STUDENT) ================= -->
      <section id="view-my-progress" class="space-y-4 hidden">
        <div class="card space-y-3">
          <div class="flex justify-between items-center border-b pb-2">
            <div><h2 class="text-base font-bold text-slate-900">📈 My Learning Progress & Score Trends</h2><p class="text-xs text-slate-500">Track your worksheet & homework scores and overall academic growth over time.</p></div>
            <div id="trend-badge" class="px-2.5 py-1 rounded-full text-xs font-bold bg-slate-100 text-slate-600">-</div>
          </div>
          <div class="w-full overflow-x-auto py-2"><svg id="svg-trend-chart" width="600" height="160" class="max-w-full mx-auto"></svg></div>
          <div class="grid grid-cols-3 gap-3 text-center text-xs">
            <div class="p-2.5 bg-slate-50 border rounded-lg"><span class="text-slate-500 block text-[10px]">Average Score</span><span id="stat-avg" class="text-base font-bold text-slate-800">0</span></div>
            <div class="p-2.5 bg-slate-50 border rounded-lg"><span class="text-slate-500 block text-[10px]">Top Score</span><span id="stat-max" class="text-base font-bold text-teal-700">0</span></div>
            <div class="p-2.5 bg-slate-50 border rounded-lg"><span class="text-slate-500 block text-[10px]">Completed Tasks</span><span id="stat-cnt" class="text-base font-bold text-slate-700">0</span></div>
          </div>
        </div>
        <div class="card space-y-3">
          <h3 class="text-xs font-bold text-slate-800">All Submissions History (Worksheets & Homework)</h3>
          <div id="student-progress-history-list" class="space-y-2.5"></div>
        </div>
      </section>

      <!-- ================= 7. VIEW: WORKSHEET MANAGER (TEACHER) ================= -->
      <section id="view-bank-soal" class="space-y-4 hidden">
        <div class="card flex flex-wrap justify-between items-center gap-3">
          <div>
            <h2 class="text-base font-bold text-slate-900">📚 Teacher Worksheet (LKPD) Manager</h2>
            <p class="text-xs text-slate-500">Manage worksheet sessions, student instructions, work timer, session PDF materials, answer keys & keywords.</p>
          </div>
          <button type="button" onclick="openModalMeeting('lkpd')" class="btn btn-p text-xs cursor-pointer">+ <span>Create Worksheet / Session</span></button>
        </div>

        <div class="card space-y-3">
          <div class="flex flex-wrap justify-between items-center gap-3">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs font-bold">Worksheet / Session:</span>
              <select id="sel-meet-bank" onchange="renderBankQuestions('lkpd')" class="inp w-auto font-bold text-slate-700"></select>
              <button type="button" id="btn-delete-meeting" onclick="deleteSelectedMeeting('lkpd')" class="btn btn-danger text-xs cursor-pointer" title="Delete selected meeting session">🗑️ <span>Delete Session</span></button>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <button type="button" id="btn-add-session-pdf" onclick="openModalSessionPdf('lkpd')" class="btn btn-indigo text-xs cursor-pointer">📄 <span>+ Upload Material / PDF</span></button>
              <button type="button" id="btn-add-question" onclick="openModalQuestion(null, 'lkpd')" class="btn btn-teal text-xs cursor-pointer">+ <span>Add Question Item</span></button>
            </div>
          </div>

          <div id="inline-timer-bar" class="p-3 bg-amber-50/80 border border-amber-200 rounded-lg space-y-3 text-xs">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div class="flex items-center gap-2">
                <span class="font-bold text-amber-950">⏱️ Student Work Time Limit:</span>
                <span class="text-amber-800 text-[11px]">(Starts when student clicks <b>Start Working Now</b>; enter <b>0</b> for unlimited)</span>
              </div>
              <div class="flex items-center gap-2">
                <input type="number" id="inp-inline-timer" min="0" max="300" value="30" class="inp w-24 font-bold text-center text-amber-950"/>
                <span class="font-semibold text-amber-900">Minutes</span>
                <button type="button" onclick="saveInlineTimer('lkpd')" class="btn btn-amber text-xs cursor-pointer">💾 Save Timer</button>
              </div>
            </div>

            <div class="pt-2.5 border-t border-amber-200/80 space-y-1.5">
              <div class="flex items-center justify-between">
                <label class="font-bold text-amber-950">📋 Worksheet Instructions (Displayed on the instruction page before starting questions):</label>
                <button type="button" onclick="saveInlineInstructions('lkpd')" class="btn btn-teal text-xs py-1 px-3 cursor-pointer">💾 Save Instructions</button>
              </div>
              <textarea id="inp-inline-instructions" rows="4" placeholder="Write student worksheet instructions here..." class="inp resize-y"></textarea>
            </div>
          </div>
        </div>

        <div id="bank-session-materials-box"></div>
        <div id="bank-questions-list" class="space-y-3"></div>
      </section>

      <!-- ================= 7.1 VIEW: HOMEWORK MANAGER (TEACHER) ================= -->
      <section id="view-bank-homework" class="space-y-4 hidden">
        <div class="card flex flex-wrap justify-between items-center gap-3 border-indigo-200">
          <div>
            <h2 class="text-base font-bold text-slate-900">🏠 Teacher Homework Manager</h2>
            <p class="text-xs text-slate-500">Create and manage take-home assignments, instructions, time limits, supporting PDFs, and auto-graded questions.</p>
          </div>
          <button type="button" onclick="openModalMeeting('homework')" class="btn btn-indigo text-xs cursor-pointer">+ <span>Create Homework Assignment</span></button>
        </div>

        <div class="card space-y-3">
          <div class="flex flex-wrap justify-between items-center gap-3">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs font-bold">Homework Assignment:</span>
              <select id="sel-hw-bank" onchange="renderBankQuestions('homework')" class="inp w-auto font-bold text-slate-700"></select>
              <button type="button" id="btn-delete-hw" onclick="deleteSelectedMeeting('homework')" class="btn btn-danger text-xs cursor-pointer" title="Delete selected homework">🗑️ <span>Delete Homework</span></button>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <button type="button" id="btn-add-hw-pdf" onclick="openModalSessionPdf('homework')" class="btn btn-indigo text-xs cursor-pointer">📄 <span>+ Upload Material / PDF</span></button>
              <button type="button" id="btn-add-hw-question" onclick="openModalQuestion(null, 'homework')" class="btn btn-teal text-xs cursor-pointer">+ <span>Add Question Item</span></button>
            </div>
          </div>

          <div id="inline-hw-timer-bar" class="p-3 bg-indigo-50/80 border border-indigo-200 rounded-lg space-y-3 text-xs">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div class="flex items-center gap-2">
                <span class="font-bold text-indigo-950">⏱️ Homework Work Time Limit:</span>
                <span class="text-indigo-800 text-[11px]">(Starts when student clicks <b>Start Working Now</b>; enter <b>0</b> for unlimited)</span>
              </div>
              <div class="flex items-center gap-2">
                <input type="number" id="inp-inline-hw-timer" min="0" max="300" value="45" class="inp w-24 font-bold text-center text-indigo-950"/>
                <span class="font-semibold text-indigo-900">Minutes</span>
                <button type="button" onclick="saveInlineTimer('homework')" class="btn btn-indigo text-xs cursor-pointer">💾 Save Timer</button>
              </div>
            </div>

            <div class="pt-2.5 border-t border-indigo-200/80 space-y-1.5">
              <div class="flex items-center justify-between">
                <label class="font-bold text-indigo-950">📋 Homework Instructions (Displayed on the instruction page before starting questions):</label>
                <button type="button" onclick="saveInlineInstructions('homework')" class="btn btn-teal text-xs py-1 px-3 cursor-pointer">💾 Save Instructions</button>
              </div>
              <textarea id="inp-inline-hw-instructions" rows="4" placeholder="Write student homework instructions here..." class="inp resize-y"></textarea>
            </div>
          </div>
        </div>

        <div id="hw-session-materials-box"></div>
        <div id="hw-questions-list" class="space-y-3"></div>
      </section>

      <!-- ================= 8. VIEW: GRADE SUBMISSIONS ================= -->
      <section id="view-koreksi-siswa" class="space-y-4 hidden">
        <div class="card flex flex-wrap justify-between items-center gap-3">
          <div><h2 class="text-base font-bold text-slate-900">✍️ Grade Submissions</h2><p class="text-xs text-slate-500">Review student text, uploaded files, links, official answer keys, and disputes.</p></div>
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-xs font-bold">Category:</span>
            <select id="sel-cat-koreksi" onchange="onKoreksiCategoryChange()" class="inp w-auto font-bold text-slate-700">
              <option value="lkpd">📝 Worksheet (LKPD)</option>
              <option value="homework">🏠 Homework</option>
            </select>
            <span class="text-xs font-bold">Session:</span>
            <select id="sel-meet-koreksi" onchange="onKoreksiMeetingChange()" class="inp w-auto font-bold text-slate-700"></select>
          </div>
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          <div class="lg:col-span-4 card space-y-2">
            <div class="text-[11px] font-bold uppercase text-slate-400">Student Roster</div>
            <div id="koreksi-students-list" class="space-y-1 max-h-[560px] overflow-y-auto"></div>
          </div>
          <div class="lg:col-span-8 card space-y-4" id="koreksi-sheet-box"></div>
        </div>
      </section>

      <!-- ================= 9. VIEW: TEACHER LIVE & SCORE RECAP ================= -->
      <section id="view-hasil-belajar-guru" class="space-y-4 hidden">
        <!-- LIVE STUDENT ACTIVITY MONITOR -->
        <div class="card space-y-3 border-teal-200">
          <div class="flex flex-wrap justify-between items-center border-b pb-2.5 gap-2">
            <div class="flex items-center gap-2">
              <span class="relative flex h-2.5 w-2.5">
                <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                <span class="relative inline-flex rounded-full h-2.5 w-2.5 bg-emerald-500"></span>
              </span>
              <div>
                <h2 class="text-base font-bold text-slate-900">📡 Live Student Login & Task Activity</h2>
                <p class="text-xs text-slate-500">Real-time monitor of students currently logged in and working on worksheets or homework (auto-updates every 4 seconds).</p>
              </div>
            </div>
            <div class="flex items-center gap-2">
              <span id="live-last-updated" class="text-[11px] text-slate-400 font-mono">Updated: -</span>
              <button type="button" onclick="refreshLiveRecapNow()" class="btn btn-s text-xs py-1 px-2.5 cursor-pointer">🔄 Refresh</button>
            </div>
          </div>

          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
            <div class="p-2.5 rounded-lg bg-emerald-50/70 border border-emerald-200 flex items-center justify-between">
              <span class="font-semibold text-emerald-900">🟢 Online Now</span>
              <span id="live-cnt-online" class="text-base font-black text-emerald-800">0</span>
            </div>
            <div class="p-2.5 rounded-lg bg-amber-50/70 border border-amber-200 flex items-center justify-between">
              <span class="font-semibold text-amber-900">✍️ Working on Task</span>
              <span id="live-cnt-working" class="text-base font-black text-amber-800">0</span>
            </div>
            <div class="p-2.5 rounded-lg bg-teal-50/70 border border-teal-200 flex items-center justify-between">
              <span class="font-semibold text-teal-900">✅ Submitted Session</span>
              <span id="live-cnt-submitted" class="text-base font-black text-teal-800">0</span>
            </div>
            <div class="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between">
              <span class="font-semibold text-slate-600">⚫ Offline</span>
              <span id="live-cnt-offline" class="text-base font-black text-slate-700">0</span>
            </div>
          </div>

          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs">
              <thead>
                <tr class="border-b bg-slate-50 text-slate-600 font-semibold">
                  <th class="p-2">Student Name</th>
                  <th class="p-2">Username</th>
                  <th class="p-2">Class</th>
                  <th class="p-2">Connection</th>
                  <th class="p-2">Live Activity Status</th>
                  <th class="p-2">Last Active</th>
                </tr>
              </thead>
              <tbody id="live-activity-table-body" class="divide-y divide-slate-100"></tbody>
            </table>
          </div>
        </div>

        <!-- SCORE RECAP TABLE -->
        <div class="card space-y-3">
          <div class="flex flex-wrap justify-between items-center border-b pb-2 gap-2">
            <div><h2 class="text-base font-bold text-slate-900">📈 Student Score Recap</h2><p class="text-xs text-slate-500">Minimum passing criteria mastery benchmark (>= 75).</p></div>
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs font-bold">Category:</span>
              <select id="sel-cat-rekap" onchange="onRekapCategoryChange()" class="inp w-auto font-bold text-slate-700">
                <option value="lkpd">📝 Worksheet (LKPD)</option>
                <option value="homework">🏠 Homework</option>
              </select>
              <span class="text-xs font-bold">Session:</span>
              <select id="sel-filter-rekap" onchange="renderTeacherRecapTable()" class="inp w-auto font-bold text-slate-700"></select>
            </div>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs">
              <thead><tr class="border-b bg-slate-50 text-slate-600 font-semibold"><th class="p-2">Name</th><th class="p-2">Username</th><th class="p-2">Class</th><th class="p-2">Status</th><th class="p-2">Score</th><th class="p-2">Benchmark</th></tr></thead>
              <tbody id="recap-table-body" class="divide-y divide-slate-100"></tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- ================= 10. VIEW: ACCOUNT MANAGER ================= -->
      <section id="view-kelola-akun" class="space-y-4 hidden">
        <div class="card space-y-3">
          <div class="flex justify-between items-center border-b pb-2">
            <div><h3 class="text-base font-bold text-slate-900">👥 Student Account Management</h3><p class="text-xs text-slate-500">Add, edit student names, classes, or passwords.</p></div>
            <button type="button" onclick="openModalStudentAccount()" class="btn btn-p text-xs cursor-pointer">+ <span>New Account</span></button>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs">
              <thead><tr class="border-b bg-slate-50 text-slate-600 font-semibold"><th class="p-2">Username</th><th class="p-2">Name</th><th class="p-2">Class</th><th class="p-2">Password</th><th class="p-2 text-right">Action</th></tr></thead>
              <tbody id="accounts-table-body" class="divide-y divide-slate-100"></tbody>
            </table>
          </div>
        </div>
      </section>
    </main>
  </div>

  <!-- MODALS FOR TEACHER / SYSTEM -->
  <div id="modal-container" class="hidden fixed inset-0 bg-slate-900/50 backdrop-blur-sm z-50 flex items-center justify-center p-4">
    <div id="modal-box" class="bg-white rounded-xl max-w-lg w-full p-6 shadow-2xl border border-slate-200 space-y-4 max-h-[90vh] overflow-y-auto"></div>
  </div>

  <!-- IN-PAGE PDF / FILE VIEWER MODAL -->
  <div id="pdf-viewer-modal" class="hidden fixed inset-0 bg-slate-900/75 backdrop-blur-sm z-50 flex items-center justify-center p-3 md:p-6">
    <div class="bg-white rounded-2xl w-full max-w-5xl h-[90vh] flex flex-col shadow-2xl border border-slate-300 overflow-hidden">
      <div class="bg-slate-800 text-white px-4 py-3 flex items-center justify-between gap-3 shrink-0">
        <div class="flex items-center gap-2 truncate">
          <span class="text-base">📄</span>
          <span id="pdf-viewer-title" class="font-bold text-xs md:text-sm truncate">Document Viewer</span>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <a id="pdf-viewer-newtab" href="#" target="_blank" rel="noopener noreferrer" class="btn btn-teal text-xs py-1 px-3">Open New Tab ↗</a>
          <a id="pdf-viewer-download" href="#" download class="btn btn-s text-xs py-1 px-3">Download ⬇️</a>
          <button type="button" onclick="closePdfViewer()" class="px-2.5 py-1 rounded-lg bg-slate-700 hover:bg-rose-600 text-white font-bold text-xs cursor-pointer">✕ Close</button>
        </div>
      </div>
      <div id="pdf-viewer-body" class="flex-1 bg-slate-200 relative overflow-hidden flex items-center justify-center"></div>
    </div>
  </div>

  <!-- TOAST NOTIFICATION -->
  <div id="toast-box" class="hidden fixed bottom-4 right-4 z-50 bg-slate-900 text-white px-4 py-3 rounded-xl shadow-lg border border-slate-700 text-xs max-w-sm"></div>

  <script>
    const $ = id => document.getElementById(id);
    const show = (id, b = true) => $(id)?.classList.toggle('hidden', !b);

    function showToast(msg, title = 'Info', icon = 'ℹ️', isConfirm = false, onConfirm = null) {
      if (isConfirm) {
        if (confirm(`${title}\n\n${msg}`) && onConfirm) onConfirm();
        return;
      }
      const box = $('toast-box');
      if (!box) return;
      box.innerHTML = `<div class="font-bold flex items-center gap-1.5">${icon} ${title}</div><div class="text-slate-300 mt-0.5">${msg}</div>`;
      show('toast-box', true);
      setTimeout(() => show('toast-box', false), 4000);
    }

    function normalizeUrl(rawUrl) {
      if (!rawUrl) return '';
      const trimmed = rawUrl.trim();
      if (!trimmed) return '';
      if (trimmed.startsWith('/uploads/') || trimmed.startsWith('http://') || trimmed.startsWith('https://')) {
        return trimmed;
      }
      return 'https://' + trimmed;
    }

    function escapeHtml(str) {
      if (!str) return '';
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }

    // Format question text so line breaks & sub-questions (a., b., c., d.) appear neatly on separate lines
    function formatQuestionText(rawText) {
      if (!rawText) return '';
      let safe = escapeHtml(String(rawText).trim());

      // Auto-break inline sub-questions like " a. ", " b. ", " c. ", " d. " onto new indented lines
      safe = safe.replace(/([.!?])\s+([a-zA-Z]\.)\s+/g, '$1\n   $2 ');

      // Format lines starting with a., b., c., d. cleanly with spacing
      const lines = safe.split(/\r?\n/);
      return lines.map(line => {
        const trimmed = line.trim();
        if (/^[a-zA-Z]\.\s+/.test(trimmed)) {
          return `<div class="pl-4 mt-1 flex items-start gap-1.5"><span class="font-bold text-teal-800 shrink-0">${trimmed.slice(0, 2)}</span><span>${trimmed.slice(2).trim()}</span></div>`;
        }
        return trimmed ? `<div class="leading-relaxed">${trimmed}</div>` : `<div class="h-1.5"></div>`;
      }).join('');
    }

    // =========================================================================
    // DETERMINISTIC SHUFFLE PER STUDENT (RANDOMIZES QUESTION & OPTION ORDER)
    // =========================================================================
    function hashSeed(str) {
      let h = 2166136261 >>> 0;
      for (let i = 0; i < str.length; i++) {
        h ^= str.charCodeAt(i);
        h = Math.imul(h, 16777619);
      }
      return h >>> 0;
    }

    function seededShuffle(array, seedStr) {
      const arr = array.slice();
      let seed = hashSeed(seedStr);
      const rand = () => {
        seed = (seed + 0x6D2B79F5) >>> 0;
        let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
      };
      for (let i = arr.length - 1; i > 0; i--) {
        const j = Math.floor(rand() * (i + 1));
        [arr[i], arr[j]] = [arr[j], arr[i]];
      }
      return arr;
    }

    function getShuffledQuestionsForStudent(studentId, meet) {
      if (!meet || !Array.isArray(meet.questions)) return [];
      const baseSeed = `${studentId || 'guest'}::${meet.id}`;
      const shuffledQs = seededShuffle(meet.questions, `${baseSeed}::questions`);

      return shuffledQs.map(q => {
        if (q.type === 'pg' && Array.isArray(q.options)) {
          const indexedOpts = q.options.map((text, origIdx) => ({ text, origIdx }));
          const shuffledOpts = seededShuffle(indexedOpts, `${baseSeed}::opts::${q.id}`);
          return { ...q, shuffledOptions: shuffledOpts };
        }
        return { ...q };
      });
    }

    async function checkFileExists(url) {
      if (!url || !url.startsWith('/uploads/')) return true;
      try {
        const res = await fetch('/api/check-file?url=' + encodeURIComponent(url));
        const data = await res.json();
        return !!data.exists;
      } catch (e) {
        return false;
      }
    }

    async function openPdfViewer(url, title = 'PDF Document') {
      const cleanUrl = normalizeUrl(url);
      if (!cleanUrl) return;

      $('pdf-viewer-title').innerText = title;
      $('pdf-viewer-newtab').href = cleanUrl;
      $('pdf-viewer-download').href = cleanUrl;

      const body = $('pdf-viewer-body');
      body.innerHTML = `<div class="text-xs font-semibold text-slate-600">Loading document...</div>`;
      show('pdf-viewer-modal', true);

      if (cleanUrl.startsWith('/uploads/')) {
        const exists = await checkFileExists(cleanUrl);
        if (!exists) {
          body.innerHTML = `
            <div class="bg-white p-6 rounded-xl border border-rose-200 max-w-md text-center space-y-2.5 shadow">
              <div class="text-3xl">⚠️</div>
              <div class="font-bold text-rose-800 text-sm">PDF File Not Found in Server Uploads Folder</div>
              <p class="text-xs text-slate-600 leading-relaxed">
                The file <b>${title}</b> is from an older session or has not been uploaded to the server's <code>uploads/</code> folder yet.
              </p>
              <p class="text-xs text-teal-800 font-semibold">
                Solution: Sign in as <b>Teacher</b>, click <b>Edit</b> on the related item, re-select the PDF file, and click <b>Save</b>.
              </p>
            </div>
          `;
          return;
        }
      }

      const isImg = /\.(png|jpe?g|gif|webp|svg)$/i.test(cleanUrl);
      if (isImg) {
        body.innerHTML = `<img src="${cleanUrl}" alt="${title}" class="max-w-full max-h-full object-contain p-4"/>`;
      } else {
        body.innerHTML = `
          <object data="${cleanUrl}" type="application/pdf" class="w-full h-full bg-white">
            <iframe src="${cleanUrl}" class="w-full h-full border-0 bg-white" title="${title}"></iframe>
          </object>
        `;
      }
    }

    function closePdfViewer() {
      show('pdf-viewer-modal', false);
      $('pdf-viewer-body').innerHTML = '';
    }

    const DEFAULT_INSTRUCTIONS = `1. Read every question and supporting material carefully before answering.
2. Prepare stationery and scratch paper to calculate scale ratios and unit conversions (cm to m or km).
3. The work timer will start immediately after you click the "Start Working Now" button.
4. You only have 1 (one) submission attempt. Make sure all answers are completed before clicking Submit.`;

    const INIT_STUDENTS = [
      { id: 'std-1', username: 'student1', password: '123', name: 'Student One', classGroup: 'Grade 7-A' },
      { id: 'std-2', username: 'student2', password: '123', name: 'Student Two', classGroup: 'Grade 7-A' }
    ];

    const INIT_MATERI = [
      {
        id: 'm-1',
        title: 'Introduction to Scale & Map Ratios',
        category: 'Basic Concepts',
        formula: 'Scale = Map Distance (MD) : Actual Distance (AD)',
        content: 'Scale is the ratio between the distance on a map or drawing (MD) and the actual distance (AD) in reality, converted to the same unit (centimeters).',
        attachmentUrl: '', attachmentName: '', linkUrl: ''
      },
      {
        id: 'm-2',
        title: 'Calculating Miniature Models',
        category: 'Practical Application',
        formula: 'Model Size = Real Size ÷ Scale Factor (n)',
        content: 'When creating architectural or vehicle models, divide the real-world dimension by the scale factor to determine miniature dimensions.',
        attachmentUrl: '', attachmentName: '', linkUrl: ''
      }
    ];

    const INIT_MEETINGS = [
      {
        id: 'meet-1',
        title: 'Session 1: Map Scales & Unit Conversions',
        description: 'Understanding MD, AD, and cm-to-km conversions with instant auto-grading.',
        instructions: DEFAULT_INSTRUCTIONS,
        timeLimit: 30,
        materials: [],
        questions: [
          {
            id: 'q-1', type: 'pg',
            question: 'The distance between town A and town B on a map with a scale of 1 : 500,000 is 4 cm. What is the actual distance?',
            options: ['20 km', '25 km', '2 km', '200 km'], correct: 0, maxPoints: 25,
            explanation: '4 × 500,000 cm = 2,000,000 cm = 20 km.',
            keywords: ['20 km', '20km'], attachmentUrl: '', attachmentName: '', linkUrl: ''
          },
          {
            id: 'q-2', type: 'pg',
            question: 'The actual distance between two piers is 45 km. If drawn with a scale of 1 : 1,500,000, what is the map distance?',
            options: ['2 cm', '3 cm', '4 cm', '5 cm'], correct: 1, maxPoints: 25,
            explanation: '4,500,000 cm ÷ 1,500,000 = 3 cm.',
            keywords: ['3 cm', '3cm'], attachmentUrl: '', attachmentName: '', linkUrl: ''
          },
          {
            id: 'q-3', type: 'pg',
            question: 'The distance between two islands on a map is 8 cm, while the actual distance is 96 km. What is the map scale?',
            options: ['1 : 1,200,000', '1 : 1,500,000', '1 : 800,000', '1 : 2,000,000'], correct: 0, maxPoints: 25,
            explanation: '9,600,000 cm ÷ 8 cm = 1,200,000.',
            keywords: ['1,200,000', '1200000'], attachmentUrl: '', attachmentName: '', linkUrl: ''
          },
          {
            id: 'q-4', type: 'essay',
            question: 'An office floor plan has a scale of 1 : 200 with a length of 5 cm and a width of 3 cm. Write down the steps to find the actual area in square meters (or upload your calculation file/link)!',
            maxPoints: 25,
            explanation: 'Actual length = 5 × 200 cm = 10 m. Actual width = 3 × 200 cm = 6 m. Area = 10 m × 6 m = 60 m².',
            keywords: ['10m', '6m', '60', 'area'],
            attachmentUrl: '', attachmentName: '', linkUrl: ''
          }
        ]
      }
    ];

    const INIT_HOMEWORKS = [
      {
        id: 'hw-1',
        title: 'Homework 1: Home Floor Plan & Miniature Scale Project',
        description: 'Take-home assignment on calculating room areas from architectural plans and miniature ratios.',
        instructions: DEFAULT_INSTRUCTIONS,
        timeLimit: 45,
        materials: [],
        questions: [
          {
            id: 'hwq-1', type: 'pg',
            question: 'A bedroom on a house floor plan with a scale of 1 : 150 measures 4 cm by 3 cm. What is the actual floor area of the bedroom?',
            options: ['27 m²', '18 m²', '36 m²', '45 m²'], correct: 0, maxPoints: 50,
            explanation: 'Actual length = 4 × 150 cm = 6 m. Actual width = 3 × 150 cm = 4.5 m. Area = 6 m × 4.5 m = 27 m².',
            keywords: ['27 m²', '27'], attachmentUrl: '', attachmentName: '', linkUrl: ''
          },
          {
            id: 'hwq-2', type: 'essay',
            question: 'A miniature train has a length of 24 cm built at a scale of 1 : 80. Calculate the real train length in meters and show your steps!',
            maxPoints: 50,
            explanation: 'Real length = 24 cm × 80 = 1,920 cm = 19.2 meters.',
            keywords: ['19.2', '1920'], attachmentUrl: '', attachmentName: '', linkUrl: ''
          }
        ]
      }
    ];

    const INIT_SUBMISSIONS = [];

    const loadData = (k, f) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : f; } catch(e){ return f; } };
    let students = loadData('scaleton_s', INIT_STUDENTS);
    let materiList = loadData('scaleton_m', INIT_MATERI);
    let meetings = loadData('scaleton_mt', INIT_MEETINGS);
    let homeworks = loadData('scaleton_hw', INIT_HOMEWORKS);
    let submissions = loadData('scaleton_sub', INIT_SUBMISSIONS);

    let currentUser = null, currentRole = 'siswa', activeGradingStudentId = null;
    let quizTimerInterval = null;
    let activeQuizMeetingId = null;
    let activeQuizCategory = null; // 'lkpd' or 'homework'
    let activeNavKey = 'eksplorasi';

    // Live presence intervals
    let studentHeartbeatInterval = null;
    let teacherLivePollInterval = null;
    let livePresenceMap = {};
    let taskWorkStartedAt = '';

    // Student task flow stages: 'list' -> 'instruction' -> 'work'
    let studentLkpdStage = 'list';
    let selectedLkpdMeetingId = null;

    let studentHwStage = 'list';
    let selectedHwMeetingId = null;

    function getTaskList(category) {
      return category === 'homework' ? homeworks : meetings;
    }

    function getTaskCategoryLabel(category) {
      return category === 'homework' ? 'Homework' : 'Worksheet';
    }

    // =========================================================================
    // LIVE HEARTBEAT (STUDENT) & LIVE MONITORING (TEACHER)
    // =========================================================================
    function getStudentLiveStatusPayload() {
      if (!currentUser || currentRole !== 'siswa') return null;

      let status = 'online';
      let meetingId = '';
      let meetingTitle = '';

      if (activeNavKey === 'pengerjaan-soal') {
        if (studentLkpdStage === 'work' && selectedLkpdMeetingId) {
          const m = meetings.find(x => x.id === selectedLkpdMeetingId);
          status = 'working_lkpd';
          meetingId = selectedLkpdMeetingId;
          meetingTitle = m ? m.title : selectedLkpdMeetingId;
        } else if (studentLkpdStage === 'instruction' && selectedLkpdMeetingId) {
          const m = meetings.find(x => x.id === selectedLkpdMeetingId);
          status = 'reading_lkpd_instructions';
          meetingId = selectedLkpdMeetingId;
          meetingTitle = m ? m.title : selectedLkpdMeetingId;
        } else {
          status = 'online';
          meetingTitle = 'Worksheet List';
        }
      } else if (activeNavKey === 'homework-siswa') {
        if (studentHwStage === 'work' && selectedHwMeetingId) {
          const m = homeworks.find(x => x.id === selectedHwMeetingId);
          status = 'working_homework';
          meetingId = selectedHwMeetingId;
          meetingTitle = m ? m.title : selectedHwMeetingId;
        } else if (studentHwStage === 'instruction' && selectedHwMeetingId) {
          const m = homeworks.find(x => x.id === selectedHwMeetingId);
          status = 'reading_hw_instructions';
          meetingId = selectedHwMeetingId;
          meetingTitle = m ? m.title : selectedHwMeetingId;
        } else {
          status = 'online';
          meetingTitle = 'Homework List';
        }
      } else {
        const pageLabels = {
          'eksplorasi': 'Exploration Lab',
          'materi': 'Learning Modules',
          'hasil-belajar-siswa': 'Exercise Result',
          'my-progress': 'My Progress'
        };
        status = 'online';
        meetingTitle = pageLabels[activeNavKey] || 'Dashboard';
      }

      return {
        studentId: currentUser.id,
        name: currentUser.name,
        username: currentUser.username,
        classGroup: currentUser.classGroup || 'Grade 7',
        status,
        meetingId,
        meetingTitle,
        startedAt: (status === 'working_lkpd' || status === 'working_homework') ? taskWorkStartedAt : ''
      };
    }

    async function sendStudentHeartbeat() {
      const payload = getStudentLiveStatusPayload();
      if (!payload) return;
      try {
        await fetch('/api/heartbeat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
      } catch (e) {}
    }

    async function sendStudentOffline() {
      if (!currentUser || currentRole !== 'siswa') return;
      try {
        await fetch('/api/heartbeat/offline', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ studentId: currentUser.id }),
          keepalive: true
        });
      } catch (e) {}
    }

    function startStudentHeartbeat() {
      stopStudentHeartbeat();
      sendStudentHeartbeat();
      studentHeartbeatInterval = setInterval(sendStudentHeartbeat, 4000);
    }

    function stopStudentHeartbeat() {
      if (studentHeartbeatInterval) {
        clearInterval(studentHeartbeatInterval);
        studentHeartbeatInterval = null;
      }
    }

    async function fetchLivePresence() {
      try {
        const res = await fetch('/api/live-status');
        const data = await res.json();
        if (data && data.presence) {
          livePresenceMap = data.presence;
        }
      } catch (e) {}
    }

    function startTeacherLivePolling() {
      stopTeacherLivePolling();
      refreshLiveRecapNow();
      teacherLivePollInterval = setInterval(() => {
        if (currentRole === 'guru' && activeNavKey === 'hasil-belajar-guru') {
          refreshLiveRecapNow();
        }
      }, 4000);
    }

    function stopTeacherLivePolling() {
      if (teacherLivePollInterval) {
        clearInterval(teacherLivePollInterval);
        teacherLivePollInterval = null;
      }
    }

    async function refreshLiveRecapNow() {
      await syncFromServer();
      await fetchLivePresence();
      renderLiveActivityTable();
      renderTeacherRecapTable();
      const lbl = $('live-last-updated');
      if (lbl) {
        const now = new Date();
        lbl.innerText = 'Updated: ' + now.toLocaleTimeString('en-US', { hour12: false });
      }
    }

    function renderLiveActivityTable() {
      const tbody = $('live-activity-table-body');
      if (!tbody) return;

      const selectedMeetId = $('sel-filter-rekap') ? $('sel-filter-rekap').value : '';
      let onlineCount = 0;
      let workingCount = 0;
      let submittedCount = 0;
      let offlineCount = 0;

      const rowsHtml = students.map(s => {
        const p = livePresenceMap[s.id];
        const isOnline = !!(p && p.online);
        const subForSelected = selectedMeetId
          ? submissions.find(x => x.studentId === s.id && x.meetingId === selectedMeetId)
          : null;

        if (isOnline) onlineCount++;
        else offlineCount++;

        const isWorkingNow = isOnline && (p.status === 'working_lkpd' || p.status === 'working_homework');
        if (isWorkingNow) workingCount++;
        if (subForSelected) submittedCount++;

        let connBadge = '';
        if (isOnline) {
          connBadge = `<span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800"><span class="w-1.5 h-1.5 rounded-full bg-emerald-600"></span>Online</span>`;
        } else {
          connBadge = `<span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-500"><span class="w-1.5 h-1.5 rounded-full bg-slate-400"></span>Offline</span>`;
        }

        let activityHtml = '';
        if (isOnline && p.status === 'working_lkpd') {
          activityHtml = `
            <div class="inline-flex flex-wrap items-center gap-1.5 px-2.5 py-1 rounded-lg bg-amber-100 border border-amber-300 text-amber-950 font-bold text-[11px]">
              <span>✍️ Working on Worksheet:</span>
              <span class="underline">${escapeHtml(p.meetingTitle || 'Worksheet')}</span>
              ${p.startedAt ? `<span class="text-[10px] font-normal text-amber-800">(Started ${escapeHtml(p.startedAt)})</span>` : ''}
            </div>
          `;
        } else if (isOnline && p.status === 'working_homework') {
          activityHtml = `
            <div class="inline-flex flex-wrap items-center gap-1.5 px-2.5 py-1 rounded-lg bg-indigo-100 border border-indigo-300 text-indigo-950 font-bold text-[11px]">
              <span>🏠 Working on Homework:</span>
              <span class="underline">${escapeHtml(p.meetingTitle || 'Homework')}</span>
              ${p.startedAt ? `<span class="text-[10px] font-normal text-indigo-800">(Started ${escapeHtml(p.startedAt)})</span>` : ''}
            </div>
          `;
        } else if (isOnline && (p.status === 'reading_lkpd_instructions' || p.status === 'reading_hw_instructions')) {
          activityHtml = `
            <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-blue-50 border border-blue-200 text-blue-900 font-semibold text-[11px]">
              📋 Reading Instructions: ${escapeHtml(p.meetingTitle || 'Task')}
            </span>
          `;
        } else if (subForSelected) {
          activityHtml = `
            <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-teal-50 border border-teal-200 text-teal-900 font-semibold text-[11px]">
              ✅ Submitted Selected Task (${subForSelected.score} Pts)
            </span>
          `;
        } else if (isOnline) {
          activityHtml = `
            <span class="text-slate-600 text-[11px]">
              Viewing <b>${escapeHtml(p.meetingTitle || 'Dashboard')}</b>
            </span>
          `;
        } else {
          activityHtml = `<span class="text-slate-400 italic text-[11px]">Not logged in</span>`;
        }

        const lastActiveText = p && p.lastSeenText
          ? (isOnline ? 'Just now' : p.lastSeenText)
          : '-';

        return `
          <tr class="hover:bg-slate-50 ${isWorkingNow ? 'bg-amber-50/30' : ''}">
            <td class="p-2 font-bold text-slate-900">${escapeHtml(s.name)}</td>
            <td class="p-2 font-mono text-slate-500">@${escapeHtml(s.username)}</td>
            <td class="p-2">${escapeHtml(s.classGroup)}</td>
            <td class="p-2">${connBadge}</td>
            <td class="p-2">${activityHtml}</td>
            <td class="p-2 text-slate-500 font-mono text-[11px]">${escapeHtml(lastActiveText)}</td>
          </tr>
        `;
      }).join('');

      if ($('live-cnt-online')) $('live-cnt-online').innerText = onlineCount;
      if ($('live-cnt-working')) $('live-cnt-working').innerText = workingCount;
      if ($('live-cnt-submitted')) $('live-cnt-submitted').innerText = submittedCount;
      if ($('live-cnt-offline')) $('live-cnt-offline').innerText = offlineCount;

      tbody.innerHTML = rowsHtml || `<tr><td colspan="6" class="p-4 text-center text-slate-400">No student accounts registered.</td></tr>`;
    }

    function clearLoginInputs() {
      ['auth-s-u', 'auth-s-p', 'auth-g-u', 'auth-g-p'].forEach(id => {
        if ($(id)) $(id).value = '';
      });
    }

    function stopQuizTimer() {
      if (quizTimerInterval) {
        clearInterval(quizTimerInterval);
        quizTimerInterval = null;
      }
      activeQuizMeetingId = null;
      activeQuizCategory = null;
      show('student-timer-box', false);
      show('student-hw-timer-box', false);
    }

    async function uploadFileToServer(fileObj) {
      if (!fileObj || fileObj.size === 0) return null;
      const fd = new FormData();
      fd.append('file', fileObj);
      try {
        const res = await fetch('/api/upload', { method: 'POST', body: fd });
        const data = await res.json();
        if (data.status === 'ok' && data.url) {
          return data;
        } else {
          showToast(data.message || 'Failed to upload file to server.', 'Upload Failed', '❌');
        }
      } catch (err) {
        console.error('Upload error:', err);
        showToast('Connection failed while uploading file.', 'Upload Error', '❌');
      }
      return null;
    }

    function formatAttachmentHtml(url, name, linkUrl, labelPrefix = 'Reference', editCallbackStr = '') {
      let html = '';
      if (url) {
        const displayName = name || url.split('/').pop();
        const safeTitle = displayName.replace(/'/g, "\\'").replace(/"/g, '&quot;');
        const safeUrl = url.replace(/'/g, "\\'");
        const uid = 'att-' + Math.random().toString(36).slice(2, 9);
        const isImg = /\.(png|jpe?g|gif|webp|svg)$/i.test(url);
        const isPdf = /\.pdf$/i.test(url);

        html += `<div id="${uid}" class="mt-1.5 p-2.5 bg-blue-50/80 border border-blue-200 rounded-lg space-y-1.5">
          <div class="flex flex-wrap items-center justify-between gap-2 text-[11px]">
            <span class="font-semibold text-blue-900 truncate">${isPdf ? '📄' : '📎'} ${labelPrefix} File: ${displayName}</span>
            <div class="flex items-center gap-2 shrink-0">
              <button type="button" onclick="openPdfViewer('${safeUrl}', '${safeTitle}')" class="px-2.5 py-1 rounded bg-teal-700 hover:bg-teal-800 text-white font-bold cursor-pointer">
                ${isPdf ? '📖 View PDF' : '👁️ View File'}
              </button>
              <a href="${url}" target="_blank" rel="noopener noreferrer" class="text-teal-800 font-bold underline">New Tab ↗</a>
            </div>
          </div>
          <div id="${uid}-warn" class="hidden p-2 bg-rose-50 border border-rose-200 rounded text-[11px] text-rose-800 flex flex-wrap items-center justify-between gap-2">
            <span>⚠️ File not found in server's <code>uploads/</code> folder.</span>
            ${editCallbackStr ? `<button type="button" onclick="${editCallbackStr}" class="px-2 py-0.5 bg-rose-700 text-white rounded font-bold cursor-pointer">📤 Re-upload PDF</button>` : ''}
          </div>
          ${isImg ? `<img src="${url}" alt="Attachment" onclick="openPdfViewer('${safeUrl}', '${safeTitle}')" class="max-h-44 rounded border border-blue-200 object-contain bg-white cursor-pointer"/>` : ''}
        </div>`;

        if (url.startsWith('/uploads/')) {
          setTimeout(async () => {
            const ok = await checkFileExists(url);
            if (!ok) show(`${uid}-warn`, true);
          }, 50);
        }
      }
      if (linkUrl) {
        const fixedLink = normalizeUrl(linkUrl);
        html += `<div class="mt-1.5 p-2.5 bg-indigo-50/80 border border-indigo-200 rounded-lg flex flex-wrap items-center justify-between gap-2 text-[11px]">
          <span class="font-semibold text-indigo-900 truncate">🔗 ${labelPrefix} Link: <a href="${fixedLink}" target="_blank" rel="noopener noreferrer" class="underline">${fixedLink}</a></span>
          <a href="${fixedLink}" target="_blank" rel="noopener noreferrer" class="px-2.5 py-1 rounded bg-indigo-700 hover:bg-indigo-800 text-white font-bold shrink-0">Visit Link ↗</a>
        </div>`;
      }
      return html;
    }

    async function saveAll() {
      try {
        localStorage.setItem('scaleton_s', JSON.stringify(students));
        localStorage.setItem('scaleton_m', JSON.stringify(materiList));
        localStorage.setItem('scaleton_mt', JSON.stringify(meetings));
        localStorage.setItem('scaleton_hw', JSON.stringify(homeworks));
        localStorage.setItem('scaleton_sub', JSON.stringify(submissions));
      } catch(e){}
      try {
        await fetch('/api/state', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ students, materiList, meetings, homeworks, submissions })
        });
      } catch(e){}
    }

    async function syncFromServer() {
      try {
        const res = await fetch('/api/state');
        const data = await res.json();
        if (data && Object.keys(data).length > 0) {
          if (data.students) { students = data.students; localStorage.setItem('scaleton_s', JSON.stringify(students)); }
          if (data.materiList) { materiList = data.materiList; localStorage.setItem('scaleton_m', JSON.stringify(materiList)); }
          if (data.meetings) { meetings = data.meetings; localStorage.setItem('scaleton_mt', JSON.stringify(meetings)); }
          if (data.homeworks) { homeworks = data.homeworks; localStorage.setItem('scaleton_hw', JSON.stringify(homeworks)); }
          if (data.submissions) { submissions = data.submissions; localStorage.setItem('scaleton_sub', JSON.stringify(submissions)); }
        }
      } catch(e){}
    }

    function switchLoginRole(r) {
      show('login-alert', false);
      clearLoginInputs();
      show('form-auth-s', r === 'siswa');
      show('form-auth-g', r === 'guru');
      $('tab-login-s').className = r === 'siswa' ? "flex-1 py-1.5 rounded-lg text-xs font-bold bg-white text-slate-800 shadow-sm border border-slate-200 cursor-pointer" : "flex-1 py-1.5 rounded-lg text-xs font-bold text-slate-500 cursor-pointer";
      $('tab-login-g').className = r === 'guru' ? "flex-1 py-1.5 rounded-lg text-xs font-bold bg-white text-teal-800 shadow-sm border border-slate-200 cursor-pointer" : "flex-1 py-1.5 rounded-lg text-xs font-bold text-slate-500 cursor-pointer";
    }

    async function loginSiswa(e) {
      e.preventDefault();
      await syncFromServer();
      const u = $('auth-s-u').value.trim().toLowerCase(), p = $('auth-s-p').value.trim();
      const s = students.find(x => x.username.toLowerCase() === u);
      if (!s || s.password !== p) {
        $('login-alert').innerText = !s ? `Student '${u}' not found!` : 'Incorrect student password!';
        show('login-alert', true); return;
      }
      currentUser = s; currentRole = 'siswa';
      studentLkpdStage = 'list';
      selectedLkpdMeetingId = null;
      studentHwStage = 'list';
      selectedHwMeetingId = null;
      taskWorkStartedAt = '';
      await launchDashboard();
    }

    async function loginGuru(e) {
      e.preventDefault();
      await syncFromServer();
      const u = $('auth-g-u').value.trim().toLowerCase(), p = $('auth-g-p').value.trim();
      if ((u === 'teacher' || u === 'guru') && (p === 'teacher123' || p === 'guru123')) {
        currentUser = { name: 'Teacher Instructor', role: 'guru', username: 'teacher' };
        currentRole = 'guru'; await launchDashboard();
      } else {
        $('login-alert').innerText = 'Incorrect Teacher credentials!';
        show('login-alert', true);
      }
    }

    async function logout() {
      if (currentRole === 'siswa') {
        await sendStudentOffline();
      }
      stopStudentHeartbeat();
      stopTeacherLivePolling();
      stopQuizTimer();
      currentUser = null;
      studentLkpdStage = 'list';
      selectedLkpdMeetingId = null;
      studentHwStage = 'list';
      selectedHwMeetingId = null;
      taskWorkStartedAt = '';
      clearLoginInputs();
      show('login-alert', false);
      show('main-app', false);
      show('login-screen', true);
    }

    window.addEventListener('beforeunload', () => {
      if (currentUser && currentRole === 'siswa') {
        navigator.sendBeacon('/api/heartbeat/offline', JSON.stringify({ studentId: currentUser.id }));
      }
    });

    async function launchDashboard() {
      await syncFromServer();
      show('login-screen', false);
      show('main-app', true);
      $('side-name').innerText = currentUser.name;
      const isG = currentRole === 'guru';
      $('side-avatar').innerText = isG ? '👩‍🏫' : '🧑‍🎓';
      $('side-role').innerText = isG ? 'Teacher' : (currentUser.classGroup || 'Grade 7');
      show('nav-g', isG); show('nav-s', !isG); show('btn-guru-add-mat', isG);

      drawMapLab(); drawModelLab(); drawFloorLab();
      renderMateriCards(); populateSelects(); renderAccountsTable();

      if (isG) {
        stopStudentHeartbeat();
        startTeacherLivePolling();
        await navTo('materi');
      } else {
        stopTeacherLivePolling();
        startStudentHeartbeat();
        await navTo('eksplorasi');
      }
    }

    async function navTo(key) {
      if (key !== 'pengerjaan-soal' && key !== 'homework-siswa') {
        stopQuizTimer();
      }
      activeNavKey = key;
      await syncFromServer();
      [
        'eksplorasi','materi','pengerjaan-soal','homework-siswa',
        'hasil-belajar-siswa','my-progress','bank-soal','bank-homework',
        'koreksi-siswa','hasil-belajar-guru','kelola-akun'
      ].forEach(v => show(`view-${v}`, v === key));

      document.querySelectorAll('.nav-btn').forEach(b => b.className = "nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800 cursor-pointer");

      const bId = currentRole === 'siswa'
        ? {
            'eksplorasi': 'btn-s-eksplorasi',
            'materi': 'btn-s-materi',
            'pengerjaan-soal': 'btn-s-soal',
            'homework-siswa': 'btn-s-homework',
            'hasil-belajar-siswa': 'btn-s-hasil',
            'my-progress': 'btn-s-progress'
          }[key]
        : {
            'materi': 'btn-g-materi',
            'eksplorasi': 'btn-g-eksplorasi',
            'bank-soal': 'btn-g-bank',
            'bank-homework': 'btn-g-homework',
            'koreksi-siswa': 'btn-g-koreksi',
            'hasil-belajar-guru': 'btn-g-hasil',
            'kelola-akun': 'btn-g-akun'
          }[key];
      if ($(bId)) $(bId).className = "nav-btn w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-white bg-slate-700 shadow-sm cursor-pointer";

      if (currentRole === 'siswa') {
        sendStudentHeartbeat();
      }

      if (key === 'materi') renderMateriCards();
      if (key === 'pengerjaan-soal') {
        if (activeQuizCategory !== 'lkpd') {
          stopQuizTimer();
          studentLkpdStage = 'list';
          selectedLkpdMeetingId = null;
        }
        renderStudentTaskView('lkpd');
      }
      if (key === 'homework-siswa') {
        if (activeQuizCategory !== 'homework') {
          stopQuizTimer();
          studentHwStage = 'list';
          selectedHwMeetingId = null;
        }
        renderStudentTaskView('homework');
      }
      if (key === 'hasil-belajar-siswa') { populateSelectsResult(); renderStudentResults(); }
      if (key === 'my-progress') renderMyProgressView();
      if (key === 'bank-soal') { populateSelects(); renderBankQuestions('lkpd'); }
      if (key === 'bank-homework') { populateSelects(); renderBankQuestions('homework'); }
      if (key === 'koreksi-siswa') { populateSelects(); renderKoreksiView(); }
      if (key === 'hasil-belajar-guru') {
        populateSelects();
        await refreshLiveRecapNow();
      }
      if (key === 'kelola-akun') renderAccountsTable();
    }

    function switchLabTab(t) {
      ['map','mod','fl'].forEach(s => {
        show(`sublab-${s}`, s === t);
        $(`t-${s}`).className = s === t ? "px-3 py-1.5 rounded bg-white text-slate-800 shadow-sm cursor-pointer" : "px-3 py-1.5 rounded text-slate-600 cursor-pointer";
      });
    }

    function drawMapLab() {
      const scale = +$('map-range-scale').value;
      const jp = +$('map-range-jp').value;
      const jsCm = jp * scale;
      const jsKm = jsCm / 100000;

      $('map-txt-scale').innerText = `1 : ${scale.toLocaleString()}`;
      $('map-txt-jp').innerText = `${jp} cm`;
      $('map-f-jp').innerText = jp;
      $('map-f-scale').innerText = scale.toLocaleString();
      $('map-f-cm').innerText = jsCm.toLocaleString();
      $('map-txt-js').innerText = `${jsKm.toFixed(2)}`;
      $('map-bar-lbl').innerText = `1 cm = ${(scale/100000).toFixed(1)} km`;

      const hours = jsKm / 60;
      const totalMin = Math.round(hours * 60);
      const h = Math.floor(totalMin / 60), m = totalMin % 60;
      $('map-txt-time').innerText = h > 0 ? `${h} hrs ${m} mins` : `${m} minutes`;

      const gas = (jsKm / 12).toFixed(1);
      $('map-txt-gas').innerText = `${gas} Liters`;

      const pxScale = 16;
      const lineLen = Math.min(360, jp * pxScale);
      const startX = 60, y = 130, endX = startX + lineLen;
      const carX = startX + (lineLen * 0.5);

      $('svg-map').innerHTML = `
        <rect width="100%" height="100%" fill="#f8fafc" rx="8" stroke="#e2e8f0"/>
        <line x1="${startX}" y1="${y}" x2="${endX}" y2="${y}" stroke="#0f766e" stroke-width="8" stroke-linecap="round"/>
        <line x1="${startX}" y1="${y}" x2="${endX}" y2="${y}" stroke="#ccfbf1" stroke-width="2" stroke-dasharray="6"/>
        <circle cx="${startX + (endX-startX)*0.25}" cy="${y}" r="4" fill="#ffffff"/>
        <circle cx="${startX + (endX-startX)*0.75}" cy="${y}" r="4" fill="#ffffff"/>
        <circle cx="${startX}" cy="${y}" r="10" fill="#0f766e"/>
        <text x="${startX}" y="${y - 20}" font-size="11" font-weight="bold" fill="#0f766e" text-anchor="middle">📍 Origin (A)</text>
        <g transform="translate(${carX - 16}, ${y - 22})">
          <rect width="32" height="16" rx="4" fill="#d97706"/>
          <circle cx="8" cy="18" r="4" fill="#1e293b"/>
          <circle cx="24" cy="18" r="4" fill="#1e293b"/>
        </g>
        <circle cx="${endX}" cy="${y}" r="10" fill="#e11d48"/>
        <text x="${endX}" y="${y - 20}" font-size="11" font-weight="bold" fill="#e11d48" text-anchor="middle">🏁 Destination (B)</text>
        <rect x="${(startX + endX)/2 - 70}" y="${y + 25}" width="140" height="24" rx="4" fill="#ffffff" stroke="#cbd5e1"/>
        <text x="${(startX + endX)/2}" y="${y + 41}" font-size="11" font-weight="bold" fill="#334155" text-anchor="middle">MD: ${jp} cm (AD: ${jsKm.toFixed(1)} km)</text>
      `;
    }

    function drawModelLab() {
      const realCm = +$('mod-sel-obj').value;
      const scale = +$('mod-range-scale').value;
      const modelCm = realCm / scale;

      $('mod-txt-scale').innerText = `1 : ${scale}`;
      $('mod-f-real').innerText = realCm.toLocaleString();
      $('mod-f-scale').innerText = scale;
      $('mod-txt-size').innerText = `${modelCm.toFixed(1)} cm`;
      $('mod-stat-bar').innerText = `Scale 1:${scale} (Real Object ${(realCm/100).toFixed(1)} m)`;

      const rulerY = 200;
      const startX = 60;
      const pxPerCm = 10;
      const objWidth = Math.max(4, modelCm * pxPerCm);

      let marks = '';
      for (let i = 0; i <= 40; i += 5) {
        const mx = startX + i * pxPerCm;
        if (mx < 440) {
          marks += `<line x1="${mx}" y1="${rulerY}" x2="${mx}" y2="${rulerY+10}" stroke="#64748b" stroke-width="1.5"/>
                    <text x="${mx}" y="${rulerY+22}" font-size="9" fill="#64748b" text-anchor="middle">${i}</text>`;
        }
      }

      const objType = $('mod-sel-obj').value;
      let objIllustration = '';

      if (objType === '13200') {
        const baseW = Math.max(6, objWidth * 0.7);
        const shaftW = Math.max(2, objWidth * 0.16);
        const objH = Math.max(8, modelCm * pxPerCm * 0.35);

        objIllustration = `
          <rect x="${startX + (objWidth - baseW)/2}" y="${rulerY - Math.max(4, objH*0.18)}" width="${baseW}" height="${Math.max(3, objH*0.18)}" fill="#0f766e" rx="1"/>
          <polygon points="
            ${startX + (objWidth - shaftW)/2},${rulerY - Math.max(4, objH*0.18)}
            ${startX + (objWidth + shaftW)/2},${rulerY - Math.max(4, objH*0.18)}
            ${startX + objWidth/2 + 1},${rulerY - objH}
            ${startX + objWidth/2 - 1},${rulerY - objH}
          " fill="#0f766e"/>
          <ellipse cx="${startX + objWidth/2}" cy="${rulerY - objH - Math.max(2, objH*0.06)}" rx="${Math.max(1, shaftW*0.6)}" ry="${Math.max(2, objH*0.08)}" fill="#f59e0b"/>
        `;
      } else if (objType === '1200') {
        const busH = Math.max(6, objWidth * 0.3);
        objIllustration = `
          <rect x="${startX}" y="${rulerY - busH}" width="${objWidth}" height="${busH}" rx="3" fill="#0f766e"/>
          <rect x="${startX + 3}" y="${rulerY - busH + 3}" width="${Math.max(2, objWidth - 6)}" height="${Math.max(2, busH * 0.45)}" rx="1.5" fill="#e0f2fe"/>
          <circle cx="${startX + objWidth * 0.2}" cy="${rulerY - 1}" r="${Math.max(1, objWidth * 0.07)}" fill="#1e293b"/>
          <circle cx="${startX + objWidth * 0.8}" cy="${rulerY - 1}" r="${Math.max(1, objWidth * 0.07)}" fill="#1e293b"/>
        `;
      } else {
        const carH = Math.max(5, objWidth * 0.28);
        objIllustration = `
          <rect x="${startX}" y="${rulerY - carH * 0.6}" width="${objWidth}" height="${carH * 0.6}" rx="2" fill="#0f766e"/>
          <path d="M ${startX + objWidth * 0.2} ${rulerY - carH * 0.6} L ${startX + objWidth * 0.33} ${rulerY - carH} L ${startX + objWidth * 0.68} ${rulerY - carH} L ${startX + objWidth * 0.78} ${rulerY - carH * 0.6} Z" fill="#0f766e"/>
          <circle cx="${startX + objWidth * 0.25}" cy="${rulerY - 1}" r="${Math.max(1, objWidth * 0.06)}" fill="#1e293b"/>
          <circle cx="${startX + objWidth * 0.75}" cy="${rulerY - 1}" r="${Math.max(1, objWidth * 0.06)}" fill="#1e293b"/>
        `;
      }

      $('svg-model').innerHTML = `
        <rect width="100%" height="100%" fill="#f8fafc" rx="8" stroke="#e2e8f0"/>
        <rect x="30" y="${rulerY}" width="420" height="28" fill="#e2e8f0" stroke="#94a3b8" rx="3"/>
        <text x="45" y="${rulerY+18}" font-size="10" font-weight="bold" fill="#475569">cm</text>
        ${marks}
        ${objIllustration}
        <text x="${startX + Math.min(objWidth/2, 200)}" y="35" font-size="11" font-weight="bold" fill="#0f766e" text-anchor="middle">Miniature Size: ${modelCm.toFixed(1)} cm</text>
      `;
    }

    function drawFloorLab() {
      const scale = +$('fl-range-scale').value;
      const w = +$('fl-range-w').value;
      const h = +$('fl-range-h').value;
      const realW = (w * scale) / 100;
      const realH = (h * scale) / 100;
      const realArea = realW * realH;
      const costTotal = realArea * 25;

      $('fl-txt-scale').innerText = `1 : ${scale}`;
      $('fl-txt-w').innerText = `${w} cm`;
      $('fl-txt-h').innerText = `${h} cm`;
      $('fl-real-dims').innerText = `${realW.toFixed(1)}m × ${realH.toFixed(1)}m`;
      $('fl-real-area').innerText = `${realArea.toFixed(2)} m²`;
      $('fl-cost-total').innerText = `$${Math.round(costTotal).toLocaleString()}`;

      const pxW = w * 22, pxH = h * 22;
      const ox = (480 - pxW) / 2, oy = (260 - pxH) / 2;

      let tiles = '';
      const step = 20;
      for (let tx = ox; tx < ox + pxW; tx += step) {
        tiles += `<line x1="${tx}" y1="${oy}" x2="${tx}" y2="${oy+pxH}" stroke="#bae6fd" stroke-width="1"/>`;
      }
      for (let ty = oy; ty < oy + pxH; ty += step) {
        tiles += `<line x1="${ox}" y1="${ty}" x2="${ox+pxW}" y2="${ty}" stroke="#bae6fd" stroke-width="1"/>`;
      }

      $('svg-floor').innerHTML = `
        <rect width="100%" height="100%" fill="#f8fafc" rx="8" stroke="#e2e8f0"/>
        <rect x="${ox}" y="${oy}" width="${pxW}" height="${pxH}" fill="#f0f9ff" stroke="#0284c7" stroke-width="2"/>
        ${tiles}
        <text x="${ox + pxW/2}" y="${oy - 8}" font-size="10" font-weight="bold" fill="#0369a1" text-anchor="middle">Plan Length = ${w} cm (${realW.toFixed(1)} m Real)</text>
        <text x="${ox + pxW/2}" y="${oy + pxH/2 + 4}" font-size="11" font-weight="bold" fill="#0c4a6e" text-anchor="middle">Area = ${realArea.toFixed(1)} m²</text>
      `;
    }

    function renderMateriCards() {
      const c = $('materi-container'); if (!c) return;
      c.innerHTML = materiList.map((m, idx) => `
        <div class="card space-y-2.5 flex flex-col justify-between">
          <div class="space-y-1.5">
            <div class="flex justify-between items-center">
              <span class="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700">${m.category}</span>
              ${currentRole === 'guru' ? `
                <div class="space-x-2">
                  <button type="button" onclick="openModalMateri('${m.id}')" class="text-teal-600 hover:text-teal-800 text-xs font-bold cursor-pointer">✏️ Edit</button>
                  <button type="button" onclick="deleteMateri('${m.id}')" class="text-rose-500 hover:text-rose-700 text-xs font-bold cursor-pointer">🗑️ Delete</button>
                </div>
              ` : ''}
            </div>
            <h3 class="font-bold text-slate-900 text-sm">${m.title}</h3>
            ${m.formula ? `<div class="p-1.5 bg-slate-50 border rounded font-mono text-xs font-bold text-teal-800">${m.formula}</div>` : ''}
            <p class="text-xs text-slate-600 leading-relaxed whitespace-pre-line">${escapeHtml(m.content)}</p>
            ${formatAttachmentHtml(m.attachmentUrl, m.attachmentName, m.linkUrl, 'Module', currentRole === 'guru' ? `openModalMateri('${m.id}')` : '')}
          </div>
          <div class="pt-2 border-t text-[10px] text-slate-400">Module ${idx+1} • ScaleTon</div>
        </div>
      `).join('');
    }

    function buildOptionsHtml(list, emptyLabel) {
      return list.length > 0
        ? list.map(m => {
            const timerLabel = m.timeLimit && m.timeLimit > 0 ? ` (⏱️ ${m.timeLimit}m)` : '';
            return `<option value="${m.id}">${m.title}${timerLabel}</option>`;
          }).join('')
        : `<option value="">-- ${emptyLabel} --</option>`;
    }

    function populateSelects() {
      if ($('sel-meet-bank')) {
        const prev = $('sel-meet-bank').value;
        $('sel-meet-bank').innerHTML = buildOptionsHtml(meetings, 'No Worksheet Sessions');
        if (prev && meetings.some(m => m.id === prev)) $('sel-meet-bank').value = prev;
      }

      if ($('sel-hw-bank')) {
        const prev = $('sel-hw-bank').value;
        $('sel-hw-bank').innerHTML = buildOptionsHtml(homeworks, 'No Homework Assignments');
        if (prev && homeworks.some(m => m.id === prev)) $('sel-hw-bank').value = prev;
      }

      if ($('sel-meet-koreksi')) {
        const catK = $('sel-cat-koreksi') ? $('sel-cat-koreksi').value : 'lkpd';
        const listK = getTaskList(catK);
        const prev = $('sel-meet-koreksi').value;
        $('sel-meet-koreksi').innerHTML = buildOptionsHtml(listK, catK === 'homework' ? 'No Homework' : 'No Worksheets');
        if (prev && listK.some(m => m.id === prev)) $('sel-meet-koreksi').value = prev;
      }

      if ($('sel-filter-rekap')) {
        const catR = $('sel-cat-rekap') ? $('sel-cat-rekap').value : 'lkpd';
        const listR = getTaskList(catR);
        const prev = $('sel-filter-rekap').value;
        $('sel-filter-rekap').innerHTML = buildOptionsHtml(listR, catR === 'homework' ? 'No Homework' : 'No Worksheets');
        if (prev && listR.some(m => m.id === prev)) $('sel-filter-rekap').value = prev;
      }
    }

    function populateSelectsResult() {
      const cat = $('sel-cat-result') ? $('sel-cat-result').value : 'lkpd';
      const list = getTaskList(cat);
      const opts = list.length > 0
        ? list.map(m => `<option value="${m.id}">${m.title}</option>`).join('')
        : `<option value="">-- No Sessions Available --</option>`;
      if ($('sel-meet-result')) {
        const prev = $('sel-meet-result').value;
        $('sel-meet-result').innerHTML = opts;
        if (prev && list.some(m => m.id === prev)) $('sel-meet-result').value = prev;
      }
    }

    function onResultCategoryChange() {
      populateSelectsResult();
      renderStudentResults();
    }

    function onKoreksiCategoryChange() {
      populateSelects();
      renderKoreksiView();
    }

    function onRekapCategoryChange() {
      populateSelects();
      renderLiveActivityTable();
      renderTeacherRecapTable();
    }

    // =========================================================================
    // TEACHER BANK MANAGER (SHARED FOR WORKSHEET & HOMEWORK)
    // =========================================================================
    function renderBankQuestions(category = 'lkpd') {
      const isHw = category === 'homework';
      const list = getTaskList(category);
      const selEl = $(isHw ? 'sel-hw-bank' : 'sel-meet-bank');
      const mId = selEl ? selEl.value : '';
      const meet = list.find(x => x.id === mId);

      const c = $(isHw ? 'hw-questions-list' : 'bank-questions-list');
      const matBox = $(isHw ? 'hw-session-materials-box' : 'bank-session-materials-box');
      if (!c) return;

      show(isHw ? 'btn-delete-hw' : 'btn-delete-meeting', !!meet);
      show(isHw ? 'btn-add-hw-pdf' : 'btn-add-session-pdf', !!meet);
      show(isHw ? 'btn-add-hw-question' : 'btn-add-question', !!meet);
      show(isHw ? 'inline-hw-timer-bar' : 'inline-timer-bar', !!meet);

      if (!meet) {
        if (matBox) matBox.innerHTML = '';
        c.innerHTML = `<div class="card text-center text-xs text-slate-500 py-8">No ${isHw ? 'homework assignments' : 'worksheet sessions'} available. Click the <b>Create</b> button above to add one.</div>`;
        return;
      }

      const tl = parseInt(meet.timeLimit) || 0;
      const timerInp = $(isHw ? 'inp-inline-hw-timer' : 'inp-inline-timer');
      const instrInp = $(isHw ? 'inp-inline-hw-instructions' : 'inp-inline-instructions');
      if (timerInp) timerInp.value = tl;
      if (instrInp) instrInp.value = meet.instructions !== undefined ? meet.instructions : DEFAULT_INSTRUCTIONS;

      const sessionMats = meet.materials || [];
      if (matBox) {
        if (sessionMats.length > 0) {
          matBox.innerHTML = `
            <div class="card space-y-2 border-indigo-200 bg-indigo-50/30">
              <div class="text-xs font-bold text-indigo-950">📄 Supporting Learning Materials & PDF Handouts (${sessionMats.length})</div>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                ${sessionMats.map(sm => `
                  <div class="p-2.5 bg-white border border-indigo-200 rounded-lg text-xs space-y-1.5">
                    <div class="flex justify-between items-start gap-2">
                      <div class="font-bold text-slate-900">${sm.title}</div>
                      <button type="button" onclick="deleteSessionPdf('${meet.id}', '${sm.id}', '${category}')" class="text-rose-600 hover:underline font-bold text-[11px] shrink-0">Delete</button>
                    </div>
                    ${sm.notes ? `<div class="text-slate-600 text-[11px] whitespace-pre-line">${escapeHtml(sm.notes)}</div>` : ''}
                    ${formatAttachmentHtml(sm.pdfUrl, sm.pdfName, sm.linkUrl, 'Attachment')}
                  </div>
                `).join('')}
              </div>
            </div>
          `;
        } else {
          matBox.innerHTML = '';
        }
      }

      if (!meet.questions || meet.questions.length === 0) {
        c.innerHTML = `<div class="card text-center text-xs text-slate-500 py-6">No questions added yet. Click '+ Add Question Item' above.</div>`;
        return;
      }

      c.innerHTML = meet.questions.map((q, idx) => {
        const keyOptionLabel = q.type === 'pg' && q.options && q.options[q.correct] !== undefined
          ? `${String.fromCharCode(65 + q.correct)}. ${q.options[q.correct]}`
          : '';
        const kwString = (q.keywords || []).join(', ');

        return `
          <div class="card space-y-2.5 text-xs">
            <div class="flex justify-between items-center">
              <span class="font-bold text-teal-800">Question #${idx+1} (${q.type === 'pg' ? 'Multiple Choice' : 'Essay'}) - Max Points: ${q.maxPoints}</span>
              <div class="space-x-2">
                <button type="button" onclick="openModalQuestion('${q.id}', '${category}')" class="text-teal-600 hover:underline font-bold">Edit</button>
                <button type="button" onclick="deleteQuestion('${meet.id}', '${q.id}', '${category}')" class="text-rose-600 hover:underline font-bold">Delete</button>
              </div>
            </div>
            <div class="font-semibold text-slate-900 space-y-0.5">${formatQuestionText(q.question)}</div>
            ${formatAttachmentHtml(q.attachmentUrl, q.attachmentName, q.linkUrl, 'Question', `openModalQuestion('${q.id}', '${category}')`)}
            ${q.type === 'pg' ? `<div class="grid grid-cols-2 gap-2 pt-1">${q.options.map((o, i) => `<div class="p-1.5 rounded border ${i === q.correct ? 'bg-teal-50 border-teal-300 text-teal-900 font-bold' : 'bg-slate-50'}">${String.fromCharCode(65+i)}. ${o}</div>`).join('')}</div>` : ''}
            ${q.explanation ? `<div class="p-2 bg-slate-50 rounded text-slate-600 mt-1 whitespace-pre-line"><b>Rubric / Explanation:</b> ${escapeHtml(q.explanation)}</div>` : ''}

            <div class="p-2.5 bg-teal-50/70 border border-teal-200 rounded-lg space-y-2 mt-2">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="font-bold text-teal-950">
                  🔑 Answer Key & Auto-Check Keywords
                  ${keyOptionLabel ? `<span class="ml-1.5 px-2 py-0.5 rounded bg-teal-700 text-white text-[11px]">MC Key: ${keyOptionLabel}</span>` : ''}
                </div>
              </div>
              <div class="flex flex-wrap sm:flex-nowrap items-center gap-2">
                <input type="text" id="inline-kw-${q.id}" value="${kwString}" placeholder="Enter keywords separated by commas (e.g., 20 km, 20km, scale)" class="inp flex-1"/>
                <button type="button" onclick="saveInlineKeywords('${meet.id}', '${q.id}', '${category}')" class="btn btn-teal text-xs shrink-0 cursor-pointer">💾 Save Key</button>
              </div>
              <div class="text-[10px] text-teal-800">The system automatically grades as correct if the student's text answer, uploaded filename, or link URL contains any of the keywords above.</div>
            </div>
          </div>
        `;
      }).join('');
    }

    async function saveInlineTimer(category = 'lkpd') {
      const isHw = category === 'homework';
      const mId = $(isHw ? 'sel-hw-bank' : 'sel-meet-bank').value;
      const inp = $(isHw ? 'inp-inline-hw-timer' : 'inp-inline-timer');
      if (!mId || !inp) return;
      const mins = Math.max(0, parseInt(inp.value) || 0);

      await syncFromServer();
      const meet = getTaskList(category).find(x => x.id === mId);
      if (meet) {
        meet.timeLimit = mins;
        await saveAll();
        populateSelects();
        renderBankQuestions(category);
        showToast(mins > 0 ? `Student work time limit set to ${mins} minutes.` : 'Student work time limit set to unlimited.', 'Timer Saved', '⏱️');
      }
    }

    async function saveInlineInstructions(category = 'lkpd') {
      const isHw = category === 'homework';
      const mId = $(isHw ? 'sel-hw-bank' : 'sel-meet-bank').value;
      const inp = $(isHw ? 'inp-inline-hw-instructions' : 'inp-inline-instructions');
      if (!mId || !inp) return;

      await syncFromServer();
      const meet = getTaskList(category).find(x => x.id === mId);
      if (meet) {
        meet.instructions = inp.value.trim();
        await saveAll();
        renderBankQuestions(category);
        showToast('Instructions saved successfully!', 'Instructions Saved', '📋');
      }
    }

    async function saveInlineKeywords(mId, qId, category = 'lkpd') {
      const inp = $(`inline-kw-${qId}`);
      if (!inp) return;
      const keywordsArr = inp.value.split(',').map(s => s.trim()).filter(Boolean);

      await syncFromServer();
      const meet = getTaskList(category).find(x => x.id === mId);
      if (meet && meet.questions) {
        const q = meet.questions.find(x => x.id === qId);
        if (q) {
          q.keywords = keywordsArr;
          await saveAll();
          renderBankQuestions(category);
          showToast('Question keys & keywords updated successfully!', 'Key Saved', '🔑');
        }
      }
    }

    function openModalSessionPdf(category = 'lkpd') {
      const isHw = category === 'homework';
      const mId = $(isHw ? 'sel-hw-bank' : 'sel-meet-bank').value;
      const meet = getTaskList(category).find(x => x.id === mId);
      if (!meet) return;

      const box = $('modal-box');
      box.innerHTML = `
        <div class="flex justify-between items-center border-b pb-2">
          <h3 class="font-bold text-slate-900 text-sm">📄 Upload Material / PDF for This ${getTaskCategoryLabel(category)}</h3>
          <button type="button" onclick="closeModal()" class="text-slate-400 font-bold">✕</button>
        </div>
        <form onsubmit="saveSessionPdfSubmit(event, '${meet.id}', '${category}')" class="space-y-3 text-xs">
          <div class="p-2.5 bg-slate-50 border rounded-lg text-slate-700">
            Selected ${getTaskCategoryLabel(category)}: <b>${meet.title}</b>
          </div>
          <div>
            <label class="font-semibold block mb-1">Material Title *</label>
            <input type="text" name="title" placeholder="e.g., Map Scale & Floor Plan PDF Handout" required class="inp"/>
          </div>
          <div>
            <label class="font-semibold block mb-1">Upload PDF / Document File *</label>
            <input type="file" name="pdfFile" accept=".pdf,.doc,.docx,.ppt,.pptx,.png,.jpg,.jpeg" class="inp py-1"/>
          </div>
          <div>
            <label class="font-semibold block mb-1">External Material Link (Optional)</label>
            <input type="text" name="linkUrl" placeholder="https://..." class="inp"/>
          </div>
          <div>
            <label class="font-semibold block mb-1">Brief Notes / Study Guide</label>
            <textarea name="notes" rows="2" placeholder="Study instructions for students..." class="inp resize-y"></textarea>
          </div>
          <div class="flex justify-end gap-2 pt-2 border-t">
            <button type="button" onclick="closeModal()" class="btn btn-s px-3">Cancel</button>
            <button type="submit" id="btn-save-spdf" class="btn btn-indigo px-4">Upload & Save Material</button>
          </div>
        </form>
      `;
      show('modal-container', true);
    }

    async function saveSessionPdfSubmit(e, mId, category = 'lkpd') {
      e.preventDefault();
      const saveBtn = $('btn-save-spdf');
      if (saveBtn) { saveBtn.disabled = true; saveBtn.innerText = 'Uploading...'; }

      const fd = new FormData(e.target);
      const pdfFile = fd.get('pdfFile');
      let pdfUrl = '', pdfName = '';

      if (pdfFile && pdfFile.size > 0) {
        const uploaded = await uploadFileToServer(pdfFile);
        if (uploaded) {
          pdfUrl = uploaded.url;
          pdfName = uploaded.filename;
        }
      }

      const linkUrl = normalizeUrl(fd.get('linkUrl') || '');
      if (!pdfUrl && !linkUrl) {
        if (saveBtn) { saveBtn.disabled = false; saveBtn.innerText = 'Upload & Save Material'; }
        showToast('Please select a PDF file or enter an external material link first.', 'Notice', '⚠️');
        return;
      }

      await syncFromServer();
      const meet = getTaskList(category).find(x => x.id === mId);
      if (meet) {
        if (!meet.materials) meet.materials = [];
        meet.materials.push({
          id: 'smat-' + Date.now(),
          title: fd.get('title'),
          notes: fd.get('notes'),
          pdfUrl,
          pdfName,
          linkUrl
        });
        await saveAll();
        closeModal();
        renderBankQuestions(category);
        showToast('Material / PDF added successfully!', 'Success', '📄');
      }
    }

    async function deleteSessionPdf(mId, smatId, category = 'lkpd') {
      await syncFromServer();
      const meet = getTaskList(category).find(x => x.id === mId);
      if (meet && meet.materials) {
        meet.materials = meet.materials.filter(x => x.id !== smatId);
        await saveAll();
        renderBankQuestions(category);
        showToast('Material deleted.', 'Deleted', '🗑️');
      }
    }

    function deleteSelectedMeeting(category = 'lkpd') {
      const isHw = category === 'homework';
      const mId = $(isHw ? 'sel-hw-bank' : 'sel-meet-bank').value;
      const meet = getTaskList(category).find(x => x.id === mId);
      if (!meet) return;

      showToast(
        `Are you sure you want to delete "${meet.title}" along with all its questions and student submissions?`,
        `Delete ${getTaskCategoryLabel(category)}`,
        '⚠️',
        true,
        async () => {
          await syncFromServer();
          if (isHw) {
            homeworks = homeworks.filter(x => x.id !== mId);
          } else {
            meetings = meetings.filter(x => x.id !== mId);
          }
          submissions = submissions.filter(x => x.meetingId !== mId);
          await saveAll();
          populateSelects();
          populateSelectsResult();
          renderBankQuestions(category);
          showToast(`${getTaskCategoryLabel(category)} deleted successfully!`, 'Deleted', '🗑️');
        }
      );
    }

    // =========================================================================
    // TIMER & 3-PAGE TASK FLOW (LIST -> INSTRUCTIONS -> WORK) FOR LKPD & HOMEWORK
    // =========================================================================
    function startQuizTimer(meet, category = 'lkpd') {
      if (quizTimerInterval) clearInterval(quizTimerInterval);
      const isHw = category === 'homework';
      const limitMins = parseInt(meet.timeLimit) || 0;
      const boxId = isHw ? 'student-hw-timer-box' : 'student-timer-box';
      const dispId = isHw ? 'student-hw-timer-display' : 'student-timer-display';

      if (limitMins <= 0) {
        show(boxId, false);
        activeQuizMeetingId = meet.id;
        activeQuizCategory = category;
        return;
      }

      activeQuizMeetingId = meet.id;
      activeQuizCategory = category;
      const storageKey = `scaleton_timer_${currentUser.id}_${meet.id}_${limitMins}`;
      let endTime = parseInt(localStorage.getItem(storageKey));
      if (!endTime || isNaN(endTime) || endTime <= Date.now()) {
        endTime = Date.now() + limitMins * 60 * 1000;
        localStorage.setItem(storageKey, String(endTime));
      }

      show(boxId, true);
      const timerBox = $(boxId);
      const timerDisp = $(dispId);

      const tick = () => {
        const remaining = endTime - Date.now();
        if (remaining <= 0) {
          clearInterval(quizTimerInterval);
          quizTimerInterval = null;
          localStorage.removeItem(storageKey);
          if (timerDisp) timerDisp.innerText = '00:00';
          showToast('Time is up! Submitting your answers automatically...', 'Time Expired', '⏰');
          const form = $(isHw ? 'form-hw-submit' : 'form-quiz-submit');
          if (form) submitStudentQuiz(null, meet.id, true, category);
          return;
        }
        const totalSec = Math.ceil(remaining / 1000);
        const mins = Math.floor(totalSec / 60);
        const secs = totalSec % 60;
        if (timerDisp) {
          timerDisp.innerText = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
        }
        if (timerBox) {
          if (totalSec <= 60) {
            timerBox.className = 'px-3 py-1.5 rounded-lg bg-rose-100 border border-rose-400 text-rose-900 font-mono text-xs font-bold flex items-center gap-1.5 animate-pulse';
          } else if (isHw) {
            timerBox.className = 'px-3 py-1.5 rounded-lg bg-indigo-50 border border-indigo-300 text-indigo-900 font-mono text-xs font-bold flex items-center gap-1.5';
          } else {
            timerBox.className = 'px-3 py-1.5 rounded-lg bg-amber-50 border border-amber-300 text-amber-900 font-mono text-xs font-bold flex items-center gap-1.5';
          }
        }
      };

      tick();
      quizTimerInterval = setInterval(tick, 1000);
    }

    function openTaskInstructions(mId, category = 'lkpd') {
      if (category === 'homework') {
        selectedHwMeetingId = mId;
        studentHwStage = 'instruction';
      } else {
        selectedLkpdMeetingId = mId;
        studentLkpdStage = 'instruction';
      }
      taskWorkStartedAt = '';
      stopQuizTimer();
      sendStudentHeartbeat();
      renderStudentTaskView(category);
    }

    function startWorkingTask(mId, category = 'lkpd') {
      const meet = getTaskList(category).find(x => x.id === mId);
      if (!meet) return;

      if (category === 'homework') {
        selectedHwMeetingId = mId;
        studentHwStage = 'work';
      } else {
        selectedLkpdMeetingId = mId;
        studentLkpdStage = 'work';
      }

      taskWorkStartedAt = new Date().toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
      const limitMins = parseInt(meet.timeLimit) || 0;
      if (limitMins > 0) {
        const storageKey = `scaleton_timer_${currentUser.id}_${meet.id}_${limitMins}`;
        localStorage.setItem(storageKey, String(Date.now() + limitMins * 60 * 1000));
      }
      sendStudentHeartbeat();
      renderStudentTaskView(category);
    }

    function backToTaskList(category = 'lkpd') {
      const isHw = category === 'homework';
      const currentStage = isHw ? studentHwStage : studentLkpdStage;
      if (currentStage === 'work' && activeQuizMeetingId) {
        const ok = confirm(`Are you sure you want to return to the ${getTaskCategoryLabel(category).toLowerCase()} list? Unsubmitted progress will not be saved.`);
        if (!ok) return;
      }
      stopQuizTimer();
      if (isHw) {
        studentHwStage = 'list';
        selectedHwMeetingId = null;
      } else {
        studentLkpdStage = 'list';
        selectedLkpdMeetingId = null;
      }
      taskWorkStartedAt = '';
      sendStudentHeartbeat();
      renderStudentTaskView(category);
    }

    function viewSubmittedResultFor(mId, category = 'lkpd') {
      navTo('hasil-belajar-siswa').then(() => {
        if ($('sel-cat-result')) $('sel-cat-result').value = category;
        populateSelectsResult();
        if ($('sel-meet-result')) {
          $('sel-meet-result').value = mId;
          renderStudentResults();
        }
      });
    }

    function renderStudentTaskView(category = 'lkpd') {
      const isHw = category === 'homework';
      const c = $(isHw ? 'homework-student-box' : 'quiz-student-box');
      if (!c) return;

      const stage = isHw ? studentHwStage : studentLkpdStage;
      const selectedId = isHw ? selectedHwMeetingId : selectedLkpdMeetingId;
      const list = getTaskList(category);
      const label = getTaskCategoryLabel(category);
      const accentBtn = isHw ? 'btn-indigo' : 'btn-teal';
      const borderHover = isHw ? 'hover:border-indigo-400' : 'hover:border-teal-400';

      show(isHw ? 'btn-back-hw-list' : 'btn-back-lkpd-list', stage !== 'list');

      // PAGE 1: LIST
      if (stage === 'list') {
        stopQuizTimer();
        if (!list || list.length === 0) {
          c.innerHTML = `<div class="card text-center text-xs text-slate-500 py-10">No ${label.toLowerCase()} assignments have been posted by the teacher yet.</div>`;
          return;
        }

        c.innerHTML = `
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            ${list.map((m, idx) => {
              const sub = submissions.find(x => x.studentId === currentUser.id && x.meetingId === m.id);
              const qCount = (m.questions || []).length;
              const matCount = (m.materials || []).length;
              const limitMins = parseInt(m.timeLimit) || 0;
              const totalPts = (m.questions || []).reduce((acc, q) => acc + (parseInt(q.maxPoints) || 0), 0);

              return `
                <div class="card flex flex-col justify-between space-y-4 border ${borderHover} transition">
                  <div class="space-y-2">
                    <div class="flex items-center justify-between gap-2">
                      <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold ${isHw ? 'bg-indigo-100 text-indigo-800' : 'bg-slate-100 text-slate-700'}">${label} #${idx + 1}</span>
                      ${sub
                        ? `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">✅ Completed (${sub.score} Pts)</span>`
                        : `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800">📝 Not Started</span>`
                      }
                    </div>

                    <h3 class="text-sm font-bold text-slate-900">${m.title}</h3>
                    <p class="text-xs text-slate-600 leading-relaxed whitespace-pre-line">${escapeHtml(m.description || `Complete the following ${label.toLowerCase()} according to the instructions.`)}</p>

                    <div class="grid grid-cols-3 gap-2 pt-2 text-[11px]">
                      <div class="p-2 bg-slate-50 border rounded-lg text-center">
                        <div class="text-slate-400 text-[10px]">Questions</div>
                        <div class="font-bold text-slate-800">${qCount} Items</div>
                      </div>
                      <div class="p-2 bg-slate-50 border rounded-lg text-center">
                        <div class="text-slate-400 text-[10px]">Duration</div>
                        <div class="font-bold text-slate-800">${limitMins > 0 ? limitMins + ' Mins' : 'Unlimited'}</div>
                      </div>
                      <div class="p-2 bg-slate-50 border rounded-lg text-center">
                        <div class="text-slate-400 text-[10px]">Max Score</div>
                        <div class="font-bold text-teal-800">${totalPts} Pts</div>
                      </div>
                    </div>

                    ${matCount > 0 ? `<div class="text-[11px] text-indigo-700 font-semibold pt-1">📄 ${matCount} supporting PDF/Link material(s) attached</div>` : ''}
                  </div>

                  <div class="pt-3 border-t flex items-center justify-end gap-2">
                    ${sub
                      ? `<button type="button" onclick="viewSubmittedResultFor('${m.id}', '${category}')" class="w-full btn btn-s py-2 text-xs">📊 View Result & Answer Key Review →</button>`
                      : `<button type="button" onclick="openTaskInstructions('${m.id}', '${category}')" class="w-full btn ${accentBtn} py-2.5 text-xs">Open ${label} & Instructions →</button>`
                    }
                  </div>
                </div>
              `;
            }).join('')}
          </div>
        `;
        return;
      }

      const meet = list.find(x => x.id === selectedId);
      if (!meet) {
        if (isHw) studentHwStage = 'list';
        else studentLkpdStage = 'list';
        renderStudentTaskView(category);
        return;
      }

      const sub = submissions.find(x => x.studentId === currentUser.id && x.meetingId === meet.id);
      const sessionMats = meet.materials || [];
      const sessionMaterialsHtml = sessionMats.length > 0 ? `
        <div class="card space-y-2 border-indigo-200 bg-indigo-50/40">
          <div class="text-xs font-bold text-indigo-950">📄 Supporting Learning Materials (View / Download PDF)</div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            ${sessionMats.map(sm => `
              <div class="p-2.5 bg-white border border-indigo-200 rounded-lg text-xs space-y-1">
                <div class="font-bold text-slate-900">${sm.title}</div>
                ${sm.notes ? `<div class="text-slate-600 text-[11px] whitespace-pre-line">${escapeHtml(sm.notes)}</div>` : ''}
                ${formatAttachmentHtml(sm.pdfUrl, sm.pdfName, sm.linkUrl, 'Material')}
              </div>
            `).join('')}
          </div>
        </div>
      ` : '';

      if (sub) {
        stopQuizTimer();
        c.innerHTML = `
          ${sessionMaterialsHtml}
          <div class="card border-emerald-200 bg-emerald-50/40 text-center py-8 px-4 space-y-3">
            <div class="w-12 h-12 rounded-full bg-emerald-100 text-emerald-700 mx-auto flex items-center justify-center text-2xl font-bold">🔒</div>
            <div class="space-y-1">
              <h3 class="text-base font-bold text-slate-900">${label} Already Submitted</h3>
              <p class="text-xs text-slate-600 max-w-md mx-auto">
                You have already submitted your answers for <b>${meet.title}</b> on <b>${sub.submittedAt || '-'}</b>. Each student is only allowed <b>1 submission attempt</b>.
              </p>
            </div>
            <div class="inline-block px-4 py-2 rounded-xl bg-white border border-emerald-200 shadow-sm">
              <div class="text-[10px] font-bold uppercase text-slate-400">Your Score</div>
              <div class="text-xl font-black text-teal-800">${sub.score} <span class="text-xs font-normal text-slate-500">/ 100 Pts</span></div>
            </div>
            <div class="pt-2">
              <button type="button" onclick="viewSubmittedResultFor('${meet.id}', '${category}')" class="btn ${accentBtn} px-5 py-2.5 text-xs">
                📊 View Result & Answer Key Review →
              </button>
            </div>
          </div>
        `;
        return;
      }

      // PAGE 2: INSTRUCTIONS PAGE
      if (stage === 'instruction') {
        stopQuizTimer();
        const limitMins = parseInt(meet.timeLimit) || 0;
        const qCount = (meet.questions || []).length;
        const instrRaw = (meet.instructions && meet.instructions.trim()) ? meet.instructions.trim() : DEFAULT_INSTRUCTIONS;
        const instrFormatted = escapeHtml(instrRaw).replace(/\n/g, '<br/>');

        c.innerHTML = `
          ${sessionMaterialsHtml}

          <div class="card max-w-3xl mx-auto space-y-5 border-t-4 ${isHw ? 'border-t-indigo-700' : 'border-t-teal-700'}">
            <div class="border-b pb-3 space-y-1">
              <div class="text-[11px] font-bold uppercase tracking-wider ${isHw ? 'text-indigo-700' : 'text-teal-700'}">${label} Instruction Page</div>
              <h3 class="text-lg font-bold text-slate-900">${meet.title}</h3>
              <p class="text-xs text-slate-500 whitespace-pre-line">${escapeHtml(meet.description || '')}</p>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
              <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <div class="text-slate-500 text-[11px]">Total Questions</div>
                <div class="font-bold text-slate-900 text-sm mt-0.5">📝 ${qCount} Questions</div>
              </div>
              <div class="p-3 rounded-xl bg-amber-50/70 border border-amber-200">
                <div class="text-amber-800 text-[11px]">Time Allocation</div>
                <div class="font-bold text-amber-950 text-sm mt-0.5">⏱️ ${limitMins > 0 ? limitMins + ' Minutes' : 'Unlimited Time'}</div>
              </div>
              <div class="p-3 rounded-xl bg-teal-50/70 border border-teal-200">
                <div class="text-teal-800 text-[11px]">Timer Status</div>
                <div class="font-bold text-teal-950 text-sm mt-0.5">⏸️ Not Started</div>
              </div>
            </div>

            <div class="p-4 rounded-xl bg-blue-50/70 border border-blue-200 space-y-2">
              <div class="font-bold text-blue-950 text-xs flex items-center gap-1.5">
                <span>📋</span> <span>Work Instructions:</span>
              </div>
              <div class="text-xs text-slate-800 leading-relaxed space-y-1">
                ${instrFormatted}
              </div>
            </div>

            ${qCount === 0
              ? `<div class="p-3 bg-rose-50 border border-rose-200 rounded-lg text-xs text-rose-800 text-center font-semibold">No questions have been added to this ${label.toLowerCase()} yet. Please contact your teacher.</div>`
              : `<div class="pt-2 flex flex-wrap items-center justify-between gap-3 border-t">
                  <button type="button" onclick="backToTaskList('${category}')" class="btn btn-s px-4 py-2.5 text-xs">← Back to ${label} List</button>
                  <button type="button" onclick="startWorkingTask('${meet.id}', '${category}')" class="btn ${accentBtn} px-6 py-2.5 text-xs font-bold shadow">
                    🚀 Start Working Now →
                  </button>
                </div>`
            }
          </div>
        `;
        return;
      }

      // PAGE 3: QUESTIONS WORK PAGE
      startQuizTimer(meet, category);
      const randomizedQuestions = getShuffledQuestionsForStudent(currentUser.id, meet);
      const formId = isHw ? 'form-hw-submit' : 'form-quiz-submit';
      const btnId = isHw ? 'btn-submit-hw' : 'btn-submit-quiz';

      c.innerHTML = `
        ${sessionMaterialsHtml}

        <div class="card space-y-4">
          <div class="border-b pb-3">
            <h3 class="font-bold text-slate-900 text-sm">${meet.title}</h3>
            <p class="text-xs text-slate-500 whitespace-pre-line">${escapeHtml(meet.description || '')}</p>
          </div>
          <form id="${formId}" onsubmit="submitStudentQuiz(event, '${meet.id}', false, '${category}')" class="space-y-4">
            ${randomizedQuestions.map((q, i) => `
              <div class="p-3.5 bg-slate-50 border rounded-lg space-y-2.5 text-xs">
                <div class="font-bold text-slate-900 space-y-1">
                  <div class="flex items-start gap-1.5">
                    <span>${i+1}.</span>
                    <div class="flex-1 space-y-0.5">${formatQuestionText(q.question)} <span class="text-slate-400 font-normal">(${q.maxPoints} pts)</span></div>
                  </div>
                </div>

                ${formatAttachmentHtml(q.attachmentUrl, q.attachmentName, q.linkUrl, 'Question')}

                ${q.type === 'pg'
                  ? `<div class="space-y-1.5 pt-1">${(q.shuffledOptions || []).map((optObj, displayIdx) => `
                      <label class="flex items-center gap-2 p-1.5 rounded hover:bg-white cursor-pointer transition">
                        <input type="radio" name="q_${q.id}" value="${optObj.origIdx}" class="accent-teal-700"/>
                        <span><b>${String.fromCharCode(65 + displayIdx)}.</b> ${optObj.text}</span>
                      </label>
                    `).join('')}</div>`
                  : `<textarea name="q_${q.id}" rows="3" placeholder="Type your step-by-step calculation here..." class="inp resize-y"></textarea>`
                }

                <div class="p-2.5 bg-white border border-slate-200 rounded-lg space-y-2 mt-2">
                  <div class="text-[11px] font-bold text-slate-700">📎 Supporting Work Attachment (Optional File & Link)</div>
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                    <div>
                      <label class="text-[11px] text-slate-500 block mb-1">Upload File (Image / PDF / Doc):</label>
                      <input type="file" name="file_${q.id}" class="inp text-[11px] py-1"/>
                    </div>
                    <div>
                      <label class="text-[11px] text-slate-500 block mb-1">Answer Link URL (Google Drive / GeoGebra):</label>
                      <input type="text" name="link_${q.id}" placeholder="https://..." class="inp text-[11px]"/>
                    </div>
                  </div>
                </div>
              </div>
            `).join('')}
            <button type="submit" id="${btnId}" class="btn ${accentBtn} w-full py-2.5">Submit Final Answers (Cannot Be Retaken) →</button>
          </form>
        </div>
      `;
    }

    async function submitStudentQuiz(e, mId, isAutoTimeout = false, category = 'lkpd') {
      if (e) e.preventDefault();
      const isHw = category === 'homework';
      const formEl = e ? e.target : $(isHw ? 'form-hw-submit' : 'form-quiz-submit');
      if (!formEl) return;

      const submitBtn = $(isHw ? 'btn-submit-hw' : 'btn-submit-quiz');
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerText = 'Checking & Submitting...';
      }

      await syncFromServer();

      const alreadySubmitted = submissions.some(x => x.studentId === currentUser.id && x.meetingId === mId);
      if (alreadySubmitted) {
        stopQuizTimer();
        if (isHw) { studentHwStage = 'list'; selectedHwMeetingId = null; }
        else { studentLkpdStage = 'list'; selectedLkpdMeetingId = null; }
        taskWorkStartedAt = '';
        sendStudentHeartbeat();
        renderStudentTaskView(category);
        showToast('You have already submitted your answers for this task. Retakes are not allowed.', 'Access Denied', '🔒');
        return;
      }

      const fd = new FormData(formEl);
      const meet = getTaskList(category).find(x => x.id === mId);
      if (!meet) return;

      const storageKey = `scaleton_timer_${currentUser.id}_${mId}_${parseInt(meet.timeLimit) || 0}`;
      localStorage.removeItem(storageKey);
      stopQuizTimer();
      if (isHw) { studentHwStage = 'list'; selectedHwMeetingId = null; }
      else { studentLkpdStage = 'list'; selectedLkpdMeetingId = null; }
      taskWorkStartedAt = '';

      const shuffledOrder = getShuffledQuestionsForStudent(currentUser.id, meet);
      const questionOrder = shuffledOrder.map(q => q.id);
      const optionOrders = {};
      shuffledOrder.forEach(q => {
        if (q.type === 'pg' && q.shuffledOptions) {
          optionOrders[q.id] = q.shuffledOptions.map(o => o.origIdx);
        }
      });

      const answers = {};
      const answerFiles = {};
      const answerFileNames = {};
      const answerLinks = {};
      let totalEarned = 0, totalPossible = 0;
      const qScores = {};
      const qFeedbacks = {};
      const disputes = {};

      for (const q of (meet.questions || [])) {
        totalPossible += q.maxPoints;
        const val = fd.get(`q_${q.id}`);
        answers[q.id] = val;

        const fileInput = fd.get(`file_${q.id}`);
        let fileUrl = '';
        let fileName = '';

        if (fileInput && fileInput.size > 0) {
          const uploaded = await uploadFileToServer(fileInput);
          if (uploaded) {
            fileUrl = uploaded.url;
            fileName = uploaded.filename;
          }
        }
        answerFiles[q.id] = fileUrl;
        answerFileNames[q.id] = fileName;

        const linkVal = normalizeUrl(fd.get(`link_${q.id}`) || '');
        answerLinks[q.id] = linkVal;

        const keywords = q.keywords || [];
        const combinedSearchable = [val || '', fileName || '', linkVal || ''].join(' ').toLowerCase();

        if (q.type === 'pg') {
          let isCorrect = val !== null && val !== '' && parseInt(val) === q.correct;
          if (!isCorrect && keywords.length > 0) {
            const anyKwMatched = keywords.some(kw => combinedSearchable.includes(kw.toLowerCase()));
            if (anyKwMatched) isCorrect = true;
          }
          const pts = isCorrect ? q.maxPoints : 0;
          qScores[q.id] = pts;
          qFeedbacks[q.id] = isCorrect ? 'Accurate.' : 'Incorrect option or keyword mismatch.';
          totalEarned += pts;
        } else {
          const matchedCount = keywords.filter(kw => combinedSearchable.includes(kw.toLowerCase())).length;
          const ratio = keywords.length > 0 ? (matchedCount / keywords.length) : 0;
          const pts = Math.round(ratio * q.maxPoints);
          qScores[q.id] = pts;
          qFeedbacks[q.id] = ratio >= 0.7
            ? 'Keywords matched accurately (via text, uploaded file, or link).'
            : `Matched ${matchedCount}/${keywords.length} keywords.`;
          totalEarned += pts;
        }
        disputes[q.id] = '';
      }

      const finalScore = totalPossible > 0 ? Math.round((totalEarned / totalPossible) * 100) : 0;
      const nowStr = new Date().toLocaleString('en-US', { dateStyle: 'short', timeStyle: 'short' }) + (isAutoTimeout ? ' (Auto-Submitted)' : '');

      const subObj = {
        id: 'sub-' + Date.now(),
        studentId: currentUser.id,
        category,
        meetingId: mId,
        submittedAt: nowStr,
        questionOrder,
        optionOrders,
        answers,
        answerFiles,
        answerFileNames,
        answerLinks,
        qScores,
        qFeedbacks,
        disputes,
        generalNote: 'Conceptual mastery is solid!',
        score: finalScore,
        graded: true,
        feedback: 'Instant auto-graded successfully.'
      };

      submissions.push(subObj);

      await saveAll();
      sendStudentHeartbeat();
      try { confetti({ particleCount: 80, spread: 60, origin: { y: 0.6 } }); } catch(err){}

      await navTo('hasil-belajar-siswa');
      if ($('sel-cat-result')) $('sel-cat-result').value = category;
      populateSelectsResult();
      if ($('sel-meet-result')) {
        $('sel-meet-result').value = mId;
        renderStudentResults();
      }
      showToast(`Answers submitted successfully! Score: ${finalScore} / 100 Pts.`, 'Completed', '🎉');
    }

    function renderStudentResults() {
      const cat = $('sel-cat-result') ? $('sel-cat-result').value : 'lkpd';
      const list = getTaskList(cat);
      const mId = $('sel-meet-result') ? $('sel-meet-result').value : (list[0] ? list[0].id : '');
      const meet = list.find(x => x.id === mId);
      const sub = submissions.find(x => x.studentId === currentUser.id && x.meetingId === mId);
      const container = $('student-result-container');
      if (!container) return;

      if (!meet || !sub) {
        container.innerHTML = `<div class="card text-center text-xs text-slate-500 py-10">You have not completed or submitted this ${getTaskCategoryLabel(cat).toLowerCase()} yet.</div>`;
        return;
      }

      const orderedQuestions = (sub.questionOrder && sub.questionOrder.length > 0)
        ? sub.questionOrder.map(qid => meet.questions.find(q => q.id === qid)).filter(Boolean)
        : (meet.questions || []);

      (meet.questions || []).forEach(q => {
        if (!orderedQuestions.some(oq => oq.id === q.id)) orderedQuestions.push(q);
      });

      container.innerHTML = `
        <div class="${cat === 'homework' ? 'bg-indigo-700' : 'bg-[#0f766e]'} text-white p-4 rounded-xl flex flex-wrap justify-between items-center gap-3 shadow">
          <div>
            <div class="text-[10px] font-bold uppercase tracking-wider opacity-80">${getTaskCategoryLabel(cat).toUpperCase()} SUBMISSION STATUS (LOCKED / FINAL)</div>
            <h3 class="text-base font-bold">${meet.title}</h3>
            <p class="text-xs opacity-90">Submitted on: ${sub.submittedAt || '-'}</p>
          </div>
          <div class="bg-black/25 border border-white/20 px-4 py-2 rounded-xl text-right">
            <div class="text-[10px] opacity-80 font-bold uppercase">TOTAL SCORE</div>
            <div class="text-xl font-black">${sub.score} <span class="text-xs font-normal opacity-80">/ 100</span></div>
          </div>
        </div>

        <div class="p-3 bg-teal-50/70 border border-teal-200 rounded-lg text-xs text-teal-950 flex items-center gap-2">
          <span>📖</span>
          <div><b>General Teacher Note:</b> ${sub.generalNote || 'Conceptual mastery is solid!'}</div>
        </div>

        <div class="space-y-4">
          ${orderedQuestions.map((q, idx) => {
            const studentAns = sub.answers && sub.answers[q.id] !== undefined && sub.answers[q.id] !== null ? sub.answers[q.id] : '';
            const sFileUrl = sub.answerFiles ? (sub.answerFiles[q.id] || '') : '';
            const sFileName = sub.answerFileNames ? (sub.answerFileNames[q.id] || '') : '';
            const sLinkUrl = sub.answerLinks ? (sub.answerLinks[q.id] || '') : '';
            const qScore = sub.qScores && sub.qScores[q.id] !== undefined ? sub.qScores[q.id] : 0;
            const isPerfect = qScore === q.maxPoints;
            const disputeText = sub.disputes && sub.disputes[q.id] ? sub.disputes[q.id] : '';

            let studentAnsDisplay = '';
            let keyDisplay = '';

            if (q.type === 'pg') {
              const optOrder = (sub.optionOrders && sub.optionOrders[q.id]) ? sub.optionOrders[q.id] : q.options.map((_, i) => i);
              const parsedAns = studentAns !== '' && !isNaN(studentAns) ? parseInt(studentAns) : -1;
              const studentDisplayLetterIdx = optOrder.indexOf(parsedAns);
              const keyDisplayLetterIdx = optOrder.indexOf(q.correct);

              studentAnsDisplay = parsedAns >= 0 && q.options[parsedAns] !== undefined
                ? `${studentDisplayLetterIdx >= 0 ? String.fromCharCode(65 + studentDisplayLetterIdx) + '. ' : ''}${q.options[parsedAns]}`
                : '(No option selected)';
              keyDisplay = `${keyDisplayLetterIdx >= 0 ? String.fromCharCode(65 + keyDisplayLetterIdx) + '. ' : ''}${q.options[q.correct]}`;
            } else {
              studentAnsDisplay = studentAns || '(No answer text)';
              keyDisplay = q.explanation || 'Rubric step key';
            }

            return `
              <div class="card space-y-3 text-xs border border-slate-200">
                <div class="flex justify-between items-center border-b pb-2">
                  <div class="flex items-center gap-2">
                    <span class="font-bold text-slate-900">Question #${idx+1}</span>
                    <span class="px-2 py-0.5 rounded text-[10px] font-bold ${isPerfect ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}">
                      ${isPerfect ? '✅ Perfect Correct' : '⚠️ Needs Review'}
                    </span>
                  </div>
                  <span class="font-bold text-slate-700">${qScore} / ${q.maxPoints} Pts</span>
                </div>

                <div class="font-semibold text-slate-900 space-y-0.5">${formatQuestionText(q.question)}</div>

                <div class="p-2.5 bg-slate-50 rounded-lg border border-slate-200 space-y-1">
                  <div class="text-[11px] text-slate-500">Your Answer:</div>
                  <div class="font-bold text-slate-800 whitespace-pre-line">${escapeHtml(studentAnsDisplay)}</div>
                  ${formatAttachmentHtml(sFileUrl, sFileName, sLinkUrl, 'Your Attached')}
                </div>

                <div class="p-3 bg-teal-50/50 rounded-lg border border-teal-200 space-y-1 text-teal-950">
                  <div class="font-bold text-teal-900 whitespace-pre-line">Correct Key: ${escapeHtml(keyDisplay)}</div>
                  ${q.explanation ? `<div class="text-slate-600 whitespace-pre-line">💡 <b>Explanation:</b> ${escapeHtml(q.explanation)}</div>` : ''}
                </div>

                <div class="pt-1">
                  <div id="dispute-box-${q.id}" class="${disputeText ? 'space-y-2' : 'hidden'}">
                    <textarea id="dispute-input-${q.id}" rows="2" placeholder="Write your dispute or note for this item..." class="inp resize-y">${disputeText}</textarea>
                    <button type="button" onclick="saveStudentDispute('${sub.meetingId}', '${q.id}')" class="btn btn-teal text-[11px] py-1">Submit Dispute</button>
                  </div>
                  <button type="button" id="dispute-btn-${q.id}" onclick="toggleDisputeBox('${q.id}')" class="${disputeText ? 'hidden' : 'inline-flex'} items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg font-semibold text-[11px] cursor-pointer">
                    💬 Submit Dispute / Note for This Item
                  </button>
                  ${disputeText ? `<div class="text-[11px] text-teal-800 font-semibold mt-1">✓ Dispute submitted: "${disputeText}"</div>` : ''}
                </div>
              </div>
            `;
          }).join('')}
        </div>
      `;
    }

    function renderMyProgressView() {
      const mySubs = submissions.filter(x => x.studentId === currentUser.id);
      const scores = mySubs.map(x => x.score);
      const avg = scores.length ? Math.round(scores.reduce((a,b)=>a+b,0)/scores.length) : 0;
      const max = scores.length ? Math.max(...scores) : 0;

      $('stat-avg').innerText = avg;
      $('stat-max').innerText = max;
      $('stat-cnt').innerText = mySubs.length;

      const svg = $('svg-trend-chart');
      if (svg) {
        const w = 600, h = 160;
        if (mySubs.length === 0) {
          svg.innerHTML = `<text x="${w/2}" y="${h/2}" font-size="12" fill="#94a3b8" text-anchor="middle">No submission history available yet.</text>`;
        } else {
          const pts = mySubs.map((s, i) => {
            const px = 50 + (i * (500 / Math.max(1, mySubs.length - 1)));
            const py = h - 30 - ((s.score / 100) * (h - 60));
            return { x: px, y: py, score: s.score };
          });
          let pathD = `M ${pts[0].x} ${pts[0].y}`;
          pts.forEach((p, i) => { if(i>0) pathD += ` L ${p.x} ${p.y}`; });

          svg.innerHTML = `
            <rect width="100%" height="100%" fill="#f8fafc" rx="8" stroke="#e2e8f0"/>
            <line x1="40" y1="20" x2="40" y2="${h-30}" stroke="#cbd5e1" stroke-width="1"/>
            <line x1="40" y1="${h-30}" x2="560" y2="${h-30}" stroke="#cbd5e1" stroke-width="1"/>
            <path d="${pathD}" fill="none" stroke="#0f766e" stroke-width="3" stroke-linecap="round"/>
            ${pts.map(p => `<circle cx="${p.x}" cy="${p.y}" r="5" fill="#0f766e"/><text x="${p.x}" y="${p.y-10}" font-size="10" font-weight="bold" fill="#334155" text-anchor="middle">${p.score}</text>`).join('')}
          `;
        }
      }

      $('student-progress-history-list').innerHTML = mySubs.length === 0
        ? `<div class="text-slate-400 text-xs italic">No submissions yet.</div>`
        : mySubs.map(s => {
            const isHw = s.category === 'homework' || homeworks.some(x => x.id === s.meetingId);
            const taskObj = isHw ? homeworks.find(x => x.id === s.meetingId) : meetings.find(x => x.id === s.meetingId);
            return `
              <div class="p-3 bg-slate-50 border rounded-lg flex justify-between items-center text-xs">
                <div class="space-y-0.5">
                  <div class="flex items-center gap-1.5">
                    <span class="px-1.5 py-0.5 rounded text-[10px] font-bold ${isHw ? 'bg-indigo-100 text-indigo-800' : 'bg-teal-100 text-teal-800'}">${isHw ? '🏠 Homework' : '📝 Worksheet'}</span>
                    <span class="font-bold text-slate-800">${taskObj ? taskObj.title : 'Task'}</span>
                  </div>
                  <div class="text-slate-500">${s.feedback}</div>
                </div>
                <div class="text-right">
                  <div class="font-bold text-teal-800 text-sm">${s.score} pts</div>
                  <div class="text-[10px] text-emerald-600 font-bold">Completed</div>
                </div>
              </div>
            `;
          }).join('');
    }

    function toggleDisputeBox(qId) {
      show(`dispute-box-${qId}`, true);
      show(`dispute-btn-${qId}`, false);
    }

    async function saveStudentDispute(mId, qId) {
      const input = $(`dispute-input-${qId}`);
      const val = input ? input.value.trim() : '';
      await syncFromServer();
      const sub = submissions.find(x => x.studentId === currentUser.id && x.meetingId === mId);
      if (sub) {
        if (!sub.disputes) sub.disputes = {};
        sub.disputes[qId] = val;
        await saveAll();
        renderStudentResults();
        showToast('Dispute submitted successfully!', 'Success', '💬');
      }
    }

    function renderKoreksiView() {
      const mId = $('sel-meet-koreksi').value;
      const roster = students;
      const cList = $('koreksi-students-list');
      if (!cList) return;

      cList.innerHTML = roster.map(s => {
        const sub = submissions.find(x => x.studentId === s.id && x.meetingId === mId);
        const active = activeGradingStudentId === s.id;
        const hasDispute = sub && sub.disputes && Object.values(sub.disputes).some(Boolean);
        return `
          <button type="button" onclick="selectStudentForGrading('${s.id}')" class="w-full text-left p-2.5 rounded-lg border text-xs flex justify-between items-center cursor-pointer ${active ? 'bg-teal-50 border-teal-300 font-bold' : 'bg-slate-50 hover:bg-slate-100'}">
            <div>
              <div class="text-slate-900">${s.name} ${hasDispute ? '💬' : ''}</div>
              <div class="text-[10px] text-slate-500">@${s.username}</div>
            </div>
            <span class="text-[10px] px-2 py-0.5 rounded font-bold ${sub ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200 text-slate-600'}">
              ${sub ? `${sub.score} Pts` : 'Not Submitted'}
            </span>
          </button>
        `;
      }).join('');

      if (!activeGradingStudentId && roster.length > 0) activeGradingStudentId = roster[0].id;
      renderGradingSheetPane();
    }

    function selectStudentForGrading(id) { activeGradingStudentId = id; renderKoreksiView(); }

    function renderGradingSheetPane() {
      const box = $('koreksi-sheet-box');
      const cat = $('sel-cat-koreksi') ? $('sel-cat-koreksi').value : 'lkpd';
      const mId = $('sel-meet-koreksi').value;
      const meet = getTaskList(cat).find(x => x.id === mId);
      const student = students.find(x => x.id === activeGradingStudentId);
      if (!box) return;

      if (!meet || !student) {
        box.innerHTML = `<div class="text-center text-xs text-slate-400 py-12">Select a valid session and student to review.</div>`;
        return;
      }

      const sub = submissions.find(x => x.studentId === student.id && x.meetingId === meet.id);

      if (!sub) {
        box.innerHTML = `<div class="text-center text-xs text-slate-400 py-12">Student ${student.name} has not submitted answers for this ${getTaskCategoryLabel(cat).toLowerCase()} yet.</div>`;
        return;
      }

      box.innerHTML = `
        <div class="border-b pb-2 flex justify-between items-center">
          <div><h3 class="font-bold text-slate-900 text-sm">Review Submission: ${student.name}</h3><p class="text-xs text-slate-500">${meet.title}</p></div>
          <div class="text-xs font-bold px-2.5 py-1 bg-teal-50 border border-teal-200 rounded text-teal-800">Score: ${sub.score} Pts</div>
        </div>

        <form onsubmit="saveTeacherGradeForm(event, '${student.id}', '${meet.id}', '${cat}')" class="space-y-4 text-xs">
          <div class="space-y-4 max-h-[380px] overflow-y-auto pr-1">
            ${(meet.questions || []).map((q, i) => {
              const studentAns = sub.answers && sub.answers[q.id] !== undefined && sub.answers[q.id] !== null ? sub.answers[q.id] : '';
              const sFileUrl = sub.answerFiles ? (sub.answerFiles[q.id] || '') : '';
              const sFileName = sub.answerFileNames ? (sub.answerFileNames[q.id] || '') : '';
              const sLinkUrl = sub.answerLinks ? (sub.answerLinks[q.id] || '') : '';
              const qScore = sub.qScores && sub.qScores[q.id] !== undefined ? sub.qScores[q.id] : 0;
              const dispute = sub.disputes && sub.disputes[q.id] ? sub.disputes[q.id] : '';

              let keyDisplay = q.type === 'pg' ? `${String.fromCharCode(65 + q.correct)}. ${q.options[q.correct]}` : (q.explanation || 'Rubric step key');
              const studentAnsText = q.type === 'pg' && studentAns !== '' && !isNaN(studentAns)
                ? `${String.fromCharCode(65 + parseInt(studentAns))}. ${q.options[parseInt(studentAns)] || ''}`
                : (studentAns || '(None)');

              return `
                <div class="p-3 bg-slate-50 border rounded-lg space-y-2">
                  <div class="font-bold text-slate-900 flex items-start gap-1.5">
                    <span>${i+1}.</span>
                    <div class="flex-1 space-y-0.5">${formatQuestionText(q.question)}</div>
                  </div>

                  <div class="p-2 bg-white rounded border space-y-1.5 text-slate-700">
                    <div>Student Answer: <b class="whitespace-pre-line">${escapeHtml(studentAnsText)}</b></div>
                    ${formatAttachmentHtml(sFileUrl, sFileName, sLinkUrl, 'Student')}
                    <div class="p-2 bg-teal-50/70 border border-teal-200 rounded text-teal-950 mt-1">
                      <div class="whitespace-pre-line"><b>🔑 Answer Key:</b> ${escapeHtml(keyDisplay)}</div>
                      ${q.keywords && q.keywords.length > 0 ? `<div class="text-[11px] text-teal-800 mt-0.5"><b>Auto-Keywords:</b> ${q.keywords.join(', ')}</div>` : ''}
                      ${q.explanation ? `<div class="text-slate-600 mt-0.5 whitespace-pre-line">💡 <b>Explanation:</b> ${escapeHtml(q.explanation)}</div>` : ''}
                    </div>
                    ${dispute ? `<div class="p-1.5 bg-amber-50 border border-amber-200 rounded text-amber-900 font-semibold mt-1">💬 Student Dispute: "${dispute}"</div>` : ''}
                  </div>

                  <div class="grid grid-cols-2 gap-3 pt-1">
                    <div>
                      <label class="font-semibold block mb-1">Score (0 - ${q.maxPoints}):</label>
                      <input type="number" name="score_${q.id}" min="0" max="${q.maxPoints}" value="${qScore}" required class="inp font-bold"/>
                    </div>
                  </div>
                </div>
              `;
            }).join('')}
          </div>

          <div class="space-y-1 pt-2 border-t">
            <label class="font-bold text-slate-800 block">General Teacher Notes:</label>
            <textarea name="generalNote" rows="2" class="inp resize-y">${sub.generalNote || ''}</textarea>
          </div>

          <button type="submit" class="w-full btn btn-teal py-2.5 font-bold">💾 Save Changes & Release Grades</button>
        </form>
      `;
    }

    async function saveTeacherGradeForm(e, sId, mId, category = 'lkpd') {
      e.preventDefault();
      const fd = new FormData(e.target);
      await syncFromServer();
      const meet = getTaskList(category).find(x => x.id === mId);
      const sub = submissions.find(x => x.studentId === sId && x.meetingId === mId);

      if (sub && meet) {
        let totalEarned = 0, totalPossible = 0;
        const qScores = {};

        (meet.questions || []).forEach(q => {
          totalPossible += q.maxPoints;
          const pts = parseInt(fd.get(`score_${q.id}`)) || 0;
          qScores[q.id] = pts;
          totalEarned += pts;
        });

        sub.score = totalPossible > 0 ? Math.round((totalEarned / totalPossible) * 100) : 0;
        sub.qScores = qScores;
        sub.generalNote = fd.get('generalNote');
        sub.graded = true;

        await saveAll();
        renderKoreksiView();
        showToast('Grades and feedback saved successfully!', 'Success', '✅');
      }
    }

    async function onKoreksiMeetingChange() { await syncFromServer(); renderKoreksiView(); }

    function renderTeacherRecapTable() {
      const mId = $('sel-filter-rekap').value;
      const tbody = $('recap-table-body');
      if (!tbody) return;

      renderLiveActivityTable();

      tbody.innerHTML = students.map(s => {
        const sub = submissions.find(x => x.studentId === s.id && x.meetingId === mId);
        const score = sub ? sub.score : '-';
        const passed = sub && sub.score >= 75;
        return `
          <tr class="hover:bg-slate-50">
            <td class="p-2 font-bold text-slate-900">${s.name}</td>
            <td class="p-2 font-mono text-slate-500">@${s.username}</td>
            <td class="p-2">${s.classGroup}</td>
            <td class="p-2"><span class="px-2 py-0.5 rounded text-[10px] font-bold ${sub ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-600'}">${sub ? 'Completed' : 'Not Started'}</span></td>
            <td class="p-2 font-bold text-teal-800">${score}</td>
            <td class="p-2">${sub ? (passed ? '<span class="text-emerald-600 font-bold">Passed (>=75)</span>' : '<span class="text-rose-600 font-bold">Remedial (<75)</span>') : '-'}</td>
          </tr>
        `;
      }).join('');
    }

    function renderAccountsTable() {
      const tbody = $('accounts-table-body');
      if (!tbody) return;

      tbody.innerHTML = students.map(s => `
        <tr class="hover:bg-slate-50 text-xs">
          <td class="p-2 font-mono font-bold text-slate-700">@${s.username}</td>
          <td class="p-2 text-slate-900">${s.name}</td>
          <td class="p-2">${s.classGroup}</td>
          <td class="p-2 font-mono">${s.password}</td>
          <td class="p-2 text-right space-x-2">
            <button type="button" onclick="openModalStudentAccount('${s.id}')" class="text-teal-700 font-bold hover:underline">Edit</button>
            <button type="button" onclick="deleteStudentAccount('${s.id}')" class="text-rose-600 font-bold hover:underline">Delete</button>
          </td>
        </tr>
      `).join('');
    }

    function openModalMateri(mId = null) {
      const isEdit = !!mId;
      const m = isEdit ? materiList.find(x => x.id === mId) : { title: '', category: 'Basic Concepts', formula: '', content: '', attachmentUrl: '', attachmentName: '', linkUrl: '' };
      const box = $('modal-box');

      box.innerHTML = `
        <div class="flex justify-between items-center border-b pb-2">
          <h3 class="font-bold text-slate-900 text-sm">${isEdit ? 'Edit Learning Module' : 'Add New Learning Module'}</h3>
          <button type="button" onclick="closeModal()" class="text-slate-400 font-bold">✕</button>
        </div>
        <form onsubmit="saveMateriSubmit(event, '${mId || ''}')" class="space-y-3 text-xs">
          <div><label class="font-semibold block mb-1">Module Title</label><input type="text" name="title" value="${m.title}" required class="inp"/></div>
          <div><label class="font-semibold block mb-1">Category</label><input type="text" name="category" value="${m.category}" required class="inp"/></div>
          <div><label class="font-semibold block mb-1">Formula (Optional)</label><input type="text" name="formula" value="${m.formula || ''}" placeholder="e.g., AD = MD × n" class="inp font-mono"/></div>
          <div><label class="font-semibold block mb-1">Content Description</label><textarea name="content" rows="3" required class="inp resize-y">${m.content}</textarea></div>
          <div class="p-3 bg-blue-50/70 border border-blue-200 rounded-lg space-y-2">
            <div class="font-bold text-blue-950">📄 Module Attachments (PDF / File & Reference Link)</div>
            <div>
              <label class="font-semibold block mb-1">Upload PDF / Document / Image:</label>
              <input type="file" name="mFile" accept=".pdf,.doc,.docx,.ppt,.pptx,.png,.jpg,.jpeg" class="inp py-1"/>
              ${m.attachmentUrl ? `<div class="text-[11px] text-teal-800 mt-1">Current File: <span class="font-bold">${m.attachmentName || 'Attached File'}</span> (Select a new file above to replace)</div>` : ''}
            </div>
            <div>
              <label class="font-semibold block mb-1">Reference Link URL (Optional):</label>
              <input type="text" name="linkUrl" value="${m.linkUrl || ''}" placeholder="https://example.com" class="inp"/>
            </div>
          </div>
          <div class="flex justify-end gap-2 pt-2 border-t">
            <button type="button" onclick="closeModal()" class="btn btn-s px-3">Cancel</button>
            <button type="submit" id="btn-save-mat" class="btn btn-teal px-4">Save Module</button>
          </div>
        </form>
      `;
      show('modal-container', true);
    }

    async function saveMateriSubmit(e, mId) {
      e.preventDefault();
      const saveBtn = $('btn-save-mat');
      if (saveBtn) { saveBtn.disabled = true; saveBtn.innerText = 'Uploading & Saving...'; }

      const fd = new FormData(e.target);
      await syncFromServer();
      const isEdit = !!mId;
      const prevM = isEdit ? materiList.find(x => x.id === mId) : null;

      let attachmentUrl = prevM ? (prevM.attachmentUrl || '') : '';
      let attachmentName = prevM ? (prevM.attachmentName || '') : '';

      const mFile = fd.get('mFile');
      if (mFile && mFile.size > 0) {
        const uploaded = await uploadFileToServer(mFile);
        if (uploaded) {
          attachmentUrl = uploaded.url;
          attachmentName = uploaded.filename;
        } else {
          if (saveBtn) { saveBtn.disabled = false; saveBtn.innerText = 'Save Module'; }
          return;
        }
      }

      if (isEdit && prevM) {
        prevM.title = fd.get('title');
        prevM.category = fd.get('category');
        prevM.formula = fd.get('formula');
        prevM.content = fd.get('content');
        prevM.attachmentUrl = attachmentUrl;
        prevM.attachmentName = attachmentName;
        prevM.linkUrl = normalizeUrl(fd.get('linkUrl') || '');
      } else {
        materiList.push({
          id: 'm-' + Date.now(),
          title: fd.get('title'),
          category: fd.get('category'),
          formula: fd.get('formula'),
          content: fd.get('content'),
          attachmentUrl,
          attachmentName,
          linkUrl: normalizeUrl(fd.get('linkUrl') || '')
        });
      }
      await saveAll(); closeModal(); renderMateriCards();
      showToast('Module and PDF attachment saved successfully!', 'Saved', '📖');
    }

    function deleteMateri(id) {
      showToast('Are you sure you want to delete this module?', 'Confirm Delete', '⚠️', true, async () => {
        await syncFromServer();
        materiList = materiList.filter(x => x.id !== id);
        await saveAll(); renderMateriCards();
      });
    }

    function openModalMeeting(category = 'lkpd') {
      const isHw = category === 'homework';
      const label = getTaskCategoryLabel(category);
      const box = $('modal-box');
      box.innerHTML = `
        <div class="flex justify-between items-center border-b pb-2">
          <h3 class="font-bold text-slate-900 text-sm">Create ${label} Assignment</h3>
          <button type="button" onclick="closeModal()" class="text-slate-400 font-bold">✕</button>
        </div>
        <form onsubmit="saveMeetingSubmit(event, '${category}')" class="space-y-3 text-xs">
          <div><label class="font-semibold block mb-1">${label} Title *</label><input type="text" name="title" placeholder="${isHw ? 'Homework 2: Map Scale Practice' : 'Session 2: Floor Plans & Area Scale'}" required class="inp"/></div>
          <div><label class="font-semibold block mb-1">Brief Description *</label><textarea name="description" rows="2" placeholder="Summary of the topic..." required class="inp resize-y"></textarea></div>
          <div>
            <label class="font-semibold block mb-1">📋 Work Instructions (Displayed on the pre-start instruction page) *</label>
            <textarea name="instructions" rows="4" required class="inp resize-y">${DEFAULT_INSTRUCTIONS}</textarea>
          </div>
          <div>
            <label class="font-semibold block mb-1">⏱️ Student Work Time Limit (Minutes, 0 = Unlimited)</label>
            <input type="number" name="timeLimit" min="0" max="300" value="${isHw ? 45 : 30}" required class="inp font-bold"/>
          </div>
          <div class="flex justify-end gap-2 pt-2 border-t">
            <button type="button" onclick="closeModal()" class="btn btn-s px-3">Cancel</button>
            <button type="submit" class="btn ${isHw ? 'btn-indigo' : 'btn-teal'} px-4">Create ${label}</button>
          </div>
        </form>
      `;
      show('modal-container', true);
    }

    async function saveMeetingSubmit(e, category = 'lkpd') {
      e.preventDefault();
      const isHw = category === 'homework';
      const fd = new FormData(e.target);
      await syncFromServer();
      const newId = (isHw ? 'hw-' : 'meet-') + Date.now();
      const obj = {
        id: newId,
        title: fd.get('title'),
        description: fd.get('description'),
        instructions: fd.get('instructions'),
        timeLimit: Math.max(0, parseInt(fd.get('timeLimit')) || 0),
        materials: [],
        questions: []
      };
      if (isHw) homeworks.push(obj);
      else meetings.push(obj);

      await saveAll(); closeModal(); populateSelects();
      const selEl = $(isHw ? 'sel-hw-bank' : 'sel-meet-bank');
      if (selEl) selEl.value = newId;
      renderBankQuestions(category);
      showToast(`${getTaskCategoryLabel(category)} created successfully!`, 'Success', '📚');
    }

    function openModalQuestion(qId = null, category = 'lkpd') {
      const isHw = category === 'homework';
      const mId = $(isHw ? 'sel-hw-bank' : 'sel-meet-bank').value;
      const meet = getTaskList(category).find(x => x.id === mId);
      if (!meet) return;
      const q = qId && meet ? meet.questions.find(x => x.id === qId) : null;
      const isEdit = !!q;

      const box = $('modal-box');
      box.innerHTML = `
        <div class="flex justify-between items-center border-b pb-2">
          <h3 class="font-bold text-slate-900 text-sm">${isEdit ? 'Edit Question Item' : 'Add New Question'}</h3>
          <button type="button" onclick="closeModal()" class="text-slate-400 font-bold">✕</button>
        </div>
        <form onsubmit="saveQuestionSubmit(event, '${qId || ''}', '${category}')" class="space-y-3 text-xs">
          <div>
            <label class="font-semibold block mb-1">Question Type *</label>
            <select name="type" id="q-type-sel" onchange="toggleQTypeFields()" class="inp font-bold">
              <option value="pg" ${q && q.type === 'essay' ? '' : 'selected'}>Multiple Choice (MC)</option>
              <option value="essay" ${q && q.type === 'essay' ? 'selected' : ''}>Essay / Step Calculation</option>
            </select>
          </div>

          <div>
            <div class="flex items-center justify-between mb-1">
              <label class="font-semibold">Question Text *</label>
              <span class="text-[10px] text-slate-400">Use Enter or a., b., c., d. for line breaks</span>
            </div>
            <textarea name="question" rows="4" required class="inp resize-y" placeholder="Type scale problem prompt...&#10;a. First sub-question...&#10;b. Second sub-question...">${q ? escapeHtml(q.question) : ''}</textarea>
          </div>

          <div class="p-3 bg-blue-50/70 border border-blue-200 rounded-lg space-y-2">
            <div class="font-bold text-blue-950">📎 Question Attachments (PDF / File & Reference Link)</div>
            <div>
              <label class="font-semibold block mb-1">Upload Question File (PDF, Image, Document):</label>
              <input type="file" name="qFile" class="inp py-1"/>
              ${q && q.attachmentUrl ? `<div class="text-[11px] text-teal-800 mt-1">Current File: <span class="font-bold">${q.attachmentName || 'Attached File'}</span></div>` : ''}
            </div>
            <div>
              <label class="font-semibold block mb-1">Reference Link URL (Optional):</label>
              <input type="text" name="linkUrl" value="${q && q.linkUrl ? escapeHtml(q.linkUrl) : ''}" placeholder="https://..." class="inp"/>
            </div>
          </div>

          <div class="p-3 bg-slate-50 border rounded-lg space-y-2">
            <div class="font-bold text-slate-700">⚙️ Scoring Weight & Points *</div>
            <input type="number" name="maxPoints" value="${q ? q.maxPoints : 25}" required class="inp font-bold"/>
            <div class="text-[10px] text-slate-500">Set maximum points awarded when student answers correctly.</div>
          </div>

          <div id="pg-fields" class="${q && q.type === 'essay' ? 'hidden' : 'grid grid-cols-2 gap-3'}">
            <div><label class="font-semibold block mb-1">Option A</label><input type="text" name="opt0" value="${q && q.options ? escapeHtml(q.options[0] || '') : ''}" class="inp"/></div>
            <div><label class="font-semibold block mb-1">Option B</label><input type="text" name="opt1" value="${q && q.options ? escapeHtml(q.options[1] || '') : ''}" class="inp"/></div>
            <div><label class="font-semibold block mb-1">Option C</label><input type="text" name="opt2" value="${q && q.options ? escapeHtml(q.options[2] || '') : ''}" class="inp"/></div>
            <div><label class="font-semibold block mb-1">Option D</label><input type="text" name="opt3" value="${q && q.options ? escapeHtml(q.options[3] || '') : ''}" class="inp"/></div>
          </div>

          <div id="correct-pg-box" class="${q && q.type === 'essay' ? 'hidden' : ''}">
            <label class="font-semibold block mb-1">Correct Option Key *</label>
            <select name="correct" class="inp font-bold">
              <option value="0" ${q && q.correct === 0 ? 'selected' : ''}>Option A</option>
              <option value="1" ${q && q.correct === 1 ? 'selected' : ''}>Option B</option>
              <option value="2" ${q && q.correct === 2 ? 'selected' : ''}>Option C</option>
              <option value="3" ${q && q.correct === 3 ? 'selected' : ''}>Option D</option>
            </select>
          </div>

          <div class="p-3 bg-teal-50/70 border border-teal-200 rounded-lg space-y-1.5">
            <label class="font-bold text-teal-950 block">🔑 Auto-Grading Keywords (Comma separated)</label>
            <input type="text" name="keywords" value="${q && q.keywords ? escapeHtml(q.keywords.join(', ')) : ''}" placeholder="e.g., 10m, 6m, 60, final_scale" class="inp"/>
            <p class="text-[10px] text-teal-800">If a student's typed answer, uploaded filename, or submitted link matches these keywords, the system automatically grades it as correct.</p>
          </div>

          <div>
            <div class="flex items-center justify-between mb-1">
              <label class="font-semibold">Brief Explanation / Rubric</label>
              <span class="text-[10px] text-slate-400">↕ Drag bottom-right corner to resize</span>
            </div>
            <textarea name="explanation" rows="3" placeholder="e.g., Convert cm to km and explain the step-by-step calculation..." class="inp resize-y">${q && q.explanation ? escapeHtml(q.explanation) : ''}</textarea>
          </div>

          <div class="flex justify-end gap-2 pt-3 border-t">
            <button type="button" onclick="closeModal()" class="btn btn-s px-4 py-2">Cancel</button>
            <button type="submit" id="btn-save-q" class="btn btn-teal px-5 py-2 font-bold">Save</button>
          </div>
        </form>
      `;
      show('modal-container', true);
    }

    function toggleQTypeFields() {
      const t = $('q-type-sel').value;
      const isPg = t === 'pg';
      $('pg-fields').className = isPg ? 'grid grid-cols-2 gap-3' : 'hidden';
      $('correct-pg-box').className = isPg ? '' : 'hidden';
    }

    async function saveQuestionSubmit(e, qId, category = 'lkpd') {
      e.preventDefault();
      const saveBtn = $('btn-save-q');
      if (saveBtn) {
        saveBtn.disabled = true;
        saveBtn.innerText = 'Saving...';
      }

      const isHw = category === 'homework';
      const fd = new FormData(e.target);
      const mId = $(isHw ? 'sel-hw-bank' : 'sel-meet-bank').value;
      await syncFromServer();
      const meet = getTaskList(category).find(x => x.id === mId);
      if (!meet) return;

      const prevQ = qId && meet.questions ? meet.questions.find(x => x.id === qId) : null;
      let attachmentUrl = prevQ ? (prevQ.attachmentUrl || '') : '';
      let attachmentName = prevQ ? (prevQ.attachmentName || '') : '';

      const qFile = fd.get('qFile');
      if (qFile && qFile.size > 0) {
        const uploaded = await uploadFileToServer(qFile);
        if (uploaded) {
          attachmentUrl = uploaded.url;
          attachmentName = uploaded.filename;
        }
      }

      const type = fd.get('type');
      const keywordsRaw = fd.get('keywords');
      const keywordsArr = keywordsRaw ? keywordsRaw.split(',').map(s => s.trim()).filter(Boolean) : [];

      const qData = {
        id: qId || ('q-' + Date.now()),
        type,
        question: fd.get('question'),
        maxPoints: +fd.get('maxPoints'),
        explanation: fd.get('explanation'),
        options: type === 'pg' ? [fd.get('opt0'), fd.get('opt1'), fd.get('opt2'), fd.get('opt3')] : [],
        correct: type === 'pg' ? +fd.get('correct') : 0,
        keywords: keywordsArr,
        attachmentUrl,
        attachmentName,
        linkUrl: normalizeUrl(fd.get('linkUrl') || '')
      };

      if (!meet.questions) meet.questions = [];
      if (qId) {
        const idx = meet.questions.findIndex(x => x.id === qId);
        if (idx >= 0) meet.questions[idx] = qData;
      } else {
        meet.questions.push(qData);
      }

      await saveAll(); closeModal(); renderBankQuestions(category);
      showToast('Question item saved successfully!', 'Success', '📝');
    }

    async function deleteQuestion(mId, qId, category = 'lkpd') {
      await syncFromServer();
      const meet = getTaskList(category).find(x => x.id === mId);
      if (meet) {
        meet.questions = meet.questions.filter(x => x.id !== qId);
        await saveAll(); renderBankQuestions(category);
      }
    }

    function openModalStudentAccount(id) {
      const isEdit = !!id;
      const st = isEdit ? students.find(x => x.id === id) : { username: '', name: '', classGroup: 'Grade 7-A', password: '123' };
      const box = $('modal-box');

      box.innerHTML = `
        <div class="flex justify-between items-center border-b pb-2">
          <h3 class="font-bold text-slate-900 text-sm">${isEdit ? 'Edit Student Account' : 'New Student Account'}</h3>
          <button type="button" onclick="closeModal()" class="text-slate-400 font-bold">✕</button>
        </div>
        <form onsubmit="saveStudentAccountSubmit(event, '${id || ''}')" class="space-y-3 text-xs">
          <div><label class="font-semibold block mb-1">Username</label><input type="text" name="username" value="${st.username}" required class="inp font-mono"/></div>
          <div><label class="font-semibold block mb-1">Full Name</label><input type="text" name="name" value="${st.name}" required class="inp"/></div>
          <div><label class="font-semibold block mb-1">Class Group</label><input type="text" name="classGroup" value="${st.classGroup}" required class="inp"/></div>
          <div><label class="font-semibold block mb-1">Password</label><input type="text" name="password" value="${st.password}" required class="inp"/></div>
          <div class="flex justify-end gap-2 pt-2 border-t">
            <button type="button" onclick="closeModal()" class="btn btn-s px-3">Cancel</button>
            <button type="submit" class="btn btn-teal px-4">Save Account</button>
          </div>
        </form>
      `;
      show('modal-container', true);
    }

    async function saveStudentAccountSubmit(e, id) {
      e.preventDefault();
      const fd = new FormData(e.target);
      await syncFromServer();
      if (id) {
        const st = students.find(x => x.id === id);
        if (st) {
          st.username = fd.get('username');
          st.name = fd.get('name');
          st.classGroup = fd.get('classGroup');
          st.password = fd.get('password');
        }
      } else {
        students.push({
          id: 'std-' + Date.now(),
          username: fd.get('username'),
          name: fd.get('name'),
          classGroup: fd.get('classGroup'),
          password: fd.get('password')
        });
      }
      await saveAll(); closeModal(); renderAccountsTable();
      showToast('Student account saved successfully!', 'Success', '👥');
    }

    function deleteStudentAccount(id) {
      showToast('Delete this student account?', 'Confirm Delete', '⚠️', true, async () => {
        await syncFromServer();
        students = students.filter(x => x.id !== id);
        await saveAll(); renderAccountsTable();
      });
    }

    function closeModal() { show('modal-container', false); }
    function setLang(l) {
      $('lang-btn-en').className = l === 'en' ? "px-2.5 py-1 bg-slate-700 text-white cursor-pointer" : "px-2.5 py-1 text-slate-600 cursor-pointer";
      $('lang-btn-id').className = l === 'id' ? "px-2.5 py-1 bg-slate-700 text-white cursor-pointer" : "px-2.5 py-1 text-slate-600 cursor-pointer";
      drawMapLab(); drawModelLab(); drawFloorLab(); renderMateriCards();
    }

    clearLoginInputs();
    syncFromServer();
  </script>
</body>
</html>
"""

def find_uploaded_file(filename):
    """Search for uploaded files in the primary uploads directory or fallback directories."""
    safe_name = os.path.basename(filename)
    candidate_dirs = [
        app.config["UPLOAD_FOLDER"],
        os.path.join(os.getcwd(), "uploads"),
        os.path.join(os.path.dirname(BASE_DIR), "uploads"),
    ]
    for folder in candidate_dirs:
        full_path = os.path.join(folder, safe_name)
        if os.path.isfile(full_path):
            return folder, full_path
    return None, None

def get_local_ip():
    """Retrieve the local network IP address so other devices on the same Wi-Fi/Hotspot can connect."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip

@app.route("/")
def index():
    return HTML_CONTENT

@app.route("/api/heartbeat", methods=["POST"])
def student_heartbeat():
    data = request.get_json(silent=True) or {}
    student_id = data.get("studentId")
    if not student_id:
        return jsonify({"status": "error"}), 400

    now_ts = time.time()
    now_str = time.strftime("%H:%M:%S", time.localtime(now_ts))
    LIVE_PRESENCE[student_id] = {
        "studentId": student_id,
        "name": data.get("name", ""),
        "username": data.get("username", ""),
        "classGroup": data.get("classGroup", ""),
        "status": data.get("status", "online"),
        "meetingId": data.get("meetingId", ""),
        "meetingTitle": data.get("meetingTitle", ""),
        "startedAt": data.get("startedAt", ""),
        "lastSeen": now_ts,
        "lastSeenText": now_str
    }
    return jsonify({"status": "ok"})

@app.route("/api/heartbeat/offline", methods=["POST"])
def student_offline():
    data = request.get_json(silent=True)
    if data is None and request.data:
        try:
            data = json.loads(request.data.decode("utf-8"))
        except Exception:
            data = {}
    data = data or {}
    student_id = data.get("studentId")
    if student_id and student_id in LIVE_PRESENCE:
        LIVE_PRESENCE[student_id]["lastSeen"] = 0
        LIVE_PRESENCE[student_id]["status"] = "offline"
    return jsonify({"status": "ok"})

@app.route("/api/live-status", methods=["GET"])
def get_live_status():
    now_ts = time.time()
    result = {}
    for sid, info in LIVE_PRESENCE.items():
        # Consider student online if heartbeat was received within the last 12 seconds
        is_online = (now_ts - info.get("lastSeen", 0)) <= 12
        entry = dict(info)
        entry["online"] = is_online
        if not is_online:
            entry["status"] = "offline"
        result[sid] = entry
    return jsonify({"status": "ok", "presence": result})

@app.route("/api/check-file", methods=["GET"])
def check_file():
    url = request.args.get("url", "")
    if not url.startswith("/uploads/"):
        return jsonify({"exists": True})
    safe_name = os.path.basename(url)
    _, full_path = find_uploaded_file(safe_name)
    return jsonify({"exists": bool(full_path and os.path.isfile(full_path))})

@app.route("/uploads/<path:filename>", methods=["GET", "HEAD"])
def serve_upload(filename):
    folder, full_path = find_uploaded_file(filename)
    if not folder or not full_path:
        return jsonify({"status": "error", "message": "File not found in server uploads folder"}), 404
    mime_type, _ = mimetypes.guess_type(full_path)
    return send_from_directory(
        folder,
        os.path.basename(full_path),
        mimetype=mime_type or "application/pdf",
        as_attachment=False
    )

@app.route("/api/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"status": "error", "message": "No file part"}), 400
    f = request.files["file"]
    if not f or f.filename == "":
        return jsonify({"status": "error", "message": "No selected file"}), 400

    orig_name = secure_filename(f.filename) or "document.pdf"
    if "." not in orig_name and "." in f.filename:
        ext = secure_filename(f.filename.rsplit(".", 1)[-1])
        if ext:
            orig_name = f"{orig_name}.{ext}"

    unique_name = f"{uuid.uuid4().hex[:8]}_{orig_name}"
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    save_path = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
    f.save(save_path)

    if not os.path.isfile(save_path) or os.path.getsize(save_path) == 0:
        return jsonify({"status": "error", "message": "Failed to save file to server disk"}), 500

    return jsonify({
        "status": "ok",
        "url": f"/uploads/{unique_name}",
        "filename": f.filename
    })

@app.route("/api/state", methods=["GET"])
def get_state():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                return jsonify(json.load(f))
        except Exception:
            pass
    return jsonify({})

@app.route("/api/state", methods=["POST"])
def save_state():
    data = request.get_json(silent=True) or {}
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    local_ip = get_local_ip()
    print("=" * 60)
    print("🚀 SCALETON SERVER ACTIVE (STANDALONE SINGLE FILE)")
    print(f"📂 Uploads Folder       : {UPLOAD_FOLDER}")
    print(f"💻 Local Access         : http://127.0.0.1:5000")
    print(f"📱 Network Access (LAN) : http://{local_ip}:5000")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5000, debug=False)