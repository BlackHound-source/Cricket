import { useMemo, useRef } from 'react';
import { useFrame, useLoader } from '@react-three/fiber';
import * as THREE from 'three';

interface DioramaPlane3DProps {
  imageUrl: string;
  position?: [number, number, number];
  rotation?: [number, number, number];
  scale?: [number, number, number];
  opacity?: number;
  accentColor?: string;
}

export function DioramaPlane3D({
  imageUrl,
  position = [0, 0, 0],
  rotation = [0, 0, 0],
  scale = [7.5, 4.2, 1],
  opacity = 1,
  accentColor = '#00D9FF',
}: DioramaPlane3DProps) {
  const texture = useLoader(THREE.TextureLoader, imageUrl);
  const meshRef = useRef<THREE.Mesh>(null);
  const matRef = useRef<THREE.ShaderMaterial>(null);

  const uniforms = useMemo(
    () => ({
      uTexture: { value: texture },
      uTime: { value: 0 },
      uOpacity: { value: opacity },
      uAccent: { value: new THREE.Color(accentColor) },
    }),
    [texture, accentColor]
  );

  useFrame(({ clock, pointer, camera }) => {
    if (matRef.current) {
      matRef.current.uniforms.uTime.value = clock.getElapsedTime();
      const distance = camera.position.z - position[2];
      matRef.current.uniforms.uOpacity.value = opacity *
        THREE.MathUtils.smoothstep(distance, 2, 7) *
        (1 - THREE.MathUtils.smoothstep(distance, 9, 20));
    }
    if (meshRef.current) {
      meshRef.current.rotation.y = rotation[1] + pointer.x * 0.08;
      meshRef.current.rotation.x = rotation[0] - pointer.y * 0.05;
    }
  });

  return (
    <mesh ref={meshRef} position={position} rotation={rotation} scale={scale}>
      <planeGeometry args={[1, 1, 32, 32]} />
      <shaderMaterial
        ref={matRef}
        transparent
        depthWrite={false}
        side={THREE.DoubleSide}
        uniforms={uniforms}
        vertexShader={`
          varying vec2 vUv;
          uniform float uTime;
          void main() {
            vUv = uv;
            vec3 pos = position;
            pos.z += sin(pos.x * 3.0 + uTime * 1.2) * 0.03;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
          }
        `}
        fragmentShader={`
          varying vec2 vUv;
          uniform sampler2D uTexture;
          uniform float uTime;
          uniform float uOpacity;
          uniform vec3 uAccent;

          void main() {
            vec4 tex = texture2D(uTexture, vUv);
            float alpha = tex.a * uOpacity;
            if (alpha < 0.02) discard;

            // Subtle holographic scanline
            float scan = sin(vUv.y * 140.0 - uTime * 3.0) * 0.03;
            vec3 color = tex.rgb + uAccent * scan;

            gl_FragColor = vec4(color, alpha);
          }
        `}
      />
    </mesh>
  );
}
