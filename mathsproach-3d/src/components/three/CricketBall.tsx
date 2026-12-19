import {useRef} from 'react';
import {useFrame} from '@react-three/fiber';
import type {Group} from 'three';

export function CricketBall({position}:{position:[number,number,number]}){
  const ref=useRef<Group>(null);
  useFrame((_,dt)=>{if(ref.current)ref.current.rotation.y+=0.32*dt});
  return <group position={position} ref={ref} rotation={[0.4,0,0.45]}>
    <mesh><sphereGeometry args={[1.45,64,64]}/><meshStandardMaterial color="#a4192b" roughness={0.34}/></mesh>
    {[-2,-1,0,1,2].map(i=><mesh key={i} position={[0,0,i*0.035]}>
      <torusGeometry args={[1.45,0.009,8,128]}/><meshStandardMaterial color="#fff4cd"/>
    </mesh>)}
  </group>
}
