import { Overview } from "./Overview";
import { Avatar } from "@/components/Avatar";
import { useState, type ReactNode } from "react";
import { ArrowUpRight, Plus, Trash2, ShieldCheck, Pencil } from "lucide-react";
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, Tooltip } from "recharts";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, ErrorNote, LoadState, Input, Select, Field, Badge, Progress } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";
import { useToast } from "@/components/toast";
import { useUnsavedWarning, LEAVE_MESSAGE } from "@/lib/unsaved";
import { SkillProfileView } from "@/pages/ProfilePage";
import { Documents, Security, Claims } from "./ProfileSettings";
import type { PersonProfile } from "@/types/people";
import type { LearningReport, PassportView } from "@/types/profile";
import { formatCalendarDay } from "@/lib/dates";
import { passportFieldError, passportRowError, telChars, type Country } from "@/lib/passportRules";
import { CountrySearch, PhoneInput } from "@/components/CountryFields";
import { GrantSkill } from "@/components/GrantSkill";

type Row = Record<string, string>;
const root = "/api/passport";
const when = (day:string) => formatCalendarDay(day);
const percent = (n:number|null) => n == null ? "—" : Math.round(n*100)+"%";

function Section({ name, data, endpoint, saved, editing, toggle }: {
  name: string; data: PassportView; endpoint: string; saved: () => void; editing: boolean; toggle: (name: string) => boolean;
}) {
  const multi = data.multiple.includes(name);
  const original: Row[] = data.data[name] ?? [];
  const [rows,setRows] = useState<Row[]>([]);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState<unknown>(null);
  const toast = useToast();
  const {refresh} = useAuth();
  const dirty = editing && JSON.stringify(rows)!==JSON.stringify(original);
  const fieldsOf = (data.schema[name] ?? "").split("|").map((f:string)=>{const [title,kind="200"]=f.split(":");return {title,kind,k:title.replace("*","")};});
  const needsCountries = fieldsOf.some(f=>f.kind==="country"||f.kind==="tel");
  const countries = useApi<Country[]>(editing&&needsCountries?"/api/passport/countries":null).data ?? [];
  const errorOf = (r:Row, f:{k:string;kind:string}) => passportFieldError(f.k,f.kind,r[f.k]??"",countries,r.Country);
  const invalid = editing && rows.some(r=>!!passportRowError(r)||fieldsOf.some(f=>errorOf(r,f)));
  useUnsavedWarning(dirty);
  const save = async () => {
    setBusy(true); setError(null);
    try {
      if(invalid) return;
      await api(endpoint+"/"+encodeURIComponent(name), {method:"PUT",json:{revision:data.revision,rows}});
      if(name==="Preferences") await refresh();
      toast.success(name+" saved"); toggle(""); saved();
    } catch(e) {setError(e)} finally {setBusy(false)}
  };
  const begin = () => {
    if(!toggle(name)) return;
    setError(null);
    setRows(original.length ? original : [{}]);
  };
  const hint = name==="Credentials" ? "Self-reported credentials. Verification links open the issuer’s website." :
    name==="Preferences" ? "Visibility covers your introduction, links and portfolio. Your mobile number and files stay private. Reminders control in-app popups. Message notifications control unread badges." :
    data.multiple.includes(name) ? "Self-reported" : undefined;
  return <Card>
    <CardHeader title={name} subtitle={hint} action={data.editable.includes(name)&& !editing ?
      <Button size="sm" variant="outline" onClick={begin}>{original.length?<Pencil size={14}/>:<Plus size={14}/>} {original.length?"Edit":"Add"} {name.toLowerCase()}</Button>:undefined}/>
    <CardBody>
      {!editing ? <div className="space-y-4">
        {!original.length&&<p className="text-sm text-slate-500">No details added yet.</p>}
        {original.map((r,i)=><dl key={i} className="grid gap-4 border-b border-slate-100 pb-4 last:border-0 last:pb-0 sm:grid-cols-2">
          {Object.entries(r).map(([k,v])=><div key={k} className={v.length>65?"min-w-0 sm:col-span-2":"min-w-0"}>
            <dt className="text-xs text-slate-500">{k}</dt>
            <dd className="mt-1 whitespace-pre-wrap break-words text-sm font-medium">{v.startsWith("https://") ?
              <a href={v} className="text-brand-700 underline" target="_blank" rel="noreferrer">{v}<ArrowUpRight className="inline" size={14}/></a>:v}</dd>
          </div>)}
        </dl>)}
        {data.reviews?.[name] ? <Badge tone="green">Reviewed by TP-{data.reviews[name].by} · {data.reviews[name].date}</Badge> :
          ["Education","Credentials"].includes(name)&&original.length>0&&<div className="flex items-center gap-2">
            <Badge tone="amber">Awaiting review</Badge>
            {!data.editable.includes(name)&&<Button variant="outline" size="sm" disabled={busy} onClick={async()=>{
              setBusy(true);try{await api(endpoint+"/"+name+"/review",{method:"POST",json:{revision:data.revision}});saved()}catch(e){setError(e)}finally{setBusy(false)}
            }}>Mark reviewed</Button>}<ErrorNote error={error}/></div>}
        {name==="Allocation"&&data.bench!=null&&<p className="text-sm">Days on bench · {data.bench}</p>}
      </div> :
      <form className="space-y-4" onSubmit={e=>{e.preventDefault();void save()}}>
        {rows.map((r,i)=><fieldset key={i} className="grid gap-4 sm:grid-cols-2">
          {multi&&<div className="flex items-center justify-between border-b border-slate-200 pb-2 sm:col-span-2">
            <b className="text-sm">Entry {i+1}</b><Button type="button" variant="ghost" size="sm" onClick={()=>setRows(rows.filter((_,j)=>j!==i))}><Trash2 size={14}/> Remove</Button></div>}
          {fieldsOf.map(({title,kind,k})=>{
            const value=r[k]??"";
            const setValue=(v:string)=>setRows(rows.map((a,j)=>j===i?{...a,[k]:v}:a));
            const props={required:title.endsWith("*"),value,onChange:(e:{target:{value:string}})=>setValue(kind==="tel"?telChars(e.target.value):e.target.value)};
            const [min,max]=kind.split("-");
            const type=max?"number":["date","url","tel"].includes(kind)?kind:"text";
            return <div key={k} className={kind==="1000"?"sm:col-span-2":""}><Field label={title} error={errorOf(r,{k,kind})} hint={type==="tel"?"Choose the country code, then type the digits":kind==="country"?"Type to search, then pick from the list":undefined}>{id=>
              kind==="country"?<CountrySearch id={id} value={value} countries={countries} required={props.required} onChange={setValue}/>:
              kind==="tel"?<PhoneInput id={id} value={value} countries={countries} countryName={r.Country} required={props.required} onChange={setValue}/>:
              kind.includes(",")?<Select id={id} {...props}><option value="">Choose…</option>{kind.split(",").map(v=><option key={v}>{v}</option>)}</Select>:
              kind==="1000"?<textarea className="min-h-28 w-full rounded-lg border border-slate-300 p-3 text-sm" id={id} maxLength={1000} {...props}/>:
              <Input id={id} {...props} type={type} inputMode={type==="tel"?"tel":undefined} min={max?min:undefined} max={max} step={max?(WHOLE_NUMBERS.has(k)?1:"any"):undefined} maxLength={type==="text"?Number(kind):500} placeholder={type==="url"?"https://":undefined}/>
            }</Field></div>
          })}
          {passportRowError(r)&&<p role="alert" className="text-sm text-red-600 sm:col-span-2">{passportRowError(r)}</p>}
        </fieldset>)}
        {multi && rows.length<30&&<Button type="button" variant="outline" size="sm" onClick={()=>setRows([...rows,{}])}><Plus size={14}/> Add entry</Button>}
        <ErrorNote error={error}/>
        <div className="flex gap-2"><Button loading={busy} disabled={invalid}>Save {name.toLowerCase()}</Button>
        <Button type="button" variant="ghost" disabled={busy} onClick={()=>{if(!dirty||confirm(LEAVE_MESSAGE))toggle("")}}>Cancel</Button></div>
      </form>}
    </CardBody>
  </Card>
}

