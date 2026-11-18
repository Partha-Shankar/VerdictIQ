import React, { useState, useEffect } from 'react';
import { useSessionState, clearSessionState } from '@/lib/hooks/useSessionState';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  FileText,
  Download,
  Edit3,
  CheckCircle2,
  Sparkles,
  Scale,
  Plus,
  Trash2,
  Copy,
  Check,
  RefreshCw,
  Printer,
  ChevronDown,
  ChevronUp,
  FileDown,
  ExternalLink,
  BookOpen,
} from 'lucide-react';
import { draftsApi, DraftModel, DraftTemplateInfo, ChronologyEntry } from '@/lib/api/drafts.api';
import { researchApi } from '@/lib/api/research.api';
import { cn } from '@/lib/utils/cn';
import { toast } from 'sonner';
import { describeApiError } from '@/lib/utils/apiError';

const EXAMPLE = {
  court: 'IN THE HIGH COURT OF DELHI AT NEW DELHI',
  petitioner: 'e.g. Ramesh Sharma, S/o …, aged about 42 years, R/o …',
  respondent: 'e.g. State (NCT of Delhi) through SHO, P.S. …',
  caseFacts: 'e.g. The applicant is named in an FIR under Sections 420/406 IPC arising out of a commercial dispute over delayed software delivery; all records are documentary; no custodial interrogation is needed…',
  firDetails: 'e.g. FIR No. …/2026, P.S. …',
  statutorySections: 'e.g. Section 438 CrPC, Section 420 IPC, Article 21',
};

