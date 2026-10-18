import React, { useEffect, useMemo, useRef } from 'react';

export type AuthFeatureKey = 'sources' | 'gaps' | 'memory';

export interface AuthVisualAccentProps {
  mode?: 'signin' | 'register';
  online?: boolean;
  loading?: boolean;
  hasError?: boolean;
  className?: string;
  isLogin?: boolean;
  activeFeature?: AuthFeatureKey | null;
}

interface GlyphNode {
  id: string;
  cx: number;
  cy: number;
  baseRadius: number;
  baseColor: string;
  isBeacon?: boolean;
}

export const AuthVisualAccent: React.FC<AuthVisualAccentProps> = ({
  mode: propMode,
  online = true,
  loading = false,
  hasError = false,
  className = '',
  isLogin,
  activeFeature: _activeFeature,
}) => {
  const mode = propMode ?? (isLogin === false ? 'register' : 'signin');
  const containerRef = useRef<HTMLDivElement | null>(null);
  const glyphGroupRef = useRef<SVGGElement | null>(null);
  const dotRefs = useRef<Array<SVGCircleElement | null>>([]);
  const rafRef = useRef<number | null>(null);

  // Handcrafted Nothing-inspired geometric glyph nodes
  const nodes = useMemo<GlyphNode[]>(() => {
    if (mode === 'signin') {
      return [
        // Center focal pair
        { id: 'c1', cx: 160, cy: 102, baseRadius: 2.8, baseColor: '#111118' },
        { id: 'c2', cx: 160, cy: 118, baseRadius: 2.8, baseColor: '#111118' },
        // Inner axis accents
        { id: 'i1', cx: 134, cy: 110, baseRadius: 1.8, baseColor: '#71717A' },
        { id: 'i2', cx: 186, cy: 110, baseRadius: 1.8, baseColor: '#71717A' },
        // Outer constellation (r ~74)
        { id: 'o1', cx: 160, cy: 36, baseRadius: 3.2, baseColor: '#111118' },
        // Signature Nothing crimson status beacon at upper right
        { id: 'beacon', cx: 208, cy: 52, baseRadius: 3.4, baseColor: '#D71921', isBeacon: true },
        { id: 'o3', cx: 234, cy: 110, baseRadius: 2.8, baseColor: '#111118' },
        { id: 'o4', cx: 216, cy: 162, baseRadius: 2.0, baseColor: '#71717A' },
        { id: 'o5', cx: 160, cy: 184, baseRadius: 3.0, baseColor: '#111118' },
        { id: 'o6', cx: 104, cy: 162, baseRadius: 2.0, baseColor: '#71717A' },
        { id: 'o7', cx: 86, cy: 110, baseRadius: 2.2, baseColor: '#A1A1AA' },
        { id: 'o8', cx: 112, cy: 52, baseRadius: 2.8, baseColor: '#111118' },
        // Quiet satellite datum
        { id: 's1', cx: 246, cy: 78, baseRadius: 1.5, baseColor: '#D4D4D0' },
      ];
    }

    // Register mode: Generative triad and shifted focal anchor
    return [
      // Central triad
      { id: 'c1', cx: 160, cy: 98, baseRadius: 2.6, baseColor: '#111118' },
      { id: 'c2', cx: 148, cy: 118, baseRadius: 2.6, baseColor: '#111118' },
      { id: 'c3', cx: 172, cy: 118, baseRadius: 2.6, baseColor: '#111118' },
      // Inner accents
      { id: 'i1', cx: 126, cy: 110, baseRadius: 1.8, baseColor: '#71717A' },
      { id: 'i2', cx: 194, cy: 110, baseRadius: 1.8, baseColor: '#71717A' },
      // Outer constellation
      { id: 'o1', cx: 160, cy: 36, baseRadius: 3.0, baseColor: '#111118' },
      { id: 'o2', cx: 208, cy: 52, baseRadius: 2.8, baseColor: '#111118' },
      { id: 'o3', cx: 234, cy: 110, baseRadius: 2.4, baseColor: '#71717A' },
      { id: 'o4', cx: 216, cy: 162, baseRadius: 2.2, baseColor: '#A1A1AA' },
      { id: 'o5', cx: 160, cy: 184, baseRadius: 3.2, baseColor: '#111118' },
      { id: 'o6', cx: 104, cy: 162, baseRadius: 2.2, baseColor: '#A1A1AA' },
      { id: 'o7', cx: 86, cy: 110, baseRadius: 2.4, baseColor: '#71717A' },
      // Signature crimson beacon shifted to upper left crest
      { id: 'beacon', cx: 112, cy: 52, baseRadius: 3.4, baseColor: '#D71921', isBeacon: true },
      // Quiet satellite datum
      { id: 's1', cx: 74, cy: 78, baseRadius: 1.5, baseColor: '#D4D4D0' },
    ];
  }, [mode]);

  // Subtle pointer micro-response (<= 1.5px) and node proximity highlight
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const mediaReduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    const mediaCoarse = window.matchMedia('(hover: none), (pointer: coarse)');
    if (mediaReduced.matches || mediaCoarse.matches) return;

    let pointerSvgX = -999;
    let pointerSvgY = -999;
    let normX = 0;
    let normY = 0;
    let currentX = 0;
    let currentY = 0;
    let active = false;

    const renderFrame = () => {
      // Gentle smoothing factor
      currentX += (normX - currentX) * 0.1;
      currentY += (normY - currentY) * 0.1;

      if (glyphGroupRef.current) {
        // Strict boundary: max 1.5px shift
        const shiftX = currentX * 1.5;
        const shiftY = currentY * 1.2;
        glyphGroupRef.current.style.transform = `translate3d(${shiftX.toFixed(2)}px, ${shiftY.toFixed(2)}px, 0)`;
      }

      // Proximity highlighting on nodes
      dotRefs.current.forEach((circleEl, idx) => {
        if (!circleEl) return;
        const node = nodes[idx];
        if (!node) return;

        if (!active) {
          circleEl.setAttribute('r', String(node.baseRadius));
          circleEl.setAttribute('fill', node.baseColor);
          return;
        }

        const dist = Math.hypot(pointerSvgX - node.cx, pointerSvgY - node.cy);
        const threshold = 48;

        if (dist < threshold && !node.isBeacon) {
          const intensity = 1 - dist / threshold;
          const boostedR = node.baseRadius + intensity * 0.75;
          circleEl.setAttribute('r', boostedR.toFixed(2));
          if (node.baseColor !== '#111118') {
            circleEl.setAttribute('fill', '#111118');
          }
        } else {
          circleEl.setAttribute('r', String(node.baseRadius));
          circleEl.setAttribute('fill', node.baseColor);
        }
      });

      if (active || Math.abs(normX - currentX) > 0.002 || Math.abs(normY - currentY) > 0.002) {
        rafRef.current = window.requestAnimationFrame(renderFrame);
      } else {
        rafRef.current = null;
      }
    };

    const schedule = () => {
      if (rafRef.current === null) {
        rafRef.current = window.requestAnimationFrame(renderFrame);
      }
    };

    const handlePointerMove = (e: PointerEvent) => {
      const rect = container.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return;

      const relX = e.clientX - rect.left;
      const relY = e.clientY - rect.top;

      active = relX >= -20 && relX <= rect.width + 20 && relY >= -20 && relY <= rect.height + 20;
      normX = Math.max(-1, Math.min(1, (relX / rect.width - 0.5) * 2));
      normY = Math.max(-1, Math.min(1, (relY / rect.height - 0.5) * 2));

      pointerSvgX = (relX / rect.width) * 320;
      pointerSvgY = (relY / rect.height) * 220;

      schedule();
    };

    const handlePointerLeave = () => {
      active = false;
      normX = 0;
      normY = 0;
      pointerSvgX = -999;
      pointerSvgY = -999;
      schedule();
    };

    window.addEventListener('pointermove', handlePointerMove, { passive: true });
    container.addEventListener('pointerleave', handlePointerLeave);

    return () => {
      window.removeEventListener('pointermove', handlePointerMove);
      container.removeEventListener('pointerleave', handlePointerLeave);
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
      }
    };
  }, [nodes]);

  const statusLabel = hasError
    ? 'FAULT'
    : loading
    ? 'SYNC'
    : online
    ? 'ONLINE'
    : 'OFFLINE';

  const statusDotClass = hasError
    ? 'ovael-auth-canvas__status-dot--alert'
    : online
    ? 'ovael-auth-canvas__status-dot--online'
    : 'ovael-auth-canvas__status-dot--offline';

  return (
    <aside
      ref={containerRef}
      className={`ovael-auth-canvas ${className}`.trim()}
      aria-hidden="true"
      data-testid="auth-visual-canvas"
    >
      {/* Top Editorial Index & Live Status */}
      <div className="ovael-auth-canvas__top">
        <span className="ovael-auth-canvas__brand-index">OVAEL—X / STUDY SYSTEM</span>
        <span className="ovael-auth-canvas__status">
          <span className={`ovael-auth-canvas__status-dot ${statusDotClass}`} />
          <span>{statusLabel}</span>
        </span>
      </div>

      {/* Signature Minimalist Glyph Graphic */}
      <div className="ovael-auth-canvas__stage" data-testid="auth-dot-matrix-motif">
        <svg
          className="ovael-auth-canvas__svg"
          viewBox="0 0 320 220"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <g ref={glyphGroupRef} className="ovael-auth-canvas__glyph-group">
            {/* Delicate architectural hairlines */}
            <circle
              cx="160"
              cy="110"
              r="74"
              stroke="#E4E4E0"
              strokeWidth="0.8"
              strokeDasharray="3 7"
              opacity="0.8"
            />
            <circle
              cx="160"
              cy="110"
              r="44"
              stroke="#EBEBEA"
              strokeWidth="0.75"
            />
            {/* Subtle horizontal datum lines */}
            <line
              x1="58"
              y1="110"
              x2="74"
              y2="110"
              stroke="#D4D4D0"
              strokeWidth="0.8"
            />
            <line
              x1="246"
              y1="110"
              x2="262"
              y2="110"
              stroke="#D4D4D0"
              strokeWidth="0.8"
            />
            {/* Top apex caliper tick */}
            <line
              x1="160"
              y1="22"
              x2="160"
              y2="30"
              stroke="#D4D4D0"
              strokeWidth="0.8"
            />

            {/* Asymmetrical Nothing-inspired constellation nodes */}
            {nodes.map((node, index) => (
              <circle
                key={node.id}
                ref={(el) => {
                  dotRefs.current[index] = el;
                }}
                cx={node.cx}
                cy={node.cy}
                r={node.baseRadius}
                fill={node.baseColor}
                className={`ovael-auth-canvas__node ${node.isBeacon ? 'ovael-auth-canvas__node--beacon' : ''}`}
              />
            ))}
          </g>
        </svg>
      </div>

      {/* Clean Editorial Statement */}
      <div className="ovael-auth-canvas__editorial">
        <h2 className="ovael-auth-canvas__quote">Think clearly.</h2>
        <p className="ovael-auth-canvas__subquote">Learn beyond the obvious.</p>
      </div>
    </aside>
  );
};

export default AuthVisualAccent;
