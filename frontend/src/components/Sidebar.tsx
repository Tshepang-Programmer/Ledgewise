import { NavLink } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { NAV_ITEMS, SETTINGS_ITEM, type NavItem } from "../nav";
import Icon from "./Icon";
import Logo from "./Logo";
import "./Sidebar.css";
import ThemeSelector from "./ThemeSelector";

function SidebarLink({ item }: { item: NavItem }) {
  return (
    <NavLink
      to={item.path}
      className={({ isActive }) => (isActive ? "nav-link nav-link--active" : "nav-link")}
    >
      <Icon name={item.icon} />
      <span>{item.label}</span>
    </NavLink>
  );
}

export default function Sidebar() {
  const { user, logout } = useAuth();
  const initial = user?.email.charAt(0).toUpperCase() ?? "?";

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <Logo />
        <span className="sidebar-workspace">Personal</span>
      </div>

      <nav aria-label="Main" className="sidebar-section">
        {NAV_ITEMS.map((item) => (
          <SidebarLink key={item.path} item={item} />
        ))}
      </nav>

      <div className="sidebar-footer">
        <nav aria-label="Secondary" className="sidebar-section">
          <SidebarLink item={SETTINGS_ITEM} />
        </nav>
        <ThemeSelector />
        <div className="account">
          <span className="account-avatar" aria-hidden="true">
            {initial}
          </span>
          <span className="account-email">{user?.email}</span>
        </div>
        <button className="nav-link" type="button" onClick={logout}>
          <Icon name="logout" />
          <span>Log out</span>
        </button>
      </div>
    </aside>
  );
}