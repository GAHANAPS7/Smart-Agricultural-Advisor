import React, { useState, useEffect } from 'react';
import { 
  MapPin, 
  Navigation, 
  Search, 
  CheckCircle2, 
  AlertCircle, 
  X, 
  Loader2, 
  Sparkles,
  Settings as SettingsIcon 
} from 'lucide-react';
import { casesApi } from '@/api/casesApi';
import { farmsApi } from '@/api/farmsApi';
import { useAppStore } from '@/store/useAppStore';

interface FirstTimeLocationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onLocationSaved?: (loc: { lat: number; lng: number; name: string }) => void;
}

export const FirstTimeLocationModal: React.FC<FirstTimeLocationModalProps> = ({
  isOpen,
  onClose,
  onLocationSaved,
}) => {
  const { currentFarm, setCurrentFarm, user } = useAppStore();

  const [mode, setMode] = useState<'prompt' | 'manual'>('prompt');
  const [detecting, setDetecting] = useState(false);
  const [manualQuery, setManualQuery] = useState('');
  const [searching, setSearching] = useState(false);
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Automatically request GPS fix on first open
  useEffect(() => {
    if (isOpen && mode === 'prompt') {
      handleUseDeviceLocation();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const saveLocation = async (lat: number, lng: number, placeName: string) => {
    setSaving(true);
    setErrorMessage(null);
    try {
      // 1. Update primary farm
      const farmId = currentFarm?.id || '1';
      const updatedFarm = await farmsApi.updateFarm(farmId, {
        location: placeName,
        latitude: lat,
        longitude: lng,
      });
      setCurrentFarm(updatedFarm);

      // 2. Update default field coordinates if field exists
      const fieldId = currentFarm?.fields?.[0]?.id || 1;
      try {
        await casesApi.updateFieldLocation(fieldId, {
          lat,
          lng,
          source: 'gps',
        });
      } catch (fErr) {
        console.warn('Field location sync on first-time setup:', fErr);
      }

      // 3. Mark in localStorage that farmer location is configured
      localStorage.setItem(`farmer_loc_configured_${user?.id || 'default'}`, 'true');
      setStatusMessage(`Location set to ${placeName}! Real-time weather and agronomic forecasting active.`);

      if (onLocationSaved) {
        onLocationSaved({ lat, lng, name: placeName });
      }

      setTimeout(() => {
        onClose();
      }, 1800);
    } catch (err: any) {
      setErrorMessage(err?.message || 'Failed to save location.');
    } finally {
      setSaving(false);
    }
  };

  const handleUseDeviceLocation = () => {
    if (!navigator.geolocation) {
      setMode('manual');
      setErrorMessage('Geolocation is not supported by your device. Please enter manually below.');
      return;
    }

    setDetecting(true);
    setErrorMessage(null);

    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const { latitude, longitude } = pos.coords;
        let placeName = 'Detected Device Location';
        try {
          const places = await casesApi.geocode(`${latitude.toFixed(2)}, ${longitude.toFixed(2)}`);
          if (places && places[0] && places[0].display_name) {
            placeName = places[0].display_name;
          }
        } catch {
          placeName = `Location (${latitude.toFixed(2)}°N, ${longitude.toFixed(2)}°E)`;
        }

        setDetecting(false);
        await saveLocation(latitude, longitude, placeName);
      },
      (err) => {
        setDetecting(false);
        console.warn('Geolocation prompt error or denied:', err);
        setMode('manual');
        if (err.code === err.PERMISSION_DENIED) {
          setErrorMessage('Location permission was denied. Please enter your town or village manually.');
        } else {
          setErrorMessage('Could not acquire device GPS. Please enter your location manually.');
        }
      },
      { enableHighAccuracy: true, timeout: 12000 }
    );
  };

  const handleManualSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const q = manualQuery.trim();
    if (q.length < 2) return;

    setSearching(true);
    setErrorMessage(null);
    try {
      const results = await casesApi.geocode(q);
      setSearchResults(results || []);
      if (!results || results.length === 0) {
        setErrorMessage('No matching places found. Try another town or district name.');
      }
    } catch (err: any) {
      setErrorMessage('Geocoding search temporarily unavailable. Please try again.');
    } finally {
      setSearching(false);
    }
  };

  const handleSelectPlace = async (place: any) => {
    const displayName = place.display_name || `${place.name}, ${place.admin1 || ''}`;
    await saveLocation(place.latitude, place.longitude, displayName);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-md w-full p-6 sm:p-7 shadow-2xl relative space-y-5">
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 p-1 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
          aria-label="Close"
        >
          <X className="w-4 h-4" />
        </button>

        {/* Modal Header */}
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-2xl bg-emerald-800 text-white flex items-center justify-center shadow-md flex-shrink-0">
            <MapPin className="w-6 h-6 text-emerald-300" />
          </div>
          <div>
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Set Your Farm Location
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Required for live weather forecasts, rain alerts, and localized crop diagnosis.
            </p>
          </div>
        </div>

        {/* Success Banner */}
        {statusMessage && (
          <div className="p-3.5 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-800 dark:text-emerald-300 flex items-center gap-2.5">
            <CheckCircle2 className="w-4 h-4 flex-shrink-0 text-emerald-600" />
            <span>{statusMessage}</span>
          </div>
        )}

        {/* Error Banner */}
        {errorMessage && (
          <div className="p-3.5 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 text-xs text-rose-700 dark:text-rose-300 flex items-center gap-2.5">
            <AlertCircle className="w-4 h-4 flex-shrink-0 text-rose-600" />
            <span>{errorMessage}</span>
          </div>
        )}

        {mode === 'prompt' && !statusMessage && (
          <div className="space-y-4">
            <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 text-xs space-y-2">
              <div className="flex items-center gap-2 font-semibold text-slate-800 dark:text-slate-200">
                <Sparkles className="w-4 h-4 text-emerald-600" />
                <span>Automatic Device Geolocation</span>
              </div>
              <p className="text-slate-500 dark:text-slate-400 leading-relaxed text-[11px]">
                We can automatically detect your field coordinates via your phone or browser GPS to provide real-time weather and 48h rain warnings.
              </p>
            </div>

            <button
              type="button"
              disabled={detecting || saving}
              onClick={handleUseDeviceLocation}
              className="w-full py-3 rounded-2xl bg-emerald-800 hover:bg-emerald-900 text-white font-bold text-xs shadow-md transition flex items-center justify-center gap-2 disabled:opacity-60 cursor-pointer"
            >
              {detecting || saving ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Acquiring Device Location...</span>
                </>
              ) : (
                <>
                  <Navigation className="w-4 h-4 text-emerald-300" />
                  <span>Use My Current Device Location (GPS)</span>
                </>
              )}
            </button>

            <div className="text-center">
              <button
                type="button"
                onClick={() => setMode('manual')}
                className="text-xs font-semibold text-emerald-700 dark:text-emerald-400 hover:underline"
              >
                Or enter town / village manually
              </button>
            </div>
          </div>
        )}

        {mode === 'manual' && !statusMessage && (
          <div className="space-y-3.5 text-xs">
            <form onSubmit={handleManualSearch} className="flex gap-2">
              <div className="relative flex-1">
                <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                <input
                  type="text"
                  value={manualQuery}
                  onChange={(e) => setManualQuery(e.target.value)}
                  placeholder="Enter town, village, or district..."
                  className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-emerald-500"
                />
              </div>
              <button
                type="submit"
                disabled={searching || saving}
                className="px-3.5 py-2 rounded-xl bg-emerald-800 hover:bg-emerald-900 text-white font-semibold transition disabled:opacity-50"
              >
                {searching ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Search'}
              </button>
            </form>

            {/* Results List */}
            {searchResults.length > 0 && (
              <div className="max-h-48 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-850">
                {searchResults.map((place, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => handleSelectPlace(place)}
                    className="w-full p-2.5 text-left hover:bg-emerald-50 dark:hover:bg-emerald-950/40 flex items-center justify-between text-xs transition"
                  >
                    <div>
                      <span className="font-semibold text-slate-800 dark:text-slate-200 block">
                        {place.name}
                      </span>
                      <span className="text-[10px] text-slate-400">
                        {place.admin1 ? `${place.admin1}, ` : ''}{place.country || ''}
                      </span>
                    </div>
                    <span className="text-[10px] text-emerald-700 dark:text-emerald-400 font-bold">
                      Select
                    </span>
                  </button>
                ))}
              </div>
            )}

            <div className="pt-1 flex items-center justify-between text-[11px] text-slate-400">
              <button
                type="button"
                onClick={() => setMode('prompt')}
                className="text-emerald-700 dark:text-emerald-400 hover:underline font-semibold"
              >
                ← Back to device GPS
              </button>
              <span>Saved coordinates update live weather</span>
            </div>
          </div>
        )}

        <div className="pt-2 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-[11px] text-slate-400">
          <span className="flex items-center gap-1">
            <SettingsIcon className="w-3.5 h-3.5" />
            <span>You can edit this anytime in Settings.</span>
          </span>
          <button
            type="button"
            onClick={onClose}
            className="hover:underline text-slate-500 dark:text-slate-400"
          >
            Skip for now
          </button>
        </div>
      </div>
    </div>
  );
};