export function LegalDraftPage() {
  const [searchParams] = useSearchParams();
  const initialSessionId = searchParams.get('sessionId') || '';

  // ── States ───────────────────────────────────────────────────────────── //
  // Form + draft persist for the browser session (Back/Forward or visiting another page must not lose work).
  // No fictional client data is pre-filled: the example is shown as placeholders and via "Use example".
  const [selectedTemplate, setSelectedTemplate] = useSessionState<string>('vq.draft.template', 'anticipatory_bail');
  const [court, setCourt] = useSessionState<string>('vq.draft.court', '');
  const [petitioner, setPetitioner] = useSessionState<string>('vq.draft.petitioner', '');
  const [respondent, setRespondent] = useSessionState<string>('vq.draft.respondent', '');
  const [caseFacts, setCaseFacts] = useSessionState<string>('vq.draft.facts', '');
  const [firDetails, setFirDetails] = useSessionState<string>('vq.draft.fir', '');
  const [statutorySections, setStatutorySections] = useSessionState<string>('vq.draft.sections', '');
  const [sessionId, setSessionId] = useState<string>(initialSessionId);
  // No invented advocate details: left blank (the draft prints "______" for anything not supplied).
  const [advocateName, setAdvocateName] = useState<string>('');
  const [advocateEnrollment, setAdvocateEnrollment] = useState<string>('');
  const [advocateAddress, setAdvocateAddress] = useState<string>('');
  const [interimReliefNeeded, setInterimReliefNeeded] = useState<boolean>(true);

  // Generation & Editing States
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [isDownloadingPdf, setIsDownloadingPdf] = useState<boolean>(false);
  const [draft, setDraft] = useSessionState<DraftModel | null>('vq.draft.result', null);
  const [viewMode, setViewMode] = useState<'editor' | 'preview'>('editor');

  const loadExample = () => {
    setCourt(EXAMPLE.court);
    setPetitioner(EXAMPLE.petitioner);
    setRespondent(EXAMPLE.respondent);
    setCaseFacts(EXAMPLE.caseFacts);
    setFirDetails(EXAMPLE.firDetails);
    setStatutorySections(EXAMPLE.statutorySections);
  };
  const startOver = () => {
    clearSessionState('vq.draft.');
    setCourt(''); setPetitioner(''); setRespondent(''); setCaseFacts(''); setFirDetails(''); setStatutorySections('');
    setDraft(null);
  };
  const [copied, setCopied] = useState<boolean>(false);
  const [activeAccordion, setActiveAccordion] = useState<string>('grounds');

  // Load Templates
  const { data: templates = [] } = useQuery({
    queryKey: ['draft-templates'],
    queryFn: draftsApi.getTemplates,
  });

  // Load Past Sessions for optional import
  const { data: pastSessions } = useQuery({
    queryKey: ['research-sessions-list'],
    queryFn: () => researchApi.listSessions(1, 10),
  });

  // Safely extract past research sessions list whether returned as { data: [...] } or { items: [...] }
  const sessionsList = Array.isArray(pastSessions?.data)
    ? pastSessions.data
    : Array.isArray((pastSessions as unknown as { items?: unknown[] })?.items)
    ? (((pastSessions as unknown as { items: unknown[] }).items as unknown) as typeof pastSessions.data)
    : [];

  // Auto-fill from research session if requested
  const { data: sessionDetail } = useQuery({
    queryKey: ['research-session', sessionId],
    queryFn: () => researchApi.getSession(sessionId),
    enabled: Boolean(sessionId),
  });

  useEffect(() => {
    if (sessionDetail) {
      if (sessionDetail.caseFacts) {
        setCaseFacts(sessionDetail.caseFacts);
      }
      {
        // Sections identified from the user's own facts (not from the precedents' issues).
        const detected = (sessionDetail.aiAnalysis?.relevantSections ?? []).slice(0, 4);
        if (detected.length) {
          // Merge without duplicates (the form persists across visits, so this effect can run again).
          setStatutorySections((prev) => {
            const have = prev.split(',').map((x) => x.trim()).filter(Boolean);
            const merged = [...have, ...detected.filter((d) => !have.some((h) => h.toLowerCase() === d.toLowerCase()))];
            return merged.join(', ');
          });
        }
      }
    }
  }, [sessionDetail]);

  const handleTemplateSelect = (template: DraftTemplateInfo) => {
    setSelectedTemplate(template.id);
    setCourt(template.defaultCourt);
    setCaseFacts(template.sampleFacts);
    setStatutorySections(template.keySections.join(', '));
  };

  const handleGenerate = async () => {
    setIsGenerating(true);
    try {
      const generated = await draftsApi.generateDraft({
        draftType: selectedTemplate,
        court,
        petitioner,
        respondent,
        caseFacts,
        firDetails: firDetails || undefined,
        statutorySections: statutorySections.split(',').map((s) => s.trim()).filter(Boolean),
        sessionId: sessionId || undefined,
        advocateName,
        advocateEnrollment,
        advocateAddress,
        interimReliefNeeded,
      });
      setDraft(generated);
      setViewMode('editor');
    } catch (err) {
      console.error('Failed to generate draft', err);
      toast.error(describeApiError(err));
    } finally {
      setIsGenerating(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!draft) return;
    setIsDownloadingPdf(true);
    try {
      const blob = await draftsApi.exportPdf(draft);
      const filename = `${draft.draftType}_${draft.matterTitle.slice(0, 25).replace(/\s+/g, '_')}.pdf`;
      draftsApi.downloadPdfBlob(blob, filename);
    } catch (err) {
      console.error('Failed to export PDF', err);
      toast.error(describeApiError(err, 'Could not create the PDF. Please retry.'));
    } finally {
      setIsDownloadingPdf(false);
    }
  };

  const handleCopyText = () => {
    if (!draft) return;
    const textContent = `
${draft.courtHeader}
${draft.caseNumber}

IN THE MATTER OF:
PETITIONER:
${draft.petitioner}
...VERSUS...
RESPONDENT:
${draft.respondent}

${draft.matterTitle}

SYNOPSIS & URGENT GROUNDS:
${draft.synopsis}

LIST OF DATES & EVENTS:
${draft.chronology.map((c) => `${c.date}: ${c.event}`).join('\n')}

STATEMENT OF FACTS:
${draft.facts.join('\n\n')}

GROUNDS:
${draft.grounds.map((g, i) => `${String.fromCharCode(65 + i)}. ${g}`).join('\n\n')}

PRAYER:
${draft.interimPrayer ? `AD-INTERIM PRAYER:\n${draft.interimPrayer}\n\n` : ''}MAIN PRAYER:\n${draft.mainPrayer}

VERIFICATION:
${draft.verification}

FILED BY:
${draft.advocateName}
${draft.advocateEnrollment}
${draft.advocateAddress}
    `.trim();

    navigator.clipboard.writeText(textContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Helper mutators for interactive draft editing
  const updateDraftField = <K extends keyof DraftModel>(key: K, value: DraftModel[K]) => {
    if (!draft) return;
    setDraft({ ...draft, [key]: value });
  };

  const updateChronologyItem = (index: number, field: 'date' | 'event', val: string) => {
    if (!draft) return;
    const next = [...draft.chronology];
    next[index] = { ...next[index], [field]: val };
    updateDraftField('chronology', next);
  };

  const addChronologyItem = () => {
    if (!draft) return;
    updateDraftField('chronology', [...draft.chronology, { date: 'New Date', event: 'Event details' }]);
  };

  const removeChronologyItem = (index: number) => {
    if (!draft) return;
    updateDraftField('chronology', draft.chronology.filter((_, i) => i !== index));
  };

  const updateGround = (index: number, val: string) => {
    if (!draft) return;
    const next = [...draft.grounds];
    next[index] = val;
    updateDraftField('grounds', next);
  };

  const addGround = () => {
    if (!draft) return;
    updateDraftField('grounds', [
      ...draft.grounds,
      'BECAUSE the fundamental rights of the Petitioner guaranteed under Article 21 of the Constitution are being severely jeopardized without authority of law.',
    ]);
  };

  const removeGround = (index: number) => {
    if (!draft) return;
    updateDraftField('grounds', draft.grounds.filter((_, i) => i !== index));
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-8">
      {/* ── Page Header ────────────────────────────────────────────── */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-outline-variant/30 pb-6">
        <div>
          <div className="flex items-center gap-2 mb-1.5">
            <span className="p-2 rounded-xl bg-primary/10 text-primary border border-primary/20">
              <Scale size={22} />
            </span>
            <h1 className="text-2xl font-bold text-on-surface">AI-Powered Legal Draft Generator</h1>
          </div>
          <p className="text-sm text-on-surface-variant max-w-2xl">
            Draft customized High Court & Sessions Court petitions, writ applications, and statutory notices
            grounded in BNS / BNSS provisions and landmark precedents, with live review and court-ready PDF export.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-full bg-emerald-500/10 text-emerald-600 border border-emerald-500/20">
            <CheckCircle2 size={14} /> Dual IPC/BNS citation
          </span>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-full bg-primary/10 text-primary border border-primary/20">
            <FileDown size={14} /> Court A4 PDF
          </span>
        </div>
      </div>

      {/* ── Step 1: Draft Configuration ────────────────────────────── */}
      <section className="bg-surface-container-lowest rounded-2xl border border-outline-variant p-6 space-y-6 shadow-sm">
        <div className="flex items-center justify-between border-b border-outline-variant/30 pb-4">
          <div className="flex items-center gap-2.5">
            <span className="w-7 h-7 rounded-full bg-primary text-on-primary text-xs font-bold flex items-center justify-center">
              1
            </span>
            <h2 className="text-lg font-bold text-on-surface">Select Pleading Type & Enter Case Details</h2>
            <div className="ml-auto flex items-center gap-2">
              <button type="button" onClick={loadExample} className="text-xs text-primary underline">Use example</button>
              <button type="button" onClick={startOver} className="text-xs text-on-surface-variant underline">Clear form</button>
            </div>
          </div>

          {/* Optional Session Import */}
          {sessionsList.length > 0 && (
            <div className="flex items-center gap-2 text-xs">
              <span className="text-on-surface-variant font-medium">Link Research Session:</span>
              <select
                value={sessionId}
                onChange={(e) => setSessionId(e.target.value)}
                className="bg-surface-container border border-outline-variant rounded-lg px-2.5 py-1 text-xs text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              >
                <option value="">None (Standalone Draft)</option>
                {sessionsList.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.title ? s.title.slice(0, 30) : s.id}...
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        {/* Template Selector Cards */}
        <div>
          <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-3">
            Pleading Type Template
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {templates.map((tpl) => {
              const isSelected = selectedTemplate === tpl.id;
              return (
                <button
                  key={tpl.id}
                  type="button"
                  onClick={() => handleTemplateSelect(tpl)}
                  className={cn(
                    'text-left p-3.5 rounded-xl border transition-all flex flex-col justify-between',
                    isSelected
                      ? 'border-primary bg-primary/5 ring-1 ring-primary shadow-sm'
                      : 'border-outline-variant hover:border-outline hover:bg-surface-container/50'
                  )}
                >
                  <div>
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-xs font-bold text-on-surface line-clamp-1">{tpl.name}</span>
                      <span className="text-[10px] uppercase font-bold px-1.5 py-0.5 rounded bg-surface-container text-on-surface-variant">
                        {tpl.category.split(' ')[0]}
                      </span>
                    </div>
                    <p className="text-xs text-on-surface-variant line-clamp-2">{tpl.description}</p>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1">
                    {tpl.keySections.slice(0, 2).map((sec) => (
                      <span key={sec} className="text-[10px] px-1.5 py-0.5 rounded bg-surface-container text-primary font-mono">
                        {sec}
                      </span>
                    ))}
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Form Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
          {/* Court */}
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-on-surface mb-1">Target Court / Forum</label>
            <input
              type="text"
              value={court}
              onChange={(e) => setCourt(e.target.value)}
              className="w-full text-sm rounded-lg border border-outline-variant bg-surface-container px-3 py-2 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              placeholder="e.g. IN THE HIGH COURT OF JUDICATURE AT NEW DELHI"
            />
          </div>

          {/* Petitioner */}
          <div>
            <label className="block text-xs font-semibold text-on-surface mb-1">Petitioner / Applicant Particulars</label>
            <textarea
              rows={2}
              value={petitioner}
              onChange={(e) => setPetitioner(e.target.value)}
              className="w-full text-sm rounded-lg border border-outline-variant bg-surface-container px-3 py-2 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              placeholder="Name, age, parentage, full residential address"
            />
          </div>

          {/* Respondent */}
          <div>
            <label className="block text-xs font-semibold text-on-surface mb-1">Respondent / Opposite Party</label>
            <textarea
              rows={2}
              value={respondent}
              onChange={(e) => setRespondent(e.target.value)}
              className="w-full text-sm rounded-lg border border-outline-variant bg-surface-container px-3 py-2 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              placeholder="State of X / Complainant name and address"
            />
          </div>

          {/* FIR Details */}
          <div>
            <label className="block text-xs font-semibold text-on-surface mb-1">FIR / Case Details (Optional)</label>
            <input
              type="text"
              value={firDetails}
              onChange={(e) => setFirDetails(e.target.value)}
              className="w-full text-sm rounded-lg border border-outline-variant bg-surface-container px-3 py-2 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              placeholder="e.g. FIR No. 102/2026, P.S. Vasant Kunj"
            />
          </div>

          {/* Statutory Sections */}
          <div>
            <label className="block text-xs font-semibold text-on-surface mb-1">Statutory Sections Involved</label>
            <input
              type="text"
              value={statutorySections}
              onChange={(e) => setStatutorySections(e.target.value)}
              className="w-full text-sm rounded-lg border border-outline-variant bg-surface-container px-3 py-2 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              placeholder="e.g. Section 438 CrPC / 482 BNSS, Article 21"
            />
          </div>

          {/* Case Facts */}
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-on-surface mb-1">
              Factual Background & Circumstances
            </label>
            <textarea
              rows={4}
              value={caseFacts}
              onChange={(e) => setCaseFacts(e.target.value)}
              className="w-full text-sm rounded-lg border border-outline-variant bg-surface-container px-3 py-2 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
              placeholder="Narrate the chronological sequence of events, commercial context, delay in FIR, parity, or absence of custodial requirement..."
            />
          </div>

          {/* Advocate Details */}
          <div>
            <label className="block text-xs font-semibold text-on-surface mb-1">Advocate / Counsel Name</label>
            <input
              type="text"
              value={advocateName}
              placeholder="e.g. Advocate A. Sharma"
              onChange={(e) => setAdvocateName(e.target.value)}
              className="w-full text-sm rounded-lg border border-outline-variant bg-surface-container px-3 py-2 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-on-surface mb-1">Enrollment & Chamber</label>
            <input
              type="text"
              value={advocateEnrollment}
              placeholder="Enrollment no. (Bar Council) — leave blank to fill later"
              onChange={(e) => setAdvocateEnrollment(e.target.value)}
              className="w-full text-sm rounded-lg border border-outline-variant bg-surface-container px-3 py-2 text-on-surface focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
        </div>

        {/* Action Button */}
        <div className="flex items-center justify-between pt-4 border-t border-outline-variant/30">
          <label className="flex items-center gap-2 text-xs text-on-surface cursor-pointer select-none">
            <input
              type="checkbox"
              checked={interimReliefNeeded}
              onChange={(e) => setInterimReliefNeeded(e.target.checked)}
              className="rounded border-outline-variant text-primary focus:ring-primary h-4 w-4"
            />
            <span>Include Ad-Interim Relief Prayer (Stay on Arrest / Coercive Action)</span>
          </label>

          <button
            type="button"
            onClick={handleGenerate}
            disabled={isGenerating || !caseFacts.trim()}
            className={cn(
              'inline-flex items-center gap-2 px-6 py-2.5 rounded-xl font-semibold text-sm transition-all',
              'bg-primary text-on-primary shadow-md hover:bg-primary/90 disabled:opacity-50'
            )}
          >
            {isGenerating ? (
              <>
                <RefreshCw size={16} className="animate-spin" /> Generating Court Draft...
              </>
            ) : (
              <>
                <Sparkles size={16} /> Generate Legal Draft
              </>
            )}
          </button>
        </div>
      </section>

      {/* ── Step 2: Interactive Review, Live Editor & PDF Export ─────── */}
      {draft && (
        <section className="bg-surface-container-lowest rounded-2xl border border-outline-variant p-6 space-y-6 shadow-sm">
          {/* Step Header & Toolbar */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-outline-variant/30 pb-4">
            <div className="flex items-center gap-2.5">
              <span className="w-7 h-7 rounded-full bg-emerald-600 text-white text-xs font-bold flex items-center justify-center">
                2
              </span>
              <div>
                <h2 className="text-lg font-bold text-on-surface">Review, Edit & Export Draft</h2>
                <p className="text-xs text-on-surface-variant">
                  Click any section to edit text live. Changes will be reflected directly in the exported PDF.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {/* View Mode Toggle */}
              <div className="inline-flex rounded-lg border border-outline-variant bg-surface-container p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setViewMode('editor')}
                  className={cn(
                    'px-3 py-1 rounded-md font-medium transition-colors flex items-center gap-1.5',
                    viewMode === 'editor' ? 'bg-surface-container-lowest text-primary shadow-xs' : 'text-on-surface-variant'
                  )}
                >
                  <Edit3 size={13} /> Section Editor
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode('preview')}
                  className={cn(
                    'px-3 py-1 rounded-md font-medium transition-colors flex items-center gap-1.5',
                    viewMode === 'preview' ? 'bg-surface-container-lowest text-primary shadow-xs' : 'text-on-surface-variant'
                  )}
                >
                  <BookOpen size={13} /> Pleading Preview
                </button>
              </div>

              {/* Copy Button */}
              <button
                type="button"
                onClick={handleCopyText}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-outline-variant text-xs font-medium text-on-surface hover:bg-surface-container transition-colors"
              >
                {copied ? <Check size={14} className="text-emerald-500" /> : <Copy size={14} />}
                {copied ? 'Copied' : 'Copy Text'}
              </button>

              {/* Download PDF Button */}
              <button
                type="button"
                onClick={handleDownloadPdf}
                disabled={isDownloadingPdf}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 shadow-sm transition-colors disabled:opacity-50"
              >
                {isDownloadingPdf ? (
                  <RefreshCw size={14} className="animate-spin" />
                ) : (
                  <Download size={14} />
                )}
                Download Court PDF
              </button>
            </div>
          </div>

          {/* ── Mode 1: Interactive Section Editor ────────────────────── */}
          {viewMode === 'editor' && (
            <div className="space-y-4">
              {/* 1. Court Header & Cause Title */}
              <div className="border border-outline-variant rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setActiveAccordion(activeAccordion === 'header' ? '' : 'header')}
                  className="w-full flex items-center justify-between p-4 bg-surface-container/30 hover:bg-surface-container/50 text-left font-semibold text-sm text-on-surface"
                >
                  <span>I. Court Heading & Matter Title</span>
                  {activeAccordion === 'header' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </button>
                {activeAccordion === 'header' && (
                  <div className="p-4 space-y-3 bg-surface-container-lowest">
                    <div>
                      <label className="block text-xs text-on-surface-variant mb-1 font-medium">Court Header</label>
                      <input
                        type="text"
                        value={draft.courtHeader}
                        onChange={(e) => updateDraftField('courtHeader', e.target.value)}
                        className="w-full text-xs font-semibold rounded-md border border-outline-variant bg-surface-container p-2 text-on-surface"
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-on-surface-variant mb-1 font-medium">Case Number Line</label>
                      <input
                        type="text"
                        value={draft.caseNumber}
                        onChange={(e) => updateDraftField('caseNumber', e.target.value)}
                        className="w-full text-xs font-mono rounded-md border border-outline-variant bg-surface-container p-2 text-on-surface"
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-on-surface-variant mb-1 font-medium">Petition Title</label>
                      <textarea
                        rows={2}
                        value={draft.matterTitle}
                        onChange={(e) => updateDraftField('matterTitle', e.target.value)}
                        className="w-full text-xs font-semibold rounded-md border border-outline-variant bg-surface-container p-2 text-on-surface"
                      />
                    </div>
                  </div>
                )}
              </div>

              {/* 2. Synopsis & Grounds */}
              <div className="border border-outline-variant rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setActiveAccordion(activeAccordion === 'synopsis' ? '' : 'synopsis')}
                  className="w-full flex items-center justify-between p-4 bg-surface-container/30 hover:bg-surface-container/50 text-left font-semibold text-sm text-on-surface"
                >
                  <span>II. Synopsis & Urgent Grounds</span>
                  {activeAccordion === 'synopsis' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </button>
                {activeAccordion === 'synopsis' && (
                  <div className="p-4 bg-surface-container-lowest">
                    <textarea
                      rows={4}
                      value={draft.synopsis}
                      onChange={(e) => updateDraftField('synopsis', e.target.value)}
                      className="w-full text-xs rounded-md border border-outline-variant bg-surface-container p-2.5 text-on-surface leading-relaxed"
                    />
                  </div>
                )}
              </div>

              {/* 3. Chronology of Dates & Events */}
              <div className="border border-outline-variant rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setActiveAccordion(activeAccordion === 'chronology' ? '' : 'chronology')}
                  className="w-full flex items-center justify-between p-4 bg-surface-container/30 hover:bg-surface-container/50 text-left font-semibold text-sm text-on-surface"
                >
                  <span>III. List of Dates & Events ({draft.chronology.length} entries)</span>
                  {activeAccordion === 'chronology' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </button>
                {activeAccordion === 'chronology' && (
                  <div className="p-4 space-y-3 bg-surface-container-lowest">
                    {draft.chronology.map((c, idx) => (
                      <div key={idx} className="flex items-start gap-2">
                        <input
                          type="text"
                          value={c.date}
                          onChange={(e) => updateChronologyItem(idx, 'date', e.target.value)}
                          className="w-32 text-xs font-mono rounded border border-outline-variant bg-surface-container p-1.5 text-on-surface"
                          placeholder="Date"
                        />
                        <textarea
                          rows={2}
                          value={c.event}
                          onChange={(e) => updateChronologyItem(idx, 'event', e.target.value)}
                          className="flex-1 text-xs rounded border border-outline-variant bg-surface-container p-1.5 text-on-surface"
                          placeholder="Event description"
                        />
                        <button
                          type="button"
                          onClick={() => removeChronologyItem(idx)}
                          className="p-1.5 text-rose-500 hover:bg-rose-500/10 rounded"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={addChronologyItem}
                      className="inline-flex items-center gap-1.5 text-xs text-primary font-medium hover:underline pt-1"
                    >
                      <Plus size={14} /> Add Chronology Item
                    </button>
                  </div>
                )}
              </div>

              {/* 4. Grounds for Relief */}
              <div className="border border-outline-variant rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setActiveAccordion(activeAccordion === 'grounds' ? '' : 'grounds')}
                  className="w-full flex items-center justify-between p-4 bg-surface-container/30 hover:bg-surface-container/50 text-left font-semibold text-sm text-on-surface"
                >
                  <span>IV. Grounds for Relief ({draft.grounds.length} Grounds)</span>
                  {activeAccordion === 'grounds' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </button>
                {activeAccordion === 'grounds' && (
                  <div className="p-4 space-y-3 bg-surface-container-lowest">
                    {draft.grounds.map((g, idx) => (
                      <div key={idx} className="flex items-start gap-2">
                        <span className="w-6 pt-1.5 text-xs font-bold text-primary font-mono">
                          {String.fromCharCode(65 + idx)}.
                        </span>
                        <textarea
                          rows={2}
                          value={g}
                          onChange={(e) => updateGround(idx, e.target.value)}
                          className="flex-1 text-xs rounded border border-outline-variant bg-surface-container p-2 text-on-surface leading-relaxed"
                        />
                        <button
                          type="button"
                          onClick={() => removeGround(idx)}
                          className="p-1.5 text-rose-500 hover:bg-rose-500/10 rounded"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={addGround}
                      className="inline-flex items-center gap-1.5 text-xs text-primary font-medium hover:underline pt-1"
                    >
                      <Plus size={14} /> Add Ground (BECAUSE...)
                    </button>
                  </div>
                )}
              </div>

              {/* 5. Precedents Cited */}
              {draft.precedentsCited.length > 0 && (
                <div className="border border-outline-variant rounded-xl overflow-hidden">
                  <button
                    type="button"
                    onClick={() => setActiveAccordion(activeAccordion === 'precedents' ? '' : 'precedents')}
                    className="w-full flex items-center justify-between p-4 bg-surface-container/30 hover:bg-surface-container/50 text-left font-semibold text-sm text-on-surface"
                  >
                    <span>V. Binding Precedents & Legal Ratios ({draft.precedentsCited.length} Cited)</span>
                    {activeAccordion === 'precedents' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                  </button>
                  {activeAccordion === 'precedents' && (
                    <div className="p-4 space-y-2 bg-surface-container-lowest">
                      {draft.precedentsCited.map((p, idx) => (
                        <div key={idx} className="p-2.5 rounded-lg bg-surface-container text-xs text-on-surface border border-outline-variant/60">
                          {p}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* 6. Prayer & Ad-Interim Relief */}
              <div className="border border-outline-variant rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setActiveAccordion(activeAccordion === 'prayer' ? '' : 'prayer')}
                  className="w-full flex items-center justify-between p-4 bg-surface-container/30 hover:bg-surface-container/50 text-left font-semibold text-sm text-on-surface"
                >
                  <span>VI. Prayer & Ad-Interim Relief</span>
                  {activeAccordion === 'prayer' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </button>
                {activeAccordion === 'prayer' && (
                  <div className="p-4 space-y-3 bg-surface-container-lowest">
                    {draft.interimPrayer !== null && (
                      <div>
                        <label className="block text-xs font-semibold text-amber-600 mb-1">
                          Ad-Interim Ex-Parte Relief
                        </label>
                        <textarea
                          rows={2}
                          value={draft.interimPrayer || ''}
                          onChange={(e) => updateDraftField('interimPrayer', e.target.value)}
                          className="w-full text-xs rounded border border-outline-variant bg-surface-container p-2 text-on-surface"
                        />
                      </div>
                    )}
                    <div>
                      <label className="block text-xs font-semibold text-on-surface mb-1">Main / Final Prayer</label>
                      <textarea
                        rows={4}
                        value={draft.mainPrayer}
                        onChange={(e) => updateDraftField('mainPrayer', e.target.value)}
                        className="w-full text-xs rounded border border-outline-variant bg-surface-container p-2 text-on-surface leading-relaxed"
                      />
                    </div>
                  </div>
                )}
              </div>

              {/* 7. Verification Clause */}
              <div className="border border-outline-variant rounded-xl overflow-hidden">
                <button
                  type="button"
                  onClick={() => setActiveAccordion(activeAccordion === 'verification' ? '' : 'verification')}
                  className="w-full flex items-center justify-between p-4 bg-surface-container/30 hover:bg-surface-container/50 text-left font-semibold text-sm text-on-surface"
                >
                  <span>VII. Verification Affidavit & Advocate Sign-off</span>
                  {activeAccordion === 'verification' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                </button>
                {activeAccordion === 'verification' && (
                  <div className="p-4 space-y-3 bg-surface-container-lowest">
                    <textarea
                      rows={3}
                      value={draft.verification}
                      onChange={(e) => updateDraftField('verification', e.target.value)}
                      className="w-full text-xs rounded border border-outline-variant bg-surface-container p-2 text-on-surface leading-relaxed"
                    />
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ── Mode 2: Court Pleading Paper Preview ──────────────────── */}
          {viewMode === 'preview' && (
            <div className="p-8 bg-surface-container-lowest border border-outline-variant rounded-xl font-serif text-sm text-neutral-900 shadow-sm leading-relaxed max-w-4xl mx-auto space-y-6">
              {/* Header */}
              <div className="text-center space-y-1">
                <div className="font-bold tracking-wide uppercase text-base">{draft.courtHeader}</div>
                <div className="font-bold uppercase tracking-wider text-xs">{draft.caseNumber}</div>
              </div>

              {/* Parties */}
              <div className="space-y-2 border-y border-neutral-300 py-3 text-xs">
                <div className="font-bold">IN THE MATTER OF:</div>
                <div className="pl-4 font-semibold">{draft.petitioner}</div>
                <div className="text-center font-bold italic py-1">...PETITIONER / APPLICANT</div>
                <div className="text-center font-bold py-1">VERSUS</div>
                <div className="pl-4 font-semibold">{draft.respondent}</div>
                <div className="text-center font-bold italic py-1">...RESPONDENT / STATE</div>
              </div>

              {/* Matter Title */}
              <div className="text-center font-bold uppercase text-xs tracking-wide underline underline-offset-4 py-1">
                {draft.matterTitle}
              </div>

              {/* Synopsis */}
              <div className="space-y-2 text-xs">
                <div className="font-bold uppercase tracking-wider text-[11px] border-b border-neutral-200 pb-1">
                  I. SYNOPSIS & URGENT GROUNDS
                </div>
                <p className="text-justify indent-6">{draft.synopsis}</p>
              </div>

              {/* List of Dates */}
              {draft.chronology.length > 0 && (
                <div className="space-y-2 text-xs">
                  <div className="font-bold uppercase tracking-wider text-[11px] border-b border-neutral-200 pb-1">
                    II. LIST OF DATES & EVENTS
                  </div>
                  <div className="space-y-1">
                    {draft.chronology.map((c, i) => (
                      <div key={i} className="flex gap-4">
                        <span className="font-bold w-24 shrink-0">{c.date}</span>
                        <span>{c.event}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Grounds */}
              <div className="space-y-2 text-xs">
                <div className="font-bold uppercase tracking-wider text-[11px] border-b border-neutral-200 pb-1">
                  III. GROUNDS FOR RELIEF
                </div>
                <div className="space-y-2">
                  {draft.grounds.map((g, i) => (
                    <div key={i} className="text-justify flex gap-2">
                      <span className="font-bold shrink-0">{String.fromCharCode(65 + i)}.</span>
                      <span>{g.startsWith('BECAUSE') ? g : `BECAUSE ${g}`}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Prayer */}
              <div className="space-y-2 text-xs">
                <div className="font-bold uppercase tracking-wider text-[11px] border-b border-neutral-200 pb-1">
                  IV. PRAYER
                </div>
                {draft.interimPrayer && (
                  <div className="mb-2">
                    <span className="font-bold">AD-INTERIM RELIEF: </span>
                    <span>{draft.interimPrayer}</span>
                  </div>
                )}
                <div>
                  <span className="font-bold">MAIN PRAYER: </span>
                  <div className="whitespace-pre-line mt-1">{draft.mainPrayer}</div>
                </div>
              </div>

              {/* Verification & Signature */}
              <div className="space-y-4 text-xs pt-4 border-t border-neutral-300">
                <div>
                  <div className="font-bold uppercase text-[11px] mb-1">VERIFICATION</div>
                  <p className="text-justify">{draft.verification}</p>
                </div>

                <div className="flex justify-between items-end pt-6">
                  <div className="text-left font-bold">
                    <div>FILED BY:</div>
                    <div>{draft.advocateName}</div>
                    <div className="font-normal">{draft.advocateEnrollment}</div>
                    <div className="font-normal">{draft.advocateAddress}</div>
                  </div>
                  <div className="text-right font-bold">
                    <div>PETITIONER / DEPONENT</div>
                  </div>
                </div>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
}

export default LegalDraftPage;
