/* NewNivaran Global Animated Character Guide & Role-Scoped Assistant ("NIVA")
 * Uses ONLY the exact original NIVA character artwork (niva_cutout.webp) rendered via a
 * real-time 14x26 triangulated affine mesh warp with:
 *   - Natural torso breathing, gentle sway, head nods/tilts & welcoming gestures
 *   - Authentic saree pallu & bottom hem wave physics (plus interactive cursor breeze)
 *   - Rig-aligned autonomous eye blinking, cursor eye/head tracking, cheek blush & speaking lip-sync
 *   - Single NIVA circular icon anchored at middle-center of right side -> opens Chat & Speak drawer
 */
(() => {
  "use strict";

  const SPRITE_URL = "/static/img/assistant/niva_cutout.webp";
  const PROFILE_URL = "/static/js/niva_motion_profile.json?v=20261227n";
  let spriteImg = null;
  let spriteLoading = false;
  let motionProfile = null;
  let profileLoading = false;

  function ensureMotionProfileLoaded() {
    if (motionProfile || profileLoading) return;
    profileLoading = true;
    fetch(PROFILE_URL)
      .then((r) => (r && r.ok ? r.json() : null))
      .then((data) => {
        if (data && data.pose_profiles) motionProfile = data;
      })
      .catch(() => {});
  }

  function sampleGpuProfileCurve(arr, uNorm) {
    if (!arr || !arr.length) return 0;
    const n = arr.length;
    const pos = (((uNorm % 1) + 1) % 1) * n;
    const i0 = Math.floor(pos) % n;
    const i1 = (i0 + 1) % n;
    const frac = pos - Math.floor(pos);
    return arr[i0] * (1 - frac) + arr[i1] * frac;
  }

  const stageInstances = [];
  const pointerNorm = { x: 0, y: 0 };
  const animState = {
    speaking: false,
    listening: false,
    drawerMode: "idle",
    expression: "welcoming", // welcoming | happy | empathetic | thoughtful
    windPulse: 0,
    nextBlinkAt: performance.now() + 2500,
    blinkVal: 0,
    raf: 0
  };

  function ensureSpriteLoaded() {
    if (spriteImg && spriteImg.complete && spriteImg.naturalWidth > 0) return;
    if (spriteLoading) return;
    spriteLoading = true;
    const img = new Image();
    img.onload = () => {
      spriteImg = img;
    };
    img.src = SPRITE_URL;
  }

  function drawAffineTriangle(ctx, img, sx0, sy0, sx1, sy1, sx2, sy2, dx0, dy0, dx1, dy1, dx2, dy2) {
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(dx0, dy0);
    ctx.lineTo(dx1, dy1);
    ctx.lineTo(dx2, dy2);
    ctx.closePath();
    ctx.clip();

    const denom = sx0 * (sy2 - sy1) - sx1 * sy2 + sx2 * sy1 + (sx1 - sx2) * sy0;
    if (Math.abs(denom) < 1e-5) {
      ctx.restore();
      return;
    }
    const m11 = -(sy0 * (dx2 - dx1) - sy1 * dx2 + sy2 * dx1 + (sy1 - sy2) * dx0) / denom;
    const m12 = (sy1 * dy2 + sy0 * (dy1 - dy2) - sy2 * dy1 + (sy2 - sy1) * dy0) / denom;
    const m21 = (sx0 * (dx2 - dx1) - sx1 * dx2 + sx2 * dx1 + (sx1 - sx2) * dx0) / denom;
    const m22 = -(sx1 * dy2 + sx0 * (dy1 - dy2) - sx2 * dy1 + (sx2 - sx1) * dy0) / denom;
    const dx = (sx0 * (sy2 * dx1 - sy1 * dx2) + sy0 * (sx1 * dx2 - sx2 * dx1) + (sx2 * sy1 - sx1 * sy2) * dx0) / denom;
    const dy = (sx0 * (sy2 * dy1 - sy1 * dy2) + sy0 * (sx1 * dy2 - sx2 * dy1) + (sx2 * sy1 - sx1 * sy2) * dy0) / denom;

    ctx.transform(m11, m12, m21, m22, dx, dy);
    ctx.drawImage(img, 0, 0);
    ctx.restore();
  }

  function computeMotionParams(pose, t, speaking, listening, expression) {
    const breath = Math.sin(t * 2.15) * (speaking ? 0.62 : 0.42);
    const breeze = Math.sin(t * 1.9) * 0.45 + Math.cos(t * 3.1) * 0.18 + animState.windPulse;
    let sway = Math.sin(t * 1.15) * 0.008;
    let headRoll = Math.sin(t * 1.35) * 0.025 + pointerNorm.x * 0.04;
    let headPitch = Math.sin(t * 2.1) * 0.06 + pointerNorm.y * 0.12;
    let headYaw = pointerNorm.x * 0.34 + Math.sin(t * 1.05) * 0.08;
    let pelvisY = Math.sin(t * 2.15 - 0.5) * 0.004;
    let handPulse = 0;

    if (pose === "namaste") {
      // Gentle welcoming bow & gracious nodding greeting rhythm
      const bow = Math.max(0, Math.sin(t * 1.55));
      headPitch = 0.22 + bow * 0.28 + pointerNorm.y * 0.06;
      headRoll = Math.sin(t * 1.4) * 0.032;
      sway = Math.sin(t * 1.1) * 0.009;
      pelvisY = bow * 0.006;
    } else if (pose === "point" || pose === "explain") {
      // Expressive conversational rhythm & right-side guiding orientation
      const expWave = Math.sin(t * (speaking ? 3.8 : 2.1));
      headYaw = 0.28 + Math.sin(t * 1.4) * 0.18 + pointerNorm.x * 0.16;
      headRoll = -0.045 + expWave * 0.038;
      headPitch = expWave * 0.16;
      sway = 0.006 + Math.sin(t * 1.8) * 0.011;
      handPulse = Math.sin(t * 2.6) * 0.014;
    } else if (pose === "listen" || listening) {
      // Attentive head tilt & periodic listening nod
      headRoll = 0.085 + Math.sin(t * 1.8) * 0.025;
      headPitch = Math.sin(t * 4.2) * 0.22;
      headYaw = -0.10 + pointerNorm.x * 0.2;
      sway = Math.sin(t * 1.2) * 0.006;
    } else if (pose === "celebrate") {
      pelvisY = -Math.abs(Math.sin(t * 4.8)) * 0.015;
      headRoll = Math.sin(t * 3.2) * 0.055;
      sway = Math.sin(t * 2.8) * 0.016;
    }

    if (speaking) {
      headPitch += Math.sin(t * 6.4) * 0.12;
      handPulse += Math.sin(t * 4.5) * 0.010;
    }

    const blushAmt = expression === "happy" ? 0.26 : (expression === "welcoming" ? 0.16 : 0.08);
    return { breath, breeze, sway, headRoll, headPitch, headYaw, pelvisY, handPulse, blushAmt };
  }

  function renderExactNivaMesh(inst, nowMs) {
    const canvas = inst.canvas;
    if (!canvas || !canvas.isConnected) return false;
    const rect = canvas.getBoundingClientRect();
    if (rect.width < 10 || rect.height < 10) return true;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const tw = Math.round(rect.width * dpr);
    const th = Math.round(rect.height * dpr);
    if (canvas.width !== tw || canvas.height !== th) {
      canvas.width = tw;
      canvas.height = th;
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const w = rect.width;
    const h = rect.height;
    ctx.clearRect(0, 0, w, h);

    if (!spriteImg || !spriteImg.complete || !spriteImg.naturalWidth) return true;

    const t = nowMs * 0.001;
    const isDynamic = inst.followGlobalState;
    const activePose = isDynamic
      ? (animState.listening ? "listen" : (animState.speaking ? "explain" : animState.drawerMode))
      : (inst.pose || "namaste");

    const mp = computeMotionParams(
      activePose,
      t,
      animState.speaking && isDynamic,
      animState.listening && isDynamic,
      animState.expression
    );

    const isPortrait = inst.crop === "portrait";
    const drawH = isPortrait ? (h * 3.15) : (h * 0.96);
    const drawW = drawH * (spriteImg.width / spriteImg.height);
    const offX = (w - drawW) * 0.5;
    const offY = isPortrait ? (h * 0.045) : ((h - drawH) * 0.5 + h * 0.02);

    // Subtle circular halo frame matching reference medallion style without covering character art
    if (!isPortrait && inst.showHalo) {
      const hr = Math.min(w, h) * 0.44;
      const g = ctx.createRadialGradient(w * 0.5, h * 0.46, hr * 0.15, w * 0.5, h * 0.48, hr);
      g.addColorStop(0, "rgba(255, 250, 232, 0.92)");
      g.addColorStop(0.65, "rgba(15, 118, 110, 0.22)");
      g.addColorStop(1, "rgba(13, 46, 78, 0.34)");
      ctx.save();
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(w * 0.5, h * 0.49, hr, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "rgba(212, 160, 72, 0.65)";
      ctx.lineWidth = 2.5;
      ctx.stroke();
      ctx.restore();
    }

    // 14 x 26 Affine Mesh Deformation directly warping the exact NIVA character cutout
    const cols = 14;
    const rows = 26;
    const verts = [];
    for (let r = 0; r <= rows; r++) {
      const v = r / rows;
      for (let c = 0; c <= cols; c++) {
        const u = c / cols;
        const sx = u * spriteImg.width;
        const sy = v * spriteImg.height;
        let dx = offX + u * drawW;
        let dy = offY + v * drawH + mp.pelvisY * drawH * (1 - v);

        // Chest breathing & gentle posture sway
        const bodyWeight = Math.max(0, 1 - Math.abs(v - 0.34) / 0.25);
        dx += (u - 0.5) * mp.breath * 7.5 * bodyWeight;
        dy -= mp.breath * 3.0 * Math.max(0, 1 - v);
        dx += mp.sway * drawW * 0.16 * Math.max(0, 1 - v * 1.15);

        // Natural head tilt, turn & nod
        if (v < 0.25) {
          const hw = (0.25 - v) / 0.25;
          const hx = u - 0.495;
          const hy = v - 0.19;
          dx += (-hy * Math.sin(mp.headRoll) * 0.55 + mp.headYaw * 0.018) * drawW * hw;
          dy += (hx * Math.sin(mp.headRoll) * 0.45 + mp.headPitch * 0.016) * drawH * hw;
        }

        // Subtle forearm / wrist welcoming breath-gesture lift on original folded-hands silhouette
        if (mp.handPulse && u > 0.30 && u < 0.62 && v > 0.33 && v < 0.56) {
          const aw = Math.sin(((u - 0.30) / 0.32) * Math.PI) * Math.sin(((v - 0.33) / 0.23) * Math.PI);
          dy -= mp.handPulse * drawH * aw;
          dx += mp.handPulse * drawW * 0.45 * aw;
        }

        // Living saree pallu right-side breeze wave
        if (u > 0.54 && v > 0.22 && v < 0.80) {
          const pw = Math.min(1, (u - 0.54) / 0.22) * Math.sin(((v - 0.22) / 0.58) * Math.PI);
          dx += (Math.sin(t * 2.25 + v * 5.2) * 0.018 + mp.breeze * 0.012) * drawW * pw;
          dy += Math.cos(t * 1.7 + u * 4.5) * 0.006 * drawH * pw;
        }

        // Lower saree hem wind flutter
        if (v > 0.58) {
          const hm = (v - 0.58) / 0.42;
          dx += (Math.sin(t * 2.1 + v * 6.0 + u * 2.4) * 0.010 + mp.breeze * 0.008) * drawW * hm;
        }

        verts.push({ sx, sy, dx, dy });
      }
    }

    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const i00 = r * (cols + 1) + c;
        const i10 = i00 + 1;
        const i01 = i00 + (cols + 1);
        const i11 = i01 + 1;
        const a = verts[i00], b = verts[i10], d = verts[i01], e = verts[i11];
        drawAffineTriangle(ctx, spriteImg, a.sx, a.sy, b.sx, b.sy, d.sx, d.sy, a.dx, a.dy, b.dx, b.dy, d.dx, d.dy);
        drawAffineTriangle(ctx, spriteImg, b.sx, b.sy, e.sx, e.sy, d.sx, d.sy, b.dx, b.dy, e.dx, e.dy, d.dx, d.dy);
      }
    }

    // Rig landmarks helper aligned exactly with head deformation
    const mapUv = (u, v) => {
      const hw = Math.max(0, (0.25 - v) / 0.25);
      return [
        offX + u * drawW + (mp.sway * 0.16 * Math.max(0, 1 - v * 1.15) + (-(v - 0.19) * Math.sin(mp.headRoll) * 0.55 + mp.headYaw * 0.018) * hw) * drawW,
        offY + v * drawH + mp.pelvisY * drawH * (1 - v) - mp.breath * 3.0 * Math.max(0, 1 - v) + mp.headPitch * 0.016 * drawH * hw
      ];
    };

    // Subtle cheek blush expression glow matched seamlessly on exact artwork
    if (mp.blushAmt > 0.05) {
      for (const [cu, cv] of [[0.422, 0.162], [0.538, 0.162]]) {
        const [bx, by] = mapUv(cu, cv);
        const rBlush = drawW * 0.036;
        const bg = ctx.createRadialGradient(bx, by, 1, bx, by, rBlush);
        bg.addColorStop(0, `rgba(232, 130, 124, ${mp.blushAmt})`);
        bg.addColorStop(1, "rgba(232, 130, 124, 0)");
        ctx.fillStyle = bg;
        ctx.beginPath();
        ctx.arc(bx, by, rBlush, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Skin-matched natural blinking eyelids over exact eye landmarks (0.440 & 0.517, 0.140)
    if (animState.blinkVal > 0.16) {
      const bAmt = Math.min(1, animState.blinkVal);
      for (const [eu, ev] of [[0.440, 0.140], [0.517, 0.140]]) {
        const [ex, ey] = mapUv(eu, ev);
        ctx.fillStyle = `rgba(242, 203, 176, ${Math.min(0.95, bAmt * 1.15)})`;
        ctx.beginPath();
        ctx.ellipse(ex, ey, drawW * 0.025, drawH * 0.0135 * bAmt, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#2b1e1a";
        ctx.lineWidth = Math.max(1.2, drawW * 0.004);
        ctx.beginPath();
        ctx.moveTo(ex - drawW * 0.022, ey + 1.5);
        ctx.quadraticCurveTo(ex, ey + drawH * 0.0055, ex + drawW * 0.022, ey + 1.5);
        ctx.stroke();
      }
    }

    // Animated lip-sync mouth overlay during speech over exact mouth landmark (0.480, 0.184)
    if (animState.speaking && (isDynamic || activePose === "point")) {
      const inten = 0.35 + Math.abs(Math.sin(t * 14.0)) * 0.65;
      const wide = 0.016 + Math.abs(Math.cos(t * 9.0)) * 0.007;
      const [mx, my] = mapUv(0.480, 0.184);
      ctx.fillStyle = "rgba(130, 48, 44, 0.85)";
      ctx.beginPath();
      ctx.ellipse(mx, my + 1.5, drawW * wide, drawH * 0.0082 * inten, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    return true;
  }

  const GL_VS_SOURCE = `
    precision mediump float;
    attribute vec2 a_uv;
    uniform float u_pass;
    uniform vec2 u_canvasSize;
    uniform vec4 u_drawRect; // x=offX, y=offY, z=drawW, w=drawH
    uniform float u_breath;
    uniform float u_breeze;
    uniform float u_sway;
    uniform float u_headRoll;
    uniform float u_headPitch;
    uniform float u_headYaw;
    uniform float u_pelvisY;
    uniform float u_handPulse;
    varying vec2 v_uv;
    varying vec2 v_screenUv;

    void main() {
      v_uv = a_uv;
      if (u_pass < 0.5) {
        // Pass 0: full canvas clip quad for static crisp circular medallion halo
        v_screenUv = a_uv;
        vec2 clip = vec2(a_uv.x * 2.0 - 1.0, 1.0 - a_uv.y * 2.0);
        gl_Position = vec4(clip, 0.0, 1.0);
        return;
      }

      float u = a_uv.x;
      float v = a_uv.y;
      float headWeight = max(0.0, min(1.0, (0.248 - v) / 0.055));
      float upperWeight = max(0.0, min(1.0, (0.48 - v) / 0.24));
      float skirtWeight = max(0.0, min(1.0, (v - 0.44) / 0.48));
      float handZone = smoothstep(0.28, 0.35, v) * (1.0 - smoothstep(0.51, 0.60, v))
                     * (1.0 - smoothstep(0.16, 0.34, abs(u - 0.49)));

      vec2 centerBody = vec2(0.492, 0.345);
      float torsoDist = length((a_uv - centerBody) / vec2(0.22, 0.16));
      float chestBreath = max(0.0, 1.0 - torsoDist) * u_breath * 0.011;

      float px = u_drawRect.x + u * u_drawRect.z;
      float py = u_drawRect.y + v * u_drawRect.w;

      // Grounded torso breathing & sway
      px += upperWeight * u_sway + (u - 0.492) * u_drawRect.z * chestBreath;
      py += (1.0 - smoothstep(0.76, 0.99, v)) * u_pelvisY
          - abs(u_sway) * 0.22 * upperWeight
          - handZone * u_handPulse * (u_drawRect.w * 0.0055);

      // Authentic flowing saree pallu / hem wave
      float wave = sin(v * 6.5 - u * 3.1 + u_breeze * 28.0);
      px += skirtWeight * (u_breeze * (u_drawRect.z * 0.55) + wave * (u_drawRect.z * 0.008));
      px += smoothstep(0.32, 0.72, 1.0 - u) * smoothstep(0.28, 0.68, v) * u_breeze * (u_drawRect.z * 0.28);

      // Smooth articulated head pivot around neck landmark (0.505, 0.232)
      vec2 neck = vec2(u_drawRect.x + 0.505 * u_drawRect.z, u_drawRect.y + 0.232 * u_drawRect.w);
      vec2 rel = vec2(px - neck.x, py - neck.y);
      float ang = u_headRoll * headWeight;
      float c = cos(ang);
      float s = sin(ang);
      vec2 rot = vec2(rel.x * c - rel.y * s, rel.x * s + rel.y * c);
      px = neck.x + rot.x + headWeight * u_headYaw;
      py = neck.y + rot.y + headWeight * u_headPitch * 22.0;

      v_screenUv = vec2(px / u_canvasSize.x, py / u_canvasSize.y);
      vec2 clipPos = vec2((px / u_canvasSize.x) * 2.0 - 1.0, 1.0 - (py / u_canvasSize.y) * 2.0);
      gl_Position = vec4(clipPos, 0.0, 1.0);
    }
  `;

  const GL_FS_SOURCE = `
    precision mediump float;
    uniform float u_pass;
    uniform sampler2D u_tex;
    uniform vec2 u_canvasSize;
    uniform float u_showHalo;
    uniform float u_blink;
    uniform float u_blush;
    uniform float u_mouthOpen;
    uniform float u_mouthWide;
    varying vec2 v_uv;
    varying vec2 v_screenUv;

    void main() {
      if (u_pass < 0.5) {
        if (u_showHalo < 0.5) discard;
        vec2 p = (v_screenUv - vec2(0.5, 0.48)) * vec2(u_canvasSize.x, u_canvasSize.y);
        float minDim = min(u_canvasSize.x, u_canvasSize.y);
        float hr = minDim * 0.44;
        float r = length(p) / max(1.0, hr);
        if (r > 1.0) discard;
        float edge = 1.0 - smoothstep(0.92, 1.0, r);
        vec3 c0 = vec3(1.0, 0.98, 0.91);
        vec3 c1 = vec3(0.06, 0.46, 0.43);
        vec3 c2 = vec3(0.05, 0.18, 0.30);
        float t1 = smoothstep(0.15, 0.65, r);
        float t2 = smoothstep(0.65, 1.0, r);
        vec3 col = mix(mix(c0, c1, t1), c2, t2);
        float alp = mix(mix(0.92, 0.24, t1), 0.34, t2) * edge;
        gl_FragColor = vec4(col * alp, alp);
        return;
      }

      vec4 tex = texture2D(u_tex, v_uv);
      if (tex.a < 0.015) discard;
      vec3 rgb = tex.rgb / tex.a;

      // GPU natural eye blinking over exact NIVA right (0.440, 0.140) and left (0.517, 0.140) eyes
      if (u_blink > 0.04) {
        float er1 = length((v_uv - vec2(0.440, 0.140)) / vec2(0.028, 0.019));
        float er2 = length((v_uv - vec2(0.517, 0.140)) / vec2(0.028, 0.019));
        float eyeMask = max(1.0 - smoothstep(0.60, 1.0, er1), 1.0 - smoothstep(0.60, 1.0, er2));
        vec3 eyelidCol = vec3(0.92, 0.74, 0.61);
        rgb = mix(rgb, eyelidCol, clamp(eyeMask * u_blink * 0.94, 0.0, 1.0));
      }

      // GPU warm cheek radiance glow over exact cheeks (0.422, 0.167) and (0.538, 0.167)
      if (u_blush > 0.01) {
        float c1 = 1.0 - smoothstep(0.0, 1.0, length((v_uv - vec2(0.422, 0.167)) / vec2(0.025, 0.013)));
        float c2 = 1.0 - smoothstep(0.0, 1.0, length((v_uv - vec2(0.538, 0.167)) / vec2(0.025, 0.013)));
        float cMask = max(c1, c2) * u_blush * 0.55;
        rgb = mix(rgb, vec3(0.96, 0.45, 0.47), clamp(cMask, 0.0, 0.45));
      }

      // GPU crisp syllable-synced subtle lip openness at exact mouth (0.480, 0.184)
      if (u_mouthOpen > 0.06) {
        float mr = length((v_uv - vec2(0.480, 0.185)) / vec2(u_mouthWide, 0.0085 * u_mouthOpen));
        float mMask = (1.0 - smoothstep(0.55, 1.0, mr)) * clamp(u_mouthOpen, 0.0, 1.0) * 0.78;
        rgb = mix(rgb, vec3(0.50, 0.18, 0.17), mMask);
      }

      gl_FragColor = vec4(rgb * tex.a, tex.a);
    }
  `;

  function compileShader(gl, type, src) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      gl.deleteShader(sh);
      return null;
    }
    return sh;
  }

  function initWebGLForInstance(inst) {
    if (inst.glFailed) return null;
    if (inst.glState) return inst.glState;
    let gl = null;
    try {
      gl = inst.canvas.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: true })
        || inst.canvas.getContext("experimental-webgl", { alpha: true, premultipliedAlpha: true, antialias: true });
    } catch (_) {
      gl = null;
    }
    if (!gl) {
      inst.glFailed = true;
      return null;
    }

    const vs = compileShader(gl, gl.VERTEX_SHADER, GL_VS_SOURCE);
    const fs = compileShader(gl, gl.FRAGMENT_SHADER, GL_FS_SOURCE);
    if (!vs || !fs) {
      inst.glFailed = true;
      return null;
    }
    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
      inst.glFailed = true;
      return null;
    }

    // Build static 24x42 UV grid + 2-triangle quad indices
    const cols = 24;
    const rows = 42;
    const verts = new Float32Array((cols + 1) * (rows + 1) * 2);
    let vp = 0;
    for (let r = 0; r <= rows; r++) {
      for (let c = 0; c <= cols; c++) {
        verts[vp++] = c / cols;
        verts[vp++] = r / rows;
      }
    }
    const indices = new Uint16Array(cols * rows * 6);
    let ip = 0;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const i00 = r * (cols + 1) + c;
        const i10 = i00 + 1;
        const i01 = i00 + (cols + 1);
        const i11 = i01 + 1;
        indices[ip++] = i00; indices[ip++] = i10; indices[ip++] = i01;
        indices[ip++] = i10; indices[ip++] = i11; indices[ip++] = i01;
      }
    }

    const gridVbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, gridVbo);
    gl.bufferData(gl.ARRAY_BUFFER, verts, gl.STATIC_DRAW);

    const gridEbo = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gridEbo);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);

    const quadVbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, quadVbo);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 0, 1, 1, 0, 1]), gl.STATIC_DRAW);

    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, spriteImg);

    const locs = {
      a_uv: gl.getAttribLocation(prog, "a_uv"),
      u_pass: gl.getUniformLocation(prog, "u_pass"),
      u_tex: gl.getUniformLocation(prog, "u_tex"),
      u_canvasSize: gl.getUniformLocation(prog, "u_canvasSize"),
      u_drawRect: gl.getUniformLocation(prog, "u_drawRect"),
      u_showHalo: gl.getUniformLocation(prog, "u_showHalo"),
      u_breath: gl.getUniformLocation(prog, "u_breath"),
      u_breeze: gl.getUniformLocation(prog, "u_breeze"),
      u_sway: gl.getUniformLocation(prog, "u_sway"),
      u_headRoll: gl.getUniformLocation(prog, "u_headRoll"),
      u_headPitch: gl.getUniformLocation(prog, "u_headPitch"),
      u_headYaw: gl.getUniformLocation(prog, "u_headYaw"),
      u_pelvisY: gl.getUniformLocation(prog, "u_pelvisY"),
      u_handPulse: gl.getUniformLocation(prog, "u_handPulse"),
      u_blink: gl.getUniformLocation(prog, "u_blink"),
      u_blush: gl.getUniformLocation(prog, "u_blush"),
      u_mouthOpen: gl.getUniformLocation(prog, "u_mouthOpen"),
      u_mouthWide: gl.getUniformLocation(prog, "u_mouthWide"),
    };

    inst.glState = { gl, prog, gridVbo, gridEbo, quadVbo, tex, indexCount: indices.length, locs };
    return inst.glState;
  }

  function renderWebGLNivaMesh(inst, nowMs) {
    const canvas = inst.canvas;
    if (!canvas || !canvas.isConnected) return false;
    const rect = canvas.getBoundingClientRect();
    if (rect.width < 10 || rect.height < 10) return true;
    if (!spriteImg || !spriteImg.complete || !spriteImg.naturalWidth) return true;

    const st = initWebGLForInstance(inst);
    if (!st) return false;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const tw = Math.round(rect.width * dpr);
    const th = Math.round(rect.height * dpr);
    if (canvas.width !== tw || canvas.height !== th) {
      canvas.width = tw;
      canvas.height = th;
    }
    const w = rect.width;
    const h = rect.height;
    const gl = st.gl;

    const t = nowMs * 0.001;
    const isDynamic = inst.followGlobalState;
    const activePose = isDynamic
      ? (animState.listening ? "listen" : (animState.speaking ? "explain" : animState.drawerMode))
      : (inst.pose || "namaste");

    const mp = computeMotionParams(
      activePose,
      t,
      animState.speaking && isDynamic,
      animState.listening && isDynamic,
      animState.expression
    );

    // Blend GPU-trained CUDA kinematics lookup curve when loaded
    const prof = motionProfile && motionProfile.pose_profiles && motionProfile.pose_profiles[activePose];
    let mouthOpen = animState.speaking && (isDynamic || activePose === "point")
      ? (0.35 + Math.abs(Math.sin(t * 14.0)) * 0.65)
      : 0.0;
    if (prof) {
      const cycleU = (t * 0.28) % 1.0;
      const suffix = animState.speaking && isDynamic ? "_speak" : "_idle";
      mp.headRoll = sampleGpuProfileCurve(prof[`head_roll_rad${suffix}`] || prof.head_roll_rad_idle, cycleU) + pointerNorm.x * 0.025;
      mp.headPitch = sampleGpuProfileCurve(prof[`head_pitch_rad${suffix}`] || prof.head_pitch_rad_idle, cycleU) + pointerNorm.y * 0.018;
      mp.breath = sampleGpuProfileCurve(prof.breath_norm_idle, cycleU);
      mp.breeze = sampleGpuProfileCurve(prof.pallu_wave_rad_idle, cycleU) + animState.windPulse * 0.016;
      mp.pelvisY = sampleGpuProfileCurve(prof.pelvis_y_px_idle, cycleU);
      mp.handPulse = sampleGpuProfileCurve(prof[`hand_pulse_norm${suffix}`] || prof.hand_pulse_norm_idle, cycleU);
      mp.blushAmt = sampleGpuProfileCurve(prof[`blush_alpha${suffix}`] || prof.blush_alpha_idle, cycleU);
      if (animState.speaking && (isDynamic || activePose === "point")) {
        mouthOpen = Math.max(0.2, sampleGpuProfileCurve(prof.mouth_open_norm_speak, (t * 0.9) % 1.0));
      }
    }

    const isPortrait = inst.crop === "portrait";
    const drawH = isPortrait ? (h * 3.15) : (h * 0.96);
    const drawW = drawH * (spriteImg.width / spriteImg.height);
    const offX = (w - drawW) * 0.5;
    const offY = isPortrait ? (h * 0.045) : ((h - drawH) * 0.5 + h * 0.02);

    gl.viewport(0, 0, tw, th);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

    gl.useProgram(st.prog);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, st.tex);
    gl.uniform1i(st.locs.u_tex, 0);
    gl.uniform2f(st.locs.u_canvasSize, w, h);
    gl.uniform4f(st.locs.u_drawRect, offX, offY, drawW, drawH);
    gl.uniform1f(st.locs.u_showHalo, (!isPortrait && inst.showHalo) ? 1.0 : 0.0);
    gl.uniform1f(st.locs.u_breath, mp.breath);
    gl.uniform1f(st.locs.u_breeze, mp.breeze);
    gl.uniform1f(st.locs.u_sway, mp.sway);
    gl.uniform1f(st.locs.u_headRoll, mp.headRoll);
    gl.uniform1f(st.locs.u_headPitch, mp.headPitch);
    gl.uniform1f(st.locs.u_headYaw, mp.headYaw);
    gl.uniform1f(st.locs.u_pelvisY, mp.pelvisY);
    gl.uniform1f(st.locs.u_handPulse, mp.handPulse);
    gl.uniform1f(st.locs.u_blink, animState.blinkVal || 0.0);
    gl.uniform1f(st.locs.u_blush, mp.blushAmt || 0.0);
    gl.uniform1f(st.locs.u_mouthOpen, mouthOpen);
    gl.uniform1f(st.locs.u_mouthWide, 0.016 + Math.abs(Math.cos(t * 9.0)) * 0.007);

    gl.enableVertexAttribArray(st.locs.a_uv);
    if (!isPortrait && inst.showHalo) {
      gl.uniform1f(st.locs.u_pass, 0.0);
      gl.bindBuffer(gl.ARRAY_BUFFER, st.quadVbo);
      gl.vertexAttribPointer(st.locs.a_uv, 2, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.TRIANGLES, 0, 6);
    }

    gl.uniform1f(st.locs.u_pass, 1.0);
    gl.bindBuffer(gl.ARRAY_BUFFER, st.gridVbo);
    gl.vertexAttribPointer(st.locs.a_uv, 2, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, st.gridEbo);
    gl.drawElements(gl.TRIANGLES, st.indexCount, gl.UNSIGNED_SHORT, 0);
    return true;
  }

  function startAnimationLoop() {
    if (animState.raf) return;
    const step = (now) => {
      if (now >= animState.nextBlinkAt) {
        const elapsed = now - animState.nextBlinkAt;
        if (elapsed < 165) {
          animState.blinkVal = elapsed < 82 ? elapsed / 82 : 1 - (elapsed - 82) / 83;
        } else {
          animState.blinkVal = 0;
          animState.nextBlinkAt = now + 2400 + Math.random() * 2400;
        }
      }
      animState.windPulse *= 0.94;
      for (let i = stageInstances.length - 1; i >= 0; i--) {
        try {
        if (!renderWebGLNivaMesh(stageInstances[i], now)) {
          if (!renderExactNivaMesh(stageInstances[i], now)) stageInstances.splice(i, 1);
        }
      } catch (e) {
        if (!renderExactNivaMesh(stageInstances[i], now)) stageInstances.splice(i, 1);
      }
      }
      animState.raf = requestAnimationFrame(step);
    };
    animState.raf = requestAnimationFrame(step);
  }

  function attachNivaCanvas(canvas, opts = {}) {
    if (!canvas) return;
    ensureSpriteLoaded();
    ensureMotionProfileLoaded();
    stageInstances.push({
      canvas,
      pose: opts.pose || "namaste",
      crop: opts.crop || "full",
      showHalo: Boolean(opts.showHalo),
      followGlobalState: Boolean(opts.followGlobalState)
    });
    canvas.addEventListener("pointerenter", () => { animState.windPulse = 0.8; }, { passive: true });
    startAnimationLoop();
  }

  window.addEventListener("pointermove", (e) => {
    const w = window.innerWidth || 1280;
    const h = window.innerHeight || 720;
    pointerNorm.x = Math.max(-1, Math.min(1, (e.clientX / w) * 2 - 1));
    pointerNorm.y = Math.max(-1, Math.min(1, (e.clientY / h) * 2 - 1));
  }, { passive: true });

  function getRuntime() {
    return window.NewNivaranAssistantRuntime || {};
  }

  function escHtml(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function detectPortalHint() {
    const p = location.pathname || "/";
    if (p.startsWith("/officer")) return "officer";
    if (p.startsWith("/field")) return "field";
    return "citizen";
  }

  function detectGrievanceId() {
    const m = location.pathname.match(/(GRV-\d{4}-\d+)/i) || location.search.match(/(GRV-\d{4}-\d+)/i);
    if (m) return m[1].toUpperCase();
    try { return localStorage.getItem("nn_active_gid") || ""; } catch { return ""; }
  }

  function mountShowcaseStages() {
    document.querySelectorAll("[data-nn-niva-stage]").forEach((el) => {
      if (el.dataset.nnMounted) return;
      el.dataset.nnMounted = "1";
      const pose = el.dataset.nnNivaStage || "namaste";
      const halo = el.dataset.nnNivaHalo === "1";
      attachNivaCanvas(el, { pose, crop: "full", showHalo: halo, followGlobalState: false });
    });
  }

  function injectRightMiddleNivaIcon() {
    if (document.getElementById("nn-niva-dock")) return;

    const dock = document.createElement("aside");
    dock.id = "nn-niva-dock";
    dock.setAttribute("aria-label", "NIVA Assistant");
    dock.setAttribute("data-nn-no-translate", "1");
    dock.innerHTML = `
      <button id="nn-niva-icon-btn" type="button" class="nn-niva-icon-btn" title="Ask NIVA (Chat & Speak)" aria-label="Open NIVA Chat and Speak Assistant">
        <canvas id="nn-niva-dock-canvas" class="w-full h-full"></canvas>
        <span class="nn-niva-live-dot" aria-hidden="true"></span>
      </button>

      <section id="nn-niva-drawer" class="nn-niva-drawer hidden" role="dialog" aria-modal="false" aria-label="NIVA Chat and Speak Assistant">
        <header class="nn-niva-drawer-head">
          <div class="flex items-center gap-2.5 min-w-0">
            <div class="nn-niva-head-stage shrink-0">
              <canvas id="nn-niva-drawer-canvas" class="w-full h-full"></canvas>
            </div>
            <div class="min-w-0">
              <div class="flex items-center gap-1.5 flex-wrap">
                <h2 class="font-headline text-sm font-bold truncate" style="color:inherit;">NIVA • Civic Assistant</h2>
                <span id="nn-niva-role-badge" class="px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 border border-emerald-500/35">Citizen</span>
              </div>
              <p id="nn-niva-scope-text" class="text-[11px] opacity-80 truncate">Step guide &amp; personal data scope</p>
            </div>
          </div>
          <button id="nn-niva-close-drawer" type="button" class="p-1.5 rounded-lg hover:bg-black/10 dark:hover:bg-white/10 shrink-0" aria-label="Close NIVA">
            <span class="material-symbols-outlined text-[18px]">close</span>
          </button>
        </header>

        <!-- Chat, Speak & History Mode Bar inside opened Assistant -->
        <div class="nn-niva-mode-bar">
          <button id="nn-niva-mode-chat" type="button" class="nn-niva-mode-btn nn-niva-mode-active">
            <span class="material-symbols-outlined text-[16px]">chat</span>
            <span data-niva-ui="chat">Chat</span>
          </button>
          <button id="nn-niva-mode-speak" type="button" class="nn-niva-mode-btn">
            <span class="material-symbols-outlined text-[16px]">mic</span>
            <span data-niva-ui="speak">Speak</span>
          </button>
          <button id="nn-niva-mode-history" type="button" class="nn-niva-mode-btn">
            <span class="material-symbols-outlined text-[16px]">history</span>
            <span data-niva-ui="history">History</span>
          </button>
        </div>

        <div id="nn-niva-chips" class="nn-niva-chips"></div>

        <div id="nn-niva-feed" class="nn-niva-feed"></div>

        <div id="nn-niva-history-panel" class="nn-niva-feed hidden"></div>

        <div id="nn-niva-voice-banner" class="hidden px-3 py-1.5 text-[11px] font-medium bg-emerald-500/15 border-t border-emerald-500/30 flex items-center justify-between gap-2">
          <span id="nn-niva-voice-msg">Listening...</span>
          <button id="nn-niva-voice-stop" type="button" class="px-2 py-0.5 rounded bg-urgent text-white text-[10px] font-semibold">Stop</button>
        </div>

        <form id="nn-niva-form" class="nn-niva-composer">
          <span id="nn-niva-lang-pill" class="px-2 py-1 rounded-md text-[10px] font-mono font-bold bg-primary/15 text-primary shrink-0">EN</span>
          <button id="nn-niva-mic-btn" type="button" title="Speak with NIVA" class="w-9 h-9 rounded-full bg-primary/15 text-primary hover:bg-primary hover:text-white flex items-center justify-center transition-colors shrink-0" aria-label="Voice input">
            <span class="material-symbols-outlined text-[18px]">mic</span>
          </button>
          <input id="nn-niva-input" type="text" autocomplete="off" placeholder="Chat with NIVA or tap Speak..." class="flex-1 min-w-0 bg-transparent border-none text-sm focus:outline-none focus:ring-0">
          <button id="nn-niva-send-btn" type="submit" class="px-3 py-1.5 rounded-lg bg-primary text-on-primary text-xs font-semibold hover:opacity-90 shrink-0" aria-label="Send">
            <span class="material-symbols-outlined text-[16px]">send</span>
          </button>
        </form>
      </section>
    `;
    document.body.appendChild(dock);

    attachNivaCanvas(document.getElementById("nn-niva-dock-canvas"), { pose: "idle", crop: "portrait", followGlobalState: true });
    attachNivaCanvas(document.getElementById("nn-niva-drawer-canvas"), { pose: "explain", crop: "portrait", followGlobalState: true });

    const iconBtn = document.getElementById("nn-niva-icon-btn");
    const drawer = document.getElementById("nn-niva-drawer");
    const closeDrawerBtn = document.getElementById("nn-niva-close-drawer");
    const modeChatBtn = document.getElementById("nn-niva-mode-chat");
    const modeSpeakBtn = document.getElementById("nn-niva-mode-speak");
    const modeHistoryBtn = document.getElementById("nn-niva-mode-history");
    const roleBadge = document.getElementById("nn-niva-role-badge");
    const scopeEl = document.getElementById("nn-niva-scope-text");
    const chipsBox = document.getElementById("nn-niva-chips");
    const feedBox = document.getElementById("nn-niva-feed");
    const historyPanel = document.getElementById("nn-niva-history-panel");
    const form = document.getElementById("nn-niva-form");
    const input = document.getElementById("nn-niva-input");
    const micBtn = document.getElementById("nn-niva-mic-btn");
    const langPill = document.getElementById("nn-niva-lang-pill");
    const voiceBanner = document.getElementById("nn-niva-voice-banner");
    const voiceMsg = document.getElementById("nn-niva-voice-msg");
    const voiceStop = document.getElementById("nn-niva-voice-stop");

    let activeVoiceRec = null;
    let contextLoaded = false;
    let activeConversationId = `CONV-${Date.now().toString(36).toUpperCase()}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;

    const currentLang = () => (getRuntime().getLang ? getRuntime().getLang() : (localStorage.getItem("nn_lang") || "en"));
    const tr = (txt) => {
      const l = currentLang();
      if (l === "en") return txt;
      return window.NewNivaranI18n?.translateText ? window.NewNivaranI18n.translateText(txt, l) : txt;
    };

    let lastCtxData = null;

    function syncDockUiLabels() {
      const l = currentLang();
      if (langPill) langPill.textContent = l.toUpperCase();
      const mapTitle = { mr: "निवा • नागरी सहाय्यक", hi: "निवा • नागरिक सहायक", hg: "NIVA • Civic Assistant", mg: "NIVA • Nagrik Madatnis", en: "NIVA • Civic Assistant" };
      const mapChat = { mr: "चॅट करा", hi: "चैट करें", hg: "Chat Karein", mg: "Chat Kara", en: "Chat" };
      const mapSpeak = { mr: "बोला (Speak)", hi: "बोलें (Speak)", hg: "Bolein (Speak)", mg: "Bola (Speak)", en: "Speak" };
      const mapHistory = { mr: "इतिहास", hi: "इतिहास", hg: "History", mg: "Itihaas", en: "History" };
      const mapStop = { mr: "थांबवा", hi: "रोकें", hg: "Rokein", mg: "Thambva", en: "Stop" };
      const ph = {
        mr: "निवाला विचारा (मराठी/हिंदी/इंग्रजी)...",
        hi: "निवा से पूछें (हिंदी/मराठी/अंग्रेज़ी)...",
        hg: "NIVA se chat ya mic se poochein...",
        mg: "NIVA la chat kinwa mic var vichara...",
        en: "Chat with NIVA or tap Speak (5 languages)..."
      };
      const headEl = dock.querySelector("h2");
      if (headEl) headEl.textContent = mapTitle[l] || mapTitle.en;
      const cSpan = dock.querySelector('[data-niva-ui="chat"]');
      const sSpan = dock.querySelector('[data-niva-ui="speak"]');
      const hSpan = dock.querySelector('[data-niva-ui="history"]');
      if (cSpan) cSpan.textContent = mapChat[l] || "Chat";
      if (sSpan) sSpan.textContent = mapSpeak[l] || "Speak";
      if (hSpan) hSpan.textContent = mapHistory[l] || "History";
      if (voiceStop) voiceStop.textContent = mapStop[l] || "Stop";
      if (input) input.placeholder = ph[l] || ph.en;
      if (scopeEl) scopeEl.textContent = tr(lastCtxData?.data_scope || "Step guide & personal data scope");
      if (roleBadge) {
        if (lastCtxData) {
          const labels = {
            OFFICER: `${tr("Officer")} (${lastCtxData.actor_label || tr("Scope")})`,
            FIELD_WORKER: `${tr("Field Crew")} (${lastCtxData.actor_label || tr("Crew")})`,
            CITIZEN: `${tr("Citizen")} (${lastCtxData.actor_label || tr("Account")})`,
            GUEST: tr("Civic Guide")
          };
          roleBadge.textContent = labels[lastCtxData.role] || tr(lastCtxData.role);
        } else {
          roleBadge.textContent = tr("Citizen");
        }
      }
    }
    syncDockUiLabels();
    setInterval(syncDockUiLabels, 1500);

    function appendBubble(sender, text, opts = {}) {
      if (!feedBox) return;
      const wrap = document.createElement("div");
      wrap.className = sender === "user"
        ? "ml-auto max-w-[85%] rounded-2xl rounded-br-sm bg-primary text-on-primary px-3 py-2 text-xs leading-relaxed shadow-sm"
        : "mr-auto max-w-[94%] rounded-2xl rounded-bl-sm nn-niva-bot-msg px-3 py-2.5 text-xs leading-relaxed shadow-sm flex flex-col gap-2";
      const body = document.createElement("p");
      body.className = "whitespace-pre-wrap";
      body.textContent = text;
      wrap.appendChild(body);

      if (sender !== "user") {
        const footer = document.createElement("div");
        footer.className = "flex flex-wrap items-center gap-1.5";
        if (Array.isArray(opts.actions)) {
          opts.actions.forEach((act) => {
            const a = document.createElement("a");
            const rawHref = String(act.href || "/home");
            a.href = rawHref;
            a.className = "px-2 py-1 rounded-md bg-primary/15 text-primary hover:bg-primary hover:text-on-primary font-semibold text-[11px] transition-colors";
            a.textContent = tr(act.label || "Open");
            if (/^\/(submit|track|home|citizen\/grievances|profile|transparency)(\/|\?|#|$)/i.test(rawHref)) {
              a.addEventListener("click", async (e) => {
                if (lastCtxData?.role === "CITIZEN" || lastCtxData?.role === "OFFICER" || lastCtxData?.role === "FIELD_WORKER") {
                  return;
                }
                e.preventDefault();
                try {
                  const chk = await fetch("/api/v1/citizen/me", { credentials: "same-origin", cache: "no-store" });
                  if (chk.ok) {
                    location.href = rawHref;
                    return;
                  }
                } catch {}
                try { sessionStorage.setItem("nn_pending_next", rawHref); } catch {}
                location.href = `/citizen/auth?next=${encodeURIComponent(rawHref)}`;
              });
            }
            footer.appendChild(a);
          });
        }
        const listenBtn = document.createElement("button");
        listenBtn.type = "button";
        listenBtn.className = "ml-auto inline-flex items-center gap-1 px-2 py-0.5 rounded bg-black/5 dark:bg-white/10 text-[10px] font-semibold hover:opacity-80";
        listenBtn.innerHTML = `<span class="material-symbols-outlined text-[13px]">volume_up</span><span>${escHtml(tr("Listen"))}</span>`;
        listenBtn.addEventListener("click", () => speakReply(text, opts.language || currentLang()));
        footer.appendChild(listenBtn);
        wrap.appendChild(footer);
      }

      feedBox.appendChild(wrap);
      feedBox.scrollTop = feedBox.scrollHeight;
    }

    function speakReply(text, lang) {
      const rt = getRuntime();
      animState.speaking = true;
      animState.drawerMode = "explain";
      animState.expression = "happy";
      if (rt.speakText) {
        rt.speakText(text, lang, () => {
          animState.speaking = false;
          animState.drawerMode = "idle";
          animState.expression = "welcoming";
        });
        return;
      }
      if ("speechSynthesis" in window) {
        try {
          window.speechSynthesis.cancel();
          const u = new SpeechSynthesisUtterance(String(text || ""));
          u.lang = lang === "mr" ? "mr-IN" : (lang === "hi" || lang === "hg" || lang === "mg") ? "hi-IN" : "en-IN";
          u.onend = u.onerror = () => {
            animState.speaking = false;
            animState.drawerMode = "idle";
            animState.expression = "welcoming";
          };
          window.speechSynthesis.speak(u);
          return;
        } catch {}
      }
      setTimeout(() => { animState.speaking = false; animState.drawerMode = "idle"; }, 2200);
    }

    async function refreshContext(showWelcome = false) {
      try {
        const l = currentLang();
        const hint = detectPortalHint();
        const res = await fetch(`/api/v1/assistant/context?portal_hint=${encodeURIComponent(hint)}&language=${encodeURIComponent(l)}`, { credentials: "same-origin" });
        if (!res.ok) return;
        const data = await res.json();
        contextLoaded = true;
        lastCtxData = data;
        syncDockUiLabels();
        if (chipsBox) {
          const sugs = Array.isArray(data.suggestions) ? data.suggestions : [];
          chipsBox.innerHTML = sugs.map((q) => `<button type="button" class="nn-niva-chip">${escHtml(q)}</button>`).join("");
          chipsBox.querySelectorAll(".nn-niva-chip").forEach((btn) => {
            btn.addEventListener("click", () => submitQuestion(btn.textContent, false));
          });
        }
        if (showWelcome && feedBox && feedBox.children.length === 0) {
          await submitQuestion("Hello NIVA", false, { skipUserBubble: true });
        }
      } catch {}
    }

    async function submitQuestion(rawQ, autoSpeak = false, opts = {}) {
      const q = String(rawQ || "").trim();
      if (!q) return;
      if (!opts.skipUserBubble) appendBubble("user", q);
      if (input && !opts.skipUserBubble) input.value = "";
      animState.drawerMode = "listen";

      try {
        const resp = await fetch("/api/v1/assistant/ask", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: q,
            language: currentLang(),
            current_path: location.pathname,
            portal_hint: detectPortalHint(),
            grievance_id: detectGrievanceId() || undefined,
            conversation_id: activeConversationId,
            save_history: !opts.skipUserBubble
          })
        });
        const data = await resp.json();
        if (data.conversation_id) activeConversationId = data.conversation_id;
        animState.drawerMode = data.animation || "explain";
        animState.expression = data.expression || "welcoming";
        animState.windPulse = 0.65;
        const replyText = data.answer || "I am NIVA, ready to help guide you on NewNivaran.";
        appendBubble("assistant", replyText, { actions: data.actions || [], language: data.language || currentLang() });
        if (Array.isArray(data.suggestions) && chipsBox) {
          chipsBox.innerHTML = data.suggestions.map((sq) => `<button type="button" class="nn-niva-chip">${escHtml(sq)}</button>`).join("");
          chipsBox.querySelectorAll(".nn-niva-chip").forEach((btn) => {
            btn.addEventListener("click", () => submitQuestion(btn.textContent, false));
          });
        }
        if (autoSpeak) speakReply(replyText, data.language || currentLang());
        else {
          animState.speaking = true;
          setTimeout(() => { animState.speaking = false; animState.drawerMode = "idle"; }, Math.min(3400, Math.max(1200, replyText.length * 22)));
        }
      } catch {
        animState.drawerMode = "idle";
        appendBubble("assistant", "I can guide you step-by-step with grievance filing, tracking, departments, or your account data.");
      }
    }

    function showChatTab(startVoice = false) {
      historyPanel?.classList.add("hidden");
      feedBox?.classList.remove("hidden");
      chipsBox?.classList.remove("hidden");
      form?.classList.remove("hidden");
      modeHistoryBtn?.classList.remove("nn-niva-mode-active");
      if (startVoice) {
        modeSpeakBtn?.classList.add("nn-niva-mode-active");
        modeChatBtn?.classList.remove("nn-niva-mode-active");
        startVoiceCapture();
      } else {
        modeChatBtn?.classList.add("nn-niva-mode-active");
        modeSpeakBtn?.classList.remove("nn-niva-mode-active");
        setTimeout(() => input?.focus(), 60);
      }
    }

    async function showHistoryTab() {
      drawer.classList.remove("hidden");
      if (activeVoiceRec) {
        try { activeVoiceRec.stopNow(); } catch {}
        activeVoiceRec = null;
      }
      animState.listening = false;
      voiceBanner?.classList.add("hidden");
      modeChatBtn?.classList.remove("nn-niva-mode-active");
      modeSpeakBtn?.classList.remove("nn-niva-mode-active");
      modeHistoryBtn?.classList.add("nn-niva-mode-active");
      feedBox?.classList.add("hidden");
      chipsBox?.classList.add("hidden");
      historyPanel?.classList.remove("hidden");
      if (!historyPanel) return;

      historyPanel.innerHTML = `<div class="p-3 rounded-xl nn-niva-bot-msg text-xs opacity-80">${escHtml(tr("Loading your private NIVA chat history..."))}</div>`;
      try {
        const res = await fetch(`/api/v1/assistant/history?portal_hint=${encodeURIComponent(detectPortalHint())}`, {
          credentials: "same-origin",
          cache: "no-store"
        });
        const data = await res.json();
        if (!data.authenticated) {
          const nextUrl = `${location.pathname}${location.search || ""}`;
          historyPanel.innerHTML = `
            <div class="p-3.5 rounded-xl nn-niva-bot-msg flex flex-col gap-2.5 text-xs">
              <p class="font-semibold">${escHtml(tr("Sign in to save and view your private chat history."))}</p>
              <p class="opacity-80">${escHtml(tr("Your conversations are encrypted and kept strictly for your account only."))}</p>
              <div class="flex flex-wrap gap-2">
                <a href="/citizen/auth?next=${encodeURIComponent(nextUrl)}" class="px-3 py-1.5 rounded-lg bg-primary text-on-primary font-semibold text-xs">${escHtml(tr("Sign In / Register"))}</a>
                <button type="button" data-hist-back class="px-3 py-1.5 rounded-lg border border-outline-strong text-xs font-semibold">${escHtml(tr("Back to Chat"))}</button>
              </div>
            </div>`;
          historyPanel.querySelector("[data-hist-back]")?.addEventListener("click", () => showChatTab(false));
          return;
        }

        const sessions = Array.isArray(data.sessions) ? data.sessions : [];
        const hdr = document.createElement("div");
        hdr.className = "flex items-center justify-between gap-2 pb-1";
        hdr.innerHTML = `
          <span class="text-[11px] font-semibold opacity-80">${escHtml(tr("Your Saved Conversations"))} (${sessions.length})</span>
          <div class="flex items-center gap-1.5">
            <button type="button" data-hist-new class="px-2 py-1 rounded-md bg-primary/15 text-primary text-[10px] font-semibold hover:bg-primary hover:text-on-primary">${escHtml(tr("New Chat"))}</button>
            ${sessions.length ? `<button type="button" data-hist-clear class="px-2 py-1 rounded-md border border-urgent/40 text-urgent text-[10px] font-semibold hover:bg-urgent hover:text-white">${escHtml(tr("Clear History"))}</button>` : ""}
          </div>`;

        historyPanel.innerHTML = "";
        historyPanel.appendChild(hdr);

        hdr.querySelector("[data-hist-new]")?.addEventListener("click", () => {
          activeConversationId = `CONV-${Date.now().toString(36).toUpperCase()}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;
          if (feedBox) feedBox.innerHTML = "";
          showChatTab(false);
          submitQuestion("Hello NIVA", false, { skipUserBubble: true });
        });
        hdr.querySelector("[data-hist-clear]")?.addEventListener("click", async () => {
          await fetch(`/api/v1/assistant/history?portal_hint=${encodeURIComponent(detectPortalHint())}`, {
            method: "DELETE",
            credentials: "same-origin"
          });
          showHistoryTab();
        });

        if (!sessions.length) {
          const empty = document.createElement("div");
          empty.className = "p-3.5 rounded-xl nn-niva-bot-msg text-xs flex flex-col gap-2";
          empty.innerHTML = `<p>${escHtml(tr("No saved chat history yet. Ask NIVA a question in Chat or Speak and it will appear here."))}</p><button type="button" data-hist-start class="self-start px-3 py-1 rounded-lg bg-primary text-on-primary text-xs font-semibold">${escHtml(tr("Back to Chat"))}</button>`;
          empty.querySelector("[data-hist-start]")?.addEventListener("click", () => showChatTab(false));
          historyPanel.appendChild(empty);
          return;
        }

        sessions.forEach((sess) => {
          const msgs = Array.isArray(sess.messages) ? sess.messages : [];
          const dtStr = String(sess.updated_at || sess.started_at || "").slice(0, 16).replace("T", " ");
          const card = document.createElement("div");
          card.className = "p-2.5 rounded-xl nn-niva-bot-msg flex flex-col gap-1.5 text-xs";
          const top = document.createElement("div");
          top.className = "flex items-center justify-between gap-2";
          top.innerHTML = `<span class="font-mono text-[10px] opacity-75">${escHtml(dtStr || sess.conversation_id)}</span><button type="button" class="px-2 py-0.5 rounded bg-primary/15 text-primary hover:bg-primary hover:text-on-primary text-[10px] font-semibold">${escHtml(tr("Open Thread"))}</button>`;
          top.querySelector("button")?.addEventListener("click", () => {
            activeConversationId = sess.conversation_id || activeConversationId;
            if (feedBox) feedBox.innerHTML = "";
            msgs.forEach((m) => {
              appendBubble(m.sender === "user" ? "user" : "assistant", m.content || "", {
                actions: m.actions || [],
                language: m.language || currentLang()
              });
            });
            showChatTab(false);
          });
          card.appendChild(top);
          msgs.slice(-4).forEach((m) => {
            const line = document.createElement("p");
            line.className = "text-[11px] leading-snug line-clamp-2";
            line.innerHTML = `<strong>${escHtml(m.sender === "user" ? tr("You") : "NIVA")}:</strong> ${escHtml(String(m.content || ""))}`;
            card.appendChild(line);
          });
          historyPanel.appendChild(card);
        });
      } catch {
        historyPanel.innerHTML = `<div class="p-3 rounded-xl nn-niva-bot-msg text-xs">${escHtml(tr("Unable to load chat history right now."))}</div>`;
      }
    }

    function openDrawer(startVoice = false) {
      drawer.classList.remove("hidden");
      syncDockUiLabels();
      refreshContext(!contextLoaded);
      showChatTab(startVoice);
    }

    async function startVoiceCapture() {
      const rt = getRuntime();
      if (!rt.captureVoice) {
        const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SR) {
          if (voiceBanner) voiceBanner.classList.remove("hidden");
          if (voiceMsg) voiceMsg.textContent = "Speech mic not supported in this browser; please type below.";
          return;
        }
        const rec = new SR();
        const l = currentLang();
        rec.lang = l === "mr" ? "mr-IN" : (l === "hi" || l === "hg" || l === "mg") ? "hi-IN" : "en-IN";
        animState.listening = true;
        if (voiceBanner) voiceBanner.classList.remove("hidden");
        if (voiceMsg) voiceMsg.textContent = `Listening (${l.toUpperCase()})... Speak now`;
        rec.onresult = (ev) => {
          const t = Array.from(ev.results || []).map((r) => r[0]?.transcript || "").join(" ").trim();
          if (t && input) input.value = t;
        };
        rec.onend = rec.onerror = () => {
          animState.listening = false;
          if (voiceBanner) voiceBanner.classList.add("hidden");
          if (input?.value.trim()) submitQuestion(input.value, true);
        };
        rec.start();
        return;
      }
      if (activeVoiceRec) {
        activeVoiceRec.stopNow();
        activeVoiceRec = null;
        animState.listening = false;
        if (voiceBanner) voiceBanner.classList.add("hidden");
        return;
      }
      animState.listening = true;
      if (voiceBanner) voiceBanner.classList.remove("hidden");
      if (voiceMsg) voiceMsg.textContent = `Listening (${currentLang().toUpperCase()})... Speak now`;
      activeVoiceRec = await rt.captureVoice(currentLang(), {
        onStart: () => { if (voiceMsg) voiceMsg.textContent = `Listening (${currentLang().toUpperCase()})...`; },
        onStatus: (s) => { if (voiceMsg) voiceMsg.textContent = s; },
        onText: (txt) => { if (input) input.value = txt; },
        onEnd: (finalTxt) => {
          activeVoiceRec = null;
          animState.listening = false;
          if (voiceBanner) voiceBanner.classList.add("hidden");
          const spoken = (finalTxt || input?.value || "").trim();
          if (spoken.length >= 2) submitQuestion(spoken, true);
        }
      });
    }

    iconBtn?.addEventListener("click", () => {
      if (drawer.classList.contains("hidden")) openDrawer(false);
      else drawer.classList.add("hidden");
    });
    closeDrawerBtn?.addEventListener("click", () => drawer.classList.add("hidden"));
    modeChatBtn?.addEventListener("click", () => openDrawer(false));
    modeSpeakBtn?.addEventListener("click", () => openDrawer(true));
    modeHistoryBtn?.addEventListener("click", showHistoryTab);
    micBtn?.addEventListener("click", startVoiceCapture);
    voiceStop?.addEventListener("click", () => { if (activeVoiceRec) activeVoiceRec.stopNow(); });
    form?.addEventListener("submit", (e) => {
      e.preventDefault();
      if (input?.value.trim()) submitQuestion(input.value, false);
    });

    document.addEventListener("click", (e) => {
      if (e.target?.closest?.(".nn-wall-sticker, #intro-tagline")) return;
      const btn = e.target?.closest?.("[data-nn-open-niva]");
      if (!btn) return;
      e.preventDefault();
      openDrawer(btn.dataset.nnOpenNiva === "speak");
    });
  }

  function bootNivaAssistant() {
    ensureSpriteLoaded();
    mountShowcaseStages();
    injectRightMiddleNivaIcon();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootNivaAssistant);
  } else {
    bootNivaAssistant();
  }
})();
