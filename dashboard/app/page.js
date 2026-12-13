import status from '../public/status.json';
import View from './view';
import Stepper from './Stepper';
import ThemeToggle from './theme-toggle';
function Episode({row}) {
  return <article className="episode"><Stepper episode={row} /></article>;
}
export default function Page(){return <main><header><div className="page-tools"><p className="eyebrow"><span/> FUNDA MENTALITY</p><ThemeToggle /></div><h1>Bharat Unfolded</h1><p className="balance">{[['proposed','proposed'],['built','built'],['posted','posted'],['blocked','blocked']].map(([state,label],i)=><span key={state}>{i>0?' · ':''}{status.episodes.filter(row=>row.status===state).length} {label}</span>)}</p><p>All times IST</p></header>
  <View states={status.episodes.map(row=>row.status)}>{status.episodes.map(row=><Episode key={row.slug} row={row}/>)}</View><footer>A dash means the completion time was not recorded.</footer></main>}
