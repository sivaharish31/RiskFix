import { Canvas, useFrame } from "@react-three/fiber";
import { useRef, useMemo, useEffect, useState } from "react";
import * as THREE from "three";

function AppStarField() {
  const matRef = useRef<THREE.PointsMaterial | null>(null);
  const groupRef = useRef<THREE.Group | null>(null);

  const prefersReduced = typeof window !== "undefined"
    ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
    : false;

  const starGeo = useMemo(() => {
    const count = 2200;
    const pos = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      const r = 28 + Math.random() * 20;
      pos[i * 3]     = r * Math.sin(phi) * Math.cos(theta);
      pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
      pos[i * 3 + 2] = r * Math.cos(phi);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return g;
  }, []);

  useEffect(() => () => { starGeo.dispose(); }, [starGeo]);

  useFrame((_, delta) => {
    if (prefersReduced || !groupRef.current) return;
    groupRef.current.rotation.y += delta * 0.006;
    groupRef.current.rotation.x += delta * 0.002;
  });

  return (
    <group ref={groupRef}>
      <points geometry={starGeo}>
        <pointsMaterial
          ref={matRef}
          size={0.055}
          color="#FFFFFF"
          transparent
          opacity={0.45}
          sizeAttenuation
        />
      </points>
    </group>
  );
}

function CSSFallback() {
  return (
    <div
      aria-hidden="true"
      style={{
        position: "fixed", inset: 0, zIndex: -1,
        background: `
          radial-gradient(ellipse 50% 60% at 70% 50%, rgba(26,80,180,0.08) 0%, transparent 60%),
          radial-gradient(ellipse 40% 45% at 15% 35%, rgba(100,120,220,0.05) 0%, transparent 50%),
          #070A17
        `,
      }}
    />
  );
}

export function SceneBackground() {
  const [webgl, setWebgl] = useState<boolean | null>(null);

  useEffect(() => {
    try {
      const c = document.createElement("canvas");
      setWebgl(!!(c.getContext("webgl") || c.getContext("experimental-webgl")));
    } catch {
      setWebgl(false);
    }
  }, []);

  if (webgl === null) return null;
  if (!webgl) return <CSSFallback />;

  return (
    <div
      aria-hidden="true"
      style={{ position: "fixed", inset: 0, zIndex: 0, pointerEvents: "none" }}
    >
      <Canvas
        camera={{ position: [0, 0, 9], fov: 55 }}
        style={{ background: "transparent", width: "100%", height: "100%" }}
        gl={{
          antialias: true,
          alpha: true,
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 0.85,
        }}
        dpr={[1, 1.5]}
      >
        <AppStarField />
      </Canvas>
    </div>
  );
}
