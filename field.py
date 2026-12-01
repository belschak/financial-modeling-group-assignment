"""Live background of the masthead stage: a slow aurora with contour lines that the pointer lights up, bends and
swirls; a click or tap sends a ripple. Ported from the team's ClaimDesk landing (one WebGL quad, one fragment shader),
recoloured to the app's navy and ochre for the light and the dark stage.

Pure presentation; it changes no number. Cheap by design: rendered at a fraction of CSS resolution, paused while the
stage is off screen (so it costs nothing during the replay further down) and in hidden tabs, drops resolution and then
freezes when frames come late. Reduced motion: one still frame. No WebGL: nothing is drawn and the stage keeps its
static orb.
"""
from __future__ import annotations

import re

CSS = """
<style>
  .stage > canvas.bp-field { position: absolute !important; inset: 0; width: 100%; height: 100%; display: block; z-index: -1;
    pointer-events: none; opacity: 0; transition: opacity .9s ease; }
  .stage > canvas.bp-field.on { opacity: 1; }
  .stage.has-field .stg-orb { display: none; }
  @media (prefers-reduced-motion: reduce) { .stage > canvas.bp-field { transition: none; } }
</style>
"""

JS = r"""
(function () {
  if (window.__bpField) return; window.__bpField = true;
  var VERT = "attribute vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }";
  var FRAG = [
    "#ifdef GL_FRAGMENT_PRECISION_HIGH", "precision highp float;", "#else", "precision mediump float;", "#endif",
    "uniform vec2 uRes; uniform float uT; uniform vec2 uM; uniform vec2 uV; uniform float uE; uniform vec3 uR; uniform float uMob;",
    "uniform vec3 uA; uniform vec3 uB; uniform float uG;",
    "float h(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }",
    "float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);",
    "  return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }",
    "float fbm(vec2 p){ float a = .5, s = 0.; for (int i = 0; i != 4; i++){ s += a*n(p); p = p*2.03 + 1.7; a *= .5; } return s; }",
    "void main(){",
    "  vec2 uv = gl_FragCoord.xy / uRes; float asp = uRes.x / uRes.y;",
    "  vec2 p = vec2(uv.x * asp, uv.y), m = vec2(uM.x * asp, uM.y);",
    "  vec2 dm = p - m; float d = length(dm);",
    "  float infl = exp(-d*d*5.0); float a = infl * (0.35 + uE * 1.6);",
    "  dm = mat2(cos(a), -sin(a), sin(a), cos(a)) * dm;",
    "  vec2 q = m + dm - uV * infl * 0.9;",
    "  q *= mix(1.0, 1.9, uMob);",
    "  float t = uT * 0.045;",
    "  vec2 w = vec2(fbm(q*1.3 + vec2(0.0, t)), fbm(q*1.3 + vec2(5.2, -t)));",
    "  float f = fbm(q*1.5 + w*1.9 + vec2(t*0.6, 0.0));",
    "  vec3 col = mix(uA, uB, smoothstep(0.3, 0.8, w.x) * 0.55);",
    "  float body = smoothstep(0.42, 0.78, f);",
    "  float k = f * 6.5; float ln = abs(fract(k) - 0.5);",
    "  float line = 1.0 - smoothstep(0.0, 0.07, ln);",
    "  float lit = 0.05 + exp(-d*d*7.0) * (0.8 + uE * 0.9);",
    "  float rt = uT - uR.z; vec2 rp = vec2(uR.x * asp, uR.y); float rd = length(p - rp);",
    "  float ring = (rt > 0.0 && 2.2 > rt) ? exp(-pow((rd - rt*0.8)*10.0, 2.0)) * exp(-rt*1.4) : 0.0;",
    // calm behind the headline (top left on desktop, the whole text column on phones), stronger at the right edge
    "  float calm = smoothstep(0.08, 0.62, length((uv - vec2(uMob > 0.5 ? 0.5 : 0.26, 0.62)) * (uMob > 0.5 ? vec2(0.7, 0.9) : vec2(1.3, 1.5))));",
    "  float glow = exp(-d*d*10.0) * (0.26 + uE * 0.4);",
    "  float base = body * (0.16 + 0.22 * calm) * (1.0 - 0.45 * uMob);",
    "  float hand = line * lit * (0.08 + 0.47 * calm) + ring * 0.9 + glow;",
    "  float alpha = (base * 0.25 + hand * 0.55) * uG;",
    "  vec3 c = mix(col, uA, clamp(line * lit + ring + glow * 1.5, 0.0, 1.0));",
    "  alpha = clamp(alpha + (h(gl_FragCoord.xy + uT) - 0.5) * 0.006, 0.0, 0.4);",
    "  gl_FragColor = vec4(c * alpha, alpha);",
    "}"].join("\n");
  // navy + ochre on the light stage, light blue + amber on the dark one (gain lifts the faint wash on black)
  var PAL = { light: { a: [0.18, 0.41, 0.66], b: [0.75, 0.54, 0.17], g: 1.3 },
              dark: { a: [0.35, 0.66, 1.0], b: [0.96, 0.71, 0.27], g: 1.45 } };
  var still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var touch = window.matchMedia && window.matchMedia("(hover: none)").matches;
  var cur = null;   // the running instance: { cv, stage, stop }

  function start(stage) {
    var cv = document.createElement("canvas"); cv.className = "bp-field"; cv.setAttribute("aria-hidden", "true");
    stage.insertBefore(cv, stage.firstChild);
    var gl = cv.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false,
                                      powerPreference: "low-power" });
    if (!gl) { cv.remove(); return { cv: cv, stage: stage, stop: function () {} }; }
    function sh(type, src) { var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; }
    var pr = gl.createProgram();
    gl.attachShader(pr, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FRAG)); gl.linkProgram(pr);
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) { cv.remove(); return { cv: cv, stage: stage, stop: function () {} }; }
    gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    var loc = gl.getAttribLocation(pr, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    var U = {}; ["uRes", "uT", "uM", "uV", "uE", "uR", "uMob", "uA", "uB", "uG"].forEach(function (k) { U[k] = gl.getUniformLocation(pr, k); });
    stage.classList.add("has-field");

    var scale = touch ? 0.34 : 0.5, minDt = touch ? 1000 / 31 : 0, theme = "";
    function size() {
      var w = cv.clientWidth, hh = cv.clientHeight;
      cv.width = Math.max(1, Math.round(Math.min(w * scale, 900)));
      cv.height = Math.max(1, Math.round(hh * (cv.width / Math.max(1, w))));
      gl.viewport(0, 0, cv.width, cv.height); gl.uniform2f(U.uRes, cv.width, cv.height); gl.uniform1f(U.uMob, w < 640 ? 1 : 0);
    }
    size();
    var tx = 0.75, ty = 0.6, mx = 0.75, my = 0.6, vx = 0, vy = 0, e = 0, lastInput = -1e9, rip = [0.5, 0.5, -10];
    var t0 = performance.now();
    function now() { return (performance.now() - t0) / 1000; }
    function local(cx, cy) { var r = cv.getBoundingClientRect(); return [(cx - r.left) / Math.max(1, r.width), 1 - (cy - r.top) / Math.max(1, r.height)]; }
    function onMove(ev) { var q = local(ev.clientX, ev.clientY); if (q[1] < -0.2 || q[1] > 1.2) return; tx = q[0]; ty = q[1]; lastInput = now(); kick(); }
    function onDown(ev) { var q = local(ev.clientX, ev.clientY); if (q[1] < 0 || q[1] > 1 || q[0] < 0 || q[0] > 1) return;
      rip = [q[0], q[1], now()]; tx = q[0]; ty = q[1]; lastInput = now(); e = Math.min(1, e + 0.5); kick(); }
    function onScroll() { e = Math.min(1, e + 0.08); kick(); }
    var raf = 0, visible = true, last = 0, slow = 0, frames = 0, frozen = false;
    function draw(t) {
      var th = document.documentElement.getAttribute("data-bp-theme") === "dark" ? "dark" : "light";
      if (th !== theme) { theme = th; var P = PAL[th]; gl.uniform3fv(U.uA, P.a); gl.uniform3fv(U.uB, P.b); gl.uniform1f(U.uG, P.g); }
      if (t - lastInput > 2.4) { tx = 0.62 + Math.cos(t * 0.23) * 0.3; ty = 0.55 + Math.sin(t * 0.31) * 0.22; }   // idle drift
      var ox = mx, oy = my; mx += (tx - mx) * 0.085; my += (ty - my) * 0.085;
      var sx = mx - ox, sy = my - oy; vx += (sx * 9 - vx) * 0.12; vy += (sy * 9 - vy) * 0.12;
      e += (Math.min(1, Math.hypot(sx, sy) * 28) - e) * 0.06;
      gl.uniform1f(U.uT, t); gl.uniform2f(U.uM, mx, my); gl.uniform2f(U.uV, vx, vy); gl.uniform1f(U.uE, e);
      gl.uniform3f(U.uR, rip[0], rip[1], rip[2]);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    function loop(ms) {
      raf = 0;
      if (!visible || document.hidden || frozen || !cv.isConnected) return;
      if (minDt && ms - last < minDt) { raf = requestAnimationFrame(loop); return; }
      var dt = last ? ms - last : 16; last = ms;
      // adaptive quality: frames keep coming late -> halve the resolution once, then freeze on a still frame
      if (++frames > 20) slow = dt > (touch ? 60 : 40) ? slow + 1 : Math.max(0, slow - 1);
      if (slow > 24) { slow = 0; frames = 0; if (scale > 0.2) { scale *= 0.6; size(); } else { frozen = true; return; } }
      draw(now()); raf = requestAnimationFrame(loop);
    }
    function kick() { if (!raf && !still && !frozen && visible && !document.hidden) raf = requestAnimationFrame(loop); }
    if (still) { draw(8); cv.classList.add("on"); return { cv: cv, stage: stage, stop: function () { var x = gl.getExtension("WEBGL_lose_context"); if (x) x.loseContext(); } }; }
    var io = new IntersectionObserver(function (es) { visible = es[0].isIntersecting; if (visible) { last = 0; kick(); } }, { rootMargin: "100px" });
    io.observe(cv);
    var ro = new ResizeObserver(function () { size(); if (!raf) draw(now()); }); ro.observe(cv);
    function onVis() { last = 0; kick(); }
    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("pointerdown", onDown, { passive: true });
    document.addEventListener("scroll", onScroll, { passive: true, capture: true });   // the page scrolls inside stMain
    document.addEventListener("visibilitychange", onVis);
    draw(0); requestAnimationFrame(function () { cv.classList.add("on"); }); kick();
    return { cv: cv, stage: stage, stop: function () {
      cancelAnimationFrame(raf); io.disconnect(); ro.disconnect();
      window.removeEventListener("pointermove", onMove); window.removeEventListener("pointerdown", onDown);
      document.removeEventListener("scroll", onScroll, { capture: true }); document.removeEventListener("visibilitychange", onVis);
      var x = gl.getExtension("WEBGL_lose_context"); if (x) x.loseContext(); cv.remove(); } };
  }
  // Streamlit may re-render the stage on a rerun: keep exactly one field, on the stage that is in the page now
  function check() {
    var stage = null;
    document.querySelectorAll("section.stage").forEach(function (s) { if (!stage && s.querySelector(".stg-grid")) stage = s; });
    if (cur && (cur.stage !== stage || !cur.cv.isConnected)) { cur.stop(); if (cur.stage) cur.stage.classList.remove("has-field"); cur = null; }
    if (stage && !cur) cur = start(stage);
  }
  check(); setInterval(check, 500);
})();
"""


def script() -> str:
    # Same rule as replay.script(): DOMPurify drops a script whose text looks like markup, so a "<" that would start a
    # tag inside a JS string is written as \x3c (the shader uses no "<" at all).
    return "<script>" + re.sub(r"<(?=[/\w!])", lambda m: "\\x3c", JS) + "</script>"
