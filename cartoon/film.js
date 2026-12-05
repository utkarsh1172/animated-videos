'use strict';
const {createCanvas}=require('@napi-rs/canvas'),fs=require('fs');
const [scene,frame,scale=2]=process.argv.slice(2).map(Number), S=scale;
const canvas=createCanvas(540*S,960*S);let g=canvas.getContext("2d"),t=0;
const {sin,cos,PI,abs,exp,min,max,sqrt}=Math,TAU=PI*2,ink="#3c1d30",deep="#311a29",hair="#251828",cream="#fff3bf",teal="#09495c",gold="#ffbb1d",skin="#e98950",light="#ffb66c",fur="#9c4326",two=[-1,1];
const clamp=x=>max(0,min(1,x)),E=(a,b,u=t)=>{let k=clamp((u-a)/(b-a));return k*k*(3-2*k)},B=(a,b,c,d,u=t)=>E(a,b,u)-E(c,d,u),mix=(a,b,x)=>a+(b-a)*x,lerp=(p,q,x)=>p.map((v,i)=>mix(v,q[i],x)),pulse=(a,w)=>exp(-(((t-a)/w)**2)),pop=(a)=>{let x=max(0,t-a);return 1-exp(-9*x)*cos(x*16)};
function push(x=0,y=0,r=0,s=1,h=s){g.save();g.translate(x,y);g.rotate(r);g.scale(s,h)}
function end(){g.restore()}
function init(){g.setTransform(S,0,0,S,0,0);g.lineCap="round";g.lineJoin="round";g.globalAlpha=1}
function grad(y,Y,...c){let a=g.createLinearGradient(0,y,0,Y);c.forEach((v,i)=>a.addColorStop(i/(c.length-1),v));return a}
function rad(x,y,r,...c){let a=g.createRadialGradient(x,y,0,x,y,r);c.forEach((v,i)=>a.addColorStop(i/(c.length-1),v));return a}
function paint(c,w=0,k=ink){if(c){g.fillStyle=c;g.fill()}if(w){g.lineWidth=w;g.strokeStyle=k;g.stroke()}}
function O(x,y,a,b,c,w=0,k=ink,r=0){if(a<=0||b<=0)return;g.beginPath();g.ellipse(x,y,a,b,r,0,TAU);paint(c,w,k)}
function R(x,y,w,h,c,r=0,b=0,k=ink){g.beginPath();g.roundRect(x,y,w,h,r);paint(c,b,k)}
function P(c,w,k,...pts){g.beginPath();let [x,y,...a]=pts;g.moveTo(x,y);for(let p of a){if(p===1)g.closePath();else if(p.length===2)g.lineTo(...p);else if(p.length===4)g.quadraticCurveTo(...p);else g.bezierCurveTo(...p)}paint(c,w,k)}
function L(k,w,...a){P(null,w,k,...a)}
function T(txt,x,y,size,c,font='Cooper Black',w=0,k=ink,width=510){g.font=size+'px "'+font+'"';g.textAlign="center";g.textBaseline="middle";if(w){g.strokeStyle=k;g.lineWidth=w;g.strokeText(txt,x,y,width)}g.fillStyle=c;g.fillText(txt,x,y,width)}
function star(x,y,r,c="#fff8ab",a=0){push(x,y,a,r);P(c,0,0,0,-1,[.18,-.14, .72,0],[.16,.16,0,1],[-.16,.16,-.72,0],[-.18,-.16,0,-1]);end()}
function rays(x,y,n=10,r=60,a=0){for(let i=0;i<n;i++){let z=i*TAU/n+a;push(x,y,z);L(ink,10,r,0,[r+21,0]);L("#ffef59",6,r,0,[r+21,0]);end()}}
function shadow(x,y,r){O(x,y,r,.17*r,"#64243636");O(x,y,r*.67,.1*r,"#61243940")}
function sam(x,y,s=1,r=0,bite=0){
 push(x,y,r,s);let c=grad(-37,20,"#fff279","#ffb220","#ee6714");
 let top=bite?[[ -14,-16],[-8,-8,0,-15],[12,-12,12,-22]]:[[-9,-42,0,-42,8,-30]];
 P(c,3,ink,-36,13,[-35,4,-22,-6,-17,-16],...top,[24,-9,38,4,37,14],[32,23,-26,25,-36,13],1);
 P("#b14114",0,0,7,-20,[20,0,25,16],[9,20,-30,14],[23,12,7,-20]);
 L("#ffdb4c",4,-32,12,[0,22,33,12]);for(let i=-3;i<=3;i++)L("#d56712",1.8,i*9,15-abs(i),[i*9+3,19-abs(i)]);
 for(let [x,y] of [[-15,-5],[-19,6],[1,-7],[9,5],[21,3],[-7,1]]){O(x,y,2,1.6,"#ce5816");O(x-1,y-1,1,1,"#ffeb71")}
 if(bite){O(-3,-14,7,3,'#f8c551');O(4,-16,4,4,'#679e40')}
 end()
}
function plate(x,y,s=1){push(x,y,0,s);shadow(0,10,87);O(0,4,83,16,"#378eaa",3);O(0,0,86,15,"#fff9dc",3);O(0,0,69,10,"#ade0dd",2,"#4695a5");end()}
function glass(x,y,s=1){push(x,y,0,s);P("#b6eee8",3,ink,-18,-45,[18,-45],[12,0],[-12,0],1);P("#b84a20",0,0,-15,-36,[15,-36],[11,-3],[-11,-3]);O(0,-36,15,4,"#ffd185");L("#fff9de",3,-12,-40,[-8,-9]);end()}
function kettle(x,y,s=1,r=0){
 push(x,y,r,s);L(ink,10,-24,-16,[-83,-52,-75,31,-33,22]);L("#ca7334",4,-24,-16,[-83,-52,-75,31,-33,22]);
 let c=grad(-29,48,"#d4fcff","#73b7c4","#1c566d","#9ee2da");
 P(c,4,ink,23,2,[58,9,55,-27,74,-27],[76,-20],[62,-7,67,24,28,26],1);
 O(0,9,43,38,c,4);R(-32,36,64,9,"#275376",4,3);O(0,-23,32,8,"#9cdfdf",3);O(0,-32,9,6,ink);O(-21,-6,11,6,'#ffffffad',0,0,-.64);L(cream,2,-37,16,[0,27,37,16]);end()
}
function steam(x,y,a=1){push(x,y);for(let i=0;i<5;i++){let p=(t*.83+i*.2)%1;g.globalAlpha=(1-p)*.66*a;let X=11*sin(p*7+i),Y=-105*p;L("#fff",3+10*p,X,Y,[X-15,Y-13,X+19,Y-22,X,Y-34])}end()}
function sparkfood(x,y){for(let i=0;i<4;i++){let a=i*1.25+.1*t;star(x+69*cos(a+.1),y-54*sin(a),7+6*sin(i*4+t*8),"#fff66a",.3)}}
function palm(x,y,s){push(x,y,0,s);L("#895651",15,0,0,[22,-145,-8,-242]);for(let i=0;i<9;i++){push(-8,-242,TAU*i/9);P(i%2?"#187b66":"#2c9c68",0,0,0,0,[37,-60,104,-49,134,6],[96,-14],[95,-25],[86,-16],[54,-23],[51,-32],[44,-23],[0,0]);end()}end()}
function buildings(){
 R(-1,-1,543,963,grad(0,702,"#42cddf","#8be7e6","#fff2b8","#ffcc8a"));O(362,154,134,134,rad(362,154,134,"#fffedb","#fff5ad00"));O(362,154,58,58,"#fffbd3");
 for(let i=0;i<6;i++){let x=i*123-40,y=110+125*(1+sin(i*3.1))/2;for(let j=0;j<5;j++)O(x+j*17,y-10*sin(j*.8),30,11+10*sin(j*.8),"#fffade")}
 for(let i=0;i<24;i++){let x=i*25,y=321+sin(i*3)*41;R(x,y,29,337,'#85b9b6');for(let j=0;j<8;j++)R(x+6,y+8+22*j,6,11,'#add4bd')}
 // distant arch and turrets
 push(277,509,0,.82);R(-100,-145,200,158,"#d49965");for(let a of two){R(a*82-21,-184,42,193,"#cb895d");O(a*82,-179,20,18,"#c7895d");L("#a57152",3,a*82,-184,[a*82,-214]);for(let i=0;i<3;i++)R(a*82-15+i*11,-174,7,18,'#785c54',3)}
 O(0,-144,45,38,"#dd9d60");R(-61,-153,122,18,"#fece86");R(-43,-114,86,173,"#638a8a",42);L("#ffdf9b",5,-48,-25,[-48,-72],[-48,-135,48,-135,48,-72],[48,-25]);end()
 for(let a of two){
 push(a<0?0:540,0,0,-a,1);
 for(let i=2;i>=0;i--){
 let x=i*52-52,y=135+i*90+(a==1?33:0),w=127-i*12;
 R(x,y,w,569-y,["#fa8262","#f9c05e","#7cc4b5"][i]);R(x+w-20,y,20,569-y,"#65365939");R(x-4,y,w+8,10,"#fff1b9");R(x-4,y+10,w+8,7,"#9a5552");
 for(let k=0;k<4;k++){let yy=y+33+k*86;
 for(let j=0;j<2;j++){let xx=x+13+j*39;R(xx,yy,29,48,"#fff3c9",9);R(xx+3,yy+3,23,44,"#365570",8);R(xx+3,yy+23,23,22,"#498996");L('#ffd78c',2,xx+14,yy+3,[xx+14,yy+45]);}
 R(x,yy+49,w,9,"#f7d899");R(x,yy+58,w,9,"#843e503f");for(let j=0;j<9;j++)L(teal,2,x+6+10*j,yy+30,[x+6+10*j,yy+49]);R(x,yy+28,w,3,teal);
 if((i+k)%2){R(x+16,yy+22,22,25,"#e63557");R(x+41,yy+22,17,19,"#08b397")}
 }
 }
 palm(70,570,.94);end()
 }
 R(-2,533,545,435,grad(533,932,"#eca374","#ffda97","#ffbc77"));for(let i=0;i<30;i++)O(270+sin(i*32)*260,554+i*14,10+i%7*5,2.5,"#d97b593e");
 for(let i=0;i<2;i++)L("#423144",2,-2,60+i*42,[233,196+i*70,550,36+i*92]);
 for(let i=0;i<15;i++){let x=38*i,p=x/540,y=60+272*p-296*p*p;P(["#ef4560","#ffac1f","#00a599"][i%3],0,0,x,y,[x+30,y+12-26*p],[x+19,y+38],1)}
}
function traffic(x,y,s){
 push(x,y,0,s);shadow(0,2,94);for(let a of two){O(a*48,-10,16,16,ink);O(a*48,-10,7,7,'#a4b1b2')}
 R(-77,-55,152,41,"#294251",12,3);P("#ffc42e",3,ink,-70,-44,[-68,-106,-60,-115,-34,-115],[31,-115],[50,-113,68,-48],1);R(-58,-95,62,49,teal,7);P("#64bec6",2,teal,9,-96,[35,-96],[54,-55],[9,-55],1);R(-70,-48,145,9,gold,3);O(64,-28,7,7,"#fffbd8");end()
}
function moving(){
 for(let i=0;i<5;i++){let x=((t*37+130*i)%700)-70,y=54+i*33;L("#285061",2,x-8,y+sin(t*10+i)*5,[x-1,y-2,x,y+4],[x+1,y-2,x+8,y+sin(t*10+i)*5])}
 traffic((t*135+scene*211)%800-135,556,.64)
}
function awning(){
 R(-2,0,546,130,teal);for(let i=-1;i<11;i++){let c=i%2?"#f93a3b":"#fff1c2";R(i*54,87,55,66,c,0);O(i*54+27,151,27,23,c,0);L("#54222e35",3,i*54,151,[i*54+27,194,i*54+54,151])}
 R(-1,1,543,110,"#07435a",1,6,ink);R(8,10,524,90,"#11677a",15,3,"#ffcc69");
 for(let i=0;i<7;i++){let x=19+84*i;L("#ed8b1c",6,x,166,[x+42,230,x+84,166]);for(let j=0;j<10;j++)O(x+8*j,169+31*sin(j*.3),6,6,j%2?gold:"#ff7a0e")}
 T("BOMBAY CHAI",270,57,52,cream,'Cooper Black',6,teal,418);for(let a of two)star(270+a*238,54,19,gold)
}
function pole(x){R(x-16,113,32,614,"#39283a",6,4);R(x-12,115,20,617,"#107b7d",4);R(x-9,118,5,610,'#70d3b9');for(let k=0;k<4;k++)R(x-16,220+121*k,32,11,gold,4,2)}
function counter(y){
 R(-5,y,550,967-y,grad(y,y+300,'#075168','#0e8791','#0c5267'));R(-12,y-40,564,78,"#61302d",8,4);R(-10,y-42,560,59,grad(y-42,y+19,"#dd793b","#ffbd61"),7,3);R(-5,y+11,550,8,'#ffe593');R(17,y+62,506,177,"#096774",20,4,"#ffb83f");R(25,y+70,490,162,null,15,2,'#7ccead');
 for(let a of two)for(let i=0;i<3;i++)star(270+a*(172+i*26),y+147,14-i*2,gold);
 T("कटिंग चाय",270,y+141,53,cream,"Nirmala UI",4,teal,300);T("M U M B A I",270,y+196,17,"#ffdb70","Arial Rounded MT Bold");
}
function crate(x,y,s=1){
 push(x,y,0,s);R(-66,-145,132,150,"#793c29",5,3);for(let i=0;i<5;i++){let Y=-145+i*30;R(-68,Y,136,26,grad(Y,Y+27,"#eea350","#bd6234"),3,2,"#793c29");for(let a of two)O(a*59,Y+12,3,3,ink)}
 L("#753529",21,-52,-13,[50,-134]);L("#f2a259",16,-52,-13,[50,-134]);end()
}
function banner(){
 push(270,113,-.035);R(-243,-91,486,191,"#4b1b2d",31);R(-243,-100,486,188,grad(-100,85,'#ff6437','#ce1837'),28,5,ink);R(-234,-92,468,172,null,23,3,"#ffca50");
 T("THE",0,-70,23,cream,"Arial Rounded MT Bold");T("SAMOSA THIEF",0,-10,65,"#65132d","Cooper Black",10,ink,436);T("SAMOSA THIEF",0,-16,65,grad(-42,10,"#fff7be","#ffbf23"),"Cooper Black",5,ink,436);
 T("CHAIWALA  vs  MONKEY",0,48,26,"#fffbea","Arial Rounded MT Bold",3,ink);for(let a of two)star(a*84,-69,12+sin(7*t)*3,cream)
 end()
}