/** Number fields that take whole numbers only (the server checks the same); others, like CGPA, allow decimals. */
const WHOLE_NUMBERS = new Set(["Admission year", "Graduation year", "Semester", "Active backlogs"]);

function Metrics({items}:{items:Record<string,string|number>}) {
  return <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">{Object.entries(items).map(([label,value])=>
    <div key={label} className="rounded-xl border border-slate-200 bg-surface p-4">
      <dt className="text-xs text-slate-500">{label}</dt><dd className="mt-1 text-xl font-semibold tabular-nums">{value}</dd>
    </div>)}</dl>
}

function Learning({r,mine}:{r:LearningReport;mine:boolean}) {
  const [summary,setSummary]=useState<{text:string;source:string}>();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState<unknown>();
  const [now]=useState(()=>Date.now()); // fixed for this view, so renders stay pure
  const dates=Array.from({length:91},(_,i)=>new Date(now-(90-i)*86400000).toISOString().slice(0,10));
  const avg=(key:string)=>{
    const values=r.skills.verified.map((v)=>v.components?.values?.[key]).filter((n):n is number=>typeof n==="number");
    return values.length?percent(values.reduce((s,n)=>s+n,0)/values.length):"—";
  };
  return <div className="space-y-5">
    <Metrics items={{"Active steps complete":r.done+" / "+r.total,"Estimated hours done":r.hours,"Daily goal":r.daily+" h","Estimated days left":r.remaining,
      "Completed active plans":r.completed,"Practice streak":r.streak+" d","Latest assessment avg.":avg("independent_assessment"),"Latest viva avg.":avg("viva")}}/>
    <Card><CardHeader title="Career readiness" subtitle="Share of active goal requirements met by verified skill levels"/>
    <CardBody className="space-y-3 text-sm">
      {r.readiness==null?"Choose a learning goal to measure readiness.":<><Progress value={r.readiness/100} label="Career readiness"/>
      <p>{r.readiness}% ready · {100-r.readiness}% gap</p>{r.gaps.length>0&&<p>Next skills to verify · {r.gaps.join(", ")}</p>}</>}
      {mine&&<Button size="sm" loading={busy} onClick={async()=>{setBusy(true);setError(null);try{setSummary(await api<{text:string;source:string}>(root+"/summary",{method:"POST"}))}catch(e){setError(e)}finally{setBusy(false)}}}>Generate learning summary</Button>}
      <ErrorNote error={error}/>{summary&&<p><b>{summary.source}</b> · {summary.text}</p>}
    </CardBody></Card>
    <div className="grid gap-4 lg:grid-cols-2">
      <Card><CardHeader title="Practice activity" subtitle="Last 13 weeks · darker squares mean more activity"/>
      <CardBody><div className="grid grid-flow-col grid-rows-7 gap-1">{dates.map(date=>{
        const n=r.days[date]??0;
        return <div key={date} title={when(date)+" · "+n+" events"} className={"aspect-square rounded-sm "+(n>9?"bg-brand-800":n>3?"bg-brand-500":n?"bg-brand-300":"bg-slate-100")}/>})}</div>
        <p className="mt-3 text-xs text-slate-500">{when(dates[0])} – {when(dates[90])}</p></CardBody></Card>
      <Card><CardHeader title="Mastery by technology"/><CardBody>
      {r.mastery.length>=3?<div className="h-64"><ResponsiveContainer><RadarChart data={r.mastery} outerRadius="65%"><PolarGrid/><PolarAngleAxis dataKey="technology_id" tick={{fontSize:11}}/><PolarRadiusAxis domain={[0,1]} tick={false}/><Radar dataKey="avg_mastery" name="Mastery" stroke="#3557cc" fill="#4569e0" fillOpacity={0.3}/><Tooltip/></RadarChart></ResponsiveContainer></div>:
      <p className="text-sm text-slate-500">The radar chart appears after practice in three technologies.</p>}
      </CardBody></Card>
    </div>
    <SkillProfileView profile={r.skills} analytics={{mastery_by_technology:r.mastery}} own={mine}/>
  </div>
}

