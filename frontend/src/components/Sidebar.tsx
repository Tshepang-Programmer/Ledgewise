//frontend/src/components/Sidebar.tsx
import { NavLink } from "react-router-dom";

import { NAV_ITEMS, SETTINGS_ITEM, type NavItem } from "../nav";
import AccountMenu from "./AccountMenu";
import Icon from "./Icon";
import Logo from "./Logo";
import "./Sidebar.css";

type SidebarProps = {
  onNavigate?: () => void; // called when a link is clicked (the drawer uses it to close)
  onClose?: () => void; // when given, a close button is shown (the drawer only)
};

function SidebarLink({ item, onNavigate }: { item: NavItem; onNavigate?: () => void }) {
  return (
    <NavLink
      to={item.path}
      onClick={onNavigate}
      className={({ isActive }) => (isActive ? "nav-link nav-link--active" : "nav-link")}
    >
      <Icon name={item.icon} />
      <span>{item.label}</span>
    </NavLink>
  );
}

export default function Sidebar({ onNavigate, onClose }: SidebarProps) {
  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <div className="sidebar-brand">
          <Logo />
          <span className="sidebar-workspace">Personal</span>
        </div>
        {onClose && (
          <button
            className="sidebar-close"
            type="button"
            aria-label="Close navigation"
            onClick={onClose}
          >
            <Icon name="close" size={20} />
          </button>
        )}
      </div>

      <nav aria-label="Main" className="sidebar-section">
        {NAV_ITEMS.map((item) => (
          <SidebarLink key={item.path} item={item} onNavigate={onNavigate} />
        ))}
      </nav>

      <div className="sidebar-footer">
        <nav aria-label="Secondary" className="sidebar-section">
          <SidebarLink item={SETTINGS_ITEM} onNavigate={onNavigate} />
        </nav>
        <AccountMenu />
      </div>
    </aside>
  );
}