import React, { useEffect, useRef } from "react";

export type AuthFeatureKey = "sources" | "gaps" | "memory";

export interface AuthVisualAccentProps {
  mode?: "signin" | "register";
  online?: boolean;
  loading?: boolean;
  hasError?: boolean;
  className?: string;
  isLogin?: boolean;
  activeFeature?: AuthFeatureKey | null;
}

interface DiagramNode {
  id: string;
  label: string;
  x: number;
  y: number;
  accent?: "blue" | "amber" | "navy";
  parallaxFactor: number;
}

const DIAGRAM_NODES: DiagramNode[] = [
  { id: "N01", label: "INPUT.PARSE", x: 96, y: 112, accent: "navy", parallaxFactor: 0.6 },
  { id: "N02", label: "GRAPH.INDEX", x: 220, y: 84, accent: "blue", parallaxFactor: 1.0 },
  { id: "N03", label: "CORE.SYNTH", x: 220, y: 196, accent: "amber", parallaxFactor: 1.25 },
  { id: "N04", label: "MEMORY.NODE", x: 118, y: 276, accent: "navy", parallaxFactor: 0.8 },
  { id: "N05", label: "ADAPT.ROUTE", x: 344, y: 152, accent: "blue", parallaxFactor: 1.1 },
  { id: "N06", label: "VERIFY.OUT", x: 332, y: 284, accent: "navy", parallaxFactor: 0.75 },
];

const DIAGRAM_EDGES: Array<[number, number]> = [
  [0, 1],
  [0, 2],
  [1, 2],
  [1, 4],
  [2, 3],
  [2, 4],
  [2, 5],
  [3, 5],
  [4, 5],
];

