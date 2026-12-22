import { TwoFactor, FactorInput } from "./TwoFactor";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, ErrorNote, Input, Select, Field, PasswordInput } from "@/components/ui/primitives";
import { api, tokenStore, levelName } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";
import { useToast } from "@/components/toast";
import { formatDate, formatDateTime } from "@/lib/dates";
import * as v from "@/lib/validate";
import type { SecurityInfo, SecurityReply } from "@/types/security";
import type { Catalog } from "@/types/catalog";
import type { Claim, PersonProfile } from "@/types/people";
import type { PassportView } from "@/types/profile";

type PassportProps = { d: PersonProfile; data: PassportView };

const root = "/api/passport";
function download(blob:Blob,name:string) {
  const a=document.createElement("a");
  a.href=URL.createObjectURL(blob);a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}

export function Claims({saved}:{saved:()=>void}){
  const claims=useApi<Claim[]>("/api/me/claims");
  const catalog=useApi<Catalog>("/api/catalog");
  const [tech,setTech]=useState("");
  const [level,setLevel]=useState("1");
  const [error,setError]=useState<unknown>();
  const [busy,setBusy]=useState(false);
  const write=async (rows:Claim[])=>{
    setBusy(true);setError(null);
    try{await api("/api/me/claims",{method:"PUT",json:rows});claims.reload();saved()}
    catch(e){setError(e)}finally{setBusy(false)}
  };
  return <Card><CardHeader title="Self-assessment" subtitle="Choose a technology and rate your experience. This does not change your verified level."/>
    <CardBody className="space-y-3">
      <div className="flex flex-wrap items-end gap-2">
        <Field label="Technology">{id=><Select id={id} value={tech} onChange={e=>setTech(e.target.value)}><option value="">Choose technology</option>{catalog.data?.technologies.map((t)=><option key={t.id} value={t.id}>{t.name}</option>)}</Select>}</Field>
        <Field label="Level">{id=><Select id={id} value={level} onChange={e=>setLevel(e.target.value)}>{levelName.map((l,i)=><option key={l} value={i}>{l}</option>)}</Select>}</Field>
        <Button loading={busy} disabled={!claims.data||!tech} onClick={()=>write([...(claims.data??[]).filter(c=>c.technology_id!==tech||c.source!=="self"),{technology_id:tech,source:"self",level:Number(level)}])}>Save rating</Button>
      </div>
      {claims.data?.filter(c=>c.source==="self").map(c=><Button key={c.technology_id} size="sm" variant="ghost" disabled={busy} onClick={()=>write(claims.data!.filter(x=>x!==c))}>Remove {c.technology_id} · L{c.level}</Button>)}
      <ErrorNote error={error||claims.error||catalog.error}/>
    </CardBody></Card>
}

function printProfile(d:PersonProfile,data:PassportView,skillsOnly:boolean){
  const popup=window.open("","_blank");
  if(!popup)throw new Error("Allow the print window to open");
  const doc=popup.document;
  doc.title="TalentPath - "+d.person.name;
  const add=(tag:string,text:string)=>{
    const el=doc.createElement(tag);el.textContent=text;doc.body.appendChild(el);
  };
  add("style","body{font:15px/1.55 system-ui;color:#172554;margin:6%}h2{color:#3344aa;border-bottom:1px solid #ddd}p{white-space:pre-wrap;overflow-wrap:anywhere}h2,h3{break-after:avoid}p{break-inside:avoid}");
  add("small","TALENTPATH     •     "+formatDate(new Date()));
  add("h1",d.person.name);
  add("p",[d.person.role_title,d.person.college].filter(Boolean).join(" · "));
  add("h2","Verified competencies");
  const skills=data.report?.skills.verified.filter((v)=>v.met)??[];
  if(!skills.length)add("p","No verified skills recorded.");
  skills.forEach((s)=>add("p",s.technology+" · Level "+s.level+" · "+Math.round(s.score*100)+"% · "+s.last_verified.slice(0,10)));
  if(!skillsOnly){
    if(data.data.Introduction?.[0]?.["About me"])add("p",data.data.Introduction[0]["About me"]);
    for(const key of ["Education","Career","Internship","Teaching","Leadership","Experience","Projects","Credentials","Achievements","Links"]){
      const rows=data.data[key];if(!rows?.length)continue;
      add("h2",key+" · self-reported");
      rows.forEach((row)=>add("p",Object.entries(row).filter(([k])=>!["Registration number","Active backlogs"].includes(k)).map(([k,v])=>k+" — "+v).join("\n")));
    }
  }
  popup.focus();popup.print();
}

