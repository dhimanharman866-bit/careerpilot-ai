import { useState } from "react";
import { Link } from "react-router-dom";
import { BriefcaseBusiness, FileText, ScanSearch, ArrowRight } from "lucide-react";
import api from "../services/api";
import Alignment from "./Alignment";
import "./JobMatch.css";

function Evidence({ items, title }) {
  if (!items.length) return null;
  return <section className="evidence">
    <h3>{title} ({items.length})</h3>
    {items.map(item => <details key={item.skill}>
      <summary>{item.skill}</summary>
      <p><strong>Job description</strong> {item.job_excerpt}</p>
      {item.resume_excerpt && <p><strong>Resume</strong> {item.resume_excerpt}</p>}
    </details>)}
  </section>;
}

function Results({ data }) {
  const gaps = data.skills.filter(s => !s.resume_excerpt);
  const matches = data.skills.filter(s => s.resume_excerpt);
  return <>
    <div className="match-file"><FileText size={17}/>{data.filename}</div>
    {data.coverage == null ? <div className="notice">No skills recognized. Add specific terms from the posting below the description and compare again.</div> : <>
      <h2>Skill coverage</h2>
      <div className="match-score"><b>{data.coverage}%</b> {data.matched} of {data.skills.length} skills mentioned</div>
      <progress aria-label="Skill coverage" value={data.matched} max={data.skills.length}/>
      <p>Open a skill to check the wording. Required and preferred skills count equally.</p>
      <Evidence title="Not found in resume" items={gaps}/>
      <Evidence title="Found in resume" items={matches}/>
      <div className="next-step"><h3>Next step</h3>
        <p>{gaps.length ? "Check which gaps are required. If you have relevant experience, add a specific project or result to your resume." : "Prepare a concrete example of how you used each skill."}</p>
        <Link to={gaps.length ? "/resume-upload" : "/interview"}>{gaps.length ? "Update resume" : "Practice interview"} <ArrowRight size={16}/></Link>
      </div>
    </>}
  </>;
}

export default function JobMatch() {
  const [description, setDescription] = useState("");
  const [quick, setQuick] = useState(false);
  const [extra, setExtra] = useState("");
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [needsResume, setNeedsResume] = useState(false);

  function reset() {
    setData(null);
    setError("");
    setNeedsResume(false);
  }

  async function compare(event) {
    event.preventDefault();
    reset();
    const skills = extra.split(",").map(s => s.trim()).filter(Boolean);
    if (skills.length > 20 || skills.some(s => s.length > 60)) {
      setError("Use up to 20 additional skills, each at most 60 characters.");
      return;
    }
    setBusy(true);
    try {
      const response = await api.post("/resume/job-match", {
        description: description.trim(), extra_skills: skills,
      });
      setData(response.data);
    } catch (err) {
      setNeedsResume(err.response?.status === 404);
      const detail = err.response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Comparison failed. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return <div className="job-match">
    <h1>Job match</h1>
    <p>Compare a job description with your latest resume. The description stays out of your saved history.</p>
    <div className="match-tabs">
      <button aria-pressed={!quick} onClick={() => setQuick(false)}>Detailed match</button>
      <button aria-pressed={quick} onClick={() => setQuick(true)}>Keyword check</button>
    </div>
    {!quick ? <Alignment description={description} onEdit={value => {setDescription(value); reset();}}/> : <>
    <div className="match-grid">
      <form onSubmit={compare}>
        <label htmlFor="posting"><BriefcaseBusiness size={20}/> Job description</label>
        <textarea id="posting" rows={10} maxLength={15000} required disabled={busy}
          placeholder="Paste the role, responsibilities and qualifications here…"
          value={description} onChange={e => { reset(); setDescription(e.target.value); }}/>
        <div className="row"><button type="button" disabled={busy || (!description && !extra)}
          onClick={() => {reset(); setDescription(""); setExtra("");}}>Clear</button>
          <small>{description.length.toLocaleString()} / 15,000</small></div>
        <label htmlFor="terms">Additional skills <small>Optional</small></label>
        <input id="terms" value={extra} disabled={busy} placeholder="e.g. dbt, Looker, SAP"
          onChange={e => {reset(); setExtra(e.target.value);}}/>
        <p>Separate terms with commas. Only terms in the posting count.</p>
        <button className="primary" disabled={busy || !description.trim()}>{busy ? "Comparing…" : "Compare resume"}<ArrowRight size={18}/></button>
        {error && <div role="alert" className="notice">{error} {needsResume && <Link to="/resume-upload">Upload resume</Link>}</div>}
      </form>
      <section className="match-results" aria-live="polite" aria-busy={busy}>
        {data ? <Results data={data}/> : <div className="waiting"><ScanSearch size={38}/>
          <h2>{busy ? "Checking your resume…" : "Your comparison"}</h2>
          <p>See which skills appear in both documents and review the ones missing from your resume.</p>
        </div>}
      </section>
    </div>
    <p>Coverage measures keyword mentions and common aliases. It can miss equivalent experience and does not predict hiring outcomes.</p></>}
  </div>;
}
