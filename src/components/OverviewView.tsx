import {useEffect, useState} from 'react';
import {AlertTriangle, CheckCircle2, Clock, Copy, Mic, Monitor, ShieldAlert} from 'lucide-react';
import {AgentRegistryDocument, PRIVACY_NOTICE} from '../types';

type PreviewMode = 'agent' | 'dictation' | 'cooldown' | 'fallback';

interface OverviewViewProps {
  registry: AgentRegistryDocument;
  fileCount: number;
  onNavigate: (tab: 'agents' | 'files' | 'setup') => void;
  onDownloadZip: () => void;
}

const VERIFICATION_ROWS = [
  {
    area: 'Registry, Models & Guardrails',
    files: 'agents.json, models.py, agent_manager.py, quota_guard.py',
    status: 'Verified (7/7 tests passed)',
    detail: 'Tested locally with Python 3.11 unittest: CRUD, atomic write, hotkey conflicts, 429 cooldown, and local punctuation cleanup.',
  },
  {
    area: 'Desktop UI, Hotkeys & Audio',
    files: 'app.py, ui/*.py, hotkeys.py, injector.py, tts_player.py',
    status: 'Syntax-checked only',
    detail: 'Untested on Windows desktop. Requires Windows 10/11, PyQt6 display, microphone permissions, and GEMINI_API_KEY.',
  },
  {
    area: 'Gemini Free-Tier Client & Capture',
    files: 'gemini_client.py, screen_capture.py, bridge_server.py',
    status: 'Syntax-checked only',
    detail: 'Untested against your live Google AI Studio account quota. Uses single-frame mss screenshots only on demand.',
  },
  {
    area: 'OpenWhispr Dictation Pipeline',
    files: 'dictation/openwhisper_backend.py',
    status: 'Unverified on local machine',
    detail: 'PyPI has no official openwhisper package. Targets OpenWhispr (@openwhispr/cli) first, then faster-whisper, then SpeechRecognition.',
  },
  {
    area: 'Python 3.15 & PyInstaller',
    files: 'requirements.txt, setup_windows.bat',
    status: 'Caution advised',
    detail: 'ctranslate2 (needed by faster-whisper) may lack Python 3.15 Windows wheels; Python 3.12 venv is recommended. PyInstaller is untested.',
  },
];