export function Documents({d,data}:PassportProps){
  const docs=useApi<{id:number;name:string;kind:string}[]>(root+"/documents");
  const [kind,setKind]=useState("Resume");
  const [file,setFile]=useState<File>();
  const [error,setError]=useState<unknown>();
  const [busy,setBusy]=useState(false);
  const toast=useToast();
  const run=async(fn:()=>Promise<void>)=>{setBusy(true);setError(null);try{await fn()}catch(e){setError(e)}finally{setBusy(false)}};
  return <div className="space-y-4"><Card><CardHeader title="Professional profile" subtitle="Use Save as PDF in the print dialog. The skills version contains your name, role, college, headline and verified results."/>
    <CardBody className="flex flex-wrap gap-2">{[false,true].map(short=><Button key={String(short)} variant="outline" onClick={()=>run(async()=>printProfile(d,data,short))}>{short?"Print shareable skills":"Print profile"}</Button>)}</CardBody></Card>
    <Card><CardHeader title="Private documents" subtitle="Only you can download these files. Up to 30 files, 5 MB each. Resumes must be PDF."/>
      <CardBody className="space-y-4 text-sm">
        <form className="flex flex-wrap items-center gap-3" onSubmit={e=>{e.preventDefault();if(!file)return;const form=e.currentTarget;
          if(v.documentFile(file,kind))return;
          void run(async()=>{const body=new FormData();body.append("file",file);
            await api(root+"/documents/"+kind,{method:"POST",body});form.reset();setFile(undefined);docs.reload();toast.success("Document uploaded")})}}>
          <Select aria-label="Document type" value={kind} onChange={e=>setKind(e.target.value)}>{["Resume","Certificate","Project"].map(k=><option key={k}>{k}</option>)}</Select>
          <input className="max-w-full" aria-label="Choose document" required type="file" accept={kind==="Resume"?".pdf":".pdf,.png,.jpg,.jpeg"} onChange={e=>setFile(e.target.files?.[0])}/>
          <Button loading={busy} disabled={!file||!!v.documentFile(file,kind)}>Upload</Button>
          {v.documentFile(file,kind)&&<p role="alert" className="w-full text-sm text-red-600" data-testid="document-error">{v.documentFile(file,kind)}</p>}
        </form>
        <ErrorNote error={error||docs.error}/>
        {docs.data?.map(f=><div key={f.id} className="flex flex-wrap items-center gap-2 border-t border-slate-100 py-2">
          <span className="mr-auto break-all">{f.kind} · {f.name}</span>
          <Button size="sm" variant="outline" disabled={busy} onClick={()=>run(async()=>{
            const res=await fetch(root+"/documents/"+f.id,{headers:{Authorization:"Bearer "+tokenStore.get()}});
            if(!res.ok)throw new Error("Download failed");download(await res.blob(),f.name)
          })}>Download</Button>
          <Button size="sm" variant="ghost" disabled={busy} onClick={()=>{if(confirm("Delete "+f.name+"?"))void run(async()=>{await api(root+"/documents/"+f.id,{method:"DELETE"});docs.reload()})}}>Delete</Button>
        </div>)}
      </CardBody></Card></div>
}

