import { Canvas, useFrame } from "@react-three/fiber";
import { Environment } from "@react-three/drei";
import { useRef, useMemo, useEffect, useState } from "react";
import * as THREE from "three";

function createShieldShape(scale = 1): THREE.Shape {
  const s = scale;
  const shape = new THREE.Shape();

  // Classic heater shield — smooth bezier arch over top, straight sides, tapered point
  shape.moveTo(-0.72 * s, 0.58 * s);  // left shoulder

  // Smooth arch over the top: control points rise above the arch
  shape.bezierCurveTo(
    -0.76 * s, 1.08 * s,  // left control  — extends above-left of shoulder
     0.76 * s, 1.08 * s,  // right control — symmetric
     0.72 * s, 0.58 * s   // right shoulder
  );

  // Right side: straight line down
  shape.lineTo(0.72 * s, -0.06 * s);

  // Bottom right → point
  shape.bezierCurveTo(
     0.72 * s, -0.56 * s,
     0.40 * s, -0.94 * s,
     0,        -1.10 * s
  );

  // Point → bottom left
  shape.bezierCurveTo(
    -0.40 * s, -0.94 * s,
    -0.72 * s, -0.56 * s,
    -0.72 * s, -0.06 * s
  );

  shape.closePath();  // left side: straight line back up to left shoulder
  return shape;
}

// Soft radial glow disc behind the shield
function GlowDisc({ hasRisk }: { hasRisk: boolean }) {
  const glowTex = useMemo(() => {
    const size = 256;
    const canvas = document.createElement("canvas");
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext("2d")!;
    const cx = size / 2;
    const r = size / 2;
    const grad = ctx.createRadialGradient(cx, cx, 0, cx, cx, r);
    if (hasRisk) {
      grad.addColorStop(0,   "rgba(200, 60, 60, 0.55)");
      grad.addColorStop(0.4, "rgba(120, 20, 20, 0.22)");
      grad.addColorStop(1,   "rgba(0,0,0,0)");
    } else {
      grad.addColorStop(0,   "rgba(140, 100, 255, 0.50)");
      grad.addColorStop(0.35,"rgba(60, 120, 255, 0.22)");
      grad.addColorStop(1,   "rgba(0,0,0,0)");
    }
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);
    return new THREE.CanvasTexture(canvas);
  }, [hasRisk]);

  return (
    <mesh position={[0, -0.05, -0.55]}>
      <planeGeometry args={[3.6, 3.6]} />
      <meshBasicMaterial
        map={glowTex}
        transparent
        opacity={1}
        blending={THREE.AdditiveBlending}
        depthWrite={false}
        side={THREE.FrontSide}
      />
    </mesh>
  );
}

