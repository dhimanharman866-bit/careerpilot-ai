import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, FileCheck2 } from "lucide-react";
import api from "../services/api";

export default function InterviewSetup() {
  const navigate = useNavigate();
  const [analysis, setAnalysis] = useState();
  const [adaptive, setAdaptive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api.get("/resume/latest-analysis", { signal: controller.signal })
      .then(({ data }) => setAnalysis(data))
      .catch(error => {
        if (controller.signal.aborted) return;
        setAnalysis(null);
        if (error.response?.status !== 404) setMessage("Unable to check your resume. Try again later.");
      });
    return () => controller.abort();
  }, []);
  async function start(event) {
    event.preventDefault();
    const role = new FormData(event.currentTarget).get("role").trim();
    if (!role) return setMessage("Enter a target role.");
    setBusy(true);
    setMessage("");
    try {
      const { data } = await api.post("/interview/generate-question/" + analysis.analysis_id,
        { target_role: role, adaptive });
      navigate("/interview/" + data.session_id, { state: { adaptive } });
    } catch (error) {
      setMessage(error.response?.data?.detail || "Unable to generate questions. Try again.");
      setBusy(false);
    }
  }
  return <div className="max-w-2xl mx-auto">
    <h1>Text interview</h1>
    <p className="mt-2 text-zinc-500">Practice written answers to questions based on your resume.</p>
    <form className="stack bg-zinc-900 p-6" onSubmit={start}>
      {analysis ? <>
        <div className="flex items-center gap-3 text-sm"><FileCheck2 color="#067459"/>Using your latest resume<Link className="ml-auto text-blue-700" to="/resume-analysis">Review</Link></div>
        <label>Target role<input name="role" required maxLength={150} placeholder="e.g. Backend developer"/></label>
        <fieldset><legend className="font-semibold text-sm mb-2">Question difficulty</legend>
          {[["Standard", "Practice with a set of medium questions."], ["Adaptive", "Answers determine the difficulty of the next question."]].map(([title, hint], index) =>
            <label className="flex gap-3 items-start p-4 border border-zinc-800 rounded-xl mb-2 cursor-pointer has-checked:bg-blue-50 has-checked:border-blue-500" key={title}>
              <input type="radio" name="mode" checked={adaptive === Boolean(index)} onChange={() => setAdaptive(Boolean(index))}/>
              <span>{title}<span className="block text-zinc-500 font-normal">{hint}</span></span>
            </label>)}
        </fieldset>
        <button className="primary" disabled={busy}>{busy ? "Preparing questions…" : "Start interview"}<ArrowRight size={18}/></button>
      </> : analysis === undefined ? <p>Checking your resume…</p> : !message && <>
        <p>Upload your resume to generate questions for your role.</p><Link className="primary" to="/resume-upload">Upload resume</Link>
      </>}
      {message && <p role="alert" className="notice">{message}</p>}
    </form>
  </div>;
}
