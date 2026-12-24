import {ChangeEvent, useMemo, useRef, useState} from 'react';
import {Copy, Download, Plus, RotateCcw, Search, Trash2, Upload} from 'lucide-react';
import {
  AgentConfig,
  AgentRegistryDocument,
  FREE_TIER_MODELS,
  STARTER_REGISTRY,
  VOICE_PRESETS,
} from '../types';

interface AgentEditorViewProps {
  registry: AgentRegistryDocument;
  onChangeRegistry: (next: AgentRegistryDocument) => void;
}

const ID_RE = /^[a-z0-9][a-z0-9_-]{1,62}$/;
const HEX_RE = /^#[0-9A-Fa-f]{6}$/;

export function AgentEditorView({registry, onChangeRegistry}: AgentEditorViewProps) {
  const [search, setSearch] = useState('');
  const [selectedId, setSelectedId] = useState<string>(registry.agents[0]?.id || '');
  const [isCreating, setIsCreating] = useState(false);
  const [draft, setDraft] = useState<AgentConfig>(
    () => ({...(registry.agents[0] || STARTER_REGISTRY.agents[0])}),
  );
  const [feedback, setFeedback] = useState<{type: 'ok' | 'error'; text: string} | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const filteredAgents = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) {
      return registry.agents;
    }
    return registry.agents.filter(
      (a) =>
        a.name.toLowerCase().includes(q) ||
        a.id.toLowerCase().includes(q) ||
        a.domain.toLowerCase().includes(q) ||
        a.hotkey.toLowerCase().includes(q),
    );
  }, [registry.agents, search]);

  const selectAgent = (agent: AgentConfig) => {
    setIsCreating(false);
    setSelectedId(agent.id);
    setDraft({...agent});
    setFeedback(null);
  };

  const startCreate = () => {
    setIsCreating(true);
    setSelectedId('');
    setDraft({
      id: '',
      name: '',
      domain: '',
      system_prompt: '',
      accent_color: '#0D9488',
      voice_preset: 'en-US-AriaNeural',
      hotkey: '',
      gemini_free_model: 'gemini-3.5-flash-lite',
      vision_on_demand: true,
      dictation_enabled: true,
      grounding_enabled: false,
    });
    setFeedback(null);
  };

  const validateDraft = (candidate: AgentConfig, originalId: string | null): string | null => {
    if (!ID_RE.test(candidate.id)) {
      return 'Agent ID must be 2-63 lowercase letters, numbers, hyphens, or underscores.';
    }
    if (!candidate.name.trim()) {
      return 'Agent name is required.';
    }
    if (!candidate.domain.trim()) {
      return 'Agent domain is required.';
    }
    if (!candidate.system_prompt.trim()) {
      return 'System prompt is required.';
    }
    if (!HEX_RE.test(candidate.accent_color)) {
      return 'Accent color must be a #RRGGBB hex value.';
    }
    if (
      registry.agents.some(
        (a) => a.id === candidate.id && (originalId === null || a.id !== originalId),
      )
    ) {
      return `Agent ID "${candidate.id}" already exists.`;
    }
    const hk = candidate.hotkey.trim().toLowerCase();
    if (hk) {
      if (hk === registry.dictation_hotkey.toLowerCase()) {
        return `Hotkey "${hk}" is reserved for Dictation.`;
      }
      const owner = registry.agents.find(
        (a) =>
          a.hotkey.toLowerCase() === hk && (originalId === null || a.id !== originalId),
      );
      if (owner) {
        return `Hotkey "${hk}" is already assigned to ${owner.name}.`;
      }
    }
    return null;
  };

  const handleSave = () => {
    const clean: AgentConfig = {
      ...draft,
      id: draft.id.trim().toLowerCase(),
      name: draft.name.trim(),
      domain: draft.domain.trim(),
      system_prompt: draft.system_prompt.trim(),
      accent_color: draft.accent_color.trim().toUpperCase(),
      hotkey: draft.hotkey.trim().toLowerCase(),
      gemini_free_model: draft.gemini_free_model.trim(),
      voice_preset: draft.voice_preset.trim(),
    };

    const err = validateDraft(clean, isCreating ? null : selectedId);
    if (err) {
      setFeedback({type: 'error', text: err});
      return;
    }

    if (isCreating) {
      const next: AgentRegistryDocument = {
        ...registry,
        agents: [...registry.agents, clean],
      };
      onChangeRegistry(next);
      setIsCreating(false);
      setSelectedId(clean.id);
      setDraft(clean);
      setFeedback({type: 'ok', text: `Added "${clean.name}" to agents.json.`});
    } else {
      const nextAgents = registry.agents.map((a) => (a.id === selectedId ? clean : a));
      const nextDefault =
        registry.default_agent_id === selectedId ? clean.id : registry.default_agent_id;
      onChangeRegistry({
        ...registry,
        default_agent_id: nextDefault,
        agents: nextAgents,
      });
      setSelectedId(clean.id);
      setDraft(clean);
      setFeedback({type: 'ok', text: `Saved changes to "${clean.name}".`});
    }
  };

  const handleDuplicate = (agent: AgentConfig) => {
    let n = 2;
    while (registry.agents.some((a) => a.id === `${agent.id}-copy-${n}`)) {
      n += 1;
    }
    const clone: AgentConfig = {
      ...agent,
      id: `${agent.id}-copy-${n}`,
      name: `${agent.name} Copy ${n}`,
      hotkey: '',
    };
    onChangeRegistry({
      ...registry,
      agents: [...registry.agents, clone],
    });
    selectAgent(clone);
    setFeedback({type: 'ok', text: `Duplicated "${agent.name}" (hotkey cleared to avoid conflict).`});
  };

  const handleDelete = (agent: AgentConfig) => {
    if (registry.agents.length <= 1) {
      setFeedback({type: 'error', text: 'At least one agent must remain in agents.json.'});
      return;
    }
    const remaining = registry.agents.filter((a) => a.id !== agent.id);
    const nextDefault =
      registry.default_agent_id === agent.id ? remaining[0].id : registry.default_agent_id;
    onChangeRegistry({
      ...registry,
      default_agent_id: nextDefault,
      agents: remaining,
    });
    selectAgent(remaining[0]);
    setFeedback({type: 'ok', text: `Deleted "${agent.name}".`});
  };

  const handleExportJson = () => {
    const json = JSON.stringify(registry, null, 2) + '\n';
    const blob = new Blob([json], {type: 'application/json'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'agents.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleImportFile = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) {
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result));
        if (!parsed || !Array.isArray(parsed.agents) || parsed.agents.length === 0) {
          setFeedback({type: 'error', text: 'Invalid agents.json: missing non-empty agents array.'});
          return;
        }
        onChangeRegistry({
          schema_version: 1,
          default_agent_id: String(parsed.default_agent_id || parsed.agents[0].id),
          dictation_hotkey: String(parsed.dictation_hotkey || 'ctrl+alt+d').toLowerCase(),
          agents: parsed.agents,
        });
        selectAgent(parsed.agents[0]);
        setFeedback({type: 'ok', text: `Imported ${parsed.agents.length} agents from ${file.name}.`});
      } catch (err) {
        setFeedback({
          type: 'error',
          text: err instanceof Error ? `JSON error: ${err.message}` : 'Failed to parse JSON.',
        });
      }
    };
    reader.readAsText(file);
    e.target.value = '';
  };

  const handleReset = () => {
    onChangeRegistry(STARTER_REGISTRY);
    selectAgent(STARTER_REGISTRY.agents[0]);
    setFeedback({type: 'ok', text: 'Reset registry to JARVIS, ULTRON, and ARC LUNA - LUNASIGHT.'});
  };

  return (
    <div className="space-y-6">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Agent Registry (agents.json)</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Data-driven roster synced to your downloaded Windows bundle. Zero hardcoded agent logic.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            accept=".json,application/json"
            onChange={handleImportFile}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 cursor-pointer whitespace-nowrap"
          >
            <Upload className="w-3.5 h-3.5" />
            Import JSON
          </button>
          <button
            type="button"
            onClick={handleExportJson}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 cursor-pointer whitespace-nowrap"
          >
            <Download className="w-3.5 h-3.5" />
            Export agents.json
          </button>
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 cursor-pointer whitespace-nowrap"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reset Defaults
          </button>
        </div>
      </div>

      {feedback && (
        <div
          className={`px-4 py-2.5 rounded-lg border text-sm ${
            feedback.type === 'ok'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
              : 'bg-red-50 border-red-200 text-red-900'
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Main Split Editor */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Agent List */}
        <div className="lg:col-span-4 bg-white border border-slate-200 rounded-xl overflow-hidden">
          <div className="p-4 border-b border-slate-200 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-slate-700">
                Agents ({registry.agents.length})
              </span>
              <button
                type="button"
                onClick={startCreate}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-white bg-slate-900 rounded-md hover:bg-slate-800 cursor-pointer whitespace-nowrap"
              >
                <Plus className="w-3.5 h-3.5" />
                Add Agent
              </button>
            </div>
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter agents..."
                className="w-full pl-8 pr-3 py-1.5 text-sm border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/10"
              />
            </div>
          </div>

          <ul className="divide-y divide-slate-200 max-h-[540px] overflow-y-auto">
            {filteredAgents.map((agent) => {
              const active = !isCreating && agent.id === selectedId;
              return (
                <li
                  key={agent.id}
                  className={`p-4 cursor-pointer transition-colors ${
                    active ? 'bg-slate-100' : 'hover:bg-slate-50'
                  }`}
                  onClick={() => selectAgent(agent)}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span
                        className="w-3 h-3 rounded-full shrink-0"
                        style={{backgroundColor: agent.accent_color}}
                        aria-hidden="true"
                      />
                      <span className="font-semibold text-sm text-slate-900 truncate">
                        {agent.name}
                      </span>
                    </div>
                    <span className="font-mono text-[11px] text-slate-500 uppercase shrink-0">
                      {agent.hotkey || 'No key'}
                    </span>
                  </div>
                  <div className="mt-1 pl-5 text-xs text-slate-500 truncate">
                    {agent.domain} · {agent.gemini_free_model}
                  </div>
                  <div className="mt-2.5 pl-5 flex items-center gap-3 text-xs">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDuplicate(agent);
                      }}
                      className="inline-flex items-center gap-1 text-slate-600 hover:text-slate-900 cursor-pointer"
                    >
                      <Copy className="w-3 h-3" />
                      Duplicate
                    </button>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(agent);
                      }}
                      className="inline-flex items-center gap-1 text-red-600 hover:text-red-800 cursor-pointer"
                    >
                      <Trash2 className="w-3 h-3" />
                      Delete
                    </button>
                  </div>
                </li>
              );
            })}
            {filteredAgents.length === 0 && (
              <li className="p-6 text-center text-sm text-slate-500">
                No agents match your search.
              </li>
            )}
          </ul>
        </div>

        {/* Agent Form */}
        <div className="lg:col-span-8 bg-white border border-slate-200 rounded-xl p-6 space-y-5">
          <div className="flex items-center justify-between gap-4 border-b border-slate-200 pb-4">
            <h2 className="text-lg font-semibold text-slate-900">
              {isCreating ? 'New Agent Profile' : `Editing ${draft.name || selectedId}`}
            </h2>
            {!isCreating && (
              <button
                type="button"
                onClick={() => {
                  onChangeRegistry({...registry, default_agent_id: selectedId});
                  setFeedback({type: 'ok', text: `Set "${draft.name}" as default startup agent.`});
                }}
                className="text-xs font-medium text-slate-700 hover:text-slate-900 underline underline-offset-4 cursor-pointer"
              >
                {registry.default_agent_id === selectedId ? 'Default startup agent' : 'Set as default'}
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-700">Agent ID (slug)</span>
              <input
                type="text"
                value={draft.id}
                onChange={(e) => setDraft({...draft, id: e.target.value})}
                placeholder="e.g. physics-mentor"
                className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/15"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-700">Display Name</span>
              <input
                type="text"
                value={draft.name}
                onChange={(e) => setDraft({...draft, name: e.target.value})}
                placeholder="e.g. PHYSICS MENTOR"
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/15"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-700">Domain</span>
              <input
                type="text"
                value={draft.domain}
                onChange={(e) => setDraft({...draft, domain: e.target.value})}
                placeholder="e.g. Astrophysics & Optics"
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/15"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-700">Global Hotkey</span>
              <input
                type="text"
                value={draft.hotkey}
                onChange={(e) => setDraft({...draft, hotkey: e.target.value})}
                placeholder="e.g. ctrl+alt+p"
                className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/15"
              />
            </label>

            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-700">Accent Color (#RRGGBB)</span>
              <div className="flex items-center gap-2">
                <input
                  type="color"
                  value={HEX_RE.test(draft.accent_color) ? draft.accent_color : '#2563EB'}
                  onChange={(e) => setDraft({...draft, accent_color: e.target.value.toUpperCase()})}
                  className="w-10 h-9 rounded border border-slate-300 cursor-pointer shrink-0"
                />
                <input
                  type="text"
                  value={draft.accent_color}
                  onChange={(e) => setDraft({...draft, accent_color: e.target.value})}
                  className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/15"
                />
              </div>
            </label>

            <label className="block space-y-1">
              <span className="text-xs font-medium text-slate-700">Gemini Free-Tier Model</span>
              <select
                value={draft.gemini_free_model}
                onChange={(e) => setDraft({...draft, gemini_free_model: e.target.value})}
                className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-slate-900/15"
              >
                {FREE_TIER_MODELS.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </label>

            <label className="block space-y-1 sm:col-span-2">
              <span className="text-xs font-medium text-slate-700">Voice Preset (edge-tts)</span>
              <select
                value={draft.voice_preset}
                onChange={(e) => setDraft({...draft, voice_preset: e.target.value})}
                className="w-full px-3 py-2 text-sm font-mono border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-slate-900/15"
              >
                {VOICE_PRESETS.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label className="block space-y-1">
            <span className="text-xs font-medium text-slate-700">System Prompt</span>
            <textarea
              rows={5}
              value={draft.system_prompt}
              onChange={(e) => setDraft({...draft, system_prompt: e.target.value})}
              className="w-full px-3 py-2 text-sm leading-relaxed border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-slate-900/15"
            />
          </label>

          <div className="flex flex-wrap gap-6 pt-1">
            <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={draft.vision_on_demand}
                onChange={(e) => setDraft({...draft, vision_on_demand: e.target.checked})}
                className="rounded border-slate-300"
              />
              Vision on demand
            </label>
            <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={draft.dictation_enabled}
                onChange={(e) => setDraft({...draft, dictation_enabled: e.target.checked})}
                className="rounded border-slate-300"
              />
              Dictation enabled
            </label>
            <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={draft.grounding_enabled}
                onChange={(e) => setDraft({...draft, grounding_enabled: e.target.checked})}
                className="rounded border-slate-300"
              />
              Google Search grounding
            </label>
          </div>

          <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-200">
            <button
              type="button"
              onClick={handleSave}
              className="px-5 py-2 text-sm font-medium text-white bg-slate-900 rounded-lg hover:bg-slate-800 cursor-pointer"
            >
              {isCreating ? 'Add Agent' : 'Save Agent'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
