import { Canvas, useFrame } from "@react-three/fiber";
import { useRef, useMemo, useEffect, useState } from "react";
import * as THREE from "three";

// --- Geometry generators ---

function generateStarPositions(count: number): Float32Array {
  const pos = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(2 * Math.random() - 1);
    const r = 38 + Math.random() * 28;
    pos[i * 3]     = r * Math.sin(phi) * Math.cos(theta);
    pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
    pos[i * 3 + 2] = r * Math.cos(phi);
  }
  return pos;
}

function generateGalaxyData(count: number): { positions: Float32Array; colors: Float32Array } {
  const positions = new Float32Array(count * 3);
  const colors    = new Float32Array(count * 3);
  const NUM_ARMS  = 3;

  for (let i = 0; i < count; i++) {
    const armIndex = i % NUM_ARMS;
    const tNorm    = i / count;
    const r        = 0.4 + tNorm * 7.2;
    const spin     = r * 2.7;
    const branch   = (armIndex / NUM_ARMS) * Math.PI * 2;
    const scatter  = Math.pow(Math.random(), 2.4) * 1.5;

    positions[i * 3]     = Math.cos(branch + spin) * r + (Math.random() - 0.5) * scatter;
    positions[i * 3 + 1] = (Math.random() - 0.5) * scatter * 0.17;
    positions[i * 3 + 2] = Math.sin(branch + spin) * r + (Math.random() - 0.5) * scatter;

    const t = Math.min(r / 7.2, 1);
    colors[i * 3]     = THREE.MathUtils.lerp(1.0, 0.70, t);
    colors[i * 3 + 1] = THREE.MathUtils.lerp(1.0, 0.82, t);
    colors[i * 3 + 2] = 1.0;
  }
  return { positions, colors };
}

function generateEarthGeometry(): THREE.BufferGeometry {
  const geo       = new THREE.SphereGeometry(2.0, 64, 32);
  const positions = geo.attributes.position as THREE.BufferAttribute;
  const count     = positions.count;
  const colors    = new Float32Array(count * 3);

  for (let i = 0; i < count; i++) {
    const x = positions.getX(i);
    const y = positions.getY(i);
    const z = positions.getZ(i);
    const len = Math.sqrt(x * x + y * y + z * z);
    const nx = x / len, ny = y / len, nz = z / len;

    const isPole = Math.abs(ny) > 0.84;
    const n =
      Math.sin(nx * 8.5 + ny * 3.1) * Math.cos(nz * 6.2 + nx * 4.7) * 0.5 +
      Math.sin(ny * 7.3 + nz * 5.4) * Math.cos(nx * 9.1 + nz * 3.8) * 0.3 +
      Math.sin(nx * 15.2 + nz * 11.4) * 0.2;

    if (isPole) {
      colors[i * 3] = 0.82; colors[i * 3 + 1] = 0.90; colors[i * 3 + 2] = 1.0;
    } else if (n > 0.06) {
      const ln = Math.min((n - 0.06) / 0.4, 1);
      colors[i * 3]     = 0.08 + ln * 0.22;
      colors[i * 3 + 1] = 0.18 + ln * 0.24;
      colors[i * 3 + 2] = 0.04 + ln * 0.08;
    } else {
      const on = Math.abs(n);
      colors[i * 3]     = 0.02 + on * 0.08;
      colors[i * 3 + 1] = 0.07 + on * 0.22;
      colors[i * 3 + 2] = 0.22 + on * 0.42;
    }
  }

  geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  return geo;
}

// --- Camera keyframes ---

interface Vec3 { x: number; y: number; z: number; }

const CAM_KF: Array<[number, number, number, number]> = [
  [0.00,  0,   1.6, 18 ],
  [0.25,  0.8, 0.9, 11 ],
  [0.50,  1.8, 0,   5.8],
  [0.75,  2.6, 0,   4.0],
  [1.00,  3.1, 0.2, 2.5],
];

