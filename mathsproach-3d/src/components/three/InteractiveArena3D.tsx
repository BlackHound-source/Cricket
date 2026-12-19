export function InteractiveArena3D({position}:{position:[number,number,number]}) {
  return <group position={position} rotation={[0.6,0.3,0]}>
    <mesh rotation={[-Math.PI/2,0,0]}>
      <circleGeometry args={[4,96]}/>
      <meshStandardMaterial color="#10382f"/>
    </mesh>
    {[1.65,3.9].map(r=><mesh key={r} position={[0,0.01,0]} rotation={[-Math.PI/2,0,0]}>
      <ringGeometry args={[r,r+0.025,96]}/><meshBasicMaterial color="#99dad0"/>
    </mesh>)}
    <mesh><boxGeometry args={[0.42,0.04,1.45]}/><meshStandardMaterial color="#d7be81"/></mesh>
    {[-1,1].map(side=><group key={side}>
      <mesh position={[0,0.025,side*0.51]}><boxGeometry args={[0.6,0.01,0.018]}/><meshBasicMaterial color="white"/></mesh>
      {[-1,0,1].map(i=><mesh key={i} position={[i*0.025,0.07,side*0.6]}>
        <cylinderGeometry args={[0.008,0.008,0.1]}/><meshBasicMaterial color="#c6ff00"/>
      </mesh>)}
    </group>)}
  </group>
}
