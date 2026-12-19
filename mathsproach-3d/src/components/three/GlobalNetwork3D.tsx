import { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';

export function GlobalNetwork3D({ position = [0, 0, -104] }: { position?: [number, number, number] }) {
  const globeRef = useRef<THREE.Group>(null);

  useFrame(({ clock, pointer }) => {
    const t = clock.getElapsedTime();
    if (globeRef.current) {
      globeRef.current.rotation.y = t * 0.15 + pointer.x * 0.35;
      globeRef.current.rotation.x = pointer.y * 0.2;
    }
  });

  const hubs: [number, number, number][] = [
    [1.6, 0.9, 0.8],
    [-1.4, 1.1, 0.9],
    [0.5, -1.2, 1.4],
    [-0.9, -0.7, -1.6],
    [1.7, -0.3, -0.9],
  ];

  return (
    <group position={position}>
      <group ref={globeRef}>
        <mesh>
          <sphereGeometry args={[2.0, 28, 28]} />
          <meshStandardMaterial
            color="#00D9FF"
            emissive="#00D9FF"
            emissiveIntensity={0.35}
            wireframe
            transparent
            opacity={0.35}
          />
        </mesh>

        {hubs.map((pos, i) => (
          <mesh key={i} position={pos}>
            <sphereGeometry args={[0.07, 12, 12]} />
            <meshStandardMaterial color="#C6FF00" emissive="#C6FF00" emissiveIntensity={2} />
          </mesh>
        ))}
      </group>
    </group>
  );
}
