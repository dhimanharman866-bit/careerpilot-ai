import Sidebar from "../components/Sidebar";
import Navbar from "../components/Navbar";
import { useRef } from "react";

export default function DashboardLayout({ children }) {
  const drawer = useRef(null);
  const close = () => drawer.current.close();
  return <div className="workspace">
    <div className="desktop"><Sidebar /></div>
    <Navbar open={() => drawer.current.showModal()} />
    <dialog ref={drawer} aria-label="Navigation" onClick={event => { if (event.target === drawer.current) close(); }}>
      <Sidebar close={close}/>
    </dialog>
    <main>{children}</main>
  </div>;
}
