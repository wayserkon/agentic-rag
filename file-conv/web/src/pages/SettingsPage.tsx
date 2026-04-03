import { useEffect, useState } from 'react';
import { getConfig, updateConfig, type ConfigResponse } from '../api/client';

export default function SettingsPage() {
  const [config, setConfig] = useState<ConfigResponse | null>(null);
  const [inputDir, setInputDir] = useState('');
  const [outputDir, setOutputDir] = useState('');
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

  useEffect(() => {
    getConfig()
      .then((c) => {
        setConfig(c);
        setInputDir(c.input_dir);
        setOutputDir(c.output_dir);
      })
      .catch((e) => setMessage({ text: `Failed to load config: ${e.message}`, type: 'error' }));
  }, []);

  async function handleSave() {
    setSaving(true);
    setMessage(null);
    try {
      const updated = await updateConfig({ input_dir: inputDir, output_dir: outputDir });
      setConfig(updated);
      setMessage({ text: 'Configuration saved. Watcher restarted.', type: 'success' });
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Unknown error';
      setMessage({ text: `Save failed: ${msg}`, type: 'error' });
    } finally {
      setSaving(false);
    }
  }

  if (!config) return <div className="loading">Loading...</div>;

  return (
    <div className="page">
      <h2>Settings</h2>

      <div className="form-group">
        <label htmlFor="inputDir">Input Directory</label>
        <input
          id="inputDir"
          type="text"
          value={inputDir}
          onChange={(e) => setInputDir(e.target.value)}
          placeholder="Path to input files"
        />
        <span className="hint">Directory containing PDF/DOCX files to convert</span>
      </div>

      <div className="form-group">
        <label htmlFor="outputDir">Output Directory</label>
        <input
          id="outputDir"
          type="text"
          value={outputDir}
          onChange={(e) => setOutputDir(e.target.value)}
          placeholder="Path for output Markdown files"
        />
        <span className="hint">Directory for converted Markdown files and images</span>
      </div>

      <div className="form-info">
        <span>Watcher: {config.watcher_active ? 'Active' : 'Inactive'}</span>
      </div>

      <button className="btn btn-primary" onClick={handleSave} disabled={saving}>
        {saving ? 'Saving...' : 'Save Configuration'}
      </button>

      {message && (
        <div className={`message message-${message.type}`}>{message.text}</div>
      )}
    </div>
  );
}
