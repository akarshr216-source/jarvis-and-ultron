import {useEffect, useState} from 'react';
import {Check, Copy, Download, FileCode2} from 'lucide-react';
import {AgentRegistryDocument, BundleFile} from '../types';

interface BundleExplorerViewProps {
  files: BundleFile[];
  loading: boolean;
  error: string | null;
  registry: AgentRegistryDocument;
  onDownloadZip: () => void;
}

export function BundleExplorerView({
  files,
  loading,
  error,
  registry,
  onDownloadZip,
}: BundleExplorerViewProps) {
  const [selectedPath, setSelectedPath] = useState<string>('app.py');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (files.length > 0 && !files.some((f) => f.path === selectedPath)) {
      setSelectedPath(files[0].path);
    }
  }, [files, selectedPath]);

  const activeFile = files.find((f) => f.path === selectedPath) || files[0];
  const displayContent =
    activeFile?.path === 'agents.json'
      ? JSON.stringify(registry, null, 2) + '\n'
      : activeFile?.content || '';

  const handleCopy = async () => {
    if (!activeFile) {
      return;
    }
    try {
      await navigator.clipboard.writeText(displayContent);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Fallback ignored if clipboard blocked in preview iframe
    }
  };

  const handleDownloadFile = () => {
    if (!activeFile) {
      return;
    }
    const blob = new Blob([displayContent], {type: 'text/plain;charset=utf-8'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = activeFile.path.split('/').pop() || 'file.txt';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-10 text-center text-sm text-slate-500">
        Loading source files from bundle...
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-xl p-6 text-sm text-red-900">
        Failed to load source bundle: {error}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Source Files (E:\voice_os\)</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Live read-out of the exact Python, JSON, batch, and test files packaged into your ZIP.
          </p>
        </div>
        <button
          type="button"
          onClick={onDownloadZip}
          className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-slate-900 rounded-lg hover:bg-slate-800 cursor-pointer whitespace-nowrap"
        >
          <Download className="w-4 h-4" />
          Download Complete ZIP
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <nav className="lg:col-span-4 bg-white border border-slate-200 rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 text-xs font-semibold text-slate-700">
            E:\voice_os\ · {files.length} files
          </div>
          <ul className="divide-y divide-slate-100 max-h-[620px] overflow-y-auto">
            {files.map((file) => {
              const isSelected = file.path === activeFile?.path;
              return (
                <li key={file.path}>
                  <button
                    type="button"
                    onClick={() => setSelectedPath(file.path)}
                    className={`w-full px-4 py-2.5 flex items-center justify-between gap-2 text-left text-xs transition-colors cursor-pointer ${
                      isSelected
                        ? 'bg-slate-900 text-white'
                        : 'text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    <span className="inline-flex items-center gap-2 min-w-0 font-mono truncate">
                      <FileCode2 className="w-3.5 h-3.5 shrink-0 opacity-75" />
                      <span className="truncate">{file.path}</span>
                    </span>
                    <span
                      className={`tabular-nums shrink-0 ${
                        isSelected ? 'text-slate-300' : 'text-slate-400'
                      }`}
                    >
                      {(file.size / 1024).toFixed(1)} KB
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="lg:col-span-8 bg-slate-950 border border-slate-800 rounded-xl overflow-hidden">
          <div className="px-4 py-3 bg-slate-900 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
            <span className="font-mono text-xs text-slate-200 truncate">
              E:\voice_os\{activeFile?.path.replaceAll('/', '\\')}
              {activeFile?.path === 'agents.json' ? ' (synced with editor)' : ''}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium text-slate-200 bg-slate-800 rounded-md hover:bg-slate-700 cursor-pointer"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? 'Copied' : 'Copy'}
              </button>
              <button
                type="button"
                onClick={handleDownloadFile}
                className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium text-slate-200 bg-slate-800 rounded-md hover:bg-slate-700 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                Save File
              </button>
            </div>
          </div>
          <pre className="p-5 overflow-x-auto max-h-[580px] text-xs leading-relaxed text-slate-100 font-mono">
            <code>{displayContent}</code>
          </pre>
        </div>
      </div>
    </div>
  );
}
