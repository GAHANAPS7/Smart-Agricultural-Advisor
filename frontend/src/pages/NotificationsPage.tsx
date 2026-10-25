import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { 
  Bell, 
  Check, 
  Trash2, 
  AlertTriangle, 
  AlertCircle, 
  Info, 
  CheckCircle2, 
  ExternalLink,
  CloudRain,
  Sun,
  Wind,
  Thermometer,
  Droplets,
  Play,
  RefreshCw,
  Sparkles,
  Calendar,
  Building
} from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { useNotifications } from '@/hooks/useNotifications';
import { alertsApi, type WeatherAlertItem, type AlertJobSummary } from '@/api/alertsApi';
import { useAppStore } from '@/store/useAppStore';

export const NotificationsPage: React.FC = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { user } = useAppStore();

  // 1. System Notifications Hook
  const {
    notifications,
    unreadCount: notifUnreadCount,
    markAsRead: markNotifRead,
    markAllAsRead: markAllNotifsRead,
    deleteNotification,
  } = useNotifications();

  // 2. Weather & Sensor Alerts State
  const [weatherAlerts, setWeatherAlerts] = useState<WeatherAlertItem[]>([]);
  const [weatherTotal, setWeatherTotal] = useState(0);
  const [weatherUnreadCount, setWeatherUnreadCount] = useState(0);
  const [loadingAlerts, setLoadingAlerts] = useState(true);
  const [severityFilter, setSeverityFilter] = useState<string>('all');
  const [runningJob, setRunningJob] = useState(false);
  const [jobSummary, setJobSummary] = useState<AlertJobSummary | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  // Tab: 'all' | 'weather' | 'system' | 'unread'
  const initialTab = searchParams.get('tab') === 'alerts' || searchParams.get('tab') === 'weather' ? 'weather' : 'all';
  const [activeTab, setActiveTab] = useState<'all' | 'weather' | 'system' | 'unread'>(initialTab);

  const isAdmin = user?.role === 'admin';
  const combinedUnread = notifUnreadCount + weatherUnreadCount;

  const loadWeatherAlerts = async () => {
    setLoadingAlerts(true);
    try {
      const res = await alertsApi.getAlerts({
        limit: 50,
        severity: severityFilter !== 'all' ? severityFilter : undefined,
      });
      setWeatherAlerts(res.items);
      setWeatherTotal(res.total);
      setWeatherUnreadCount(res.unread_count);
    } catch (err) {
      console.warn('Failed to load weather alerts in unified center:', err);
    } finally {
      setLoadingAlerts(false);
    }
  };

  useEffect(() => {
    loadWeatherAlerts();
  }, [severityFilter]);

  const handleMarkWeatherAlertRead = async (id: number) => {
    try {
      await alertsApi.markAlertRead(id);
      setWeatherAlerts((prev) =>
        prev.map((a) => (a.id === id ? { ...a, read_at: new Date().toISOString() } : a))
      );
      setWeatherUnreadCount((c) => Math.max(0, c - 1));
    } catch (err) {
      console.error('Failed to mark alert read:', err);
    }
  };

  const handleMarkAllRead = async () => {
    markAllNotifsRead();
    try {
      await alertsApi.markAllAlertsRead();
      setWeatherAlerts((prev) =>
        prev.map((a) => ({ ...a, read_at: a.read_at || new Date().toISOString() }))
      );
      setWeatherUnreadCount(0);
      setActionSuccess('All notifications and alerts marked as read.');
      setTimeout(() => setActionSuccess(null), 3000);
    } catch (err) {
      console.error('Failed to mark all alerts read:', err);
    }
  };

  const handleRunAdminCheck = async () => {
    setRunningJob(true);
    setJobSummary(null);
    try {
      const summary = await alertsApi.adminRunAlertsJob();
      setJobSummary(summary);
      await loadWeatherAlerts();
    } catch (err) {
      console.error('Failed to run alert scan:', err);
    } finally {
      setRunningJob(false);
    }
  };

  const getAlertSeverityBadge = (severity: string) => {
    switch (severity.toLowerCase()) {
      case 'high':
        return 'bg-rose-100 text-rose-800 dark:bg-rose-950/80 dark:text-rose-200 border-rose-300 dark:border-rose-800';
      case 'warning':
        return 'bg-amber-100 text-amber-800 dark:bg-amber-950/80 dark:text-amber-200 border-amber-300 dark:border-amber-800';
      default:
        return 'bg-sky-100 text-sky-800 dark:bg-sky-950/80 dark:text-sky-200 border-sky-300 dark:border-sky-800';
    }
  };

  // Filtered views
  const unreadSystemNotifs = notifications.filter((n) => !n.read);
  const unreadWeatherAlerts = weatherAlerts.filter((a) => !a.read_at);

  return (
    <div className="space-y-6 max-w-4xl mx-auto pb-16">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2.5">
            <span>{t('nav.notificationsAndAlerts', 'Notifications & Alerts')}</span>
            {combinedUnread > 0 && (
              <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                {combinedUnread} unread
              </span>
            )}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Real-time weather forecasts, 48-hour rain warnings, sensor anomaly detections, and diagnostic reports.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {isAdmin && (
            <button
              type="button"
              onClick={handleRunAdminCheck}
              disabled={runningJob}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-emerald-800 hover:bg-emerald-900 text-white shadow-sm transition disabled:opacity-50"
            >
              {runningJob ? (
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Play className="w-3.5 h-3.5 text-emerald-300" />
              )}
              <span>{runningJob ? 'Scanning...' : 'Scan Weather & Sensors'}</span>
            </button>
          )}

          {combinedUnread > 0 && (
            <button
              type="button"
              onClick={handleMarkAllRead}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 shadow-sm transition"
            >
              <Check className="w-3.5 h-3.5 text-emerald-600" />
              <span>Mark All as Read</span>
            </button>
          )}
        </div>
      </div>

      {actionSuccess && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-900 dark:text-emerald-200 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          <span>{actionSuccess}</span>
        </div>
      )}

      {/* Admin Run Results Banner */}
      {jobSummary && (
        <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs space-y-2">
          <div className="flex items-center justify-between font-bold text-slate-900 dark:text-white">
            <span className="flex items-center gap-1.5">
              <Sparkles className="w-4 h-4 text-emerald-600" />
              <span>Weather & Telemetry Scan Complete</span>
            </span>
            <span className="font-mono text-[11px] text-slate-400">
              {new Date().toLocaleTimeString()}
            </span>
          </div>
          <p className="text-slate-600 dark:text-slate-300">
            Telemetry scan complete: {jobSummary.farms_checked} farms checked, {jobSummary.alerts_created} alerts generated, {jobSummary.failures} failures.
          </p>
          <div className="flex flex-wrap gap-3 pt-1 text-[11px]">
            <span className="px-2 py-0.5 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700">
              Farms Checked: <strong>{jobSummary.farms_checked}</strong>
            </span>
            <span className="px-2 py-0.5 rounded bg-emerald-50 dark:bg-emerald-950/40 text-emerald-900 dark:text-emerald-200 border border-emerald-200 dark:border-emerald-800">
              New Alerts: <strong>{jobSummary.alerts_created}</strong>
            </span>
            <span className="px-2 py-0.5 rounded bg-amber-50 dark:bg-amber-950/40 text-amber-900 dark:text-amber-200 border border-amber-200 dark:border-amber-800">
              Farms Skipped: <strong>{jobSummary.farms_skipped}</strong>
            </span>
          </div>
        </div>
      )}

      {/* Top Filter Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 dark:border-slate-800 pb-2 text-xs">
        <div className="flex items-center gap-1.5 overflow-x-auto">
          <button
            type="button"
            onClick={() => setActiveTab('all')}
            className={`px-3 py-1.5 rounded-lg font-medium transition ${
              activeTab === 'all'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            All Items ({notifications.length + weatherAlerts.length})
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('weather')}
            className={`px-3 py-1.5 rounded-lg font-medium transition flex items-center gap-1.5 ${
              activeTab === 'weather'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            <CloudRain className="w-3.5 h-3.5" />
            <span>Weather & Sensors ({weatherAlerts.length})</span>
            {weatherUnreadCount > 0 && (
              <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-emerald-600 text-white">
                {weatherUnreadCount}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('system')}
            className={`px-3 py-1.5 rounded-lg font-medium transition flex items-center gap-1.5 ${
              activeTab === 'system'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            <Bell className="w-3.5 h-3.5" />
            <span>System Notifications ({notifications.length})</span>
            {notifUnreadCount > 0 && (
              <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-emerald-600 text-white">
                {notifUnreadCount}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('unread')}
            className={`px-3 py-1.5 rounded-lg font-medium transition ${
              activeTab === 'unread'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            Unread Only ({combinedUnread})
          </button>
        </div>

        {activeTab === 'weather' && (
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <span>Severity:</span>
            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="text-xs py-1 px-2 rounded-lg bg-slate-100 dark:bg-slate-800 border-none text-slate-800 dark:text-slate-200"
            >
              <option value="all">All Severities</option>
              <option value="high">High / Critical</option>
              <option value="warning">Warning</option>
              <option value="info">Advisory / Info</option>
            </select>
          </div>
        )}
      </div>

      {/* Content List */}
      <div className="space-y-3">
        {/* TAB 1: ALL ITEMS (CHRONOLOGICAL MERGED LIST) */}
        {activeTab === 'all' && (
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm divide-y divide-slate-100 dark:divide-slate-800 overflow-hidden">
            {notifications.length === 0 && weatherAlerts.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-400">
                No notifications or alerts recorded yet.
              </div>
            ) : (
              <>
                {/* Weather Alerts First if Unread */}
                {weatherAlerts.map((alert) => (
                  <div
                    key={`w-${alert.id}`}
                    className={`p-4 flex items-start justify-between gap-4 text-xs transition ${
                      !alert.read_at
                        ? 'bg-amber-50/25 dark:bg-amber-950/15'
                        : 'hover:bg-slate-50/60 dark:hover:bg-slate-800/40'
                    }`}
                  >
                    <div className="flex items-start gap-3">
                      <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300">
                        {(alert.rule || '').includes('rain') ? (
                          <CloudRain className="w-4 h-4" />
                        ) : (alert.rule || '').includes('wind') ? (
                          <Wind className="w-4 h-4" />
                        ) : (
                          <AlertTriangle className="w-4 h-4" />
                        )}
                      </div>

                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-bold text-slate-900 dark:text-white">
                            {alert.title}
                          </span>
                          <span className={`px-2 py-0.5 rounded text-[10px] font-bold border uppercase tracking-wider ${getAlertSeverityBadge(alert.severity)}`}>
                            {alert.severity}
                          </span>
                          <span className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
                            Weather Alert
                          </span>
                          {!alert.read_at && (
                            <span className="w-2 h-2 rounded-full bg-emerald-600 flex-shrink-0" />
                          )}
                        </div>
                        <p className="text-slate-600 dark:text-slate-400 leading-relaxed">
                          {alert.message}
                        </p>
                        {alert.action && (
                          <div className="p-2 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/30 text-emerald-900 dark:text-emerald-200 text-[11px] font-medium flex items-center gap-1.5">
                            <Sparkles className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
                            <span><strong>Action:</strong> {alert.action}</span>
                          </div>
                        )}
                        <div className="flex items-center gap-3 pt-1 text-[11px] text-slate-400">
                          <span>{new Date(alert.created_at).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}</span>
                          {alert.farm_id && (
                            <span>Farm #{alert.farm_id}</span>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-1 flex-shrink-0">
                      {!alert.read_at && (
                        <button
                          type="button"
                          onClick={() => handleMarkWeatherAlertRead(alert.id)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                          title="Mark alert as read"
                        >
                          <Check className="w-4 h-4" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}

                {/* System Notifications */}
                {notifications.map((n) => {
                  let Icon = Info;
                  let iconColor = 'text-sky-600 bg-sky-50 dark:bg-sky-950/50';

                  if (n.type === 'critical') {
                    Icon = AlertCircle;
                    iconColor = 'text-rose-600 bg-rose-50 dark:bg-rose-950/50';
                  } else if (n.type === 'warning') {
                    Icon = AlertTriangle;
                    iconColor = 'text-amber-600 bg-amber-50 dark:bg-amber-950/50';
                  } else if (n.type === 'success') {
                    Icon = CheckCircle2;
                    iconColor = 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/50';
                  }

                  return (
                    <div
                      key={`n-${n.id}`}
                      onClick={() => {
                        if (n.caseId) {
                          markNotifRead(n.id);
                          navigate(`/cases/${n.caseId}`);
                        }
                      }}
                      className={`p-4 flex items-start justify-between gap-4 text-xs transition ${
                        n.caseId ? 'cursor-pointer' : ''
                      } ${
                        !n.read
                          ? 'bg-emerald-50/20 dark:bg-emerald-950/15'
                          : 'hover:bg-slate-50/60 dark:hover:bg-slate-800/40'
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${iconColor}`}>
                          <Icon className="w-4 h-4" />
                        </div>

                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-slate-900 dark:text-white">
                              {n.title}
                            </span>
                            <span className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
                              System
                            </span>
                            {!n.read && (
                              <span className="w-2 h-2 rounded-full bg-emerald-600 flex-shrink-0" />
                            )}
                          </div>
                          <p className="text-slate-600 dark:text-slate-400 leading-relaxed">
                            {n.message}
                          </p>
                          <div className="flex items-center gap-3 pt-1 text-[11px] text-slate-400">
                            <span>{n.time}</span>
                            {n.caseId && (
                              <span className="font-semibold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
                                <span>Open Case ({n.caseId.toUpperCase()})</span>
                                <ExternalLink className="w-3 h-3" />
                              </span>
                            )}
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-1 flex-shrink-0">
                        {!n.read && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              markNotifRead(n.id);
                            }}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                            title="Mark as read"
                          >
                            <Check className="w-4 h-4" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            deleteNotification(n.id);
                          }}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                          title="Delete notification"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </>
            )}
          </div>
        )}

        {/* TAB 2: WEATHER & SENSOR ALERTS */}
        {activeTab === 'weather' && (
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm divide-y divide-slate-100 dark:divide-slate-800 overflow-hidden">
            {weatherAlerts.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-400">
                No weather or sensor alerts recorded matching this filter.
              </div>
            ) : (
              weatherAlerts.map((alert) => (
                <div
                  key={alert.id}
                  className={`p-4 flex items-start justify-between gap-4 text-xs transition ${
                    !alert.read_at
                      ? 'bg-amber-50/25 dark:bg-amber-950/15'
                      : 'hover:bg-slate-50/60 dark:hover:bg-slate-800/40'
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300">
                      {(alert.rule || '').includes('rain') ? (
                        <CloudRain className="w-4 h-4" />
                      ) : (alert.rule || '').includes('wind') ? (
                        <Wind className="w-4 h-4" />
                      ) : (
                        <AlertTriangle className="w-4 h-4" />
                      )}
                    </div>

                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-bold text-slate-900 dark:text-white">
                          {alert.title}
                        </span>
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold border uppercase tracking-wider ${getAlertSeverityBadge(alert.severity)}`}>
                          {alert.severity}
                        </span>
                        {!alert.read_at && (
                          <span className="w-2 h-2 rounded-full bg-emerald-600 flex-shrink-0" />
                        )}
                      </div>
                      <p className="text-slate-600 dark:text-slate-400 leading-relaxed">
                        {alert.message}
                      </p>
                      {alert.action && (
                        <div className="p-2 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/30 text-emerald-900 dark:text-emerald-200 text-[11px] font-medium flex items-center gap-1.5">
                          <Sparkles className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
                          <span><strong>Action:</strong> {alert.action}</span>
                        </div>
                      )}
                      <div className="flex items-center gap-3 pt-1 text-[11px] text-slate-400">
                        <span>{new Date(alert.created_at).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}</span>
                        {alert.farm_id && (
                          <span>Farm #{alert.farm_id}</span>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-1 flex-shrink-0">
                    {!alert.read_at && (
                      <button
                        type="button"
                        onClick={() => handleMarkWeatherAlertRead(alert.id)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                        title="Mark alert as read"
                      >
                        <Check className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* TAB 3: SYSTEM NOTIFICATIONS */}
        {activeTab === 'system' && (
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm divide-y divide-slate-100 dark:divide-slate-800 overflow-hidden">
            {notifications.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-400">
                No system notifications.
              </div>
            ) : (
              notifications.map((n) => {
                let Icon = Info;
                let iconColor = 'text-sky-600 bg-sky-50 dark:bg-sky-950/50';

                if (n.type === 'critical') {
                  Icon = AlertCircle;
                  iconColor = 'text-rose-600 bg-rose-50 dark:bg-rose-950/50';
                } else if (n.type === 'warning') {
                  Icon = AlertTriangle;
                  iconColor = 'text-amber-600 bg-amber-50 dark:bg-amber-950/50';
                } else if (n.type === 'success') {
                  Icon = CheckCircle2;
                  iconColor = 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/50';
                }

                return (
                  <div
                    key={n.id}
                    onClick={() => {
                      if (n.caseId) {
                        markNotifRead(n.id);
                        navigate(`/cases/${n.caseId}`);
                      }
                    }}
                    className={`p-4 flex items-start justify-between gap-4 text-xs transition ${
                      n.caseId ? 'cursor-pointer' : ''
                    } ${
                      !n.read
                        ? 'bg-emerald-50/20 dark:bg-emerald-950/15'
                        : 'hover:bg-slate-50/60 dark:hover:bg-slate-800/40'
                    }`}
                  >
                    <div className="flex items-start gap-3">
                      <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${iconColor}`}>
                        <Icon className="w-4 h-4" />
                      </div>

                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-slate-900 dark:text-white">
                            {n.title}
                          </span>
                          {!n.read && (
                            <span className="w-2 h-2 rounded-full bg-emerald-600 flex-shrink-0" />
                          )}
                        </div>
                        <p className="text-slate-600 dark:text-slate-400 leading-relaxed">
                          {n.message}
                        </p>
                        <div className="flex items-center gap-3 pt-1 text-[11px] text-slate-400">
                          <span>{n.time}</span>
                          {n.caseId && (
                            <span className="font-semibold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
                              <span>Open Case ({n.caseId.toUpperCase()})</span>
                              <ExternalLink className="w-3 h-3" />
                            </span>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-1 flex-shrink-0">
                      {!n.read && (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            markNotifRead(n.id);
                          }}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                          title="Mark as read"
                        >
                          <Check className="w-4 h-4" />
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          deleteNotification(n.id);
                        }}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                        title="Delete notification"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}

        {/* TAB 4: UNREAD ONLY */}
        {activeTab === 'unread' && (
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm divide-y divide-slate-100 dark:divide-slate-800 overflow-hidden">
            {unreadSystemNotifs.length === 0 && unreadWeatherAlerts.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-400">
                You're all caught up! No unread notifications or weather alerts.
              </div>
            ) : (
              <>
                {unreadWeatherAlerts.map((alert) => (
                  <div
                    key={`w-unread-${alert.id}`}
                    className="p-4 flex items-start justify-between gap-4 text-xs bg-amber-50/25 dark:bg-amber-950/15"
                  >
                    <div className="flex items-start gap-3">
                      <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300">
                        {(alert.rule || '').includes('rain') ? (
                          <CloudRain className="w-4 h-4" />
                        ) : (
                          <AlertTriangle className="w-4 h-4" />
                        )}
                      </div>
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-slate-900 dark:text-white">{alert.title}</span>
                          <span className={`px-2 py-0.5 rounded text-[10px] font-bold border uppercase tracking-wider ${getAlertSeverityBadge(alert.severity)}`}>
                            {alert.severity}
                          </span>
                        </div>
                        <p className="text-slate-600 dark:text-slate-400 leading-relaxed">{alert.message}</p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleMarkWeatherAlertRead(alert.id)}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 transition"
                      title="Mark read"
                    >
                      <Check className="w-4 h-4" />
                    </button>
                  </div>
                ))}

                {unreadSystemNotifs.map((n) => (
                  <div
                    key={`n-unread-${n.id}`}
                    onClick={() => {
                      if (n.caseId) {
                        markNotifRead(n.id);
                        navigate(`/cases/${n.caseId}`);
                      }
                    }}
                    className={`p-4 flex items-start justify-between gap-4 text-xs bg-emerald-50/20 dark:bg-emerald-950/15 ${n.caseId ? 'cursor-pointer' : ''}`}
                  >
                    <div className="flex items-start gap-3">
                      <div className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 bg-emerald-50 dark:bg-emerald-950/50 text-emerald-600">
                        <Bell className="w-4 h-4" />
                      </div>
                      <div className="space-y-1">
                        <div className="font-bold text-slate-900 dark:text-white">{n.title}</div>
                        <p className="text-slate-600 dark:text-slate-400 leading-relaxed">{n.message}</p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        markNotifRead(n.id);
                      }}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 transition"
                      title="Mark read"
                    >
                      <Check className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default NotificationsPage;