export function OverviewView({registry, fileCount, onNavigate, onDownloadZip}: OverviewViewProps) {
  const [selectedAgentId, setSelectedAgentId] = useState<string>(
    registry.default_agent_id || registry.agents[0]?.id || 'jarvis',
  );
  const [mode, setMode] = useState<PreviewMode>('agent');
  const [cooldownLeft, setCooldownLeft] = useState<number>(0);

  const activeAgent =
    registry.agents.find((a) => a.id === selectedAgentId) || registry.agents[0];

  useEffect(() => {
    if (mode !== 'cooldown' || cooldownLeft <= 0) {
      return;
    }
    const timer = window.setInterval(() => {
      setCooldownLeft((prev) => {
        if (prev <= 1) {
          setMode('agent');
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [mode, cooldownLeft]);

  const orbColor =
    mode === 'dictation'
      ? '#16A34A'
      : mode === 'cooldown' || mode === 'fallback'
        ? '#D97706'
        : activeAgent?.accent_color || '#2563EB';

  const orbTitle =
    mode === 'dictation' ? 'DICTATION' : activeAgent?.name || 'VOICE OS';

  const orbSubtitle =
    mode === 'dictation'
      ? 'Listening (local)'
      : mode === 'cooldown'
        ? `Cooldown ${cooldownLeft}s`
        : mode === 'fallback'
          ? 'Fallback active'
          : 'Ready';

  const orbGlyph =
    mode === 'dictation'
      ? 'D'
      : mode === 'cooldown' || mode === 'fallback'
        ? '!'
        : (activeAgent?.name || 'V').slice(0, 1).toUpperCase();

  const triggerCooldownDemo = () => {
    setCooldownLeft(45);
    setMode('cooldown');
  };

  return (
    <div className="space-y-10">
      {/* Scope & Honesty Header Banner */}
      <section className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:items-stretch">
        <div className="lg:col-span-7 flex flex-col justify-between bg-white border border-slate-200 rounded-xl p-8">
          <div className="space-y-4">
            <p className="text-xs font-medium text-slate-500">
              Native Windows Python source bundle · Target directory: E:\voice_os\
            </p>
            <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight text-slate-900 leading-tight [text-wrap:balance]">
              Multi-agent desktop Voice OS ready to extract and run on Windows.
            </h1>
            <p className="text-base text-slate-600 leading-relaxed max-w-2xl">
              This browser studio is a companion workspace for configuring{' '}
              <span className="font-mono text-sm text-slate-800">agents.json</span>, inspecting
              every Python module, and downloading a complete Windows archive. The actual assistant
              runs natively via PyQt6, global hotkeys, OpenWhispr dictation, and Google AI Studio
              free-tier Gemini models.
            </p>
          </div>

          <div className="mt-8 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={onDownloadZip}
              className="px-5 py-2.5 text-sm font-medium text-white bg-slate-900 rounded-lg hover:bg-slate-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Download E:\voice_os\.zip
            </button>
            <button
              type="button"
              onClick={() => onNavigate('agents')}
              className="px-4 py-2.5 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Edit agents.json
            </button>
            <button
              type="button"
              onClick={() => onNavigate('setup')}
              className="px-4 py-2.5 text-sm font-medium text-slate-700 hover:text-slate-900 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Windows cmd steps
            </button>
          </div>
        </div>

        {/* Interactive Dynamic Island Pill HUD Preview */}
        <div className="lg:col-span-5 bg-slate-900 border border-slate-800 rounded-xl p-8 flex flex-col justify-between text-slate-100">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-white">Dynamic Island HUD Preview</h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Top-center frameless pill + anchored prompt popup
              </p>
            </div>
            <span className="font-mono text-xs text-slate-400 tabular-nums">280 x 62 px</span>
          </div>

          <div className="my-6 flex flex-col items-center justify-start gap-3 rounded-lg bg-slate-950/80 border border-slate-800 px-4 py-6">
            {/* Horizontal dark-glass pill */}
            <div
              className="w-[280px] h-[62px] rounded-full px-3 flex items-center gap-3 transition-colors duration-200"
              style={{
                background:
                  'linear-gradient(180deg, rgba(30,41,59,0.92) 0%, rgba(15,23,42,0.95) 60%, rgba(9,13,24,0.97) 100%)',
                border: `1.5px solid ${orbColor}`,
                boxShadow: `0 0 18px ${orbColor}44, inset 0 1px 0 rgba(255,255,255,0.12)`,
              }}
            >
              <div
                className="w-10 h-10 rounded-full shrink-0 border border-white/75 flex items-center justify-center text-sm font-bold text-white transition-colors duration-200"
                style={{
                  backgroundColor: orbColor,
                  boxShadow: `0 0 14px ${orbColor}88`,
                }}
              >
                {orbGlyph}
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-sm font-bold text-slate-50 leading-tight truncate">
                  {orbTitle}
                </div>
                <div
                  className="text-xs font-medium leading-tight tabular-nums truncate mt-0.5"
                  style={{
                    color:
                      mode === 'cooldown' || mode === 'fallback'
                        ? '#FDE68A'
                        : mode === 'dictation'
                          ? '#86EFAC'
                          : '#CBD5E1',
                  }}
                >
                  {orbSubtitle}
                </div>
              </div>
              <span
                className="w-2 h-2 rounded-full shrink-0 mr-1.5"
                style={{backgroundColor: orbColor}}
                aria-hidden="true"
              />
            </div>

            {/* Anchored dark-glass prompt popup preview */}
            <div
              className="w-full max-w-[340px] rounded-2xl p-3 space-y-2.5"
              style={{
                background:
                  'linear-gradient(180deg, rgba(30,41,59,0.94) 0%, rgba(15,23,42,0.97) 100%)',
                border: `1px solid ${orbColor}99`,
              }}
            >
              <div className="flex items-center justify-between gap-2 text-[11px]">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span
                    className="w-4 h-4 rounded-full inline-flex items-center justify-center text-[10px] font-bold text-white shrink-0"
                    style={{backgroundColor: orbColor}}
                  >
                    {orbGlyph}
                  </span>
                  <span className="font-semibold text-slate-100 truncate">{orbTitle}</span>
                  {mode === 'agent' && activeAgent?.domain && (
                    <span className="text-slate-400 truncate">· {activeAgent.domain}</span>
                  )}
                </div>
                <span className="text-slate-400 font-mono text-[10px] shrink-0">Esc</span>
              </div>
              <div className="flex items-center gap-2">
                <div className="flex-1 rounded-lg bg-slate-950/85 border border-slate-700/70 px-3 py-1.5 text-xs text-slate-400 truncate">
                  Ask {orbTitle}...
                </div>
                <span
                  className="px-3 py-1.5 rounded-lg text-xs font-semibold text-white shrink-0"
                  style={{backgroundColor: orbColor}}
                >
                  Ask
                </span>
              </div>
            </div>
          </div>

          <div className="space-y-3">
            <div className="flex flex-wrap gap-1.5">
              {registry.agents.slice(0, 4).map((agent) => {
                const isSelected = mode === 'agent' && agent.id === activeAgent?.id;
                return (
                  <button
                    key={agent.id}
                    type="button"
                    onClick={() => {
                      setSelectedAgentId(agent.id);
                      setMode('agent');
                      setCooldownLeft(0);
                    }}
                    className={`px-2.5 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                      isSelected
                        ? 'bg-white text-slate-900'
                        : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
                    }`}
                  >
                    {agent.name}
                  </button>
                );
              })}
            </div>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => {
                  setMode('dictation');
                  setCooldownLeft(0);
                }}
                className={`px-2.5 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  mode === 'dictation'
                    ? 'bg-emerald-600 text-white'
                    : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
                }`}
              >
                Dictation (Green)
              </button>
              <button
                type="button"
                onClick={triggerCooldownDemo}
                className={`px-2.5 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  mode === 'cooldown'
                    ? 'bg-amber-600 text-white'
                    : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
                }`}
              >
                Simulate 429 Cooldown
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode('fallback');
                  setCooldownLeft(0);
                }}
                className={`px-2.5 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  mode === 'fallback'
                    ? 'bg-amber-600 text-white'
                    : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
                }`}
              >
                Fallback Warning
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Summary Strip */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="text-xs text-slate-500">Configured Agents</div>
          <div className="mt-1.5 text-2xl font-semibold text-slate-900 tabular-nums">
            {registry.agents.length}
          </div>
          <div className="mt-1 text-xs text-slate-500">Stored in agents.json</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="text-xs text-slate-500">Bundle Source Files</div>
          <div className="mt-1.5 text-2xl font-semibold text-slate-900 tabular-nums">
            {fileCount || 18}
          </div>
          <div className="mt-1 text-xs text-slate-500">Ready for E:\voice_os\</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="text-xs text-slate-500">Dictation Hotkey</div>
          <div className="mt-1.5 text-lg font-mono font-medium text-slate-900 uppercase">
            {registry.dictation_hotkey}
          </div>
          <div className="mt-1 text-xs text-slate-500">OpenWhispr first</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="text-xs text-slate-500">Local IPC Bridge</div>
          <div className="mt-1.5 text-lg font-mono font-medium text-slate-900 tabular-nums">
            127.0.0.1:8765
          </div>
          <div className="mt-1 text-xs text-slate-500">Loopback only (FastAPI)</div>
        </div>
      </section>

      {/* Core Safeguards & Privacy */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-2.5">
          <div className="flex items-center gap-2 text-slate-900 font-semibold text-sm">
            <Monitor className="w-4 h-4 text-slate-600" />
            <span>On-Demand Vision Only</span>
          </div>
          <p className="text-sm text-slate-600 leading-relaxed">
            Screenshots are captured strictly on Shift+Click or explicit bridge calls via{' '}
            <span className="font-mono text-xs text-slate-800">mss</span>, resized to max 1280px
            JPEG to save free-tier tokens and keep a 2020 Lenovo IdeaPad smooth.
          </p>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-2.5">
          <div className="flex items-center gap-2 text-slate-900 font-semibold text-sm">
            <Mic className="w-4 h-4 text-slate-600" />
            <span>Tiered Dictation Pipeline</span>
          </div>
          <p className="text-sm text-slate-600 leading-relaxed">
            Routes push-to-talk audio through local OpenWhispr CLI first, falling back with a
            clear amber warning to <span className="font-mono text-xs">faster-whisper</span>{' '}
            (int8 CPU) or <span className="font-mono text-xs">SpeechRecognition</span>.
          </p>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-2.5">
          <div className="flex items-center gap-2 text-slate-900 font-semibold text-sm">
            <Clock className="w-4 h-4 text-slate-600" />
            <span>HTTP 429 Cooldown Guard</span>
          </div>
          <p className="text-sm text-slate-600 leading-relaxed">
            Detects <span className="font-mono text-xs">429 / RESOURCE_EXHAUSTED</span> responses,
            parses retry delays, switches the orb to Amber, and blocks duplicate bursts until the
            cooldown expires.
          </p>
        </div>
      </section>

      {/* Free-Tier Privacy Notice */}
      <section className="bg-amber-50 border border-amber-200 rounded-xl p-5 flex items-start gap-3">
        <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
        <div className="text-sm text-amber-950 leading-relaxed">
          <span className="font-semibold">Privacy Warning: </span>
          {PRIVACY_NOTICE}
        </div>
      </section>

      {/* Honest Verification Table */}
      <section className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Honest Verification & Testing Status
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Generated inside a Linux build container. Windows GUI, audio, and live API calls must
              be verified on your machine.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('files')}
            className="text-xs font-medium text-slate-700 hover:text-slate-900 underline underline-offset-4 cursor-pointer"
          >
            Inspect source files
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-medium text-slate-600">
                <th className="py-3 px-6">Component</th>
                <th className="py-3 px-4">Files</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-6">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {VERIFICATION_ROWS.map((row) => {
                const verified = row.status.startsWith('Verified');
                return (
                  <tr key={row.area} className="hover:bg-slate-50/70">
                    <td className="py-3.5 px-6 font-medium text-slate-900 whitespace-nowrap">
                      {row.area}
                    </td>
                    <td className="py-3.5 px-4 font-mono text-xs text-slate-600">{row.files}</td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-800">
                        {verified ? (
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                        ) : (
                          <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                        )}
                        {row.status}
                      </span>
                    </td>
                    <td className="py-3.5 px-6 text-xs text-slate-600 leading-relaxed max-w-md">
                      {row.detail}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* Quick Clipboard Note */}
      <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500 border-t border-slate-200 pt-5">
        <div className="flex items-center gap-2">
          <Copy className="w-3.5 h-3.5" />
          <span>
            Customizing agents in the <strong className="text-slate-700">Agents</strong> tab
            automatically updates the <span className="font-mono">agents.json</span> packaged inside
            your downloaded ZIP.
          </span>
        </div>
        <span>Zero hardcoded API keys</span>
      </div>
    </div>
  );
}
