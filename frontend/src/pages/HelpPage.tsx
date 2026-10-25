import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  HelpCircle,
  Mic,
  Square,
  Search,
  Volume2,
  ThumbsUp,
  ThumbsDown,
  AlertTriangle,
  PhoneCall,
  PlusCircle,
  MessageSquare,
  ChevronDown,
  ChevronUp,
  Sparkles,
  Loader2,
  CheckCircle2,
  Info,
} from 'lucide-react';

import { useAppStore } from '@/store/useAppStore';
import { faqApi, type FAQItem, type FAQCategory, type FAQAskResponse, type FAQSuggestion } from '@/api/faqApi';
import { casesApi } from '@/api/casesApi';
import { AudioPlayerButton } from '@/components/AudioPlayerButton';

export const HelpPage: React.FC = () => {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { user, language: appLanguage, setLanguage } = useAppStore();

  // Active language for page content and questions (en, hi, kn)
  const [selectedLang, setSelectedLang] = useState<'en' | 'hi' | 'kn'>(
    (user?.language as 'en' | 'hi' | 'kn') || (appLanguage as 'en' | 'hi' | 'kn') || 'en'
  );

  // Question input state
  const [questionText, setQuestionText] = useState('');
  const [isAsking, setIsAsking] = useState(false);
  const [askResponse, setAskResponse] = useState<FAQAskResponse | null>(null);
  const [hasVotedHelpful, setHasVotedHelpful] = useState<'yes' | 'no' | null>(null);

  // Active answer tab in result card
  const [resultTabLang, setResultTabLang] = useState<'en' | 'hi' | 'kn'>('en');

  // Voice recording state
  const [isRecording, setIsRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<any>(null);

  // FAQ Accordion list state
  const [allFaqs, setAllFaqs] = useState<FAQItem[]>([]);
  const [categories, setCategories] = useState<FAQCategory[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('all');
  const [filterQuery, setFilterQuery] = useState('');
  const [expandedFaqId, setExpandedFaqId] = useState<string | null>(null);
  const [accordionTabLangs, setAccordionTabLangs] = useState<Record<string, 'en' | 'hi' | 'kn'>>({});

  // Synchronize language when chip clicked
  const handleLanguageChange = (lang: 'en' | 'hi' | 'kn') => {
    setSelectedLang(lang);
    setResultTabLang(lang);
    setLanguage(lang);
    i18n.changeLanguage(lang);
  };

  // Fetch initial FAQs and Categories
  useEffect(() => {
    let mounted = true;
    async function loadData() {
      try {
        const [faqList, catList] = await Promise.all([
          faqApi.listFaqs(),
          faqApi.getCategories(),
        ]);
        if (mounted) {
          setAllFaqs(faqList);
          setCategories(catList);
        }
      } catch (err) {
        console.error('Failed to load FAQs:', err);
      }
    }
    loadData();
    return () => {
      mounted = false;
    };
  }, []);

  // Voice recording controls (max 20 seconds)
  useEffect(() => {
    if (isRecording && recordingSeconds >= 20) {
      stopRecording();
    }
  }, [recordingSeconds, isRecording]);

  const startRecording = async () => {
    try {
      audioChunksRef.current = [];
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) {
          audioChunksRef.current.push(e.data);
        }
      };

      mediaRecorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/wav' });
        if (audioBlob.size > 0) {
          setIsTranscribing(true);
          try {
            const res = await faqApi.transcribe(audioBlob, selectedLang);
            if (res.text) {
              setQuestionText(res.text);
            }
          } catch (err) {
            console.error('Transcription error:', err);
          } finally {
            setIsTranscribing(false);
          }
        }
      };

      mediaRecorder.start();
      setIsRecording(true);
      setRecordingSeconds(0);
      timerRef.current = setInterval(() => {
        setRecordingSeconds((prev) => prev + 1);
      }, 1000);
    } catch (err) {
      console.warn('Microphone access denied:', err);
    }
  };

  const stopRecording = () => {
    if (timerRef.current) clearInterval(timerRef.current);
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === 'recording') {
      mediaRecorderRef.current.stop();
    }
    setIsRecording(false);
  };

  // Submit Question
  const handleAsk = async (textToAsk?: string) => {
    const q = (textToAsk || questionText).trim();
    if (!q) return;

    setIsAsking(true);
    setAskResponse(null);
    setHasVotedHelpful(null);

    try {
      const res = await faqApi.ask(q, selectedLang);
      setAskResponse(res);
      const detLang = res.detected_lang || selectedLang;
      setResultTabLang(detLang);
    } catch (err) {
      console.error('FAQ ask failed:', err);
    } finally {
      setIsAsking(false);
    }
  };

  // Helpful vote
  const handleHelpfulVote = async (isHelpful: boolean) => {
    if (!askResponse?.query_id || hasVotedHelpful) return;
    try {
      await faqApi.voteHelpful(askResponse.query_id, isHelpful);
      setHasVotedHelpful(isHelpful ? 'yes' : 'no');
    } catch (err) {
      console.error('Helpful vote failed:', err);
    }
  };

  // Navigate to latest case message or new case
  const handleMessageExpert = async () => {
    try {
      const casesRes = await casesApi.getCases();
      const latestCase = Array.isArray(casesRes) ? casesRes[0] : (casesRes as any)?.items?.[0];
      if (latestCase) {
        navigate(`/cases/${latestCase.id}`);
        return;
      }
    } catch {
      // fallback
    }
    navigate('/new-case');
  };

  // Filtered FAQs in accordion
  const filteredFaqs = allFaqs.filter((faq) => {
    const matchCat =
      selectedCategory === 'all' ||
      faq.category.id === selectedCategory ||
      faq.category.name === selectedCategory;
    if (!matchCat) return false;

    if (!filterQuery.trim()) return true;
    const qLower = filterQuery.toLowerCase();
    const qText = (faq.q[selectedLang] || faq.q.en || '').toLowerCase();
    const aText = (faq.a[selectedLang] || faq.a.en || '').toLowerCase();
    return qText.includes(qLower) || aText.includes(qLower);
  });

  // Example questions for the active language
  const exampleQuestions = [
    t('help.example1', 'How do I record a voice note?'),
    t('help.example2', 'How to take photo?'),
    t('help.example3', 'How do I reset my password?'),
    t('help.example4', 'How to safely spray pesticides?'),
  ];

  return (
    <div className="max-w-4xl mx-auto space-y-8 py-2">
      {/* 1. Header with Language Chips */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 shadow-sm border border-slate-200 dark:border-slate-800 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 text-emerald-800 dark:text-emerald-400 font-semibold text-sm uppercase tracking-wider mb-1">
            <HelpCircle className="w-5 h-5 text-emerald-800 dark:text-emerald-400" />
            <span>{t('help.title', 'Help & FAQ')}</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
            {t('help.title', 'Help & FAQ')}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            {t('help.subtitle', 'Get instant answers in your language, readable and listenable.')}
          </p>
        </div>

        {/* Language Selection Chips */}
        <div className="flex items-center gap-2 bg-slate-100 dark:bg-slate-800 p-1.5 rounded-xl border border-slate-200 dark:border-slate-700 self-start md:self-auto">
          <button
            type="button"
            onClick={() => handleLanguageChange('en')}
            className={`px-3.5 py-1.5 rounded-lg text-sm font-semibold transition ${
              selectedLang === 'en'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-700 dark:text-slate-300 hover:bg-white/60 dark:hover:bg-slate-700'
            }`}
          >
            English
          </button>
          <button
            type="button"
            onClick={() => handleLanguageChange('hi')}
            className={`px-3.5 py-1.5 rounded-lg text-sm font-semibold transition ${
              selectedLang === 'hi'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-700 dark:text-slate-300 hover:bg-white/60 dark:hover:bg-slate-700'
            }`}
          >
            हिन्दी
          </button>
          <button
            type="button"
            onClick={() => handleLanguageChange('kn')}
            className={`px-3.5 py-1.5 rounded-lg text-sm font-semibold transition ${
              selectedLang === 'kn'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'text-slate-700 dark:text-slate-300 hover:bg-white/60 dark:hover:bg-slate-700'
            }`}
          >
            ಕನ್ನಡ
          </button>
        </div>
      </div>

      {/* 2. Ask Question Box (Large text, Mic, Examples) */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 sm:p-8 shadow-sm border border-slate-200 dark:border-slate-800 space-y-4">
        <label
          htmlFor="faq-question-input"
          className="block text-lg sm:text-xl font-bold text-slate-900 dark:text-white"
        >
          {t('help.askTitle', 'Ask your question')}
        </label>

        <div className="relative">
          <textarea
            id="faq-question-input"
            rows={3}
            value={questionText}
            onChange={(e) => setQuestionText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleAsk();
              }
            }}
            placeholder={t(
              'help.askPlaceholder',
              'Type your question here (or click microphone to speak)...'
            )}
            className="w-full text-base sm:text-lg p-4 pb-14 rounded-xl border-2 border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 transition shadow-inner"
          />

          {/* Action Bar inside textarea: Mic & Ask button */}
          <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between pointer-events-none">
            {/* Microphone button */}
            <div className="pointer-events-auto flex items-center gap-2">
              <button
                type="button"
                onClick={isRecording ? stopRecording : startRecording}
                disabled={isTranscribing || isAsking}
                aria-label={isRecording ? 'Stop recording voice question' : 'Record voice question with microphone'}
                className={`flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-semibold transition shadow-sm ${
                  isRecording
                    ? 'bg-red-600 text-white animate-pulse'
                    : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 border border-slate-300 dark:border-slate-600 hover:bg-slate-100 dark:hover:bg-slate-700'
                }`}
              >
                {isRecording ? (
                  <>
                    <Square className="w-4 h-4 fill-current" />
                    <span>Stop ({20 - recordingSeconds}s)</span>
                  </>
                ) : (
                  <>
                    <Mic className="w-4 h-4 text-emerald-800 dark:text-emerald-400" />
                    <span>Voice Mic (20s)</span>
                  </>
                )}
              </button>

              {isTranscribing && (
                <span className="text-xs text-emerald-800 dark:text-emerald-400 flex items-center gap-1 font-medium">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  {t('help.transcribing', 'Transcribing speech...')}
                </span>
              )}
            </div>

            {/* Ask button */}
            <button
              type="button"
              onClick={() => handleAsk()}
              disabled={isAsking || !questionText.trim()}
              className="pointer-events-auto inline-flex items-center gap-2 px-6 py-2 rounded-xl bg-emerald-800 text-white font-bold text-base hover:bg-emerald-900 transition shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isAsking ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>{t('help.asking', 'Searching...')}</span>
                </>
              ) : (
                <span>{t('help.askButton', 'Ask')}</span>
              )}
            </button>
          </div>
        </div>

        {/* Live status announcement for recording */}
        {isRecording && (
          <p className="text-xs text-red-600 dark:text-red-400 font-medium animate-pulse" role="status">
            {t('help.recordingState', 'Listening... Speak clearly into your phone. Click stop when finished.')}
          </p>
        )}

        {/* 4 Example Question Chips */}
        <div className="pt-2">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-400 mb-2">
            {t('help.examples', 'Example questions:')}
          </p>
          <div className="flex flex-wrap gap-2">
            {exampleQuestions.map((ex, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => {
                  setQuestionText(ex);
                  handleAsk(ex);
                }}
                className="text-xs sm:text-sm px-3.5 py-1.5 rounded-lg bg-slate-100 hover:bg-emerald-50 dark:bg-slate-800 dark:hover:bg-slate-750 text-slate-700 dark:text-slate-300 hover:text-emerald-700 dark:hover:text-emerald-400 border border-slate-200 dark:border-slate-700 transition"
              >
                {ex}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* 3. Emergency Banner (Red High-Contrast Alert Box) */}
      {askResponse?.status === 'emergency' && (
        <div
          role="alert"
          className="bg-red-600 text-white rounded-2xl p-6 sm:p-8 shadow-lg border-2 border-red-700 space-y-4 animate-fade-in"
        >
          <div className="flex items-start gap-4">
            <div className="p-3 bg-white text-red-700 rounded-xl flex-shrink-0">
              <AlertTriangle className="w-8 h-8" />
            </div>
            <div className="space-y-2 flex-1">
              <h2 className="text-xl sm:text-2xl font-black tracking-tight text-white">
                {t('help.emergencyTitle', 'Emergency Medical Alert — Chemical Exposure')}
              </h2>
              <p className="text-base sm:text-lg leading-relaxed font-semibold text-red-50">
                {askResponse.emergency_text}
              </p>
            </div>
          </div>

          <div className="pt-2 flex flex-wrap items-center gap-4">
            <a
              href="tel:112"
              className="inline-flex items-center gap-3 px-6 py-3 rounded-xl bg-white text-red-700 font-extrabold text-lg shadow-md hover:bg-red-50 transition"
            >
              <PhoneCall className="w-6 h-6 animate-bounce" />
              <span>{t('help.emergencyCall', 'Call Emergency Now (112)')}</span>
            </a>
          </div>

          {/* Chemical Safety Guidance FAQs below */}
          {askResponse.suggestions.length > 0 && (
            <div className="pt-4 border-t border-red-400/50 mt-4">
              <p className="text-sm font-bold uppercase tracking-wider text-red-100 mb-2">
                {t('help.emergencyGuidance', 'Chemical safety guidance:')}
              </p>
              <div className="flex flex-wrap gap-2">
                {askResponse.suggestions.map((sug) => (
                  <button
                    key={sug.id}
                    type="button"
                    onClick={() => {
                      const qText = sug.q[selectedLang] || sug.q.en;
                      setQuestionText(qText);
                      handleAsk(qText);
                    }}
                    className="text-sm px-4 py-2 rounded-lg bg-red-700/80 hover:bg-red-800 text-white font-medium border border-red-400 transition text-left"
                  >
                    {sug.q[selectedLang] || sug.q.en}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 4. Result Card (Answered) */}
      {askResponse?.status === 'answered' && askResponse.faq && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 sm:p-8 shadow-sm border border-emerald-300 dark:border-emerald-800/60 space-y-6 animate-fade-in">
          {/* Top Bar: Category badge & Language Tabs */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-4">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
              <Sparkles className="w-3.5 h-3.5 text-emerald-800 dark:text-emerald-400" />
              {askResponse.faq.category.name}
            </span>

            {/* Language tabs for instant answer switching */}
            <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 p-1 rounded-lg">
              <button
                type="button"
                onClick={() => setResultTabLang('en')}
                className={`px-3 py-1 rounded text-xs font-bold transition ${
                  resultTabLang === 'en'
                    ? 'bg-white dark:bg-slate-700 text-emerald-800 dark:text-emerald-300 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                English
              </button>
              <button
                type="button"
                onClick={() => setResultTabLang('hi')}
                className={`px-3 py-1 rounded text-xs font-bold transition ${
                  resultTabLang === 'hi'
                    ? 'bg-white dark:bg-slate-700 text-emerald-800 dark:text-emerald-300 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                हिन्दी
              </button>
              <button
                type="button"
                onClick={() => setResultTabLang('kn')}
                className={`px-3 py-1 rounded text-xs font-bold transition ${
                  resultTabLang === 'kn'
                    ? 'bg-white dark:bg-slate-700 text-emerald-800 dark:text-emerald-300 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                ಕನ್ನಡ
              </button>
            </div>
          </div>

          {/* Question title */}
          <h2 className="text-xl sm:text-2xl font-extrabold text-slate-900 dark:text-white">
            {askResponse.faq.q[resultTabLang] || askResponse.faq.q.en}
          </h2>

          {/* Machine translation badge */}
          {askResponse.faq.reviewed && !askResponse.faq.reviewed[resultTabLang] && (
            <div className="flex items-center gap-2 p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-300 text-xs font-medium">
              <Info className="w-4 h-4 flex-shrink-0" />
              <span>{t('help.autoTranslatedBadge', 'Translated automatically, an expert may review it')}</span>
            </div>
          )}

          {/* Answer Body (sanitized plain text with bullet rendering) */}
          <div className="prose dark:prose-invert max-w-none text-base sm:text-lg leading-relaxed text-slate-800 dark:text-slate-200 whitespace-pre-line font-normal">
            {askResponse.faq.a[resultTabLang] || askResponse.faq.a.en}
          </div>

          {/* Action Row: Listen Button & Helpful Vote */}
          <div className="pt-4 border-t border-slate-100 dark:border-slate-800 flex flex-wrap items-center justify-between gap-4">
            {/* Listen Button */}
            <AudioPlayerButton
              audioUrl={faqApi.getAudioUrl(askResponse.faq.id, resultTabLang)}
              speechText={askResponse.faq.a[resultTabLang] || askResponse.faq.a.en}
              lang={resultTabLang}
              className="text-sm px-4 py-2"
            />

            {/* Was this helpful? */}
            <div className="flex items-center gap-3">
              <span className="text-xs sm:text-sm font-semibold text-slate-600 dark:text-slate-400">
                {t('help.wasHelpful', 'Was this helpful?')}
              </span>
              {hasVotedHelpful ? (
                <span className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-800 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/40 px-3 py-1 rounded-full border border-emerald-200 dark:border-emerald-800">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  {t('help.thanksFeedback', 'Thank you for your feedback!')}
                </span>
              ) : (
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleHelpfulVote(true)}
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 hover:bg-emerald-50 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-xs font-medium transition"
                  >
                    <ThumbsUp className="w-3.5 h-3.5 text-emerald-800 dark:text-emerald-400" />
                    <span>{t('help.helpfulYes', 'Yes')}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleHelpfulVote(false)}
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 hover:bg-red-50 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-xs font-medium transition"
                  >
                    <ThumbsDown className="w-3.5 h-3.5 text-red-500" />
                    <span>{t('help.helpfulNo', 'No')}</span>
                  </button>
                </div>
              )}
            </div>
          </div>

          {/* Related questions */}
          {askResponse.suggestions.length > 0 && (
            <div className="pt-3 border-t border-slate-100 dark:border-slate-800">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400 mb-2">
                {t('help.relatedQuestions', 'Related questions:')}
              </p>
              <div className="flex flex-wrap gap-2">
                {askResponse.suggestions.map((sug) => (
                  <button
                    key={sug.id}
                    type="button"
                    onClick={() => {
                      const qText = sug.q[selectedLang] || sug.q.en;
                      setQuestionText(qText);
                      handleAsk(qText);
                    }}
                    className="text-xs px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-emerald-50 dark:bg-slate-800 dark:hover:bg-slate-750 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 transition"
                  >
                    {sug.q[selectedLang] || sug.q.en}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 5. Not Found / Suggested Card */}
      {askResponse && (askResponse.status === 'not_found' || askResponse.status === 'suggested') && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 sm:p-8 shadow-sm border border-slate-200 dark:border-slate-800 space-y-6 animate-fade-in">
          <div className="flex items-start gap-4">
            <div className="p-3 bg-amber-100 dark:bg-amber-950/50 text-amber-600 dark:text-amber-400 rounded-xl flex-shrink-0">
              <HelpCircle className="w-7 h-7" />
            </div>
            <div className="space-y-1">
              <h2 className="text-xl sm:text-2xl font-bold text-slate-900 dark:text-white">
                {t('help.notFoundTitle', 'No exact answer found')}
              </h2>
              <p className="text-sm sm:text-base text-slate-600 dark:text-slate-400">
                {t(
                  'help.notFoundMsg',
                  "We couldn't find a direct FAQ answer for your question. You can review the suggestions below, start a new case, or message your assigned expert."
                )}
              </p>
            </div>
          </div>

          {/* 3 Suggested Questions */}
          {askResponse.suggestions.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400">
                {t('help.relatedQuestions', 'Suggested questions:')}
              </p>
              <div className="grid gap-2">
                {askResponse.suggestions.map((sug) => (
                  <button
                    key={sug.id}
                    type="button"
                    onClick={() => {
                      const qText = sug.q[selectedLang] || sug.q.en;
                      setQuestionText(qText);
                      handleAsk(qText);
                    }}
                    className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/60 hover:bg-emerald-50 dark:hover:bg-slate-750 text-left transition flex items-center justify-between group"
                  >
                    <span className="text-sm font-semibold text-slate-900 dark:text-white group-hover:text-emerald-700 dark:group-hover:text-emerald-400">
                      {sug.q[selectedLang] || sug.q.en}
                    </span>
                    <Sparkles className="w-4 h-4 text-slate-400 group-hover:text-emerald-600 dark:text-slate-400 flex-shrink-0 ml-2" />
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Action Buttons: Start Case / Message Expert */}
          <div className="pt-2 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => navigate('/new-case')}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-800 text-white font-bold text-sm hover:bg-emerald-900 transition shadow-sm"
            >
              <PlusCircle className="w-4 h-4" />
              <span>{t('help.startNewCase', 'Start a new case')}</span>
            </button>

            <button
              type="button"
              onClick={handleMessageExpert}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 font-semibold text-sm transition border border-slate-300 dark:border-slate-600"
            >
              <MessageSquare className="w-4 h-4 text-emerald-800 dark:text-emerald-400" />
              <span>{t('help.messageExpert', 'Message my expert')}</span>
            </button>
          </div>
        </div>
      )}

      {/* 6. Accordion List of All FAQs with Search & Category Tabs */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl p-6 sm:p-8 shadow-sm border border-slate-200 dark:border-slate-800 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">
            {t('help.browseAll', 'Browse all FAQs')}
          </h2>

          {/* Search Filter Box */}
          <div className="relative w-full sm:w-72">
            <Search className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={filterQuery}
              onChange={(e) => setFilterQuery(e.target.value)}
              placeholder={t('help.filterPlaceholder', 'Search FAQs...')}
              className="w-full pl-10 pr-4 py-2 rounded-xl text-sm border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500"
            />
          </div>
        </div>

        {/* Category Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-100 dark:border-slate-800 pb-4">
          <button
            type="button"
            onClick={() => setSelectedCategory('all')}
            className={`px-4 py-1.5 rounded-xl text-xs font-bold transition ${
              selectedCategory === 'all'
                ? 'bg-emerald-800 text-white shadow-sm'
                : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
            }`}
          >
            {t('help.allCategories', 'All Categories')} ({allFaqs.length})
          </button>
          {categories.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => setSelectedCategory(cat.id)}
              className={`px-4 py-1.5 rounded-xl text-xs font-bold transition ${
                selectedCategory === cat.id
                  ? 'bg-emerald-800 text-white shadow-sm'
                  : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
              }`}
            >
              {cat.name} ({cat.count})
            </button>
          ))}
        </div>

        {/* Accordion FAQ Items */}
        {filteredFaqs.length === 0 ? (
          <p className="text-center py-8 text-sm text-slate-600 dark:text-slate-400">
            {t('help.noFaqsFound', 'No FAQs match your search.')}
          </p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {filteredFaqs.map((faq) => {
              const isExpanded = expandedFaqId === faq.id;
              const curLang = accordionTabLangs[faq.id] || selectedLang;

              return (
                <div key={faq.id} className="py-4">
                  <button
                    type="button"
                    onClick={() => setExpandedFaqId(isExpanded ? null : faq.id)}
                    className="w-full flex items-center justify-between text-left gap-4 group"
                  >
                    <span className="text-base font-bold text-slate-900 dark:text-white group-hover:text-emerald-700 dark:group-hover:text-emerald-400 transition">
                      {faq.q[selectedLang] || faq.q.en}
                    </span>
                    <div className="p-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 group-hover:bg-emerald-100 dark:group-hover:bg-emerald-950 transition flex-shrink-0">
                      {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                    </div>
                  </button>

                  {/* Expanded Accordion Body */}
                  {isExpanded && (
                    <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-800/80 space-y-4 animate-fade-in">
                      {/* Language tabs */}
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 p-1 rounded-lg">
                          <button
                            type="button"
                            onClick={() =>
                              setAccordionTabLangs((prev) => ({ ...prev, [faq.id]: 'en' }))
                            }
                            className={`px-2.5 py-1 rounded text-xs font-bold transition ${
                              curLang === 'en'
                                ? 'bg-white dark:bg-slate-700 text-emerald-800 dark:text-emerald-300 shadow-sm'
                                : 'text-slate-600 dark:text-slate-400'
                            }`}
                          >
                            English
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              setAccordionTabLangs((prev) => ({ ...prev, [faq.id]: 'hi' }))
                            }
                            className={`px-2.5 py-1 rounded text-xs font-bold transition ${
                              curLang === 'hi'
                                ? 'bg-white dark:bg-slate-700 text-emerald-800 dark:text-emerald-300 shadow-sm'
                                : 'text-slate-600 dark:text-slate-400'
                            }`}
                          >
                            हिन्दी
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              setAccordionTabLangs((prev) => ({ ...prev, [faq.id]: 'kn' }))
                            }
                            className={`px-2.5 py-1 rounded text-xs font-bold transition ${
                              curLang === 'kn'
                                ? 'bg-white dark:bg-slate-700 text-emerald-800 dark:text-emerald-300 shadow-sm'
                                : 'text-slate-600 dark:text-slate-400'
                            }`}
                          >
                            ಕನ್ನಡ
                          </button>
                        </div>

                        {/* Listen button */}
                        <AudioPlayerButton
                          audioUrl={faqApi.getAudioUrl(faq.id, curLang)}
                          speechText={faq.a[curLang] || faq.a.en}
                          lang={curLang}
                          className="text-xs px-3 py-1.5"
                        />
                      </div>

                      {/* Machine badge */}
                      {faq.reviewed && !faq.reviewed[curLang] && (
                        <div className="flex items-center gap-1.5 text-xs text-amber-700 dark:text-amber-400 font-medium">
                          <Info className="w-3.5 h-3.5 flex-shrink-0" />
                          <span>{t('help.autoTranslatedBadge', 'Translated automatically, an expert may review it')}</span>
                        </div>
                      )}

                      {/* Answer text */}
                      <div className="text-sm sm:text-base text-slate-700 dark:text-slate-300 whitespace-pre-line leading-relaxed">
                        {faq.a[curLang] || faq.a.en}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
