'use client';
import {Children,useState} from 'react';
const MODES=[['all','All episodes'],['outcomes','Posted & blocked']];
export default function View({children,states}){const [mode,setMode]=useState('all');return <><nav className="filters" aria-label="Timeline filter">{MODES.map(([id,label])=><button key={id} type="button" aria-pressed={id===mode} onClick={()=>setMode(id)}>{label}</button>)}</nav><section aria-label="Episodes, newest first">{Children.map(children,(child,i)=>mode==='all'||['posted','blocked'].includes(states[i])?child:null)}</section></>}
