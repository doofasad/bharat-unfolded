import status from '../public/status.json';
import View from './view';
const STEPS=['proposed','written','reviewed','voiced','built','posted'];
function stamp(s){if(!s)return '—'; if(s.length===10)return new Intl.DateTimeFormat('en-IN',{day:'numeric',month:'short',timeZone:'Asia/Kolkata'}).format(new Date(`${s}T00:00:00+05:30`));return new Intl.DateTimeFormat('en-GB',{hour:'2-digit',minute:'2-digit',hour12:false,timeZone:'Asia/Kolkata'}).format(new Date(s));}
function Icon({kind}){return kind==='done' ? <svg viewBox="0 0 20 20" aria-hidden="true"><path d="m5 10 3 3 7-7"/></svg>:kind==='blocked'?'!':kind==='current'?<i/>:null}
function Episode({row}){
  const times=row.stages||{};
  const last=STEPS.reduce((n,key,i)=>times[key]?i:n,-1);
  const stop=STEPS.indexOf(row.blocked_stage);
  const cursor=row.status==='posted'?6:row.status==='blocked'&&stop>=0?stop:Math.min(last+1,5);
  const stateLabel=row.status==='blocked'?'Blocked':row.status==='posted'?'Posted':row.status==='built'?'Built':'In progress';
  return <article className={`episode ${row.status}`}>
    <div className="heading"><div><p className="slug">{row.slug}</p><h2>{row.title||row.slug}</h2></div><span className="pill">{stateLabel}</span></div>
    <ol className="track" aria-label="Episode production stages">
      {STEPS.map((step,i)=>{
        const kind=times[step]?'done':i===cursor?(row.status==='blocked'?'blocked':'current'):i<cursor?'unknown':'future';
        const detail=times[step]|| (kind==='unknown'?'Earlier stage time was not recorded':kind);
        return <li className={kind} key={step} aria-current={i===cursor?'step':undefined}><span className="node" title={detail}><Icon kind={kind}/>{kind==='unknown'?'?':null}</span><span className="step">{step}</span><span className="time">{stamp(times[step])}</span></li>
      })}
    </ol>
    {row.status==='blocked'?<p className="reason" style={{'--stop':cursor}}>{row.reason}</p>:null}
  </article>
}
export default function Page(){return <main><header><p className="eyebrow"><span/> FUNDA MENTALITY</p><h1>Bharat Unfolded</h1><p>Production timeline <span aria-hidden="true">·</span> All times IST</p></header>
  <View states={status.episodes.map(row=>row.status)}>{status.episodes.map(row=><Episode key={row.slug} row={row}/>)}</View><footer>Unknown historical stage times are marked ?.</footer></main>}
