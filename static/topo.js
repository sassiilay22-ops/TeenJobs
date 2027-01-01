/* מפת הגבהים שמאחורי כל האתר. צבעים לפי מצב כהה/בהיר, ואפשר לעצור את התנועה.
   18.5: החישוב הכבד (הרעש) נעשה פעם אחת לכל ריבוע של 8 פיקסלים לתוך תמונה קטנה, והמסך רק מחליק ביניהם. אותה תמונה, חלק קטן מהעבודה */
(()=>{const c=document.getElementById('topo'),g=c.getContext('webgl2',{alpha:false,antialias:false,powerPreference:'low-power'});if(!g)return;
const V='#version 300 es\nin vec2 a;void main(){gl_Position=vec4(a,0.,1.);}',
N=`#version 300 es
precision highp float;precision highp int;uniform vec2 r;uniform float t,d,lt;out vec4 o;
vec4 pm(vec4 x){x=mod(x,289.);return mod((x*34.+1.)*x,289.);}
float sn(vec3 v){const vec2 C=vec2(1./6.,1./3.);vec3 i=floor(v+dot(v,C.yyy)),x0=v-i+dot(i,C.xxx),q=step(x0.yzx,x0.xyz),l=1.-q,i1=min(q.xyz,l.zxy),i2=max(q.xyz,l.zxy),x1=x0-i1+C.xxx,x2=x0-i2+C.yyy,x3=x0-.5;
i=mod(i,289.);vec4 p=pm(pm(pm(i.z+vec4(0.,i1.z,i2.z,1.))+i.y+vec4(0.,i1.y,i2.y,1.))+i.x+vec4(0.,i1.x,i2.x,1.));
vec3 ns=vec3(.285714285714,-.928571428571,.142857142857);
vec4 j=p-49.*floor(p*ns.z*ns.z),x_=floor(j*ns.z),y_=floor(j-7.*x_),x=x_*ns.x+ns.y,y=y_*ns.x+ns.y,h=1.-abs(x)-abs(y),b0=vec4(x.xy,y.xy),b1=vec4(x.zw,y.zw),s0=floor(b0)*2.+1.,s1=floor(b1)*2.+1.,sh=-step(h,vec4(0.)),a0=b0.xzyw+s0.xzyw*sh.xxyy,a1=b1.xzyw+s1.xzyw*sh.zzww;
vec3 p0=vec3(a0.xy,h.x),p1=vec3(a0.zw,h.y),p2=vec3(a1.xy,h.z),p3=vec3(a1.zw,h.w);
vec4 n=1.79284291400159-.85373472095314*vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3));p0*=n.x;p1*=n.y;p2*=n.z;p3*=n.w;
vec4 m=max(.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.);m*=m;return 42.*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));}
float E(vec2 q){float w=mix(330.,470.,smoothstep(400.,1400.,r.x/d));vec2 p=(q-vec2(30.,36.)*t*w/470.)/w;return sn(vec3(p*.8,t*.05))*.72+sn(vec3(p*1.7+7.3,t*.07))*.3+.12;}
`,
/* הגובה נשמר בשני חלקים (גס + שארית), כי בתמונה של 16 ביט מספר אחד לא מדויק מספיק לקווים חלקים */
A=N+`void main(){float e=E((gl_FragCoord.xy-2.)*8.),k=floor(e*32.)/32.;o=vec4(k,e-k,0.,1.);}`,
L=`void main(){vec2 q=vec2(gl_FragCoord.x,r.y-gl_FragCoord.y)/d;float e=G(q);
float l=e*5.2,k=floor(l+.5),px=abs(l-k)/max(length(vec2(dFdx(l),dFdy(l))),1e-5)/d;
float up=clamp((k+2.)/6.5,0.,1.),band=clamp((floor(l)+3.)/8.,0.,1.);
vec3 bg=mix(vec3(.035,.029,.016),vec3(.105,.085,.036),band);
vec3 ln=mix(vec3(.40,.30,.09),vec3(.84,.64,.19),up);
bg=mix(bg,mix(vec3(.945,.925,.875),vec3(.98,.968,.935),1.-band),lt);ln=mix(ln,mix(vec3(.85,.78,.62),vec3(.72,.54,.14),up),lt);
vec3 col=mix(bg,ln,(1.-smoothstep(.55,1.5,px))*mix(.8,1.,up));
col+=(fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453)-.5)*.014;o=vec4(col,1.);}`,
B=`#version 300 es
precision highp float;uniform vec2 r,z;uniform float t,d,lt;uniform highp sampler2D f;out vec4 o;
float S(vec2 p){return dot(texture(f,p/z).xy,vec2(1.));}
float G(vec2 q){vec2 c=q/8.+1.5,i=floor(c),x=c-i,y=1.-x,a=y*y*y/6.,b=(4.-6.*x*x+3.*x*x*x)/6.,h=x*x*x/6.,g0=a+b,g1=1.-g0,u=i-.5+b/g0,v=i+1.5+h/g1;
return g0.y*(g0.x*S(u)+g1.x*S(vec2(v.x,u.y)))+g1.y*(g0.x*S(vec2(u.x,v.y))+g1.x*S(v));}
`+L;
const mk=F=>{const P=g.createProgram();for(const [k,s] of [[g.VERTEX_SHADER,V],[g.FRAGMENT_SHADER,F]]){const h=g.createShader(k);g.shaderSource(h,s);g.compileShader(h);g.attachShader(P,h)}g.bindAttribLocation(P,0,'a');g.linkProgram(P);return P},
un=P=>{const u={};for(const n of ['r','z','t','d','lt'])u[n]=g.getUniformLocation(P,n);return u};
let tex=null,fb=null;if(g.getExtension('EXT_color_buffer_float')||g.getExtension('EXT_color_buffer_half_float')){tex=g.createTexture();g.bindTexture(g.TEXTURE_2D,tex);for(const [k,v] of [[g.TEXTURE_MIN_FILTER,g.LINEAR],[g.TEXTURE_MAG_FILTER,g.LINEAR],[g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE],[g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE]])g.texParameteri(g.TEXTURE_2D,k,v);
g.texImage2D(g.TEXTURE_2D,0,g.RGBA16F,4,4,0,g.RGBA,g.HALF_FLOAT,null);fb=g.createFramebuffer();g.bindFramebuffer(g.FRAMEBUFFER,fb);g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,tex,0);if(g.checkFramebufferStatus(g.FRAMEBUFFER)!=g.FRAMEBUFFER_COMPLETE)tex=null;g.bindFramebuffer(g.FRAMEBUFFER,null)}
/* מכשיר שלא תומך בזה מקבל את החישוב הישיר, כמו קודם */
const PA=tex&&mk(A),PB=mk(tex?B:N+'float G(vec2 q){return E(q);}\n'+L),par=g.getExtension('KHR_parallel_shader_compile');
const bs=document.querySelectorAll('[data-mv]'),H=document.documentElement;let on=!matchMedia('(prefers-reduced-motion:reduce)').matches,T=40;try{const s=localStorage.getItem('mv');if(s)on=s=='1';T=+sessionStorage.getItem('mvt')||40}catch(e){}
const go=()=>{for(const P of [PA,PB])if(P&&!g.getProgramParameter(P,g.LINK_STATUS))return;
g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),g.STATIC_DRAW);g.enableVertexAttribArray(0);g.vertexAttribPointer(0,2,g.FLOAT,false,0,0);
const ua=PA&&un(PA),ub=un(PB);let last=0,id=0,D=1,fw=4,fh=4,Q=1,slow=0,gap=31;
const pass=(P,u,w,h)=>{g.useProgram(P);g.viewport(0,0,w,h);g.uniform2f(u.r,c.width,c.height);g.uniform2f(u.z,fw,fh);g.uniform1f(u.t,T);g.uniform1f(u.d,D);g.uniform1f(u.lt,H.dataset.theme=='light'?1:0);g.drawArrays(g.TRIANGLES,0,3)},
draw=()=>{if(PA){g.bindFramebuffer(g.FRAMEBUFFER,fb);pass(PA,ua,fw,fh);g.bindFramebuffer(g.FRAMEBUFFER,null)}pass(PB,ub,c.width,c.height)},
size=()=>{const w=c.clientWidth,h=c.clientHeight;if(!w||!h)return;D=Math.min(devicePixelRatio||1,2,Math.sqrt(2600000/(w*h)))*Q;c.width=Math.round(w*D);c.height=Math.round(h*D);fw=Math.ceil(w/8)+5;fh=Math.ceil(h/8)+5;
if(PA)g.texImage2D(g.TEXTURE_2D,0,g.RGBA16F,fw,fh,0,g.RGBA,g.HALF_FLOAT,null);draw()},
/* מכשיר שלא עומד בקצב: קודם פחות פיקסלים, ואחר כך פחות תמונות בשנייה. כך הגלילה והלחיצות נשארות מהירות */
tick=n=>{id=requestAnimationFrame(tick);const k=n-last;if(k<gap)return;slow=k>gap+24?slow+1:Math.max(0,slow-1);if(slow>12){slow=0;if(Q>.6){Q*=.75;size()}else gap=64}T+=Math.min(k,gap*2)/1000;last=n;draw()},
set=()=>{cancelAnimationFrame(id);bs.forEach(b=>b.setAttribute('aria-pressed',!on));if(on){last=performance.now();id=requestAnimationFrame(tick)}};
c.addEventListener('webglcontextlost',()=>{cancelAnimationFrame(id);c.classList.remove('go')});
new ResizeObserver(size).observe(c);size();c.classList.add('go');bs.forEach(b=>{b.hidden=false;b.onclick=()=>{on=!on;try{localStorage.setItem('mv',on?'1':'0')}catch(e){}set()}});
new MutationObserver(draw).observe(H,{attributes:true,attributeFilter:['data-theme']});addEventListener('pagehide',()=>{try{sessionStorage.setItem('mvt',T%3000)}catch(e){}});set()},
/* ההכנה של כרטיס המסך רצה ברקע ולא תוקעת את הדף */
wait=()=>{par&&![PA,PB].every(P=>!P||g.getProgramParameter(P,par.COMPLETION_STATUS_KHR))?requestAnimationFrame(wait):go()};wait()})()