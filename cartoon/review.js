const {execFileSync}=require('child_process'),{createCanvas,loadImage}=require('@napi-rs/canvas'),fs=require("fs");
(async()=>{
let shots=process.argv.slice(2),w=270,h=480,c=createCanvas(w*4,h*Math.ceil(shots.length/4)),g=c.getContext("2d")
for(let [i,k] of shots.entries()){
 let [s,f]=k.split(":")
 execFileSync(process.execPath,["film.js",s,f,".5","../temp/still.png"])
 let a=await loadImage("../temp/still.png");g.drawImage(a,i%4*w,Math.floor(i/4)*h)
}
fs.writeFileSync("../temp/review.png",c.toBuffer("image/png"))
})()
