/* מפת הגבהים שמאחורי כל האתר. צבעים לפי מצב כהה/בהיר, ואפשר לעצור את התנועה */
(()=>{const c=document.getElementById('topo'),g=c.getContext('webgl2',{alpha:false,antialias:false,powerPreference:'low-power'});if(!g)return;
const V='#version 300 es\nin vec2 a;void main(){gl_Position=vec4(a,0.,1.);}',F=`#version 300 es
precision highp float;uniform vec2 r;uniform float t,d,lt;out vec4 o;
vec4 pm(vec4 x){x=mod(x,289.);return mod((x*34.+1.)*x,289.);}
float sn(vec3 v){const vec2 C=vec2(1./6.,1./3.);vec3 i=floor(v+dot(v,C.yyy)),x0=v-i+dot(i,C.xxx),q=step(x0.yzx,x0.xyz),l=1.-q,i1=min(q.xyz,l.zxy),i2=max(q.xyz,l.zxy),x1=x0-i1+C.xxx,x2=x0-i2+C.yyy,x3=x0-.5;
i=mod(i,289.);vec4 p=pm(pm(pm(i.z+vec4(0.,i1.z,i2.z,1.))+i.y+vec4(0.,i1.y,i2.y,1.))+i.x+vec4(0.,i1.x,i2.x,1.));
vec3 ns=.142857142857*vec3(2.,.5,1.)-vec3(0.,1.,0.);ns=vec3(.285714285714,-.928571428571,.142857142857);
vec4 j=p-49.*floor(p*ns.z*ns.z),x_=floor(j*ns.z),y_=floor(j-7.*x_),x=x_*ns.x+ns.y,y=y_*ns.x+ns.y,h=1.-abs(x)-abs(y),b0=vec4(x.xy,y.xy),b1=vec4(x.zw,y.zw),s0=floor(b0)*2.+1.,s1=floor(b1)*2.+1.,sh=-step(h,vec4(0.)),a0=b0.xzyw+s0.xzyw*sh.xxyy,a1=b1.xzyw+s1.xzyw*sh.zzww;
vec3 p0=vec3(a0.xy,h.x),p1=vec3(a0.zw,h.y),p2=vec3(a1.xy,h.z),p3=vec3(a1.zw,h.w);
vec4 n=1.79284291400159-.85373472095314*vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3));p0*=n.x;p1*=n.y;p2*=n.z;p3*=n.w;
vec4 m=max(.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.);m*=m;return 42.*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));}
void main(){vec2 q=vec2(gl_FragCoord.x,r.y-gl_FragCoord.y)/d;float w=mix(330.,470.,smoothstep(400.,1400.,r.x/d));
vec2 p=(q-vec2(30.,36.)*t*w/470.)/w;float e=sn(vec3(p*.8,t*.05))*.72+sn(vec3(p*1.7+7.3,t*.07))*.3+.12;
float l=e*5.2,k=floor(l+.5),px=abs(l-k)/max(length(vec2(dFdx(l),dFdy(l))),1e-5)/d;
float up=clamp((k+2.)/6.5,0.,1.),band=clamp((floor(l)+3.)/8.,0.,1.);
vec3 bg=mix(vec3(.004,.024,.039),vec3(.024,.115,.108),band);
vec3 ln=mix(vec3(.12,.46,.46),vec3(.50,.87,.71),up);
bg=mix(bg,mix(vec3(.905,.95,.93),vec3(.957,.98,.968),1.-band),lt);ln=mix(ln,mix(vec3(.66,.82,.77),vec3(.22,.58,.51),up),lt);
vec3 col=mix(bg,ln,(1.-smoothstep(.55,1.5,px))*mix(.8,1.,up));
col+=(fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453)-.5)*.014;o=vec4(col,1.);}`;
const P=g.createProgram();for(const [k,s] of [[g.VERTEX_SHADER,V],[g.FRAGMENT_SHADER,F]]){const h=g.createShader(k);g.shaderSource(h,s);g.compileShader(h);g.attachShader(P,h)}g.linkProgram(P);if(!g.getProgramParameter(P,g.LINK_STATUS))return;g.useProgram(P);
g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),g.STATIC_DRAW);const A=g.getAttribLocation(P,'a');g.enableVertexAttribArray(A);g.vertexAttribPointer(A,2,g.FLOAT,false,0,0);
const U=n=>g.getUniformLocation(P,n),ur=U('r'),ut=U('t'),ud=U('d'),ul=U('lt'),bs=document.querySelectorAll('[data-mv]'),H=document.documentElement;let T=40,last=0,id=0,on=!matchMedia('(prefers-reduced-motion:reduce)').matches;try{const s=localStorage.getItem('mv');if(s)on=s=='1';T=+sessionStorage.getItem('mvt')||40}catch(e){}
const draw=()=>{g.uniform2f(ur,c.width,c.height);g.uniform1f(ut,T);g.uniform1f(ul,H.dataset.theme=='light'?1:0);g.drawArrays(g.TRIANGLES,0,3)},
size=()=>{const w=c.clientWidth,h=c.clientHeight,d=Math.min(devicePixelRatio||1,2,Math.sqrt(2600000/(w*h||1)));c.width=Math.round(w*d);c.height=Math.round(h*d);g.viewport(0,0,c.width,c.height);g.uniform1f(ud,d);draw()},
tick=n=>{id=requestAnimationFrame(tick);if(n-last<31)return;T+=Math.min(n-last,60)/1000;last=n;draw()},
set=()=>{cancelAnimationFrame(id);bs.forEach(b=>b.setAttribute('aria-pressed',!on));if(on){last=performance.now();id=requestAnimationFrame(tick)}};
c.addEventListener('webglcontextlost',()=>{cancelAnimationFrame(id);c.classList.remove('go')});
new ResizeObserver(size).observe(c);size();c.classList.add('go');bs.forEach(b=>{b.hidden=false;b.onclick=()=>{on=!on;try{localStorage.setItem('mv',on?'1':'0')}catch(e){}set()}});
new MutationObserver(draw).observe(H,{attributes:true,attributeFilter:['data-theme']});addEventListener('pagehide',()=>{try{sessionStorage.setItem('mvt',T%3000)}catch(e){}});set()})()
