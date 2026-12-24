import {useEffect, useState} from 'react';
import {Download} from 'lucide-react';
import {AgentEditorView} from './components/AgentEditorView';
import {BundleExplorerView} from './components/BundleExplorerView';
import {OverviewView} from './components/OverviewView';
import {WindowsSetupView} from './components/WindowsSetupView';
import {
  AgentRegistryDocument,
  BundleFile,
  BundleResponse,
  STARTER_REGISTRY,
} from './types';

type Tab = 'overview' | 'agents' | 'files' | 'setup';
const STORAGE_KEY = 'voice_os_registry_v1';

function loadSavedRegistry(): AgentRegistryDocument {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return STARTER_REGISTRY;
    }
    const parsed = JSON.parse(raw);
    if (parsed && Array.isArray(parsed.agents) && parsed.agents.length > 0) {
      return parsed;
    }
  } catch {
    // Ignore corrupt localStorage entries
  }
  return STARTER_REGISTRY;
}

export default function App() {
  const [tab, setTab] = useState<Tab>('overview');
  const [registry, setRegistry] = useState<AgentRegistryDocument>(loadSavedRegistry);
  const [files, setFiles] = useState<BundleFile[]>([]);
  const [bundleLoading, setBundleLoading] = useState(true);
  const [bundleError, setBundleError] = useState<string | null>(null);
  const [zipError, setZipError] = useState<string | null>(null);

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(registry));
    } catch {
      // Ignore quota errors
    }
  }, [registry]);

  useEffect(() => {
    let active = true;
    setBundleLoading(true);
    fetch('/api/bundle')
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return (await res.json()) as BundleResponse;
      })
      .then((data) => {
        if (active) {
          setFiles(data.files);
          setBundleError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setBundleError(err instanceof Error ? err.message : 'Unable to fetch source files');
        }
      })
      .finally(() => {
        if (active) {
          setBundleLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleDownloadZip = async () => {
    setZipError(null);
    try {
      const response = await fetch('/api/bundle/zip', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          agentsJson: JSON.stringify(registry, null, 2) + '\n',
        }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.error || `HTTP ${response.status}`);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'voice_os_windows.zip';
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setZipError(err instanceof Error ? err.message : 'ZIP generation failed');
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Three-Zone Top Bar */}
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between gap-8">
          <button
            type="button"
            onClick={() => setTab('overview')}
            className="text-lg font-bold tracking-tight text-slate-900 whitespace-nowrap shrink-0 cursor-pointer"
          >
            Voice OS Studio
          </button>

          <nav className="hidden sm:flex items-center gap-6 text-sm font-medium">
            {(
              [
                ['overview', 'Overview'],
                ['agents', 'Agents'],
                ['files', 'Source Files'],
                ['setup', 'Windows Setup'],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`py-1 whitespace-nowrap shrink-0 border-b-2 transition-colors cursor-pointer ${
                  tab === key
                    ? 'border-slate-900 text-slate-900'
                    : 'border-transparent text-slate-600 hover:text-slate-900'
                }`}
              >
                {label}
              </button>
            ))}
          </nav>

          <button
            type="button"
            onClick={handleDownloadZip}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-slate-900 rounded-lg hover:bg-slate-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            Download ZIP
          </button>
        </div>

        {/* Mobile navigation fallback */}
        <div className="sm:hidden border-t border-slate-200 px-4 py-2 flex items-center gap-2 overflow-x-auto">
          {(
            [
              ['overview', 'Overview'],
              ['agents', 'Agents'],
              ['files', 'Files'],
              ['setup', 'Setup'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`px-3 py-1.5 text-xs font-medium rounded-md whitespace-nowrap shrink-0 cursor-pointer ${
                tab === key ? 'bg-slate-900 text-white' : 'text-slate-600'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">
        {zipError && (
          <div className="mb-6 px-4 py-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-900">
            ZIP download failed: {zipError}
          </div>
        )}

        {tab === 'overview' && (
          <OverviewView
            registry={registry}
            fileCount={files.length}
            onNavigate={setTab}
            onDownloadZip={handleDownloadZip}
          />
        )}
        {tab === 'agents' && (
          <AgentEditorView registry={registry} onChangeRegistry={setRegistry} />
        )}
        {tab === 'files' && (
          <BundleExplorerView
            files={files}
            loading={bundleLoading}
            error={bundleError}
            registry={registry}
            onDownloadZip={handleDownloadZip}
          />
        )}
        {tab === 'setup' && <WindowsSetupView />}
      </main>
    </div>
  );
}
