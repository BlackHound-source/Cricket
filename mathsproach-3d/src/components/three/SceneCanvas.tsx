import { Suspense, useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Stars } from '@react-three/drei';
import { EffectComposer, Bloom } from '@react-three/postprocessing';
import * as THREE from 'three';
import { useAppStore } from '../../store/useAppStore';
import { sports } from '../../data/sportsData';
import { DioramaPlane3D } from './DioramaPlane3D';
import { InteractiveArena3D } from './InteractiveArena3D';

function ScrollCameraRig() {
  const { camera } = useThree();
  const targetPos = useMemo(() => new THREE.Vector3(0, 0.5, 6), []);
  const lookAtPos = useMemo(() => new THREE.Vector3(0, 0, 0), []);

  useFrame(({ pointer }) => {
    const p = useAppStore.getState().scrollProgress;
    // Continuous Z-travel from z=6 down to z=-114
    const zCam = THREE.MathUtils.lerp(6.5, -110, p);
    const yCam = 0.6 + Math.sin(p * Math.PI * 3) * 0.6 - pointer.y * 0.25;
    const xCam = Math.sin(p * Math.PI * 2) * 0.8 + pointer.x * 0.45;

    targetPos.set(xCam, yCam, zCam);
    camera.position.lerp(targetPos, 0.08);

    lookAtPos.set(pointer.x * 0.3, pointer.y * 0.15, zCam - 8);
    camera.lookAt(lookAtPos);
  });

  return null;
}

function DataParticles() {
  const pointsRef = useRef<THREE.Points>(null);
  const count = 450;

  const positions = useMemo(() => {
    const arr = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      arr[i * 3] = (Math.random() - 0.5) * 24;
      arr[i * 3 + 1] = (Math.random() - 0.5) * 14;
      arr[i * 3 + 2] = 6 - Math.random() * 125;
    }
    return arr;
  }, []);

  useFrame(({ clock }) => {
    if (pointsRef.current) {
      pointsRef.current.rotation.z = clock.getElapsedTime() * 0.015;
    }
  });

  return (
    <points ref={pointsRef}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" count={count} array={positions} itemSize={3} />
      </bufferGeometry>
      <pointsMaterial size={0.06} color="#C6FF00" transparent opacity={0.55} sizeAttenuation />
    </points>
  );
}

// Each chapter starts eight units in front of the scroll camera.
function SportsScenes() {
  const scene = useAppStore(s=>s.scene);
  const aspect = useThree(s=>s.size.width/s.size.height);
  const portrait = aspect < 1.2;
  const width = Math.min(11, aspect * (portrait ? 8 : 4.7));
  const x = portrait ? 0 : aspect * 1.65;
  const lineup = [scene, 6, 2, 1, null, 3, 4, 5, 0];
  return <>{lineup.map((sport, i) => {
    const z = -1.5 - 14.5625*i;
    if (sport === null) return <InteractiveArena3D key={i} position={[0,-0.4,z]} />;
    return <Suspense key={i} fallback={null}>
      <DioramaPlane3D imageUrl={sports[sport].image}
        position={[x, portrait ? 0.6 : -0.1, z]}
        scale={[width, width * 9/16, 1]}
        opacity={portrait ? 0.35 : i === 0 ? 1 : 0.68}
        accentColor={i%2 ? '#00D9FF' : '#C6FF00'} />
    </Suspense>
  })}</>;
}

export function SceneCanvas() {
  return (
    <div className="fixed inset-0 z-0 pointer-events-none">
      <Canvas
        dpr={[1, 1.75]}
        camera={{ position: [0, 0.6, 6.5], fov: 50, near: 0.1, far: 200 }}
        gl={{ antialias: true, powerPreference: 'high-performance' }}
      >
        <color attach="background" args={['#050507']} />
        <fog attach="fog" args={['#050507', 12, 48]} />

        <ambientLight intensity={0.45} />
        <directionalLight position={[6, 10, 8]} intensity={1.2} color="#F4F6F8" />
        <pointLight position={[-6, 4, -10]} intensity={1.4} color="#00D9FF" />
        <pointLight position={[6, -3, -30]} intensity={1.2} color="#C6FF00" />

        <ScrollCameraRig />
        <Stars radius={60} depth={80} count={1400} factor={2.5} saturation={0} fade speed={0.5} />
        <DataParticles />

        <SportsScenes />

        <EffectComposer>
          <Bloom intensity={0.45} luminanceThreshold={0.7} luminanceSmoothing={0.4} mipmapBlur />
        </EffectComposer>
      </Canvas>
    </div>
  );
}