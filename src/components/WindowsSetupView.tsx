import {useState} from 'react';
import {Check, Copy} from 'lucide-react';

interface CommandBlock {
  title: string;
  note: string;
  code: string;
}

const STEPS: CommandBlock[] = [
  {
    title: '01. Run automated Windows setup',
    note: 'Prefers Python 3.12 when installed (safer wheels for ctranslate2 / faster-whisper), otherwise falls back to your default py launcher including Python 3.15.',
    code: `cd /d E:\\voice_os
setup_windows.bat`,
  },
  {
    title: '02. Install OpenWhispr CLI (primary dictation)',
    note: 'PyPI does not publish an official "openwhisper" package. Install the OpenWhispr desktop app from github.com/OpenWhispr/openwhispr, then verify its local bridge.',
    code: `npm install -g @openwhispr/cli
openwhispr doctor`,
  },
  {
    title: '03. Set your Google AI Studio Free-Tier API key',
    note: 'Keys are read exclusively from environment variables—never written into source files. Use setx to persist across future cmd windows.',
    code: `set GEMINI_API_KEY=YOUR_AI_STUDIO_FREE_KEY
rem Optional permanent user env var (re-open cmd afterward):
setx GEMINI_API_KEY "YOUR_AI_STUDIO_FREE_KEY"`,
  },
  {
    title: '04. Launch the native desktop app',
    note: 'Starts the frameless always-on-top orb, Windows system tray icon, global hotkeys, and optional loopback-only FastAPI bridge on 127.0.0.1:8765.',
    code: `cd /d E:\\voice_os
run_windows.bat`,
  },
  {
    title: '05. Run verification checks',
    note: 'Syntax-checks every module, runs the pure-Python unit test suite, reports the detected dictation backend, and checks the local bridge.',
    code: `cd /d E:\\voice_os
.venv\\Scripts\\python.exe -m unittest discover -s tests -v
.venv\\Scripts\\python.exe -c "from dictation.openwhisper_backend import DictationPipeline; print('Backend:', DictationPipeline().active_backend_name)"
curl http://127.0.0.1:8765/health
curl http://127.0.0.1:8765/status`,
  },
  {
    title: '06. Optional PyInstaller note (untested)',
    note: 'Bundling PyQt6, pygame, edge-tts, mss, and ctranslate2 produces large binaries and may trigger AV warnings. Running pythonw.exe via shell:startup is recommended.',
    code: `.venv\\Scripts\\pip.exe install pyinstaller
.venv\\Scripts\\pyinstaller.exe --noconfirm --windowed --name VoiceOS --add-data "agents.json;." app.py`,
  },
];

export function WindowsSetupView() {
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  const copyCommand = async (idx: number, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIdx(idx);
      window.setTimeout(() => setCopiedIdx(null), 1600);
    } catch {
      // Clipboard API may be restricted in some sandboxed frames
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Windows Command Prompt Setup</h1>
        <p className="text-sm text-slate-500 mt-1 max-w-2xl">
          Exact <span className="font-mono text-xs text-slate-700">cmd</span> commands after
          unzipping the bundle to <span className="font-mono text-xs text-slate-700">E:\voice_os\</span>.
        </p>
      </div>

      <div className="space-y-5">
        {STEPS.map((step, idx) => (
          <section
            key={step.title}
            className="bg-white border border-slate-200 rounded-xl overflow-hidden"
          >
            <div className="px-6 py-4 flex flex-wrap items-start justify-between gap-4 border-b border-slate-200">
              <div className="space-y-1 max-w-2xl">
                <h2 className="text-base font-semibold text-slate-900">{step.title}</h2>
                <p className="text-sm text-slate-600 leading-relaxed">{step.note}</p>
              </div>
              <button
                type="button"
                onClick={() => copyCommand(idx, step.code)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-100 rounded-md hover:bg-slate-200 cursor-pointer whitespace-nowrap shrink-0"
              >
                {copiedIdx === idx ? (
                  <Check className="w-3.5 h-3.5 text-emerald-600" />
                ) : (
                  <Copy className="w-3.5 h-3.5" />
                )}
                {copiedIdx === idx ? 'Copied' : 'Copy commands'}
              </button>
            </div>
            <pre className="p-5 bg-slate-950 text-slate-100 text-xs font-mono leading-relaxed overflow-x-auto">
              <code>{step.code}</code>
            </pre>
          </section>
        ))}
      </div>
    </div>
  );
}
