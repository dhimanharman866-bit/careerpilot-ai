import { Mic, Video, ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";

const roles = ["ML Engineer", "Frontend Developer", "Backend Engineer", "Full Stack Developer", "Data Scientist", "Product Manager"];

export default function RecordingSetup({ video, role, setRole, start, busy }) {
  const Icon = video ? Video : Mic;
  return <form className="stack bg-zinc-900 p-6" onSubmit={event => {event.preventDefault(); start();}}>
    <label>Target role<input maxLength={150} value={role} onChange={e => setRole(e.target.value)} placeholder="Software Engineer"/></label>
    <div className="flex gap-2 flex-wrap">{roles.map(name =>
      <button key={name} type="button" className="role-option" aria-pressed={name === role} onClick={() => setRole(name)}>{name}</button>
    )}</div>
    <div className="flex items-start gap-3 text-sm text-zinc-500">
      <Icon size={20} className="shrink-0 text-blue-700"/>
      <p>Read the question before turning on your {video ? "camera and microphone" : "microphone"}. Each answer can last up to three minutes.</p>
    </div>
    <button className="primary" disabled={busy}>{busy ? "Preparing your question…" : "Start interview"}<ArrowRight size={17}/></button>
    <Link className="text-center text-sm text-blue-700" to="/resume-upload">Upload or update your resume</Link>
  </form>;
}
