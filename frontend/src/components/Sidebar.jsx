import { NavLink } from "react-router-dom";
import { BriefcaseBusiness, LayoutGrid, FileUp, FileSearch, Keyboard, Mic, Video, History, ChartNoAxesCombined, X, LogOut } from "lucide-react";
import Brand from "./Brand";
import { signOut } from "../services/api";

const groups = [
  ["Workspace", [["Overview", "/dashboard", LayoutGrid], ["Upload resume", "/resume-upload", FileUp], ["Resume analysis", "/resume-analysis", FileSearch], ["Job match", "/job-match", BriefcaseBusiness]]],
  ["Practice", [["Text interview", "/interview", Keyboard], ["Voice interview", "/voice-interview", Mic], ["Video interview", "/video-interview", Video]]],
  ["Progress", [["History", "/history", History], ["Readiness", "/placement", ChartNoAxesCombined]]],
];

export default function Sidebar({ close }) {
  return <aside className="rail">
    <div className="row"><Brand /><button className="mobile" onClick={close} aria-label="Close menu"><X /></button></div>
    <nav aria-label="Workspace">
      {groups.map(([title, items]) => <section key={title}>
        <h2>{title}</h2>
        {items.map(([label, path, Icon]) => <NavLink key={path} to={path} onClick={close}><Icon size={18}/>{label}</NavLink>)}
      </section>)}
    </nav>
    <button className="logout" onClick={signOut}><LogOut size={18}/>Sign out</button>
  </aside>;
}