export function Passport({d,mine,children,edit}:{d:PersonProfile;mine:boolean;children:ReactNode;edit:()=>void}){
  const endpoint=root+"/person/"+d.person.id;
  const state=useApi<PassportView>(endpoint,[endpoint]);
  const viewer=useAuth().user;
  const [tab,setTab]=useState("Overview");
  const [editing,setEditing]=useState("");
  const change=(name:string)=>{
    if(editing&&name&&!confirm(LEAVE_MESSAGE))return false;
    setEditing(name);return true;
  };
  const data=state.data;
  if(!data)return <><LoadState state={state}>{()=>null}</LoadState>{children}</>;
  const r=data.report;
  const intro=data.data.Introduction?.[0];
  const sections=Object.keys(data.schema);
  const tabs: Record<string,string[]>={
    Overview:[],
    "Professional details":sections.filter(k=>!data.multiple.includes(k)&&!["Preferences","Links"].includes(k)),
    Portfolio:sections.filter(k=>data.multiple.includes(k)||k==="Links"),
    ...(r?{"Skills & learning":[]}:{}),
    // Preferences (visibility, reminders, message badges) are a mentor setting; everyone else keeps the defaults.
    ...(mine?{...(d.person.role!=="admin"?{Documents:[]}:{}),"Privacy & security":d.person.role==="mentor"?["Preferences"]:[]}:{}),
  };
  const workforce=data.workforce;
  const overview=tab==="Overview";
  return <div className="space-y-5">
    <div className="rounded-2xl bg-gradient-to-br from-slate-950 via-indigo-950 to-brand-800 p-5 text-white sm:p-7">
      <div className="flex flex-wrap items-center justify-between gap-5">
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-4">
          <Avatar name={d.person.name} src={d.person.avatar} className="h-16 w-16 text-xl ring-2 ring-white/30"/>
          <div className="min-w-0 flex-1 basis-44">
          <h2 className="break-words text-xl font-semibold">{d.person.role_title}</h2>
          <p className="mt-0.5 break-words text-base font-medium text-white/90" data-testid="passport-name">{d.person.name}</p>
          <p className="mt-1 text-sm text-indigo-100">{[d.person.college,d.about.current_location,intro?.Country].filter(Boolean).join(" · ")}</p>
          <a className="block break-all text-sm text-indigo-100" href={"mailto:"+d.person.email}>{d.person.email}</a>
          {data.email_verified&&<span className="mt-2 flex items-center gap-1 text-xs text-emerald-200"><ShieldCheck size={15}/>Verified email</span>}
        </div>
        </div>
        {mine&&typeof data.completion==="number"&&data.completion<100&&(data.missing?.length??0)>0&&<div className="w-full sm:w-72" data-testid="profile-completeness">{/* hidden once everything is filled in */}
          <div className="flex justify-between text-sm"><span>Profile completeness</span><b>{data.completion}%</b></div>
          <div className="my-2 h-2 overflow-hidden rounded-full bg-white/20"><div className="h-full rounded-full bg-teal-300" style={{width:data.completion+"%"}}/></div>
          <p className="text-xs text-indigo-100">{data.missing?.length?data.missing.length+" details left":"All core details complete"}</p>
        </div>}
      </div>
    </div>
    <nav aria-label="Profile sections" className="flex flex-wrap gap-1 border-b border-slate-200 print:hidden">
      {Object.keys(tabs).filter(t=>t!=="Portfolio"||tabs[t].length).map(t=><button key={t} type="button" aria-current={tab===t?"page":undefined}
        className={"border-b-2 px-3 py-2.5 text-sm font-medium "+(tab===t?"border-brand-600 text-brand-700":"border-transparent text-slate-600 hover:text-brand-700")}
        onClick={()=>{if(tab!==t&&(!editing||confirm(LEAVE_MESSAGE))){setEditing("");setTab(t)}}}>{t}</button>)}
    </nav>
    {overview&&<>
      <Overview d={d} data={data} mine={mine} open={setTab} edit={edit}/>
      {data.classroom&&<Metrics items={{"College students":data.classroom.students,"With mastery or verification":data.classroom.ready,"Average mastery":percent(data.classroom.mastery),"Finished active plans":percent(data.classroom.completion)}}/>}
      {workforce&&<Card><CardHeader title="Workforce overview"/><CardBody className="space-y-3 text-sm">
        <Metrics items={{Associates:workforce.associates,"On bench":workforce.on_bench,Projects:data.projects?.length??0,"Skill shortages":workforce.skill_gaps.length}}/>
        {data.team_ready!=null&&<p>{data.team_ready}% of associates meet all verified skill, availability and location requirements for at least one of your projects.</p>}
        <p>{data.projects?.join(" · ")}</p>
        {workforce.demand_vs_supply.map((s)=><p key={s.name}>{s.name} · {s.projects_requiring} projects · {s.verified_associates} verified associates</p>)}
        <div className="flex flex-wrap gap-2">{workforce.skill_distribution.map((s)=><Badge key={s.name}>{s.name} · {s.total}</Badge>)}</div>
      </CardBody></Card>}
      {children}
    </>}
    {mine&&tab==="Privacy & security"&&<Security d={d} data={data}/>}
    {tabs[tab]?.map(name=><Section key={name} name={name} data={data} endpoint={endpoint} saved={state.reload} editing={editing===name} toggle={change}/>)}
    {tab==="Skills & learning"&&r&&<>
      {mine&&<Claims saved={state.reload}/>}
      {!mine&&viewer?.role==="admin"&&<GrantSkill personId={d.person.id} granted={r.skills.granted??[]} saved={state.reload}/>}
      <Learning r={r} mine={mine}/>
    </>}
    {mine&&tab==="Documents"&&<Documents d={d} data={data}/>}

  </div>
}
