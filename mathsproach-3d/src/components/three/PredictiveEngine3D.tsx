import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

export function PredictiveEngine3D({ position = [0, 0, -44] }: { position?: [number, number, number] }) {
  const coreRef = useRef<THREE.Mesh>(null);
  const ring1Ref = useRef<THREE.Mesh>(null);
  const ring2Ref = useRef<THREE.Mesh>(null);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (coreRef.current) {
      coreRef.current.rotation.y = t * 0.4;
      coreRef.current.rotation.x = t * 0.25;
    }
    if (ring1Ref.current) {
      ring1Ref.current.rotation.z = t * 0.5;
      ring1Ref.current.rotation.x = Math.PI / 3;
    }
    if (ring2Ref.current) {
      ring2Ref.current.rotation.y = -t * 0.45;
      ring2Ref.current.rotation.z = Math.PI / 4;
    }
  });

  return (
    <group position={position}>
      {/* Central Computational Core */}
      <mesh ref={coreRef}>
        <icosahedronGeometry args={[1.15, 1]} />
        <meshStandardMaterial
          color="#00D9FF"
          emissive="#00D9FF"
          emissiveIntensity={0.9}
          wireframe
        />
      </mesh>

      <mesh>
        <sphereGeometry args={[0.55, 24, 24]} />
        <meshStandardMaterial
          color="#C6FF00"
          emissive="#C6FF00"
          emissiveIntensity={1.6}
          roughness={0.2}
        />
      </mesh>

      {/* Orbital Data Streams */}
      <mesh ref={ring1Ref}>
        <torusGeometry args={[2.1, 0.015, 12, 96]} />
        <meshBasicMaterial color="#C6FF00" transparent opacity={0.65} />
      </mesh>

      <mesh ref={ring2Ref}>
        <torusGeometry args={[2.6, 0.012, 12, 96]} />
        <meshBasicMaterial color="#00D9FF" transparent opacity={0.5} />
      </mesh>
    </group>
  );
}
