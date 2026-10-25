import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import {
  HelpCircle,
  Edit2,
  CheckCircle,
  AlertCircle,
  Download,
  BarChart3,
  List,
  MessageSquare,
  Search,
  Sparkles,
  Loader2,
  ToggleLeft,
  ToggleRight,
  X,
  Globe,
  Save,
} from 'lucide-react';

import {
  faqApi,
  type AdminFAQItem,
  type FAQInsightsResponse,
} from '@/api/faqApi';

export const AdminFaqPage: React.FC = () => {
  const { t } = useTranslation();

  const [activeTab, setActiveTab] = useState<'faqs' | 'unanswered' | 'insights'>('faqs');
  const [faqs, setFaqs] = useState<AdminFAQItem[]>([]);
  const [insights, setInsights] = useState<FAQInsightsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [searchFilter, setSearchFilter] = useState('');

  // Edit Modal State
  const [editingFaq, setEditingFaq] = useState<AdminFAQItem | null>(null);
  const [editForm, setEditForm] = useState<{
    category_name: string;
    q_en: string;
    q_hi: string;
    q_kn: string;
    a_en: string;
    a_hi: string;
    a_kn: string;
    p_en: string;
    p_hi: string;
    p_kn: string;
    r_hi: string;
    r_kn: string;
    k_en: string;
    k_hi: string;
    k_kn: string;
  }>({
    category_name: '',
    q_en: '',
    q_hi: '',
    q_kn: '',
    a_en: '',
    a_hi: '',
    a_kn: '',
    p_en: '',
    p_hi: '',
    p_kn: '',
    r_hi: '',
    r_kn: '',
    k_en: '',
    k_hi: '',
    k_kn: '',
  });
  const [modalLang, setModalLang] = useState<'en' | 'hi' | 'kn'>('en');
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  // Load data
  const loadFaqsAndInsights = async () => {
    setLoading(true);
    try {
      const [faqData, insightData] = await Promise.all([
        faqApi.adminListFaqs(),
        faqApi.adminGetInsights(30),
      ]);
      setFaqs(faqData);
      setInsights(insightData);
    } catch (err) {
      console.error('Failed to load admin FAQ data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFaqsAndInsights();
  }, []);

  // Toggle active
  const handleToggleActive = async (id: string) => {
    try {
      const res = await faqApi.adminToggleActive(id);
      setFaqs((prev) =>
        prev.map((f) => (f.id === id ? { ...f, active: res.active } : f))
      );
    } catch (err) {
      console.error('Failed to toggle active:', err);
    }
  };

  // Open Edit Modal
  const openEditModal = (faq: AdminFAQItem) => {
    setEditingFaq(faq);
    setSaveError(null);
    setEditForm({
      category_name: faq.category_name || '',
      q_en: faq.q.en || '',
      q_hi: faq.q.hi || '',
      q_kn: faq.q.kn || '',
      a_en: faq.a.en || '',
      a_hi: faq.a.hi || '',
      a_kn: faq.a.kn || '',
      p_en: (faq.paraphrases?.en || []).join(', '),
      p_hi: (faq.paraphrases?.hi || []).join(', '),
      p_kn: (faq.paraphrases?.kn || []).join(', '),
      r_hi: (faq.romanized?.hi || []).join(', '),
      r_kn: (faq.romanized?.kn || []).join(', '),
      k_en: (faq.keywords?.en || []).join(', '),
      k_hi: (faq.keywords?.hi || []).join(', '),
      k_kn: (faq.keywords?.kn || []).join(', '),
    });
  };

  // Save Edit Modal
  const handleSaveEdit = async () => {
    if (!editingFaq) return;
    setIsSaving(true);
    setSaveError(null);

    // Validation
    if (!editForm.q_en.trim() || !editForm.a_en.trim()) {
      setSaveError('English question and answer are required.');
      setIsSaving(false);
      return;
    }

    const payload = {
      category_name: editForm.category_name,
      q: {
        en: editForm.q_en.trim(),
        hi: editForm.q_hi.trim(),
        kn: editForm.q_kn.trim(),
      },
      a: {
        en: editForm.a_en.trim(),
        hi: editForm.a_hi.trim(),
        kn: editForm.a_kn.trim(),
      },
      paraphrases: {
        en: editForm.p_en.split(',').map((s) => s.trim()).filter(Boolean),
        hi: editForm.p_hi.split(',').map((s) => s.trim()).filter(Boolean),
        kn: editForm.p_kn.split(',').map((s) => s.trim()).filter(Boolean),
      },
      romanized: {
        hi: editForm.r_hi.split(',').map((s) => s.trim()).filter(Boolean),
        kn: editForm.r_kn.split(',').map((s) => s.trim()).filter(Boolean),
      },
      keywords: {
        en: editForm.k_en.split(',').map((s) => s.trim()).filter(Boolean),
        hi: editForm.k_hi.split(',').map((s) => s.trim()).filter(Boolean),
        kn: editForm.k_kn.split(',').map((s) => s.trim()).filter(Boolean),
      },
    };

    try {
      await faqApi.adminUpdateFaq(editingFaq.id, payload as any);
      setEditingFaq(null);
      await loadFaqsAndInsights();
    } catch (err: any) {
      setSaveError(err.message || 'Failed to save FAQ.');
    } finally {
      setIsSaving(false);
    }
  };

  // Filter FAQs
  const filteredFaqs = faqs.filter((f) => {
    if (!searchFilter.trim()) return true;
    const term = searchFilter.toLowerCase();
    return (
      f.id.toLowerCase().includes(term) ||
      f.category_name.toLowerCase().includes(term) ||
      (f.q.en || '').toLowerCase().includes(term) ||
      (f.q.hi || '').toLowerCase().includes(term) ||
      (f.q.kn || '').toLowerCase().includes(term)
    );
  });

  return (
    <div className="max-w-7xl mx-auto space-y-6 py-2">
      {/* Header */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 shadow-sm border border-slate-200 dark:border-slate-800 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 text-emerald-800 dark:text-emerald-400 font-semibold text-sm uppercase tracking-wider mb-1">
            <HelpCircle className="w-5 h-5 text-emerald-800 dark:text-emerald-400" />
            <span>{t('adminFaq.title', 'FAQ Manager')}</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
            {t('adminFaq.title', 'FAQ Manager')}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            {t(
              'adminFaq.subtitle',
              'Curate farmer FAQ entries, review translations, and track unanswered queries.'
            )}
          </p>
        </div>

        {/* Tab switcher */}
        <div className="flex items-center gap-2 bg-slate-100 dark:bg-slate-800 p-1.5 rounded-xl border border-slate-200 dark:border-slate-700">
          <button
            type="button"
            onClick={() => setActiveTab('faqs')}
            className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-semibold transition ${
              activeTab === 'faqs'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-700 dark:text-slate-300 hover:bg-white/60 dark:hover:bg-slate-700'
            }`}
          >
            <List className="w-4 h-4" />
            <span>{t('adminFaq.tabs.faqs', 'FAQs')}</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('unanswered')}
            className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-semibold transition ${
              activeTab === 'unanswered'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-700 dark:text-slate-300 hover:bg-white/60 dark:hover:bg-slate-700'
            }`}
          >
            <MessageSquare className="w-4 h-4" />
            <span>{t('adminFaq.tabs.unanswered', 'Unanswered')}</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('insights')}
            className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-semibold transition ${
              activeTab === 'insights'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-700 dark:text-slate-300 hover:bg-white/60 dark:hover:bg-slate-700'
            }`}
          >
            <BarChart3 className="w-4 h-4" />
            <span>{t('adminFaq.tabs.insights', 'Insights')}</span>
          </button>
        </div>
      </div>

      {/* Loading state */}
      {loading && (
        <div className="p-12 text-center text-slate-500 flex flex-col items-center justify-center gap-3">
          <Loader2 className="w-8 h-8 animate-spin text-emerald-800 dark:text-emerald-400" />
          <span>Loading FAQ data...</span>
        </div>
      )}

      {/* Tab 1: FAQs Table */}
      {!loading && activeTab === 'faqs' && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-800 overflow-hidden">
          {/* Search bar */}
          <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-4">
            <div className="relative w-full max-w-sm">
              <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchFilter}
                onChange={(e) => setSearchFilter(e.target.value)}
                placeholder="Search FAQs by ID, question, or category..."
                className="w-full pl-9 pr-4 py-1.5 text-sm rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white"
              />
            </div>
            <span className="text-xs font-semibold text-slate-500">
              Total: {filteredFaqs.length} entries
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-700 dark:text-slate-300 text-xs font-bold uppercase tracking-wider border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="py-3 px-4">ID</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4">Question (English)</th>
                  <th className="py-3 px-4">Reviewed Status</th>
                  <th className="py-3 px-4 text-center">Active</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-800 dark:text-slate-200">
                {filteredFaqs.map((faq) => (
                  <tr key={faq.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/40 transition">
                    <td className="py-3.5 px-4 font-mono text-xs font-bold text-slate-600 dark:text-slate-400">
                      {faq.id}
                    </td>
                    <td className="py-3.5 px-4 font-semibold text-xs text-emerald-800 dark:text-emerald-400">
                      {faq.category_name}
                    </td>
                    <td className="py-3.5 px-4 font-medium text-sm max-w-md truncate">
                      {faq.q.en}
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-1.5">
                        {/* EN badge */}
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            faq.reviewed?.en
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                              : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                          }`}
                        >
                          EN {faq.reviewed?.en ? '✓' : 'auto'}
                        </span>
                        {/* HI badge */}
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            faq.reviewed?.hi
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                              : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                          }`}
                        >
                          HI {faq.reviewed?.hi ? '✓' : 'auto'}
                        </span>
                        {/* KN badge */}
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            faq.reviewed?.kn
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                              : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                          }`}
                        >
                          KN {faq.reviewed?.kn ? '✓' : 'auto'}
                        </span>
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-center">
                      <button
                        type="button"
                        onClick={() => handleToggleActive(faq.id)}
                        title={faq.active ? 'Click to deactivate' : 'Click to activate'}
                        className="p-1 rounded text-slate-400 hover:text-slate-600 transition"
                      >
                        {faq.active ? (
                          <ToggleRight className="w-6 h-6 text-emerald-800 dark:text-emerald-400" />
                        ) : (
                          <ToggleLeft className="w-6 h-6 text-slate-400" />
                        )}
                      </button>
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <button
                        type="button"
                        onClick={() => openEditModal(faq)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 font-semibold text-xs transition"
                      >
                        <Edit2 className="w-3.5 h-3.5" />
                        <span>Edit</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 2: Unanswered Queries */}
      {!loading && activeTab === 'unanswered' && insights && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 shadow-sm border border-slate-200 dark:border-slate-800 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-4">
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                {t('adminFaq.unanswered.title', 'Grouped Unanswered Questions')}
              </h2>
              <p className="text-xs text-slate-500">
                Queries where farmers did not get an exact match, grouped by normalized question.
              </p>
            </div>
            <span className="text-xs font-semibold px-3 py-1 rounded-full bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300">
              {insights.unanswered.length} Groups
            </span>
          </div>

          {insights.unanswered.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              {t('adminFaq.unanswered.empty', 'No unanswered queries logged yet.')}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-700 dark:text-slate-300 text-xs font-bold uppercase tracking-wider">
                  <tr>
                    <th className="py-3 px-4">Times Asked</th>
                    <th className="py-3 px-4">Normalized Question</th>
                    <th className="py-3 px-4">Language</th>
                    <th className="py-3 px-4">Last Asked</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {insights.unanswered.map((u, i) => (
                    <tr key={i} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/40">
                      <td className="py-3.5 px-4 font-bold text-sm text-amber-600 dark:text-amber-400">
                        {u.count}x
                      </td>
                      <td className="py-3.5 px-4 font-medium text-slate-900 dark:text-white">
                        {u.normalized_question}
                      </td>
                      <td className="py-3.5 px-4 uppercase font-bold text-xs text-slate-500">
                        {u.detected_lang}
                      </td>
                      <td className="py-3.5 px-4 text-xs text-slate-500">
                        {u.last_seen ? new Date(u.last_seen).toLocaleString() : '-'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Insights & Analytics */}
      {!loading && activeTab === 'insights' && insights && (
        <div className="space-y-6">
          {/* Top KPIs Row */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-1">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Total Queries (30d)
              </span>
              <p className="text-3xl font-black text-slate-900 dark:text-white">
                {insights.total_queries}
              </p>
            </div>

            <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-1">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Answered Rate
              </span>
              <p className="text-3xl font-black text-emerald-800 dark:text-emerald-400">
                {(insights.answered_rate * 100).toFixed(1)}%
              </p>
            </div>

            <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-1">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Farmer Helpful Rate
              </span>
              <p className="text-3xl font-black text-blue-600 dark:text-blue-400">
                {(insights.helpful_rate * 100).toFixed(1)}%
              </p>
            </div>

            <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Export Data
              </span>
              <a
                href={faqApi.adminGetExportCsvUrl(insights.days)}
                download
                className="mt-2 inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-emerald-800 text-white font-bold text-sm shadow-sm hover:bg-emerald-900 transition"
              >
                <Download className="w-4 h-4" />
                <span>Export CSV</span>
              </a>
            </div>
          </div>

          {/* Language Breakdown & Top Asked */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Language breakdown */}
            <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Queries by Language
              </h3>
              <div className="space-y-3">
                {Object.entries(insights.by_language).map(([lang, cnt]) => {
                  const pct = insights.total_queries > 0 ? (cnt / insights.total_queries) * 100 : 0;
                  return (
                    <div key={lang} className="space-y-1">
                      <div className="flex justify-between text-xs font-bold">
                        <span className="uppercase text-slate-700 dark:text-slate-300">{lang}</span>
                        <span className="text-slate-500">{cnt} ({pct.toFixed(1)}%)</span>
                      </div>
                      <div className="w-full bg-slate-100 dark:bg-slate-800 h-2 rounded-full overflow-hidden">
                        <div
                          className="bg-emerald-800 h-2 rounded-full transition-all duration-300"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Top Asked FAQs */}
            <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Top Asked FAQs
              </h3>
              {insights.top_asked.length === 0 ? (
                <p className="text-xs text-slate-500">No FAQ answers logged yet.</p>
              ) : (
                <div className="space-y-3">
                  {insights.top_asked.map((item, idx) => (
                    <div
                      key={idx}
                      className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 flex items-center justify-between gap-3 text-xs"
                    >
                      <div className="flex items-center gap-2 overflow-hidden">
                        <span className="font-mono font-bold text-emerald-800 dark:text-emerald-400 flex-shrink-0">
                          {item.faq_id}
                        </span>
                        <span className="truncate font-medium text-slate-800 dark:text-slate-200">
                          {item.question}
                        </span>
                      </div>
                      <span className="font-bold text-slate-700 dark:text-slate-300 flex-shrink-0 bg-white dark:bg-slate-700 px-2.5 py-1 rounded-md border border-slate-200 dark:border-slate-600">
                        {item.count} asks
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Edit Modal (Side-by-side or Tabs for 3 languages) */}
      {editingFaq && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-fade-in overflow-y-auto">
          <div className="relative w-full max-w-4xl bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 my-8 overflow-hidden flex flex-col max-h-[90vh]">
            {/* Modal Header */}
            <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <Edit2 className="w-4 h-4 text-emerald-800 dark:text-emerald-400" />
                  <span>Edit FAQ: {editingFaq.id}</span>
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Update questions, answers, and search variants across all three languages.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setEditingFaq(null)}
                className="p-1 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 overflow-y-auto space-y-6 flex-1">
              {saveError && (
                <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-xs font-semibold">
                  {saveError}
                </div>
              )}

              {/* Category Name */}
              <div className="space-y-1">
                <label className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400">
                  Category Name
                </label>
                <input
                  type="text"
                  value={editForm.category_name}
                  onChange={(e) =>
                    setEditForm((prev) => ({ ...prev, category_name: e.target.value }))
                  }
                  className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white"
                />
              </div>

              {/* Language Switch Tabs inside Modal */}
              <div className="flex items-center gap-2 border-b border-slate-200 dark:border-slate-800 pb-2">
                <button
                  type="button"
                  onClick={() => setModalLang('en')}
                  className={`px-4 py-1.5 rounded-lg text-xs font-bold transition ${
                    modalLang === 'en'
                      ? 'bg-emerald-800 text-white shadow-sm'
                      : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                  }`}
                >
                  English
                </button>
                <button
                  type="button"
                  onClick={() => setModalLang('hi')}
                  className={`px-4 py-1.5 rounded-lg text-xs font-bold transition ${
                    modalLang === 'hi'
                      ? 'bg-emerald-800 text-white shadow-sm'
                      : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                  }`}
                >
                  Hindi (हिन्दी)
                </button>
                <button
                  type="button"
                  onClick={() => setModalLang('kn')}
                  className={`px-4 py-1.5 rounded-lg text-xs font-bold transition ${
                    modalLang === 'kn'
                      ? 'bg-emerald-800 text-white shadow-sm'
                      : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                  }`}
                >
                  Kannada (ಕನ್ನಡ)
                </button>
              </div>

              {/* English Form */}
              {modalLang === 'en' && (
                <div className="space-y-4 animate-fade-in">
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Question (English) *
                    </label>
                    <input
                      type="text"
                      value={editForm.q_en}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, q_en: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Answer (English) *
                    </label>
                    <textarea
                      rows={5}
                      value={editForm.a_en}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, a_en: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Paraphrases (comma-separated)
                    </label>
                    <input
                      type="text"
                      value={editForm.p_en}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, p_en: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Keywords (comma-separated)
                    </label>
                    <input
                      type="text"
                      value={editForm.k_en}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, k_en: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                </div>
              )}

              {/* Hindi Form */}
              {modalLang === 'hi' && (
                <div className="space-y-4 animate-fade-in">
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Question (Hindi - हिन्दी) *
                    </label>
                    <input
                      type="text"
                      value={editForm.q_hi}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, q_hi: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Answer (Hindi - हिन्दी) *
                    </label>
                    <textarea
                      rows={5}
                      value={editForm.a_hi}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, a_hi: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Paraphrases (comma-separated)
                    </label>
                    <input
                      type="text"
                      value={editForm.p_hi}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, p_hi: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Romanized forms (Hinglish, comma-separated)
                    </label>
                    <input
                      type="text"
                      value={editForm.r_hi}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, r_hi: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Keywords (comma-separated)
                    </label>
                    <input
                      type="text"
                      value={editForm.k_hi}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, k_hi: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                </div>
              )}

              {/* Kannada Form */}
              {modalLang === 'kn' && (
                <div className="space-y-4 animate-fade-in">
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Question (Kannada - ಕನ್ನಡ) *
                    </label>
                    <input
                      type="text"
                      value={editForm.q_kn}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, q_kn: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Answer (Kannada - ಕನ್ನಡ) *
                    </label>
                    <textarea
                      rows={5}
                      value={editForm.a_kn}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, a_kn: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Paraphrases (comma-separated)
                    </label>
                    <input
                      type="text"
                      value={editForm.p_kn}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, p_kn: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Romanized forms (Kanglish, comma-separated)
                    </label>
                    <input
                      type="text"
                      value={editForm.r_kn}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, r_kn: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Keywords (comma-separated)
                    </label>
                    <input
                      type="text"
                      value={editForm.k_kn}
                      onChange={(e) => setEditForm((prev) => ({ ...prev, k_kn: e.target.value }))}
                      className="w-full text-sm p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800"
                    />
                  </div>
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="px-6 py-4 border-t border-slate-200 dark:border-slate-800 flex items-center justify-end gap-3 bg-slate-50 dark:bg-slate-800/50">
              <button
                type="button"
                onClick={() => setEditingFaq(null)}
                className="px-4 py-2 rounded-xl border border-slate-300 dark:border-slate-600 font-semibold text-xs text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 transition"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSaveEdit}
                disabled={isSaving}
                className="inline-flex items-center gap-2 px-5 py-2 rounded-xl bg-emerald-800 text-white font-bold text-xs hover:bg-emerald-900 transition shadow-sm disabled:opacity-50"
              >
                {isSaving ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Saving...</span>
                  </>
                ) : (
                  <>
                    <Save className="w-4 h-4" />
                    <span>Save Changes</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
