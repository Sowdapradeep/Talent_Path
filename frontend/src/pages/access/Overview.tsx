import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, BookOpen, ShieldCheck, Award, Target, Flame, FileBadge } from "lucide-react";
import { Card, CardBody, Progress } from "@/components/ui/primitives";
import type { PersonProfile } from "@/types/people";
import type { PassportView } from "@/types/profile";

export function Overview({d,data,mine,open,edit}:{
  d:PersonProfile; data:PassportView; mine:boolean; open:(tab:string)=>void; edit:()=>void;
}){
  const r=data.report;
  const intro=data.data.Introduction?.[0];
  const [now]=useState(()=>Date.now()); // fixed for this view, so renders stay pure
  const stage=d.progress?.stage;
  const goal=stage?.goal || d.learning?.goals.find((g)=>g.status==="active")?.label;
  const verified=r?.skills.verified.filter((v)=>v.met)??[];
  const activity=Array.from({length:7},(_,i)=>{
    const day=new Date(now-(6-i)*86400000);
    return {label:day.toLocaleDateString("en-IN",{weekday:"short",timeZone:"UTC"}),count:r?.days[day.toISOString().slice(0,10)]??0};
  });
  const peak=Math.max(1,...activity.map(a=>a.count));
  const events=activity.reduce((total,a)=>total+a.count,0);
  const next=data.missing?.[0];
  const stats=[
    {label:"Verified skills",value:verified.length,icon:Award,color:"bg-teal-50 text-teal-700"},
    {label:"Goal readiness",value:r?.readiness==null?"—":r.readiness+"%",icon:Target,color:"bg-indigo-50 text-indigo-700"},
    {label:"Credentials",value:data.data.Credentials?.length??d.about.certifications?.length??0,icon:FileBadge,color:"bg-sky-50 text-sky-700"},
    {label:"Practice streak",value:(r?.streak??0)+(r?.streak===1?" day":" days"),icon:Flame,color:"bg-orange-50 text-orange-700"}
  ];
  return <>
    {r&&<dl className="grid grid-cols-2 gap-3 xl:grid-cols-4">{stats.map(({label,value,icon:Icon,color})=>
      // a group in a <dl> may hold only <dt> and <dd>, so the icon sits inside the <dt>: above the text on phones, beside it from sm
      <div key={label} className="relative rounded-xl border border-slate-200 bg-surface p-4 pt-[4.25rem] sm:pl-[4.25rem] sm:pt-4">
        <dt className="text-xs font-medium text-slate-500">
          <span className={"absolute left-4 top-4 rounded-xl p-2.5 sm:top-1/2 sm:-translate-y-1/2 "+color} aria-hidden><Icon size={20}/></span>{label}
        </dt>
        <dd className="mt-0.5 text-xl font-semibold tabular-nums">{value}</dd>
      </div>)}</dl>}
    {r&&<div className="grid gap-4 lg:grid-cols-5">
      <Card className="lg:col-span-3"><CardBody className="space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-brand-700"><BookOpen size={18}/>Current goal</div>
        <h3 className="break-words text-xl font-semibold">{goal||"No active learning goal"}</h3>
        {r.total>0?<div className="space-y-2">
          <div className="flex justify-between text-sm"><span>{r.done} of {r.total} steps across active plans</span><b>{Math.round(100*r.done/r.total)}%</b></div>
          <Progress value={r.done/r.total} label="Active roadmap progress"/>
          <p className="text-xs text-slate-500">{r.daily} h daily goal · {r.remaining} estimated days remaining</p>
        </div>:<p className="text-sm text-slate-500">{stage?.detail||"Roadmap progress appears here once learning begins."}</p>}
        <div className="flex flex-wrap items-center gap-4 text-sm font-medium text-brand-700">
          {mine&&["student","associate"].includes(d.person.role)&&<Link className="inline-flex items-center gap-1" to={goal?"/roadmap":"/start"}>{goal?"View roadmap":"Choose a goal"} <ArrowRight size={15}/></Link>}
          <button onClick={()=>open("Skills & learning")} className="inline-flex items-center gap-1">View skill evidence <ArrowRight size={15}/></button>
        </div>
      </CardBody></Card>
      <Card className="lg:col-span-2"><CardBody>
        <h3 className="font-semibold">Last 7 days</h3>
        <p className="mt-1 text-sm text-slate-500">{events} learning {events===1?"event":"events"} · {activity.filter(a=>a.count).length} active days</p>
        <div className="mt-4 flex gap-2">{activity.map(a=><div key={a.label} className="min-w-0 flex-1 text-center text-xs text-slate-500">
          <div className="mx-auto flex h-20 max-w-8 flex-col justify-end rounded-md bg-slate-100" role="img" aria-label={a.label+" "+a.count+(a.count===1?" event":" events")} title={a.label+" · "+a.count}>
            <div className="rounded-md bg-brand-500" style={{height:a.count?Math.max(6,100*a.count/peak)+"%":"0%"}}/>
          </div><div className="mt-2">{a.label}</div>
        </div>)}</div>
      </CardBody></Card>
    </div>}
    {mine&&<div className="grid gap-3 md:grid-cols-2">
      <button onClick={()=>next&&["Location","Department","Year","Name"].includes(next)?edit():open("Professional details")} className="flex items-center gap-3 rounded-xl border border-slate-200 bg-surface p-4 text-left text-sm hover:border-brand-400">
        <FileBadge className="shrink-0 text-brand-600" size={22}/><span className="flex-1"><b className="block">{next?"Complete your profile":"Professional details"}</b>
        <span className="text-slate-500">{next?"Next up · "+next:"Review your introduction and role details"}</span></span><ArrowRight size={16}/></button>
      <button onClick={()=>open("Privacy & security")} className="flex items-center gap-3 rounded-xl border border-slate-200 bg-surface p-4 text-left text-sm hover:border-brand-400">
        <ShieldCheck className={data.factor?"shrink-0 text-teal-600":"shrink-0 text-amber-600"} size={22}/>
        <span className="flex-1"><b className="block">Two-factor authentication · {data.factor?"On":"Off"}</b>
        <span className="text-slate-500">{data.factor?"Manage your authenticator and recovery codes":"Protect your account with an authenticator app"}</span></span><ArrowRight size={16}/></button>
    </div>}
    {intro?.["About me"]&&<Card><CardBody><h3 className="font-semibold">About me</h3><p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6">{intro["About me"]}</p></CardBody></Card>}
  </>
}
