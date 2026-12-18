export const states=Object.freeze(['Idle','Locomotion','Sprint','Jump','Fall','Land','Crouch','Prone','Aim','Fire','Reload','Heal','Interact','Deploy','Throw','Emote','Damage','Knockdown','Revive','Death','Vehicle','Swimming','Parachute']);
export const actionRules={Aim:{priority:1,fade:.11,layer:'upper'},Fire:{priority:2,fade:.10,layer:'upper'},Reload:{priority:3,fade:.19,layer:'upper'},Heal:{priority:4,fade:.19,layer:'upper'},Interact:{priority:4,fade:.16},Deploy:{priority:4,fade:.16},Throw:{priority:4,fade:.14},Emote:{priority:5,fade:.22},Damage:{priority:7,fade:.09},Knockdown:{priority:8,fade:.13},Revive:{priority:8,fade:.18},Death:{priority:10,fade:.13}};
export class ActionState {
  constructor(){this.active=null;this.epoch=0;this.mode='Idle'}
  setMovement({speed=0,sprint,crouch,prone,grounded=true,vertical=0,vehicle,swim,parachute}){
    this.mode=vehicle?'Vehicle':parachute?'Parachute':swim?'Swimming':!grounded?(vertical>0?'Jump':'Fall'):prone?'Prone':crouch?'Crouch':speed>.12?sprint?'Sprint':'Locomotion':'Idle';return this.mode;
  }
  trigger(state,id,started){
    const rule=actionRules[state];if(!rule||this.active?.state==='Death'||(this.active&&rule.priority<actionRules[this.active.state].priority))return null;
    if(state==='Emote'&&!['Idle','Crouch'].includes(this.mode))return null;
    return this.active={state,id,started,epoch:++this.epoch,...rule};
  }
  cancel(force=false){if(!this.active||(!force&&['Death','Knockdown'].includes(this.active.state)))return null;const a=this.active;this.active=null;this.epoch++;return a;}
}
export const directions=[0,4,2,6,1,7,3,5];
export function blendDirection(x,z){
  const f=((Math.atan2(x,z)/(Math.PI/4))%8+8)%8,i=Math.floor(f),k=f-i;
  return [[directions[i],1-k],[directions[(i+1)%8],k]];
}
export function crossedMarkers(events,from,to,duration,loop){
  if(to<from||duration<=0||!events.length)return [];
  const out=[];const laps=loop?Math.min(8,Math.floor(to/duration)):0;
  const end=loop?to%duration:Math.min(to,duration);
  if(laps){for(const e of events)if(e.time>from)out.push(e);for(let i=1;i<laps;i++)out.push(...events);for(const e of events)if(e.time<=end)out.push(e);}
  else for(const e of events)if(e.time>from&&e.time<=end)out.push(e);
  return out;
}
