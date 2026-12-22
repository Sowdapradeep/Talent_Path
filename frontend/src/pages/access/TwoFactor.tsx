import { useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { ShieldCheck, Download, Smartphone } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardBody, ErrorNote, Field, Input, PasswordInput, Badge } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import type { SecurityInfo, SecurityReply } from "@/types/security";
import { useAuth } from "@/lib/auth";
import { useUnsavedWarning } from "@/lib/unsaved";

export function FactorInput({value, onChange, autoFocus=false}:{
  value:string; onChange:(v:string)=>void; autoFocus?:boolean;
}) {
  const [backup,setBackup]=useState(false);
  return <div className="space-y-2">
    <Field label={backup?"Recovery code":"Authenticator code"} hint={backup?"Use one unused 16-character code from your saved list.":"Open your authenticator and enter the six digits shown for TalentPath."}>
      {id=><Input key={String(backup)} id={id} name="otp" required autoFocus={autoFocus}
        inputMode={backup?"text":"numeric"} autoComplete="one-time-code" spellCheck={false}
        className="font-mono tracking-widest" placeholder={backup?"16 characters":"000000"}
        pattern={backup?"[A-Fa-f0-9]{16}":"[0-9]{6}"} value={value}
        onChange={e=>onChange(e.target.value.replace(backup?/[^0-9a-f]/gi:/[^0-9]/g,"").toUpperCase().slice(0,backup?16:6))}/>}
    </Field>
    <button className="text-sm font-medium text-brand-700 hover:underline" type="button"
      onClick={()=>{setBackup(!backup);onChange("")}}>{backup?"Use authenticator instead":"Use a recovery code"}</button>
  </div>
}