function ShieldScene({ highRisks }: { highRisks: number; openRisks: number }) {
  const outerRef = useRef<THREE.Mesh>(null);
  const innerRef = useRef<THREE.Mesh>(null);
  const floatRef = useRef<THREE.Group>(null);
  const mouseRef = useRef({ x: 0, y: 0 });

  const prefersReducedMotion = useMemo(
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    []
  );

  useEffect(() => {
    if (prefersReducedMotion) return;
    const handle = (e: MouseEvent) => {
      mouseRef.current = {
        x: (e.clientX / window.innerWidth - 0.5) * 2,
        y: -(e.clientY / window.innerHeight - 0.5) * 2,
      };
    };
    window.addEventListener("mousemove", handle);
    return () => window.removeEventListener("mousemove", handle);
  }, [prefersReducedMotion]);

  useFrame((state) => {
    if (prefersReducedMotion) return;
    const mesh  = outerRef.current;
    const inner = innerRef.current;
    const group = floatRef.current;
    if (!mesh || !inner || !group) return;

    const t = state.clock.getElapsedTime();
    group.position.y = Math.sin(t * 0.7) * 0.06;

    const targetY = mouseRef.current.x * 0.38 + Math.sin(t * 0.38) * 0.06;
    const targetX = -mouseRef.current.y * 0.20 + Math.cos(t * 0.28) * 0.04;
    mesh.rotation.y  += (targetY - mesh.rotation.y)  * 0.04;
    mesh.rotation.x  += (targetX - mesh.rotation.x)  * 0.04;
    inner.rotation.y  = mesh.rotation.y;
    inner.rotation.x  = mesh.rotation.x;
  });

  const outerShape = useMemo(() => createShieldShape(1.0), []);
  const innerShape = useMemo(() => createShieldShape(0.68), []);

  const outerGeo = useMemo(() => {
    const g = new THREE.ExtrudeGeometry(outerShape, {
      depth: 0.28,
      bevelEnabled: true,
      bevelThickness: 0.055,
      bevelSize: 0.038,
      bevelSegments: 10,
    });
    g.center();
    return g;
  }, [outerShape]);

  const innerGeo = useMemo(() => {
    const g = new THREE.ExtrudeGeometry(innerShape, {
      depth: 0.06,
      bevelEnabled: true,
      bevelThickness: 0.018,
      bevelSize: 0.012,
      bevelSegments: 5,
    });
    g.center();
    return g;
  }, [innerShape]);

  const hasRisk = highRisks > 0;

  // Outer shell
  const outerColor    = hasRisk ? "#1a0a18" : "#0b1230";
  const outerEmissive = hasRisk ? new THREE.Color("#500818") : new THREE.Color("#0d1f60");

  // Inner inlay — clearly lighter to read as a raised panel
  const innerColor    = hasRisk ? "#2a1024" : "#0f1e44";
  const innerEmissive = hasRisk ? new THREE.Color("#380a10") : new THREE.Color("#152870");

  // Outer depth: 0.28 → after center() front face ≈ +0.14+bevel ≈ +0.195
  // Position inner inlay so its front face is clearly proud of outer front: z=0.19
  const innerZ = 0.19;

  return (
    <group ref={floatRef}>
      {/* Environment map — drives metallic PBR reflections */}
      <Environment preset="city" background={false} />

      {/* Atmospheric glow behind shield */}
      <GlowDisc hasRisk={hasRisk} />

      {/* Ambient: enough to prevent absolute black in unlit areas */}
      <ambientLight intensity={0.35} color="#8898cc" />

      {/* Primary key light — upper right */}
      <pointLight position={[3.0, 4.0, 3.5]} color="#ffffff" intensity={12} />

      {/* Lavender rim from left */}
      <pointLight position={[-3.5, 1.2, 1.5]} color="#A78BFA" intensity={9} />

      {/* Cyan fill from lower right */}
      <pointLight position={[2.8, -1.2, 2.2]} color="#52B5FF" intensity={6} />

      {/* Pale back-top edge definition */}
      <pointLight position={[0, 3.0, -2.0]} color="#C4B5F4" intensity={3} />

      {/* Risk: amber under-glow */}
      {hasRisk && (
        <pointLight position={[0, -3, 2.5]} color="#FF8830" intensity={6} />
      )}

      {/* Outer shield body */}
      <mesh ref={outerRef} geometry={outerGeo}>
        <meshStandardMaterial
          color={outerColor}
          metalness={0.88}
          roughness={0.14}
          emissive={outerEmissive}
          emissiveIntensity={1.1}
          envMapIntensity={1.2}
        />
      </mesh>

      {/* Inner inlay — raised panel sits proud of outer face */}
      <mesh ref={innerRef} geometry={innerGeo} position={[0, 0, innerZ]}>
        <meshStandardMaterial
          color={innerColor}
          metalness={0.72}
          roughness={0.26}
          emissive={innerEmissive}
          emissiveIntensity={0.9}
          envMapIntensity={0.8}
        />
      </mesh>
    </group>
  );
}

function ShieldSVGFallback() {
  return (
    <div className="shield-svg-fallback">
      <svg viewBox="0 0 140 170" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <path
          d="M70 10C70 10 18 28 18 28L18 76C18 112 42 144 70 160C98 144 122 112 122 76L122 28Z"
          fill="#0b1230"
          stroke="#A78BFA"
          strokeWidth="1.5"
        />
        <path
          d="M70 26C70 26 32 42 32 42L32 76C32 103 50 130 70 143C90 130 108 103 108 76L108 42Z"
          fill="#0f1e44"
          stroke="#7C6DF5"
          strokeWidth="1"
        />
      </svg>
    </div>
  );
}

export function RiskShield3D({
  highRisks,
  openRisks,
}: {
  highRisks: number;
  openRisks: number;
}) {
  const [webglOk, setWebglOk] = useState<boolean | null>(null);

  useEffect(() => {
    try {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl") || canvas.getContext("experimental-webgl");
      setWebglOk(!!gl);
    } catch {
      setWebglOk(false);
    }
  }, []);

  if (webglOk === null) return null;
  if (!webglOk)         return <ShieldSVGFallback />;

  return (
    <Canvas
      camera={{ position: [0, 0, 3.6], fov: 40 }}
      style={{ background: "transparent", width: "100%", height: "100%" }}
      gl={{
        antialias: true,
        alpha: true,
        toneMapping: THREE.ACESFilmicToneMapping,
        toneMappingExposure: 1.1,
      }}
      dpr={[1, 2]}
    >
      <ShieldScene highRisks={highRisks} openRisks={openRisks} />
    </Canvas>
  );
}