function targetCamXYZ(p: number): Vec3 {
  for (let i = 0; i < CAM_KF.length - 1; i++) {
    const [p0, x0, y0, z0] = CAM_KF[i];
    const [p1, x1, y1, z1] = CAM_KF[i + 1];
    if (p <= p1) {
      const t = (p - p0) / (p1 - p0);
      const e = t < 0.5 ? 2 * t * t : -1 + (4 - 2 * t) * t;
      return { x: x0 + (x1 - x0) * e, y: y0 + (y1 - y0) * e, z: z0 + (z1 - z0) * e };
    }
  }
  const last = CAM_KF[CAM_KF.length - 1];
  return { x: last[1], y: last[2], z: last[3] };
}

// --- Orbital data (Nexora demo set) ---

interface OrbitalItem {
  id: number;
  type: "finding" | "control" | "document";
  color: string;
  orbitRadius: number;
  initialAngle: number;
  orbitSpeed: number;
  size: number;
}

const ORBITAL_ITEMS: OrbitalItem[] = [
  // Risk findings — innermost ring (high urgency, red/amber)
  { id: 1, type: "finding",  color: "#FF5050", orbitRadius: 1.0,  initialAngle: 0,                     orbitSpeed: 0.42, size: 0.12 },
  { id: 2, type: "finding",  color: "#FF5050", orbitRadius: 1.0,  initialAngle: Math.PI,               orbitSpeed: 0.42, size: 0.12 },
  { id: 3, type: "finding",  color: "#FFA040", orbitRadius: 1.45, initialAngle: Math.PI * 0.5,         orbitSpeed: 0.33, size: 0.10 },
  // Controls — middle ring (green = active, amber = needs attention)
  { id: 4, type: "control",  color: "#40D698", orbitRadius: 2.1,  initialAngle: 0,                     orbitSpeed: 0.21, size: 0.10 },
  { id: 5, type: "control",  color: "#FFA040", orbitRadius: 2.1,  initialAngle: Math.PI * 2 / 3,       orbitSpeed: 0.21, size: 0.10 },
  { id: 6, type: "control",  color: "#FFA040", orbitRadius: 2.1,  initialAngle: Math.PI * 4 / 3,       orbitSpeed: 0.21, size: 0.10 },
  // Documents — outer ring
  { id: 7, type: "document", color: "#7CB9FF", orbitRadius: 3.0,  initialAngle: 0,                     orbitSpeed: 0.13, size: 0.085 },
  { id: 8, type: "document", color: "#7CB9FF", orbitRadius: 3.0,  initialAngle: Math.PI * 2 / 3,       orbitSpeed: 0.13, size: 0.085 },
  { id: 9, type: "document", color: "#7CB9FF", orbitRadius: 3.0,  initialAngle: Math.PI * 4 / 3,       orbitSpeed: 0.13, size: 0.085 },
];

const ORBIT_RING_RADII = [1.0, 1.45, 2.1, 3.0];

// --- Orbital cluster (stage 2) ---

interface ClusterProps {
  opacityRef: React.MutableRefObject<number>;
  prefersReducedMotion: boolean;
}

