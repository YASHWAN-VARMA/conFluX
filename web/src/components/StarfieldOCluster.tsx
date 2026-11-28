import { useEffect, useRef } from "react";

/* StarfieldOCluster — ported to TypeScript from the reference build.
   A full-screen canvas behind the hero: a ring of ~220 stars plus ambient
   micro-stars, with cursor repel and swirl. It anchors to whichever element
   carries [data-ring-anchor], so the ring frames that element.

   We never expand it on the landing page (there is no search bar there), so it
   stays a calm backdrop rather than a blast effect. */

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

    let w = 0, h = 0, raf = 0, last = 0, first = true;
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

    const frame = (t: number) => {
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
      }

      cx.fillStyle = "#050816";
      cx.fillRect(0, 0, w, h);

      for (const a of ambient) {
        if (!still) {
          a.y -= 0.00004 * 16 * k;
          a.x += 0.00002 * 5 * k;
          if (a.y < 0) a.y = 1;
          if (a.x > 1) a.x = 0;
        }
        const px = a.x * w;
        const py = a.y * h;
        const o = (0.22 + 0.5 * Math.abs(Math.sin(t * 0.0012 + a.r * 6))) * 0.9;
        cx.fillStyle = `rgba(200,225,255,${o.toFixed(3)})`;
        cx.beginPath();
        cx.arc(px, py, a.r * 0.9, 0, 6.2832);
        cx.fill();
      }

      const rot = still ? 0 : t * 0.00003;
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
        } else {
          s.x = tx; s.y = ty;
        }

        const o = Math.min(1, 0.4 + 0.6 * Math.abs(Math.sin((s.ph ?? 0) + t * (s.tw ?? 0.002)))) * dimK;
        if (s.cyan) {
          cx.fillStyle = `rgba(125,211,252,${(o * 0.14).toFixed(3)})`;
          cx.beginPath(); cx.arc(s.x, s.y, s.r * 3.2, 0, 6.2832); cx.fill();
          cx.fillStyle = `rgba(160,228,255,${o.toFixed(3)})`;
        } else {
          cx.fillStyle = `rgba(255,255,255,${o.toFixed(3)})`;
        }
        cx.beginPath();
        cx.arc(s.x, s.y, s.r, 0, 6.2832);
        cx.fill();
      }

      first = false;
    };

    size();
    const loop = (t: number) => {
      frame(t);
      raf = requestAnimationFrame(loop);
    };
    const onMove = (ev: MouseEvent) => { mouse.tx = ev.clientX; mouse.ty = ev.clientY; };
    const onLeave = () => { mouse.tx = -9999; mouse.ty = -9999; };

    if (still) {
      frame(16);
    } else {
      raf = requestAnimationFrame(loop);
    }
    window.addEventListener("resize", size);
    window.addEventListener("mousemove", onMove);
    document.addEventListener("mouseleave", onLeave);

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", size);
      window.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseleave", onLeave);
    };
  }, [dim]);

  return <canvas ref={ref} className="starfield" aria-hidden="true" />;
}
