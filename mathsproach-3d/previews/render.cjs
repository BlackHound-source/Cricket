const {createCanvas}=require('@napi-rs/canvas')
const canvas=createCanvas(1280,720), c=canvas.getContext('2d')
const {sin,cos,PI,exp,pow}=Math, tau=2*PI, lime='#ceff32', ice='#72f8ff',white='#f6fff5'
const clamp=x=>Math.min(1,Math.max(0,x))
function smooth(x){x=clamp(x);return x*x*(3-2*x)}
function rand(i){const a=sin(71.6*i+2.3)*13871;return a-Math.floor(a)}
function dot(x,y,r,color){c.fillStyle=color;c.beginPath();c.arc(x,y,r,0,tau);c.fill()}
function line(x,y,X,Y,color,w=1){c.strokeStyle=color;c.lineWidth=w;c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);c.stroke()}
function label(s,x,y,size,color,font='Menlo'){c.fillStyle=color;c.font='bold '+size+'px '+font;c.textAlign='center';c.fillText(s,x,y)}
function glow(x,y,r,color){const g=c.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,'transparent');dot(x,y,r,g)}
function ball(x,y,r,k,a){
 c.save();c.translate(x,y);c.rotate(a)
 const g=c.createRadialGradient(-.38*r,-.48*r,0,0,0,r)
 g.addColorStop(0,[white,'#ff866d','#ffae54','#f7ff93'][k]);g.addColorStop(.7,['#b4c9cb','#a20e24','#db571a','#b7d626'][k]);g.addColorStop(1,['#465464','#420615','#5c1d09','#586810'][k])
 dot(0,0,r,g);c.clip();c.scale(r,r)
 c.lineWidth=.05;c.strokeStyle='#101822'
 if(k===0){
 for(let j=-1;j<5;j++){
 const b=j*tau/5,x=j<0?0:.92*cos(b),y=j<0?0:.92*sin(b)
 c.beginPath();for(let i=0;i<5;i++)c.lineTo(x+.325*cos(i*tau/5+(j<0?0:PI)),y+.325*sin(i*tau/5+(j<0?0:PI)))
 c.fillStyle='#101921';c.fill()
 if(j>=0)line(0.31*cos(b),.31*sin(b),x,y,'#101921',.025)
 }
 }else if(k===1){
 for(let i=-2;i<=2;i++){c.setLineDash(i?[.07,.04]:[]);line(.065*i,-1,.065*i,1,'#ffe4cf',.028)}
 }else{
 if(k===2){line(-1,0,1,0,'#24150f',.055);line(0,-1,0,1,'#24150f',.055)}
 for(let d of [-1,1]){c.beginPath();c.moveTo(d*.8,-1);c.bezierCurveTo(d*.18,-.5,d*.18,.5,d*.8,1);c.strokeStyle=k===2?'#25150f':white;c.lineWidth=k===2?.055:.084;c.stroke()}
 }
 c.restore()
}
function athlete(t){
 const form=smooth(t/1.5),kick=smooth((t-1.65)/.95),flight=clamp((t-2.46)/1.12),burst=smooth((t-3.53)/.95)
 const turn=.65*(1-form)-.25*kick
 const hip=[-56,6,0],neck=[-43-42*kick,-115,0]
 const angle=-1.35+2.59*kick
 const knee=[-56+82*sin(angle*.72),6+82*cos(angle*.72),20]
 const foot=[knee[0]+79*sin(angle),knee[1]+79*cos(angle),20]
 const parts=[
 [hip,neck,24,36,440],[neck,[neck[0]+5,-151,0],11,12,70],
 [[neck[0]+8,-181,0],[neck[0]+10,-135,0],22,17,200],
 [hip,[-32,84,-17],22,14,145],[[-32,84,-17],[-51,162,-17],14,8,130],
 [[-51,162,-17],[-18,165,-17],10,7,50],
 [hip,knee,22,14,150],[knee,foot,15,8,135],[foot,[foot[0]+27,foot[1]+5,20],10,6,55],
 [neck,[-120-18*kick,-74,24],15,10,100],[[-120-18*kick,-74,24],[-174,-99+54*kick,25],10,6,90],
 [neck,[13,-75-40*kick,-20],14,10,100],[[13,-75-40*kick,-20],[59,-113-21*kick,-20],10,6,85]]
 let id=0
 for(const [p,q,r,s,n] of parts){
 const d=Math.atan2(q[1]-p[1],q[0]-p[0])
 for(let j=0;j<n;j++){
 id++;const f=rand(id),a=id*2.4,R=(r+(s-r)*f)*(p[1]===-181?Math.sqrt(4*f*(1-f)):1)
 const z=p[2]+(q[2]-p[2])*f+R*sin(a),X=p[0]+(q[0]-p[0])*f-R*sin(d)*cos(a)
 const x=X*cos(turn)+z*sin(turn), y=p[1]+(q[1]-p[1])*f+R*cos(d)*cos(a)
 const h=smooth((form-rand(id+900)*.35)/.65)
 c.globalAlpha=(.42+.58*rand(id+172))*(1-flight)*(.4+.6*h)
 label('πΣ01+×∆√∫'[id%9],x*h+(rand(id+4)-.5)*1100*(1-h),y*h+(rand(id+5)-.5)*580*(1-h),7+3*rand(id+6),z<0?ice:id%3?lime:white)
 }}
 c.globalAlpha=1
 const x=108*(1-flight),y=125*(1-kick)+84*kick-202*flight+118*flight*flight
 if(!burst)ball(x,y,31/(1-.84*flight),0,flight*5)
 else for(let i=0;i<1200;i++){
 const a=i*2.4,r=Math.sqrt(rand(i))*185+burst*(280+rand(i+31)*530)
 c.globalAlpha=1-burst;label('01Σ∆'[i%4],r*cos(a),r*sin(a),12,i%2?lime:white)
 }
 c.globalAlpha=1
}
function frozen(t){
 const stop=smooth(t/1.35),collapse=pow(clamp((t-3.12)/.8),3),scan=smooth((t-1.15)/.68)*(1-collapse)
 const balls=[[-295,-35,68],[-92,33,42],[117,-30,80],[310,44,38]]
 balls.forEach(([X,Y,r],i)=>{
 const x=X*(1-collapse)+(i%2?1:-1)*350*(1-stop),y=Y*(1-collapse)+190*(1-stop)**2
 if(scan>0){
 c.globalAlpha=scan
 c.setLineDash([4,6]);c.beginPath()
 for(let j=-100;j<=114;j++)c.lineTo(x+j,y-j*.65+j*j*.002)
 c.strokeStyle=ice;c.lineWidth=1;c.stroke();c.setLineDash([])
 const side=i%2?1:-1
 line(x,y,x,y+side*128,'#7998aa')
 dot(x,y+side*128,3,lime)
 label(['v = 28 m/s','ω = 96 rad/s','θ = 48°','v = 53 m/s'][i],x,y+side*151+4,13,white)
 c.beginPath();c.arc(x,y,r+13,-PI/2,tau*scan-PI/2);c.strokeStyle=lime;c.stroke()
 }
 c.globalAlpha=1-collapse
 if(collapse<1)ball(x,y,r*(1-collapse),i,stop*3+i*.72+collapse*4)
 })
 c.globalAlpha=1
 glow(0,0,270*collapse+.01,'rgba(134,255,198,'+(collapse*(1-smooth((t-3.92)/.6)))+')')
}
function dna(t){
 const morph=smooth((t-1.6)/1.15),beat=exp(-(((t-3.1)*14)**2))+.7*exp(-(((t-3.4)*15)**2))
 const wave=clamp((t-3.4)/1.12)
 glow(0,0,205+beat*90,'#064449')
 for(let i=0;i<180;i++){
 const f=i/180,a=f*tau,b=2.15*a-t*3
 const R=(1+beat*.15)*(1+wave**3*4)
 const hx=155*sin(a)**3*R,hy=(-124*cos(a)+48*cos(2*a)+20*cos(3*a)+10*cos(4*a)-19)*R
 for(const side of [-1,1]){
 const x=(1-morph)*(f-.5)*724+morph*hx*(side===1?1:.85)
 const y=(1-morph)*(side*82*cos(b)-x*.16)+morph*hy*(side===1?1:.85)
 c.globalAlpha=(.65+.35*sin(b)*side)*(1-wave**2)
 if(i%3===0&&side===1)line(x,y,x*(1-.15*morph),y-164*cos(b)*(1-morph)-.15*hy*morph,'#459399',1)
 const color=side===1?lime:ice
 dot(x,y,2.4+side*sin(b),color)
 if(i%12===0)label(['92%','Σx','xG','Δt','7.8'][i/12%5],x,y+side*16,10,color)
 }}
 c.globalAlpha=1-wave
 if(wave>0){c.beginPath();c.arc(0,0,175+wave*455,0,tau);c.strokeStyle=ice;c.lineWidth=4;c.stroke()}
 c.globalAlpha=1
}
function render(mode,t){
 c.save();c.scale(4/3,4/3);c.translate(480,270)
 c.fillStyle='#04060b';c.fillRect(-480,-270,960,540)
 glow(0,0,480,mode===1?'#09212b':'#101c28')
 for(let i=0;i<340;i++)dot(rand(i)*960-480,rand(i+941)*540-270,.3+rand(i+39)*.8,'#abdcff59')
 const end=smooth((t-(mode===2?3.95:4.26))/.5)
 if(end<1)[athlete,frozen,dna][mode-1](t)
 c.globalAlpha=1-end
 label(['01   /   THE ATHLETE INSIDE THE EQUATION','02   /   THE FROZEN MOMENT','03   /   DIGITAL DNA'][mode-1],0,-222,13,white)
 line(-155,226,155,226,'#334149',2);line(-155,226,-155+310*t/5.5,226,lime,2)
 c.globalAlpha=end
 label('MATHSPROACH',0,18,58*end+.01,white,'Arial')
 label('S P O R T S   I N T E L L I G E N C E',0,56,12,lime)
 c.restore()
}
async function main(){
 const mode=+process.argv[2]
 for(let i=0;i<132;i++){
 render(mode,i/24)
 if(!process.stdout.write(canvas.data()))await require('events').once(process.stdout,'drain')
 }
}
main()
