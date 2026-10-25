import React, { useState, useEffect, useRef } from 'react';
import { 
  Save, 
  Plus, 
  Trash2, 
  Check, 
  Scale, 
  Globe, 
  ShieldCheck, 
  Download, 
  AlertTriangle,
  Lock,
  UserCheck,
  Database,
  RefreshCw,
  Navigation,
  Loader2,
  MapPin,
  Mail,
  Smartphone,
  Send,
  CheckCircle2,
  XCircle,
  Info,
  Terminal,
  Clock,
  Sparkles
} from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { useAppStore } from '@/store/useAppStore';
import { units, type UnitSystem } from '@/lib/units';
import { farmsApi } from '@/api/farmsApi';
import { casesApi } from '@/api/casesApi';
import { authApi } from '@/api/authApi';
import { notificationsApi, type NotificationItem } from '@/api/notificationsApi';
import { adminApi, type DemoStatusResponse } from '@/api/adminApi';
import { auth, updatePassword } from '@/lib/firebase';

export const Settings: React.FC = () => {
  const { t } = useTranslation();
  const {
    currentFarm,
    setCurrentFarm,
    currentModel,
    setCurrentModel,
    unitSystem,
    setUnitSystem,
    language,
    setLanguage,
    user,
    setUser,
  } = useAppStore();

  const [available, setAvailable] = useState(true);
  const [newPassword, setNewPassword] = useState('');
  const [passwordMsg, setPasswordMsg] = useState<string | null>(null);
  const [updatingPassword, setUpdatingPassword] = useState(false);

  const [operator, setOperator] = useState(user?.displayName || currentFarm.operator || '');
  const [location, setLocation] = useState(currentFarm.location || '');
  const [latitude, setLatitude] = useState<number | undefined>(currentFarm.latitude);
  const [longitude, setLongitude] = useState<number | undefined>(currentFarm.longitude);
  const [isDetectingLocation, setIsDetectingLocation] = useState(false);
  const [locationStatus, setLocationStatus] = useState<string | null>(null);
  const [totalAcreage, setTotalAcreage] = useState(currentFarm.totalAcreage || 100);
  const [primaryCrops, setPrimaryCrops] = useState((currentFarm.primaryCrops || []).join(', '));
  const [irrigation, setIrrigation] = useState(currentFarm.irrigationSystem || '');

  const [threshold, setThreshold] = useState(88);
  const [requireHumanReviewAll, setRequireHumanReviewAll] = useState(false);

  // Notification channel preference states
  const [prefEmail, setPrefEmail] = useState(user?.channel_prefs?.email ?? true);
  const [prefWhatsapp, setPrefWhatsapp] = useState(user?.channel_prefs?.whatsapp ?? false);
  const [prefSms, setPrefSms] = useState(user?.channel_prefs?.sms ?? true);
  const [contactEmail, setContactEmail] = useState(user?.email || '');
  const [contactPhone, setContactPhone] = useState(user?.phone || '');
  const [savingPrefs, setSavingPrefs] = useState(false);

  // Auto-save states
  const [autoSaveStatus, setAutoSaveStatus] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle');
  const [lastSavedTime, setLastSavedTime] = useState<string | null>(null);
  const isFirstMount = useRef(true);

  // Channel health & testing states
  const [channelStatus, setChannelStatus] = useState<{
    email: { configured: boolean; provider: string; from_address?: string };
    sms: { configured: boolean; mode: string; provider: string; default_country_code: string };
    whatsapp: { configured: boolean; provider: string };
  } | null>(null);
  const [testLoading, setTestLoading] = useState<{ email?: boolean; sms?: boolean; whatsapp?: boolean }>({});
  const [testFeedback, setTestFeedback] = useState<{
    channel: string;
    status: 'sent' | 'failed' | 'skipped';
    message: string;
    recipient?: string;
    mode?: string;
  } | null>(null);
  const [recentDispatches, setRecentDispatches] = useState<NotificationItem[]>([]);
  const [loadingDispatches, setLoadingDispatches] = useState(false);

  const [toastMessage, setToastMessage] = useState<string | null>(null);

  // Demo Data Management states
  const [demoStatus, setDemoStatus] = useState<DemoStatusResponse | null>(null);
  const [isDemoActionLoading, setIsDemoActionLoading] = useState(false);
  const [showLoadModal, setShowLoadModal] = useState(false);
  const [showResetModal, setShowResetModal] = useState(false);
  const [demoResult, setDemoResult] = useState<{ message: string; counts?: Record<string, number>; isError?: boolean } | null>(null);

  // New field modal state
  const [isAddFieldOpen, setIsAddFieldOpen] = useState(false);
  const [newFieldName, setNewFieldName] = useState('');
  const [newFieldAcreage, setNewFieldAcreage] = useState(40);
  const [newFieldSoil, setNewFieldSoil] = useState('Silt loam');
  const [newFieldCrop, setNewFieldCrop] = useState('Corn');

  const handleDetectGpsLocation = () => {
    if (!navigator.geolocation) {
      setLocationStatus('Geolocation is not supported by your device.');
      return;
    }
    setIsDetectingLocation(true);
    setLocationStatus('Acquiring device GPS...');
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const lat = pos.coords.latitude;
        const lng = pos.coords.longitude;
        setLatitude(lat);
        setLongitude(lng);

        try {
          const res = await fetch(
            `https://geocoding-api.open-meteo.com/v1/search?name=${lat.toFixed(2)},${lng.toFixed(2)}&count=1&language=en&format=json`
          );
          const data = await res.json();
          if (data && data.results && data.results.length > 0) {
            const place = `${data.results[0].name}, ${data.results[0].country || ''}`;
            setLocation(place);
            setLocationStatus(`GPS acquired: ${place} (${lat.toFixed(4)}, ${lng.toFixed(4)})`);
          } else {
            const locStr = `Lat: ${lat.toFixed(4)}, Lng: ${lng.toFixed(4)}`;
            setLocation(locStr);
            setLocationStatus(`GPS coordinates captured: ${locStr}`);
          }
        } catch {
          const locStr = `Lat: ${lat.toFixed(4)}, Lng: ${lng.toFixed(4)}`;
          setLocation(locStr);
          setLocationStatus(`GPS coordinates captured: ${locStr}`);
        } finally {
          setIsDetectingLocation(false);
        }
      },
      (err) => {
        setIsDetectingLocation(false);
        setLocationStatus(`Could not detect GPS: ${err.message}. Please enter location manually.`);
      },
      { enableHighAccuracy: true, timeout: 12000 }
    );
  };

  const handleLoadDemo = async () => {
    setShowLoadModal(false);
    setIsDemoActionLoading(true);
    setDemoResult(null);
    try {
      const res = await adminApi.loadDemoData({ cases: 30 });
      setDemoResult({ message: res.message, counts: res.counts, isError: false });
      const statusRes = await adminApi.getDemoStatus();
      setDemoStatus(statusRes);
    } catch (err: any) {
      setDemoResult({ message: err?.message || 'Failed to load demo data', isError: true });
    } finally {
      setIsDemoActionLoading(false);
    }
  };

  const handleResetDemo = async () => {
    setShowResetModal(false);
    setIsDemoActionLoading(true);
    setDemoResult(null);
    try {
      const res = await adminApi.resetDemoData();
      setDemoResult({ message: res.message, counts: res.deleted, isError: false });
      const statusRes = await adminApi.getDemoStatus();
      setDemoStatus(statusRes);
    } catch (err: any) {
      setDemoResult({ message: err?.message || 'Failed to remove demo data', isError: true });
    } finally {
      setIsDemoActionLoading(false);
    }
  };

  // Fetch communication channel health status
  const loadChannelStatus = async () => {
    try {
      const data = await notificationsApi.getChannelStatus();
      setChannelStatus(data);
    } catch (e) {
      console.warn('Channel status unavailable:', e);
    }
  };

  // Fetch recent notification dispatches
  const loadRecentDispatches = async () => {
    setLoadingDispatches(true);
    try {
      const items = await notificationsApi.getNotifications({ limit: 10 });
      setRecentDispatches(items);
    } catch (e) {
      console.warn('Recent dispatches unavailable:', e);
    } finally {
      setLoadingDispatches(false);
    }
  };

  useEffect(() => {
    loadChannelStatus();
    loadRecentDispatches();
  }, []);

  // Sync state if user changes in store
  useEffect(() => {
    if (user?.displayName && !operator) {
      setOperator(user.displayName);
    }
    if (user?.phone && !contactPhone) {
      setContactPhone(user.phone);
    }
    if (user?.email && !contactEmail) {
      setContactEmail(user.email);
    }
  }, [user]);

  useEffect(() => {
    if (user?.role === 'admin') {
      adminApi.getDemoStatus()
        .then((res) => setDemoStatus(res))
        .catch(() => setDemoStatus(null));
    }
  }, [user?.role]);

  // Central save function that updates both Farm and User profile seamlessly
  const performSave = async (isManual = false) => {
    setAutoSaveStatus('saving');
    try {
      // 1. Update Farm
      const updatedFarm = await farmsApi.updateFarm(currentFarm.id, {
        operator,
        location,
        latitude,
        longitude,
        totalAcreage,
        primaryCrops: primaryCrops.split(',').map((c) => c.trim()).filter(Boolean),
        irrigationSystem: irrigation,
      });
      setCurrentFarm(updatedFarm);

      // Synchronize field location so real-time weather alerts and predictions update
      const primaryFieldId = currentFarm.fields?.[0]?.id || 1;
      if (latitude && longitude) {
        try {
          await casesApi.updateFieldLocation(primaryFieldId, {
            lat: latitude,
            lng: longitude,
            source: 'gps',
          });
        } catch (fErr) {
          console.warn('Field location sync on settings update:', fErr);
        }
      }

      // 2. Update User Profile & Notification Channels in Backend
      const profilePayload = {
        full_name: operator,
        email: contactEmail,
        phone: contactPhone,
        channel_prefs: {
          email: prefEmail,
          whatsapp: prefWhatsapp,
          sms: prefSms,
        },
      };

      try {
        await authApi.updateProfile(profilePayload);
      } catch {
        // Fallback for notification-prefs
        await notificationsApi.updateNotificationPrefs(profilePayload).catch(console.warn);
      }

      // 3. Immediately update user store so topbar, sidebar, and profile update in real time
      if (user) {
        const initials = (operator || user.username || 'U')
          .split(' ')
          .map((s) => s[0])
          .join('')
          .toUpperCase()
          .slice(0, 2);

        setUser({
          ...user,
          displayName: operator || user.displayName,
          email: contactEmail,
          phone: contactPhone,
          avatarInitials: initials || user.avatarInitials,
          channel_prefs: {
            email: prefEmail,
            whatsapp: prefWhatsapp,
            sms: prefSms,
          },
        });
      }

      setAutoSaveStatus('saved');
      setLastSavedTime(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));

      if (isManual) {
        setToastMessage('Settings saved and synchronized successfully!');
        setTimeout(() => setToastMessage(null), 3000);
      }
    } catch (err: any) {
      setAutoSaveStatus('error');
      if (isManual) {
        setToastMessage(err.message || 'Failed to save settings');
        setTimeout(() => setToastMessage(null), 3000);
      }
    }
  };

  // Debounced auto-save effect
  useEffect(() => {
    if (isFirstMount.current) {
      isFirstMount.current = false;
      return;
    }

    const timer = setTimeout(() => {
      performSave(false);
    }, 750);

    return () => clearTimeout(timer);
  }, [
    operator,
    location,
    latitude,
    longitude,
    totalAcreage,
    primaryCrops,
    irrigation,
    prefEmail,
    prefWhatsapp,
    prefSms,
    contactEmail,
    contactPhone,
  ]);

  // Handle immediate manual save
  const handleSaveAll = async () => {
    await performSave(true);
  };

  // Send interactive test notification to user's email or phone
  const handleSendTestNotification = async (channel: 'email' | 'sms') => {
    if (channel === 'email' && !contactEmail) {
      setToastMessage('Please enter your contact email first.');
      setTimeout(() => setToastMessage(null), 3000);
      return;
    }
    if (channel === 'sms' && !contactPhone) {
      setToastMessage('Please enter your contact phone number first.');
      setTimeout(() => setToastMessage(null), 3000);
      return;
    }

    setTestLoading((prev) => ({ ...prev, [channel]: true }));
    setTestFeedback(null);
    try {
      // Ensure latest contact details are persisted first
      await authApi.updateProfile({
        full_name: operator,
        email: contactEmail,
        phone: contactPhone,
        channel_prefs: { email: prefEmail, whatsapp: prefWhatsapp, sms: prefSms },
      }).catch(console.warn);

      const res = await notificationsApi.sendUserTestNotification(channel);
      setTestFeedback({
        channel,
        status: (res.status as any) || 'sent',
        message: res.message || `Test ${channel.toUpperCase()} successfully dispatched!`,
        recipient: res.recipient,
        mode: res.mode,
      });

      // Refresh delivery history
      loadRecentDispatches();
    } catch (err: any) {
      setTestFeedback({
        channel,
        status: 'failed',
        message: err?.message || `Failed to dispatch test ${channel}`,
      });
    } finally {
      setTestLoading((prev) => ({ ...prev, [channel]: false }));
    }
  };

  const handleAddField = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newFieldName) return;

    const updated = await farmsApi.addField(currentFarm.id, {
      id: `f-${Date.now()}`,
      name: newFieldName,
      acreage: newFieldAcreage,
      soilType: newFieldSoil,
      currentCrop: newFieldCrop,
    });
    setCurrentFarm(updated);
    setIsAddFieldOpen(false);
    setNewFieldName('');
    setToastMessage('Field added successfully!');
    setTimeout(() => setToastMessage(null), 3000);
  };

  const handleDeleteField = (fieldId: string) => {
    const updatedFields = currentFarm.fields.filter((f) => f.id !== fieldId);
    setCurrentFarm({ ...currentFarm, fields: updatedFields });
  };

  const handleExportData = () => {
    const exportPayload = {
      farm: currentFarm,
      unitSystem,
      language,
      exportedAt: new Date().toISOString(),
    };
    const blob = new Blob([JSON.stringify(exportPayload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const safeName = (currentFarm.name || 'farm').toLowerCase().replace(/\s+/g, '_');
    a.download = `${safeName}_data.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto pb-16">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {t('nav.settings', 'Settings')}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Farmer profile, alert channels, model preferences, and farm details.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* Live Auto-save Status Pill */}
          <div className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-xl border bg-slate-50 dark:bg-slate-800/80 border-slate-200 dark:border-slate-700 shadow-sm">
            {autoSaveStatus === 'saving' && (
              <>
                <Loader2 className="w-3.5 h-3.5 text-amber-500 animate-spin" />
                <span className="text-amber-600 dark:text-amber-400 font-medium text-[11px]">Saving changes...</span>
              </>
            )}
            {autoSaveStatus === 'saved' && (
              <>
                <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                <span className="text-emerald-700 dark:text-emerald-400 font-medium text-[11px]">
                  All changes auto-saved {lastSavedTime ? `at ${lastSavedTime}` : ''}
                </span>
              </>
            )}
            {autoSaveStatus === 'error' && (
              <>
                <AlertTriangle className="w-3.5 h-3.5 text-rose-500" />
                <span className="text-rose-600 dark:text-rose-400 font-medium text-[11px]">Auto-save failed</span>
              </>
            )}
            {autoSaveStatus === 'idle' && (
              <>
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                <span className="text-slate-500 dark:text-slate-400 text-[11px]">Auto-save active</span>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={handleSaveAll}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl text-xs font-semibold bg-emerald-800 hover:bg-emerald-900 text-white shadow-md transition"
          >
            <Save className="w-4 h-4 text-emerald-300" />
            <span>{t('common.save', 'Save Changes')}</span>
          </button>
        </div>
      </div>

      {toastMessage && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 dark:bg-emerald-950/60 dark:border-emerald-800 dark:text-emerald-200 text-xs flex items-center gap-2 animate-fadeIn">
          <Check className="w-4 h-4 text-emerald-600" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* SECTION 1: FARM PROFILE & FARMER DETAILS (FARMER & ADMIN ONLY) */}
      {(user?.role === 'farmer' || user?.role === 'admin' || !user?.role) && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-5">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
            <div>
              <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider">
                Farmer Profile & Farm Details
              </h3>
              <p className="text-[11px] text-slate-400 mt-0.5">
                Edits save automatically to your profile, farm records, and notification routes.
              </p>
            </div>
            {latitude && longitude && (
              <span className="text-[11px] font-mono text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/60 px-2.5 py-0.5 rounded-full border border-emerald-200 dark:border-emerald-800 flex items-center gap-1">
                <MapPin className="w-3 h-3" />
                <span>{latitude.toFixed(4)}, {longitude.toFixed(4)}</span>
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
            <div>
              <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">
                Farmer / Operator Name
              </label>
              <input
                type="text"
                value={operator}
                onChange={(e) => setOperator(e.target.value)}
                onBlur={() => performSave(false)}
                placeholder="e.g. Ramesh Kumar"
                className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              />
              <span className="text-[10px] text-slate-400 mt-0.5 block">
                Syncs automatically across your user profile, dashboard, and case reports.
              </span>
            </div>

            <div>
              <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">
                Contact Phone (SMS Alerts)
              </label>
              <input
                type="text"
                value={contactPhone}
                onChange={(e) => setContactPhone(e.target.value)}
                onBlur={() => performSave(false)}
                placeholder="+919876543210"
                className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              />
              <span className="text-[10px] text-slate-400 mt-0.5 block">
                Mobile number used for real-time weather and emergency alerts.
              </span>
            </div>

            <div>
              <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">
                Contact Email (Reports)
              </label>
              <input
                type="email"
                value={contactEmail}
                onChange={(e) => setContactEmail(e.target.value)}
                onBlur={() => performSave(false)}
                placeholder="farmer@example.com"
                className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              />
              <span className="text-[10px] text-slate-400 mt-0.5 block">
                Receives full AI diagnostic reports and agronomist reviews.
              </span>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-slate-600 dark:text-slate-400 font-medium">
                  Field Location
                </label>
                <button
                  type="button"
                  onClick={handleDetectGpsLocation}
                  disabled={isDetectingLocation}
                  className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-400 hover:underline disabled:opacity-50"
                >
                  {isDetectingLocation ? (
                    <Loader2 className="w-3 h-3 animate-spin" />
                  ) : (
                    <Navigation className="w-3 h-3" />
                  )}
                  <span>{isDetectingLocation ? 'Detecting...' : 'Use Device GPS'}</span>
                </button>
              </div>
              <input
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                onBlur={() => performSave(false)}
                placeholder="e.g. Mandya, Karnataka or Enter coordinates"
                className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              />
              {locationStatus && (
                <p className="text-[10px] text-emerald-600 dark:text-emerald-400 mt-1">
                  {locationStatus}
                </p>
              )}
            </div>

            <div>
              <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">
                Total Acreage ({units.convertArea(totalAcreage, unitSystem).unit})
              </label>
              <input
                type="number"
                value={totalAcreage}
                onChange={(e) => setTotalAcreage(parseInt(e.target.value, 10))}
                onBlur={() => performSave(false)}
                className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">
                Primary Crops (comma separated)
              </label>
              <input
                type="text"
                value={primaryCrops}
                onChange={(e) => setPrimaryCrops(e.target.value)}
                onBlur={() => performSave(false)}
                placeholder="Corn, Tomato, Paddy"
                className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">
                Irrigation System
              </label>
              <input
                type="text"
                value={irrigation}
                onChange={(e) => setIrrigation(e.target.value)}
                onBlur={() => performSave(false)}
                placeholder="Drip, Sprinkler, Canal"
                className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Fields Management Table */}
          <div className="pt-4 border-t border-slate-100 dark:border-slate-800">
            <div className="flex items-center justify-between mb-3">
              <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                Fields ({currentFarm.fields.length})
              </span>
              <button
                type="button"
                onClick={() => setIsAddFieldOpen(true)}
                className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 dark:text-emerald-400 hover:underline"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>+ Add Field</span>
              </button>
            </div>

            <div className="rounded-lg border border-slate-200 dark:border-slate-800 overflow-hidden">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 text-[11px] font-semibold border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2.5 px-3">Field Name</th>
                    <th className="py-2.5 px-3">Acreage</th>
                    <th className="py-2.5 px-3">Soil Type</th>
                    <th className="py-2.5 px-3">Current Crop</th>
                    <th className="py-2.5 px-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-300">
                  {currentFarm.fields.map((f) => (
                    <tr key={f.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="py-2.5 px-3 font-semibold">{f.name}</td>
                      <td className="py-2.5 px-3">{units.convertArea(f.acreage, unitSystem).label}</td>
                      <td className="py-2.5 px-3 text-slate-500 dark:text-slate-400">{f.soilType}</td>
                      <td className="py-2.5 px-3">
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                          {f.currentCrop}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <button
                          type="button"
                          onClick={() => handleDeleteField(f.id)}
                          className="text-slate-400 hover:text-rose-600 transition p-1"
                          title="Delete field"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* SECTION 2: MODEL PREFERENCES (AGRONOMIST & ADMIN ONLY) */}
      {(user?.role === 'agronomist' || user?.role === 'admin') && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-5">
          <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider pb-3 border-b border-slate-100 dark:border-slate-800">
            Model Preferences & AI Guardrails
          </h3>

          <div className="space-y-4 text-xs">
            <div>
              <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">
                Default AI Model
              </label>
              <select
                value={currentModel}
                onChange={(e) => setCurrentModel(e.target.value)}
                className="w-full sm:w-80 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              >
                <option value="gemini-2.5-flash-lite">Gemini 2.5 Flash Lite (Free Tier - Default)</option>
                <option value="gemini-2.5-flash">Gemini 2.5 Flash (Free Tier)</option>
              </select>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs text-slate-700 dark:text-slate-300 mb-1">
                <span className="font-medium">Confidence threshold for auto-approval: {threshold}%</span>
              </div>
              <input
                type="range"
                min="60"
                max="95"
                value={threshold}
                onChange={(e) => setThreshold(parseInt(e.target.value, 10))}
                className="w-full sm:w-80 accent-emerald-700 h-1.5 bg-slate-200 dark:bg-slate-700 rounded-lg cursor-pointer"
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Cases below this threshold require mandatory agronomist review.
              </p>
            </div>

            {/* Require human review toggle */}
            <div className="flex items-center justify-between pt-2">
              <div>
                <span className="font-semibold text-slate-900 dark:text-white block">
                  Require human review for all cases
                </span>
                <span className="text-[11px] text-slate-400">
                  Override confidence threshold — all cases go to agronomist
                </span>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={requireHumanReviewAll}
                  onChange={(e) => setRequireHumanReviewAll(e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-emerald-600" />
              </label>
            </div>
          </div>
        </div>
      )}

      {/* SECTION 3: UNITS & LOCALIZATION */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-5">
        <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider pb-3 border-b border-slate-100 dark:border-slate-800">
          Units & Localization
        </h3>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 text-xs">
          {/* Fix #5: Metric / Imperial Toggle */}
          <div>
            <label className="block text-slate-600 dark:text-slate-400 mb-1.5 font-medium">
              Measurement Unit System
            </label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setUnitSystem('imperial')}
                className={`p-3 rounded-lg border text-left transition ${
                  unitSystem === 'imperial'
                    ? 'border-emerald-600 bg-emerald-50/50 dark:bg-emerald-950/40 text-emerald-900 dark:text-emerald-200'
                    : 'border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300'
                }`}
              >
                <div className="font-bold flex items-center justify-between">
                  <span>Imperial</span>
                  {unitSystem === 'imperial' && <Check className="w-4 h-4 text-emerald-600" />}
                </div>
                <div className="text-[11px] text-slate-400 mt-1">lb/ac, gal/ac, acres, °F, in</div>
              </button>

              <button
                type="button"
                onClick={() => setUnitSystem('metric')}
                className={`p-3 rounded-lg border text-left transition ${
                  unitSystem === 'metric'
                    ? 'border-emerald-600 bg-emerald-50/50 dark:bg-emerald-950/40 text-emerald-900 dark:text-emerald-200'
                    : 'border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300'
                }`}
              >
                <div className="font-bold flex items-center justify-between">
                  <span>Metric</span>
                  {unitSystem === 'metric' && <Check className="w-4 h-4 text-emerald-600" />}
                </div>
                <div className="text-[11px] text-slate-400 mt-1">kg/ha, L/ha, ha, °C, mm</div>
              </button>
            </div>
          </div>

          {/* Language Picker */}
          <div>
            <label className="block text-slate-600 dark:text-slate-400 mb-1.5 font-medium">
              Interface Language
            </label>
            <select
              value={language}
              onChange={(e) => {
                const newLang = e.target.value as 'en' | 'hi' | 'kn';
                setLanguage(newLang);
                authApi.updateLanguage(newLang).catch(console.warn);
              }}
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:ring-2 focus:ring-emerald-500 focus:outline-none"
            >
              <option value="en">English (US)</option>
              <option value="hi">हिंदी (Hindi)</option>
              <option value="kn">ಕನ್ನಡ (Kannada)</option>
            </select>
            <p className="text-[11px] text-slate-400 mt-1">
              Changes apply instantly across all pages and guidance reports.
            </p>
          </div>
        </div>
      </div>

      {/* SECTION: AGRONOMIST AVAILABILITY */}
      {(user?.role === 'agronomist' || user?.role === 'admin') && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-4">
          <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider pb-3 border-b border-slate-100 dark:border-slate-800 flex items-center gap-2">
            <UserCheck className="w-4 h-4 text-emerald-600" />
            <span>Case Assignment Availability</span>
          </h3>
          <div className="flex items-center justify-between text-xs">
            <div>
              <span className="font-semibold text-slate-900 dark:text-white block">
                Available for New Cases
              </span>
              <span className="text-[11px] text-slate-400">
                When enabled, the automated triage engine assigns pending farmer cases to you.
              </span>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={available}
                onChange={(e) => {
                  const val = e.target.checked;
                  setAvailable(val);
                  authApi.updateAvailability(val).catch(console.warn);
                }}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-emerald-700"></div>
            </label>
          </div>
        </div>
      )}

      {/* SECTION: CHANGE PASSWORD */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-4">
        <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider pb-3 border-b border-slate-100 dark:border-slate-800 flex items-center gap-2">
          <Lock className="w-4 h-4 text-emerald-600" />
          <span>Security & Password</span>
        </h3>

        {passwordMsg && (
          <div className="p-3 rounded-lg text-xs bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-300 border border-emerald-200">
            {passwordMsg}
          </div>
        )}

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!newPassword || newPassword.length < 6) {
              setPasswordMsg('Password must be at least 6 characters.');
              return;
            }
            if (auth?.currentUser) {
              setUpdatingPassword(true);
              try {
                await updatePassword(auth.currentUser, newPassword);
                setPasswordMsg('Password updated successfully!');
                setNewPassword('');
              } catch (err: any) {
                setPasswordMsg(err.message || 'Failed to update password');
              } finally {
                setUpdatingPassword(false);
              }
            }
          }}
          className="space-y-3 max-w-sm text-xs"
        >
          <div>
            <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">
              New Password (min 6 characters)
            </label>
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5 focus:outline-none focus:ring-2 focus:ring-emerald-700"
            />
          </div>
          <button
            type="submit"
            disabled={updatingPassword || !newPassword}
            className="px-4 py-2 rounded-lg bg-emerald-800 hover:bg-emerald-900 text-white font-semibold shadow disabled:opacity-50 transition"
          >
            {updatingPassword ? 'Updating...' : 'Change Password'}
          </button>
        </form>
      </div>

      {/* SECTION 4: NOTIFICATIONS & CHANNELS */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800 gap-2">
          <div>
            <div className="flex items-center gap-2">
              <Mail className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider">
                {t('settings.notificationChannels', 'Notification Channels & Real-time Alerts')}
              </h3>
            </div>
            <p className="text-[11px] text-slate-400 mt-0.5">
              Configure alert routes and verify that SMS texts and Email reports are actively delivering.
            </p>
          </div>

          <button
            type="button"
            onClick={loadRecentDispatches}
            disabled={loadingDispatches}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-[11px] font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
          >
            <RefreshCw className={`w-3 h-3 ${loadingDispatches ? 'animate-spin text-emerald-600' : 'text-slate-400'}`} />
            <span>Refresh Status</span>
          </button>
        </div>

        {/* Live Channel Status Badges */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-400 flex items-center justify-center font-bold">
                <Mail className="w-4 h-4" />
              </div>
              <div>
                <span className="text-xs font-semibold text-slate-900 dark:text-white block">Email Service (SMTP)</span>
                <span className="text-[10px] text-slate-500 dark:text-slate-400">
                  {channelStatus?.email?.configured
                    ? `Connected to ${channelStatus.email.provider}`
                    : 'SMTP credentials missing in backend/.env'}
                </span>
              </div>
            </div>
            <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold border ${
              channelStatus?.email?.configured
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-400 dark:border-emerald-800'
                : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-400 dark:border-amber-800'
            }`}>
              {channelStatus?.email?.configured ? '● Active' : '○ Unconfigured'}
            </span>
          </div>

          <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-blue-100 dark:bg-blue-950/60 text-blue-700 dark:text-blue-400 flex items-center justify-center font-bold">
                <Smartphone className="w-4 h-4" />
              </div>
              <div>
                <span className="text-xs font-semibold text-slate-900 dark:text-white block">SMS Cellular Service</span>
                <span className="text-[10px] text-slate-500 dark:text-slate-400">
                  {channelStatus?.sms?.configured
                    ? 'Twilio REST cellular carrier dispatch'
                    : 'Real-time Console Dispatch Mode'}
                </span>
              </div>
            </div>
            <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold border ${
              channelStatus?.sms?.configured
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-400 dark:border-emerald-800'
                : 'bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/60 dark:text-blue-400 dark:border-blue-800'
            }`}>
              {channelStatus?.sms?.configured ? '● Twilio Active' : '● Console Simulator'}
            </span>
          </div>
        </div>

        {/* Test Result Feedback Modal/Banner */}
        {testFeedback && (
          <div className={`p-4 rounded-xl border text-xs animate-fadeIn ${
            testFeedback.status === 'sent'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-900 dark:bg-emerald-950/50 dark:border-emerald-800 dark:text-emerald-200'
              : 'bg-rose-50 border-rose-200 text-rose-900 dark:bg-rose-950/50 dark:border-rose-800 dark:text-rose-200'
          }`}>
            <div className="flex items-start gap-2.5">
              {testFeedback.status === 'sent' ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
              ) : (
                <XCircle className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
              )}
              <div className="space-y-1">
                <div className="font-bold flex items-center gap-2">
                  <span>
                    {testFeedback.status === 'sent' ? 'Test Dispatched Successfully' : 'Test Dispatch Failed'}
                  </span>
                  <span className="text-[10px] px-2 py-0.5 rounded uppercase font-mono tracking-wider bg-white/60 dark:bg-black/30 border border-current">
                    {testFeedback.channel}
                  </span>
                </div>
                <p className="text-slate-700 dark:text-slate-300 text-[11px] leading-relaxed">
                  {testFeedback.message}
                </p>
                {testFeedback.status === 'sent' && (
                  <div className="text-[10px] text-slate-600 dark:text-slate-400 pt-1 font-mono">
                    {testFeedback.channel === 'email' ? (
                      <span>&rarr; Check inbox and spam folder for email sent to <strong>{testFeedback.recipient || contactEmail}</strong></span>
                    ) : testFeedback.mode === 'twilio' ? (
                      <span>&rarr; Cellular SMS delivered to <strong>{testFeedback.recipient || contactPhone}</strong></span>
                    ) : (
                      <span>&rarr; Check backend server terminal for <strong>[SMS REALTIME SENT]</strong> log to <strong>{testFeedback.recipient || contactPhone}</strong></span>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Contact Numbers and Verification Test Buttons */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/30 dark:bg-slate-800/20">
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                {t('settings.contactPhone', 'Contact Phone')}
              </label>
              <button
                type="button"
                onClick={() => handleSendTestNotification('sms')}
                disabled={testLoading.sms || !contactPhone}
                className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-400 hover:underline disabled:opacity-50"
              >
                {testLoading.sms ? (
                  <Loader2 className="w-3 h-3 animate-spin" />
                ) : (
                  <Send className="w-3 h-3" />
                )}
                <span>{testLoading.sms ? 'Sending...' : 'Send Test SMS'}</span>
              </button>
            </div>
            <input
              type="text"
              value={contactPhone}
              onChange={(e) => setContactPhone(e.target.value)}
              onBlur={() => performSave(false)}
              placeholder="+919876543210"
              className="w-full text-xs p-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-emerald-700"
            />
            <span className="text-[10px] text-slate-400 mt-0.5 block">
              Auto-saves on edit. Click "Send Test SMS" to verify reception immediately.
            </span>
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                {t('settings.contactEmail', 'Contact Email')}
              </label>
              <button
                type="button"
                onClick={() => handleSendTestNotification('email')}
                disabled={testLoading.email || !contactEmail}
                className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-400 hover:underline disabled:opacity-50"
              >
                {testLoading.email ? (
                  <Loader2 className="w-3 h-3 animate-spin" />
                ) : (
                  <Send className="w-3 h-3" />
                )}
                <span>{testLoading.email ? 'Sending...' : 'Send Test Email'}</span>
              </button>
            </div>
            <input
              type="email"
              value={contactEmail}
              onChange={(e) => setContactEmail(e.target.value)}
              onBlur={() => performSave(false)}
              placeholder="farmer@example.com"
              className="w-full text-xs p-2.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-emerald-700"
            />
            <span className="text-[10px] text-slate-400 mt-0.5 block">
              Auto-saves on edit. Click "Send Test Email" to test SMTP delivery.
            </span>
          </div>
        </div>

        {/* Channel Toggles */}
        <div className="space-y-3 text-xs divide-y divide-slate-100 dark:divide-slate-800">
          {/* Email Channel */}
          <div className="flex items-start justify-between pt-2 gap-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="font-semibold text-slate-900 dark:text-white block">
                  {t('settings.emailChannel', 'Email Notifications')}
                </span>
                <span className={`text-[10px] font-semibold px-2 py-0.2 rounded-full border ${
                  prefEmail
                    ? 'text-emerald-700 bg-emerald-50 border-emerald-200 dark:bg-emerald-950 dark:text-emerald-300'
                    : 'text-slate-400 bg-slate-100 border-slate-200 dark:bg-slate-800'
                }`}>
                  {prefEmail ? 'Active' : 'Disabled'}
                </span>
              </div>
              <span className="text-[11px] text-slate-400">
                {t('settings.emailDesc', 'Receive localized HTML report and direct case links via SMTP email')}
              </span>
            </div>
            <input
              type="checkbox"
              checked={prefEmail}
              onChange={(e) => {
                setPrefEmail(e.target.checked);
              }}
              className="w-4 h-4 accent-emerald-600 rounded mt-0.5 cursor-pointer"
            />
          </div>

          {/* SMS Channel */}
          <div className="flex items-start justify-between pt-3 gap-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="font-semibold text-slate-900 dark:text-white block">
                  {t('settings.smsChannel', 'SMS Text Alerts')}
                </span>
                <span className={`text-[10px] font-semibold px-2 py-0.2 rounded-full border ${
                  prefSms
                    ? 'text-emerald-700 bg-emerald-50 border-emerald-200 dark:bg-emerald-950 dark:text-emerald-300'
                    : 'text-slate-400 bg-slate-100 border-slate-200 dark:bg-slate-800'
                }`}>
                  {prefSms ? 'Active' : 'Disabled'}
                </span>
              </div>
              <span className="text-[11px] text-slate-400">
                {t('settings.smsDesc', 'Standard cellular SMS text messages')}
              </span>
              <p className="text-[10px] text-emerald-600 dark:text-emerald-400 font-medium pt-0.5">
                Real-time SMS alerts enabled for extreme weather conditions and rain predicted in the next 48 hours.
              </p>
            </div>
            <input
              type="checkbox"
              checked={prefSms}
              onChange={(e) => {
                setPrefSms(e.target.checked);
              }}
              className="w-4 h-4 accent-emerald-600 rounded mt-0.5 cursor-pointer"
            />
          </div>

          {/* WhatsApp Channel */}
          <div className="flex items-start justify-between pt-3 gap-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="font-semibold text-slate-900 dark:text-white block">
                  {t('settings.whatsappChannel', 'WhatsApp Alerts')}
                </span>
                <span className={`text-[10px] font-semibold px-2 py-0.2 rounded-full border ${
                  prefWhatsapp
                    ? 'text-emerald-700 bg-emerald-50 border-emerald-200 dark:bg-emerald-950 dark:text-emerald-300'
                    : 'text-slate-400 bg-slate-100 border-slate-200 dark:bg-slate-800'
                }`}>
                  {prefWhatsapp ? 'Active' : 'Disabled'}
                </span>
              </div>
              <span className="text-[11px] text-slate-400">
                {t('settings.whatsappDesc', 'Direct mobile messaging for high-priority case decisions and guidance')}
              </span>
              <p className="text-[10px] text-amber-600 dark:text-amber-400 font-medium pt-1">
                {t('settings.whatsappSandboxHint', 'Note: Twilio WhatsApp sandbox requires sending "join <keyword>" to the sandbox number before messages can be received.')}
              </p>
            </div>
            <input
              type="checkbox"
              checked={prefWhatsapp}
              onChange={(e) => {
                setPrefWhatsapp(e.target.checked);
              }}
              className="w-4 h-4 accent-emerald-600 rounded mt-0.5 cursor-pointer"
            />
          </div>
        </div>

        {/* Live Delivery Status History Feed */}
        <div className="pt-4 border-t border-slate-100 dark:border-slate-800">
          <div className="flex items-center justify-between mb-3">
            <span className="text-[11px] font-bold text-slate-600 dark:text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5 text-emerald-600" />
              <span>Recent Dispatch Log & Delivery Verification</span>
            </span>
            <span className="text-[10px] text-slate-400">Shows real-time message status from database</span>
          </div>

          {recentDispatches.length === 0 ? (
            <div className="p-4 rounded-lg bg-slate-50 dark:bg-slate-800/40 text-center text-xs text-slate-500">
              No recent notifications dispatched yet. Click "Send Test SMS" or "Send Test Email" above to test your alerts.
            </div>
          ) : (
            <div className="rounded-lg border border-slate-200 dark:border-slate-800 overflow-hidden">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 text-[11px] font-semibold border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2.5 px-3">Message Title / Event</th>
                    <th className="py-2.5 px-3">Channel</th>
                    <th className="py-2.5 px-3">Delivery Status</th>
                    <th className="py-2.5 px-3 text-right">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-300">
                  {recentDispatches.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="py-2 px-3 font-medium">
                        <div className="truncate max-w-[220px]" title={item.title}>
                          {item.title}
                        </div>
                      </td>
                      <td className="py-2 px-3">
                        <span className="capitalize text-[11px] font-mono text-slate-600 dark:text-slate-400">
                          {item.channel || 'in_app'}
                        </span>
                      </td>
                      <td className="py-2 px-3">
                        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                          item.status === 'sent' || item.status === 'read'
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                            : item.status === 'failed'
                            ? 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300'
                            : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                        }`}>
                          <span className={`w-1.5 h-1.5 rounded-full ${
                            item.status === 'sent' || item.status === 'read'
                              ? 'bg-emerald-500'
                              : item.status === 'failed'
                              ? 'bg-rose-500'
                              : 'bg-amber-500'
                          }`} />
                          <span className="capitalize">{item.status || 'sent'}</span>
                        </span>
                      </td>
                      <td className="py-2 px-3 text-right text-slate-400 text-[11px]">
                        {item.time}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Verification Explainer Box */}
        <div className="p-4 rounded-xl border border-emerald-100 dark:border-emerald-900/40 bg-emerald-50/40 dark:bg-emerald-950/20 text-xs space-y-2">
          <div className="flex items-center gap-2 font-bold text-emerald-900 dark:text-emerald-300">
            <Info className="w-4 h-4 text-emerald-600" />
            <span>How to know if SMS &amp; Email are working:</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-[11px] text-slate-600 dark:text-slate-400 leading-relaxed pt-1">
            <div className="space-y-1">
              <strong className="text-slate-800 dark:text-slate-200 block">1. Email Verification:</strong>
              <p>
                Emails are sent directly via Gmail SMTP (<strong>smtp.gmail.com</strong>). When you trigger a test email, check your inbox and Spam/Junk folder. You will receive an official formatted AgriAdvisor AI Diagnostic report.
              </p>
            </div>
            <div className="space-y-1">
              <strong className="text-slate-800 dark:text-slate-200 block">2. SMS Verification:</strong>
              <p>
                When Twilio is configured, real cellular texts are transmitted to your mobile. In development or local testing mode without Twilio credentials, AgriAdvisor's <strong>Real-time Cellular Simulator</strong> logs each SMS dispatch directly to your running backend terminal: <code className="bg-slate-200 dark:bg-slate-800 px-1 py-0.5 rounded text-[10px] font-mono">[SMS REALTIME SENT] To: +91...</code>
              </p>
            </div>
          </div>
        </div>

        {/* Bottom Save Button (mirrors top save button) */}
        <div className="pt-2 flex items-center justify-between border-t border-slate-100 dark:border-slate-800">
          <span className="text-[11px] text-slate-400">
            All details and channel preferences sync automatically upon editing.
          </span>
          <button
            type="button"
            onClick={handleSaveAll}
            className="px-4 py-2 rounded-lg bg-emerald-800 hover:bg-emerald-900 text-white font-semibold text-xs shadow disabled:opacity-50 transition flex items-center gap-1.5"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{t('settings.saveChannels', 'Save All Changes')}</span>
          </button>
        </div>
      </div>

      {/* SECTION 5: DATA & PRIVACY */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-4">
        <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider pb-3 border-b border-slate-100 dark:border-slate-800">
          Data & Privacy
        </h3>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div>
            <span className="text-slate-400 block text-[11px]">Data Residency</span>
            <span className="font-semibold text-slate-800 dark:text-slate-200">United States (Iowa Region)</span>
          </div>

          <div>
            <span className="text-slate-400 block text-[11px]">Audit Trail Retention</span>
            <span className="font-semibold text-slate-800 dark:text-slate-200">2 years (SOC2 / GDPR compliant)</span>
          </div>
        </div>

        <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={handleExportData}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-800 dark:text-slate-200 shadow-sm transition"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export Farm Data</span>
          </button>
        </div>
      </div>

      {/* SECTION: DEMO DATA (Admin Only, shown only when demo is enabled) */}
      {user?.role === 'admin' && demoStatus?.enabled && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100 dark:border-slate-800">
            <div className="flex items-center gap-2">
              <Database className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider">
                {t('settings.demoTitle', 'Demo Data Management')}
              </h3>
            </div>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
              {t('settings.demoEnabled', 'Demo Loader Active')}
            </span>
          </div>

          <p className="text-xs text-slate-500 dark:text-slate-400">
            {t('settings.demoDesc', 'Seed synthetic cases, farmers, agronomists, outbreaks, and alerts for testing without real farm impact.')}
          </p>

          {/* Counts pill display */}
          {demoStatus.has_demo_data && (
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800">
              <span className="text-[11px] font-semibold text-slate-700 dark:text-slate-300 block mb-2">
                {t('settings.demoActiveRecords', 'Active demo records in database')}:
              </span>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                <div className="bg-white dark:bg-slate-800 p-2 rounded border border-slate-100 dark:border-slate-700">
                  <span className="text-slate-400 text-[10px] block">Cases</span>
                  <span className="font-bold text-slate-800 dark:text-slate-100">{demoStatus.counts.cases}</span>
                </div>
                <div className="bg-white dark:bg-slate-800 p-2 rounded border border-slate-100 dark:border-slate-700">
                  <span className="text-slate-400 text-[10px] block">Farmers / Agronomists</span>
                  <span className="font-bold text-slate-800 dark:text-slate-100">{demoStatus.counts.users}</span>
                </div>
                <div className="bg-white dark:bg-slate-800 p-2 rounded border border-slate-100 dark:border-slate-700">
                  <span className="text-slate-400 text-[10px] block">Farms</span>
                  <span className="font-bold text-slate-800 dark:text-slate-100">{demoStatus.counts.farms}</span>
                </div>
                <div className="bg-white dark:bg-slate-800 p-2 rounded border border-slate-100 dark:border-slate-700">
                  <span className="text-slate-400 text-[10px] block">Weather Alerts</span>
                  <span className="font-bold text-slate-800 dark:text-slate-100">{demoStatus.counts.weather_alerts}</span>
                </div>
                <div className="bg-white dark:bg-slate-800 p-2 rounded border border-slate-100 dark:border-slate-700">
                  <span className="text-slate-400 text-[10px] block">Notifications</span>
                  <span className="font-bold text-slate-800 dark:text-slate-100">{demoStatus.counts.notifications}</span>
                </div>
                <div className="bg-white dark:bg-slate-800 p-2 rounded border border-slate-100 dark:border-slate-700">
                  <span className="text-slate-400 text-[10px] block">Outbreaks</span>
                  <span className="font-bold text-slate-800 dark:text-slate-100">{demoStatus.counts.outbreaks}</span>
                </div>
                <div className="bg-white dark:bg-slate-800 p-2 rounded border border-slate-100 dark:border-slate-700">
                  <span className="text-slate-400 text-[10px] block">Eval Runs</span>
                  <span className="font-bold text-slate-800 dark:text-slate-100">{demoStatus.counts.eval_runs}</span>
                </div>
              </div>
            </div>
          )}

          {/* Result summary banner */}
          {demoResult && (
            <div className={`p-3 rounded-xl text-xs border ${
              demoResult.isError
                ? 'bg-rose-50 border-rose-200 text-rose-900 dark:bg-rose-950/60 dark:border-rose-900 dark:text-rose-200'
                : 'bg-emerald-50 border-emerald-200 text-emerald-900 dark:bg-emerald-950/60 dark:border-emerald-800 dark:text-emerald-200'
            }`}>
              <div className="flex items-center gap-2 font-semibold">
                {demoResult.isError ? (
                  <AlertTriangle className="w-4 h-4 text-rose-600" />
                ) : (
                  <Check className="w-4 h-4 text-emerald-600" />
                )}
                <span>{demoResult.message}</span>
              </div>
              {demoResult.counts && Object.keys(demoResult.counts).length > 0 && (
                <div className="mt-2 pt-2 border-t border-emerald-100 dark:border-emerald-900/40 flex flex-wrap gap-2 text-[11px]">
                  {Object.entries(demoResult.counts).map(([k, v]) => (
                    <span key={k} className="px-2 py-0.5 rounded bg-emerald-100/70 dark:bg-emerald-900/50">
                      <strong>{k}:</strong> {v}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Action buttons */}
          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              type="button"
              disabled={isDemoActionLoading}
              onClick={() => setShowLoadModal(true)}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-emerald-800 hover:bg-emerald-900 text-white shadow transition disabled:opacity-50"
            >
              {isDemoActionLoading ? (
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Database className="w-3.5 h-3.5 text-emerald-300" />
              )}
              <span>{isDemoActionLoading ? t('settings.loadingDemo', 'Loading Demo Data...') : t('settings.loadDemoBtn', 'Load demo data')}</span>
            </button>

            <button
              type="button"
              disabled={isDemoActionLoading || !demoStatus?.has_demo_data}
              onClick={() => setShowResetModal(true)}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-900 hover:bg-rose-50 dark:hover:bg-rose-950/50 transition disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>{t('settings.removeDemoBtn', 'Remove demo data')}</span>
            </button>
          </div>
        </div>
      )}


      {/* Add Field Modal */}
      {isAddFieldOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-2xl p-6 max-w-md w-full space-y-4">
            <h3 className="font-bold text-base text-slate-900 dark:text-white">Add New Field</h3>
            <form onSubmit={handleAddField} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">Field Name</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. East 60 - Creek Lot"
                  value={newFieldName}
                  onChange={(e) => setNewFieldName(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5"
                />
              </div>

              <div>
                <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">Acreage</label>
                <input
                  type="number"
                  required
                  value={newFieldAcreage}
                  onChange={(e) => setNewFieldAcreage(parseInt(e.target.value, 10))}
                  className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5"
                />
              </div>

              <div>
                <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">Soil Type</label>
                <input
                  type="text"
                  value={newFieldSoil}
                  onChange={(e) => setNewFieldSoil(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5"
                />
              </div>

              <div>
                <label className="block text-slate-600 dark:text-slate-400 mb-1 font-medium">Current Crop</label>
                <input
                  type="text"
                  value={newFieldCrop}
                  onChange={(e) => setNewFieldCrop(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white p-2.5"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsAddFieldOpen(false)}
                  className="px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-lg bg-emerald-800 text-white font-semibold"
                >
                  Save Field
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Load Demo Data Confirmation Modal */}
      {showLoadModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-fadeIn">
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-2xl p-6 max-w-md w-full space-y-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 flex items-center justify-center text-emerald-700 dark:text-emerald-400">
                <Database className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-bold text-sm text-slate-900 dark:text-white">
                  {t('settings.confirmLoadTitle', 'Load Demo Data?')}
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Safe idempotent generation
                </p>
              </div>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              {t('settings.confirmLoadDesc', 'This will seed 30 cases across 8 farmers, 4 agronomists, weather alerts, and outbreak clusters. Production data will remain untouched.')}
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowLoadModal(false)}
                className="px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                {t('settings.cancelBtn', 'Cancel')}
              </button>
              <button
                type="button"
                onClick={handleLoadDemo}
                className="px-4 py-2 rounded-lg bg-emerald-800 hover:bg-emerald-900 text-xs font-semibold text-white shadow"
              >
                {t('settings.confirmBtn', 'Confirm')}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Remove Demo Data Confirmation Modal */}
      {showResetModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-fadeIn">
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-2xl p-6 max-w-md w-full space-y-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 flex items-center justify-center text-rose-600 dark:text-rose-400">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-bold text-sm text-slate-900 dark:text-white">
                  {t('settings.confirmRemoveTitle', 'Remove Demo Data?')}
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Dependency-ordered deletion
                </p>
              </div>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              {t('settings.confirmRemoveDesc', 'This will delete all demo cases, users, farms, alerts, and evaluation runs tagged as demo data. This action is irreversible.')}
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowResetModal(false)}
                className="px-4 py-2 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                {t('settings.cancelBtn', 'Cancel')}
              </button>
              <button
                type="button"
                onClick={handleResetDemo}
                className="px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-xs font-semibold text-white shadow"
              >
                {t('settings.confirmBtn', 'Confirm')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

