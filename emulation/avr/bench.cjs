// ATmega328P pair. Only the SPI operations used by these RF24 sketches are modelled.
const A = require('avr8js');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const hz = 16000000;
const [tx, rx, scenario='normal', count='12'] = process.argv.slice(2);
const total = Number(count);
const fault = scenario === 'faults';

function flash(path) {
  const words = new Uint16Array(16384);
  const bytes = new Uint8Array(words.buffer);
  for (const raw of fs.readFileSync(path,'ascii').trim().split(/\r?\n/)) {
    const line = Buffer.from(raw.slice(1),'hex');
    assert.equal(line.reduce((a,b)=>a+b,0) & 255,0);
    if(line[3] === 0) bytes.set(line.subarray(4,4+line[0]),line.readUInt16BE(1));
    else if(line[3] === 1) break;
    else throw Error('Expected standard Uno HEX (no extended address records)');
  }
  return new A.CPU(words);
}

class Radio {
  constructor(cpu, port) {
    this.reg = Array.from({length:32},()=>Buffer.alloc(5));
    this.reg[3][0]=3;
    this.fifo=[];
    this.ce=false;
    this.cmd=null;
    const spi=new A.AVRSPI(cpu,A.spiConfig,hz);
    spi.onTransfer=b=>this.exchange(b);
    port.addListener((v,old)=>{
      this.ce=!!(v&2); // PB1 = CE, PB2 = CSN
      if ((v&4) && !(old&4)) {
        if(this.cmd===0x61) this.fifo.shift();
        this.cmd=null;
      }
      if(this.ce && !(old&2) && this.payload) this.send();
    });
  }
  exchange(b) {
    const status = this.reg[7][0] | (this.fifo.length?2:14);
    if(this.cmd===null) {
      this.cmd=b;
      this.index=0;
      if(b===0xe1) this.payload=null;
      if(b===0xe2) this.fifo=[];
      if(b===0xa0) this.payload=[];
      return status;
    }
    const cmd=this.cmd, i=this.index++;
    if(cmd===0xa0) this.payload.push(b);
    if(cmd===0x61) return this.fifo[0]?.[i] ?? 0;
    if(cmd<32) {
      if(cmd===7) return status;
      if(cmd===23) return 16 | (this.fifo.length?0:1);
      return this.reg[cmd][i] ?? 0;
    }
    if(cmd>=32 && cmd<64) {
      if(cmd===39) this.reg[7][0] &= ~(b&112);
      else this.reg[cmd&31][i]=b;
    }
    return status;
  }
  send() {
    const p=Buffer.from(this.payload), dst=this.peer;
    this.payload=null;
    assert.equal(p.length,12);
    assert.equal(p.readUInt16LE(),0x5301);
    const seq=p.readUInt32LE(2);
    const ready=dst.ce && (dst.reg[0][0]&3)===3 && dst.reg[5][0]===this.reg[5][0]
      && dst.reg[11].equals(this.reg[16]) && dst.reg[18][0]===p.length && dst.fifo.length<3;
    const delivered=ready && !(fault && seq===3);
    if(delivered) {
      dst.fifo.push(p);
      dst.reg[7][0] |= 64;
    }
    // Final outcome after retries, no timing or RF propagation model.
    this.reg[7][0] |= delivered && !(fault && seq===5) ? 32 : 16;
  }
}

function board(path,tag) {
  const cpu=flash(path), b=new A.AVRIOPort(cpu,A.portBConfig), d=new A.AVRIOPort(cpu,A.portDConfig);
  new A.AVRIOPort(cpu,A.portCConfig);
  if (rx==='-') d.setPin(4,!fault); // slide switch in diagram.json
  new A.AVRTimer(cpu,A.timer0Config);
  const uart=new A.AVRUSART(cpu,A.usart0Config,hz);
  const state={cpu,radio:new Radio(cpu,b),lines:0};
  let index=0, rising;
  d.addListener((v,old)=>{
    if((v&64) && !(old&64)) rising=cpu.cycles;
    if(!(v&64) && (old&64) && cpu.cycles-rising>=160) {
      const k=index++;
      const us=(fault && k===7)?0:[1740,3480,5800][k%3];
      if(us) {
        cpu.addClockEvent(()=>d.setPin(7,true),3200);
        cpu.addClockEvent(()=>d.setPin(7,false),3200+16*us);
      }
    }
  });
  uart.onLineTransmit=line=>{
    line=line.trim();
    if(line.startsWith('#')) return console.error(tag,line);
    if(!/^[TR],/.test(line)) return;
    if(Number(line.split(',')[1])>=total) return;
    state.lines++;
    console.log(line);
  };
  return state;
}
function advance({cpu},target) {
  while(cpu.cycles<target) {A.avrInstruction(cpu);cpu.tick();}
}
const ground=rx==='-'?null:board(rx,'ground');
const sat=board(tx,'satellite');
if(ground) {
  sat.radio.peer=ground.radio;
  advance(ground,hz/10); // Power up the receiver first
}
for(let t=0;t<hz*(total*.2+1);t+=8000) {
  advance(sat,t);
  if(ground) advance(ground,t+hz/10);
  if(sat.lines>=(ground?total:total*2-(fault?1:0))) {
    if(ground) advance(ground,t+hz/10+hz/20);
    break;
  }
}
assert.equal(sat.lines,ground?total:2*total-(fault?1:0));
if(ground) assert.equal(ground.lines,total-(fault?1:0));
