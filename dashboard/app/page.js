import status from '../public/status.json';
import View from './view';
import Stepper from './Stepper';
function Episode({row}) {
  const label = row.status==='blocked'?'Blocked':row.status==='posted'?'Posted':row.status==='built'?'Built':'In progress';
  return <article className={`episode ${row.status}`}>
    <div className="heading"><div><p className="slug">{row.slug}</p><h2>{row.title||row.slug}</h2></div><span className="pill">{label}</span></div>
    <Stepper episode={row} />
  </article>;
}
export default function Page(){return <main><header><p className="eyebrow"><span/> FUNDA MENTALITY</p><h1>Bharat Unfolded</h1><p className="balance">{status.episodes.filter(row=>row.status==='blocked').length} blocked <span aria-hidden="true">·</span> {status.episodes.filter(row=>row.status==='posted').length} posted</p><p>All times IST</p></header>
  <View states={status.episodes.map(row=>row.status)}>{status.episodes.map(row=><Episode key={row.slug} row={row}/>)}</View><footer>A dash across a historical gap means stage times were not recorded.</footer></main>}