function blink(u){return 1-.99*max(B(.42,.48,.52,.61,u%3),B(2.13,2.19,2.22,2.31,u%3))}
function eye(x,y,r,b,dx,dy,closed=false){
 push(x,y,0,r);
 if(b<.16||closed){L(deep,.19,-.82,.05,[0,closed?-.93:.38,.82,.05])}
 else{
 O(0,0,.86,b,grad(-.9,.8,"#ffe4c6","#fffcf6","#fff"),.094);
 let X=dx*.285,Y=dy*.30*b;
 O(X,Y,.54,.718*b,"#663021",.07);O(X,Y-.06*b,.455,.59*b,"#201426");
 O(X-.15,Y-.29*b,.172,.18*b,"white");O(X+.2,Y+.1*b,.069,.076*b,"#ffe798")
 }
 end()
}
function mouth(x,y,w,h,tongue=0,shock=0){
 push(x,y);
 if(shock){O(0,0,w*.73,h,grad(-h,h,"#3a1225","#811932"),3);O(0,h*.53,w*.48,h*.27,"#f56569")}
 else if(h<3){L(deep,2.8,-w,0,[2,12,w,-1])}
 else{
 P("#56162b",2.5,ink,-w,0,[0,h*.19,w,-1],[w*.68,h*1.33,-w*.67,h*1.33,-w,0]);
 P("#ff7472",0,0,-w*.51,h*.73,[-2,h*.39,w*.48,h*.78],[0,h*1.18,-w*.51,h*.73]);
 P("#fffbee",0,0,-w+2,1,[0,h*.22,w-2,.2],[w*.73,h*.28,-w*.71,h*.41,-w+2,1])
 }
 if(tongue>0){push(1,3,.13*sin(t*22),tongue);P("#ff6076",2,"#9f253e",-10,0,[4,-4,12,0],[15,30,-9,31,-10,0]);L("#b2244a",1.8,2,0,[2,10]);end()}end()
}
function hand(x,y,r,c,point=0,grab=false){
 push(x,y,0,r);O(0,0,1,.98,c,.14);
 if(point){L(ink,.77,point*.33,0,[point*2.1,-.51]);L(c,.51,point*.33,0,[point*2.1,-.51])}
 if(!grab)for(let i=-1;i<2;i++){L("#6c292460",.071,i*.42-.18,.34,[i*.42+.11,.51])}
 O(-.59,-.38,.4,.33,c,.08,"#873b2a",-.7);end()
}
function limb(a,m,b,w,c,hi){
 let line=[...a,[...m],[...b]];
 L(ink,w+4,...line);L(c,w,...line);
 if(hi){push(-w*.14,-w*.16);L(hi,w*.46,...line);end()}
}
function seller(x,y,s,o={}){
 let u=o.u??t,run=o.run||0,f=o.f??1,step=sin(u*16),sit=o.sit||0,shock=o.shock||0,dance=o.dance||0,back=o.back,blinked=blink(u+.9);
 let bob=run*abs(cos(u*16))*16+dance*sin(u*9)*8+sin(5*u)*2;
 let fall=o.fall||0;
 push(x,y-bob,fall+run*f*.14+(o.lean||0),s*(o.sx||1),s*(o.sy||1));
 for(let a of two){
 let walk=a*step,footX=a*37+walk*run*66+sit*a*45+dance*10*sin(8*u),footY=161+bob-run*max(0,a*cos(u*16))*48-64*sit;
 limb([a*38,66],[a*40+run*(f*28+walk*42)+sit*a*46,111-abs(step)*run*32-55*sit],[footX,footY],37,"#363459","#555071");
 push(footX,footY,-walk*run*.7-sit*a*.4);
 O(3,8,30,14,"#7a3527",3);O(4,2,27,12,skin,2);R(-15,-9,24,20,"#873d26",6,2);L("#d68045",3,-10,-6,[-10,6]);end()
 }
 O(0,17,94,96,rad(-27,-29,157,"#fff373","#ffc314","#ec7110"),4);
 O(0,-58,36,27,skin,3);
 for(let a of two){
 L(ink,17,a*28,-63,[a*50,-18]);L('#df2929',12,a*28,-63,[a*50,-18]);
 O(a*75,-44,31,34,grad(-68,-17,"#ffe662","#f39800"),3)
 }
 if(!back){
 P(rad(-29,10,124,"#ff5640","#e4272e","#981d38"),3,ink,-49,-36,[0,-25,49,-36],[61,22,103,43,74,86],[36,120,-50,114,-79,80],[-85,44,-54,20,-49,-36]);
 for(let a of two)O(a*42,-24,5,5,"#ffda68",1.5);
 R(-41,39,82,43,'#c02039',12,2,"#902134");L("#ffd683",3,-39,43,[39,43]);R(-19,53,30,17,cream,5);O(13,59,7,5,null,3,cream);L(cream,2,-5,49,[-11,43,-1,41,-4,36]);
 }else{R(-94,21,188,14,"#c7272a",5,2);for(let a of two)O(a*17,30,18,10,"#dc3332",2,ink,-a*.55)}
 let dx=(o.look??0),down=o.down||0;
 push(dx*6,-146+3*sin(u*7)+shock*-8,(o.tilt||0)+.035*sin(u*6)+.1*dance*sin(u*9));
 for(let a of two){O(a*79,4,19,24,skin,3);O(a*80,5,10,13,'#c15a3c')}
 O(0,-15,87,82,grad(-94,60,"#67323c","#201723"),4);
 O(0,3,83,81,rad(-23,-25,124,"#ffd18c","#f79957","#ce5538"),3);
 if(back){O(0,-12,83,73,hair,4);L("#532636",10,-52,-52,[0,-88,53,-50])}
 else{
 for(let a of two){
 O(a*70,-29,13,32,hair,0,0,-a*.19);
 O(a*54,22,22,13,rad(a*54,22,22,"#ec614fbd","#ff8a4b00"))
 }
 P(hair,2,ink,-73,-34,[-100,-90,-54,-90,-37,-85],[-41,-121,15,-110,25,-92],[86,-114,100,-43,62,-42],[28,-44,30,-69,22,-64],[-12,-34,-43,-56,-73,-34]);
 P("#784049",0,0,-55,-72,[-23,-105,8,-91,21,-75],[-12,-90,-17,-59,-55,-72]);
 push(dx*10,down*3);
 for(let a of two){
 let X=a*26,Y=-10;
 eye(X,Y,21+shock*5,blinked,dx,down, o.closed);
 push(X,Y-30-shock*6, (o.angry?-.39:.12)*a);
 L(hair,8,-15,2,[1,-8,14,1]);end()
 }
 mouth(0,shock?49:35,shock?30:28,o.open??(shock?23:16),0,shock>.3);
 for(let a of two){
 push(a,22+shock*sin(u*45)*4,a*(.05+sin(u*14)*.06),a,1);
 P(grad(-7,27,'#4d2730',hair),2,hair,-3,6,[14,-20,31,4,46,3],[55,4,60,-5,63,-9],[65,14,50,23,29,21],[11,20,-3,7,-3,6]);
 L("#6b3e42",2,11,1,[22,-2,39,7])
 end()
 }
 O(0,15,22,15,grad(0,29,"#ffc47d","#e7693f"),2.5,"#743031");O(-7,9,7,3,"#ffdfa0");
 if(o.lick){L('#a02342',16,17,50,[39,51,42,48-o.lick*24]);L('#fa6b76',12,17,50,[39,51,42,48-o.lick*24])}
 end()
 }end()
 for(let a of two){
 let p=(a<0?o.l:o.r)||[a*106-a*run*step*61,-4+sin(7*u)*5-run*32];
 let q=[a*74,-40], elbow=[(p[0]+q[0])*.5+26*a,(q[1]+p[1])/2+39-run*7];
 if(o.elbow)elbow=o.elbow(a,p,elbow);
 limb(q,elbow,p,29,'#de7746',light);
 L(ink,43,...q,[q[0]*.7+elbow[0]*.3,q[1]*.7+elbow[1]*.3]);L("#ffbf16",38,...q,[q[0]*.7+elbow[0]*.3,q[1]*.7+elbow[1]*.3]);
 hand(...p,20,light,o.point===a?a:0);
 }
 end()
}
function monkey(x,y,s,o={}){
 let u=o.u??t,run=o.run||0,f=o.f??1,phase=u*(o.speed||19),step=sin(phase),laugh=o.laugh||0,jump=o.jump||0,look=o.look??.3;
 let bob=run*abs(cos(phase))*8+sin(u*7)*2+laugh*abs(sin(u*17))*9;
 push(x,y-bob,(o.lean||0)+run*.17*f,s*(o.sx||1),s*(o.sy||1));
 let q=sin(u*6)*14;
 push(0,0,0,-f,1);
 let tail=[15,17,[95,72+q,103,-68+q,70+q*.4,-42],[50,-32-q*.6,77,-16+q*.3,80+q*.5,-30]];
 L(ink,14,...tail);L("#b85c2e",10,...tail);O(80+q*.5,-30,5,5,"#ffc17a");end();
 for(let a of two){
 let d=step*a,tx=a*14+run*31*d+jump*a*22,ty=55+bob-24*max(0,a*cos(phase))*run-jump*22;
 if(o.sit){tx=a*27;ty=30}
 limb([a*11,15],[a*21+run*(f*14+d*17),o.sit?7:33-14*jump],[tx,ty],12,fur,"#d07b3a");
 O(tx+f*3,ty,13,7,"#ffbe78",2.4,ink,-.22*run*d);for(let i=0;i<2;i++)L("#b85731",1.4,tx+f*(7-i*4),ty,[tx+f*(6-i*4),ty+4])
 }
 O(0,0,29,38,grad(-34,34,"#c36c2d","#84311e"),3);
 O(0,5,19,25,grad(-18,25,"#fff2bf","#fbba72"));
 push(look*4,-64+sin(u*7)*2,(o.tilt||0)+.055*sin(u*6)+.1*laugh*sin(u*15));
 for(let a of two){O(a*45,-1,17,18,"#ac522b",3);O(a*46,0,11,11,"#f58f67",2,"#783227")}
 O(0,-4,49,47,rad(-11,-29,67,"#e19042","#a54422","#762422"),3);
 P("#b55325",2,ink,-21,-47,[-12,-56,-17,-61],[-3,-60,4,-52],[18,-62,17,-61],[16,-52,11,-46]);
 push(look*6,o.down?o.down*3:0);
 P(grad(-40,39,"#fff1be","#ffd99a","#f5a665"),1.9,'#73261e',0,-29,[-27,-56,-54,-16,-35,7],[-58,32,-5,53,22,37],[43,29,47,17,35,6],[56,-27,23,-55,0,-29]);
 for(let a of two){
 eye(a*17,-5,15,blink(u+.17),look,o.down||0,laugh>.7||o.closed);
 L(ink,3.6,a*10,-24+(o.sly?4:0),[a*18,-33,a*25,-26]);O(a*29,14,7,4,"#f88c67")
 }
 O(0,10,6,3.8,hair);O(-1,8.9,2,1,"#ae6460");
 mouth(0,17,15,o.open??(laugh?12+7*sin(u*19):9+5*sin(u*5)),o.tongue||0);
 end();end()
 for(let a of two){
 let p=(a<0?o.l:o.r)||[a*37-a*run*step*26,10+sin(u*6)*6-24*run];
 limb([a*20,-17],[a*36+(p[0]-a*36)*.5,8+p[1]*.45],p,11,fur,"#d47936");
 hand(...p,9,"#ffc183",o.point===a?a:0)
 }
 if(o.food){
 let [X,Y,A]=o.food;
 sam(X,Y,o.foodSize||.69,A,o.bite);
 for(let a of two){let p=a<0?o.l:o.r;if(p&&abs(p[0]-X)<33)hand(...p,8,"#ffc183")}
 }
 end()
}
function held(X=-28,Y=-7,r=-.24){return {food:[X,Y,r],l:[X-12,Y+4],r:[X+15,Y+6]}}
function droplet(x,y,size=1){push(x,y,0,size);P("#8ce4fc",2,teal,0,-12,[21,15,-17,15,0,-12]);O(-2,1,2,3,"white");end()}
function burst(x,y,a,s){if(s<=0)return;push(x,y,0,s);for(let i=0;i<12;i++){push(0,0,i*TAU/12);P(i%2?"#ffc528":"#fff596",2,ink,0,-44,[9,-21],[-10,-23],1);end()}O(0,0,29,29,"#fff596");T(a,0,0,35,ink);end()}



