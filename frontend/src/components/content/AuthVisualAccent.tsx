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

interface MatrixDot {
  key: string;
  row: number;
  col: number;
  cx: number;
  cy: number;
  tier: 'primary' | 'secondary' | 'ambient' | 'beacon';
  baseRadius: number;
  baseColor: string;
}

const GRID_COLS = 19;
const GRID_ROWS = 13;
const CELL_PITCH = 18;
const START_X = 38;
const START_Y = 28;
const CENTER_COL = 9;
const CENTER_ROW = 6;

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
  const dotRefs = useRef<Array<SVGCircleElement | null>>([]);
  const dialRef = useRef<SVGGElement | null>(null);
  const rafRef = useRef<number | null>(null);

  // Build deterministic Nothing-style geometric dot-matrix pattern
  const dots = useMemo<MatrixDot[]>(() => {
    const items: MatrixDot[] = [];

    for (let r = 0; r < GRID_ROWS; r++) {
      for (let c = 0; c < GRID_COLS; c++) {
        const dx = c - CENTER_COL;
        const dy = r - CENTER_ROW;
        const dist = Math.hypot(dx, dy);
        const absDx = Math.abs(dx);
        const absDy = Math.abs(dy);

        let tier: MatrixDot['tier'] = 'ambient';

        // Single iconic Nothing crimson status beacon at top-right orbital index
        if (r === 2 && c === 13) {
          tier = 'beacon';
        } else if (mode === 'signin') {
          // Concentric segmented glyph ring + precision core lock
          const onOuterGlyphRing =
            dist >= 4.2 &&
            dist <= 5.25 &&
            !(absDx === 3 && absDy === 3) &&
            !(r === CENTER_ROW && absDx > 4);
          const onInnerCore = dist <= 1.45;
          const onMidRing =
            (dist >= 2.65 && dist <= 3.25 && (absDx === 0 || absDy === 0 || absDx === absDy)) ||
            (r === CENTER_ROW && absDx === 7) ||
            (c === CENTER_COL && absDy === 5);

          if (onOuterGlyphRing || onInnerCore) {
            tier = 'primary';
          } else if (onMidRing) {
            tier = 'secondary';
          }
        } else {
          // Register mode: Expanded radial synthesis matrix
          const onOuterDiamond = absDx + absDy === 6 || absDx + absDy === 7;
          const onCrossAxis = (absDx === 0 && absDy <= 4) || (absDy === 0 && absDx <= 6);
          const onCornerCluster = absDx === 5 && absDy === 3;

          if ((onOuterDiamond && absDx <= 5 && absDy <= 5) || dist <= 1.1) {
            tier = 'primary';
          } else if (onCrossAxis || onCornerCluster) {
            tier = 'secondary';
          }
        }

        const baseRadius =
          tier === 'beacon'
            ? 3.4
            : tier === 'primary'
            ? 3.1
            : tier === 'secondary'
            ? 2.1
            : 1.15;

        const baseColor =
          tier === 'beacon'
            ? '#D71921'
            : tier === 'primary'
            ? '#111111'
            : tier === 'secondary'
            ? '#71717A'
            : '#D4D4D0';

        items.push({
          key: `${r}-${c}`,
          row: r,
          col: c,
          cx: START_X + c * CELL_PITCH,
          cy: START_Y + r * CELL_PITCH,
          tier,
          baseRadius,
          baseColor,
        });
      }
    }

    return items;
  }, [mode]);

  // Interactive pointer proximity field on the dot matrix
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
      currentX += (normX - currentX) * 0.14;
      currentY += (normY - currentY) * 0.14;

      if (dialRef.current) {
        const shiftX = currentX * 4.5;
        const shiftY = currentY * 4.5;
        dialRef.current.style.transform = `translate3d(${shiftX.toFixed(2)}px, ${shiftY.toFixed(2)}px, 0)`;
      }

      dotRefs.current.forEach((circleEl, idx) => {
        if (!circleEl) return;
        const dot = dots[idx];
        if (!dot) return;

        if (!active) {
          circleEl.setAttribute('r', String(dot.baseRadius));
          circleEl.setAttribute('fill', dot.baseColor);
          return;
        }

        const dist = Math.hypot(pointerSvgX - dot.cx, pointerSvgY - dot.cy);
        const radiusThreshold = 76;

        if (dist < radiusThreshold && dot.tier !== 'beacon') {
          const intensity = 1 - dist / radiusThreshold;
          const boostedR = dot.baseRadius + intensity * 1.65;
          circleEl.setAttribute('r', boostedR.toFixed(2));
          if (intensity > 0.45) {
            circleEl.setAttribute('fill', '#111111');
          } else if (dot.tier === 'ambient') {
            circleEl.setAttribute('fill', '#71717A');
          }
        } else {
          circleEl.setAttribute('r', String(dot.baseRadius));
          circleEl.setAttribute('fill', dot.baseColor);
        }
      });

      if (active || Math.abs(normX - currentX) > 0.003 || Math.abs(normY - currentY) > 0.003) {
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

      active = relX >= -40 && relX <= rect.width + 40 && relY >= -40 && relY <= rect.height + 40;
      normX = Math.max(-1, Math.min(1, (relX / rect.width - 0.5) * 2));
      normY = Math.max(-1, Math.min(1, (relY / rect.height - 0.5) * 2));

      pointerSvgX = (relX / rect.width) * 400;
      pointerSvgY = (relY / rect.height) * 272;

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
  }, [dots]);

  const statusLabel = hasError
    ? 'FAULT DETECTED'
    : loading
    ? 'AUTHENTICATING'
    : online
    ? 'ADAPTIVE READY'
    : 'LOCAL FALLBACK';

  const activeBars = hasError ? 8 : loading ? 18 : online ? 24 : 12;

  return (
    <aside
      ref={containerRef}
      className={`ovael-auth-canvas ${className}`.trim()}
      aria-hidden="true"
      data-testid="auth-visual-canvas"
    >
      {/* Top Industrial Spec Strip */}
      <div className="ovael-auth-canvas__topbar">
        <div className="ovael-auth-canvas__topbar-left">
          <span className="ovael-auth-canvas__mini-grid" />
          <span>OVAEL-X // GLYPH MATRIX</span>
        </div>
        <div className="ovael-auth-canvas__topbar-right">
          <span>SYS.01</span>
          <span
            className={`ovael-auth-canvas__beacon ${
              hasError || !online ? 'ovael-auth-canvas__beacon--alert' : ''
            }`}
          />
        </div>
      </div>

      {/* Center Dot-Matrix Glyph Stage */}
      <div className="ovael-auth-canvas__matrix-stage">
        {/* Corner Fiducial Crosshairs */}
        <span className="ovael-auth-canvas__fiducial ovael-auth-canvas__fiducial--tl">+</span>
        <span className="ovael-auth-canvas__fiducial ovael-auth-canvas__fiducial--tr">+</span>
        <span className="ovael-auth-canvas__fiducial ovael-auth-canvas__fiducial--bl">+</span>
        <span className="ovael-auth-canvas__fiducial ovael-auth-canvas__fiducial--br">+</span>

        <svg
          className="ovael-auth-canvas__svg"
          viewBox="0 0 400 272"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          {/* Subtle technical dial overlay */}
          <g ref={dialRef} className="ovael-auth-canvas__dial">
            <circle
              cx={START_X + CENTER_COL * CELL_PITCH}
              cy={START_Y + CENTER_ROW * CELL_PITCH}
              r="98"
              stroke="#D6D6D2"
              strokeWidth="0.75"
              strokeDasharray="2 6"
            />
            <circle
              cx={START_X + CENTER_COL * CELL_PITCH}
              cy={START_Y + CENTER_ROW * CELL_PITCH}
              r="62"
              stroke="#E4E4E0"
              strokeWidth="0.75"
            />
            {/* Cardinal Calibration Hairlines */}
            <line
              x1={START_X + CENTER_COL * CELL_PITCH - 114}
              y1={START_Y + CENTER_ROW * CELL_PITCH}
              x2={START_X + CENTER_COL * CELL_PITCH - 92}
              y2={START_Y + CENTER_ROW * CELL_PITCH}
              stroke="#858585"
              strokeWidth="1"
            />
            <line
              x1={START_X + CENTER_COL * CELL_PITCH + 92}
              y1={START_Y + CENTER_ROW * CELL_PITCH}
              x2={START_X + CENTER_COL * CELL_PITCH + 114}
              y2={START_Y + CENTER_ROW * CELL_PITCH}
              stroke="#858585"
              strokeWidth="1"
            />
          </g>

          {/* 19x13 Precision Monochromatic Dot Matrix */}
          <g className="ovael-auth-canvas__dots">
            {dots.map((dot, index) => (
              <circle
                key={dot.key}
                ref={(el) => {
                  dotRefs.current[index] = el;
                }}
                cx={dot.cx}
                cy={dot.cy}
                r={dot.baseRadius}
                fill={dot.baseColor}
                className={`ovael-auth-canvas__dot ovael-auth-canvas__dot--${dot.tier}`}
              />
            ))}
          </g>
        </svg>

        {/* Subtle bottom-left / bottom-right coordinate captions inside stage */}
        <div className="ovael-auth-canvas__stage-footer">
          <span>ARRAY: 19×13 ORTHO</span>
          <span>{mode === 'signin' ? 'GLYPH // CORE.01' : 'GLYPH // INIT.02'}</span>
        </div>
      </div>

      {/* Segmented Hardware Signal Meter */}
      <div className="ovael-auth-canvas__meter" role="presentation">
        <div className="ovael-auth-canvas__meter-header">
          <span>SIGNAL TELEMETRY</span>
          <span>{online ? '100%' : '50%'}</span>
        </div>
        <div className="ovael-auth-canvas__meter-bars">
          {Array.from({ length: 28 }).map((_, i) => (
            <span
              key={i}
              className={`ovael-auth-canvas__meter-bar ${
                i < activeBars ? 'ovael-auth-canvas__meter-bar--active' : ''
              } ${i === activeBars - 1 && hasError ? 'ovael-auth-canvas__meter-bar--error' : ''}`}
            />
          ))}
        </div>
      </div>

      {/* 2x2 Architectural Bento Spec Table */}
      <div className="ovael-auth-canvas__specs" data-testid="auth-dot-matrix-motif">
        <div className="ovael-auth-canvas__spec-cell">
          <span className="ovael-auth-canvas__spec-label">NODE STATUS</span>
          <span className="ovael-auth-canvas__spec-value">
            <span
              className={`ovael-auth-canvas__status-dot ${
                hasError
                  ? 'ovael-auth-canvas__status-dot--error'
                  : online
                  ? 'ovael-auth-canvas__status-dot--online'
                  : 'ovael-auth-canvas__status-dot--offline'
              }`}
            />
            {statusLabel}
          </span>
        </div>

        <div className="ovael-auth-canvas__spec-cell">
          <span className="ovael-auth-canvas__spec-label">ACCESS CHANNEL</span>
          <span className="ovael-auth-canvas__spec-value">
            {mode === 'signin' ? '01 // SIGN_IN' : '02 // REGISTER'}
          </span>
        </div>

        <div className="ovael-auth-canvas__spec-cell">
          <span className="ovael-auth-canvas__spec-label">ARCHITECTURE</span>
          <span className="ovael-auth-canvas__spec-value">ADAPTIVE.IR // V5</span>
        </div>

        <div className="ovael-auth-canvas__spec-cell">
          <span className="ovael-auth-canvas__spec-label">INDEX</span>
          <span className="ovael-auth-canvas__spec-value">
            {online ? 'SYNCED · MONO' : 'LOCAL · CACHE'}
          </span>
        </div>
      </div>
    </aside>
  );
};

export default AuthVisualAccent;