type Step = "idle"|"setup"|"enable"|"disable"|"regenerate"|"saved";
// setup gives the secret, its QR link and recovery codes; regenerate gives new codes only
type Setup = {secret?:string; uri?:string; codes:string[]};
export function TwoFactor({info,reload}:{info:SecurityInfo;reload:()=>void}) {
  const {logout}=useAuth();
  const [step,setStep]=useState<Step>("idle");
  const [otp,setOtp]=useState("");
  const [setup,setSetup]=useState<Setup>();
  const [error,setError]=useState<unknown>();
  const [busy,setBusy]=useState(false);
  const [password,setPassword]=useState("");
  useUnsavedWarning(!!setup);
  const ready=info.factor;
  const start=(next:Step)=>{
    setSetup(undefined);setError(null);setOtp("");setPassword("");setStep(next);
  };
  const send=async(action:string,code="")=>{
    setBusy(true);setError(null);
    try {
      const res=await api<SecurityReply>("/api/passport/security/"+action,{method:"POST",json:{password,otp,code}});
      if(res.logout){logout();return}
      if(res.cancelled){start("idle");return}
      if(res.codes)setSetup({secret:res.secret,uri:res.uri,codes:res.codes});
      setStep(res.secret?"enable":"saved");
      if(!res.secret){setPassword("");setOtp("")}
    } catch(e){setError(e)} finally{setBusy(false)}
  };
  const download=()=>{
    const blob=new Blob(["TalentPath recovery codes\nUse each code once. Keep these private.\n\n"+setup!.codes.join("\n")],{type:"text/plain"});
    const a=document.createElement("a");
    a.href=URL.createObjectURL(blob);a.download="TalentPath-recovery-codes.txt";a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),5000);
  };
  return <Card><CardBody className="space-y-5 text-sm">
    <div className="flex items-start gap-3">
      <div className="rounded-xl bg-indigo-50 p-3 text-indigo-700"><ShieldCheck size={23}/></div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2"><h2 className="text-base font-semibold">Two-factor authentication</h2>
          <Badge tone={ready?"green":"amber"}>{ready?"Enabled":"Off"}</Badge></div>
        <p className="mt-1 text-slate-600">{ready?
          "Sign in with your password and a code from your authenticator. "+(step==="saved"?8:info.remaining_codes)+" recovery codes remaining.":
          "After your password, TalentPath will ask for a six-digit code from an authenticator app. The code changes every 30 seconds and works offline."}</p>
      </div>
    </div>
    {step==="idle" ? <div className="flex flex-wrap gap-2">
      {ready?<><Button variant="outline" onClick={()=>start("regenerate")}>Replace recovery codes</Button>
      <Button variant="ghost" onClick={()=>start("disable")}>Turn off two-factor authentication</Button></>:
      <Button onClick={()=>start("setup")}><Smartphone size={16}/>Set up authenticator</Button>}
    </div>:<form className="space-y-4 border-t border-slate-200 pt-4" onSubmit={e=>{
      e.preventDefault();
      if(step==="saved"){start("idle");reload();return}
      void send(step,String(new FormData(e.currentTarget).get("code")??""));
    }}>
      {!setup&&<>
        <h3 className="font-semibold">{step==="setup"?"1. Confirm your password":step==="disable"?"Turn off two-factor authentication?":"Replace all recovery codes?"}</h3>
        <p className="text-slate-600">{step==="setup"?"Have Google Authenticator, Microsoft Authenticator or another time-based authenticator ready.":
         step==="disable"?"You will be signed out on all devices. Next time, only your password will be required.":"All old recovery codes will stop working immediately."}</p>
        <div className="max-w-sm space-y-3">
          <Field label="Current password">{id=><PasswordInput required id={id} autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)}/>}</Field>
          {ready&&<FactorInput value={otp} onChange={setOtp}/>}
        </div>
      </>}
      {setup?.uri&&<div className="grid items-center gap-4 sm:grid-cols-[auto_1fr]">
        <QRCodeSVG value={setup.uri} size={184} marginSize={4} title="Scan with your authenticator app"/>
        <div className="min-w-0 space-y-2">
          <h3 className="font-semibold">2. Add TalentPath to your authenticator</h3>
          <p>Open your app, tap + and scan this QR code within 10 minutes. Keep the QR code and key private.</p>
          <details><summary className="cursor-pointer font-medium text-brand-700">Using the same phone? Enter a setup key</summary>
            <p className="my-2">Choose a time-based account and paste this key.</p>
            <code className="block select-all break-all rounded bg-slate-100 p-3">{setup.secret}</code>
          </details>
        </div>
      </div>}
      {setup&&<div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-slate-900">
        <h3 className="font-semibold">{step==="enable"?"3. Save your recovery codes":"Save your new recovery codes"}</h3>
        <p>Store these privately away from your phone. Each works once in place of an app code. You can only view this list now.</p>
        <div className="grid gap-2 font-mono text-sm sm:grid-cols-2">{setup.codes.map(c=><span key={c}>{c}</span>)}</div>
        <Button type="button" size="sm" variant="outline" onClick={download}><Download size={14}/> Download codes</Button>
        <label className="flex items-center gap-2"><input type="checkbox" required/>I saved my recovery codes</label>
      </div>}
      {step==="enable"&&<div className="max-w-sm"><Field label="4. Enter the six-digit app code" hint="Enabling signs you out on all devices. Sign back in with your password and authenticator.">{id=>
        <Input id={id} required name="code" autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} placeholder="000000" onInput={e=>{const t=e.currentTarget;t.value=t.value.replace(/[^0-9]/g,"")}}/>}</Field></div>}
      <ErrorNote error={error}/>
      <div className="flex flex-wrap gap-2">
        <Button loading={busy} variant={step==="disable"?"destructive":"default"}>{{setup:"Continue",enable:"Verify and enable",disable:"Confirm and turn off",regenerate:"Replace codes",saved:"Done"}[step]}</Button>
        {step!=="saved"&&<Button type="button" variant="ghost" disabled={busy} onClick={()=>step==="enable"?void send("cancel"):start("idle")}>Cancel</Button>}
      </div>
    </form>}
  </CardBody></Card>
}
