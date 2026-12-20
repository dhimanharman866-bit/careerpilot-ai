import { Menu } from "lucide-react";
import Brand from "./Brand";

export default function Navbar({ open }) {
  return <header className="mobile row"><Brand/><button aria-label="Open menu" onClick={open}><Menu/></button></header>;
}