export function Security({d,data}:PassportProps){
  const {logout}=useAuth();
  const state=useApi<SecurityInfo>(root+"/security");
  const [action,setAction]=useState("password");
  const [otp,setOtp]=useState("");
  const [pw,setPw]=useState({new_password:"",confirm:"",email:d.person.email,code:""});
  const setPwField=(k:keyof typeof pw)=>(e:{target:{value:string}})=>setPw(x=>({...x,[k]:k==="code"?e.target.value.replace(/\D/g,"").slice(0,6):e.target.value}));
  const secErr={
    new_password:action==="password"&&pw.new_password?v.newPassword(pw.new_password,d.person.email):null,
    confirm:action==="password"&&pw.confirm&&pw.confirm!==pw.new_password?"The passwords don't match":null,
    email:action==="email"?v.email(pw.email):null,
    code:action==="verify"&&pw.code&&pw.code.length!==6?"Enter all 6 digits":null,
  };
  const secInvalid=Object.values(secErr).some(Boolean);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState<unknown>();
  const toast=useToast();
  const info=state.data;
  if(!info)return <ErrorNote error={state.error}/>;
  const submit=async(form:HTMLFormElement)=>{
    if(secInvalid)return;
    const json=Object.fromEntries(new FormData(form));
    if(action==="password"&&json.new_password!==json.confirm){setError(new Error("Passwords do not match"));return}
    setBusy(true);setError(null);
    try{
      const res=await api<SecurityReply>(root+"/security/"+action,{method:"POST",json});
      if(res.logout){logout();return}

      if(res.sent){toast.success("Verification code sent");setAction("verify")}
    }catch(e){setError(e)}finally{setBusy(false)}
  };
  const requestDelete=async()=>{
    if(!confirm("Send an account deletion request to your TalentPath administrator?"))return;
    setBusy(true);
    try{await api("/api/queries",{method:"POST",json:{subject:"Account deletion request",category:"account",body:"Please review my request to delete my TalentPath account and personal data."}});toast.success("Request sent to Help & queries")}
    catch(e){setError(e)}finally{setBusy(false)}
  };
  return <>
    <TwoFactor info={info} reload={state.reload}/>
    <Card><CardHeader title="Account security" subtitle="Security changes end all sessions. Sign in again after saving."/>
      <CardBody className="space-y-4 text-sm">
        <p>Email {data.email_verified?"verified":"unverified"} · Mobile {info.phone_verified?"verified":"unverified"}</p>
        {(!info.email||!info.sms)&&<p className="text-slate-500">{[!info.email&&"Email",!info.sms&&"SMS"].filter(Boolean).join(" and ")} delivery unavailable on this server.</p>}
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={e=>{e.preventDefault();void submit(e.currentTarget)}}>
          <Field label="Action">{id=><Select id={id} value={action} onChange={e=>{setAction(e.target.value);setError(null);setOtp("")}}>
            <option value="password">Change password</option>
            <option value="email" disabled={!info.email}>Verify or change email</option><option value="phone" disabled={!info.sms}>Verify mobile</option>
            <option value="logout">Sign out everywhere</option>
            {action==="verify"&&<option value="verify">Confirm verification code</option>}
          </Select>}</Field>
          <Field label="Current password">{id=><PasswordInput id={id} name="password" required autoComplete="current-password"/>}</Field>
          {info.factor&&<FactorInput value={otp} onChange={setOtp}/>}
          {action==="password"&&<><Field label="New password" hint="At least 8 characters including a letter and a number" error={secErr.new_password}>{id=><PasswordInput id={id} name="new_password" required minLength={8} autoComplete="new-password" value={pw.new_password} onChange={setPwField("new_password")}/>}</Field>
          <Field label="Confirm password" error={secErr.confirm}>{id=><PasswordInput id={id} name="confirm" required autoComplete="new-password" value={pw.confirm} onChange={setPwField("confirm")}/>}</Field></>}
          {action==="email"&&<Field label="Email address" error={secErr.email}>{id=><Input id={id} name="email" type="email" maxLength={200} value={pw.email} onChange={setPwField("email")} required/>}</Field>}
          {action==="verify"&&<Field label="Six-digit verification code" error={secErr.code}>{id=><Input id={id} name="code" required inputMode="numeric" pattern="[0-9]{6}" maxLength={6} autoComplete="one-time-code" value={pw.code} onChange={setPwField("code")}/>}</Field>}
          <div className="sm:col-span-2"><ErrorNote error={error}/><Button loading={busy} disabled={secInvalid}>{["email","phone"].includes(action)?"Send code":"Confirm"}</Button></div>
        </form>
      </CardBody></Card>
    {d.person.role==="admin"&&<Card><CardHeader title="Active sessions" subtitle="Tracked sign-ins that have not expired or been revoked"/>
      <CardBody className="space-y-2 text-sm">
        {info.sessions.map((s,i)=><p key={i}>{s.current?"This session":"Session"} · {formatDateTime(s.start)} — expires {formatDateTime(s.expires)}</p>)}
        <details><summary className="cursor-pointer font-medium">Sign-in and profile history</summary>{info.history.map((h,i)=><p key={i} className="mt-2">{formatDateTime(h.date)} · {h.action} · TP-{h.actor}</p>)}</details>
      </CardBody></Card>}
    <Card><CardHeader title="Your data"/><CardBody className="flex flex-wrap gap-3">
      <Button variant="outline" onClick={()=>download(new Blob([JSON.stringify({profile:d,sections:data.data,learning:data.report,history:info.history},null,2)],{type:"application/json"}),"talentpath-profile.json")}>Export profile data</Button>
      {d.person.role!=="admin"&&<Button variant="ghost" disabled={busy} onClick={requestDelete}>Request account deletion</Button>}
    </CardBody></Card>
  </>
}
