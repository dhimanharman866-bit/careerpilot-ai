import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, FileSearch } from "lucide-react";
import api from "../services/api";

const labels = {
  required: "Required skills", preferred: "Preferred skills", experience: "Experience",
  responsibilities: "Responsibilities", education: "Education and certifications",
};
const statuses = {
  explicit: "Direct mention", related: "Related skill", semantic: "Similar work",
  degree: "Degree level only", duration: "Duration met", partial: "Partial duration", unknown: "Unverified", missing: "No evidence",
};

function Report({ report, title }) {
  const gaps = report.evidence.filter(row => row.category === "required" && row.credit < 1);
  return <section aria-live="polite" className="match-results alignment-report">
    <div className="match-file">{report.filename}</div>
    {report.score == null ? <p>Add requirements from the posting to calculate alignment.</p> : <>
      <h2>{title || "Resume alignment"}</h2>
      <div className="match-score"><b>{report.score}%</b> alignment</div>
      <p>{report.model ? "Local MiniLM similarity + direct evidence" : "Direct evidence and related skills"}
        {report.fallback && " · Local model unavailable. Similarity scoring was skipped."}</p>
      {report.truncated && <p>Similarity search used the first 160 work passages. Direct matches use all available passages.</p>}
      {gaps.length > 0 && <div className="notice"><strong>Required skills to check</strong><br/>
        {gaps.map(row => row.requirement).join(", ")}</div>}
      {Object.entries(report.components).map(([key, component]) =>
        <section className="evidence" key={key}>
          <div className="row"><h3>{labels[key]}</h3><strong>{component.score}%</strong></div>
          <progress aria-label={labels[key]} max="100" value={component.score}/>
          {report.evidence.filter(row => row.category === key).map(row =>
            <details key={row.requirement}>
              <summary>{row.requirement} <small> · {statuses[row.status]}</small></summary>
              {row.evidence && <p><strong>Resume · {row.section}</strong>{row.evidence}</p>}
              <p>{Math.round(row.credit * 100)}% credit{row.similarity != null && " · cosine similarity " + row.similarity}</p>
              {row.credit < 1 && <p>Check whether you have a specific example that demonstrates this requirement.</p>}
            </details>)}
        </section>)}
      <details className="next-step"><summary>How scoring works</summary>
        <p>Resume passages by section: {Object.entries(report.resume_sections).map(([name,count]) => name + " " + count).join(", ")}.</p>
        <p>Required skills carry 40 points, preferred skills 10, experience 20, responsibilities 20 and education 10. Empty categories drop out. Within each category every item counts equally.</p>
        <p>Direct mentions earn full credit. Similar work earns 75%, degree level alone 50%, related technologies 25%, and shorter experience earns proportional credit. Unverified items earn zero. This measures resume evidence, not hiring chances.</p>
      </details>
      <div className="next-step"><Link to="/resume-upload">Update resume <ArrowRight size={16}/></Link>
        <Link to="/interview">Practice interview <ArrowRight size={16}/></Link></div>
    </>}
  </section>;
}

export default function Alignment({ description, onEdit }) {
  const [consent, setConsent] = useState(false);
  const [draft, setDraft] = useState(null);
  const [source, setSource] = useState("");
  const [report, setReport] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [missing, setMissing] = useState(false);

  function change(next) {
    setDraft(next);
    setReport(null);
    setError("");
    setMissing(false);
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    setMissing(false);
    try {
      if (!draft) {
        const { data } = await api.post("/jobs/parse", { description, consent_to_groq: consent });
        setSource(data.source);
        change(Object.fromEntries(Object.entries(data.requirements).map(([key, value]) =>
          [key, Array.isArray(value) ? value.join("\n") : value || ""])));
      } else {
        const requirements = { title: draft.title.trim() || null, seniority: draft.seniority.trim() || null };
        for (const key of Object.keys(labels)) {
          requirements[key] = draft[key].split("\n").map(x => x.trim()).filter(Boolean);
        }
        const { data } = await api.post("/jobs/match", { description, requirements }, { timeout: 30000 });
        setReport(data);
        requestAnimationFrame(() => document.querySelector(".alignment-report")?.scrollIntoView({block:"start"}));
      }
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (err.code === "ECONNABORTED") setError("Comparison timed out. Your draft is saved on this page. Try again.");
      else if (draft && (!err.response || err.response.status >= 500)) setError("Matching service unavailable. Retry shortly or use Keyword check.");
      else setError(typeof detail === "string" ? detail : "Could not process this posting. Try again.");
      setMissing(err.response?.status === 404);
    } finally {
      setBusy(false);
    }
  }

  return <div className="match-grid">
    <form onSubmit={submit}>
      <fieldset disabled={busy}>
        <label htmlFor="job-text"><FileSearch size={20}/>Job description</label>
        <textarea id="job-text" rows={draft ? 4 : 10} required maxLength={15000} value={description}
          placeholder="Paste the job title, qualifications and responsibilities…"
          onChange={e => { onEdit(e.target.value); change(null); setConsent(false); }}/>
        <div className="row"><button type="button" onClick={() => {onEdit(""); change(null); setConsent(false);}}>Clear</button>
          <small>{description.length.toLocaleString()} / 15,000</small></div>
        {!draft ? <label className="opt-in"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)}/>
          Send this posting to Groq for optional AI extraction. Leave unchecked to process locally.</label> : <>
          <h2>Review requirements</h2>
          <p>{source === "groq" ? "Extracted by Groq." : source === "local_fallback" ? "AI extraction failed validation or was unavailable. Local extraction used." : "Extracted locally."} Use one item per line, copied directly from the posting. Remove irrelevant items.</p>
          {Object.entries({title:"Job title", seniority:"Seniority", ...labels}).map(([key,label]) =>
            <label className="review-field" key={key}>{label}
              {key in labels ? <textarea rows={2} value={draft[key]} onChange={e => change({...draft,[key]:e.target.value})}/> :
                <input maxLength={300} value={draft[key]} onChange={e => change({...draft,[key]:e.target.value})}/>}
            </label>)}
        </>}
        <button className="primary" disabled={busy || !description.trim()}>
          {busy ? draft ? "Comparing resume…" : "Extracting requirements…" : draft ? "Compare resume" : "Extract requirements"}<ArrowRight size={17}/>
        </button>
      </fieldset>
      {error && <div className="notice" role="alert">{error} {missing && <Link to="/resume-upload">Upload resume</Link>}</div>}
    </form>
    {report ? <Report report={report} title={draft.title}/> :
      <section className="match-results waiting" role="status"><FileSearch size={36}/>
        <h2>{busy ? draft ? "Checking resume evidence…" : "Reading job description…" : draft ? "Check the extracted details" : "Compare your experience"}</h2>
        <p>{draft ? "Edit the requirements and choose Compare resume to see scores and supporting evidence." :
          "Review required and preferred skills, then compare your projects and experience with the role. Your resume stays on the backend during matching."}</p>
      </section>}
  </div>;
}
