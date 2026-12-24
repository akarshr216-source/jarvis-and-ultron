import express from 'express';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import JSZip from 'jszip';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const BUNDLE_DIR = path.resolve(__dirname, 'voice_os');
const PORT = Number(process.env.PORT || 3000);

interface BundleFile {
  path: string;
  size: number;
  content: string;
}

const SKIP_DIRS = new Set(['__pycache__', '.venv', '.git', 'node_modules']);
const SKIP_EXTS = new Set(['.pyc', '.pyo', '.bak']);

function walkBundleFiles(rootDir: string, currentDir = rootDir): BundleFile[] {
  if (!fs.existsSync(currentDir)) {
    return [];
  }
  const results: BundleFile[] = [];
  const entries = fs.readdirSync(currentDir, {withFileTypes: true});
  for (const entry of entries) {
    if (SKIP_DIRS.has(entry.name)) {
      continue;
    }
    const fullPath = path.join(currentDir, entry.name);
    if (entry.isDirectory()) {
      results.push(...walkBundleFiles(rootDir, fullPath));
    } else if (entry.isFile()) {
      const ext = path.extname(entry.name).toLowerCase();
      if (SKIP_EXTS.has(ext)) {
        continue;
      }
      const relPath = path.relative(rootDir, fullPath).split(path.sep).join('/');
      const content = fs.readFileSync(fullPath, 'utf-8');
      const stat = fs.statSync(fullPath);
      results.push({path: relPath, size: stat.size, content});
    }
  }
  return results.sort((a, b) => a.path.localeCompare(b.path));
}

async function startServer() {
  const app = express();
  app.use(express.json({limit: '2mb'}));

  app.get('/api/bundle', (_req, res) => {
    try {
      const files = walkBundleFiles(BUNDLE_DIR);
      res.json({
        targetWindowsPath: 'E:\\voice_os\\',
        fileCount: files.length,
        files,
      });
    } catch (err) {
      res.status(500).json({error: err instanceof Error ? err.message : 'Failed to read bundle'});
    }
  });

  app.post('/api/bundle/zip', async (req, res) => {
    try {
      const customAgentsJson =
        req.body && typeof req.body.agentsJson === 'string' ? req.body.agentsJson : null;

      if (customAgentsJson !== null) {
        // Validate JSON before overriding agents.json inside the archive.
        const parsed = JSON.parse(customAgentsJson);
        if (!parsed || !Array.isArray(parsed.agents) || parsed.agents.length === 0) {
          res.status(400).json({error: 'agentsJson must contain a non-empty agents array.'});
          return;
        }
      }

      const files = walkBundleFiles(BUNDLE_DIR);
      const zip = new JSZip();
      const folder = zip.folder('voice_os');
      if (!folder) {
        res.status(500).json({error: 'Failed to create zip container.'});
        return;
      }

      for (const file of files) {
        if (file.path === 'agents.json' && customAgentsJson !== null) {
          folder.file(file.path, customAgentsJson.endsWith('\n') ? customAgentsJson : `${customAgentsJson}\n`);
        } else {
          folder.file(file.path, file.content);
        }
      }

      const buffer = await zip.generateAsync({type: 'nodebuffer', compression: 'DEFLATE'});
      res.setHeader('Content-Type', 'application/zip');
      res.setHeader('Content-Disposition', 'attachment; filename="voice_os_windows.zip"');
      res.send(buffer);
    } catch (err) {
      res.status(400).json({error: err instanceof Error ? err.message : 'Failed to build zip'});
    }
  });

  const isProd = process.env.NODE_ENV === 'production';
  if (!isProd) {
    const {createServer: createViteServer} = await import('vite');
    const vite = await createViteServer({
      server: {middlewareMode: true},
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.resolve(__dirname, 'dist');
    app.use(express.static(distDir));
    app.use((_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`Voice OS Bundle Studio listening on http://localhost:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Server startup failed:', err);
  process.exit(1);
});
