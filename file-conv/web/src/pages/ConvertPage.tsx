import { useCallback, useEffect, useState } from 'react';
import {
  listInputFiles,
  startConversion,
  getJobStatus,
  type ConvertJobResponse,
  type InputFile,
} from '../api/client';
import FileList from '../components/FileList';

export default function ConvertPage() {
  const [files, setFiles] = useState<InputFile[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);
  const [converting, setConverting] = useState(false);
  const [job, setJob] = useState<ConvertJobResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchFiles = useCallback(async () => {
    try {
      const res = await listInputFiles();
      setFiles(res.files);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load files');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchFiles();
  }, [fetchFiles]);

  // Poll job status
  useEffect(() => {
    if (!job || job.status !== 'in_progress') return;
    const interval = setInterval(async () => {
      try {
        const updated = await getJobStatus(job.job_id);
        setJob(updated);
        if (updated.status !== 'in_progress') {
          fetchFiles();
          setSelected(new Set());
        }
      } catch {
        clearInterval(interval);
      }
    }, 1500);
    return () => clearInterval(interval);
  }, [job, fetchFiles]);

  function toggleFile(name: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  }

  function toggleAll() {
    if (selected.size === files.length) {
      setSelected(new Set());
    } else {
      setSelected(new Set(files.map((f) => f.name)));
    }
  }

  async function handleConvert() {
    if (selected.size === 0) return;
    setConverting(true);
    setError(null);
    try {
      const result = await startConversion(Array.from(selected));
      setJob(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Conversion failed');
    } finally {
      setConverting(false);
    }
  }

  if (loading) return <div className="loading">Loading files...</div>;

  const unconverted = files.filter((f) => !f.converted);
  const selectedUnconverted = Array.from(selected).filter(
    (name) => !files.find((f) => f.name === name)?.converted,
  );

  return (
    <div className="page">
      <div className="page-header">
        <h2>Convert Files</h2>
        <div className="page-actions">
          <span className="file-count">
            {selected.size} selected ({unconverted.length} unconverted)
          </span>
          <button
            className="btn btn-primary"
            onClick={handleConvert}
            disabled={converting || selectedUnconverted.length === 0}
          >
            {converting ? 'Starting...' : 'Convert Selected'}
          </button>
          <button className="btn btn-secondary" onClick={fetchFiles}>
            Refresh
          </button>
        </div>
      </div>

      {job && (
        <div className="job-status">
          <div className="progress-bar">
            <div
              className="progress-fill"
              style={{ width: `${job.total > 0 ? (job.completed / job.total) * 100 : 0}%` }}
            />
          </div>
          <span className="progress-text">
            {job.completed}/{job.total} files
            {job.status === 'completed' ? ' — Done' : ''}
          </span>
          {job.status === 'completed' && job.results.some((r) => r.status === 'error') && (
            <div className="job-errors">
              {job.results
                .filter((r) => r.status === 'error')
                .map((r) => (
                  <div key={r.file} className="message message-error">
                    {r.file}: {r.error}
                  </div>
                ))}
            </div>
          )}
        </div>
      )}

      {error && <div className="message message-error">{error}</div>}

      <FileList
        files={files}
        selected={selected}
        onToggle={toggleFile}
        onToggleAll={toggleAll}
      />
    </div>
  );
}