export const AuthVisualAccent: React.FC<AuthVisualAccentProps> = ({
  mode: propMode,
  online = true,
  loading = false,
  hasError = false,
  className = "",
  isLogin,
  activeFeature: _activeFeature,
}) => {
  const mode = propMode ?? (isLogin === false ? "register" : "signin");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const pointerFollowerRef = useRef<HTMLDivElement | null>(null);
  const nodeGroupRefs = useRef<Array<SVGGElement | null>>([]);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const mediaReduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const mediaCoarse = window.matchMedia("(hover: none), (pointer: coarse)");
    if (mediaReduced.matches || mediaCoarse.matches) return;

    let targetX = 0;
    let targetY = 0;
    let currentX = 0;
    let currentY = 0;
    let pointerInside = false;
    let rawSvgX = 220;
    let rawSvgY = 196;

    const updateFrame = () => {
      currentX += (targetX - currentX) * 0.14;
      currentY += (targetY - currentY) * 0.14;

      container.style.setProperty("--px", currentX.toFixed(3));
      container.style.setProperty("--py", currentY.toFixed(3));

      nodeGroupRefs.current.forEach((nodeEl, index) => {
        if (!nodeEl) return;
        const spec = DIAGRAM_NODES[index];
        const dx = rawSvgX - spec.x;
        const dy = rawSvgY - spec.y;
        const dist = Math.hypot(dx, dy);
        const isNear = pointerInside && dist < 78;

        const shiftX = currentX * 8 * spec.parallaxFactor;
        const shiftY = currentY * 8 * spec.parallaxFactor;
        nodeEl.style.transform = `translate3d(${shiftX.toFixed(2)}px, ${shiftY.toFixed(2)}px, 0)`;
        nodeEl.setAttribute("data-near", isNear ? "true" : "false");
      });

      if (
        Math.abs(targetX - currentX) > 0.002 ||
        Math.abs(targetY - currentY) > 0.002 ||
        pointerInside
      ) {
        rafRef.current = window.requestAnimationFrame(updateFrame);
      } else {
        rafRef.current = null;
      }
    };

    const scheduleFrame = () => {
      if (rafRef.current === null) {
        rafRef.current = window.requestAnimationFrame(updateFrame);
      }
    };

    const handlePointerMove = (event: PointerEvent) => {
      const rect = container.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return;

      const relX = event.clientX - rect.left;
      const relY = event.clientY - rect.top;
      pointerInside =
        relX >= 0 && relX <= rect.width && relY >= 0 && relY <= rect.height;

      // Bounded normalized coordinates [-1, 1]
      const normX = Math.max(-1, Math.min(1, (relX / rect.width - 0.5) * 2));
      const normY = Math.max(-1, Math.min(1, (relY / rect.height - 0.5) * 2));
      targetX = normX;
      targetY = normY;

      rawSvgX = (relX / rect.width) * 440;
      rawSvgY = (relY / rect.height) * 380;

      if (pointerFollowerRef.current) {
        const clampedX = Math.max(18, Math.min(rect.width - 18, relX));
        const clampedY = Math.max(18, Math.min(rect.height - 18, relY));
        pointerFollowerRef.current.style.transform = `translate3d(${clampedX.toFixed(1)}px, ${clampedY.toFixed(1)}px, 0)`;
        pointerFollowerRef.current.style.opacity = pointerInside ? "1" : "0";
      }

      scheduleFrame();
    };

    const handlePointerLeave = () => {
      pointerInside = false;
      targetX = 0;
      targetY = 0;
      if (pointerFollowerRef.current) {
        pointerFollowerRef.current.style.opacity = "0";
      }
      scheduleFrame();
    };

    window.addEventListener("pointermove", handlePointerMove, { passive: true });
    container.addEventListener("pointerleave", handlePointerLeave);

    return () => {
      window.removeEventListener("pointermove", handlePointerMove);
      container.removeEventListener("pointerleave", handlePointerLeave);
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
      }
    };
  }, []);

  const statusText = hasError
    ? "VALIDATION FAULT"
    : loading
    ? "VERIFYING SESSION"
    : online
    ? "ADAPTIVE NODE READY"
    : "LOCAL FALLBACK";

  const statusProgress = hasError ? 35 : loading ? 72 : online ? 100 : 50;

  return (
    <aside
      ref={containerRef}
      className={`ovael-auth-canvas ${className}`.trim()}
      aria-hidden="true"
      data-testid="auth-visual-canvas"
    >
      {/* Bounded Custom SVG Pointer Follower */}
      <div ref={pointerFollowerRef} className="ovael-auth-canvas__pointer">
        <svg width="24" height="24" viewBox="0 0 28 28" fill="none">
          <circle
            cx="14"
            cy="14"
            r="9"
            stroke="#1E293B"
            strokeOpacity="0.24"
            strokeWidth="1"
            strokeDasharray="2.5 2.5"
          />
          <circle cx="14" cy="14" r="1.75" fill="#2563EB" fillOpacity="0.65" />
        </svg>
      </div>

      {/* Top Technical Canvas Header */}
      <div className="ovael-auth-canvas__header">
        <span className="ovael-auth-canvas__tag">SYS.TOPOLOGY // 01</span>
        <span className="ovael-auth-canvas__coord">
          {mode === "signin" ? "MODE: SIGN_IN" : "MODE: REGISTER"}
        </span>
      </div>

      {/* Main Interactive SVG System Diagram */}
      <div className="ovael-auth-canvas__stage">
        <svg
          className="ovael-auth-canvas__svg"
          viewBox="0 0 440 380"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          {/* Subtle calibration grid markings */}
          <g className="ovael-auth-canvas__grid">
            <line x1="40" y1="40" x2="400" y2="40" stroke="#ECEEF2" strokeWidth="1" />
            <line
              x1="40"
              y1="196"
              x2="400"
              y2="196"
              stroke="#ECEEF2"
              strokeWidth="1"
              strokeDasharray="3 5"
            />
            <line x1="40" y1="340" x2="400" y2="340" stroke="#ECEEF2" strokeWidth="1" />
            <line
              x1="220"
              y1="24"
              x2="220"
              y2="356"
              stroke="#ECEEF2"
              strokeWidth="1"
              strokeDasharray="3 5"
            />

            {/* Corner registration ticks */}
            <path d="M40 48V40H48" stroke="#CBD5E1" strokeWidth="1.2" />
            <path d="M400 48V40H392" stroke="#CBD5E1" strokeWidth="1.2" />
            <path d="M40 332V340H48" stroke="#CBD5E1" strokeWidth="1.2" />
            <path d="M400 332V340H392" stroke="#CBD5E1" strokeWidth="1.2" />
          </g>

          {/* Restrained circular orbital paths */}
          <g className="ovael-auth-canvas__orbit">
            <circle
              cx="220"
              cy="196"
              r="108"
              stroke="#E2E8F0"
              strokeWidth="1"
              strokeDasharray="4 6"
            />
            <circle
              cx="220"
              cy="196"
              r="62"
              stroke="#E2E8F0"
              strokeWidth="0.85"
            />
          </g>

          {/* Geometric connection paths with entrance draw animation */}
          <g className="ovael-auth-canvas__edges">
            {DIAGRAM_EDGES.map(([fromIdx, toIdx], idx) => {
              const from = DIAGRAM_NODES[fromIdx];
              const to = DIAGRAM_NODES[toIdx];
              const isPrimaryEdge = fromIdx === 2 || toIdx === 2;
              return (
                <line
                  key={`${from.id}-${to.id}`}
                  x1={from.x}
                  y1={from.y}
                  x2={to.x}
                  y2={to.y}
                  stroke={isPrimaryEdge ? "#94A3B8" : "#CBD5E1"}
                  strokeOpacity={isPrimaryEdge ? "0.65" : "0.45"}
                  strokeWidth={isPrimaryEdge ? "1.15" : "0.9"}
                  pathLength={100}
                  className="ovael-auth-canvas__edge"
                  style={{ animationDelay: `${180 + idx * 35}ms` }}
                />
              );
            })}
          </g>

          {/* Interactive Nodes */}
          <g className="ovael-auth-canvas__nodes">
            {DIAGRAM_NODES.map((node, index) => {
              const fillColor =
                node.accent === "blue"
                  ? "#2563EB"
                  : node.accent === "amber"
                  ? "#EAB308"
                  : "#1E293B";

              const isActiveModeNode =
                (mode === "signin" && node.id === "N02") ||
                (mode === "register" && node.id === "N05") ||
                node.id === "N03";

              return (
                <g
                  key={node.id}
                  ref={(el) => {
                    nodeGroupRefs.current[index] = el;
                  }}
                  className="ovael-auth-canvas__node"
                  data-active={isActiveModeNode ? "true" : "false"}
                >
                  {/* Hover/Proximity Halo */}
                  <circle
                    cx={node.x}
                    cy={node.y}
                    r="16"
                    className="ovael-auth-canvas__node-halo"
                    stroke={fillColor}
                    strokeWidth="1"
                  />
                  {/* Outer Ring */}
                  <circle
                    cx={node.x}
                    cy={node.y}
                    r={isActiveModeNode ? "7.5" : "5.5"}
                    fill="#FFFFFF"
                    stroke={isActiveModeNode ? fillColor : "#64748B"}
                    strokeWidth="1.25"
                  />
                  {/* Core Dot */}
                  <circle
                    cx={node.x}
                    cy={node.y}
                    r={isActiveModeNode ? "3" : "2"}
                    fill={fillColor}
                  />
                  {/* Node Annotation */}
                  <text
                    x={node.x + 12}
                    y={node.y + 3}
                    className="ovael-auth-canvas__node-label"
                  >
                    {node.id} · {node.label}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>
      </div>

      {/* Integrated Index / Status Readout (Never Clipped) */}
      <div className="ovael-auth-status-card" data-testid="auth-dot-matrix-motif">
        <div className="ovael-auth-status-card__top">
          <div className="ovael-auth-status-card__index">
            <span
              className={`ovael-auth-status-card__led ${
                hasError
                  ? "ovael-auth-status-card__led--error"
                  : online
                  ? "ovael-auth-status-card__led--online"
                  : "ovael-auth-status-card__led--offline"
              }`}
            />
            <span>INDEX // 01</span>
          </div>
          <span className="ovael-auth-status-card__state">{statusText}</span>
        </div>

        <div className="ovael-auth-status-card__bar" role="presentation">
          <div
            className="ovael-auth-status-card__bar-fill"
            style={{ width: `${statusProgress}%` }}
          />
        </div>

        <div className="ovael-auth-status-card__meta">
          <span>CHANNEL: {online ? "SYNCED" : "LOCAL"}</span>
          <span>AUTH.{mode === "signin" ? "SIGNIN" : "REGISTER"}</span>
        </div>
      </div>
    </aside>
  );
};

export default AuthVisualAccent;
