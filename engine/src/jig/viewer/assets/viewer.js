// Jig read-only viewer. Plain WebGL2, no libraries, no network. MIT licence (the Jig repo).
// Reads the scene from two <script> blocks in this page: JSON (jig-meta) and a base64,
// zlib-compressed binary block (jig-data) with one quantised mesh per unique part.
"use strict";
(async function () {
  const T0 = performance.now();
  const $ = (id) => document.getElementById(id);
  const meta = JSON.parse($("jig-meta").textContent);
  const status = (s) => { $("status").textContent = s; };

  // ------------------------------------------------------------ data
  async function inflate(b64) {
    const bin = atob(b64.trim());
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
    return await new Response(stream).arrayBuffer();
  }
  const buf = await inflate($("jig-data").textContent);
  const T_DATA = performance.now();

  // ------------------------------------------------------------ 4x4 maths (row-major)
  const I4 = () => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  function mul(a, b) {
    const o = new Array(16);
    for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++) {
      let s = 0;
      for (let k = 0; k < 4; k++) s += a[r * 4 + k] * b[k * 4 + c];
      o[r * 4 + c] = s;
    }
    return o;
  }
  function inv(m) { // rigid motions only: [R t] -> [R^T, -R^T t]
    const o = I4();
    for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) o[r * 4 + c] = m[c * 4 + r];
    for (let r = 0; r < 3; r++) o[r * 4 + 3] = -(o[r * 4] * m[3] + o[r * 4 + 1] * m[7] + o[r * 4 + 2] * m[11]);
    return o;
  }
  const translation = (v) => { const m = I4(); m[3] = v[0]; m[7] = v[1]; m[11] = v[2]; return m; };
  function rotation(axis, deg, origin) {
    const n = Math.hypot(axis[0], axis[1], axis[2]);
    const x = axis[0] / n, y = axis[1] / n, z = axis[2] / n, t = deg * Math.PI / 180;
    const c = Math.cos(t), s = Math.sin(t), C = 1 - c;
    const r = [c + x * x * C, x * y * C - z * s, x * z * C + y * s, 0,
      y * x * C + z * s, c + y * y * C, y * z * C - x * s, 0,
      z * x * C - y * s, z * y * C + x * s, c + z * z * C, 0, 0, 0, 0, 1];
    const o = origin || [0, 0, 0];
    return mul(mul(translation(o), r), translation([-o[0], -o[1], -o[2]]));
  }
  const m12to16 = (m) => [...m, 0, 0, 0, 1];

  // ------------------------------------------------------------ kinematics (as jig.snapshot)
  function jointDelta(j, values) {
    if (values === undefined || values === null) return null;
    if (typeof values === "number") values = { [j.dofs[0].name]: values };
    let slides = I4(), rots = I4();
    for (const d of j.dofs) {
      if (!(d.name in values)) continue;
      const delta = values[d.name] - d.value;
      if (delta === 0) continue;
      if (d.kind === "slide") slides = mul(slides, translation(d.axis.map((a) => a * delta)));
      else rots = mul(rots, rotation(d.axis, delta, d.origin));
    }
    return mul(slides, rots);
  }
  const jointsByName = Object.fromEntries(meta.joints.map((j) => [j.name, j]));
  const saved = meta.instances.map((i) => m12to16(i.m));
  function placementsFor(pose) {
    const T = Array.from({ length: meta.links }, I4);
    for (const [parent, child, name, inverse] of meta.tree) {
      const j = jointsByName[name];
      const d = j && name in pose ? jointDelta(j, pose[name]) : null;
      T[child] = d === null ? T[parent] : mul(T[parent], inverse ? inv(d) : d);
    }
    return meta.instances.map((inst, k) => mul(T[inst.link], saved[k]));
  }

  // ------------------------------------------------------------ GL
  const canvas = $("view");
  const gl = canvas.getContext("webgl2", { antialias: true, preserveDrawingBuffer: true });
  if (!gl) { status("This browser has no WebGL2: the viewer cannot draw."); return; }
  function shader(type, src) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }
  function program(vs, fs) {
    const p = gl.createProgram();
    gl.attachShader(p, shader(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, shader(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {};
    const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); }
    return { p, u };
  }
  const VS = `#version 300 es
  layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNrm; layout(location=2) in float aFace;
  uniform mat4 uModel, uView, uProj; uniform vec2 uShift;
  out vec3 vWorld; out vec3 vNrm; flat out float vFace;
  void main(){ vec4 w = uModel * vec4(aPos,1.0); vWorld = w.xyz; vNrm = mat3(uModel) * aNrm; vFace = aFace;
    gl_Position = uProj * uView * w; gl_Position.xy += uShift * gl_Position.w; }`;
  const FS = `#version 300 es
  precision highp float;
  in vec3 vWorld; in vec3 vNrm; flat in float vFace;
  uniform vec4 uColor; uniform vec4 uClip; uniform int uClipOn; uniform int uHatch; uniform int uMode;
  uniform vec3 uPick; uniform vec3 uEye; uniform float uEdgeBias;
  out vec4 o;
  void main(){
    if (uClipOn == 1 && dot(vWorld, uClip.xyz) + uClip.w > 0.0) discard;
    if (uMode == 1) { // pick: instance id, or face id in part view
      float id = uPick.x > 0.5 ? vFace + 1.0 : uPick.y;
      o = vec4(mod(id, 256.0) / 255.0, mod(floor(id / 256.0), 256.0) / 255.0, floor(id / 65536.0) / 255.0, 1.0);
      return; }
    if (uMode == 2) { o = uColor; return; } // edges
    vec3 n = normalize(vNrm); vec3 v = normalize(uEye - vWorld);
    vec3 base = uColor.rgb;
    if (!gl_FrontFacing) { n = -n; base *= 0.5; } // inside a cut
    if (dot(n, v) < 0.0) n = -n;
    vec3 l1 = normalize(v + vec3(0.3, 0.2, 0.6)); vec3 l2 = normalize(vec3(-0.5, -0.4, 0.3));
    float d = 0.34 + 0.56 * max(dot(n, l1), 0.0) + 0.16 * max(dot(n, l2), 0.0);
    float sp = pow(max(dot(n, normalize(l1 + v)), 0.0), 40.0) * 0.18;
    vec3 c = base * d + sp;
    if (uHatch == 1 && mod(gl_FragCoord.x - gl_FragCoord.y, 9.0) < 3.0) c = mix(c, vec3(1.0), 0.6);
    o = vec4(c, uColor.a); }`;
  const prog = program(VS, FS);

  // meshes: dequantise, normals, upload
  const meshes = meta.meshes.map((rec) => {
    const q = new Uint16Array(buf, rec.v[0], rec.v[1]);
    const nv = rec.v[1] / 3;
    const pos = new Float32Array(rec.v[1]);
    for (let i = 0; i < nv; i++) for (let k = 0; k < 3; k++) pos[i * 3 + k] = rec.lo[k] + q[i * 3 + k] / 65535 * rec.span[k];
    const IT = rec.idx === 16 ? Uint16Array : Uint32Array;
    const tri = new IT(buf, rec.t[0], rec.t[1]);
    const edg = new IT(buf, rec.e[0], rec.e[1]);
    const nrm = new Float32Array(rec.v[1]);
    for (let t = 0; t < tri.length; t += 3) {
      const a = tri[t] * 3, b = tri[t + 1] * 3, c = tri[t + 2] * 3;
      const ux = pos[b] - pos[a], uy = pos[b + 1] - pos[a + 1], uz = pos[b + 2] - pos[a + 2];
      const vx = pos[c] - pos[a], vy = pos[c + 1] - pos[a + 1], vz = pos[c + 2] - pos[a + 2];
      const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
      for (const p of [a, b, c]) { nrm[p] += nx; nrm[p + 1] += ny; nrm[p + 2] += nz; }
    }
    const face = new Float32Array(nv);
    if (rec.f) { const f = new Uint16Array(buf, rec.f[0], rec.f[1]); for (let i = 0; i < nv; i++) face[i] = f[i]; }
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    const put = (loc, data, size) => {
      const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
    };
    put(0, pos, 3); put(1, nrm, 3); put(2, face, 1);
    const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, tri, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    const evao = gl.createVertexArray(); gl.bindVertexArray(evao);
    const pb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, pb); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    gl.vertexAttrib3f(1, 0, 0, 1); gl.vertexAttrib1f(2, 0);
    const eb = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, eb); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, edg, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao, evao, count: tri.length, ecount: edg.length, itype: rec.idx === 16 ? gl.UNSIGNED_SHORT : gl.UNSIGNED_INT };
  });

  // ------------------------------------------------------------ state
  const PALETTE = ["#e8743b", "#3b7de8", "#2fa36b", "#c44fd0", "#d9b02c", "#1fb5c4", "#e04b6a", "#8c564b", "#7f7f7f", "#bcbd22", "#17becf", "#9467bd"];
  const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  const state = {
    pose: Object.assign({}, meta.pose), showHidden: true, edges: true, labels: true,
    colorBy: meta.kind === "part" ? "part" : "subsystem", off: new Set(["field"]), highlight: null,
    clipAxis: -1, clipValue: 0, clipFlip: false, dirty: true,
  };
  let placements = placementsFor(state.pose);
  const groupsOf = (key) => [...new Set(meta.instances.map((i) => i[key]))];
  const subs = groupsOf("sub"), mats = groupsOf("mat");
  function colorOf(k) {
    const inst = meta.instances[k];
    if (state.highlight) return state.highlight.has(inst.id) ? hex("#e01b24") : [0.78, 0.8, 0.83];
    if (inst.sub === "field") return [0.72, 0.74, 0.76];
    if (state.colorBy === "subsystem") return hex(PALETTE[subs.indexOf(inst.sub) % PALETTE.length]);
    if (state.colorBy === "material") return hex(PALETTE[mats.indexOf(inst.mat) % PALETTE.length]);
    if (state.colorBy === "part") return hex("#e8743b");
    return [0.66, 0.71, 0.76];
  }
  const visible = (k) => { const i = meta.instances[k]; return !state.off.has(i.sub) && (state.showHidden || !i.hidden); };

  // ------------------------------------------------------------ camera
  const lo = meta.bbox[0], hi = meta.bbox[1];
  const centre = [0, 1, 2].map((k) => (lo[k] + hi[k]) / 2);
  const radius = Math.max(1, 0.5 * Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]));
  const cam = { target: centre.slice(), yaw: -Math.PI / 4 - Math.PI / 2, pitch: 0.55, dist: radius * 4.2, fov: 30 };
  function setView(name) {
    const v = { iso: [-Math.PI * 0.75, 0.55], front: [-Math.PI / 2, 0], back: [Math.PI / 2, 0], top: [-Math.PI / 2, Math.PI / 2 - 1e-3],
      right: [0, 0], left: [Math.PI, 0] }[name];
    cam.yaw = v[0]; cam.pitch = v[1]; cam.target = centre.slice(); cam.dist = radius * 4.2; state.dirty = true;
  }
  setView("iso");
  function eye() {
    const cp = Math.cos(cam.pitch);
    return [cam.target[0] + cam.dist * cp * Math.cos(cam.yaw), cam.target[1] + cam.dist * cp * Math.sin(cam.yaw), cam.target[2] + cam.dist * Math.sin(cam.pitch)];
  }
  function basis() {
    const e = eye(), f = [0, 1, 2].map((k) => cam.target[k] - e[k]);
    const fl = Math.hypot(...f); const F = f.map((x) => x / fl);
    let R = [F[1], -F[0], 0]; // F x Z
    const rl = Math.hypot(...R) || 1; R = R.map((x) => x / rl);
    const U = [R[1] * F[2] - R[2] * F[1], R[2] * F[0] - R[0] * F[2], R[0] * F[1] - R[1] * F[0]];
    return { e, F, R, U };
  }
  function viewMatrix() { // column-major for GL
    const { e, F, R, U } = basis();
    return new Float32Array([R[0], U[0], -F[0], 0, R[1], U[1], -F[1], 0, R[2], U[2], -F[2], 0,
      -(R[0] * e[0] + R[1] * e[1] + R[2] * e[2]), -(U[0] * e[0] + U[1] * e[1] + U[2] * e[2]), F[0] * e[0] + F[1] * e[1] + F[2] * e[2], 1]);
  }
  function projMatrix(aspect) {
    const f = 1 / Math.tan(cam.fov * Math.PI / 360), n = cam.dist * 0.02, fr = cam.dist + radius * 4;
    return new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (fr + n) / (n - fr), -1, 0, 0, 2 * fr * n / (n - fr), 0]);
  }
  const toGL = (m) => new Float32Array([m[0], m[4], m[8], 0, m[1], m[5], m[9], 0, m[2], m[6], m[10], 0, m[3], m[7], m[11], 1]);
  function project(p, V, P, w, h) {
    const x = p[0], y = p[1], z = p[2];
    const vx = V[0] * x + V[4] * y + V[8] * z + V[12], vy = V[1] * x + V[5] * y + V[9] * z + V[13], vz = V[2] * x + V[6] * y + V[10] * z + V[14];
    const cx = P[0] * vx, cy = P[5] * vy, cw = -vz;
    if (cw <= 0) return null;
    return [(cx / cw * 0.5 + 0.5) * w, (1 - (cy / cw * 0.5 + 0.5)) * h];
  }

  // ------------------------------------------------------------ drawing
  function clipPlane() {
    if (state.clipAxis < 0) return null;
    const n = [0, 0, 0]; n[state.clipAxis] = state.clipFlip ? -1 : 1;
    return [n[0], n[1], n[2], -state.clipValue * n[state.clipAxis]];
  }
  function draw(pickMode) {
    const w = canvas.width, h = canvas.height;
    gl.viewport(0, 0, w, h);
    gl.clearColor(pickMode ? 0 : 1, pickMode ? 0 : 1, pickMode ? 0 : 1, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.useProgram(prog.p);
    const V = viewMatrix(), P = projMatrix(w / h);
    gl.uniformMatrix4fv(prog.u.uView, false, V); gl.uniformMatrix4fv(prog.u.uProj, false, P);
    gl.uniform3fv(prog.u.uEye, eye());
    const cp = clipPlane();
    gl.uniform1i(prog.u.uClipOn, cp ? 1 : 0); if (cp) gl.uniform4fv(prog.u.uClip, cp);
    gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1, 1);
    for (let k = 0; k < meta.instances.length; k++) {
      if (!visible(k)) continue;
      const inst = meta.instances[k], m = meshes[inst.mesh];
      gl.uniformMatrix4fv(prog.u.uModel, false, toGL(placements[k]));
      gl.uniform1i(prog.u.uMode, pickMode ? 1 : 0);
      gl.uniform3f(prog.u.uPick, meta.kind === "part" ? 1 : 0, k + 1, 0);
      const c = colorOf(k);
      gl.uniform4f(prog.u.uColor, c[0], c[1], c[2], 1);
      gl.uniform1i(prog.u.uHatch, inst.hidden ? 1 : 0);
      gl.bindVertexArray(m.vao); gl.drawElements(gl.TRIANGLES, m.count, m.itype, 0);
    }
    gl.disable(gl.POLYGON_OFFSET_FILL);
    if (!pickMode && state.edges) {
      gl.uniform1i(prog.u.uMode, 2);
      // WebGL lines are one device pixel: draw them a few times, a pixel apart, for ~2 px
      const dpr = canvas.width / Math.max(canvas.clientWidth, 1), px = 2 / w, py = 2 / h;
      const shifts = dpr > 1.5 ? [[0, 0], [px, 0], [0, py], [px, py]] : [[0, 0], [px * 0.7, py * 0.7]];
      for (let k = 0; k < meta.instances.length; k++) {
        if (!visible(k)) continue;
        const inst = meta.instances[k], m = meshes[inst.mesh];
        gl.uniformMatrix4fv(prog.u.uModel, false, toGL(placements[k]));
        const dark = inst.sub === "field" ? 0.55 : 0.15;
        gl.uniform4f(prog.u.uColor, dark, dark + 0.01, dark + 0.03, 1);
        gl.bindVertexArray(m.evao);
        for (const sh of shifts) { gl.uniform2f(prog.u.uShift, sh[0], sh[1]); gl.drawElements(gl.LINES, m.ecount, m.itype, 0); }
      }
      gl.uniform2f(prog.u.uShift, 0, 0);
    }
    gl.bindVertexArray(null);
    return { V, P };
  }

  // labels (holes, findings) as HTML over the canvas
  const overlay = $("overlay");
  const labels = [];
  function addLabel(text, at, cls, onclick, title, ends) {
    const el = document.createElement("button");
    el.className = "lab " + cls; el.textContent = text; if (title) el.title = title;
    el.addEventListener("click", (ev) => { ev.stopPropagation(); onclick(); });
    overlay.appendChild(el); labels.push({ el, at, ends });
  }
  for (const h of meta.holes) {
    addLabel(h.id, h.at, "hole", () => copy(h.id, `hole dia ${h.diameter_mm} mm${h.group ? "; " + h.group : ""}`),
      `dia ${h.diameter_mm} mm`, h.ends && h.ends.length ? h.ends : null);
  }
  for (const f of meta.findings) {
    addLabel("!", f.at, "finding " + f.severity, () => showFinding(f), f.summary);
  }
  function placeLabels(V, P) {
    const w = canvas.clientWidth, h = canvas.clientHeight, cp = clipPlane();
    for (const l of labels) {
      let p = l.at;
      if (l.ends) { // the hole's end nearer the eye, so the label sits on the open side
        const e = eye(), d = (a) => (a[0] - e[0]) ** 2 + (a[1] - e[1]) ** 2 + (a[2] - e[2]) ** 2;
        p = d(l.ends[0]) < d(l.ends[1]) ? l.ends[0] : l.ends[1];
      }
      const q = project(p, V, P, w, h);
      const cut = cp && p[0] * cp[0] + p[1] * cp[1] + p[2] * cp[2] + cp[3] > 0;
      if (!q || !state.labels || cut || q[0] < 0 || q[1] < 0 || q[0] > w || q[1] > h) { l.el.style.display = "none"; continue; }
      l.el.style.display = ""; l.el.style.transform = `translate(${q[0]}px, ${q[1]}px) translate(-50%, -50%)`;
    }
  }

  let FIRST = null;
  function frame() {
    if (state.dirty) {
      state.dirty = false;
      const { V, P } = draw(false);
      placeLabels(V, P);
      if (FIRST === null) {
        FIRST = performance.now();
        window.jigViewer.stats = { data_ms: T_DATA - T0, first_frame_ms: FIRST - T0, instances: meta.instances.length,
          meshes: meta.meshes.length, triangles: meta.meshes.reduce((s, m) => s + m.triangles, 0) };
        status(`${meta.title}: ${meta.instances.length} parts, drawn in ${(FIRST - T0).toFixed(0)} ms. Click a part to copy its name.`);
      }
    }
    requestAnimationFrame(frame);
  }
  function resize() {
    const r = canvas.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.round(r.width * dpr)); canvas.height = Math.max(1, Math.round(r.height * dpr));
    state.dirty = true;
  }
  window.addEventListener("resize", resize);

  // ------------------------------------------------------------ picking and copying
  const fb = gl.createFramebuffer();
  function pick(x, y) {
    const w = canvas.width, h = canvas.height;
    const tex = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, tex); gl.renderbufferStorage(gl.RENDERBUFFER, gl.RGBA8, w, h);
    const dep = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, dep); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, h);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, tex);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, dep);
    gl.disable(gl.BLEND);
    draw(true);
    const px = new Uint8Array(4);
    const dpr = canvas.width / canvas.clientWidth;
    gl.readPixels(Math.round(x * dpr), Math.round(h - y * dpr), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.deleteRenderbuffer(tex); gl.deleteRenderbuffer(dep);
    state.dirty = true;
    return px[0] + px[1] * 256 + px[2] * 65536;
  }
  function copy(text, info) {
    const done = () => status(`Copied "${text}"` + (info ? `  (${info})` : ""));
    const fallback = () => {
      const t = document.createElement("textarea"); t.value = text; document.body.appendChild(t); t.select();
      try { document.execCommand("copy"); } catch (e) { /* the status line still shows it */ }
      t.remove(); done();
    };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done, fallback); else fallback();
    window.jigViewer.lastCopied = text;
  }
  function clickAt(x, y) {
    const id = pick(x, y);
    if (!id) { status("Nothing there."); return; }
    if (meta.kind === "part") {
      const f = meta.faces[id - 1];
      if (!f) return;
      copy(f.id, `${f.type} face, ${f.area_mm2} mm2` + (f.normal ? `, normal ${f.normal.map((v) => +v.toFixed(2)).join(", ")}` : "") + (f.radius_mm ? `, radius ${f.radius_mm} mm` : ""));
    } else {
      const inst = meta.instances[id - 1];
      copy(inst.name.replace(/:\d+$/, ""), `${inst.id}${inst.hidden ? ", hidden in CAD" : ""}, ${inst.sub}`);
    }
  }

  // ------------------------------------------------------------ mouse
  let drag = null;
  canvas.addEventListener("contextmenu", (e) => e.preventDefault());
  canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, b: e.button, shift: e.shiftKey, moved: false }; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 2) drag.moved = true;
    drag.x = e.clientX; drag.y = e.clientY;
    if (drag.b === 2 || drag.b === 1 || drag.shift) {
      const { R, U } = basis(), s = cam.dist * 0.0016;
      for (let k = 0; k < 3; k++) cam.target[k] += (-dx * R[k] + dy * U[k]) * s;
    } else {
      cam.yaw -= dx * 0.008; cam.pitch = Math.max(-1.55, Math.min(1.55, cam.pitch + dy * 0.008));
    }
    state.dirty = true;
  });
  canvas.addEventListener("pointerup", (e) => {
    if (drag && !drag.moved && drag.b === 0) { const r = canvas.getBoundingClientRect(); clickAt(e.clientX - r.left, e.clientY - r.top); }
    drag = null;
  });
  canvas.addEventListener("wheel", (e) => { e.preventDefault(); cam.dist *= Math.exp(e.deltaY * 0.0012); state.dirty = true; }, { passive: false });

  // ------------------------------------------------------------ panel
  const fmt = (v) => (Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(1));
  $("title").textContent = meta.title;
  for (const v of ["iso", "front", "top", "right"]) {
    const b = document.createElement("button"); b.textContent = v; b.onclick = () => setView(v); $("views").appendChild(b);
  }
  $("show-hidden").onchange = (e) => { state.showHidden = e.target.checked; state.dirty = true; };
  $("edges").onchange = (e) => { state.edges = e.target.checked; state.dirty = true; };
  $("labels").onchange = (e) => { state.labels = e.target.checked; state.dirty = true; };
  $("color-by").value = state.colorBy === "part" ? "neutral" : state.colorBy;
  $("color-by").onchange = (e) => { state.colorBy = e.target.value; state.highlight = null; legend(); state.dirty = true; };
  if (meta.kind === "part") { $("color-row").style.display = "none"; $("hidden-row").style.display = "none"; }
  // section plane
  const clipSlider = $("clip-value");
  function setClipAxis(a) {
    state.clipAxis = a;
    clipSlider.disabled = a < 0;
    if (a >= 0) { clipSlider.min = lo[a] - 1; clipSlider.max = hi[a] + 1; clipSlider.step = (hi[a] - lo[a]) / 400 || 0.1; state.clipValue = (lo[a] + hi[a]) / 2; clipSlider.value = state.clipValue; }
    $("clip-read").textContent = a < 0 ? "" : `${"XYZ"[a]} = ${fmt(state.clipValue)} mm`;
    state.dirty = true;
  }
  $("clip-axis").onchange = (e) => setClipAxis(+e.target.value);
  clipSlider.oninput = (e) => { state.clipValue = +e.target.value; $("clip-read").textContent = `${"XYZ"[state.clipAxis]} = ${fmt(state.clipValue)} mm`; state.dirty = true; };
  $("clip-flip").onchange = (e) => { state.clipFlip = e.target.checked; state.dirty = true; };
  setClipAxis(-1);
  // subsystems (and legend colours)
  function legend() {
    const box = $("groups"); box.innerHTML = "";
    const key = state.colorBy === "material" ? mats : subs;
    for (const s of subs) {
      const row = document.createElement("label"); row.className = "row";
      const cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = !state.off.has(s);
      cb.onchange = () => { if (cb.checked) state.off.delete(s); else state.off.add(s); state.dirty = true; };
      const sw = document.createElement("span"); sw.className = "sw";
      sw.style.background = state.colorBy === "subsystem" && s !== "field" ? PALETTE[subs.indexOf(s) % PALETTE.length] : "#b0b6be";
      const n = meta.instances.filter((i) => i.sub === s).length;
      const hid = meta.instances.filter((i) => i.sub === s && i.hidden).length;
      row.append(cb, sw, document.createTextNode(` ${s} (${n}${hid ? `, ${hid} hidden` : ""})`));
      box.appendChild(row);
    }
    const mbox = $("materials"); mbox.innerHTML = "";
    if (state.colorBy === "material") for (const m of key) {
      const row = document.createElement("div"); row.className = "row";
      const sw = document.createElement("span"); sw.className = "sw"; sw.style.background = PALETTE[mats.indexOf(m) % PALETTE.length];
      row.append(sw, document.createTextNode(" " + m)); mbox.appendChild(row);
    }
  }
  legend();
  if (meta.kind === "part") $("groups-box").style.display = "none";
  // joints
  const sliders = {};
  function setPose(p) {
    state.pose = Object.assign({}, p); placements = placementsFor(state.pose);
    for (const [k, s] of Object.entries(sliders)) { const v = s.get(); s.input.value = v; s.read.textContent = s.text(v); }
    state.dirty = true;
  }
  for (const j of meta.joints) {
    if (!j.moves) continue;
    for (const d of j.dofs) {
      const multi = j.dofs.length > 1, unit = d.kind === "rotate" ? "deg" : "mm";
      let mn = d.min, mx = d.max;
      if (mn === null || mx === null) { if (d.kind !== "rotate") continue; mn = d.value - 180; mx = d.value + 180; }
      if (mx - mn < 1e-9) continue;
      const row = document.createElement("div"); row.className = "joint";
      const name = document.createElement("div"); name.className = "jn";
      name.textContent = multi ? `${j.name}.${d.name}` : j.name;
      name.title = `Click to copy. ${j.type}, ${j.moves} parts move${d.min === null || d.max === null ? ", no limits in the CAD" : ""}`;
      name.onclick = () => copy(name.textContent, `joint, ${fmt(mn)} to ${fmt(mx)} ${unit}`);
      const input = document.createElement("input"); input.type = "range"; input.min = mn; input.max = mx; input.step = (mx - mn) / 500;
      const read = document.createElement("span"); read.className = "jv";
      const get = () => { const v = state.pose[j.name]; if (v === undefined) return d.value; return typeof v === "number" ? v : (v[d.name] ?? d.value); };
      const text = (v) => `${fmt(+v)} ${unit}`;
      input.value = get(); read.textContent = text(get());
      input.oninput = () => {
        const v = +input.value;
        if (multi) state.pose[j.name] = Object.assign({}, typeof state.pose[j.name] === "object" ? state.pose[j.name] : {}, { [d.name]: v });
        else state.pose[j.name] = v;
        placements = placementsFor(state.pose); read.textContent = text(v); state.dirty = true;
      };
      sliders[`${j.name}.${d.name}`] = { input, read, get, text };
      row.append(name, input, read); $("joints").appendChild(row);
    }
  }
  if (!Object.keys(sliders).length) $("joints-box").style.display = "none";
  $("pose-reset").onclick = () => { state.highlight = null; setPose(meta.pose); };
  // findings
  function showFinding(f) {
    state.highlight = new Set(f.parts); setPose(Object.assign({}, meta.pose, f.pose || {}));
    cam.target = f.at.slice(); cam.dist = Math.min(cam.dist, radius * 1.8); state.dirty = true;
    copy(f.id, f.summary);
    $("finding-text").textContent = `${f.severity.toUpperCase()} ${f.id}: ${f.summary}`;
  }
  if (meta.findings.length) {
    for (const f of meta.findings) {
      const b = document.createElement("button"); b.className = "fl " + f.severity; b.textContent = `${f.id}`; b.title = f.summary;
      b.onclick = () => showFinding(f); $("findings").appendChild(b);
    }
  } else $("findings-box").style.display = "none";
  // holes and faces (one part)
  if (meta.kind === "part") {
    for (const h of meta.holes) {
      const b = document.createElement("button"); b.className = "fl"; b.textContent = h.id; b.title = `dia ${h.diameter_mm} mm`;
      b.onclick = () => copy(h.id, `hole dia ${h.diameter_mm} mm`); $("holes").appendChild(b);
    }
    $("faces-note").textContent = `${meta.faces.length} faces (F1 to F${meta.faces.length}): click one to copy its id.`;
  } else $("holes-box").style.display = "none";

  window.jigViewer = { meta, placementsFor, setPose, setView, state, cam, copy, clickAt, pick, stats: null, lastCopied: null };
  resize();
  requestAnimationFrame(frame);
})().catch((e) => { const s = document.getElementById("status"); if (s) s.textContent = "Viewer error: " + e.message; console.error(e); });
