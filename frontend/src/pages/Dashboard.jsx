import { useEffect, useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ArrowUpRight, Keyboard, Mic, Video, ChartSpline } from "lucide-react";
import api from "../services/api";

function SparkChart({ data }) {
  const W = 600, H = 160, PAD = 24;

  const scores = useMemo(() => data.map((d) => d.average_score), [data]);
  const min = 0;
  const max = 10;
  const range = max - min || 1;

  const pts = scores.map((s, i) => {
    const x = PAD + (i / Math.max(scores.length - 1, 1)) * (W - PAD * 2);
    const y = H - PAD - ((s - min) / range) * (H - PAD * 2);
    return [x, y];
  });

  const linePath = pts
    .map(([x, y], i) => `${i === 0 ? "M" : "L"} ${x} ${y}`)
    .join(" ");

  const areaPath =
    linePath +
    ` L ${pts[pts.length - 1][0]} ${H - PAD} L ${pts[0][0]} ${H - PAD} Z`;

  // Y-axis grid labels
  const gridLines = [0, 0.5, 1].map((t) => ({
    y: H - PAD - t * (H - PAD * 2),
    label: (min + t * range).toFixed(1),
  }));

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="w-full h-40"
      preserveAspectRatio="none"
    >
      <defs>
        <linearGradient id="area-grad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#3156d8" stopOpacity="0.18" />
          <stop offset="100%" stopColor="#3156d8" stopOpacity="0" />
        </linearGradient>
      </defs>

      {/* Grid lines */}
      {gridLines.map(({ y }) => (
        <line
          key={y}
          x1={PAD}
          y1={y}
          x2={W - PAD}
          y2={y}
          stroke="#e4e8ef"
          strokeWidth="1"
        />
      ))}

      {/* Area fill */}
      <path d={areaPath} fill="url(#area-grad)" />

      {/* Line */}
      <path
        d={linePath}
        fill="none"
        stroke="#3156d8"
        strokeWidth="2"
        strokeLinejoin="round"
        strokeLinecap="round"
      />

      {/* Data points */}
      {pts.map(([x, y], i) => (
        <g key={i}>
          <circle cx={x} cy={y} r="4" fill="#fff" stroke="#3156d8" strokeWidth="2" />
        </g>
      ))}

      {/* X labels */}
      {data.map((d, i) => {
        const [x] = pts[i];
        return (
          <text
            key={i}
            x={x}
            y={H - 4}
            textAnchor="middle"
            fontSize="10"
            fill="#71717a"
          >
            {`#${i + 1}`}
          </text>
        );
      })}

      {/* Y labels */}
      {gridLines.map(({ y, label }) => (
        <text
          key={y}
          x={PAD - 6}
          y={y + 4}
          textAnchor="end"
          fontSize="10"
          fill="#52525b"
        >
          {label}
        </text>
      ))}
    </svg>
  );
}

const modes = [
  [Keyboard, "Text", "Take time to structure your answer.", "/interview"],
  [Mic, "Voice", "Practice speaking without a script.", "/voice-interview"],
  [Video, "Video", "Record and review your delivery.", "/video-interview"],
];

export default function Dashboard() {
  const [result, setResult] = useState();
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const get = url => api.get(url, { signal: controller.signal });
    Promise.all([get("/dashboard"), get("/interview/history")])
      .then(([stats, history]) => setResult({ stats: stats.data, history: history.data.history }))
      .catch(() => { if (!controller.signal.aborted) setResult(null); });
    return () => controller.abort();
  }, [attempt]);
  if (result === undefined) return <div className="waiting" role="status">Loading overview…</div>;
  if (!result) return <div className="waiting">Could not load your overview. <button onClick={() => {setResult(undefined); retry(attempt + 1);}}>Try again</button></div>;
  const { stats, history } = result;
  const ready = stats.resume_score != null;
  const scored = history.filter(h => h.average_score > 0);
  return <div className="overview">
    <div className="row"><h1>Overview</h1><span className="identity"><b>{stats.username?.[0]}</b>{stats.username}</span></div>
    <section className="banner">
      <div><h2>{ready ? "Ready for another round?" : "Start with your resume"}</h2>
      <p>{ready ? "Choose a role and practice with questions tailored to your experience." : "Upload a PDF to get personal feedback and interview questions based on your experience."}</p>
      <Link className="primary" to={ready ? "/interview" : "/resume-upload"}>{ready ? "Start interview" : "Upload resume"}<ArrowRight size={17}/></Link></div>
    </section>
    <dl className="metrics">{[
      ["Resume score", stats.resume_score, 100], ["Sessions", history.length], ["Average score", stats.interview_score, 10], ["Readiness", stats.placement_readiness, 100]
    ].map(([name, value, max]) => <div key={name}><dt>{name}</dt><dd>{value ?? "—"}{max && <small> / {max}</small>}</dd></div>)}</dl>
    <section><div className="row flex-wrap"><h2>Practice interviews</h2><Link className="text-blue-700 text-sm font-semibold" to="/job-match">Match a job description →</Link></div>
      <div className="modes">{modes.map(([Icon, name, text, path]) => <Link key={name} to={path}>
        <div className="row"><i><Icon size={21}/></i><ArrowUpRight size={18}/></div>
        <h3>{name} interview</h3><p>{text}</p>
      </Link>)}</div>
    </section>
    <div className="panels">
      <section><h2>Interview scores</h2>
        {scored.length > 1 ? <><SparkChart data={scored.slice(0,12).reverse()}/><p>Last {Math.min(scored.length,12)} scored sessions · out of 10</p></> :
          <div className="empty"><ChartSpline size={30}/>Your trend appears after two scored sessions.</div>}
      </section>
      <section><div className="row"><h2>Recent sessions</h2><Link to="/history">View all</Link></div>
        {history.length ? history.slice(0,4).map(h => <Link className="session" key={h.session_id} to={h.average_score ? "/interview-summary/"+h.session_id : "/interview/"+h.session_id}>
          <span>{h.target_role}<small>{new Date(h.created_at).toLocaleDateString()}</small></span><strong>{h.average_score ? h.average_score + "/10" : "Resume"}</strong>
        </Link>) : <div className="empty">Your interview history will appear here.</div>}
      </section>
    </div>
  </div>;
}
