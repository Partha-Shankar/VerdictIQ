import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  Zap,
  Search,
  Cpu,
  RefreshCw,
  CheckCircle2,
  Play,
  Database,
  Sparkles,
} from 'lucide-react';
import { analyticsApi, type ApiUsageData } from '@/lib/api/analytics.api';
import { toast } from 'sonner';

export default function AnalyticsPage() {
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<'all' | 'groq' | 'kanoon'>('all');

  const { data, isFetching, refetch } = useQuery<ApiUsageData>({
    queryKey: ['analytics', 'api-usage'],
    queryFn: analyticsApi.getUsage,
    refetchInterval: 5000, // Poll every 5 seconds for live counters
  });

  const testCallMutation = useMutation({
    mutationFn: (target: 'groq' | 'kanoon' | 'all') => analyticsApi.triggerTestCall(target),
    onSuccess: () => {
      toast.success('Test API call executed successfully! Telemetry updated.');
      void queryClient.invalidateQueries({ queryKey: ['analytics', 'api-usage'] });
    },
    onError: (err: Error) => {
      toast.error(`Test call failed: ${err.message}`);
    },
  });

  const groq = data?.groq;
  const kanoon = data?.indianKanoon;
  const summary = data?.summary;

  const totalCalls = summary?.totalApiCalls ?? 0;
  const groqCalls = groq?.totalCalls ?? 0;
  const kanoonCalls = kanoon?.totalCalls ?? 0;

  const overallSuccessRate =
    totalCalls > 0
      ? Math.round(
          (((groq?.successfulCalls ?? 0) + (kanoon?.successfulCalls ?? 0)) / totalCalls) * 100
        )
      : 100;

  return (
    <div className="space-y-8 p-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border/40 pb-6">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">API Telemetry & Call Counter</h1>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
              Live Telemetry
            </span>
          </div>
          <p className="text-sm text-muted-foreground mt-1">
            Real-time call frequency, token usage, and latency tracking for Indian Kanoon REST API & Groq AI API.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => void refetch()}
            disabled={isFetching}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-medium bg-secondary text-secondary-foreground hover:bg-secondary/80 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <button
            onClick={() => testCallMutation.mutate('all')}
            disabled={testCallMutation.isPending}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold bg-primary text-primary-foreground hover:bg-primary/90 shadow-sm transition-all disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5 fill-current" />
            {testCallMutation.isPending ? 'Executing Test Call...' : 'Run Test API Call'}
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total API Calls */}
        <div className="p-5 rounded-2xl border border-border/60 bg-card text-card-foreground shadow-sm space-y-3 relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <Activity className="h-16 w-16 text-primary" />
          </div>
          <div className="flex items-center justify-between text-muted-foreground text-xs font-medium">
            <span>Total API Calls Made</span>
            <Activity className="h-4 w-4 text-primary" />
          </div>
          <div className="text-3xl font-extrabold tracking-tight">{totalCalls.toLocaleString()}</div>
          <div className="text-xs text-muted-foreground flex items-center gap-1.5">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
            <span>{overallSuccessRate}% overall success rate</span>
          </div>
        </div>

        {/* Indian Kanoon API Calls */}
        <div className="p-5 rounded-2xl border border-border/60 bg-card text-card-foreground shadow-sm space-y-3 relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <Search className="h-16 w-16 text-blue-500" />
          </div>
          <div className="flex items-center justify-between text-muted-foreground text-xs font-medium">
            <span>Indian Kanoon API Calls</span>
            <Search className="h-4 w-4 text-blue-500" />
          </div>
          <div className="text-3xl font-extrabold tracking-tight text-blue-600 dark:text-blue-400">
            {kanoonCalls.toLocaleString()}
          </div>
          <div className="text-xs text-muted-foreground flex items-center justify-between">
            <span>Search: {kanoon?.searchCalls ?? 0}</span>
            <span>Doc Fetch: {kanoon?.documentCalls ?? 0}</span>
          </div>
        </div>

        {/* Groq AI LLM Calls */}
        <div className="p-5 rounded-2xl border border-border/60 bg-card text-card-foreground shadow-sm space-y-3 relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <Zap className="h-16 w-16 text-amber-500" />
          </div>
          <div className="flex items-center justify-between text-muted-foreground text-xs font-medium">
            <span>Groq AI LLM Calls</span>
            <Zap className="h-4 w-4 text-amber-500" />
          </div>
          <div className="text-3xl font-extrabold tracking-tight text-amber-600 dark:text-amber-400">
            {groqCalls.toLocaleString()}
          </div>
          <div className="text-xs text-muted-foreground flex items-center justify-between">
            <span>Tokens: {(groq?.totalTokens ?? 0).toLocaleString()}</span>
            <span>Est. Cost: ${groq?.estimatedCostUsd ?? 0}</span>
          </div>
        </div>

        {/* Primary LLM Model */}
        <div className="p-5 rounded-2xl border border-border/60 bg-card text-card-foreground shadow-sm space-y-3 relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <Cpu className="h-16 w-16 text-purple-500" />
          </div>
          <div className="flex items-center justify-between text-muted-foreground text-xs font-medium">
            <span>Primary AI Inference Model</span>
            <Cpu className="h-4 w-4 text-purple-500" />
          </div>
          <div className="text-base font-bold tracking-tight text-purple-600 dark:text-purple-400 truncate">
            {groq?.primaryModel ?? 'llama-3.3-70b-versatile'}
          </div>
          <div className="text-xs text-muted-foreground flex items-center gap-1 truncate">
            <span>Fallback: {groq?.fallbackModel ?? 'llama-3.1-8b-instant'}</span>
          </div>
        </div>
      </div>

      {/* Breakdown Tabs */}
      <div className="flex items-center gap-2 border-b border-border/40 pb-3">
        <button
          onClick={() => setActiveTab('all')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${
            activeTab === 'all'
              ? 'bg-primary text-primary-foreground shadow-sm'
              : 'text-muted-foreground hover:bg-secondary hover:text-foreground'
          }`}
        >
          All Endpoints
        </button>
        <button
          onClick={() => setActiveTab('kanoon')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${
            activeTab === 'kanoon'
              ? 'bg-blue-600 text-white shadow-sm'
              : 'text-muted-foreground hover:bg-secondary hover:text-foreground'
          }`}
        >
          Indian Kanoon REST API ({kanoonCalls})
        </button>
        <button
          onClick={() => setActiveTab('groq')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${
            activeTab === 'groq'
              ? 'bg-amber-600 text-white shadow-sm'
              : 'text-muted-foreground hover:bg-secondary hover:text-foreground'
          }`}
        >
          Groq AI API ({groqCalls})
        </button>
      </div>

      {/* Main Grid Detailed Analytics */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Indian Kanoon API Details */}
        {(activeTab === 'all' || activeTab === 'kanoon') && (
          <div className="p-6 rounded-2xl border border-border/60 bg-card shadow-sm space-y-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-lg bg-blue-500/10 text-blue-600 dark:text-blue-400">
                  <Database className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-foreground">Indian Kanoon API Analytics</h2>
                  <p className="text-xs text-muted-foreground">Legal Precedent Search & Full-Text Fetching</p>
                </div>
              </div>
              <button
                onClick={() => testCallMutation.mutate('kanoon')}
                className="px-3 py-1.5 text-xs font-medium rounded-lg bg-blue-50 text-blue-600 dark:bg-blue-950/50 dark:text-blue-400 hover:bg-blue-100 transition-colors"
              >
                Test Search
              </button>
            </div>

            <div className="grid grid-cols-3 gap-3 p-4 rounded-xl bg-secondary/40 text-center">
              <div>
                <div className="text-xs text-muted-foreground font-medium">Search Requests</div>
                <div className="text-lg font-bold text-foreground mt-0.5">{kanoon?.searchCalls ?? 0}</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground font-medium">Document Fetches</div>
                <div className="text-lg font-bold text-foreground mt-0.5">{kanoon?.documentCalls ?? 0}</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground font-medium">Rate Limit Quota</div>
                <div className="text-lg font-bold text-blue-600 dark:text-blue-400 mt-0.5">30 / min</div>
              </div>
            </div>

            {/* Recent Kanoon Log Table */}
            <div className="space-y-3">
              <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                Recent Kanoon Invocations
              </h3>
              <div className="divide-y divide-border/40 border border-border/40 rounded-xl overflow-hidden text-xs">
                {kanoon?.recentCalls && kanoon.recentCalls.length > 0 ? (
                  kanoon.recentCalls.map((log) => (
                    <div key={log.id} className="p-3 flex items-center justify-between hover:bg-secondary/20 transition-colors">
                      <div className="space-y-0.5">
                        <div className="font-mono font-medium text-foreground truncate max-w-[240px]">
                          {log.endpoint}
                        </div>
                        <div className="text-[11px] text-muted-foreground truncate max-w-[240px]">
                          {log.queryOrDocId}
                        </div>
                      </div>
                      <div className="flex items-center gap-3 text-right">
                        <span className="font-mono text-muted-foreground">{log.latencyMs}ms</span>
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold uppercase bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
                          {log.status}
                        </span>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="p-4 text-center text-muted-foreground text-xs">
                    No recent Kanoon API calls logged yet. Run a test call or submit a research query.
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Groq AI LLM Details */}
        {(activeTab === 'all' || activeTab === 'groq') && (
          <div className="p-6 rounded-2xl border border-border/60 bg-card shadow-sm space-y-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-lg bg-amber-500/10 text-amber-600 dark:text-amber-400">
                  <Sparkles className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-foreground">Groq AI Inference Telemetry</h2>
                  <p className="text-xs text-muted-foreground">High-Speed LLaMA 3.3 70B & 8B Inference</p>
                </div>
              </div>
              <button
                onClick={() => testCallMutation.mutate('groq')}
                className="px-3 py-1.5 text-xs font-medium rounded-lg bg-amber-50 text-amber-600 dark:bg-amber-950/50 dark:text-amber-400 hover:bg-amber-100 transition-colors"
              >
                Test LLM
              </button>
            </div>

            <div className="grid grid-cols-3 gap-3 p-4 rounded-xl bg-secondary/40 text-center">
              <div>
                <div className="text-xs text-muted-foreground font-medium">Prompt Tokens</div>
                <div className="text-lg font-bold text-foreground mt-0.5">
                  {(groq?.totalPromptTokens ?? 0).toLocaleString()}
                </div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground font-medium">Completion Tokens</div>
                <div className="text-lg font-bold text-foreground mt-0.5">
                  {(groq?.totalCompletionTokens ?? 0).toLocaleString()}
                </div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground font-medium">Estimated Cost</div>
                <div className="text-lg font-bold text-amber-600 dark:text-amber-400 mt-0.5">
                  ${groq?.estimatedCostUsd ?? 0}
                </div>
              </div>
            </div>

            {/* Recent Groq Log Table */}
            <div className="space-y-3">
              <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                Recent Groq LLM Invocations
              </h3>
              <div className="divide-y divide-border/40 border border-border/40 rounded-xl overflow-hidden text-xs">
                {groq?.recentCalls && groq.recentCalls.length > 0 ? (
                  groq.recentCalls.map((log) => (
                    <div key={log.id} className="p-3 flex items-center justify-between hover:bg-secondary/20 transition-colors">
                      <div className="space-y-0.5">
                        <div className="font-medium text-foreground truncate max-w-[240px]">
                          {log.purpose || 'LLM Generation'}
                        </div>
                        <div className="text-[11px] font-mono text-muted-foreground truncate max-w-[240px]">
                          {log.model}
                        </div>
                      </div>
                      <div className="flex items-center gap-3 text-right">
                        <div>
                          <div className="font-mono text-foreground font-semibold">{log.tokens} tok</div>
                          <div className="text-[10px] text-muted-foreground">{log.latencyMs}ms</div>
                        </div>
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold uppercase bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
                          {log.status}
                        </span>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="p-4 text-center text-muted-foreground text-xs">
                    No recent Groq API calls logged yet. Run a test call or submit a research query.
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