function stand(y=675,title=false){
 pole(23);pole(517);awning();if(title)banner()
}
function jars(x,y){
 for(let i=0;i<2;i++){
 push(x+48*i,y,0,1-i*.15);R(-24,-92,48,93,"#e4fffcb4",11,3);
 for(let j=0;j<7;j++)R(-20,-14-10*j,40,10,i?"#c6632b":"#f2af42",5,1);
 R(-24,-95,48,14,'#ee4352',4,3);L('#ffffffad',6,-13,-65,[-13,-22]);end()
 }}
function s1(){
 stand(700,true);
 let x=259+14*sin(t*4),y=551,tilt=B(.36,1.13,3.45,4.08),a=-.11+tilt*.76,up=E(3.94,4.67);
 let kx=x-186+19*tilt,ky=501-93*tilt+9*sin(t*6);
 let X=kx+54*cos(a),Y=ky+54*sin(a),cx=x+67+14*tilt,cy=621-144*up+6*sin(t*7);
 let local=(X,Y)=>[(X-x)/1.18,(Y-y)/1.18];
 seller(x,y,1.18,{dance:1,look:.43*sin(t*3),down:.7-1.2*up,l:local(kx,ky),r:local(cx+6,cy-15),open:12+10*sin(t*10),closed:B(4.3,4.45,4.72,4.9)>.3});
 counter(707);jars(50,700);plate(262,688);glass(469,689,1.35);
 let px=X+75*cos(a)+24*sin(a),py=Y+75*sin(a)-24*cos(a);
 let flow=B(.8,1,3.43,3.73);
 if(flow>0){
 let z=clamp(flow*1.5);let p=[px,py,[mix(px,cx,.68),py+18,mix(px,cx,z),mix(py,cy-46,z)]];
 L('#78311c',10*flow,...p);L('#ed8a2a',5*flow,...p);
 for(let i=0;i<6;i++){let m=(i/6+t*3)%1;O(cx+(i%2?1:-1)*m*31,cy-43-24*sin(m*PI),3,4,"#bd5b23")}
 }
 kettle(X,Y,1,a);hand(kx,ky,19,light);
 steam(px,py);glass(cx,cy,1.33);hand(cx+19,cy-18,15,light);steam(cx,cy-59,E(1,2.6));
 if(up>.4)star(cx-28,cy-65,15*up,cream,t);
 for(let i=0;i<3;i++){let z=(t*.65+i/3)%1;push(416+36*sin(5*z),424-166*z,.3*sin(t*4+i),sin(PI*z));T("♪",0,0,46,"#ffff91","Segoe UI Symbol",4,ink);end()}
}
function s2(){
 stand();
 let d=E(.28,1.23),rub=B(1.2,1.94,3.9,4.52),lick=B(2.48,2.72,3.2,3.52),peek=E(2.42,3.94);
 let X=196,Y=509+6*sin(t*7),s=1.16,px=mix(76,189,d),py=mix(521,646,d)-49*sin(PI*d);
 let l=lerp([(px-X-23)/s,(py-Y+4)/s],[-59,-5],E(1.27,1.8));l=lerp(l,[-14+9*sin(t*22),-18+10*cos(t*22)],rub)
 let r=lerp([94,37],[13+9*sin(t*22),-14-10*cos(t*22)],rub);
 seller(X,Y,s,{look:.24,down:.8,tilt:sin(t*6)*.07,l,r,lick,closed:lick>.3,open:10+sin(t*8)*6});
 monkey(478-54*peek,841-201*peek,1.12,{look:-1,tilt:-.25*peek,down:.7,sly:true,l:[-44,5],r:[38,6],open:3+13*E(3.85,4.4)});
 counter(673);plate(189,666);sam(px,py,1.17,-.3*(1-d));
 if(t<1.42)hand(px-26,py+6,16,light)
 if(t>1.45)sparkfood(px,py);
 if(peek>.82){for(let a of two)hand(424+44*a,639,12,"#ffbe7a")}
 if(peek>.92){star(367,528,10+5*sin(12*t));star(485,546,8+5*cos(12*t))}
}
function s3(){
 stand();
 let turn=E(0,.76),x=196-50*turn,y=511,s=1.1,serve=E(.6,1.45);
 seller(x,y,s,{sx:1-.41*sin(turn*PI),back:turn>.5,look:-turn,l:[-82,-18-52*serve+8*cos(t*8)],r:[72,-8+20*sin(t*7)]});
 glass(x-98,y+5-52*serve+8*cos(t*8),1.2);steam(x-98,y-48-52*serve);
 counter(678);plate(189,670);
 let entry=E(0,.66),walk=E(.53,2.71),reach=E(2.5,3.11),lift=E(3.11,3.48),escape=E(3.48,4.92);
 let mx=474-208*walk+365*escape,my=621+119*(1-entry)+11*reach-48*sin(PI*entry)-15*sin(PI*escape);
 let run=sin(walk*PI)+sin(escape*PI),X=189+43*lift+365*escape,Y=648-39*lift-15*sin(PI*escape),p=[X-mx,Y-my];
 let l=lerp([-32+15*sin(t*10),-7+14*cos(t*10)],[p[0]+14,p[1]+7],reach);
 let r=lerp([29+10*cos(t*10),1+6*sin(t*10)],[p[0]+34,p[1]+13],reach);
 if(t<3.12)sam(X,Y,1.12);
 monkey(mx,my,1,{f:t<3.51?-1:1,run,speed:t<3.51?10:22,r,l,look:t<3.6?-1:1,sly:true,lean:-reach*.18*(1-lift),tilt:-.17,down:1-lift,food:t>=3.12?[...p,-.14]:null,foodSize:1.09});
 if(t>2.94&&t<3.12)hand(X+19,Y+4,10,"#ffc183");
 if(t>3.1&&t<3.65)rays(X,Y,8,40+18*sin((t-3.1)*6),t);
 crate(500,752,.84);jars(460,628)
}
function s4(){
 stand();
 let turn=E(.04,.56),shock=pop(.86),notice=E(1.45,1.85),out=E(3.78,4.78),entry=E(1.49,2.03);
 let x=193-27*shock,y=525-30*shock+15*pulse(.8,.11);
 let speak=B(1.92,1.99,4.09,4.18);
 let open=9+16*shock+speak*(11*abs(sin(t*21))-13+5*sin(t*31));
 seller(x,y,1.14,{back:turn<.5,sx:1-.45*sin(turn*PI)-.085*pulse(1.03,.13),sy:1+.12*pulse(1.03,.13),shock,open,angry:t>2.27,tilt:.13*notice,down:.88-.66*notice,look:.12+.88*notice,l:[-94,-6-101*shock+8*sin(t*17)],r:[83+62*notice,13-85*shock+15*sin(t*12)],point:1});
 counter(677);plate(194,660);if(shock>.4)burst(315,280,"!",pop(.92)*.79);
 if(t>1.4){let tongue=B(2.54,2.85,3.56,3.72);
 monkey(625-210*entry+275*out,587-28*sin(PI*entry)-44*sin(PI*out),1.28,{...held(-25,1),foodSize:.82,look:-1,tilt:-.11,run:out>0?1:0,sly:true,tongue,open:4+9*tongue,r:[36,-43+14*sin(t*22)]});
 }
 if(speak){
 R(66,742,408,119,"#fff7cf",25,5,ink);P('#fff7cf',0,0,126,747,[109,707],[183,747]);T("अरे ओ बंदर!",270,775,35,ink,"Nirmala UI",1,ink);T("मेरा समोसा!",270,827,40,"#d32a36","Nirmala UI",1,'#b5252b')
 }
}
function basket(x,y){
 push(x,y);shadow(0,2,64);
 for(let i=0;i<12;i++){let X=38*sin(3.94*i),Y=-44-25*abs(sin(i*2));O(X,Y,15,15,i%3?'#f5442a':'#75a83c',2);L('#126249',4,X,Y-10,[X+6,Y-19])}
 P('#c46a2e',3,ink,-63,-45,[64,-45],[49,-3],[-46,-3],1);for(let i=-4;i<5;i++)L('#ffbf57',5,13*i,-42,[10*i,-7]);for(let i=0;i<3;i++)R(-63+5*i,-48+i*15,126-10*i,7,"#f4a940",4,1.5);end()
}
function banana(x,y,a=0){
 push(x,y,a);P("#ffde21",2.5,ink,-36,2,[-14,2,-6,-7,-7,-32],[1,-32],[2,-15,6,-3,35,1],[23,9,7,7],[10,23,-15,22,-9,3],[-20,11,-36,2]);L("#985027",5,-6,-32,[-1,-33]);end()
}
function dust(x,y,r){for(let i=0;i<5;i++)O(x-i*15*r,y-r*13*abs(sin(i+t*9)),(20-i*3)*r,10*r,"#fff5b8a1")}
function s5(){
 let track=min(t,3.4),jump=B(1.03,1.66,1.67,2.24),hop=B(2.21,2.66,2.67,3.13),slip=E(3.32,3.94),land=pop(3.97),rush=E(0,1);
 if(t>3.39){push(260,254,-.13,pop(3.39));T(t<3.96?"WHOOPS!":"PLOP!",0,0,73,t<3.96?cream:gold,"Cooper Black",9,ink);end()}
 else for(let i=0;i<9;i++){let x=565-(i*123+t*446)%707,y=295+i*56;L("#fff2c390",3,x,y,[x+80,y])}
 // Tracking along the market
 for(let i=0;i<4;i++){
 let x=((i*240+280-track*230+960)%960)-205;
 if(x<540){push(x,550);R(0,-85,122,119,"#096774",2,2);R(-5,-90,132,19,"#e57935",3,2);for(let j=0;j<7;j++){R(j*19-5,-154,19,33,j%2?cream:"#fa3b46",6);O(9+j*16,-97,10,9,j%2?"#75bf33":"#ff9024",2)}
 for(let a of [0,119])R(a,-129,5,47,ink);end()}
 }
 let bx=741-232*track;
 basket(bx,685);
 let mx=299+56*rush+300*E(2.65,4.3),my=621-168*jump;
 shadow(mx,696,55-22*jump);dust(mx-37,680,1-jump);
 monkey(mx,my,1.16,{u:t+.5,run:1,jump,tilt:-.12,look:jump?1:-.6,food:[36,-11,-.22],r:[34,2],l:[-38-18*sin(19*t),-9+22*cos(19*t)],sy:1+.14*pulse(1.12,.13)-.17*pulse(2.28,.1)});
 let x=119+60*rush+115*slip,y=635-90*hop-38*sin(PI*slip)+78*land;
 shadow(x,800,98);if(t<3.47)banana(982-232*t,794);
 else banana(180-260*E(3.47,4.2),794-190*sin(E(3.47,4.2)*PI),-10*E(3.47,4.2));
 if(t<3.4)dust(x-86,788,1-hop);
 let wave=B(3.35,3.64,3.93,4.37);
 seller(x,y,.96,{run:1-E(3.32,3.76),look:.85,down:-.6,sit:slip,lean:-.76*wave-.14*land,sy:1-.19*pulse(4.03,.085),shock:E(3.3,3.52)-.55*land,angry:t<3.27,l:[-102-38*wave,-21+54*sin(16*t)-111*wave],r:[109+23*wave,-42+52*cos(t*16)-100*wave],open:20+7*sin(t*18)});
 if(t>3.94){let k=E(3.94,4.66);for(let a of two)dust(x+a*98,786,(1-k)*1.5);for(let i=0;i<4;i++){let z=t*6+i*1.57;star(x+107*cos(z),469+17*sin(z),12+3*sin(z),gold,z)}}
}
function roof(x,y){
 R(x,y,545-x,960-y,grad(y,y+480,"#ad3d48","#e57554","#ffac67"),2,4);
 for(let i=0;i<18;i++)R(x+12+(i%3)*51,y+41+i*24,42,14,"#93333031",3);
 R(x-15,y-4,555-x,31,"#ad3850",4,3);R(x-17,y-16,558-x,23,"#ff9843",6,3);R(x-13,y-12,555-x,5,"#ffdb80");
 R(x+45,y+87,153,245,"#fcd577",46,3);R(x+55,y+99,135,227,teal,41,3);for(let i=0;i<7;i++)R(x+65,y+150+20*i,114,13,"#338689",3);
}
function s6(){
 roof(283,401);
 R(266,411,23,565,"#185969",6,3);R(270,413,7,557,"#80bfbf",4);
 for(let i=0;i<6;i++)R(258,428+i*88,40,12,"#5da3ae",3,2);
 let climb=E(0,1.51),hop=E(1.28,1.96),bite=B(2.46,2.97,3.12,3.56),chew=E(3.04,3.21),breath=sin(t*11);
 let mx=245+152*hop,my=600-239*climb-35*hop-55*sin(PI*hop);
 if(hop>.5)shadow(mx,383,69)
 let foodX=-31+28*bite,foodY=-4-31*bite;
 monkey(mx,my,1.3,{u:t+.87,f:hop>.4?1:-1,sit:hop,run:1-hop,speed:14,look:-.8,down:.8,tilt:-.13+.16*bite,open:9+10*bite+chew*6*sin(24*t),closed:chew>.6&&sin(12*t)>.1,food:[foodX,foodY,-.18],bite:chew,l:[foodX-13,foodY+8],r:lerp([36,-48+20*cos(14*t)],[foodX+15,foodY+10],hop)});
 if(chew){for(let i=0;i<10;i++){let z=((t-3.04)*1.4+.094*i)%1;O(mx-14+cos(i*15)*35*z,my-43+84*z*z,4*(1-z),5*(1-z),gold,1)}}
 let x=149-276*(1-E(0,1.54)),y=653-8*breath;
 shadow(x,846,110);seller(x,y,1.09,{look:1,tilt:.17,down:-1,sy:1+.036*breath,shock:.34,angry:true,open:14+9*breath,l:[-79,43],r:[118+12*sin(16*t),-136+27*cos(16*t)]});
 for(let i=0;i<3;i++)droplet(x-94-19*i,y-202+50*((t*2+i*.3)%1),.88);
 if(chew)for(let i=0;i<3;i++)star(326+i*58,185+12*cos(t*7+i),10,cream,t+i)
}
function s7(){
 // wide view of stall and roof
 push(0,282,0,.43);pole(28);pole(514);awning();counter(654);jars(90,639);plate(325,641);sam(325,617,1.37,-.07);end();
 R(-6,695,238,60,teal,3,3);
 roof(365,397);let point=B(.24,.99,3.76,4.21),shock=pop(1.69),run=E(2.68,3.26),away=E(3.22,4.8);
 monkey(435,325,1.12,{look:-1,down:.9,sit:true,sly:true,tilt:-.16,l:[-30-52*point,-3+44*point+6*sin(12*t)],r:[31,-3],point:-1,food:[35,-9,.28],bite:true,foodSize:.55,open:10+6*sin(19*t),laugh:E(3.58,4.11)});
 if(point>0)sparkfood(140,547);
 if(t>.63&&t<1.7){for(let i=0;i<6;i++)if(t>.67+.067*i)O(316-i*23,399+22*i,5,5,"#fffcb3",2)}
 let x=291+34*pulse(3.17,.18)-495*away,y=716+13*pulse(3.19,.17);
 shadow(x,864,92);seller(x,y,.86,{f:-1,run,look:1-2*shock,down:-.87+.99*shock,lean:-.23*run,shock,open:12+11*shock,tilt:.13-.24*shock,r:[106-50*run*sin(t*16),-107+51*shock+41*run*cos(16*t)],l:[-97-24*run,-9-51*shock-43*run*sin(16*t)]});
 if(shock>.6&&t<3.34)burst(259,430,"!",shock);
 if(run>.5){dust(x+108,845,1.6);for(let i=0;i<4;i++)L("#fff3ca",4,x+113,610+46*i,[x+181+49*sin(i+t*23),610+46*i])}
}
function s8(){
 stand();let reach=E(0,.78),shock=pop(1.11),faint=E(2.26,3.14),laugh=E(2.61,3.25);
 let y=501-20*shock+480*faint,x=622-346*reach-130*faint;
 seller(x,y,1.06,{run:1-reach,f:-1,shock,look:-1+shock,down:.65-.66*shock,open:8+21*shock,fall:-1.56*faint,tilt:.2*sin(13*t)*shock,closed:t>2.3,l:[-125,-35-55*shock],r:[125,-35-55*shock]});
 if(t>1.1&&t<2.28){burst(118,311,"!",shock);burst(409,317,"!",shock*.9)}
 counter(646);R(24,849,492,31,"#884337",9,3);R(23,836,494,24,"#f79f44",7,3);R(29,840,475,5,cream,2);
 for(let i=0;i<3;i++){
 let X=80+187*i,Y=584-10*sin(t*5+i)+32*(i%2),u=t+.66*i;
 shadow(X,653,69);
 let bite=(1+sin(u*6))/2,fx=-12,fy=-9-20*bite;
 monkey(X,Y,1.05,{u,sit:true,look:sin(u*3),tilt:sin(9*u)*.15,laugh,food:[fx,fy,.22],foodSize:.62,bite:t>1.21,l:[fx-12,fy+7],r:[28+16*laugh,-4-laugh*(42+22*sin(u*19))],open:10+sin(u*13)*6})
 }
 for(let i=0;i<2;i++){
 let X=144+247*i,Y=788+sin(8*t+i)*6,u=t+i*.31;
 monkey(X,Y,1.32,{u,f:i?1:-1,look:i?-1:1,laugh,tilt:.16*sin(u*9),...held(0,-15-11*cos(u*7)),bite:t>1.8,sit:true,r:[14+28*laugh,-12-44*laugh+18*sin(14*u)]})
 }
 if(t>3.1){
 let z=pop(3.14); push(270,357,-.07,z);T("HA HA!",0,0,81,gold,"Cooper Black",10,ink);T("HA HA!",0,-4,81,cream,"Cooper Black",5,ink);end()
 for(let i=0;i<48;i++){push((i*193)%540,((t-3.11)*408+i*97)%970,4*t+i);R(-4,-7,8,15,[gold,"#f85362","#fff297","#00adaa"][i%4],2);end()}
 }
}
function draw(s,i){t=i/30;init();buildings();moving();[s1,s2,s3,s4,s5,s6,s7,s8][s-1]()}
async function main(){
 if(frame>=0){draw(scene,frame);fs.writeFileSync(process.argv[5]||"frame.png",canvas.toBuffer("image/png"));return}
 for(let i=0;i<(Number(process.argv[5])||150);i++){
 draw(scene,i);if(!process.stdout.write(canvas.data()))await new Promise(r=>process.stdout.once('drain',r))
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})

