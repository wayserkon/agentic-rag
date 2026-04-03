import type { InputFile } from '../api/client';

interface FileListProps {
  files: InputFile[];
  selected: Set<string>;
  onToggle: (name: string) => void;
  onToggleAll: () => void;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function FileList({ files, selected, onToggle, onToggleAll }: FileListProps) {
  if (files.length === 0) {
    return <div className="empty-state">No convertible files found in input directory.</div>;
  }

  const allSelected = files.length > 0 && selected.size === files.length;

  return (
    <table className="file-table">
      <thead>
        <tr>
          <th>
            <input
              type="checkbox"
              checked={allSelected}
              onChange={onToggleAll}
            />
          </th>
          <th>Name</th>
          <th>Type</th>
          <th>Size</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {files.map((file) => (
          <tr key={file.name} className={selected.has(file.name) ? 'selected' : ''}>
            <td>
              <input
                type="checkbox"
                checked={selected.has(file.name)}
                onChange={() => onToggle(file.name)}
              />
            </td>
            <td className="file-name">{file.name}</td>
            <td>{file.extension.toUpperCase()}</td>
            <td>{formatSize(file.size)}</td>
            <td>
              {file.converted ? (
                <span className="badge badge-done">Converted</span>
              ) : (
                <span className="badge badge-pending">Pending</span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