function OrbitalCluster({ opacityRef, prefersReducedMotion }: ClusterProps) {
  const meshRefs    = useRef<(THREE.Mesh | null)[]>(ORBITAL_ITEMS.map(() => null));
  const meshMatRefs = useRef<(THREE.MeshStandardMaterial | null)[]>(ORBITAL_ITEMS.map(() => null));
  const coreMat     = useRef<THREE.MeshStandardMaterial | null>(null);
  const ringMats    = useRef<(THREE.MeshBasicMaterial | null)[]>(ORBIT_RING_RADII.map(() => null));
  const elapsed     = useRef(0);

  useFrame((_, delta) => {
    if (!prefersReducedMotion) {
      elapsed.current += delta;
    }
    const op = opacityRef.current;

    ORBITAL_ITEMS.forEach((item, i) => {
      const mesh = meshRefs.current[i];
      const mat  = meshMatRefs.current[i];
      if (!mesh || !mat) return;

      if (!prefersReducedMotion) {
        const angle = item.initialAngle + elapsed.current * item.orbitSpeed;
        mesh.position.x = Math.cos(angle) * item.orbitRadius;
        mesh.position.z = Math.sin(angle) * item.orbitRadius;
      }
      mat.opacity = op;
    });

    if (coreMat.current) coreMat.current.opacity = op;
    ringMats.current.forEach(m => { if (m) m.opacity = op * 0.26; });
  });

  return (
    <group position={[3, 0, 0]}>
      {/* Central "organisation" node */}
      <mesh>
        <sphereGeometry args={[0.18, 16, 16]} />
        <meshStandardMaterial
          ref={coreMat}
          color="#AACCFF"
          emissive={new THREE.Color("#6AABFF")}
          emissiveIntensity={2.8}
          transparent
          opacity={1}
        />
      </mesh>

      {/* Orbit rings */}
      {ORBIT_RING_RADII.map((r, i) => (
        <mesh key={`ring-${i}`} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[r, 0.007, 6, 100]} />
          <meshBasicMaterial
            ref={(el) => { ringMats.current[i] = el; }}
            color="#8A9FCC"
            transparent
            opacity={0.26}
          />
        </mesh>
      ))}

      {/* Orbital bodies */}
      {ORBITAL_ITEMS.map((item, i) => (
        <mesh
          key={item.id}
          ref={(el) => { meshRefs.current[i] = el; }}
          position={[
            Math.cos(item.initialAngle) * item.orbitRadius,
            0,
            Math.sin(item.initialAngle) * item.orbitRadius,
          ]}
        >
          <sphereGeometry args={[item.size, 10, 10]} />
          <meshStandardMaterial
            ref={(el) => { meshMatRefs.current[i] = el; }}
            color={item.color}
            emissive={new THREE.Color(item.color)}
            emissiveIntensity={1.3}
            transparent
            opacity={1}
          />
        </mesh>
      ))}
    </group>
  );
}

// --- Earth globe (stage 3+) ---

interface EarthProps {
  opacityRef: React.MutableRefObject<number>;
  prefersReducedMotion: boolean;
}

