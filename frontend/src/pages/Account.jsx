import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Eye, EyeOff } from "lucide-react";
import Brand from "../components/Brand";
import api, { signIn } from "../services/api";

export default function Account({ register = false }) {
  const navigate = useNavigate();
  const [mode, setMode] = useState(register ? "register" : "login");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [visible, setVisible] = useState(false);
  const [email, setEmail] = useState("");
  const [title, subtitle, action] = {
    login: ["Welcome back", "Sign in to continue your interview practice.", "Sign in"],
    register: ["Create your account", "Start with your resume and a role you want.", "Create account"],
    request: ["Verify your email", "Request a code to verify your address or reset your password.", "Send code"],
    reset: ["Check your email", "If you have an account, enter your code within 15 minutes.", "Set password"],
  }[mode];
  function switchMode(next, note = "") {
    setMode(next);
    setMessage(note);
    setVisible(false);
  }
  async function submit(event) {
    event.preventDefault();
    const { password, username, code } = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setMessage("");
    try {
      if (mode === "login") {
        const { data } = await api.post("/login", new URLSearchParams({ username: email, password }));
        signIn(data.access_token);
        navigate("/dashboard", { replace: true });
      } else if (mode === "register") {
        const { data } = await api.post("/register", { email, password, username });
        if (data.verification_required) switchMode("request");
        else navigate("/login");
      } else if (mode === "request") {
        await api.post("/account/code", { email });
        switchMode("reset");
      } else {
        await api.post("/account/password", { code: code.trim(), password });
        switchMode("login", "Password updated. Sign in to continue.");
      }
    } catch (error) {
      const detail = error.response?.data?.detail;
      setMessage(typeof detail === "string" ? detail : "Could not connect. Please try again.");
    } finally {
      setBusy(false);
    }
  }
  return <main className="account">
    <section className="poster">
      <Brand />
      <div><h2>Find your voice.<br/>Own the interview.</h2>
      <p>Practice with questions based on your resume and get feedback on each answer.</p></div>
    </section>
    <section className="entry">
      <div>
        <div className="mobile"><Brand/></div>
        <h1>{title}</h1><p>{subtitle}</p>
        <form key={mode} onSubmit={submit} className="stack">
          {mode === "register" && <label>Username<input required name="username" maxLength={80} autoComplete="username" placeholder="Your name"/></label>}
          {mode !== "reset" ? <label>Email address<input required type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com"/></label>
            : <label>Verification code<input required name="code" autoComplete="one-time-code"/></label>}
          {mode !== "request" && <label>{mode === "reset" ? "New password" : "Password"}
            <span className="password"><input required type={visible ? "text" : "password"} name="password" minLength={mode === "login" ? 1 : 8} autoComplete={mode === "login" ? "current-password" : "new-password"} placeholder={mode === "login" ? "Enter your password" : "At least 8 characters"}/>
            <button type="button" aria-label={visible ? "Hide password" : "Show password"} onClick={() => setVisible(!visible)}>{visible ? <EyeOff size={18}/> : <Eye size={18}/>}</button></span>
          </label>}
          {mode === "login" && <button type="button" className="recover" onClick={() => switchMode("request")}>Verify email or reset password</button>}
          {message && <p role="status" className="notice">{message}</p>}
          <button className="primary" disabled={busy}>{busy ? "Please wait…" : action}<ArrowRight size={18}/></button>
        </form>
        <footer>{mode === "login" ? <>New to CareerPilot? <Link to="/register">Create account</Link></> :
          mode === "register" ? <>Already registered? <Link to="/login">Sign in</Link></> :
          <button onClick={() => switchMode("login")}>Back to sign in</button>}</footer>
      </div>
    </section>
  </main>;
}
