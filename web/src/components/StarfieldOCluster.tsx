import { useEffect, useRef } from "react";

/* StarfieldOCluster — a ring of stars plus ambient micro-stars on a canvas behind
   the hero. It is still at rest. Motion only happens in response to the cursor
   (stars part and swirl as it passes, then spring back) and the loop stops as
   soon as everything has settled, so nothing animates on its own.
   It anchors to whichever element carries [data-ring-anchor]. */

interface Star {
  x: number; y: number; r: number;
  al: number; ht: number; a0: number; hit: boolean; vx: number; vy: number;
  a?: number; ro?: number; tw?: number; ph?: number; cyan?: boolean; snap?: boolean;
}

const INFL = 150;

export default function StarfieldOCluster({
  dim = true,
}: {
  isExpanded?: boolean;
  dim?: boolean;
}) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const cv = ref.current;
    if (!cv) return;
    const cx = cv.getContext("2d");
    if (!cx) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let w = 0, h = 0, raf = 0, last = 0, first = true, running = false;
    let anchor: Element | null = null;
    const mouse = { x: -9999, y: -9999, tx: -9999, ty: -9999 };

    const mk = (o: Partial<Star>): Star =>
      Object.assign({ x: 0, y: 0, r: 1, al: 1, ht: -1, a0: 1, hit: true, vx: 0, vy: 0 }, o);

    const ambient: Star[] = Array.from({ length: 130 }, () =>
      mk({
        x: Math.random(), y: Math.random(),
        r: Math.random() * 1.2 + 0.2,
        al: 1,
      }));

    const N = 220;
    const ring: Star[] = Array.from({ length: N }, (_, i) =>
      mk({
        a: (i / N) * 6.2832 + (Math.random() - 0.5) * 0.05,
        ro: (Math.random() + Math.random() - 1) * 22,
        r: Math.random() * 1.2 + 0.5,
        cyan: Math.random() < 0.35,
        tw: Math.random() * 0.003 + 0.001,
        ph: Math.random() * 6.28,
        snap: false,
        al: 1,
      }));

    const geo = { cx: 0, cy: 0, rx: 0, ry: 0 };

    const size = () => {
      const d = Math.min(window.devicePixelRatio || 1, 2);
      w = window.innerWidth;
      h = window.innerHeight;
      cv.width = w * d;
      cv.height = h * d;
      cx.setTransform(d, 0, 0, d, 0, 0);
    };

    const frame = (t: number): boolean => {
      let busy = false;
      const dt = Math.min(t - last || 16.7, 40);
      last = t;
      const k = dt / 16.67;

      if (!anchor || !anchor.isConnected) {
        anchor = document.querySelector("[data-ring-anchor]");
      }
      const R0 = Math.max(90, Math.min(220, Math.min(w, h) * 0.24));
      let tcx = w / 2;
      let tcy = h / 2;
      if (anchor) {
        const r = anchor.getBoundingClientRect();
        tcx = r.left + r.width / 2;
        tcy = r.top + r.height / 2;
      }

      if (first) {
        geo.cx = tcx; geo.cy = tcy; geo.rx = geo.ry = R0;
      }
      const ease = 1 - Math.pow(0.92, k);
      geo.cx += (tcx - geo.cx) * ease;
      geo.cy += (tcy - geo.cy) * ease;
      geo.rx += (R0 - geo.rx) * ease;
      geo.ry += (R0 - geo.ry) * ease;

      if (mouse.tx < -999 || mouse.x < -999) {
        mouse.x = mouse.tx; mouse.y = mouse.ty;
      } else {
        const m = 1 - Math.pow(0.8, k);
        mouse.x += (mouse.tx - mouse.x) * m;
        mouse.y += (mouse.ty - mouse.y) * m;
        if (Math.abs(mouse.tx - mouse.x) + Math.abs(mouse.ty - mouse.y) > 0.5) busy = true;
      }
      if (Math.abs(tcx - geo.cx) + Math.abs(tcy - geo.cy) + Math.abs(R0 - geo.rx) > 0.3) busy = true;

      cx.clearRect(0, 0, w, h);

      for (const a of ambient) {
        const px = a.x * w;
        const py = a.y * h;
        const o = 0.2 + 0.28 * Math.min(1, a.r / 1.4);
        cx.fillStyle = `rgba(166,166,166,${o.toFixed(3)})`;
        cx.beginPath();
        cx.arc(px, py, a.r * 0.9, 0, 6.2832);
        cx.fill();
      }

      const rot = 0;
      const damp = Math.pow(0.88, k);
      const dimK = dim ? 0.62 : 1;
      const sprK = 0.014 * (0.2 + 0.8 * Math.min(1, t / 1000));

      for (const s of ring) {
        const co = Math.cos((s.a ?? 0) + rot);
        const si = Math.sin((s.a ?? 0) + rot);
        const tx = geo.cx + co * (geo.rx + (s.ro ?? 0));
        const ty = geo.cy + si * (geo.ry + (s.ro ?? 0));

        if (first || s.snap) { s.x = tx; s.y = ty; s.snap = false; }

        let ax = (tx - s.x) * sprK;
        let ay = (ty - s.y) * sprK;

        if (!still) {
          const dx = s.x - mouse.x;
          const dy = s.y - mouse.y;
          const d = Math.hypot(dx, dy) || 1;
          if (d < INFL) {
            const f = 1 - d / INFL;
            const f2 = f * f;
            const ux = dx / d;
            const uy = dy / d;
            ax += ux * f2 * 0.7 - uy * f * 0.5;
            ay += uy * f2 * 0.7 + ux * f * 0.5;
          }
          s.vx = (s.vx + ax * k) * damp;
          s.vy = (s.vy + ay * k) * damp;
          s.x += s.vx * k;
          s.y += s.vy * k;
          if (Math.abs(s.vx) + Math.abs(s.vy) + Math.abs(tx - s.x) + Math.abs(ty - s.y) > 0.08) busy = true;
        } else {
          s.x = tx; s.y = ty;
        }

        const o = Math.min(1, 0.45 + 0.4 * Math.abs(Math.sin(s.ph ?? 0))) * dimK;
        cx.fillStyle = s.cyan ? `rgba(230,230,230,${o.toFixed(3)})` : `rgba(166,166,166,${o.toFixed(3)})`;
        cx.beginPath();
        cx.arc(s.x, s.y, s.r, 0, 6.2832);
        cx.fill();
      }

      first = false;
      return busy;
    };

    // draw once, then only keep animating while something is still moving
    const loop = (t: number) => {
      if (frame(t)) {
        raf = requestAnimationFrame(loop);
      } else {
        running = false;
      }
    };
    const wake = () => {
      if (still || running) return;
      running = true;
      last = 0;
      raf = requestAnimationFrame(loop);
    };
    const redraw = () => { size(); first = true; frame(16); wake(); };
    const onMove = (ev: MouseEvent) => { mouse.tx = ev.clientX; mouse.ty = ev.clientY; wake(); };
    const onLeave = () => { mouse.tx = -9999; mouse.ty = -9999; wake(); };

    size();
    frame(16);
    window.addEventListener("resize", redraw);
    window.addEventListener("scroll", wake, { passive: true });
    window.addEventListener("mousemove", onMove);
    document.addEventListener("mouseleave", onLeave);

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", redraw);
      window.removeEventListener("scroll", wake);
      window.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseleave", onLeave);
    };
  }, [dim]);

  return <canvas ref={ref} className="starfield" aria-hidden="true" />;
}