function EarthGlobe({ opacityRef, prefersReducedMotion }: EarthProps) {
  const earthMat  = useRef<THREE.MeshStandardMaterial | null>(null);
  const cloudMat  = useRef<THREE.MeshStandardMaterial | null>(null);
  const atmosMat  = useRef<THREE.MeshBasicMaterial | null>(null);
  const outerMat  = useRef<THREE.MeshBasicMaterial | null>(null);
  const earthMesh = useRef<THREE.Mesh | null>(null);
  const cloudMesh = useRef<THREE.Mesh | null>(null);

  const earthGeo = useMemo(() => generateEarthGeometry(), []);

  useEffect(() => () => { earthGeo.dispose(); }, [earthGeo]);

  useFrame((_, delta) => {
    const op = opacityRef.current;
    if (!prefersReducedMotion) {
      if (earthMesh.current) earthMesh.current.rotation.y += delta * 0.05;
      if (cloudMesh.current) cloudMesh.current.rotation.y += delta * 0.065;
    }
    if (earthMat.current) earthMat.current.opacity = op;
    if (cloudMat.current) cloudMat.current.opacity = op * 0.11;
    if (atmosMat.current) atmosMat.current.opacity = op * 0.09;
    if (outerMat.current) outerMat.current.opacity = op * 0.05;
  });

  return (
    <group position={[2.8, 0, 0]}>
      {/* Sun simulation: strong warm light from upper-right */}
      <pointLight position={[-5, 3, 5]}  color="#FFF5E0" intensity={7}   />
      {/* Blue fill from camera side */}
      <pointLight position={[0, 0, 4]}   color="#4A90FF" intensity={1.8} />
      {/* Very subtle dark-side fill */}
      <pointLight position={[6, -2, -2]} color="#040A18" intensity={0.5} />

      {/* Core: vertex-coloured ocean/land */}
      <mesh ref={earthMesh} geometry={earthGeo}>
        <meshStandardMaterial
          ref={earthMat}
          vertexColors
          metalness={0.08}
          roughness={0.88}
          transparent
          opacity={1}
        />
      </mesh>

      {/* Cloud layer */}
      <mesh ref={cloudMesh}>
        <sphereGeometry args={[2.07, 36, 24]} />
        <meshStandardMaterial
          ref={cloudMat}
          color="#ffffff"
          metalness={0}
          roughness={1}
          transparent
          opacity={0.11}
        />
      </mesh>

      {/* Inner atmosphere — rim glow */}
      <mesh>
        <sphereGeometry args={[2.44, 32, 24]} />
        <meshBasicMaterial
          ref={atmosMat}
          color="#2A7FFF"
          transparent
          opacity={0.09}
          depthWrite={false}
          blending={THREE.AdditiveBlending}
          side={THREE.BackSide}
        />
      </mesh>

      {/* Outer atmosphere halo */}
      <mesh>
        <sphereGeometry args={[2.88, 24, 18]} />
        <meshBasicMaterial
          ref={outerMat}
          color="#4AAFFF"
          transparent
          opacity={0.05}
          depthWrite={false}
          blending={THREE.AdditiveBlending}
          side={THREE.BackSide}
        />
      </mesh>
    </group>
  );
}

// --- Main inner scene ---

interface SceneProps {
  scrollRef: React.MutableRefObject<number>;
  prefersReducedMotion: boolean;
}

