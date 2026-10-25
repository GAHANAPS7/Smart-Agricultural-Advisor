import React, { useState } from 'react';
import { Outlet, Link, useLocation } from 'react-router-dom';
import { HelpCircle } from 'lucide-react';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';
import { BottomNav } from './BottomNav';
import { useAppStore } from '@/store/useAppStore';

export const Layout: React.FC = () => {
  const { sidebarCollapsed, toggleSidebar, user } = useAppStore();
  const location = useLocation();
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 font-sans">
      {/* Desktop Sidebar */}
      <div className="hidden md:flex h-full flex-shrink-0">
        <Sidebar
          collapsed={sidebarCollapsed}
          onToggleCollapse={toggleSidebar}
        />
      </div>

      {/* Mobile Drawer Overlay */}
      {mobileDrawerOpen && (
        <div className="md:hidden fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-black/50 backdrop-blur-sm transition-opacity"
            onClick={() => setMobileDrawerOpen(false)}
          />
          <div className="relative w-72 max-w-[80vw] h-full bg-white dark:bg-slate-900 shadow-2xl z-10 flex flex-col">
            <Sidebar
              collapsed={false}
              onToggleCollapse={() => setMobileDrawerOpen(false)}
              className="h-full border-r-0"
            />
          </div>
        </div>
      )}

      {/* Right Main Column */}
      <div className="flex-1 flex flex-col h-full overflow-hidden">
        <TopBar onMobileMenuToggle={() => setMobileDrawerOpen(true)} />

        {/* Scrollable Main Viewport */}
        <main className="flex-1 overflow-y-auto pb-16 md:pb-6 px-4 sm:px-6 lg:px-8 py-5">
          <div className="max-w-7xl mx-auto">
            <Outlet />
          </div>
        </main>

        {/* Bottom Nav for screens < 768px */}
        <BottomNav />

        {/* Floating Help button for farmers */}
        {user?.role === 'farmer' && location.pathname !== '/help' && (
          <Link
            to="/help"
            id="farmer-floating-help-btn"
            className="fixed bottom-20 md:bottom-8 right-6 z-40 flex items-center gap-2 bg-emerald-600 hover:bg-emerald-700 active:scale-95 text-white px-3.5 py-2.5 rounded-full shadow-lg hover:shadow-xl transition-all duration-200 text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:ring-offset-2"
            aria-label="Farmer Help"
          >
            <HelpCircle className="w-5 h-5 text-emerald-100" />
            <span className="hidden sm:inline">Help</span>
          </Link>
        )}
      </div>
    </div>
  );
};
