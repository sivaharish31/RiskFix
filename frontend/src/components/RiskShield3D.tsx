import { Canvas, useFrame } from "@react-three/fiber";
import { useRef, useMemo, useEffect, useState } from "react";
import * as THREE from "three";

function createShieldShape(scale = 1): THREE.Shape {
  const s = scale;
  const shape = new THREE.Shape();
  shape.moveTo(0, 1.0 * s);
  shape.lineTo(-0.68 * s, 0.82 * s);
  shape.lineTo(-0.68 * s, 0.05 * s);
  shape.bezierCurveTo(
    -0.68 * s, -0.42 * s,
    -0.36 * s, -0.8 * s,
    0, -1.02 * s
  );
  shape.bezierCurveTo(
    0.36 * s, -0.8 * s,
    0.68 * s, -0.42 * s,
    0.68 * s, 0.05 * s
  );
  shape.lineTo(0.68 * s, 0.82 * s);
  shape.closePath();
  return shape;
}

function ShieldScene({
  highRisks,
}: {
  highRisks: number;
  openRisks: number;
}) {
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
    const mesh = outerRef.current;
    const inner = innerRef.current;
    const group = floatRef.current;
    if (!mesh || !inner || !group) return;

    const t = state.clock.getElapsedTime();

    // Smooth float
    group.position.y = Math.sin(t * 0.7) * 0.06;

    // Mouse tracking rotation
    const targetY = mouseRef.current.x * 0.4 + Math.sin(t * 0.38) * 0.06;
    const targetX = -mouseRef.current.y * 0.22 + Math.cos(t * 0.28) * 0.04;
    mesh.rotation.y += (targetY - mesh.rotation.y) * 0.04;
    mesh.rotation.x += (targetX - mesh.rotation.x) * 0.04;
    inner.rotation.y = mesh.rotation.y;
    inner.rotation.x = mesh.rotation.x;
  });

  const outerShape = useMemo(() => createShieldShape(1.0), []);
  const innerShape = useMemo(() => createShieldShape(0.68), []);

  const outerGeo = useMemo(() => {
    const g = new THREE.ExtrudeGeometry(outerShape, {
      depth: 0.26,
      bevelEnabled: true,
      bevelThickness: 0.1,
      bevelSize: 0.06,
      bevelSegments: 12,
    });
    g.center();
    return g;
  }, [outerShape]);

  const innerGeo = useMemo(() => {
    const g = new THREE.ExtrudeGeometry(innerShape, {
      depth: 0.07,
      bevelEnabled: true,
      bevelThickness: 0.03,
      bevelSize: 0.025,
      bevelSegments: 6,
    });
    g.center();
    return g;
  }, [innerShape]);

  const hasRisk = highRisks > 0;

  // Outer shell: gunmetal/steel
  const outerColor    = hasRisk ? "#2a1818" : "#1e2832";
  const outerEmissive = hasRisk ? new THREE.Color("#4a0a0a") : new THREE.Color("#001a1f");

  // Inner inlay: lighter face
  const innerColor    = hasRisk ? "#382020" : "#243040";
  const innerEmissive = hasRisk ? new THREE.Color("#200808") : new THREE.Color("#001518");

  return (
    <group ref={floatRef}>
      {/* Strong ambient so the shield is never black */}
      <ambientLight intensity={0.55} color="#aaccdd" />

      {/* Primary key light — upper-right, warm white */}
      <pointLight position={[3.0, 4.0, 3.5]} color="#ffffff" intensity={12} />

      {/* Teal rim light from the right edge — creates signature glow */}
      <pointLight position={[3.5, 0, 1.5]} color="#00d4c8" intensity={8} />

      {/* Secondary teal fill from left-top */}
      <pointLight position={[-2.5, 2.5, 2.0]} color="#00c8c0" intensity={4} />

      {/* Cool blue back-fill */}
      <pointLight position={[-1.5, -2.5, 1.0]} color="#204860" intensity={3} />

      {/* Top back rim for edge definition */}
      <pointLight position={[0, 3.5, -2.0]} color="#aaddee" intensity={2} />

      {/* Risk indicator: amber/red glow from below */}
      {hasRisk && (
        <pointLight position={[0, -3, 2.5]} color="#ff3030" intensity={6} />
      )}

      <mesh ref={outerRef} geometry={outerGeo}>
        <meshStandardMaterial
          color={outerColor}
          metalness={0.92}
          roughness={0.08}
          emissive={outerEmissive}
          emissiveIntensity={0.6}
          envMapIntensity={1.5}
        />
      </mesh>

      <mesh ref={innerRef} geometry={innerGeo} position={[0, 0, 0.21]}>
        <meshStandardMaterial
          color={innerColor}
          metalness={0.7}
          roughness={0.22}
          emissive={innerEmissive}
          emissiveIntensity={0.4}
          envMapIntensity={1.0}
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
          d="M70 8L14 30V75C14 112 40 145 70 160C100 145 126 112 126 75V30L70 8Z"
          fill="#1e2832"
          stroke="#00c9be"
          strokeWidth="1.5"
        />
        <path
          d="M70 24L30 42V75C30 103 50 130 70 143C90 130 110 103 110 75V42L70 24Z"
          fill="#243040"
          stroke="#00a898"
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
      const gl =
        canvas.getContext("webgl") ||
        canvas.getContext("experimental-webgl");
      setWebglOk(!!gl);
    } catch {
      setWebglOk(false);
    }
  }, []);

  if (webglOk === null) return null;
  if (!webglOk) return <ShieldSVGFallback />;

  return (
    <Canvas
      camera={{ position: [0, 0, 3.4], fov: 40 }}
      style={{ background: "transparent", width: "100%", height: "100%" }}
      gl={{ antialias: true, alpha: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.2 }}
      dpr={[1, 2]}
    >
      <ShieldScene highRisks={highRisks} openRisks={openRisks} />
    </Canvas>
  );
}