function CinematicScene3D({ scrollRef, prefersReducedMotion }: SceneProps) {
  const galaxyMatRef = useRef<THREE.PointsMaterial | null>(null);
  const starMatRef   = useRef<THREE.PointsMaterial | null>(null);
  const galaxyGroup  = useRef<THREE.Group | null>(null);

  const earthOpacity   = useRef(0);
  const orbitalOpacity = useRef(0);

  const camCurrent = useRef(new THREE.Vector3(0, 1.6, 18));
  const camTarget  = useRef(new THREE.Vector3(0, 1.6, 18));

  const starPos                       = useMemo(() => generateStarPositions(4000), []);
  const { positions: gPos, colors: gCol } = useMemo(() => generateGalaxyData(1800), []);

  const starGeo = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
    return g;
  }, [starPos]);

  const galaxyGeo = useMemo(() => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(gPos, 3));
    g.setAttribute("color",    new THREE.BufferAttribute(gCol, 3));
    return g;
  }, [gPos, gCol]);

  useEffect(() => () => { starGeo.dispose(); galaxyGeo.dispose(); }, [starGeo, galaxyGeo]);

  useFrame((state, delta) => {
    const p  = scrollRef.current;
    const dt = Math.min(delta, 0.05); // cap spike frames

    // ── Camera (skip in reduced-motion) ──────────────────────────
    if (!prefersReducedMotion) {
      const t = targetCamXYZ(p);
      camTarget.current.set(t.x, t.y, t.z);
      const f = 1 - Math.exp(-6 * dt);
      camCurrent.current.lerp(camTarget.current, f);
      state.camera.position.copy(camCurrent.current);
      state.camera.lookAt(2, 0, 0);
    }

    // ── Galaxy ───────────────────────────────────────────────────
    if (galaxyMatRef.current) {
      const target = p < 0.44 ? 1 : p < 0.66 ? 1 - (p - 0.44) / 0.22 : 0;
      galaxyMatRef.current.opacity += (target - galaxyMatRef.current.opacity) * 5 * dt;
    }
    if (galaxyGroup.current && !prefersReducedMotion) {
      galaxyGroup.current.rotation.y += dt * 0.012;
    }

    // ── Stars ────────────────────────────────────────────────────
    if (starMatRef.current) {
      const target = p > 0.84 ? Math.max(0.1, 0.65 - (p - 0.84) * 3.5) : 0.65;
      starMatRef.current.opacity += (target - starMatRef.current.opacity) * 3 * dt;
    }

    // ── Orbital cluster: fade in 0.37–0.50, fade out 0.60–0.72 ──
    const orbTarget = p < 0.37 ? 0
      : p < 0.50 ? (p - 0.37) / 0.13
      : p < 0.60 ? 1
      : p < 0.72 ? 1 - (p - 0.60) / 0.12
      : 0;
    orbitalOpacity.current += (orbTarget - orbitalOpacity.current) * 5 * dt;

    // ── Earth: fade in 0.61–0.76 ─────────────────────────────────
    const earthTarget = p < 0.61 ? 0 : p < 0.76 ? (p - 0.61) / 0.15 : 1;
    earthOpacity.current += (earthTarget - earthOpacity.current) * 5 * dt;
  });

  return (
    <>
      <ambientLight intensity={0.05} />
      <pointLight position={[0, 8, 10]} color="#FFFFFF" intensity={0.4} />

      {/* Stars */}
      <points geometry={starGeo}>
        <pointsMaterial
          ref={starMatRef}
          size={0.065}
          color="#FFFFFF"
          transparent
          opacity={0.65}
          sizeAttenuation
        />
      </points>

      {/* Galaxy — centred at [2.5, 0, -3], rotates around own axis */}
      <group ref={galaxyGroup} position={[2.5, 0, -3]}>
        <points geometry={galaxyGeo}>
          <pointsMaterial
            ref={galaxyMatRef}
            size={0.06}
            vertexColors
            transparent
            opacity={1}
            sizeAttenuation
          />
        </points>
        {/* Dense core */}
        <mesh>
          <sphereGeometry args={[0.28, 14, 14]} />
          <meshBasicMaterial color="#DDEEFF" transparent opacity={0.55} />
        </mesh>
      </group>

      <OrbitalCluster opacityRef={orbitalOpacity} prefersReducedMotion={prefersReducedMotion} />
      <EarthGlobe     opacityRef={earthOpacity}   prefersReducedMotion={prefersReducedMotion} />
    </>
  );
}

// --- CSS fallback ---

function CSSBackground() {
  return (
    <div
      aria-hidden="true"
      style={{
        position: "absolute", inset: 0, zIndex: 0, pointerEvents: "none",
        background: `
          radial-gradient(ellipse 60% 70% at 75% 50%, rgba(26,80,180,0.13) 0%, transparent 65%),
          radial-gradient(ellipse 40% 50% at 20% 30%, rgba(100,120,220,0.06) 0%, transparent 50%),
          #070A17
        `,
      }}
    />
  );
}

// --- Exported component ---

export interface CinematicSceneProps {
  scrollRef: React.MutableRefObject<number>;
  prefersReducedMotion: boolean;
}

export function CinematicScene({ scrollRef, prefersReducedMotion }: CinematicSceneProps) {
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
  if (!webgl) return <CSSBackground />;

  return (
    <div
      aria-hidden="true"
      style={{ position: "fixed", inset: 0, zIndex: 1, pointerEvents: "none" }}
    >
      <Canvas
        camera={{ position: [0, 1.6, 18], fov: 55 }}
        style={{ background: "transparent", width: "100%", height: "100%" }}
        gl={{
          antialias: true,
          alpha: true,
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 0.88,
        }}
        dpr={[1, 1.5]}
      >
        <CinematicScene3D scrollRef={scrollRef} prefersReducedMotion={prefersReducedMotion} />
      </Canvas>
    </div>
  );
}
