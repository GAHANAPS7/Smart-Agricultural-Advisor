import { apiClient } from './client';

export interface FAQCategory {
  id: string;
  name: string;
  count: number;
}

export interface FAQItem {
  id: string;
  category: {
    id: string;
    name: string;
  };
  q: {
    en: string;
    hi: string;
    kn: string;
  };
  a: {
    en: string;
    hi: string;
    kn: string;
  };
  reviewed: {
    en: boolean;
    hi: boolean;
    kn: boolean;
  };
  active: boolean;
  sort_order: number;
}

export interface FAQSuggestion {
  id: string;
  category: {
    id: string;
    name: string;
  };
  q: {
    en: string;
    hi: string;
    kn: string;
  };
}

export interface FAQAskResponse {
  query_id: number;
  status: 'answered' | 'suggested' | 'not_found' | 'emergency';
  detected_lang: 'en' | 'hi' | 'kn';
  faq: FAQItem | null;
  suggestions: FAQSuggestion[];
  emergency_text: string | null;
  method: 'local' | 'llm' | 'safety' | null;
  can_start_case: boolean;
}

export interface AdminFAQItem {
  id: string;
  category_id: string;
  category_name: string;
  q: {
    en: string;
    hi: string;
    kn: string;
  };
  a: {
    en: string;
    hi: string;
    kn: string;
  };
  paraphrases?: {
    en?: string[];
    hi?: string[];
    kn?: string[];
  };
  romanized?: {
    hi?: string[];
    kn?: string[];
  };
  keywords?: {
    en?: string[];
    hi?: string[];
    kn?: string[];
  };
  reviewed: {
    en: boolean;
    hi: boolean;
    kn: boolean;
  };
  active: boolean;
  sort_order: number;
  updated_by?: number | null;
  updated_at?: string | null;
}

export interface FAQInsightsResponse {
  days: number;
  total_queries: number;
  answered_rate: number;
  helpful_rate: number;
  by_language: Record<string, number>;
  top_asked: Array<{
    faq_id: string;
    count: number;
    question: string;
  }>;
  unanswered: Array<{
    normalized_question: string;
    count: number;
    last_seen: string | null;
    detected_lang: string;
  }>;
}

export const faqApi = {
  async ask(question: string, language?: string): Promise<FAQAskResponse> {
    return apiClient<FAQAskResponse>('/faq/ask', {
      method: 'POST',
      body: JSON.stringify({ question, language }),
    });
  },

  async transcribe(audioBlob: Blob, language: string = 'en'): Promise<{ text: string }> {
    const formData = new FormData();
    formData.append('file', audioBlob, 'question.wav');
    formData.append('language', language);

    return apiClient<{ text: string }>('/faq/transcribe', {
      method: 'POST',
      body: formData,
    });
  },

  async listFaqs(category?: string, q?: string): Promise<FAQItem[]> {
    const params = new URLSearchParams();
    if (category) params.set('category', category);
    if (q) params.set('q', q);
    const queryString = params.toString();
    return apiClient<FAQItem[]>(`/faq${queryString ? `?${queryString}` : ''}`);
  },

  async getCategories(): Promise<FAQCategory[]> {
    return apiClient<FAQCategory[]>('/faq/categories');
  },

  async voteHelpful(queryId: number, helpful: boolean): Promise<{ status: string }> {
    return apiClient<{ status: string }>(`/faq/queries/${queryId}/helpful`, {
      method: 'POST',
      body: JSON.stringify({ helpful }),
    });
  },

  getAudioUrl(faqId: string, lang: string = 'en'): string {
    const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/v1';
    return `${BASE_URL.replace(/\/v1$/, '')}/faq/${faqId}/audio?lang=${lang}`;
  },

  // Admin APIs
  async adminListFaqs(): Promise<AdminFAQItem[]> {
    return apiClient<AdminFAQItem[]>('/admin/faq');
  },

  async adminUpdateFaq(id: string, data: Partial<AdminFAQItem>): Promise<any> {
    return apiClient(`/admin/faq/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  async adminToggleActive(id: string): Promise<{ status: string; id: string; active: boolean }> {
    return apiClient<{ status: string; id: string; active: boolean }>(`/admin/faq/${id}/active`, {
      method: 'PATCH',
    });
  },

  async adminGetInsights(days: number = 30): Promise<FAQInsightsResponse> {
    return apiClient<FAQInsightsResponse>(`/admin/faq/insights?days=${days}`);
  },

  adminGetExportCsvUrl(days: number = 30): string {
    const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/v1';
    return `${BASE_URL.replace(/\/v1$/, '')}/admin/faq/insights/export.csv?days=${days}`;
  },
};
