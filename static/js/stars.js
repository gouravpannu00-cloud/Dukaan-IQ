/* ============================================================================
   DukaanIQ — Interactive Star Universe Canvas
   Dark mode only. Canvas-based starfield with cursor-responsive blinking.
   ============================================================================ */

(function () {
  "use strict";

  const canvas = document.getElementById("star-canvas");
  if (!canvas) return;

  const ctx = canvas.getContext("2d", { alpha: false });
  let width, height;
  let stars = [];
  let mouse = { x: -10000, y: -10000 };
  let time = 0;

  const STAR_COUNT = 360;
  const BASE_OPACITY_MIN = 0.15;
  const BASE_OPACITY_MAX = 0.85;
  const CLOSE_DIST = 180; // px within which stars react to cursor

  // Respect reduced motion
  const prefersReduced =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function resize() {
    width = canvas.width = canvas.clientWidth;
    height = canvas.height = canvas.clientHeight;
    initStars();
  }

  function initStars() {
    stars = [];
    for (let i = 0; i < STAR_COUNT; i++) {
      stars.push({
        x: Math.random() * width,
        y: Math.random() * height,
        z: Math.random(), // depth 0..1
        size: Math.random() * 1.6 + 0.4,
        baseSpeed: Math.random() * 0.002 + 0.0008, // blink cycle speed
        phase: Math.random() * Math.PI * 2,
        baseAlpha: Math.random() * (BASE_OPACITY_MAX - BASE_OPACITY_MIN) + BASE_OPACITY_MIN,
        color: Math.random() > 0.85 ? "#bbdefb" : "#ffffff", // occasional blue-white
      });
    }
  }

  function lerp(a, b, t) { return a + (b - a) * t; }

  function draw() {
    if (prefersReduced) {
      ctx.clearRect(0, 0, width, height);
      return;
    }
    time += 0.016;

    // Faint background glow
    ctx.fillStyle = "#02040a";
    ctx.fillRect(0, 0, width, height);

    // Very subtle nebula
    const grad = ctx.createRadialGradient(width / 2, height / 2, 0, width / 2, height / 2, width);
    grad.addColorStop(0, "rgba(15, 35, 90, 0.15)");
    grad.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, width, height);

    stars.forEach((s) => {
      // Distance from cursor
      const dx = s.x - mouse.x;
      const dy = s.y - mouse.y;
      const dist = Math.hypot(dx, dy);
      const close = dist < CLOSE_DIST;
      const influence = close ? Math.max(0, 1 - dist / CLOSE_DIST) : 0;

      // Blink: base sine + cursor boost
      const blink = Math.sin(time * s.baseSpeed * 3 + s.phase);
      let alpha = s.baseAlpha + (blink * 0.4 + 0.4) * 0.4;

      if (close) {
        // Near cursor: brighter, faster blink, slight size boost
        alpha = lerp(alpha, 1.0, influence * 0.9);
        const pulse = Math.sin(time * 0.02 + s.phase) * 0.5 + 0.5;
        alpha = lerp(alpha, pulse, influence * 0.5);
      }

      alpha = Math.min(1, Math.max(0, alpha));

      // Size
      let size = s.size * s.z;
      if (close) size *= 1 + influence * 1.5;

      ctx.beginPath();
      ctx.arc(s.x, s.y, size, 0, Math.PI * 2);
      ctx.fillStyle = s.color;
      ctx.globalAlpha = alpha;
      ctx.fill();

      // Glow for bright stars
      if (alpha > 0.6 && close) {
        ctx.beginPath();
        ctx.arc(s.x, s.y, size * 3, 0, Math.PI * 2);
        const glowGrad = ctx.createRadialGradient(s.x, s.y, 0, s.x, s.y, size * 3);
        glowGrad.addColorStop(0, "rgba(59, 130, 246, 0.35)");
        glowGrad.addColorStop(1, "rgba(59, 130, 246, 0)");
        ctx.fillStyle = glowGrad;
        ctx.globalAlpha = alpha * 0.5;
        ctx.fill();
      }
    });
    ctx.globalAlpha = 1;

    // Tiny glowing particles around cursor
    if (mouse.x > 0 && mouse.y > 0 && mouse.x < width && mouse.y < height) {
      for (let i = 0; i < 2; i++) {
        const ox = (Math.random() - 0.5) * 24;
        const oy = (Math.random() - 0.5) * 24;
        ctx.beginPath();
        ctx.arc(mouse.x + ox, mouse.y + oy, 1.2, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(59, 130, 246, 0.55)";
        ctx.fill();
      }
    }

    requestAnimationFrame(draw);
  }

  window.addEventListener("mousemove", (e) => {
    mouse.x = e.clientX;
    mouse.y = e.clientY;
  });

  window.addEventListener("resize", resize);

  // Track theme changes — stop animation in light mode
  const observer = new MutationObserver(() => {
    if (document.documentElement.getAttribute("data-theme") !== "dark") {
      ctx.clearRect(0, 0, width, height);
    } else {
      draw();
    }
  });
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

  resize();
  if (!prefersReduced) draw();
})();
